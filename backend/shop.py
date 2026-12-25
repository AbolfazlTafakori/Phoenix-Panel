import hashlib, io, json, os, secrets, time
from decimal import Decimal, ROUND_UP
from typing import Literal
from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Request, Response, UploadFile, Form
from pydantic import BaseModel, ConfigDict, Field
from database import conn, pg
import chains
import words

router = APIRouter(prefix="/api/v1")
lock = " FOR UPDATE" if pg else ""


def now():
    return int(time.time())


def key():
    return secrets.token_hex(16)


def check(condition, message="درخواست معتبر نیست یا وضعیت تغییر کرده است.", status=409):
    if not condition:
        raise HTTPException(status, message)


def cipher():
    check(os.getenv("PV_KEY"), "کلید سرویس پیکربندی نشده است.", 503)
    return Fernet(os.environ["PV_KEY"])


def audit(c, actor, action, subject):
    event_id = key()
    c.execute(
        "INSERT INTO audit VALUES(?,?,?,?,?)", (event_id, actor, action, subject, now())
    )
    if action in (
        "approve",
        "reject",
        "revoke",
        "deliver",
        "allocate",
        "service",
    ) and settings(c).get("webhook"):
        from webhooks import identity

        target = identity()
        if target:
            payload = {
                "target": target,
                "event": {
                    "id": event_id,
                    "action": action,
                    "subject": subject,
                    "at": now(),
                },
            }
            c.execute(
                "INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)",
                (event_id, "webhook", json.dumps(payload), now()),
            )


def notify(c, uid, message, id=None, **extra):
    """With an id of its own a message is written only once; False when it was already.
    What else the worker must know of it (see worker.show) goes in `extra`."""
    id = id or key()
    if not c.execute(
        "INSERT INTO notice(id,uid,body,created) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
        (id, uid, message, now()),
    ).rowcount:
        return False
    push(c, uid, id, body=message, **extra)
    return True


def to_place(c, place, message):
    """Into a channel or group of the owner's, as the worker finds time."""
    bot = c.execute("SELECT identity FROM bots WHERE kind='sales'").fetchone()
    if bot and bot["identity"]:
        c.execute("INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)",
                  ("owner/" + key(), "owner", json.dumps({"bot": bot["identity"], "body": message, "buttons": (), "to": place}), now()))


def push(c, uid, id, **what):
    """To this member's Telegram only, when it is linked."""
    user = c.execute(
        """SELECT id AS uid,peer,bot,linkedAt FROM member WHERE id=? AND status='approved'
                   AND role='user' AND alerts=1 AND peer IS NOT NULL""",
        (uid,),
    ).fetchone()
    if user:
        c.execute(
            "INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)",
            (id, "alert", json.dumps(dict(user, **{k: v for k, v in what.items() if v})), now()),
        )


WAITING = "📦 سفارش منتظر تحویل شماست\n\n🧾 سفارش: {}\n💳 پرداخت آن انجام شده است."


def tell_owner(c, message, *buttons, room="order"):
    """A Telegram message to the owner through the sales bot, when one is connected.
    A button is (label, owner's menu action); kinds of ids are shortened by the bot.
    `room` is the kind of news, which may have a group of its own (club.ROOMS)."""
    bot = c.execute("SELECT identity FROM bots WHERE kind='sales'").fetchone()
    if bot and bot["identity"]:
        import club

        # One job each: a helper who blocked the bot must not keep the news from the owner.
        for to, theirs in [(None, buttons), *club.listeners(c, buttons, room)]:
            c.execute(
                "INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)",
                ("owner/" + key(), "owner", json.dumps(
                    {"bot": bot["identity"], "body": message, "buttons": theirs, **({"to": to} if to else {})}), now()),
            )


def resource(c, kind, id):
    row = c.execute(
        "SELECT body FROM resource WHERE kind=? AND id=? AND enabled=1", (kind, id)
    ).fetchone()
    check(row, "گزینه در دسترس نیست.")
    value = json.loads(row["body"])
    if kind == "plan" and value.get("type_id"):
        parent = resource(c, "type", value["type_id"])
        check(parent["category"] == value["category"])
    return value


def settings(c):
    return c.once("resource", "settings", lambda: read_settings(c))


def read_settings(c):
    row = c.execute(
        "SELECT body FROM resource WHERE kind='settings' AND id='main'"
    ).fetchone()
    return json.loads(row["body"]) if row else {}


def wallet(c, uid, delta, ref, actor, reason):
    check(
        c.execute(
            "UPDATE member SET balance=balance+? WHERE id=? AND balance+?>=0 AND role='user' AND status='approved'",
            (delta, uid, delta),
        ).rowcount,
        "موجودی یا وضعیت حساب مناسب نیست.",
    )
    c.execute(
        "INSERT INTO ledger VALUES(?,?,?,?,?,?)",
        (ref, uid, delta, actor, reason, now()),
    )


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=4000)


class Resource(Input):
    kind: Literal["type", "plan", "coupon", "lesson", "card", "crypto", "settings"]
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,60}$")
    title: str = Field(min_length=1, max_length=150)
    version: int = Field(default=0, ge=0)
    type_id: str = Field(default="", max_length=60)
    steps: str = ""
    target: Literal[
        "", "home", "hub", "orders", "config", "panel", "renew-config", "renew-panel"
    ] = ""
    color: str = Field(default="#FF0000", pattern=r"^#[0-9A-Fa-f]{6}$")
    enabled: bool = True
    username_template: str = Field(default="", max_length=120)
    video: str = Field(default="", max_length=500)
    category: Literal["config", "panel"] = "config"
    # Reseller panel metering: "traffic" sells a TB quota (unlimited users),
    # "users" sells a consumable client-count ceiling (unlimited traffic, no
    # expiry), "time" sells monthly seats (unlimited traffic, renewed by time).
    # user_mode maps to W-UI: "open" (seats at once) or "consumable" (units
    # spent). sale_max_days caps each customer's term (0 = no cap).
    reseller_meter: Literal["traffic", "users", "time"] = "traffic"
    user_mode: Literal["open", "consumable"] = "open"
    sale_max_days: int = Field(default=0, ge=0, le=3650)
    # Config plans: sell unlimited volume (W-UI quota 0) and set how many
    # devices one config may connect at once.
    unlimited_traffic: bool = False
    device_limit: int = Field(default=1, ge=1, le=50)
    on_first: bool = False  # the days begin with the first connection
    public: bool = False  # a coupon every customer finds in the bot
    # Service-type feature chips and a highlighted notice on the catalogue.
    features: list[str] = Field(default_factory=list, max_length=20)
    important_notice: str = Field(default="", max_length=600)
    price: int = Field(default=0, ge=0, le=10**14)
    user_limit: int = Field(default=0, ge=0, le=1000000)
    days: int = Field(default=30, ge=0, le=3650)
    gb: int = Field(default=1, gt=0, le=10**6)
    percent: int = Field(default=0, ge=0, le=100)
    limit: int = Field(default=1, gt=0, le=10**7)
    each: int = Field(default=0, ge=0, le=1000)  # of a coupon, by one person; 0 is no limit
    agents: bool = False  # a coupon or a plan for resellers only
    after: str = Field(default="", max_length=600)  # what buyers of this plan are told with it
    cap: int = Field(default=0, ge=0, le=10**7)  # how many of this plan may be sold; 0 is no limit
    usd: int = Field(default=0, ge=0, le=10**9)  # its price in cents, where the owner has set one apart from the rate
    cards: list[str] = Field(default_factory=list, max_length=20)  # the only bank cards this plan is paid to; none is all
    # Of a card or a coin: what it is offered for, and a cashback in place of the common one.
    buy: bool = True
    fill: bool = True
    cashback: int = Field(default=0, ge=0, le=50)
    cashback_min: int = Field(default=0, ge=0, le=10**12)
    body: str = ""
    destination: str = Field(default="", max_length=200)
    network: str = ""
    precision: int = Field(default=6, ge=0, le=18)
    rules: str = "1"
    registration: bool = True
    sales: bool = True
    auto: bool = False
    unique_price: bool = True
    webhook: bool = False
    observe: bool = False
    asset: str = ""
    confirmations: int = Field(default=12, ge=1, le=50000)
    warn: int = Field(default=5, ge=1, le=90)
    usage: int = Field(default=80, ge=1, le=100)
    announcement: str = Field(default="", max_length=500)
    priority: Literal["info", "warning", "critical"] = "info"
    position: int = Field(default=0, ge=0, le=100000)
    section: str = ""
    faq: str = ""
    tag: str = ""
    old_price: int = Field(default=0, ge=0, le=10**14)
    maintenance: bool = False
    # A coin the shop knows (chains.COINS); empty is a wallet the owner prices and
    # confirms by hand. markup: percent taken off the live rate against swings.
    coin: str = Field(default="", max_length=20)
    live: bool = False
    markup: int = Field(default=0, ge=0, le=30)
    verify: bool = False


class Quote(Input):
    plan: str
    service: str | None = None
    method: Literal["wallet", "card", "crypto", "gateway", "stars"]
    destination: str = ""
    coupon: str = ""
    rules: str
    idem: str = Field(min_length=12, max_length=100)


class Decision(Input):
    action: Literal["approve", "reject", "revoke", "deliver"]
    reason: str = ""
    credential: str = ""
    refund: bool = False
    private_note: str = ""
    reconciled: bool = False


class Credit(Input):
    uid: str
    delta: int = Field(ge=-(10**14), le=10**14)
    reason: str = Field(min_length=1)
    idem: str = Field(min_length=12, max_length=100)


class Grant(Input):
    uid: str
    plan: str
    service: str | None = None
    idem: str = Field(min_length=12, max_length=100)


class Assign(Input):
    """A service or reseller panel the owner made elsewhere and hands to a member."""
    uid: str
    kind: Literal["config", "panel"]
    title: str = Field(min_length=1, max_length=150)
    days: int = Field(default=0, ge=0, le=3650)
    gb: float = Field(default=0, ge=0, le=10**6)
    credential: str = Field(min_length=1, max_length=1800)
    type: str = Field(default="", max_length=60)
    idem: str = Field(min_length=12, max_length=100)


class Section(Input):
    type: str = Field(default="", max_length=60)


class Credential(Input):
    credential: str = Field(min_length=1, max_length=1800)


class Edit(Input):
    label: str = Field(max_length=80)
    mute: bool


class Manage(Input):
    # Deltas: positive adds, negative removes. days = time, gb = traffic,
    # users = reseller client ceiling. All applied on the W-UI panel too.
    paused: bool
    days: int = Field(ge=-3650, le=3650)
    gb: float = Field(ge=-1000000, le=1000000)
    users: int = Field(default=0, ge=-1000000, le=1000000)


def service(c, uid, id, write=False):
    row = c.execute(
        "SELECT * FROM service WHERE uid=? AND id=?" + (lock if write else ""),
        (uid, id),
    ).fetchone()
    check(row, "دسترسی ندارید.", 403)
    return row


def compatible(c, uid, id, plan):
    s = service(c, uid, id, True)
    check(not s["paused"] and s["kind"] == plan["category"], "سرویس سازگار نیست.")
    return s


def output(row):
    return {
        **{
            k: row[k]
            for k in (
                "id",
                "amount",
                "state",
                "delivery",
                "expires",
                "created",
                "paid",
                "reason",
                "method",
                "service_id",
                "requested",
                "refunded",
                "review_required",
            )
        },
        "invoice": json.loads(row["snapshot"]),
    }


def expire(c):
    c.execute(
        "UPDATE sale SET state='expired' WHERE state='quoted' AND expires<=?", (now(),)
    )


def actor(c, request, admin=False, write=False):
    user = current(c, request, "admin" if admin else "approved")
    if write:
        user = c.execute(
            "SELECT * FROM member WHERE id=?" + lock, (user["id"],)
        ).fetchone()
    check(
        user["status"] == "approved" and (admin or user["role"] == "user"),
        "دسترسی ندارید.",
        403,
    )
    return user["id"]


KEPT = "cards", "buy", "fill", "cashback", "cashback_min", "on_first", "after", "cap", "agents", "public", "position", "usd"


def kept(c, d):
    """What the bot sets and a form of the site does not send stays as it was."""
    row = c.execute("SELECT body FROM resource WHERE kind=? AND id=?", (d.kind, d.id)).fetchone()
    old = {k: v for k, v in json.loads(row[0]).items() if k in KEPT and k not in d.model_fields_set} if row else {}
    return d.model_copy(update=old)


@router.post("/admin/resources")
def save(d: Resource, request: Request):
    found = {}
    if d.kind == "crypto" and d.coin and d.live:
        with conn() as c:
            actor(c, request, True)
        found = chains.prices()
    with conn(True) as c:
        chains.keep(c, found, now())
        store(c, actor(c, request, True, True), kept(c, d))
        return {"ok": True}


def store(c, uid, d):
    previous = c.execute(
        "SELECT body FROM resource WHERE kind=? AND id=?", (d.kind, d.id)
    ).fetchone()
    check(
        (json.loads(previous[0]).get("version", 0) if previous else 0) == d.version,
        "نسخه تغییر کرده است. صفحه را تازه کنید.",
    )
    check(d.kind != "plan" or d.category == "panel" or d.days > 0,
          "مدت کانفیگ باید مثبت باشد.")
    d.version += 1
    if d.kind == "plan" and d.type_id:
        parent = c.execute(
            "SELECT body FROM resource WHERE kind='type' AND id=?", (d.type_id,)
        ).fetchone()
        check(
            parent and json.loads(parent[0])["category"] == d.category,
            "نوع پلن سازگار نیست.",
        )
    if d.kind == "type" and previous:
        check(
            json.loads(previous[0])["category"] == d.category,
            "دسته نوع موجود قابل تغییر نیست.",
        )
    if d.kind == "card":
        check(d.destination.strip())
    if d.kind == "crypto" and d.coin:
        known = chains.COINS.get(d.coin)
        check(known, "رمزارز ناشناخته است.")
        d.destination = d.destination.strip()
        try:
            chains.account(known["chain"], d.destination)
        except ValueError:
            check(False, f"این آدرس، آدرس معتبر شبکهٔ {known['network']} نیست.")
        d.title, d.network, d.asset, d.precision = known["title"], known["network"], known["asset"], known["shown"]
        check(not d.enabled or chains.rate(c, d.model_dump(), now()),
              "نرخ لحظه‌ای این رمزارز الان دریافت نشد؛ کمی بعد دوباره ذخیره کنید یا نرخ دستی بگذارید." if d.live
              else "نرخ هر واحد را وارد کنید.")
    elif d.kind == "crypto":
        check(d.network and d.destination and d.price)
        d.live = d.verify = False
    if d.kind == "settings":
        check(d.id == "main")
        if d.observe:
            from integrations import configured

            check(configured("observer"), "ناظر رمزارز تنظیم نشده است.")
        if d.webhook:
            from webhooks import identity

            check(identity(), "مقصد وب‌هوک تنظیم نشده است.")
        old = settings(c)
        if d.announcement and old.get("announcement") != d.announcement:
            for r in c.execute(
                "SELECT id FROM member WHERE status='approved' AND role='user'"
            ):
                notify(c, r["id"], d.announcement)
    c.execute(
        """INSERT INTO resource VALUES(?,?,?,?) ON CONFLICT(kind,id)
                 DO UPDATE SET body=excluded.body,enabled=excluded.enabled""",
        (d.kind, d.id, d.model_dump_json(), int(d.enabled)),
    )
    if d.kind == "plan" and d.enabled and d.type_id:
        c.execute(
            "UPDATE resource SET enabled=1 WHERE kind='type' AND id=?", (d.type_id,)
        )
    if d.kind == "type" and previous is None:
        from catalog_samples import starter_plans

        for sample in starter_plans(d.id, d.category):
            if d.category == "panel":
                sample.update(days=0, user_limit=0, section=d.title,
                              body=f"{sample['gb']} گیگابایت برای پنل {d.title}",
                              rules="تمدید فقط سهمیه حجم را افزایش می‌دهد.",
                              faq="زمان و تعداد کاربر این پلن نامحدود است.")
            plan = Resource(**sample)
            c.execute("INSERT INTO resource VALUES(?,?,?,?)",
                      ("plan", plan.id, plan.model_dump_json(), 0))
    audit(c, uid, d.kind, d.id)


@router.post("/admin/credit")
def credit(d: Credit, request: Request):
    with conn(True) as c:
        adjust(c, actor(c, request, True, True), d)
        return {"ok": True}


def plan_refused(c, uid, plan):
    """Why this member may not buy this plan, or ""."""
    if plan.get("agents") and not c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()[0]:
        return "این پلن فقط برای همکاران فروش است."
    if plan.get("cap") and sold(c, plan["id"]) >= plan["cap"]:
        return "ظرفیت این پلن پر شده است."
    return ""


def sold(c, plan):
    return c.execute("SELECT count(*) FROM sale WHERE state='approved' AND snapshot LIKE ?", (f'%"id": "{plan}"%',)).fetchone()[0]


def coupon_refused(c, uid, code):
    """Why this member may not use this code, or ""."""
    if code.get("agents") and not c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()[0]:
        return "این کد فقط برای همکاران فروش است."
    import growth

    if not growth.load(c).agent_codes and c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()[0]:
        return "کد تخفیف برای همکاران فروش بسته است؛ تخفیف همکاری شما خودش حساب می‌شود."
    mine = c.execute("SELECT count(*) FROM sale WHERE uid=? AND coupon=? AND state IN ('quoted','pending_review','approved','revoked')",
                     (uid, code["id"])).fetchone()[0]
    return "شما قبلاً از این کد استفاده کرده‌اید." if code.get("each") and mine >= code["each"] else ""


def alone(c, plan, service=None):
    """One new config by itself, which the owner may have closed in favour of several at once."""
    import growth

    check(service or plan["category"] != "config" or not plan.get("price") or growth.load(c).single,
          "این پلن فعلاً فقط به صورت خرید انبوه و در ربات فروخته می‌شود.")


def adjust(c, admin, d):
    ref = "credit/" + d.idem
    old = c.execute("SELECT * FROM ledger WHERE ref=?", (ref,)).fetchone()
    if old:
        check(all(old[k] == getattr(d, k) for k in ("uid", "delta", "reason")))
    else:
        wallet(c, d.uid, d.delta, ref, admin, d.reason)


def extra(low=1, high=999):
    return low + secrets.randbelow(high - low + 1)


def bought(c, service_id):
    """The plan a service was last bought or renewed with; None when it came without one."""
    row = c.execute(
        """SELECT snapshot FROM sale WHERE service_id=? AND state='approved' AND delivery='delivered'
        AND request_hash<>'extra' ORDER BY created DESC,paid DESC LIMIT 1""", (service_id,)).fetchone()
    plan = json.loads(row[0])["plan"] if row else {}
    if not plan or plan["id"] == "manual":
        return None
    # The owner may have moved the plan to another type since.
    current = c.execute("SELECT body FROM resource WHERE kind='plan' AND id=?", (plan["id"],)).fetchone()
    return dict(plan, type_id=(json.loads(current[0]) if current else plan).get("type_id", ""))


def renewal_block(s, last, mapping, panel, plan, manual=False):
    """Why this plan cannot renew this service, or "". `last` is what bought() gave,
    `mapping` where the service lives and `panel` the W-UI panel the plan sells from."""
    if s["kind"] != plan["category"]:
        return "سرویس سازگار نیست."
    if (last or s["type"]) and not manual and (s["type"] or last["type_id"]) != plan.get("type_id", ""):
        return "این سرویس فقط با پلن‌های همان دسته‌بندی خودش تمدید می‌شود."
    if panel or (mapping and mapping["provider"].startswith("wui:")):
        if not (panel and mapping and mapping["provider"] == "wui:" + panel):
            return "پلن تمدید باید از همان پنل سرویس باشد."
        if plan["category"] == "config":
            # Mixing the two would cut off an unlimited service, or sell
            # "unlimited" to one that keeps its old quota.
            endless = s["capacity"] == 0
            if endless != bool(plan.get("unlimited_traffic")):
                return ("حجم این سرویس نامحدود است؛ برای تمدید یک پلن نامحدود انتخاب کنید." if endless
                        else "این سرویس حجمی است؛ برای تمدید یک پلن حجمی انتخاب کنید.")
        else:
            if not mapping["external_id"].startswith("reseller:"):
                return "سرویس قدیمی به مشتری W-UI وصل است؛ پیش از شارژ، اتصال نماینده را بررسی کنید."
            # A renewal adds what the plan is sold by, so it must be what the panel is sold by.
            meter = ("traffic" if s["bytes_per_gb"] != 1
                     else (last or {}).get("reseller_meter") or ("time" if s["ends"] else "users"))
            if plan.get("reseller_meter", "traffic") != meter:
                return "نوع سهمیهٔ این پلن با پنل شما یکی نیست."
    return ""


def section(c, id, kind):
    """A section a service of this kind may be put in; empty is none."""
    row = id and c.execute("SELECT body FROM resource WHERE kind='type' AND id=?", (id,)).fetchone()
    check(not id or row and json.loads(row[0])["category"] == kind, "این دسته‌بندی برای این نوع سرویس نیست.")
    return id


def prepare_plan(c, uid, plan, service=None, manual=False):
    """Resolve a plan's W-UI binding and buyer into its snapshot, and validate a
    renewal target. Shared by customer quotes and owner-side manual grants."""
    binding = c.execute(
        "SELECT panel,tunnel,tunnels FROM wui_plan WHERE plan=?", (plan["id"],)
    ).fetchone()
    if plan["category"] == "panel":
        check(binding, "ابتدا پلن پنل را به ادمین W-UI و سرور نماینده متصل کنید.")
    if binding:
        # buyer_name feeds the plan's optional username template for both
        # config clients and reseller panels.
        plan.update(buyer_name=c.execute(
            "SELECT username FROM member WHERE id=?", (uid,)).fetchone()[0])
        if plan["category"] == "panel":
            from wui import client_for
            check(client_for(c, binding["panel"]).admin,
                  "دسترسی ساخت نماینده برای این پنل تنظیم نشده است.")
            plan.update(wui_reseller=True)
        else:
            theirs = c.execute("SELECT prefix,suffix FROM member WHERE id=?", (uid,)).fetchone()
            plan.update({k: theirs[k] for k in ("prefix", "suffix") if theirs[k]})
        import nodes

        tunnels = nodes.tunnels_of(binding)
        if not service and not manual:
            tunnels = nodes.open_to(c, c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()[0], binding["panel"], tunnels)
            check(tunnels, "سرور این پلن فعلاً فروش تازه ندارد؛ پلن دیگری انتخاب کنید.")
        plan.update(wui_panel=binding["panel"], wui_tunnel=tunnels[0], wui_tunnels=tunnels)
        check(manual or settings(c).get("auto"), "تحویل خودکار این پلن فعال نیست.")
    if service:
        service_row = compatible(c, uid, service, plan)
        previous_panel = c.execute(
            "SELECT provider,external_id FROM provider_service WHERE service_id=?",
            (service,)).fetchone()
        blocked = renewal_block(service_row, bought(c, service), previous_panel,
                                binding["panel"] if binding else None, plan, manual)
        check(not blocked, blocked)
        import growth
        import nodes

        check(manual or nodes.allows(c, "renews", service), "سرور این سرویس تمدید ندارد؛ یک سرویس تازه بخرید.")
        if plan["category"] == "config" and not growth.load(c).stack:
            plan["fresh"] = True  # What is left of the old term and volume is not carried over.
        if binding:
            check(not c.execute(
                "SELECT 1 FROM sale WHERE requested=? AND (state IN ('quoted','pending_review') OR (state='approved' AND delivery!='delivered'))",
                (service,)).fetchone(), "درخواست تمدید قبلی هنوز نهایی نشده است.")
    return plan


@router.post("/quotes")
def quote(d: Quote, request: Request):
    with conn(True) as c:
        return place(c, actor(c, request, write=True), d)


def bill(c, uid, id, base, method, destination, snap, unique):
    """How an order of `base` tomans is paid, written into its snapshot; returns the exact amount."""
    total, filling = base, snap["plan"]["category"] == "wallet" and not snap.get("then")
    if method == "gateway":
        import gateways, resid, httpx

        gate = gateways.one(c, destination or "resid")
        check(gate.enabled and gateways.ready(gate) and (gate.fill if filling else gate.buy), "این درگاه الان فعال نیست؛ روش دیگری انتخاب کنید.", 503)
    if method == "gateway" and gate.id != "resid":
        snap["gateway"] = gateways.begin(c, uid, id, base, gate, snap["plan"])
    elif method == "gateway":
        check(resid.configured(), "درگاه پرداخت تنظیم نشده است.", 503)
        try:
            link = resid.create_payment(
                base * 10, id, os.environ.get("PV_ORIGIN", "") + "/#orders",
                customer_ref=uid)
        except httpx.HTTPError:
            check(False, "اتصال به درگاه پرداخت ناموفق بود.", 502)
        snap["gateway"] = {
            "provider": "resid", "payment_link_id": link["id"], "url": link["url"],
            "total_rial": int(link["total_amount_rial"])}
    elif method == "stars":
        import care, growth

        g = growth.load(c)
        check(g.star_fill if filling else g.star_buy, "این روش الان فعال نیست؛ روش دیگری انتخاب کنید.")
        if g.star_cashback:
            snap["back"] = [g.star_cashback, g.star_cashback_min]
        snap["stars"] = care.invoice(c, id, snap["plan"]["title"], base)
    else:
        dest = resource(c, method, destination)
        snap["destination"] = dest
        check(dest.get("fill" if filling else "buy", True), "این روش الان فعال نیست؛ روش دیگری انتخاب کنید.")
        only = snap["then"].get("cards") if snap.get("then") else snap["plan"].get("cards")
        check(method != "card" or not only or destination in only, "این پلن با این کارت پرداخت نمی‌شود؛ کارت دیگری انتخاب کنید.")
        if dest.get("cashback"):
            snap["back"] = [dest["cashback"], dest.get("cashback_min", 0)]
        if method == "card":
            import partner

            why = partner.no_card(c, uid)
            check(not why, why)
        if method == "card" and unique:
            import growth

            g = growth.load(c)
            low, span = g.card_from, g.card_to - g.card_from + 1
            if pg:
                c.execute("SELECT pg_advisory_xact_lock(70214)")
            taken = {
                r[0]
                for r in c.execute(
                    "SELECT amount FROM sale WHERE method='card' AND state IN ('quoted','pending_review') AND amount BETWEEN ? AND ?",
                    (base + low, base + g.card_to),
                )
            }
            start = extra(low, g.card_to) - low
            total = next((x for i in range(span) if (x := base + low + (start + i) % span) not in taken), None)
            check(total, "مبلغ آزاد وجود ندارد.")
        elif method == "crypto":
            price = snap["rate"] = chains.rate(c, dest, now())
            check(price, "نرخ این رمزارز الان در دسترس نیست؛ کمی بعد دوباره امتحان کنید یا روش دیگری انتخاب کنید.")
            step = Decimal(1).scaleb(-dest["precision"])
            units = (Decimal(base) / price).quantize(step, rounding=ROUND_UP)
            snap["units"] = f"{own_units(c, dest, units, step) if dest.get('coin') else units:f}"
    return total


def own_units(c, dest, units, step):
    """The amount with an ending no other recent order to this wallet has, so that
    a transfer seen by everybody on the chain pays only the order it was meant for."""
    if pg:
        c.execute("SELECT pg_advisory_xact_lock(70215)")
    # One address can be written in more than one way.
    same = lambda d: (d["coin"], chains.account(chains.COINS[d["coin"]]["chain"], d["destination"]))
    taken, mine = set(), same(dest)
    for r in c.execute(
        "SELECT snapshot FROM sale WHERE method='crypto' AND state IN ('quoted','expired','pending_review') AND created>?",
        (now() - 3 * 86400,),
    ):
        old = json.loads(r[0])
        if old["destination"].get("coin") and same(old["destination"]) == mine:
            taken.add(Decimal(old["units"]))
    for most in (99, 9999):
        start = secrets.randbelow(most)
        for i in range(most):
            value = units + step * ((start + i) % most + 1)
            if value not in taken:
                return value
    check(False, "مبلغ آزاد وجود ندارد.")


def deadline(snap):
    import gateways

    kind = gateways.KINDS.get((snap.get("gateway") or {}).get("provider"))
    if kind and kind.slow:
        return now() + 3600
    # Leaving an exchange takes longer than a card transfer.
    return now() + (1800 if (snap.get("destination") or {}).get("coin") else 900)


LEAST = 10_000  # for what a purchase lacks (perks.rest); top-ups have the owner's own limits


def topup(c, uid, amount, method, destination, idem, then=None):
    """An order that fills the wallet. It is paid and approved like any other. `then` is what
    to buy with it at once (see perks.rest)."""
    import growth

    g = growth.load(c)
    check(then or g.fill, "شارژ کیف پول فعلاً بسته است.")
    low, high = (LEAST, 10**10) if then else (g.fill_min, g.fill_max)
    check(low <= amount <= high, f"مبلغ شارژ باید بین {low:,} و {high:,} تومان باشد.")
    check(method in ("gateway", "card", "crypto", "stars"))
    expire(c)
    id, unique = key(), settings(c).get("unique_price", True)
    snap = {"plan": dict(id="topup", category="wallet", title="شارژ کیف پول", price=amount, days=0, gb=0, rules=""),
            "discount": 0, "base": amount, **({"then": then} if then else {})}
    if then:
        snap["plan"]["title"] = "باقی‌ماندهٔ خرید " + then["title"]
    total = bill(c, uid, id, amount, method, destination, snap, unique)
    c.execute(
        """INSERT INTO sale(id,uid,snapshot,amount,coupon,expires,method,state,created,request_hash,idem,unique_price)
        VALUES(?,?,?,?,'',?,?,'quoted',?,?,?,?)""",
        (id, uid, json.dumps(snap), total, deadline(snap), method, now(), "topup", idem, int(unique)))
    audit(c, uid, "quoted", id)
    return id


def place(c, uid, d, plan=None, deal=None, quiet=False, promised=False):
    """One order, for the site and the sales bot alike. From our own code only: a `plan`
    already prepared, and a `deal` (percent, tag) in place of the member's own;
    `promised` is for what was agreed on, and paid for, before."""
    fingerprint = hashlib.sha256(d.model_dump_json().encode()).hexdigest()
    expire(c)
    previous = c.execute(
        "SELECT * FROM sale WHERE uid=? AND idem=?", (uid, d.idem)
    ).fetchone()
    if previous:
        check(previous["request_hash"] == fingerprint)
        return output(previous)
    check(settings(c).get("sales", True), "فروش متوقف است.")
    import partner

    if d.service:
        import growth

        check(growth.load(c).renewal, "تمدید فعلاً بسته است.")
    else:
        partner.within(c, uid)
    if plan is None:
        plan = resource(c, "plan", d.plan)
        why = plan_refused(c, uid, plan)
        check(not why, why)
        if not deal and not promised:
            alone(c, plan, d.service)
        prepare_plan(c, uid, plan, d.service)
    check(d.rules == plan["rules"])
    discount = 0
    if d.coupon:
        c.execute(
            "SELECT id FROM resource WHERE kind='coupon' AND id=?" + lock,
            (d.coupon,),
        ).fetchone()
        code = resource(c, "coupon", d.coupon)
        used = c.execute(
            "SELECT count(*) FROM sale WHERE coupon=? AND state IN ('quoted','pending_review','approved','revoked')",
            (d.coupon,),
        ).fetchone()[0]
        check(used < code["limit"], "ظرفیت تخفیف تمام شده است.")
        why = coupon_refused(c, uid, code)
        check(not why, why)
        discount = (plan["price"] * code["percent"] + 50) // 100
    import growth

    # The better of the two, never both; a code that loses is not spent.
    percent, tag = deal or growth.deal(c, uid, plan, d.service)
    coupon = d.coupon
    if growth.off(plan["price"], percent) > discount:
        if not deal:
            growth.claim(c, uid, tag)
        discount, coupon = growth.off(plan["price"], percent), ""
    else:
        tag = ""
    base = plan["price"] - discount
    total = base
    snap = {"plan": plan, "discount": discount, "base": base, **({"deal": tag} if tag else {})}
    state = "approved" if not base or d.method == "wallet" else "quoted"
    unique = settings(c).get("unique_price", True)
    id = key()
    if state == "quoted":
        total = bill(c, uid, id, base, d.method, d.destination, snap, unique)
    if state == "approved":
        if total:
            partner.spend(c, uid, total, "purchase/" + id, "خرید")
        if not quiet:
            notify(c, uid, words.say(c, "bought"))
    row = c.execute(
        """INSERT INTO sale(id,uid,requested,snapshot,amount,coupon,expires,method,state,created,paid,request_hash,idem,unique_price)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) RETURNING *""",
        (
            id,
            uid,
            d.service,
            json.dumps(snap),
            total,
            coupon,
            deadline(snap),
            d.method,
            state,
            now(),
            now() if state == "approved" else None,
            fingerprint,
            d.idem,
            int(unique),
        ),
    ).fetchone()
    if state == "approved":
        from stock import allocate

        if allocate(c, id):
            row = c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone()
        else:
            tell_owner(c, WAITING.format(id), ("📦 دیدن سفارش", "i", id))
    audit(c, uid, state, id)
    return output(row)


@router.post("/admin/provision")
def grant(d: Grant, request: Request):
    """Owner-side manual provisioning: create a free, approved order for a member
    and deliver it through the normal pipeline (e.g. to onboard an existing
    reseller). Reuses prepare_plan and allocate so there is one delivery path."""
    with conn(True) as c:
        return granted(c, actor(c, request, True, True), d)


def granted(c, admin, d, quiet=False, node=None):
    """`node` is a (panel, server) of the owner's choice, in place of the plan's own servers."""
    previous = c.execute(
        "SELECT * FROM sale WHERE uid=? AND idem=?", (d.uid, d.idem)
    ).fetchone()
    if previous:
        return output(previous)
    check(
        c.execute(
            "SELECT 1 FROM member WHERE id=? AND status='approved' AND role='user'",
            (d.uid,),
        ).fetchone(),
        "کاربر تأییدشده یافت نشد.",
    )
    plan = resource(c, "plan", d.plan)
    prepare_plan(c, d.uid, plan, d.service, manual=True)
    if node:
        check(plan.get("wui_panel") == node[0], "این پلن روی پنل این سرور ساخته نمی‌شود.")
        plan.update(wui_tunnel=node[1], wui_tunnels=[node[1]])
    snap = {"plan": plan, "discount": 0, "base": 0, "granted_by": admin}
    id = key()
    row = c.execute(
        """INSERT INTO sale(id,uid,requested,snapshot,amount,coupon,expires,method,state,created,paid,request_hash,idem,unique_price)
        VALUES(?,?,?,?,0,NULL,?,'wallet','approved',?,?,?,?,0) RETURNING *""",
        (
            id, d.uid, d.service, json.dumps(snap), now() + 900, now(), now(),
            hashlib.sha256(d.model_dump_json().encode()).hexdigest(), d.idem,
        ),
    ).fetchone()
    from stock import allocate

    # A renewal of a service that lives on no provider needs nobody else.
    if not allocate(c, id) and d.service and not plan.get("wui_panel") and not c.execute(
        "SELECT 1 FROM provider_service WHERE service_id=?", (d.service,)
    ).fetchone():
        deliver(c, row, "")
    row = c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone()
    if not quiet:
        notify(c, d.uid, "🔄 سرویس شما تمدید شد\n\nتمدید توسط مدیر انجام شد." if d.service and row["delivery"] == "delivered"
               else "🎉 یک سرویس به شما اختصاص داده شد\n\n" + ("از «سرویس‌های من» آن را ببینید."
                                              if row["delivery"] == "delivered" else "پس از آماده‌شدن خبرتان می‌کنیم."))
    audit(c, admin, "grant", id)
    # queued: a provider job is on its way; otherwise the owner must deliver it.
    return dict(output(row), queued=bool(c.execute(
        "SELECT 1 FROM jobs WHERE id=?", ("provider/" + id,)).fetchone()))


@router.post("/admin/assign")
def assign(d: Assign, request: Request):
    """Hand a member a ready-made service or panel, with no plan, stock or W-UI."""
    with conn(True) as c:
        admin = actor(c, request, True, True)
        fingerprint = hashlib.sha256(d.model_dump_json().encode()).hexdigest()
        previous = c.execute(
            "SELECT * FROM sale WHERE uid=? AND idem=?", (d.uid, d.idem)
        ).fetchone()
        if previous:
            check(previous["request_hash"] == fingerprint)
            return output(previous)
        check(
            c.execute(
                "SELECT 1 FROM member WHERE id=? AND status='approved' AND role='user'",
                (d.uid,),
            ).fetchone(),
            "کاربر تأییدشده یافت نشد.",
        )
        plan = Resource(
            kind="plan", id="manual", title=d.title.strip() or d.title, category=d.kind,
            days=d.days, unlimited_traffic=not d.gb,
        ).model_dump()
        # What was sold bit by bit need not add up to a whole number.
        plan["gb"] = d.gb or 1
        id = key()
        row = c.execute(
            """INSERT INTO sale(id,uid,snapshot,amount,expires,method,state,created,paid,request_hash,idem,unique_price)
            VALUES(?,?,?,0,?,'wallet','approved',?,?,?,?,0) RETURNING *""",
            (id, d.uid, json.dumps({"plan": plan, "discount": 0, "base": 0, "granted_by": admin}),
             now(), now(), now(), fingerprint, d.idem),
        ).fetchone()
        sid = deliver(c, row, d.credential)
        c.execute("UPDATE service SET type=? WHERE id=?", (section(c, d.type, d.kind), sid))
        notify(c, d.uid, ("🎉 یک پنل به شما اختصاص داده شد\n\n🖥 پنل: " if d.kind == "panel"
                          else "🎉 یک سرویس به شما اختصاص داده شد\n\n📦 سرویس: ") + d.title)
        audit(c, admin, "grant", id)
        return output(c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone())


@router.post("/admin/services/{id}/type")
def resection(id: str, d: Section, request: Request):
    """Move a service to another section; it is renewed with the plans of that one."""
    with conn(True) as c:
        admin = actor(c, request, True, True)
        s = c.execute("SELECT kind FROM service WHERE id=? AND archived=0" + lock, (id,)).fetchone()
        check(s, "سرویس یافت نشد.", 404)
        c.execute("UPDATE service SET type=? WHERE id=?", (section(c, d.type, s["kind"]), id))
        audit(c, admin, "service", id)
        return {"ok": True}


@router.post("/admin/services/{id}/credential")
def recredential(id: str, d: Credential, request: Request):
    with conn(True) as c:
        admin = actor(c, request, True, True)
        check(d.credential.strip() and len(d.credential.encode()) <= 1800)
        row = c.execute(
            "UPDATE service SET credential=? WHERE id=? AND archived=0 RETURNING uid,title",
            (cipher().encrypt(d.credential.encode()).decode(), id),
        ).fetchone()
        check(row, "سرویس یافت نشد.", 404)
        notify(c, row["uid"], "🔑 اطلاعات اتصال به‌روز شد\n\n📦 سرویس: " + row["title"])
        audit(c, admin, "service", id)
        return {"ok": True}


@router.post("/admin/orders/{id}/retry")
def retry(id: str, request: Request):
    with conn(True) as c:
        again(c, actor(c, request, True, True), id)
        return {"ok": True}


def again(c, admin, id):
    """Run a delivery again after the provider failed or was unreachable."""
    r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (id,)).fetchone()
    check(r and r["state"] == "approved" and r["delivery"] != "delivered")
    from integrations import automatic
    from stock import allocate

    check(automatic(c, r), "تحویل خودکار خاموش است؛ آن را در اتوماسیون روشن کنید.")
    job = c.execute("SELECT state FROM jobs WHERE id=?" + lock, ("provider/" + id,)).fetchone()
    if job:
        check(job["state"] not in ("ready", "running"), "این سفارش همین حالا در صف ساخت است.")
        c.execute("UPDATE jobs SET state='ready',attempts=0,due=?,lease=NULL WHERE id=?",
                  (now(), "provider/" + id))
        if r["delivery"] == "processing":
            c.execute("UPDATE sale SET delivery='needs_review' WHERE id=?", (id,))
    else:
        check(allocate(c, id), "این پلن به پنل یا موجودی وصل نیست؛ دستی تحویل دهید.")
    audit(c, admin, "retry", id)


def image_bytes(file):
    try:
        from PIL import Image  # Heavy, and most visits show no picture.

        with Image.open(file.file, formats=["PNG", "JPEG", "WEBP"]) as img:
            check(max(img.size) <= 5000 and img.width * img.height <= 12000000)
            buf = io.BytesIO()
            clean = img.convert("RGB")
            clean.info.clear()
            clean.save(buf, "JPEG", quality=90)
            return buf.getvalue()
    except Exception:
        raise HTTPException(422, "تصویر معتبر نیست.")


@router.post("/proof")
def proof(
    request: Request,
    id: str = Form(),
    tracking: str = Form(min_length=1, max_length=150),
    last4: str = Form(""),
    file: UploadFile | None = None,
):
    with conn() as c:
        actor(c, request)
    data = image_bytes(file) if file else None
    with conn(True) as c:
        uid = actor(c, request, write=True)
        check(len(last4) == 4 and last4.isascii() and last4.isdigit() or not last4)
        return record_proof(c, uid, id, tracking, last4, data, True)


def record_proof(c, uid, id, tracking, last4, data, strict=False):
    """A receipt or transaction id for an order. The bot takes a card receipt without
    the last four digits; the picture is what gets reviewed."""
    row = c.execute(
        "SELECT * FROM sale WHERE uid=? AND id=?" + lock, (uid, id)
    ).fetchone()
    check(row and row["state"] in ("quoted", "expired") and tracking.strip())
    card = row["method"] == "card"
    check((card and data and (last4 or not strict)) or (not card and not last4))
    snap = json.loads(row["snapshot"])
    dest = snap.get("destination") or {}
    tracking = tracking.strip()
    if dest.get("coin"):
        tracking = chains.reference(dest["coin"], tracking)
        check(tracking, "این شناسهٔ تراکنش (TXID) درست نیست؛ آن را کامل از کیف پول یا صرافی کپی کنید.")
        check(not c.execute("SELECT 1 FROM proof WHERE tracking=?", (tracking,)).fetchone(), "این تراکنش قبلاً ثبت شده است.")
    check(not data or not c.execute(
        "SELECT 1 FROM proof WHERE checksum=?", (hashlib.sha256(data).hexdigest(),)).fetchone(),
        "این رسید قبلاً ثبت شده است.")
    c.execute(
        "INSERT INTO proof VALUES(?,?,?,?,?)",
        (
            id,
            tracking,
            last4,
            data,
            hashlib.sha256(data).hexdigest() if data else None,
        ),
    )
    late = row["expires"] <= now()
    import selling

    def unchanged(kind, item):
        if item["id"] == selling.CUSTOM:
            return selling.same(c, item)
        item_row = c.execute(
            "SELECT body FROM resource WHERE kind=? AND id=? AND enabled=1",
            (kind, item["id"]),
        ).fetchone()
        # An order for a W-UI plan also holds where it is made (prepare_plan); only what
        # the owner wrote counts.
        return item_row and all(item.get(k) == v for k, v in json.loads(item_row[0]).items())

    changed = not (
        (snap["plan"]["category"] == "wallet"
         or settings(c).get("sales", True) and unchanged("plan", snap["plan"]))
        and unchanged(row["method"], snap["destination"])
    )
    # The chain itself tells when the money came, however late its id is sent to us.
    alone = bool(dest.get("verify")) and not changed
    if alone:
        late = False
    if changed or late:
        c.execute("UPDATE sale SET review_required=1 WHERE id=?", (id,))
    c.execute(
        "UPDATE sale SET state='pending_review',reason=?,late=? WHERE id=?",
        ("تطبیق واریز دیرهنگام" if late else None, int(late), id),
    )
    if row["method"] == "crypto" and not late and not changed:
        from integrations import queue

        queue(c, "observer", id)
    audit(c, uid, "proof", id)
    if alone:
        return {"late": False, "checking": True}
    tell_owner(c, f"🧾 رسید تازه برای بررسی\n\n💎 پلن: {snap['plan']['title']}\n💰 مبلغ: {row['amount']:,} تومان",
               ("🧾 بررسی رسید", "i", id), room="receipt")
    return {"late": late}


@router.get("/proof/{id}")
def receipt(id: str, request: Request):
    with conn() as c:
        u = current(c, request)
        r = c.execute(
            "SELECT image FROM proof JOIN sale ON sale.id=sale_id WHERE sale_id=? AND (uid=? OR ?='admin')",
            (id, u["id"], u["role"]),
        ).fetchone()
        check(r and r[0], "یافت نشد.", 404)
        return Response(bytes(r[0]), media_type="image/jpeg")


@router.post("/admin/media")
def upload_media(request: Request, file: UploadFile | None = None):
    check(file is not None, "فایلی ارسال نشد.")
    mime = (file.content_type or "").split(";")[0].strip().lower()
    check(mime in ("video/mp4", "video/webm", "video/ogg"),
          "فرمت ویدیو باید mp4، webm یا ogg باشد.", 415)
    data = file.file.read(30 * 1024 * 1024 + 1)
    check(0 < len(data) <= 30 * 1024 * 1024,
          "حجم ویدیو باید حداکثر ۳۰ مگابایت باشد.", 413)
    with conn(True) as c:
        uid = actor(c, request, True, True)
        mid = key()
        c.execute("INSERT INTO media VALUES(?,?,?,?)", (mid, mime, data, now()))
        audit(c, uid, "media", mid)
    return {"id": mid, "url": "/api/v1/media/" + mid}


@router.get("/media/{id}")
def media(id: str, request: Request):
    with conn() as c:
        current(c, request)  # any approved session; the middleware already gated it
        row = c.execute("SELECT mime,bytes FROM media WHERE id=?", (id,)).fetchone()
        check(row, "یافت نشد.", 404)
        return Response(bytes(row["bytes"]), media_type=row["mime"],
                        headers={"Cache-Control": "private, max-age=86400",
                                 "X-Content-Type-Options": "nosniff"})


@router.post("/admin/orders/{id}")
def decide(id: str, d: Decision, request: Request):
    with conn(True) as c:
        settle(c, actor(c, request, True, True), id, d)
        return {"ok": True}


def settle(c, admin, id, d):
    r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (id,)).fetchone()
    check(r)
    uid = r["uid"]
    if d.private_note:
        c.execute("UPDATE sale SET private_note=? WHERE id=?", (d.private_note, id))
    if d.action in ("approve", "reject"):
        check(r["state"] == "pending_review")
        approve = d.action == "approve"
        check(approve or d.reason.strip())
        if approve:
            check(
                not r["review_required"] or d.reconciled,
                "تغییر شرایط یا واریز دیرهنگام نیازمند تطبیق دستی است.",
            )
            if r["coupon"]:
                code = resource(c, "coupon", r["coupon"])
                used = c.execute(
                    "SELECT count(*) FROM sale WHERE coupon=? AND state IN ('approved','revoked')",
                    (r["coupon"],),
                ).fetchone()[0]
                check(used < code["limit"], "ظرفیت تخفیف نیازمند بررسی است.")
        c.execute(
            "UPDATE sale SET state=?,paid=?,reason=? WHERE id=?",
            (
                "approved" if approve else "rejected",
                now() if approve else None,
                d.reason,
                id,
            ),
        )
        if approve:
            from stock import allocate

            allocate(c, id)
        plan = json.loads(r["snapshot"])["plan"]["title"]
        message = (f"✅ پرداخت شما تأیید شد\n\n💎 پلن: {plan}\n💰 مبلغ: {r['amount']:,} تومان" if approve
                   else f"❌ پرداخت شما تأیید نشد\n\n💎 پلن: {plan}\n📋 علت: {d.reason}")
    elif d.action == "revoke":
        check(r["state"] == "approved" and d.reason.strip())
        if json.loads(r["snapshot"])["plan"]["category"] == "wallet":
            check(not d.refund, "این سفارش خودِ شارژ کیف پول است؛ برگشت به کیف پول ندارد.")
            wallet(c, uid, -r["amount"], "revoke/" + id, admin, d.reason)
        elif r["delivery"] == "delivered":
            grant = c.execute(
                "SELECT * FROM entitlement WHERE sale_id=?" + lock, (id,)
            ).fetchone()
            s = service(c, uid, r["service_id"], True)
            check(
                grant
                # W-UI stamps the end itself, moments apart from ours.
                and bool(grant["after_end"]) == bool(s["ends"])
                and abs(grant["after_end"] - s["ends"]) <= 3600
                and grant["after_capacity"] == s["capacity"]
                and not s["archived"],
                "تغییر سهمیه پس از خرید نیازمند تطبیق دستی است.",
            )
            check(d.reconciled, "ابتدا لغو را با تأمین‌کننده تطبیق دهید.")
            if r["requested"]:
                check(
                    s["used"] <= grant["previous_capacity"], "تفکیک مصرف ممکن نیست."
                )
                c.execute(
                    "UPDATE service SET ends=?,capacity=? WHERE id=?",
                    (grant["previous_end"], grant["previous_capacity"], s["id"]),
                )
            else:
                c.execute("UPDATE service SET paused=1 WHERE id=?", (s["id"],))
            c.execute(
                "UPDATE entitlement SET revoked=? WHERE sale_id=?", (now(), id)
            )
        elif r["delivery"] != "pending":
            check(False)
        if d.refund and r["amount"]:
            wallet(c, uid, r["amount"], "refund/" + id, admin, d.reason)
        c.execute(
            "UPDATE sale SET state='revoked',reason=?,refunded=? WHERE id=?",
            (d.reason, r["amount"] if d.refund else 0, id),
        )
        message = f"❌ سفارش شما لغو شد\n\n📋 علت: {d.reason}" + ("\n💰 مبلغ آن به کیف پول شما برگشت." if d.refund and r["amount"] else "")
    else:
        check(r["state"] == "approved" and r["delivery"] in ("pending", "needs_review"))
        # A renewal must reach W-UI, or the next sync would undo it.
        wui = json.loads(r["snapshot"])["plan"].get("wui_panel")
        check(not wui or (d.reconciled and not r["requested"]),
              "این سفارش باید با تأیید W-UI تحویل شود.")
        if wui:
            check(not c.execute("SELECT 1 FROM jobs WHERE id=? AND state='running'",
                                ("provider/" + id,)).fetchone(), "پنل همین حالا در حال ساخت این سرویس است.")
        sid = deliver(c, r, d.credential)
        audit(c, admin, d.action, id)
        return is_ready(c, r, sid)
    audit(c, admin, d.action, id)
    notify(c, uid, message)


def is_ready(c, r, sid):
    """The news of a delivery, with the link itself where the owner wants that (see perks.hand)."""
    import growth

    plan = json.loads(r["snapshot"])["plan"]
    notify(c, r["uid"], words.ready(c, plan, r["request_hash"] == "trial"),
           hand=sid if growth.load(c).hand and plan["category"] == "config" and not r["requested"] else None)


def deliver(c, r, credential):
    uid, id = r["uid"], r["id"]
    check(
        c.execute(
            "SELECT id FROM member WHERE id=? AND status='approved'" + lock,
            (uid,),
        ).fetchone()
    )
    plan = json.loads(r["snapshot"])["plan"]
    days = plan["days"] * 86400
    # A count-metered reseller's "capacity" is a client count, so it is stored
    # as a plain number; the provider sync overwrites it with the real ceiling.
    unit = (1 if plan.get("reseller_meter") in ("users", "time")
            else 1024**3 if plan.get("wui_reseller") or plan["id"] == "manual" and plan["category"] == "panel" else 10**9)
    # capacity 0 means unlimited volume (like ends 0 means unlimited time).
    unlimited = bool(plan.get("unlimited_traffic"))
    capacity = 0 if unlimited else round(plan["gb"] * unit)
    # Only W-UI can tell when somebody first connected.
    waits = plan["days"] if plan.get("on_first") and plan.get("wui_panel") and plan["category"] == "config" else 0
    sid = r["requested"]
    if sid:
        s = compatible(c, uid, sid, plan)
        c.execute(
            "UPDATE service SET ends=?,capacity=capacity+?,paused=0,type=CASE WHEN type='' THEN '' ELSE ? END WHERE id=?",
            # 0 is "no end" and "no quota"; a renewal leaves both as they are.
            (s["ends"] if plan["category"] == "panel" or not s["ends"] else (now() if plan.get("fresh") else max(now(), s["ends"])) + days,
             0 if unlimited or not s["capacity"] else plan["gb"] * s["bytes_per_gb"] + (s["used"] - s["capacity"]) * bool(plan.get("fresh")), plan.get("type_id") or s["type"], sid),
        )
    else:
        check(
            credential.strip() and len(credential.encode()) <= 1800,
            "مشخصات تحویل لازم است.",
        )
        sid = key()
        c.execute(
            "INSERT INTO service(id,uid,kind,title,credential,ends,capacity,bytes_per_gb,waits) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                sid,
                uid,
                plan["category"],
                plan["title"],
                cipher().encrypt(credential.encode()).decode(),
                now() + days if days and not waits else 0,
                capacity, unit, waits,
            ),
        )
    c.execute(
        "UPDATE sale SET service_id=?,delivery='delivered' WHERE id=?",
        (sid, id),
    )
    record_grant(c, id, sid, s if r["requested"] else None)
    return sid


def record_grant(c, id, sid, previous):
    item = c.execute("SELECT * FROM service WHERE id=?", (sid,)).fetchone()
    c.execute(
        "INSERT INTO entitlement VALUES(?,?,?,?,?,?,?,NULL)",
        (
            id,
            sid,
            previous["ends"] if previous else None,
            previous["capacity"] if previous else None,
            item["ends"],
            item["capacity"],
            now(),
        ),
    )


@router.get("/quotes/{id}/qr")
def payment_qr(id: str, request: Request):
    with conn() as c:
        uid = actor(c, request)
        row = c.execute(
            "SELECT snapshot FROM sale WHERE uid=? AND id=? AND method='crypto' AND state='quoted' AND expires>?",
            (uid, id, now()),
        ).fetchone()
        check(row)
        value = json.loads(row[0])["destination"]["destination"]
    buf = io.BytesIO()
    import qrcode

    qrcode.make(value).save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


def credential(s):
    """What connects to this service, while it is live."""
    check(not s["paused"] and (s["ends"] == 0 or s["ends"] > now()) and (s["capacity"] == 0 or s["used"] < s["capacity"]))
    return cipher().decrypt(s["credential"].encode()).decode()


@router.get("/services/{id}/secret")
def secret(id: str, request: Request, qr: bool = False, part: int | None = None):
    with conn() as c:
        value = credential(service(c, actor(c, request), id))
    if part is not None:
        # One link of a delivery that holds several, one per line.
        links = [x.strip() for x in value.split("\n") if x.strip()]
        check(0 <= part < len(links), status=404)
        value = links[part]
    if qr:
        buf = io.BytesIO()
        import qrcode

        qrcode.make(value).save(buf, format="PNG")
        return Response(buf.getvalue(), media_type="image/png")
    return {"value": value}


@router.post("/services/{id}")
def personal(id: str, d: Edit, request: Request):
    with conn(True) as c:
        uid = actor(c, request, write=True)
        check(
            c.execute(
                "UPDATE service SET label=?,mute=? WHERE id=? AND uid=?",
                (d.label, int(d.mute), id, uid),
            ).rowcount
        )
        return {"ok": True}


@router.post("/admin/services/{id}")
def manage(id: str, d: Manage, request: Request):
    change(id, d, lambda c: actor(c, request, True, True))
    return {"ok": True}


class Removal(Input):
    off: bool = False  # switch it off on W-UI as well


@router.post("/admin/services/{id}/remove")
def remove(id: str, d: Removal, request: Request):
    """Take a service off its member's account. Orders and money stay as they were."""
    import growth
    import live

    def ready(c):
        admin = actor(c, request, True, True)
        s = c.execute("SELECT * FROM service WHERE id=? AND archived=0" + lock, (id,)).fetchone()
        check(s, "سرویس یافت نشد.", 404)
        check(not growth.busy(c, id) and not c.execute("""SELECT 1 FROM sale WHERE requested=? AND (state='pending_review'
            OR state='approved' AND delivery<>'delivered')""", (id,)).fetchone(),
              "این سرویس یک سفارش نیمه‌کاره دارد؛ اول آن را در «امور مالی» تمام یا رد کنید.")
        return admin, s

    with conn(True) as c:
        s = ready(c)[1]
        on = c.execute("SELECT provider,external_id FROM provider_service WHERE service_id=? AND provider LIKE 'wui:%'", (id,)).fetchone()
    if d.off and on and not s["paused"]:
        name = on["provider"], on["external_id"]
        state = live.ask(name[0], name[1].startswith("reseller:"), {name[1]}).get(name, "silent")
        check(state != "silent", "W-UI پاسخ نداد و چیزی حذف نشد. کمی بعد دوباره بزنید یا تیک خاموش کردن را بردارید.", 502)
        if state:  # None is one that W-UI no longer has.
            change(id, Manage(paused=True, days=0, gb=0), lambda c: ready(c)[0])
    with conn(True) as c:
        admin = ready(c)[0]
        c.execute("UPDATE service SET archived=1 WHERE id=?", (id,))
        audit(c, admin, "archive", id)
    return {"ok": True}


def change(id, d, allowed):
    """Change a service, on W-UI first. `allowed(c)` gives the owner's id, or refuses."""
    with conn(True) as c:
        admin = allowed(c)
        s = c.execute(
            "SELECT * FROM service WHERE id=? AND archived=0" + lock, (id,)
        ).fetchone()
        check(s, "سرویس یافت نشد.", 404)
        mapping = c.execute(
            "SELECT provider,external_id FROM provider_service WHERE service_id=?", (id,)
        ).fetchone()
    unit = s["bytes_per_gb"] or 10**9
    if mapping and mapping["provider"].startswith("wui:"):
        # Apply the change on the real W-UI account, then mirror it locally.
        panel = mapping["provider"].split("wui:", 1)[1]
        external = mapping["external_id"]
        try:
            with conn() as c:
                from wui import client_for

                client = client_for(c, panel)
            if external.startswith("reseller:"):
                from resellers import Resellers

                counted = unit == 1
                result = Resellers(
                    client.base.removesuffix("/api/"), client.admin, {}, external,
                    client.transport,
                ).adjust(external, counted, add_bytes=0 if counted else round(d.gb * unit),
                         add_users=d.users, add_days=d.days, paused=d.paused)
            else:
                result = client.adjust(external, add_bytes=round(d.gb * unit),
                                       add_days=d.days, paused=d.paused)
        except Exception:
            check(False, "اعمال تغییر روی پنل W-UI موفق نبود.", 502)
        import live

        live.forget(mapping["provider"], external)
        with conn(True) as c:
            admin = allowed(c)
            c.execute(
                "UPDATE service SET paused=?,capacity=?,used=?,ends=? WHERE id=? AND archived=0",
                (int(d.paused), result["capacity"], result["used"], result["ends"], id),
            )
            audit(c, admin, "service", id)
        return
    # Local-only service (e.g. delivered from stock): adjust the figures directly.
    new_cap = max(0, s["capacity"] + round(d.gb * unit))
    new_ends = 0 if not s["ends"] else max(now(), s["ends"] + d.days * 86400)
    with conn(True) as c:
        admin = allowed(c)
        check(
            c.execute(
                "UPDATE service SET paused=?,ends=?,capacity=? WHERE id=? AND archived=0",
                (int(d.paused), new_ends, new_cap, id),
            ).rowcount
        )
        audit(c, admin, "service", id)
        return {"ok": True}


@router.get("/data")
def data(request: Request):
    with conn() as c:
        u = current(c, request)
        admin = u["role"] == "admin"
        scope = "" if admin else " WHERE uid=?"
        args = () if admin else (u["id"],)
        products = [
            json.loads(r[0])
            for r in c.execute(
                "SELECT body FROM resource"
                + (
                    " WHERE kind NOT IN ('gateway','logo')"  # Its keys, though sealed, stay here.
                    if admin
                    else " WHERE enabled=1 AND kind IN ('type','plan','lesson','card','crypto')"
                )
            )
        ]
        if not admin:
            import nodes

            available, shut = {p["id"] for p in products if p["kind"] == "type"}, nodes.shut(c, u["agent"])
            products = [
                p
                for p in products
                if p["kind"] != "plan"
                or (not p.get("type_id") or p["type_id"] in available) and (not p.get("agents") or u["agent"])
            ]
            for p in products:
                if p.get("kind") == "plan" and p["id"] in shut:
                    p["closed"] = True  # For renewals only: its servers take nobody new.
        for p in products:
            if p.get("kind") == "crypto":
                p["rate"] = chains.rate(c, p, now())
                p["symbol"] = chains.COINS[p["coin"]]["symbol"] if p.get("coin") else ""
        if not admin:
            products = [p for p in products if p["kind"] != "crypto" or p["rate"]]
            products = [p for p in products if p["kind"] not in ("card", "crypto") or p.get("buy", True)]
        products.sort(key=lambda p: (p.get("position", 0), p.get("id", "")))
        policy = settings(c)
        import gateways

        gates = [{"id": "" if g.id == "resid" else g.id, "title": g.name} for g in gateways.offered(c)]
        orders = []
        for r in c.execute(
            "SELECT sale.*,tracking,last4,checksum,(proof.image IS NOT NULL) AS has_image FROM sale LEFT JOIN proof ON sale.id=sale_id"
            + scope
            + (" AND" if scope else " WHERE")
            + " state NOT IN ('quoted','expired') ORDER BY created DESC",
            args,
        ):
            orders.append(
                dict(
                    output(r),
                    uid=r["uid"],
                    tracking=r["tracking"],
                    last4=r["last4"],
                    receipt=bool(r["has_image"]),
                    **({"private_note": r["private_note"]} if admin else {}),
                )
            )
        services = list(
            c.execute(
                "SELECT id,uid,title,kind,ends,capacity,used,bytes_per_gb,label,paused,mute,waits,type,"
                "EXISTS(SELECT 1 FROM provider_service WHERE service_id=service.id) AS linked FROM service WHERE archived=0"
                + (" AND uid=?" if not admin else ""),
                args,
            )
        )
        if not admin:
            import growth

            panels = {r["plan"]: r["panel"] for r in c.execute("SELECT plan,panel FROM wui_plan")}
            for s in services:
                last = bought(c, s["id"])
                mapping = c.execute(
                    "SELECT provider,external_id FROM provider_service WHERE service_id=?", (s["id"],)
                ).fetchone()
                # What this service may be renewed with, and nothing else.
                s["renewals"] = [] if not growth.load(c).renewal or not nodes.allows(c, "renews", s["id"]) else [
                    p["id"] for p in products
                    if p["kind"] == "plan" and not renewal_block(s, last, mapping, panels.get(p["id"]), p)
                ]
                s["type"] = s["type"] or (last or {}).get("type_id", "")
        open_quotes = (
            []
            if admin
            else [
                output(r)
                for r in c.execute(
                    "SELECT * FROM sale WHERE uid=? AND state IN ('quoted','expired') ORDER BY created DESC LIMIT 20",
                    args,
                )
            ]
        )
        notices = list(
            c.execute(
                "SELECT * FROM notice WHERE uid=? ORDER BY created DESC LIMIT 100",
                (u["id"],),
            )
        )
        return dict(
            open_quotes=open_quotes,
            policy={
                **{
                    k: policy[k]
                    for k in ("announcement", "priority", "sales", "warn", "auto")
                    if k in policy
                },
                "afresh": not admin and not growth.load(c).stack,
                "gateway": bool(gates),
                "gateways": gates,
            },
            stock=list(
                c.execute(
                    "SELECT plan,count(*) AS available FROM stock WHERE allocated IS NULL GROUP BY plan"
                )
            )
            if admin
            else [],
            products=products,
            orders=orders,
            services=services,
            alerts=bool(u["alerts"]),
            balance=u["balance"],
            notices=notices,
            audit=list(c.execute("SELECT * FROM audit ORDER BY created DESC LIMIT 50"))
            if admin
            else [],
        )


def install(app, auth):
    global current
    current = auth
    app.include_router(router)
