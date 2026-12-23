import json, os, re, hashlib, hmac, secrets
from cryptography.fernet import Fernet
from fastapi import Request
from pydantic import Field, SecretStr
from typing import Literal
from shop import router, Input, check, actor, audit, key
from database import conn
from telegram import Bot, Refused, Unavailable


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
    token: SecretStr = SecretStr("")
    hook: SecretStr = SecretStr("")
    group_id: str = ""
    pack: str = Field(default="", max_length=120)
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
        if not raw:
            with conn() as c:
                saved = get(c, d.kind)
            check(saved and saved["token"], "توکن ربات را وارد کنید.")
            raw = box.decrypt(saved["token"].encode()).decode()
        # Nobody has to type it: Telegram is given the same one further down.
        hook = d.hook.get_secret_value() or secrets.token_urlsafe(32)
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
            check(identity != d.owner_id, "شناسهٔ مدیر باید مال خودتان باشد، نه ربات.")
            if d.kind == "backup":
                check(
                    re.fullmatch(r"-[1-9][0-9]{1,15}", d.group_id),
                    "شناسه گروه نامعتبر است.",
                )
                group = d.group_id
                bot.destination(int(group), d.topic, info)
        except (Unavailable, KeyError, ValueError):
            check(False, "توکن را تلگرام نپذیرفت یا سرور به تلگرام دسترسی ندارد." if d.kind == "sales"
                  else "توکن پذیرفته نشد، یا ربات در این گروه خصوصی مدیر نیست.", 422)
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
                                          secret_token=hook, allowed_updates='["message","callback_query"]')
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
            """INSERT INTO bots(kind,identity,username,token,owner_id,group_id,topic,hook_hash,version)
            VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(kind) DO UPDATE SET
            identity=excluded.identity,username=excluded.username,token=excluded.token,owner_id=excluded.owner_id,
            emoji=NULL,group_id=excluded.group_id,topic=excluded.topic,hook_hash=excluded.hook_hash,version=excluded.version""",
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
    if d.disconnect:
        if d.kind == "sales" and old and old["token"]:
            try:
                client(old).call("deleteWebhook")
            except Exception:
                pass  # Without our record of it, its messages are refused anyway.
        return {"ok": True}
    premium = reached = False
    if d.kind == "sales":
        try:
            bot.call("setMyCommands", commands=json.dumps([{"command": "start", "description": "منوی اصلی"}]))
        except Unavailable:
            pass
        icons = emoji_ids(bot, d.pack)
        hello = "✅ ربات فروش به سایت وصل شد.\n\n🔔 عضویت، رسید و سفارش تازه همین‌جا خبر داده می‌شود."
        try:
            # What comes back shows whether Telegram kept the premium emoji.
            sent = tell(bot, d.owner_id, hello, icons)
            reached = True
            premium = any(e.get("type") == "custom_emoji" for e in sent.get("entities") or [])
        except Refused:
            try:
                tell(bot, d.owner_id, hello)
                reached = True
            except Unavailable:
                pass
        except Unavailable:
            pass  # Telegram lets a bot write only to those who pressed Start.
        if premium:
            with conn(True) as c:
                c.execute("UPDATE bots SET emoji=? WHERE kind='sales' AND identity=?", (json.dumps(icons), identity))
    return {"ok": True, "username": username, "reached": reached, "premium": premium}


# Telegram's own animated versions of the ordinary emoji; the owner's pack comes first.
PACKS = ("RestrictedEmoji", "NewsEmoji")


def emoji_ids(bot, pack=""):
    """{emoji: custom emoji id} from the packs, the first one that has it."""
    out = {}
    name = pack.strip().rstrip("/").rsplit("/", 1)[-1]
    for one in ((name,) if re.fullmatch(r"[A-Za-z0-9_]{1,64}", name) else ()) + PACKS:
        try:
            stickers = bot.call("getStickerSet", name=one)["stickers"]
        except (Unavailable, KeyError, TypeError):
            continue
        for s in stickers:
            if s.get("custom_emoji_id") and s.get("emoji"):
                out.setdefault(s["emoji"].rstrip("\ufe0f"), s["custom_emoji_id"])
    return out


def send(bot, chat, screen, icons=None):
    import salesbot

    out = salesbot.message(int(chat), screen, icons)
    # Over form data Telegram wants nested values as JSON strings.
    return bot.call("sendMessage", **{k: json.dumps(v) if isinstance(v, dict) else v for k, v in out.items()})


def deliver(row, chat, screen):
    """Send with premium emoji; should the owner's Premium have ended, go on without."""
    from salesbot import icons

    bot, have = client(row), icons(row)
    try:
        return send(bot, chat, screen, have)
    except Refused:
        if not have:
            raise
        sent = send(bot, chat, screen)
        with conn(True) as c:
            c.execute("UPDATE bots SET emoji=NULL WHERE kind='sales' AND version=?", (row["version"],))
        return sent


def owner_screen(message):
    import salesbot

    origin = os.getenv("PV_ORIGIN", "")
    return salesbot.esc(message), [[("🌐 پنل مدیریت", origin, "primary")]] if origin.startswith("https://") else []


def tell(bot, owner_id, message, icons=None):
    return send(bot, owner_id, owner_screen(message), icons)


def pressed(row, query_id):
    try:
        client(row).call("answerCallbackQuery", callback_query_id=str(query_id))
    except Exception:
        pass  # The spinner ends by itself; the screen has already changed.


def client(row):
    if not row or not row["token"]:
        raise Unavailable()
    return Bot(vault().decrypt(row["token"].encode()).decode())
