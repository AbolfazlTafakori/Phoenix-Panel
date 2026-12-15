"""Authenticated logical export. Verify restores in a new SQLite file or a separate PostgreSQL database."""

import base64, hashlib, hmac, json, os, secrets, time
from pathlib import Path
from cryptography.fernet import Fernet
from sqlalchemy import MetaData, create_engine, select
from database import engine

tables = (
    "member",
    "resource",
    "service",
    "sale",
    "proof",
    "ledger",
    "notice",
    "audit",
    "compensation",
    "stock",
    "entitlement",
    "provider_service",
    "wui_panel",
    "wui_plan",
    "media",
)


def codec():
    key = os.environ["PV_BACKUP_KEY"]
    if key == os.getenv("PV_KEY"):
        raise ValueError("کلید پشتیبان باید جدا باشد.")
    return Fernet(key)


def dump():
    meta = MetaData()
    data = {}
    with engine.connect() as c:
        if c.dialect.name == "postgresql":
            c = c.execution_options(isolation_level="REPEATABLE READ")
        else:
            c.exec_driver_sql("BEGIN")
        meta.reflect(c, only=tables)
        for name in tables:
            rows = data[name] = []
            for row in c.execute(select(meta.tables[name])).mappings():
                item = dict(row)
                if name == "member":
                    item.update(
                        last_otp=-1, peer=None, bot=None, linkedAt=None, alerts=0
                    )
                if name == "proof" and item["image"]:
                    item["image"] = base64.b64encode(item["image"]).decode()
                if name == "media" and item["bytes"] is not None:
                    item["bytes"] = base64.b64encode(item["bytes"]).decode()
                rows.append(item)
    payload = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return codec().encrypt(b"PV012" + hashlib.sha256(payload).digest() + payload)


def read(blob):
    if len(blob) > 256 * 1024**2:
        raise ValueError("اندازه غیرمجاز")
    raw = codec().decrypt(blob)
    if raw[:5] not in (b"PV008", b"PV010", b"PV011", b"PV012") or not hmac.compare_digest(
        raw[5:37], hashlib.sha256(raw[37:]).digest()
    ):
        raise ValueError("نسخه نامعتبر")
    data = json.loads(raw[37:])
    if raw[:5] == b"PV008" and "provider_service" not in data:
        data["provider_service"] = []
    if raw[:5] in (b"PV008", b"PV010"):
        data.update(wui_panel=[], wui_plan=[])
    if raw[:5] in (b"PV008", b"PV010", b"PV011"):
        data["media"] = []
    if set(data) != set(tables):
        raise ValueError("جدول نامعتبر")
    for item in data["proof"]:
        if item["image"]:
            item["image"] = base64.b64decode(item["image"], validate=True)
            if hashlib.sha256(item["image"]).hexdigest() != item["checksum"]:
                raise ValueError("رسید نامعتبر")
    for item in data["media"]:
        if item["bytes"] is not None:
            item["bytes"] = base64.b64decode(item["bytes"], validate=True)
    return data


def save():
    folder = Path(os.getenv("PV_BACKUPS", "backups"))
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = folder / (str(int(time.time())) + "-" + secrets.token_hex(8) + ".pv")
    blob = dump()
    read(blob)
    with file.open("xb") as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    return file


MIGRATION_KEYS = ("PV_KEY", "PV_BACKUP_KEY", "PV_BOT_KEY")


def bundle_bytes():
    """The migration bundle as bytes: the encrypted data backup plus the crypto
    keys a new server needs to decrypt it. Carries NO database or network
    settings — those belong to the fresh install. Treat the bytes as a secret."""
    import io, tarfile

    blob = dump()
    read(blob)
    keys = "".join(f"{k}={os.environ[k]}\n" for k in MIGRATION_KEYS if os.environ.get(k)).encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in (("backup.pv", blob), ("keys.env", keys)):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o600
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def export_bundle():
    """Write the migration bundle to a file for the CLI; treat it as a secret."""
    data = bundle_bytes()
    folder = Path(os.getenv("PV_BACKUPS", "backups"))
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / ("phoenix-migration-" + str(int(time.time())) + ".tgz")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return path


def verify(blob, folder):
    rows = read(blob)
    target = Path(folder) / ("isolated-" + secrets.token_hex(12) + ".sqlite")
    target.touch(mode=0o600, exist_ok=False)
    db = create_engine("sqlite:///" + target.resolve().as_posix(), hide_parameters=True)
    try:
        restore_rows(rows, db)
    finally:
        db.dispose()
    return target


def _load(rows, c, strict_transient):
    from sqlalchemy import func

    meta = MetaData()
    meta.reflect(c)
    counts = {}
    for name in tables:
        table = meta.tables[name]
        if rows[name]:
            c.execute(table.insert(), rows[name])
        counts[name] = c.scalar(select(func.count()).select_from(table))
        if counts[name] != len(rows[name]):
            raise ValueError("تعداد رکوردها مطابقت ندارد.")
    for row in c.execute(select(meta.tables["proof"])).mappings():
        if row["image"] and hashlib.sha256(row["image"]).hexdigest() != row["checksum"]:
            raise ValueError("رسید بازیابی‌شده ناسازگار است.")
    if c.dialect.name == "sqlite" and c.exec_driver_sql("PRAGMA foreign_key_check").first():
        raise ValueError("رابطه نامعتبر")
    if c.exec_driver_sql("""SELECT id FROM member WHERE balance !=
        COALESCE((SELECT SUM(delta) FROM ledger WHERE uid=member.id),0)""").first():
        raise ValueError("دفتر مالی ناسازگار")
    if strict_transient:
        for table in ("session", "pairing", "bots", "jobs", "updates"):
            if c.scalar(select(func.count()).select_from(meta.tables[table])):
                raise ValueError("دسترسی یا کار قدیمی بازیابی شده است.")
    return counts


def restore_rows(rows, db):
    from alembic.config import Config
    from alembic import command
    from sqlalchemy import inspect

    with db.connect() as c:
        if inspect(c).get_table_names():
            raise ValueError("مقصد باید کاملاً خالی باشد.")
    cfg = Config(str(Path(__file__).with_name("alembic.ini")))
    cfg.attributes["isolated"] = db
    cfg.attributes["restoring_backup"] = True
    command.upgrade(cfg, "head")
    with db.begin() as c:
        return _load(rows, c, strict_transient=True)


def restore_replace(blob):
    """Wipe the current data and load a backup in its place, in one transaction.

    For restoring onto a server whose keys already match the backup (a rollback,
    or a new server set up with the source keys). Cross-server key transfer still
    needs the CLI import. Destructive: callers must confirm with the owner first."""
    from sqlalchemy import MetaData

    rows = read(blob)
    with engine.begin() as c:
        meta = MetaData()
        meta.reflect(c)
        # Children before parents: clear sessions/jobs first, then data in reverse
        # dependency order, so foreign keys never block a delete.
        for name in ("session", "pairing", "bots", "jobs", "updates", *reversed(tables)):
            if name in meta.tables:
                c.execute(meta.tables[name].delete())
        return _load(rows, c, strict_transient=False)


def restore_live(blob):
    """Load a backup into the freshly installed live database of a new server.

    Refuses unless the schema is present and every restorable table is still
    empty, so it can never overwrite an existing deployment."""
    from sqlalchemy import inspect, func

    rows = read(blob)
    with engine.begin() as c:
        present = set(inspect(c).get_table_names())
        if any(t not in present for t in tables):
            raise ValueError("اسکیمای مقصد کامل نیست؛ ابتدا نصب را کامل کنید.")
        meta = MetaData()
        meta.reflect(c, only=tables)
        for name in tables:
            if c.scalar(select(func.count()).select_from(meta.tables[name])):
                raise ValueError("دیتابیس مقصد خالی نیست؛ بازگردانی فقط روی نصبِ تازه ممکن است.")
        return _load(rows, c, strict_transient=False)


def verify_postgres(blob, admin_url):
    from sqlalchemy.engine import make_url

    rows = read(blob)
    url = make_url(admin_url)
    if url.get_backend_name() != "postgresql":
        raise ValueError("مقصد PostgreSQL لازم است.")
    # CREATE DATABASE either creates this fresh target or fails. Never reuse an existing name.
    name = "pv_restore_" + secrets.token_hex(12)
    root = create_engine(url, isolation_level="AUTOCOMMIT", hide_parameters=True)
    try:
        with root.connect() as c:
            c.exec_driver_sql(f"CREATE DATABASE {name} TEMPLATE template0")
        isolated = create_engine(
            url.set(database=name).update_query_dict(
                {"options": "-csearch_path=public"}
            ),
            hide_parameters=True,
        )
        try:
            return restore_rows(rows, isolated)
        finally:
            isolated.dispose()
            with root.connect() as c:
                c.exec_driver_sql(f"DROP DATABASE {name}")
    finally:
        root.dispose()


if __name__ == "__main__":
    import sys, tempfile

    if sys.argv[1:2] == ["--verify-postgres"] and len(sys.argv) == 3:
        print(
            verify_postgres(
                Path(sys.argv[2]).read_bytes(), os.environ["PV_RESTORE_TEST_URL"]
            )
        )
    elif sys.argv[1:2] == ["--export"] and len(sys.argv) == 2:
        print(export_bundle())
    elif sys.argv[1:2] == ["--restore"] and len(sys.argv) == 3:
        counts = restore_live(Path(sys.argv[2]).read_bytes())
        print("بازگردانی کامل شد:", counts)
    elif len(sys.argv) == 1:
        print(save())
    else:
        with tempfile.TemporaryDirectory() as folder:
            verify(Path(sys.argv[1]).read_bytes(), folder)
            print("بازسازی آزمایشی و کنترل دفتر مالی موفق بود.")
