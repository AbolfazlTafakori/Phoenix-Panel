import os, re, hashlib, hmac
from cryptography.fernet import Fernet
from fastapi import Request
from pydantic import Field, SecretStr
from typing import Literal
from shop import router, Input, check, actor, audit, key
from database import conn
from telegram import Bot, Unavailable


def vault():
    value = os.getenv("PV_BOT_KEY")
    check(
        value and value not in (os.getenv("PV_KEY"), os.getenv("PV_BACKUP_KEY")),
        "کلید مستقل ربات تنظیم نشده است.",
        503,
    )
    return Fernet(value)


def get(c, kind):
    return c.execute("SELECT * FROM bots WHERE kind=?", (kind,)).fetchone()


def sales(c):
    row = get(c, "sales")
    if row:
        return row["identity"], row["username"], row["owner_id"]
    name = os.getenv("PV_BOT_NAME", "")
    return name, name, os.getenv("PV_OWNER_ID", "")


def valid_hook(c, kind, given):
    row = get(c, kind)
    if row:
        return bool(
            row["identity"]
            and row["hook_hash"]
            and hmac.compare_digest(
                row["hook_hash"], hashlib.sha256(given.encode()).hexdigest()
            )
        )
    secret = os.getenv("PV_HOOK_SECRET" if kind == "sales" else "PV_BACKUP_HOOK", "")
    return bool(
        secret
        and len(secret) >= 32
        and hmac.compare_digest(secret.encode(), given.encode())
    )


class Config(Input):
    kind: Literal["sales", "backup"]
    owner_id: str = Field(pattern=r"^[1-9][0-9]{0,15}$")
    token: SecretStr
    hook: SecretStr
    group_id: str = ""
    topic: int | None = Field(default=None, ge=1, le=2147483647)
    version: str = ""
    disconnect: bool = False


@router.get("/admin/bots")
def status(request: Request):
    with conn() as c:
        actor(c, request, True)
        return {
            r["kind"]: r
            for r in c.execute(
                "SELECT kind,identity,username,owner_id,group_id,topic,version FROM bots"
            )
        }


@router.post("/admin/bots")
def configure(d: Config, request: Request):
    with conn() as c:
        actor(c, request, True)
    check(int(d.owner_id) < 2**52)
    identity = username = token = hook_hash = None
    group = None
    if not d.disconnect:
        box = vault()
        raw = d.token.get_secret_value()
        hook = d.hook.get_secret_value()
        check(
            re.fullmatch(r"[a-zA-Z0-9_-]{32,256}", hook) and hook != raw,
            "راز وب‌هوک معتبر نیست.",
        )
        hook_hash = hashlib.sha256(hook.encode()).hexdigest()
        check(os.getenv("PV_VERIFY_BOTS") == "yes", "ارتباط بیرونی غیرفعال است.", 503)
        try:
            bot = Bot(raw)
            info = bot.identify()
            identity = str(info["id"])
            username = info["username"]
            if d.kind == "backup":
                check(
                    re.fullmatch(r"-[1-9][0-9]{1,15}", d.group_id),
                    "شناسه گروه نامعتبر است.",
                )
                group = d.group_id
                bot.destination(int(group), d.topic, info)
        except (Unavailable, KeyError, ValueError):
            check(False, "هویت یا مجوز مقصد تأیید نشد.", 422)
        token = box.encrypt(raw.encode()).decode()
    with conn(True) as c:
        uid = actor(c, request, True, True)
        old = get(c, d.kind)
        check((old["version"] if old else "") == d.version)
        if old and identity and old["identity"] != identity:
            check(old["hook_hash"] != hook_hash, "برای هویت جدید راز تازه ثبت کنید.")
        if d.kind == "backup":
            primary = get(c, "sales")
            check(
                d.disconnect
                or (
                    primary
                    and primary["identity"]
                    and primary["owner_id"] == d.owner_id
                ),
                "ابتدا ربات فروش را ثبت کنید.",
            )
        if d.kind == "sales":
            if not d.disconnect:
                origin = os.getenv("PV_ORIGIN", "")
                check(origin.startswith("https://"), "برای وب‌هوک دامنهٔ HTTPS تنظیم کنید.")
                try:
                    registered = bot.call("setWebhook", url=origin + "/bot/sales",
                                          secret_token=hook, allowed_updates='["message"]')
                except Unavailable:
                    registered = False
                check(registered is True, "ثبت وب‌هوک فروش در تلگرام موفق نبود.", 502)
            if not old or old["identity"] != identity or old["owner_id"] != d.owner_id:
                c.execute("DELETE FROM pairing")
                c.execute(
                    "UPDATE member SET peer=NULL,bot=NULL,linkedAt=NULL,alerts=0 WHERE peer IS NOT NULL"
                )
                c.execute(
                    "UPDATE jobs SET state='cancelled' WHERE kind='alert' AND state='ready'"
                )
            c.execute("UPDATE bots SET owner_id=? WHERE kind='backup'", (d.owner_id,))
        c.execute(
            """INSERT INTO bots VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(kind) DO UPDATE SET
            identity=excluded.identity,username=excluded.username,token=excluded.token,owner_id=excluded.owner_id,
            group_id=excluded.group_id,topic=excluded.topic,hook_hash=excluded.hook_hash,version=excluded.version""",
            (
                d.kind,
                identity,
                username,
                token,
                d.owner_id,
                group,
                d.topic,
                hook_hash,
                key(),
            ),
        )
        audit(c, uid, "disconnect" if d.disconnect else "configure", d.kind)
        return {"ok": True}


def client(row):
    if not row or not row["token"]:
        raise Unavailable()
    return Bot(vault().decrypt(row["token"].encode()).decode())
