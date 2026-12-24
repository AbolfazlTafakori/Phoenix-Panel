import json, os, re, hashlib, hmac, secrets, time
import botemoji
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
    return c.once("bots", kind, lambda: c.execute("SELECT * FROM bots WHERE kind=?", (kind,)).fetchone())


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
    topic: int | None = Field(default=None, ge=1, le=2147483647)
    version: str = ""
    disconnect: bool = False


@router.get("/admin/bots")
def status(request: Request):
    with conn() as c:
        actor(c, request, True)
        return {
            r["kind"]: dict({k: r[k] for k in ("kind", "identity", "username", "owner_id", "group_id", "topic", "version")},
                            premium=bool(json.loads(r["emoji"] or "{}").get("t")))
            for r in c.execute("SELECT * FROM bots")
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
                                          secret_token=hook, allowed_updates=UPDATES)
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
            furnish(bot, d.owner_id)
        except Unavailable:
            pass
        reached, premium = try_emoji(
            bot, identity, d.owner_id,
            "✅ ربات فروش به سایت وصل شد.\n\n🔔 عضویت، رسید و سفارش تازه همین‌جا خبر داده می‌شود.")
    return {"ok": True, "username": username, "reached": reached, "premium": premium}


def usable(bot):
    """Our custom emoji that Telegram still has, as stored for the bot."""
    wanted = {*botemoji.BUTTON.values(), *botemoji.TEXT.values()}
    found = {s.get("custom_emoji_id") for s in
             bot.call("getCustomEmojiStickers", custom_emoji_ids=json.dumps(sorted(wanted)))}
    keep = lambda icons: {k: v for k, v in icons.items() if v in found}
    return {"v": botemoji.VERSION, "b": keep(botemoji.BUTTON), "t": keep(botemoji.TEXT)}


def try_emoji(bot, identity, owner_id, message):
    """Write to the owner with premium emoji and see whether Telegram kept them.
    Returns (the owner got it, premium emoji work); the answer is kept for the bot."""
    none, premium = {"v": botemoji.VERSION}, False
    try:
        icons = usable(bot)
    except (Unavailable, TypeError, AttributeError):
        icons = none
    try:
        sent = tell(bot, owner_id, message, icons)
        premium = any(e.get("type") == "custom_emoji" for e in sent.get("entities") or [])
    except Refused:
        try:
            tell(bot, owner_id, message)
        except Unavailable:
            return False, False
    except Unavailable:
        return False, False  # Telegram lets a bot write only to those who pressed Start.
    with conn(True) as c:
        c.execute("UPDATE bots SET emoji=? WHERE kind='sales' AND identity=?",
                  (json.dumps(icons if premium else none), identity))
    return True, premium


checked = 0


def refresh_emoji():
    """After an update brings other emoji, a connected bot checks them by itself."""
    global checked
    if time.time() - checked < 3600:
        return
    with conn() as c:
        row = get(c, "sales")
    if not row or not row["token"] or json.loads(row["emoji"] or "{}").get("v") == botemoji.VERSION:
        return
    checked = time.time()
    try:
        bot = client(row)
        rehook(row, bot)
        furnish(bot, row["owner_id"])
        try_emoji(bot, row["identity"], row["owner_id"], "✨ ربات فروش به‌روز شد\n\nمنوها و پیام‌های تازه را ببینید.")
    except Unavailable:
        pass


def send(bot, chat, screen, icons=None):
    import salesbot

    # A public channel goes by its @name.
    out = salesbot.message(chat if str(chat).startswith("@") else int(chat), screen, icons)
    # Over form data Telegram wants nested values as JSON strings.
    return bot.call("sendMessage", **{k: json.dumps(v) if isinstance(v, dict) else v for k, v in out.items()})


def deliver(row, chat, screen):
    """Send with premium emoji; should the owner's Premium have ended, go on without."""
    from salesbot import icons

    bot, have = client(row), icons(row)
    try:
        return send(bot, chat, screen, have)
    except Refused:
        if not have.get("t"):
            raise
        sent = send(bot, chat, screen)
        with conn(True) as c:
            c.execute("UPDATE bots SET emoji=? WHERE kind='sales' AND version=?",
                      (json.dumps({"v": botemoji.VERSION}), row["version"]))
        return sent


def post(row, chat, screen):
    """Into a channel. Telegram may refuse premium emoji there; that says nothing of our chats."""
    from salesbot import icons

    bot, have = client(row), icons(row)
    try:
        return send(bot, chat, screen, have)
    except Refused:
        if not have.get("t"):
            raise
        return send(bot, chat, screen)


def owner_screen(message, buttons=None):
    """`buttons` are what tell_owner() stored: (label, action, id it is about)."""
    import salesbot

    rows = [[(label, f"+{action}:{salesbot.short(id)}", "danger" if label[0] == "❌" else "success") for label, action, id in buttons[i:i + 2]] for i in range(0, len(buttons), 2)] if buttons else []
    return salesbot.letter(message), rows + [[("👑 منوی مدیریت", "+h", "primary")]]


def photo(row, chat, data, caption, name="receipt.jpg", sorry="⚠️ عکس فرستاده نشد؛ رسید را در پنل سایت ببینید."):
    from salesbot import airy

    try:
        client(row).call("sendPhoto", chat_id=int(chat), caption=airy(caption),
                         files={"photo": (name, data, "image/png" if name.endswith("png") else "image/jpeg")})
    except Unavailable:
        try:
            deliver(row, chat, (sorry, []))
        except Unavailable:
            pass


def document(row, chat, name, data, caption):
    from salesbot import airy

    try:
        client(row).call("sendDocument", chat_id=int(chat), caption=airy(caption), files={"document": (name, data, "text/plain")})
    except Unavailable:
        deliver(row, chat, ("⚠️ فایل فرستاده نشد؛ دوباره بزنید.", []))


def again(row, chat, photo, caption=""):
    """A picture Telegram already has, by its id."""
    try:
        client(row).call("sendPhoto", chat_id=int(chat), photo=photo, caption=caption)
    except Unavailable:
        try:
            deliver(row, chat, ("⚠️ عکس در دسترس نیست.", []))
        except Unavailable:
            pass


def listed(*pairs):
    return json.dumps([{"command": k, "description": v} for k, v in pairs])


COMMANDS = listed(("start", "منوی اصلی"), ("plans", "خرید سرویس"), ("services", "سرویس‌های من"), ("orders", "سفارش‌ها"),
                  ("wallet", "شارژ کیف پول"), ("account", "حساب کاربری"), ("help", "آموزش و پشتیبانی"))
OWNER_COMMANDS = listed(("start", "منوی اصلی"), ("admin", "منوی مدیریت"), ("receipts", "رسیدهای منتظر بررسی"), ("orders", "سفارش‌ها"),
                        ("tickets", "تیکت‌ها"), ("members", "کاربران"), ("report", "گزارش فروش"), ("plans", "پلن‌ها"), ("settings", "تنظیمات"))


UPDATES = '["message","callback_query","pre_checkout_query"]'


def rehook(row, bot):
    """Ask Telegram for the kinds of update this version understands. Only a digest of the
    old secret is kept, so it is given a new one."""
    origin, secret = os.getenv("PV_ORIGIN", ""), secrets.token_urlsafe(32)
    if origin.startswith("https://") and bot.call("setWebhook", url=origin + "/bot/sales", secret_token=secret, allowed_updates=UPDATES) is True:
        with conn(True) as c:
            c.execute("UPDATE bots SET hook_hash=? WHERE kind='sales' AND version=?", (hashlib.sha256(secret.encode()).hexdigest(), row["version"]))


def furnish(bot, owner_id):
    """The command lists and the button beside the message box, which opens the mini app."""
    origin = os.getenv("PV_ORIGIN", "")
    steps = [("setMyCommands", {"commands": COMMANDS}),
             ("setMyCommands", {"commands": OWNER_COMMANDS, "scope": json.dumps({"type": "chat", "chat_id": int(owner_id)})})]
    if origin.startswith("https://"):
        steps.append(("setChatMenuButton", {"menu_button": json.dumps(
            {"type": "web_app", "text": "ورود به سایت", "web_app": {"url": origin + "/app"}})}))
        steps.append(("setChatMenuButton", {"chat_id": int(owner_id), "menu_button": json.dumps(
            {"type": "web_app", "text": "پنل مدیریت", "web_app": {"url": origin + "/app?desk=1"}})}))
    for method, fields in steps:
        try:
            bot.call(method, **fields)
        except Refused:
            pass  # The owner's own list needs a chat they have started.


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
