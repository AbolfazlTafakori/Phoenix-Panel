"""Private membership and Telegram gate. No static file mount, debug or public docs."""

import base64, collections
import hashlib
import hmac
import os
import re
import secrets

import time

from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
import json
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask, BackgroundTasks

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


import words, shop, bots, bot_selection, salesbot, adminbot, care, club, clubbot, growth, perks, perkbot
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
        # Banks send their visitors and news here; nothing they say is taken as said.
        back = request.url.path.startswith("/pay/back/")
        if not back and request.url.path not in ("/bot/sales", "/bot/backup", "/pay/resid"):
            if (
                request.headers.get("origin") != ORIGIN
                or request.headers.get("x-pv") != "1"
            ):
                return Response(status_code=403)
        media = request.url.path == "/api/v1/admin/media"
        restore = request.url.path == "/api/v1/admin/backup/restore"
        upload = request.url.path == "/api/v1/proof" or media or restore
        kind = request.headers.get("content-type", "").split(";")[0]
        if kind != ("multipart/form-data" if upload else "application/json") and not (back and kind == "application/x-www-form-urlencoded"):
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
    if path not in ("/", "/app"):
        # Those two name who may frame them (Telegram's web client) in their own policy.
        out.headers["X-Frame-Options"] = "DENY"
    out.headers.update(
        {
            "X-Request-ID": secrets.token_hex(12),
            "Cache-Control": "no-store, private",
            "Vary": "Cookie",
            "X-Content-Type-Options": "nosniff",
            # Some gateways let in only who comes from the shop's own address.
            "Referrer-Policy": "origin" if path.startswith("/pay/go/") else "no-referrer",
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
    ref: str = Field(default="", max_length=40)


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


def enter(c, req, response, uid, framed=False, keep=False):
    key = secrets.token_urlsafe(32)
    c.execute("DELETE FROM session WHERE (key=? AND ?=0) OR expires<=?", (sid(req), int(keep), now()))
    c.execute("INSERT INTO session VALUES(?,?,?)", (digest(key), uid, now() + ttl))
    if c.execute(
        "SELECT id FROM member WHERE id=? AND role='admin'", (uid,)
    ).fetchone():
        c.execute("INSERT INTO owner_check VALUES(?,?)", (digest(key), now()))
    remember(req, response, COOKIE, key, framed)
    return {"ok": True}


FRAME = "__Host-pvframe"
# The owner's own session, set aside while they look at the site as a customer.
DESK = "__Host-pvdesk" if SECURE else "pv_desk"


def remember(req, response, name, key, framed=False):
    # In Telegram's web client the site is a frame, where a strict cookie is never sent.
    # Partitioned keeps that one inside Telegram; POSTs are held to our own origin anyway.
    framed = SECURE and (framed or req.cookies.get(FRAME) == "1")
    response.set_cookie(
        name, key, secure=SECURE, httponly=True, samesite="none" if framed else "strict", max_age=ttl if key else 0
    )
    if framed:
        partition(response)


def partition(response):
    """Python before 3.14 cannot write this attribute itself."""
    name, value = response.raw_headers[-1]
    response.raw_headers[-1] = (name, value + b"; Partitioned")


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
            inviter = d.ref and next((r["id"] for r in c.execute(
                "SELECT id FROM member WHERE role='user' AND status='approved'") if salesbot.short(r["id"]) == d.ref), None)
            if inviter:
                c.execute("UPDATE member SET inviter=? WHERE id=?", (inviter, uid))
                shop.notify(c, inviter, "🎉 زیرمجموعهٔ تازه\n\nیک نفر با لینک شما ثبت‌نام کرد.")
            shop.check(inviter or not growth.load(c).invited, "ثبت‌نام فقط با لینک دعوت ممکن است؛ لینک را از یکی از مشتری‌ها بگیرید.")
            shop.tell_owner(c, f"👤 درخواست عضویت تازه\n\n👤 نام: {d.fullName.strip()}\n🔑 نام کاربری: {d.username.lower()}", ("👤 بررسی درخواست", "m", uid), room="join")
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
        c.execute("DELETE FROM session WHERE key IN (?,?)", (sid(request), digest(request.cookies.get(DESK, ""))))
    response.delete_cookie(COOKIE, secure=SECURE, httponly=True, samesite="strict")
    if request.cookies.get(DESK):
        response.delete_cookie(DESK, secure=SECURE, httponly=True, samesite="strict")
    return {"ok": True}


@app.post("/admin/decision")
def decide(d: Decision, request: Request):
    with conn(True) as c:
        admin = current(c, request, "admin")
        management.judge(c, admin["id"], d.uid, d.status, d.previous)
    return {"ok": True}


def linked(c, u):
    BOT = bots.sales(c)[0]
    return bool(
        BOT
        and u
        and u["status"] == "approved"
        and u["role"] == "user"
        and u["peer"]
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
    mini = (ROOT.parent / "frontend/miniapp.js").read_text("utf8")
    template = template.replace(
        "</head>", f'<script nonce="%%NONCE%%">{mini}</script></head>', 1)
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
    policy = f"default-src 'none'; script-src 'nonce-{nonce}' 'strict-dynamic'; img-src data: 'self' blob: https:; media-src 'self' blob: https:; frame-src {embeds}; style-src 'self' 'unsafe-inline'; font-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors {TELEGRAM_WEB}"
    return HTMLResponse(content, headers={"Content-Security-Policy": policy})


def opened_by(c, data):
    """The Telegram user whose mini app window sent this, by the signature made with our bot's token."""
    row = bots.get(c, "sales")
    fields = dict(parse_qsl(data, keep_blank_values=True))
    given = fields.pop("hash", "")
    shop.check(row and row["token"] and given, "ورود از تلگرام در دسترس نیست.", 403)
    lines = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bots.client(row).token.encode(), hashlib.sha256).digest()
    ours = hmac.new(secret, lines.encode(), hashlib.sha256).hexdigest()
    shop.check(hmac.compare_digest(ours.encode(), given.encode()), "ورود از تلگرام معتبر نیست.", 403)
    try:
        at, peer = int(fields["auth_date"]), json.loads(fields["user"])["id"]
    except (KeyError, ValueError, TypeError):
        shop.check(False, "ورود از تلگرام معتبر نیست.", 403)
    shop.check(-60 <= now() - at <= 3600 and type(peer) == int and 0 < peer < 2**52, "پنجره را دوباره باز کنید.", 403)
    return str(peer)


class Opened(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data: str = Field(max_length=6000)
    framed: bool = False
    desk: bool = False


@app.get("/app")
def mini_app():
    nonce = secrets.token_urlsafe(24)
    policy = (f"default-src 'none'; script-src 'nonce-{nonce}'; img-src 'self'; style-src 'self' 'unsafe-inline'; "
              f"font-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors {TELEGRAM_WEB}")
    return HTMLResponse((ROOT / "miniapp.html").read_text(encoding="utf-8").replace("%%NONCE%%", nonce),
                        headers={"Content-Security-Policy": policy})


@app.post("/account/telegram")
def telegram_login(d: Opened, request: Request, response: Response):
    """Sign a linked member in. The owner still signs in with the password: a Telegram
    account alone must not open the management panel."""
    with conn(True) as c:
        peer = opened_by(c, d.data)
        owner = peer == bots.sales(c)[2]
        if owner:
            member = owner_opens(c, request, response, d)
        else:
            member = permitted_peer(c, peer)
            if member:
                enter(c, request, response, member["id"], d.framed)
    if d.framed and SECURE:
        response.set_cookie(FRAME, "1", secure=True, httponly=True, samesite="none", max_age=86400)
        partition(response)
    return {"signed": bool(member), "owner": owner}


def owner_opens(c, request, response, d):
    """From the owner's menu only the panel opens, never a customer's page: with the session
    they have, or else at its password. From the customers' menu, their own account opens."""
    u = current(c, request, "optional")
    admin = bool(u) and u["role"] == "admin"
    if d.desk:
        if admin:
            return True
        c.execute("DELETE FROM session WHERE key=?", (sid(request),))
        aside = request.cookies.get(DESK, "")
        valid = aside and c.execute("""SELECT 1 FROM session s JOIN member m ON m.id=s.uid
            WHERE s.key=? AND s.expires>? AND m.role='admin' AND m.status='approved'""", (digest(aside), now())).fetchone()
        remember(request, response, COOKIE, aside if valid else "", d.framed)
        return bool(valid)
    mine = club.shopper(c)
    if mine and (not u or u["id"] != mine):
        if admin:
            remember(request, response, DESK, request.cookies[COOKIE], d.framed)
        enter(c, request, response, mine, d.framed, keep=admin)
    return bool(mine)


@app.post("/pair/telegram")
def pair_opened(d: Opened, request: Request):
    """Link the account signed in inside the mini app to the Telegram that opened it."""
    with conn(True) as c:
        u = customer(c, request)
        peer = opened_by(c, d.data)
        attach(c, u, peer)
    return {"ok": True}


def attach(c, u, peer):
    BOT, _, OWNER = bots.sales(c)
    if peer == OWNER or linked(c, u):
        raise HTTPException(409, "درخواست اتصال معتبر نیست.")
    if c.execute("SELECT 1 FROM member WHERE bot=? AND peer=? AND id<>?", (BOT, peer, u["id"])).fetchone():
        raise HTTPException(409, "این تلگرام به حساب دیگری وصل است.")
    c.execute("DELETE FROM pairing WHERE uid=?", (u["id"],))
    c.execute("UPDATE member SET peer=?,bot=?,linkedAt=?,alerts=1 WHERE id=?", (peer, BOT, now(), u["id"]))
    shop.notify(c, u["id"], words.say(c, "linked"))


TELEGRAM_WEB = "https://web.telegram.org"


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
                "UPDATE member SET peer=?,bot=?,linkedAt=?,alerts=1 WHERE id=?",
                (d.peer, BOT, now(), u["id"]),
            )
        except IntegrityError:
            raise HTTPException(409, "شناسه قابل اتصال نیست.")
        shop.notify(c, u["id"], words.say(c, "linked"))
    return {"ok": True}


@app.post("/pair/remove")
def disconnect(request: Request):
    with conn(True) as c:
        u = customer(c, request)
        shop.check(u["peer"] != bots.sales(c)[2], "این حساب، حساب خرید مدیر است و به تلگرام او وصل می‌ماند.", 409)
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


def person(user, chat):
    """The id of a human writing in their own private chat with the bot, else None."""
    if not isinstance(user, dict) or not isinstance(chat, dict):
        return None
    id = user.get("id")
    if (
        user.get("is_bot") is not False
        or type(id) != int
        or not 0 < id < 2**52
        or chat.get("type") != "private"
        or type(chat.get("id")) != int
        or chat["id"] != id
    ):
        return None
    return id


def pressed(query):
    """(who, message to change, event) of a button press."""
    msg = query.get("message") if isinstance(query, dict) else None
    data = query.get("data") if msg else None
    if not isinstance(msg, dict) or not isinstance(data, str) or not 0 < len(data) <= 64:
        return None, None, None
    fresh = data.startswith("+")
    edit = None if fresh or type(msg.get("message_id")) != int else msg["message_id"]
    told = msg.get("text")
    return person(query.get("from"), msg.get("chat")), edit, {
        "data": data.lstrip("+"), "told": salesbot.unaired(told) if isinstance(told, str) else ""}


def written(msg):
    """(who, event) of a typed message or a receipt photo."""
    if not isinstance(msg, dict) or "sender_chat" in msg or "via_bot" in msg:
        return None, None
    told = msg.get("reply_to_message")
    told = told.get("text") if isinstance(told, dict) else None
    event = {"told": salesbot.unaired(told) if isinstance(told, str) else ""}
    photo = msg.get("photo")
    if isinstance(photo, list) and photo and isinstance(photo[-1], dict) and isinstance(photo[-1].get("file_id"), str):
        # Bank apps' receipts are often forwarded, so a photo may be.
        caption = msg.get("caption")
        event.update(photo=photo[-1]["file_id"], text=caption[:180] if isinstance(caption, str) else "")
    else:
        text = msg.get("text")
        event["text"] = text if isinstance(text, str) else ""
        # What a customer has no reason to send; the owner may pass it on to others.
        event["odd"] = not isinstance(text, str) or len(text) > 2000 or "forward_origin" in msg
        event["odd"] &= "successful_payment" not in msg
        contact, file = msg.get("contact"), msg.get("document")
        if isinstance(contact, dict) and contact.get("user_id") == (msg.get("from") or {}).get("id"):
            event.update(contact=contact, odd=False)
        if isinstance(file, dict) and isinstance(file.get("file_id"), str):
            event["file"] = file["file_id"]
    if type(msg.get("message_id")) == int:
        said = msg.get("text") or msg.get("caption")
        event.update(id=msg["message_id"], forwarded="forward_origin" in msg, said=said if isinstance(said, str) else "")
    return person(msg.get("from"), msg.get("chat")), event


def fetch_photo(row):
    def download(file_id):
        import io
        from types import SimpleNamespace

        try:
            blob = bots.client(row).download(file_id)
        except bots.Unavailable:
            raise HTTPException(502, "عکس از تلگرام دریافت نشد؛ دوباره بفرستید.")
        return shop.image_bytes(SimpleNamespace(file=io.BytesIO(blob)))

    return download


def sales_update(c, update, later):
    """The reply to an update, or None. No Telegram method (including chat action or
    callback) until authorization; what must follow the reply goes into `later`."""
    c.lightly()
    BOT, _, OWNER = bots.sales(c)
    if not isinstance(update, dict) or not BOT:
        return
    update_id, edit = update.get("update_id"), None
    if type(update_id) != int or update_id < 0:
        return
    if isinstance(update.get("pre_checkout_query"), dict):
        return care.star_check(c, update["pre_checkout_query"])
    if "callback_query" in update:
        recipient, edit, event = pressed(update["callback_query"])
    else:
        recipient, event = written(update.get("message"))
    if not recipient:
        return
    sender = str(recipient)
    if event.get("odd") and not (sender == OWNER and adminbot.takes_anything(c, event) or event.get("file") and (
            sender == OWNER or sender in growth.load(c).helpers) and adminbot.takes_file(c, event, None if sender == OWNER else sender)):
        return
    if not c.execute(
        "INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING",
        (f"{BOT}/{update_id}", now()),
    ).rowcount:
        return
    paid = (update.get("message") or {}).get("successful_payment") if isinstance(update.get("message"), dict) else None
    if isinstance(paid, dict):
        return care.star_paid(c, paid)
    row = bots.get(c, "sales")
    if sender != OWNER and hurried(sender):
        # Said once in a while, and only to somebody the bot talks to.
        if time.monotonic() - slowed.get(sender, -60) < 60 or not permitted_peer(c, sender):
            return
        slowed[sender] = time.monotonic()
        return dict(salesbot.message(recipient, (salesbot.oops("خیلی تند می‌زنید؛ ده ثانیه صبر کنید و دوباره ادامه دهید."), [[salesbot.HOME]])), method="sendMessage")

    def show(screen):
        if not screen:
            return None
        out = salesbot.message(recipient, screen, salesbot.icons(row))
        if edit is None or isinstance(screen[1], (str, dict)):
            return dict(out, method="sendMessage")
        return dict(out, method="editMessageText", message_id=edit)

    if sender == OWNER and event.get("photo") and not shops(c):
        adminbot.takes_anything(c, event)
    if sender == OWNER and buying(c, event):
        uid = club.shopper(c)
        if uid:
            return show(as_member(c, uid, event, row, later, salesbot.for_owner))
    helper = sender != OWNER and sender in growth.load(c).helpers
    if sender == OWNER or helper:
        admin = c.execute("SELECT id FROM member WHERE role='admin' AND status='approved'").fetchone()
        if not admin or not (event.get("text") or event.get("data") or event.get("photo") or event.get("odd")):
            return
        if event.get("file") and adminbot.takes_file(c, event, sender if helper else None):
            try:
                event.update(text=bots.client(row).download(event["file"], 1_000_000).decode("utf-8-sig"), odd=False)
            except (bots.Unavailable, UnicodeDecodeError):
                return show((salesbot.oops("این فایل خوانده نشد؛ فایل متنی کوچک‌تر از یک مگابایت بفرستید."), [[adminbot.HOME]]))
        screen = adminbot.owner(c, admin["id"], event, ORIGIN, later, sender if helper else None)
        return show(screen) if screen else None
    # A long message is only ever an answer to our own question.
    if len(event.get("text") or "") > 180 and "#support" not in event.get("told", "") and not clubbot.tagged(event.get("told")):
        return
    if shop.settings(c).get("maintenance"):
        return
    token = re.fullmatch(r"/start ([A-Za-z0-9_-]{43})", event.get("text", ""))
    if token:
        member = permitted_peer(c, sender)
        if member:
            return show(salesbot.home(c, member["id"], ORIGIN))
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
            return show((
                "✅ <b>شناسهٔ شما دریافت شد.</b>\n\nبه صفحهٔ سایت برگردید و اتصال را تأیید کنید.",
                [[("🌐 بازگشت به سایت", ORIGIN, "primary")]]))
        return
    # The bot answers only an approved member whose Telegram is linked; anyone
    # else (not approved, not linked) gets no reply at all.
    member = permitted_peer(c, sender)
    if not member:
        return
    uid = member["id"]
    if perks.unverified(c, uid) and not salesbot.open_to_all(event):
        screen = perkbot.phoned(c, uid, event["contact"], sender) if event.get("contact") else perkbot.phone_ask(c)
        if "remove_keyboard" in screen[1]:
            front = salesbot.home(c, uid, ORIGIN)
            later.append(lambda: bots.deliver(row, sender, front))
        # A keyboard cannot be put under a message that is there already.
        edit = None
        return show(screen)
    if not salesbot.open_to_all(event):
        missing = growth.outside(c, row, sender)
        if missing:
            return show(salesbot.locked(c, missing, event))
    return show(as_member(c, uid, event, row, later))


presses, slowed = {}, {}


def hurried(sender, most=30, seconds=10):
    """Whether this person is flooding the bot; what they send then is dropped unanswered."""
    at = time.monotonic()
    if len(presses) > 5000:
        presses.clear()
        slowed.clear()
    mine = presses.setdefault(sender, collections.deque(maxlen=most))
    full = len(mine) == most and at - mine[0] < seconds
    if not full:
        mine.append(at)
    return full


def as_member(c, uid, event, row, later, turn=lambda screen: screen):
    direct = re.fullmatch(r"/start p_([0-9a-f]{8})", event.get("text", "").strip())
    if direct:
        event = {"data": f"p:{direct[1]}:-", "told": ""}
    try:
        choice = bot_selection.command(c, uid, event.get("text", ""), ORIGIN)
    except HTTPException as error:
        choice = error.detail
    screen = ((salesbot.esc(choice), [[salesbot.HOME]]) if choice
              else salesbot.member(c, uid, event, ORIGIN, fetch_photo(row), later))
    if screen and not growth.load(c).miniapp:
        screen = salesbot.outside_app(screen)
    return turn(screen) if screen else None


def shops(c):
    return bool(c.execute("SELECT 1 FROM updates WHERE id='owner/shops'").fetchone())


def buying(c, event):
    """Whether the owner is at the shop, as any customer, or at their own menu. A button says so
    itself (see salesbot.for_owner); what is typed belongs to where the last button was."""
    data, text = event.get("data"), event.get("text", "").strip()
    if data:
        shopping = data.startswith("~")
        event["data"] = data.removeprefix("~") or "h"
    elif text.split(" ")[0] in ("/start", "/menu"):
        shopping = True
    elif text == "/admin" or text in adminbot.COMMANDS:
        shopping = False
    else:
        return shops(c)
    c.execute("DELETE FROM updates WHERE id='owner/shops'")
    if shopping:
        c.execute("INSERT INTO updates VALUES('owner/shops',?)", (now(),))
    return shopping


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
        later = []
        result = sales_update(c, update, later)
        if result is None and not later:
            return Response(status_code=200)
        query, row = update.get("callback_query"), bots.get(c, "sales")
    # The new screen is the reply itself; this only stops the button's spinner.
    done = BackgroundTasks([BackgroundTask(bots.pressed, row, query.get("id"))] if query else [])
    for task in later:
        done.add_task(task)
    return JSONResponse(result, background=done) if result else Response(status_code=200, background=done)


PAY_POLICY = {"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"}


@app.get("/pay/go/{id}")
def pay_go(id: str):
    import gateways

    with conn() as c:
        return HTMLResponse(gateways.leave(c, id), headers=PAY_POLICY)


@app.api_route("/pay/back/{provider}/{id}", methods=["GET", "POST"])
async def pay_back(provider: str, id: str, request: Request):
    import gateways
    from starlette.concurrency import run_in_threadpool

    got = dict(parse_qsl(request.url.query, max_num_fields=60)) if len(request.url.query) < 4000 else {}
    if request.method == "POST":
        raw = (await request.body()).decode("utf-8", "replace")
        try:
            sent = json.loads(raw) if raw.lstrip().startswith("{") else dict(parse_qsl(raw, max_num_fields=60))
        except ValueError:
            sent = {}
        got.update(sent)
    got = {k: str(v)[:300] for k, v in got.items() if isinstance(v, (str, int, float))}

    def work():
        paid = gateways.settle(id, got, provider)
        with conn() as c:
            row = bots.get(c, "sales")
        return gateways.arrived(paid, row["username"] if row else "")

    return HTMLResponse(await run_in_threadpool(work), headers=PAY_POLICY)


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
                notify(c, r["uid"], "✅ پرداخت شما تأیید شد\n\n💳 روش: درگاه آنلاین")
                if not allocate(c, order_ref):
                    shop.tell_owner(c, shop.WAITING.format(order_ref), ("📦 دیدن سفارش", "i", order_ref))
            elif r["state"] == "expired":
                shop.tell_owner(c, "⚠️ پرداخت دیرهنگام در درگاه\n\n🧾 سفارش: " + order_ref + "\nمشتری بعد از پایان مهلت پرداخت کرده است؛ دستی رسیدگی کنید.",
                                ("🧾 دیدن سفارش", "i", order_ref))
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
    if name.startswith("brand") or name == "patch.css":
        with conn() as c:
            kept = c.execute("SELECT body FROM resource WHERE kind='logo' AND id='main'").fetchone()
        if kept and name == "patch.css":
            # Ours is drawn in one colour and tinted; the owner's keeps its own.
            css = (ROOT.parent / "frontend" / name).read_text(encoding="utf-8")
            return Response(css + "\n.pvLogo img,.brand img,.ops .brand img,.brand-mark img,.orbit img{filter:none!important}\n", media_type="text/css")
        if kept:
            data = base64.b64decode(json.loads(kept[0])["data"])
            return Response(data, media_type="image/png" if data[:4] == b"\x89PNG" else "image/jpeg" if data[:2] == b"\xff\xd8" else "image/webp")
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
