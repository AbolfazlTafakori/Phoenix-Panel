"""Private membership and Telegram gate. No static file mount, debug or public docs."""

import base64
import hashlib
import hmac
import os
import re
import secrets

import time

from pathlib import Path
from urllib.parse import urlsplit
import json
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parent
DB = os.getenv("PV_DB", str(ROOT / "members.sqlite3"))
ORIGIN = os.getenv("PV_ORIGIN", "http://127.0.0.1:8000")
LOCAL = bool(re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", ORIGIN)) and 0 < urlsplit(ORIGIN).port <= 65535
SECURE = not LOCAL
URL = urlsplit(ORIGIN)
if not LOCAL and (
    URL.scheme != "https"
    or not URL.hostname
    or URL.username
    or ORIGIN != "https://" + URL.netloc
):
    raise ValueError(
        "PV_ORIGIN must be the exact HTTPS origin without a trailing slash"
    )
COOKIE = "__Host-pv" if SECURE else "pv_local"
BOT = os.getenv("PV_BOT_NAME", "")
HOOK = os.getenv("PV_HOOK_SECRET", "")
OWNER = os.getenv("PV_OWNER_ID", "")
if any((BOT, HOOK, OWNER)) and not (
    re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{1,28}[Bb][Oo][Tt]", BOT)
    and re.fullmatch(r"[A-Za-z0-9_-]{32,256}", HOOK)
    and re.fullmatch(r"[1-9][0-9]{0,15}", OWNER)
    and int(OWNER) < 2**52
):
    raise ValueError("Configure all three Telegram values, or none")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)


def now():
    return int(time.time())


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**15,
        r=8,
        p=3,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    ).hex()


import shop, bots, bot_selection
from database import conn
from sqlalchemy.exc import IntegrityError
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

hasher = PasswordHasher()
ttl = int(os.getenv("PV_TTL", "3600"))


@app.middleware("http")
async def boundary(request: Request, call_next):
    if request.headers.get("host") != URL.netloc:
        return Response(status_code=400)
    if request.method == "POST":
        if request.url.path not in ("/bot/sales", "/bot/backup", "/pay/resid"):
            if (
                request.headers.get("origin") != ORIGIN
                or request.headers.get("x-pv") != "1"
            ):
                return Response(status_code=403)
        media = request.url.path == "/api/v1/admin/media"
        restore = request.url.path == "/api/v1/admin/backup/restore"
        upload = request.url.path == "/api/v1/proof" or media or restore
        if request.headers.get("content-type", "").split(";")[0] != (
            "multipart/form-data" if upload else "application/json"
        ):
            return Response(status_code=415)
        size = request.headers.get("content-length", "")
        cap = (256 * 1024**2 if restore else 32 * 1024 * 1024 if media
               else 5 * 1024 * 1024 if upload else 65536)
        if not size.isdigit() or len(size) > 9 or int(size) > cap:
            return Response(status_code=413)
    path = request.url.path
    if path.startswith("/api/v1/") or path == "/admin/decision":
        from starlette.concurrency import run_in_threadpool

        admin_path = path.startswith("/api/v1/admin/") or path == "/admin/decision"

        def authorization():
            with conn() as c:
                u = current(c, request, "optional")
                if (
                    not u
                    or u["status"] != "approved"
                    or (admin_path and u["role"] != "admin")
                ):
                    return 403
                if (
                    admin_path
                    and request.method == "POST"
                    and path != "/api/v1/admin/reauth"
                ):
                    checked = c.execute(
                        "SELECT verified FROM owner_check WHERE session_key=?",
                        (sid(request),),
                    ).fetchone()
                    if not checked or now() - checked["verified"] >= 300:
                        return 428
                return 200

        code = await run_in_threadpool(authorization)
        if code != 200:
            return JSONResponse(
                {
                    "code": "reauth" if code == 428 else "forbidden",
                    "detail": "برای ادامه دوباره هویت مالک را تأیید کنید."
                    if code == 428
                    else "دسترسی ندارید.",
                    "otp": bool(os.getenv("PV_TOTP")) if code == 428 else False,
                },
                code,
                headers={"Cache-Control": "no-store"},
            )
    out = await call_next(request)
    out.headers.update(
        {
            "X-Request-ID": secrets.token_hex(12),
            "Cache-Control": "no-store, private",
            "Vary": "Cookie",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        }
    )
    return out


USERNAME_PATTERN = r"^[A-Za-z0-9_.-]{3,48}$"


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=USERNAME_PATTERN)
    password: str = Field(min_length=12, max_length=128)


class Login(Credentials):
    otp: str = Field(default="", max_length=6)


def otp_step(secret, code):
    step = now() // 30
    digest = hmac.digest(base64.b32decode(secret), step.to_bytes(8, "big"), "sha1")
    offset = digest[-1] & 15
    value = (int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF) % 1000000
    if not hmac.compare_digest(f"{value:06d}".encode(), code.encode()):
        raise HTTPException(401, "رمز یکبارمصرف معتبر نیست.")
    return step


class Signup(Credentials):
    fullName: str = Field(min_length=3, max_length=80)
    phone: str = Field(default="", max_length=24)
    handle: str = Field(default="", max_length=33)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    uid: str = Field(max_length=45)
    status: str = Field(pattern="^(approved|rejected)$")
    previous: str = Field(pattern="^(approved|pending|rejected)$")


class Peer(BaseModel):
    peer: str = Field(pattern=r"^[1-9][0-9]{0,15}$")


from fastapi.exceptions import RequestValidationError


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "code": "validation",
            "detail": "اطلاعات فرم را بررسی کنید.",
            "fields": [list(e["loc"]) for e in exc.errors()],
        },
        422,
    )


def create(c, d, salt, hashed, admin=False):
    uid = "PV-" + secrets.token_hex(8).upper()
    c.execute(
        """INSERT INTO member(id,username,fullName,phone,handle,salt,password,role,status,registered)
              VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            uid,
            d.username.lower(),
            d.fullName.strip(),
            d.phone,
            d.handle,
            salt,
            hashed,
            "admin" if admin else "user",
            "approved" if admin else "pending",
            now(),
        ),
    )
    return uid


def limit(req, username):
    with conn(True) as c:
        c.execute("DELETE FROM rate WHERE until<=?", (now(),))
        for bucket, max_hits in [
            ("ip:" + req.client.host, 30),
            ("name:" + username.lower(), 10),
        ]:
            k = digest(bucket)
            c.execute(
                "INSERT INTO rate VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET hits=rate.hits+1",
                (k, now() + 300),
            )
            if (
                c.execute("SELECT hits FROM rate WHERE bucket=?", (k,)).fetchone()[0]
                > max_hits
            ):
                raise HTTPException(429, "کمی بعد دوباره تلاش کنید.")


def sid(req):
    return digest(req.cookies.get(COOKIE, ""))


def current(c, req, access="approved"):
    u = c.execute(
        """SELECT m.* FROM member m JOIN session s ON s.uid=m.id
                   WHERE s.key=? AND s.expires>? AND m.status!='rejected'""",
        (sid(req), now()),
    ).fetchone()
    if u and u["role"] != "admin" and shop.settings(c).get("maintenance"):
        u = None
    if access == "optional":
        return u
    if not u or u["status"] != "approved" or access == "admin" and u["role"] != "admin":
        raise HTTPException(403, "دسترسی ندارید.")
    return u


def enter(c, req, response, uid):
    key = secrets.token_urlsafe(32)
    c.execute("DELETE FROM session WHERE key=? OR expires<=?", (sid(req), now()))
    c.execute("INSERT INTO session VALUES(?,?,?)", (digest(key), uid, now() + ttl))
    if c.execute(
        "SELECT id FROM member WHERE id=? AND role='admin'", (uid,)
    ).fetchone():
        c.execute("INSERT INTO owner_check VALUES(?,?)", (digest(key), now()))
    response.set_cookie(
        COOKIE, key, secure=SECURE, httponly=True, samesite="strict", max_age=ttl
    )
    return {"ok": True}


@app.post("/account/register")
def register(d: Signup, request: Request, response: Response):
    d.phone = d.phone.translate(
        str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    )
    limit(request, d.username)
    if (
        len(d.fullName.strip()) < 3
        or not (d.phone or d.handle)
        or (d.phone and not re.fullmatch(r"\+?[0-9]{7,15}", d.phone))
        or (d.handle and not re.fullmatch(r"@[a-zA-Z][a-zA-Z0-9_]{4,31}", d.handle))
    ):
        raise HTTPException(400, "مشخصات و راه تماس را بررسی کنید.")
    salt = secrets.token_hex(16)
    hashed = hasher.hash(d.password)
    try:
        with conn(True) as c:
            shop.check(shop.settings(c).get("registration", True), "ثبت‌نام متوقف است.")
            uid = create(c, d, salt, hashed)
            return enter(c, request, response, uid)
    except IntegrityError:
        raise HTTPException(409, "امکان ثبت با این مشخصات وجود ندارد.")


@app.post("/account/login")
def login(d: Login, request: Request, response: Response):
    limit(request, d.username)
    with conn() as c:
        u = c.execute(
            "SELECT * FROM member WHERE username=?", (d.username.lower(),)
        ).fetchone()
    hashed = u["password"] if u else ""
    legacy = not hashed.startswith("$argon2id$")
    try:
        valid = (
            hmac.compare_digest(
                derive(d.password, u["salt"] if u else "11" * 16), hashed
            )
            if legacy
            else hasher.verify(hashed, d.password)
        )
    except VerificationError:
        valid = False
    if not u or not valid:
        raise HTTPException(401, "ورود با این اطلاعات ممکن نیست.")
    upgraded = hasher.hash(d.password) if legacy else None
    with conn(True) as c:
        valid = c.execute(
            "SELECT id FROM member WHERE id=? AND password=? AND status!='rejected'",
            (u["id"], hashed),
        ).fetchone()
        if not valid:
            raise HTTPException(401, "ورود با این اطلاعات ممکن نیست.")
        if u["role"] == "admin" and os.getenv("PV_TOTP"):
            step = otp_step(os.environ["PV_TOTP"], d.otp)
            shop.check(
                c.execute(
                    "UPDATE member SET last_otp=? WHERE id=? AND last_otp<?",
                    (step, u["id"], step),
                ).rowcount,
                "کد مصرف شده است.",
                401,
            )
        if upgraded:
            c.execute("UPDATE member SET password=? WHERE id=?", (upgraded, u["id"]))
        return enter(c, request, response, u["id"])


class Password(BaseModel):
    model_config = ConfigDict(extra="forbid")
    old: str = Field(min_length=12, max_length=128)
    new: str = Field(min_length=12, max_length=128)


@app.post("/api/v1/password")
def change_password(d: Password, request: Request, response: Response):
    with conn() as c:
        u = current(c, request)
    limit(request, u["username"])
    try:
        hasher.verify(u["password"], d.old)
    except VerificationError:
        raise HTTPException(401, "رمز فعلی درست نیست.")
    new = hasher.hash(d.new)
    with conn(True) as c:
        current(c, request)
        shop.check(
            c.execute(
                "UPDATE member SET password=? WHERE id=? AND password=?",
                (new, u["id"], u["password"]),
            ).rowcount
        )
        c.execute("DELETE FROM session WHERE uid=?", (u["id"],))
        shop.audit(c, u["id"], "password", u["id"])
    response.delete_cookie(COOKIE, secure=SECURE, httponly=True, samesite="strict")
    return {"ok": True}


@app.post("/account/logout")
def logout(request: Request, response: Response):
    with conn(True) as c:
        c.execute("DELETE FROM session WHERE key=?", (sid(request),))
    response.delete_cookie(COOKIE, secure=SECURE, httponly=True, samesite="strict")
    return {"ok": True}


@app.post("/admin/decision")
def decide(d: Decision, request: Request):
    with conn(True) as c:
        admin = current(c, request, "admin")
        shop.audit(c, admin["id"], d.status, d.uid)
        if (
            d.status == d.previous
            or not c.execute(
                """UPDATE member SET status=?,peer=NULL,bot=NULL,linkedAt=NULL
              WHERE id=? AND role='user' AND status=?""",
                (d.status, d.uid, d.previous),
            ).rowcount
        ):
            raise HTTPException(409, "وضعیت درخواست تغییر کرده است. صفحه را تازه کنید.")
        c.execute("DELETE FROM session WHERE uid=?", (d.uid,))
        c.execute("DELETE FROM pairing WHERE uid=?", (d.uid,))
    return {"ok": True}


def linked(c, u):
    BOT, _, OWNER = bots.sales(c)
    return bool(
        BOT
        and u
        and u["status"] == "approved"
        and u["role"] == "user"
        and u["peer"]
        and u["peer"] != OWNER
        and u["bot"] == BOT
    )


def public_member(u):
    payload = {k: u[k] for k in ("id", "fullName", "registered", "status")}
    if u["status"] != "pending":
        payload.update({k: u[k] for k in ("username", "phone", "handle", "role")})
    return payload


@app.get("/account/status")
def status(request: Request):
    with conn() as c:
        u = current(c, request, "optional")
        return {"tag": (u["id"] + ":" + u["status"]) if u else "guest"}


@app.get("/members/me")
def my_info(request: Request):
    with conn() as c:
        u = current(c, request)
        return public_member(u)


@app.get("/admin/requests")
def requests_list(request: Request):
    with conn() as c:
        current(c, request, "admin")
        return [
            dict(
                public_member(u),
                username=u["username"],
                phone=u["phone"],
                handle=u["handle"],
                telegram=u["peer"] if linked(c, u) else None,
            )
            for u in c.execute(
                "SELECT * FROM member WHERE role='user' ORDER BY status='pending' DESC, registered DESC"
            )
        ]


@app.get("/")
def page(request: Request):
    with conn() as c:
        u = current(c, request, "optional")
        allowed = u and u["status"] == "approved"
        payload = public_member(u) if u else None
        if allowed:
            payload.update(
                bot=bool(bots.sales(c)[0]),
                telegram=u["peer"] if linked(c, u) else None,
                at=u["linkedAt"] if linked(c, u) else None,
            )
        page_name = (
            "public" if not allowed else "owner" if u["role"] == "admin" else "private"
        )
    template = (ROOT / (page_name + ".html")).read_text(encoding="utf-8")
    if page_name == "public" and os.getenv("PV_TOTP"):
        template = template.replace(
            ": login + pass}",
            ": login + pass + field('otp','کد دومرحله‌ای (در صورت فعال بودن)','','autocomplete=one-time-code inputmode=numeric')}",
        )
    nonce = secrets.token_urlsafe(24)
    template = template.replace(
        "%%ICONS%%", (ROOT.parent / "frontend/icons.js").read_text("utf8")
    )
    content = template.replace("%%NONCE%%", nonce).replace(
        "%%ACCOUNT%%",
        json.dumps(payload, ensure_ascii=True)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e"),
    )
    # media-src allows operator-set tutorial videos (direct files and uploads);
    # frame-src is a fixed allowlist of trusted video embed hosts only.
    embeds = "https://www.youtube.com https://www.youtube-nocookie.com https://www.aparat.com"
    policy = f"default-src 'none'; script-src 'nonce-{nonce}' 'strict-dynamic'; img-src data: 'self' blob: https:; media-src 'self' blob: https:; frame-src {embeds}; style-src 'self' 'unsafe-inline'; font-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    return HTMLResponse(content, headers={"Content-Security-Policy": policy})


def customer(c, req):
    u = current(c, req)
    if u["role"] != "user" or not bots.sales(c)[0]:
        raise HTTPException(403, "اتصال در دسترس نیست.")
    return u


@app.post("/pair/begin")
def pair(request: Request):
    with conn(True) as c:
        u = customer(c, request)
        BOT, username, OWNER = bots.sales(c)
        if linked(c, u):
            raise HTTPException(409, "حساب از قبل متصل است.")
        ticket = secrets.token_urlsafe(32)
        c.execute("DELETE FROM pairing WHERE expires<=? OR uid=?", (now(), u["id"]))
        c.execute(
            "INSERT INTO pairing VALUES (?,?,?,?,?,NULL)",
            (digest(ticket), u["id"], sid(request), BOT, now() + 300),
        )
        return {"url": f"https://t.me/{username}?start={ticket}"}


@app.get("/pair/check")
def check(request: Request):
    with conn() as c:
        u = customer(c, request)
        BOT, username, OWNER = bots.sales(c)
        r = c.execute(
            "SELECT peer FROM pairing WHERE uid=? AND sid=? AND bot=? AND expires>?",
            (u["id"], sid(request), BOT, now()),
        ).fetchone()
        return {"active": bool(r), "peer": r["peer"] if r else None}


@app.post("/pair/confirm")
def confirm(d: Peer, request: Request):
    with conn(True) as c:
        u = customer(c, request)
        BOT, username, OWNER = bots.sales(c)
        if (
            d.peer == OWNER
            or linked(c, u)
            or not c.execute(
                "DELETE FROM pairing WHERE uid=? AND sid=? AND bot=? AND peer=? AND expires>?",
                (u["id"], sid(request), BOT, d.peer, now()),
            ).rowcount
        ):
            raise HTTPException(409, "درخواست اتصال معتبر نیست.")
        try:
            c.execute(
                "UPDATE member SET peer=?,bot=?,linkedAt=? WHERE id=?",
                (d.peer, BOT, now(), u["id"]),
            )
        except IntegrityError:
            raise HTTPException(409, "شناسه قابل اتصال نیست.")
        shop.notify(c, u["id"], "حساب تلگرام متصل شد.")
    return {"ok": True}


@app.post("/pair/remove")
def disconnect(request: Request):
    with conn(True) as c:
        u = customer(c, request)
        BOT, username, OWNER = bots.sales(c)
        c.execute("DELETE FROM pairing WHERE uid=?", (u["id"],))
        c.execute(
            "UPDATE member SET bot=NULL,peer=NULL,linkedAt=NULL WHERE id=?", (u["id"],)
        )
    return {"ok": True}


def permitted_peer(c, peer):
    BOT, _, OWNER = bots.sales(c)
    if not BOT or not peer or peer == OWNER:
        return None
    return c.execute(
        """SELECT id FROM member WHERE role='user' AND status='approved'
                       AND bot=? AND peer=?""",
        (BOT, peer),
    ).fetchone()


def sales_update(c, update):
    """No Telegram method (including chat action/callback) until authorization."""
    BOT, _, OWNER = bots.sales(c)
    if not isinstance(update, dict) or not BOT:
        return
    msg = update.get("message")
    update_id = update.get("update_id")
    if not isinstance(msg, dict) or type(update_id) != int or update_id < 0:
        return
    user, chat = msg.get("from"), msg.get("chat")
    if not isinstance(user, dict) or not isinstance(chat, dict):
        return
    recipient = user.get("id")
    if (
        user.get("is_bot") is not False
        or type(recipient) != int
        or not 0 < recipient < 2**52
        or chat.get("type") != "private"
        or type(chat.get("id")) != int
        or chat["id"] != recipient
        or "sender_chat" in msg
        or "via_bot" in msg
        or "forward_origin" in msg
    ):
        return
    sender = str(recipient)
    text = msg.get("text")
    if not isinstance(text, str) or len(text) > 180:
        return
    c.execute("DELETE FROM updates WHERE at<?", (now() - 172800,))
    if not c.execute(
        "INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING",
        (f"{BOT}/{update_id}", now()),
    ).rowcount:
        return
    if sender == OWNER:
        if (
            text not in ("/start", "/admin")
            or not c.execute(
                "SELECT 1 FROM member WHERE role='admin' AND status='approved'"
            ).fetchone()
        ):
            return
        count = c.execute(
            "SELECT count(*) FROM member WHERE status='pending'"
        ).fetchone()[0]
        return {
            "method": "sendMessage",
            "chat_id": recipient,
            "text": f"به پنل مدیریت فونیکس خوش آمدید.\nدر انتظار تأیید · {count}\n{ORIGIN}",
        }
    if shop.settings(c).get("maintenance"):
        return
    token = re.fullmatch(r"/start ([A-Za-z0-9_-]{43})", text)
    if token:
        if permitted_peer(c, sender):
            return {"method": "sendMessage", "chat_id": recipient,
                    "text": "حساب شما از قبل به ربات متصل است."}
        c.execute("DELETE FROM pairing WHERE expires<=?", (now(),))
        matched = c.execute(
            """UPDATE pairing SET peer=? WHERE ticket=? AND bot=? AND peer IS NULL
                   AND NOT EXISTS (SELECT 1 FROM pairing WHERE peer=?) AND expires>? AND sid IN (SELECT key FROM session WHERE expires>?)
                   AND uid IN (SELECT id FROM member WHERE status='approved' AND role='user')""",
            (sender, digest(token[1]), BOT, sender, now(), now()),
        ).rowcount
        # Confirm only to an approved customer whose one-time code matched. An
        # invalid, expired or unapproved start stays silent on purpose.
        if matched:
            return {"method": "sendMessage", "chat_id": recipient,
                    "text": "✅ شناسهٔ شما دریافت شد.\nبه صفحهٔ سایت برگردید؛ اتصال طی چند لحظه کامل می‌شود.",
                    "reply_markup": {"inline_keyboard": [[{"text": "بازگشت به پنل کاربری", "url": ORIGIN}]]}}
        return
    # The bot answers only an approved member whose Telegram is linked; anyone
    # else (not approved, not linked) gets no reply at all.
    member = permitted_peer(c, sender)
    if not member:
        return
    uid = member["id"]
    try:
        choice = bot_selection.command(c, uid, text, ORIGIN)
    except HTTPException as error:
        choice = error.detail
    if choice:
        lines = [choice]
    elif text in ("/start", "/status", "/services"):
        lines = ["سرویس‌های من"]
        for r in c.execute(
            "SELECT * FROM service WHERE uid=? ORDER BY ends DESC LIMIT 10", (uid,)
        ):
            left = max(0, r["capacity"] - r["used"]) / r["bytes_per_gb"]
            days = max(0, (r["ends"] - now() + 86399) // 86400)
            term = f"{days} روز" if r["ends"] else "نامحدود"
            lines.append(
                f"{r['label'] or r['title']} · {left:g} GB · {term} · {r['id']}"
            )
        lines.append(
            "/orders  /plans  /mute  /unmute\n/renew SERVICE PLAN\n/label SERVICE NAME"
        )
    elif text == "/orders":
        lines = ["سفارش‌های من"] + [
            r["id"] + " · " + r["state"] + " · " + r["delivery"]
            for r in c.execute(
                "SELECT * FROM sale WHERE uid=? AND state NOT IN ('expired','quoted') ORDER BY created DESC LIMIT 10",
                (uid,),
            )
        ]
    elif text == "/plans":
        plans = [
            json.loads(r[0])
            for r in c.execute(
                "SELECT body FROM resource WHERE kind='plan' AND enabled=1 LIMIT 10"
            )
        ]
        lines = (
            ["پلن‌ها"]
            + [f"{p['title']} · {p['price']:,} تومان · /buy {p['id']}" for p in plans]
            + [ORIGIN]
        )
    elif text in ("/mute", "/unmute"):
        c.execute(
            "UPDATE member SET alerts=? WHERE id=?", (int(text == "/unmute"), uid)
        )
        lines = ["تنظیم اعلان ثبت شد."]
    else:
        return
    return {
        "method": "sendMessage",
        "chat_id": recipient,
        "text": "\n".join(lines)[:3900],
        "reply_markup": {"inline_keyboard": [[{"text": "پنل کاربری", "url": ORIGIN}]]},
    }


@app.post("/bot/backup")
def silent_backup(request: Request):
    given = request.headers.get("x-telegram-bot-api-secret-token", "")
    with conn() as c:
        return Response(status_code=200 if bots.valid_hook(c, "backup", given) else 403)


@app.post("/bot/sales")
def webhook(request: Request, update: dict):
    given = request.headers.get("x-telegram-bot-api-secret-token", "")
    with conn(True) as c:
        if not bots.valid_hook(c, "sales", given):
            return Response(status_code=403)
        result = sales_update(c, update)
        if result is None:
            return Response(status_code=200)
        return JSONResponse(result)


@app.post("/pay/resid")
async def resid_webhook(request: Request):
    import json as _json
    import resid
    from database import pg
    from shop import now, notify, audit
    from stock import allocate

    raw = await request.body()
    ts = request.headers.get("x-resid-timestamp", "")
    if not resid.verify_webhook(ts, raw, request.headers.get("x-resid-signature", ""),
                                os.environ.get("RESID_WEBHOOK_SECRET", "")):
        return Response(status_code=403)
    try:
        envelope = _json.loads(raw)
    except ValueError:
        return Response(status_code=400)
    delivery = (request.headers.get("x-resid-delivery-id")
                or request.headers.get("x-resid-event-id") or "")
    event = envelope.get("event", "")
    data = envelope.get("data") or {}
    order_ref = data.get("order_ref") or ""
    lock = " FOR UPDATE" if pg else ""
    with conn(True) as c:
        if delivery:
            try:
                c.execute("INSERT INTO resid_event(delivery_id,created) VALUES(?,?)",
                          (delivery, now()))
            except Exception:
                return Response(status_code=200)  # replay: already handled
        if not order_ref:
            return Response(status_code=200)
        r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (order_ref,)).fetchone()
        if not r or r["method"] != "gateway":
            return Response(status_code=200)
        gw = (_json.loads(r["snapshot"]).get("gateway") or {})
        if gw.get("payment_link_id") != data.get("payment_link_id"):
            return Response(status_code=200)
        if event in ("payment_link.paid", "payment_link.manual_confirmed"):
            if int(data.get("total_rial") or 0) < int(gw.get("total_rial") or 0):
                return Response(status_code=200)
            if r["state"] in ("quoted", "pending_review") and not r["review_required"] and (
                c.execute("SELECT 1 FROM member WHERE id=? AND status='approved'" + lock,
                          (r["uid"],)).fetchone()):
                c.execute("UPDATE sale SET state='approved',paid=? WHERE id=?", (now(), order_ref))
                audit(c, None, "approve", order_ref)
                notify(c, r["uid"], "پرداخت از طریق درگاه تأیید شد.")
                allocate(c, order_ref)
        elif event == "payment_link.reversed":
            if r["state"] in ("quoted", "pending_review"):
                c.execute("UPDATE sale SET state='expired',reason=? WHERE id=?",
                          ("واریز برگشت خورد.", order_ref))
            elif r["state"] == "approved" and r["delivery"] != "delivered":
                c.execute("UPDATE sale SET state='revoked',reason=? WHERE id=?",
                          ("واریز درگاه برگشت خورد.", order_ref))
            elif r["state"] == "approved":
                for owner in c.execute("SELECT id FROM member WHERE role='admin'"):
                    notify(c, owner["id"],
                           "واریزِ یک سفارشِ تحویل‌شده در درگاه برگشت خورد؛ بررسی و لغو دستی لازم است: " + order_ref)
        elif event in ("payment_link.expired", "payment_link.cancelled", "payment_link.unmatched"):
            if r["state"] == "quoted":
                c.execute("UPDATE sale SET state='expired' WHERE id=?", (order_ref,))
    return Response(status_code=200)


import management, compensate, stock, scheduler, wui, live  # noqa: F401


def confirm_owner_password(request, password):
    with conn() as c:
        u = current(c, request, "admin")
    limit(request, u["username"])
    try:
        hasher.verify(u["password"], password)
    except VerificationError:
        raise HTTPException(401, "رمز مالک درست نیست.")


class Reauthentication(shop.Input):
    password: str = Field(min_length=12, max_length=128)
    otp: str = Field(default="", max_length=6)


@app.post("/api/v1/admin/reauth")
def reauthenticate(d: Reauthentication, request: Request):
    confirm_owner_password(request, d.password)
    with conn(True) as c:
        u = current(c, request, "admin")
        if os.getenv("PV_TOTP"):
            step = otp_step(os.environ["PV_TOTP"], d.otp)
            shop.check(
                c.execute(
                    "UPDATE member SET last_otp=? WHERE id=? AND last_otp<?",
                    (step, u["id"], step),
                ).rowcount,
                "کد مصرف شده است.",
                401,
            )
        c.execute(
            "INSERT INTO owner_check VALUES(?,?) ON CONFLICT(session_key) DO UPDATE SET verified=excluded.verified",
            (sid(request), now()),
        )
        shop.audit(c, u["id"], "reauth", u["id"])
    return {"ok": True}


import retention

retention.install(sid, confirm_owner_password)
management.install(confirm_owner_password)
shop.install(app, current)


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "اطلاعات تکراری یا ناسازگار است."}, 409)


@app.get("/health")
def health():
    with conn() as c:
        c.execute("SELECT 1 FROM sale LIMIT 1")
    return {"ok": True}


@app.get("/design/{name}")
def shared_design(name: str):
    shop.check(
        name
        in (
            "brand.png",
            "brand.webp",
            "fonts.css",
            "access.css",
            "app.css",
            "theme.css",
            "patch.css",
        ),
        "یافت نشد.",
        404,
    )
    kinds = {".png": "image/png", ".webp": "image/webp"}
    return Response(
        (ROOT.parent / "frontend" / name).read_bytes(),
        media_type=next((m for e, m in kinds.items() if name.endswith(e)), "text/css"),
    )


@app.get("/ui/{name}")
def assets(name: str, request: Request):
    with conn() as c:
        current(
            c,
            request,
            "admin" if name in ("owner.js", "reports.js", "bots.js") else "approved",
        )
    shop.check(
        name
        in ("api.js", "receipt.js", "member.js", "owner.js", "reports.js", "bots.js"),
        "یافت نشد.",
        404,
    )
    return Response(
        (ROOT.parent / "frontend" / name).read_bytes(), media_type="text/javascript"
    )


def manage_owner(reset=False):
    from database import pg

    with conn(True) as db:
        if pg:
            db.execute("SELECT pg_advisory_xact_lock(752314)").fetchone()
        owner = db.execute("SELECT id, username FROM member WHERE role='admin'").fetchone()
        if owner and not reset:
            print("Owner username:", owner["username"])
            return
        if reset and not owner:
            raise SystemExit("Create an owner first.")
        username = owner["username"] if owner else "owner_" + secrets.token_hex(5)
        password = secrets.token_urlsafe(24)
        if reset:
            db.execute("UPDATE member SET password=? WHERE id=?", (hasher.hash(password), owner["id"]))
            db.execute("DELETE FROM session WHERE uid=?", (owner["id"],))
        else:
            data = Signup(username=username, password=password, fullName="مدیر فونیکس")
            create(db, data, secrets.token_hex(16), hasher.hash(password), True)
    print("Owner username:", username)
    print("Owner password (save it now):", password)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] in (["--generate"], ["--reset"]):
        if not sys.stdout.isatty():
            raise SystemExit("Open an interactive terminal to manage owner credentials.")
        manage_owner(sys.argv[1] == "--reset")
        raise SystemExit(0)

    from getpass import getpass

    english = os.getenv("PV_CLI_LANG") == "en"
    from pydantic import ValidationError

    try:
        while True:
            username = input("Owner username: " if english else "نام کاربری مالک ").strip()
            if re.fullmatch(USERNAME_PATTERN, username):
                break
            print("Use 3-48 ASCII letters, digits, dots, underscores or hyphens."
                  if english else "نام کاربری باید شامل ۳ تا ۴۸ حرف انگلیسی، عدد، نقطه، خط تیره یا زیرخط باشد.")
        while True:
            password = getpass("Owner password (12-128 characters): " if english else "رمز مالک (۱۲ تا ۱۲۸ نویسه) ")
            try:
                d = Signup(username=username, password=password, fullName="مدیر فونیکس")
                break
            except ValidationError:
                print("Enter a valid password of 12-128 characters."
                      if english else "رمز معتبری با ۱۲ تا ۱۲۸ نویسه وارد کنید.")
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("Cancelled." if english else "لغو شد.") from None
    salt = secrets.token_hex(16)
    with conn(True) as db:
        if db.execute("SELECT 1 FROM member WHERE role='admin'").fetchone():
            raise SystemExit("An owner already exists." if english else "مالک پیش‌تر ساخته شده است.")
        create(db, d, salt, hasher.hash(d.password), True)
    print("Owner created." if english else "مالک ساخته شد.")
