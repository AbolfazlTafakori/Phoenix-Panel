"""Authenticated logical export. Verify restores in a new SQLite file or a separate PostgreSQL database."""

import base64, hashlib, hmac, io, json, os, re, secrets, tarfile, threading, time
from pathlib import Path
from cryptography.fernet import Fernet
from sqlalchemy import MetaData, create_engine, select, text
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
    "ticket",
    "ticket_line",
    "node",
)


LIMIT = 256 * 1024**2


def codec(key=None):
    if key:
        return Fernet(key)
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
    return codec().encrypt(b"PV014" + hashlib.sha256(payload).digest() + payload)


def read(blob, key=None):
    if len(blob) > LIMIT:
        raise ValueError("اندازه غیرمجاز")
    raw = codec(key).decrypt(blob)
    if raw[:5] not in (b"PV008", b"PV010", b"PV011", b"PV012", b"PV013", b"PV014") or not hmac.compare_digest(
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
    if raw[:5] not in (b"PV013", b"PV014"):
        data.update(ticket=[], ticket_line=[])
    if raw[:5] != b"PV014":
        data["node"] = []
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


def store():
    return Path(os.getenv("PV_BACKUPS", "backups"))


def save(kind="manual", keep=None):
    """Write one restore point; with `keep`, drop the oldest of its kind beyond that.

    Files from before this naming have no kind and are never dropped here."""
    folder = store()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    blob = dump()
    read(blob)
    file = folder / f"{kind}-{int(time.time())}-{secrets.token_hex(4)}.pv"
    part = file.with_suffix(".part")
    try:
        with part.open("xb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        os.replace(part, file)
    finally:
        # A full disk must not leave half a backup that looks like one.
        part.unlink(missing_ok=True)
    if keep:
        for old in [p for p in points() if p["kind"] == kind][keep:]:
            (folder / old["name"]).unlink(missing_ok=True)
    return file


def points():
    """Restore points on the server, newest first."""
    out = []
    folder = store()
    for file in folder.glob("*.pv") if folder.is_dir() else ():
        named = re.fullmatch(r"(auto|manual|before-restore)-(\d+)-[0-9a-f]+", file.stem)
        try:
            info = file.stat()
        except FileNotFoundError:
            continue
        out.append(dict(name=file.name, size=info.st_size, kind=named[1] if named else "",
                        at=int(named[2]) if named else int(info.st_mtime)))
    return sorted(out, key=lambda p: (p["at"], p["name"]), reverse=True)


def point(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,120}\.pv", name) or not (store() / name).is_file():
        raise ValueError("این نسخه روی سرور پیدا نشد.")
    return store() / name


def announce():
    """The worker owns the folder; its mark tells the website it sees the same one."""
    folder = store()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    (folder / ".worker").touch()


def shared():
    return (store() / ".worker").is_file()


MIGRATION_KEYS = ("PV_KEY", "PV_BACKUP_KEY", "PV_BOT_KEY")


def bundle_bytes():
    """The migration bundle as bytes: the encrypted data backup plus the crypto
    keys a new server needs to decrypt it. Carries NO database or network
    settings — those belong to the fresh install. Treat the bytes as a secret."""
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
    rows = read(blob) if isinstance(blob, bytes) else blob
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


def unpack(raw):
    """A backup file as (encrypted data, the source server's keys when it carries them)."""
    if raw[:2] != b"\x1f\x8b":
        return raw, {}
    try:
        with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
            parts = {}
            for name, most in (("backup.pv", LIMIT), ("keys.env", 65536)):
                item = tar.getmember(name)
                if not item.isfile() or item.size > most:
                    raise ValueError
                parts[name] = tar.extractfile(item).read()
        lines = parts["keys.env"].decode().splitlines()
    except (tarfile.TarError, KeyError, ValueError, EOFError, OSError):
        raise ValueError("بستهٔ مهاجرت ناقص یا نامعتبر است.") from None
    return parts["backup.pv"], dict(line.split("=", 1) for line in lines if "=" in line)


SEALED = (("service", "credential"), ("stock", "credential"), ("wui_panel", "token"))


def prepare(raw):
    """Open an uploaded or stored backup for this server: (rows, when it was made).

    A migration bundle was sealed with another server's keys. Its secrets are sealed
    again with this server's, so nothing in .env has to change."""
    from cryptography.fernet import InvalidToken

    blob, keys = unpack(raw)
    source = keys.get("PV_BACKUP_KEY")
    try:
        rows = read(blob, source)
        at = codec(source).extract_timestamp(blob)
    except (InvalidToken, KeyError):
        raise ValueError("این فایل با کلید این سرور باز نمی‌شود. اگر از سرور دیگری است، «بستهٔ انتقال» همان سرور را بیاورید."
                         if not keys else "بستهٔ انتقال خراب است.") from None
    here, there = Fernet(os.environ["PV_KEY"]), Fernet(keys.get("PV_KEY") or os.environ["PV_KEY"])
    foreign = keys.get("PV_KEY", os.environ["PV_KEY"]) != os.environ["PV_KEY"]
    opened = failed = 0
    for table, column in SEALED:
        for row in rows[table]:
            try:
                value = there.decrypt(row[column].encode())
            except InvalidToken:
                failed += 1
                continue
            opened += 1
            if foreign:
                row[column] = here.encrypt(value).decode()
                if table == "stock":
                    row["fingerprint"] = hmac.digest(os.environ["PV_KEY"].encode(), value, "sha256").hex()
    for row in rows["resource"]:
        body = json.loads(row["body"]) if row["kind"] == "gateway" else {}
        if not body.get("keys"):
            continue
        try:
            value = there.decrypt(body["keys"].encode())
        except InvalidToken:
            # Better a gateway to set up again than one that is on and cannot work.
            body.update(keys="", enabled=False)
            row["enabled"] = 0
        else:
            body["keys"] = here.encrypt(value).decode() if foreign else body["keys"]
        row["body"] = json.dumps(body)
    if failed and not opened:
        raise ValueError("اطلاعات سرویس‌ها در این فایل با کلید سرور دیگری رمز شده است. «بستهٔ انتقال» همان سرور را بیاورید.")
    return rows, at


_trial = threading.Lock()


def rehearse(rows):
    """Load the backup into a throwaway database, so a bad one is found before the real one is touched."""
    import tempfile

    with _trial, tempfile.TemporaryDirectory() as folder:
        verify(rows, folder)


def restore_replace(blob):
    """Wipe the current data and load a backup (or prepare()'s rows) in one transaction.

    What belongs to this server and is not in a backup is kept: the bots, and the
    Telegram link of every member who is in the backup too. Destructive: callers
    must confirm with the owner first."""
    rows = read(blob) if isinstance(blob, bytes) else blob
    with engine.begin() as c:
        if c.dialect.name == "postgresql":
            # The app's own role may never delete from the ledger; migrate.py leaves
            # it this one way, which also holds everyone else out until we are done.
            c.exec_driver_sql("SET LOCAL lock_timeout = '20s'")
            links = _links(c)
            c.exec_driver_sql("SELECT phoenix_wipe()")
        else:
            c.exec_driver_sql("BEGIN IMMEDIATE")
            links = _links(c)
            for name in ("owner_check", "pairing", "session", "jobs", *reversed(tables)):
                c.exec_driver_sql("DELETE FROM " + name)
        counts = _load(rows, c, strict_transient=False)
        for link in links:
            c.execute(text("""UPDATE member SET peer=:peer,bot=:bot,"linkedAt"=:linked,alerts=:alerts,last_otp=:otp
                WHERE id=:id AND username=:username"""), link)
        return counts


def _links(c):
    return [dict(row) for row in c.execute(text(
        'SELECT id,username,peer,bot,"linkedAt" AS linked,alerts,last_otp AS otp FROM member')).mappings()]


def restore_live(blob):
    """Load a backup into the freshly installed live database of a new server.

    A fresh install has its owner and the sample plans and nothing else. Refuses
    once there is a customer, a service, an order or any money, so it can never
    overwrite an existing deployment."""
    from sqlalchemy import inspect

    rows = read(blob)
    with engine.connect() as c:
        if set(tables) - set(inspect(c).get_table_names()):
            raise ValueError("اسکیمای مقصد کامل نیست؛ ابتدا نصب را کامل کنید.")
        if any(c.scalar(text(query)) for query in (
                "SELECT count(*) FROM member WHERE role='user'", "SELECT count(*) FROM service",
                "SELECT count(*) FROM sale", "SELECT count(*) FROM ledger")):
            raise ValueError("دیتابیس مقصد خالی نیست؛ بازگردانی فقط روی نصبِ تازه ممکن است.")
    return restore_replace(rows)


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
