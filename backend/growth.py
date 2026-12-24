"""What brings customers and keeps them: invitations, a free trial, automatic discounts,
cashback, automatic renewal, extra volume or time, follow-up messages and the channel lock.

Everything is off until the owner turns it on in the bot. Money given here is written to
the ledger under a reference made from the order, so no order is ever rewarded twice.
"""
import json
import time
from typing import Annotated
from fastapi import HTTPException
from pydantic import Field, model_validator
import shop
import words
from shop import Input, check, key, notify, now, settings, wallet

DAY = 86400
# An order that is neither a wallet top-up nor free.
PAID = "sale.amount>0 AND sale.request_hash<>'topup'"


class Offer(Input):
    type: str = Field(default="", max_length=60)  # a section; "" is all of them, "-" those plans without one
    node: str = Field(default="", max_length=60)  # in place of a section: a server, for what is sold from it
    percent: int = Field(ge=1, le=90)
    until: int


Pack = Annotated[list[Annotated[int, Field(ge=1, le=10**9)]], Field(min_length=2, max_length=2)]  # [how much, tomans]
Channel = Annotated[str, Field(pattern=r"^@[A-Za-z][A-Za-z0-9_]{3,31}$")]
# A public name, a channel's or large group's number, or a small group's.
PLACE = r"(@[A-Za-z][A-Za-z0-9_]{3,31}|-[0-9]{5,16})"


class Growth(Input):
    version: int = 0
    panels: bool = False  # invitations and discounts for reseller panels too
    referral: bool = False
    referral_percent: int = Field(default=5, ge=1, le=50)
    referral_once: bool = False
    first: bool = False
    first_percent: int = Field(default=10, ge=1, le=90)
    first_days: int = Field(default=0, ge=0, le=365)  # after joining; 0 is no limit
    cashback: bool = False
    cashback_percent: int = Field(default=5, ge=1, le=50)
    cashback_min: int = Field(default=500_000, ge=0, le=10**12)
    trial: bool = False
    trial_plan: str = ""
    trial_max: int = Field(default=1, ge=1, le=20)  # by one person
    trial_agents: bool = False  # …and by a reseller without end
    trial_ask: int = Field(default=60, ge=5, le=1400)  # minutes until they are asked how it was
    trial_more: list[str] = Field(default=[], max_length=8)  # other plans to choose a trial from
    trial_each: bool = False  # …each of which has a share of its own
    trial_hours: int = Field(default=0, ge=0, le=72)  # when a trial is told it is ending; 0 is as for all others
    trial_mb: int = Field(default=0, ge=0, le=100_000)
    autorenew: bool = False
    extra: bool = False
    gb_price: int = Field(default=0, ge=0, le=10**9)
    day_price: int = Field(default=0, ge=0, le=10**9)
    gb_packs: list[Pack] = Field(default=[], max_length=12)  # sizes with a price of their own, in place of the above
    day_packs: list[Pack] = Field(default=[], max_length=12)
    join: bool = False
    channel: str = Field(default="", pattern=r"^(@[A-Za-z][A-Za-z0-9_]{3,31})?$")
    more: list[Channel] = Field(default=[], max_length=4)  # to be joined as well
    nobuy: bool = False
    nobuy_days: int = Field(default=7, ge=1, le=365)
    nobuy_percent: int = Field(default=10, ge=0, le=90)
    away: bool = False  # bought once, and not for some time
    away_days: int = Field(default=35, ge=7, le=365)
    away_percent: int = Field(default=10, ge=0, le=90)
    unpaid: bool = False
    unpaid_minutes: int = Field(default=45, ge=30, le=1440)
    unpaid_percent: int = Field(default=0, ge=0, le=90)
    after: bool = False
    after_days: int = Field(default=3, ge=1, le=90)
    after_percent: int = Field(default=0, ge=0, le=90)
    ended: bool = False
    ended_percent: int = Field(default=10, ge=0, le=90)
    # How long the percent of each campaign lasts, in hours.
    nobuy_valid: int = Field(default=48, ge=1, le=720)
    away_valid: int = Field(default=48, ge=1, le=720)
    unpaid_valid: int = Field(default=48, ge=1, le=720)
    after_valid: int = Field(default=48, ge=1, le=720)
    ended_valid: int = Field(default=48, ge=1, le=720)
    agent_codes: bool = True  # resellers may use codes too, though they have a discount of their own
    code_list: bool = True  # customers find the public codes in a list
    transfer: bool = False
    single: bool = True  # a config may be bought alone; else only several at once
    bulk: bool = False
    bulk_max: int = Field(default=10, ge=2, le=20)
    bulk_percent: int = Field(default=0, ge=0, le=90)
    custom: bool = False
    custom_plan: str = ""
    custom_gb_price: int = Field(default=0, ge=0, le=10**9)
    custom_day_price: int = Field(default=0, ge=0, le=10**9)
    custom_gb_max: int = Field(default=200, ge=1, le=10_000)
    custom_days_max: int = Field(default=90, ge=1, le=3650)
    custom_endless: int = Field(default=0, ge=0, le=10**9)  # a day without a limit of volume; 0 is not sold
    shift: bool = False  # money from one member's wallet to another's
    shift_min: int = Field(default=10_000, ge=1000, le=10**9)
    wheel: bool = False
    wheel_buyers: bool = True
    wheel_days: int = Field(default=7, ge=1, le=365)
    wheel_chance: int = Field(default=30, ge=1, le=100)
    wheel_min: int = Field(default=5_000, ge=1000, le=10**9)
    wheel_max: int = Field(default=20_000, ge=1000, le=10**9)
    wheel_dice: bool = False  # Telegram's own dice decides, and each face has its prize
    wheel_faces: list[Annotated[int, Field(ge=0, le=10**9)]] = Field(default=[0, 0, 5_000, 10_000, 15_000, 20_000], min_length=6, max_length=6)
    rotate: bool = False  # a customer may replace the link of a config
    claim: bool = False  # …add one made elsewhere, by its link
    halt: bool = False  # …pause and resume their own
    rescue: bool = False  # …have a little more, once, after it has ended
    rescue_gb: int = Field(default=1, ge=1, le=100)
    rescue_days: int = Field(default=1, ge=1, le=30)
    stars: bool = False
    star_price: int = Field(default=0, ge=0, le=10**7)  # tomans one Telegram Star is taken for
    star_buy: bool = True
    star_fill: bool = True
    star_cashback: int = Field(default=0, ge=0, le=50)  # in place of the common one
    star_cashback_min: int = Field(default=0, ge=0, le=10**12)
    ways: list[str] = Field(default=[], max_length=4)  # the order of the ways to pay; see salesbot.WAYS
    fill: bool = True  # the wallet may be filled
    fill_min: int = Field(default=10_000, ge=1000, le=10**9)
    fill_max: int = Field(default=200_000_000, ge=10_000, le=10**10)
    renewal: bool = True
    stack: bool = True  # a renewal is added to what is left; else it begins anew
    miniapp: bool = True  # the site opens inside Telegram, for customers
    apps: dict[str, list[list[str]]] = {}  # {device: [[name, link]]} in place of ours, see care.GUIDES
    devices: dict[Annotated[str, Field(max_length=20)], Annotated[str, Field(max_length=40)]] = Field(default={}, max_length=8)  # besides ours
    rename: bool = True
    left: bool = False  # customers see how many of a plan are left
    discard: bool = False  # …and may give up a config that still works
    hand: bool = False  # the link comes with the news that it is ready
    hand_link: bool = True
    hand_all: bool = False  # every link of the config, not only the first
    hand_qr: bool = True
    sweep: bool = False
    sweep_days: int = Field(default=30, ge=3, le=365)
    trust: bool = False
    trust_minutes: int = Field(default=30, ge=5, le=1440)
    trust_max: int = Field(default=500_000, ge=10_000, le=10**9)
    trust_hours: int = Field(default=0, ge=0, le=720)  # an order older than this waits for a person; 0 is no limit
    drip: bool = False
    drip_hours: int = Field(default=24, ge=6, le=46)  # its record is kept two days, see worker.forget
    drip_plan: str = ""  # these four are in place of the trial plan, its size, and the shop's channel
    drip_gb: int = Field(default=0, ge=0, le=1000)
    drip_days: int = Field(default=0, ge=0, le=365)
    drip_channel: str = Field(default="", pattern=r"^(@[A-Za-z][A-Za-z0-9_]{3,31})?$")
    offers: list[Offer] = Field(default=[], max_length=20)  # percents off a section, see perks.offer
    phone: bool = False  # a number Telegram vouches for, before anything else
    phone_iran: bool = True
    invited: bool = False  # only with somebody's link may one sign up
    gift: bool = False  # into the wallet of who joins and links Telegram
    gift_amount: int = Field(default=10_000, ge=1000, le=10**9)
    mix: bool = False  # the wallet first, the rest another way
    move: bool = False  # a config to another server
    move_minutes: int = Field(default=60, ge=0, le=43_200)
    dollar: bool = False
    dollar_price: int = Field(default=0, ge=0, le=10**9)  # 0 is the live rate
    lend: bool = False
    lend_days: int = Field(default=7, ge=1, le=365)
    lend_warn: int = Field(default=24, ge=1, le=720)  # hours before the end
    lend_share: int = Field(default=0, ge=0, le=100)
    lend_stop: bool = False
    purge: bool = False
    purge_days: int = Field(default=30, ge=7, le=365)
    card_buyers: bool = False  # the bank card only to who has bought before
    card_from: int = Field(default=1, ge=1, le=100_000)  # what is added to a card's amount, to tell orders apart
    card_to: int = Field(default=999, ge=50, le=100_000)
    income: bool = False
    income_hours: int = Field(default=12, ge=1, le=24)  # its record is kept two days, see worker.forget
    watch: bool = False
    health: bool = False
    health_hours: int = Field(default=6, ge=1, le=24)
    over: bool = False  # news of the services that end
    answers: dict[Annotated[str, Field(max_length=40)], Annotated[str, Field(max_length=1500)]] = Field(default={}, max_length=20)
    contact: str = Field(default="", pattern=r"^(@[A-Za-z][A-Za-z0-9_]{3,31})?$")
    banner: str = Field(default="", max_length=250)
    logo: str = Field(default="", max_length=250)
    qrback: str = Field(default="", max_length=250)  # what a QR is laid on
    agents: bool = False
    agent_percent: int = Field(default=15, ge=1, le=90)
    # Words of the bot the owner has written themselves.
    welcome: str = Field(default="", max_length=600)
    terms: str = Field(default="", max_length=3000)
    labels: dict[str, str] = {}
    words: dict[str, str] = {}  # see words.py
    topics: dict[str, str] = Field(default={}, max_length=8)  # of tickets; empty means ours
    links: list[dict[str, str]] = Field(default=[], max_length=10)
    # The front page as the owner arranged it, row by row; empty means ours.
    layout: list[list[str]] = Field(default=[], max_length=40)
    hidden: list[str] = Field(default=[], max_length=40)
    # Who else hears the owner's news, and who else may work in the owner's menu.
    report: str = Field(default="", pattern=f"^{PLACE}?$")
    # News of one kind goes to a place of its own instead: {kind: place}.
    rooms: dict[str, Annotated[str, Field(pattern=f"^{PLACE}$")]] = {}
    daily: bool = False
    helpers: dict[str, str] = Field(default={}, max_length=10)
    powers: dict[str, list[str]] = {}  # the areas of each; see club.AREAS
    # When each one was last turned on: nothing older is rewarded or written to.
    since: dict[str, int] = {}

    @model_validator(mode="before")
    @classmethod
    def apart(cls, v):
        """Before each campaign had a time of its own, all shared one."""
        if isinstance(v, dict) and "offer_hours" in v:
            v = dict(v)
            hours = v.pop("offer_hours")
            v = {**{k + "_valid": hours for k in ("nobuy", "away", "unpaid", "after", "ended")}, **v}
        return v


def load(c):
    return c.once("resource", "growth", lambda: read(c))


def read(c):
    row = c.execute("SELECT body FROM resource WHERE kind='growth' AND id='main'").fetchone()
    return Growth.model_validate_json(row[0]) if row else Growth()


def store(c, admin, seen, **fields):
    g = load(c)
    check(str(g.version) == str(seen), "تنظیمات در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    since = dict(g.since, **{k: now() for k, v in fields.items() if v is True})
    try:
        g = Growth.model_validate({**g.model_dump(), **fields, "since": since, "version": g.version + 1})
    except ValueError:
        check(False, "این مقدار پذیرفته نیست.")
    check(not g.trial or g.trial_plan, "اول پلن تست را انتخاب کنید.")
    check(not g.extra or g.gb_price or g.day_price or g.gb_packs or g.day_packs, "اول قیمت هر گیگ یا هر روز را بنویسید.")
    check(g.card_to - g.card_from >= 49, "بین کمترین و بیشترین مبلغ اضافه باید دست‌کم 50 تومان فاصله باشد.")
    check(not g.custom or g.custom_plan and g.custom_gb_price, "اول پلن پایه را انتخاب کنید و قیمت هر گیگ را بنویسید.")
    check(g.wheel_min <= g.wheel_max, "کمترین جایزه نباید از بیشترین بیشتر باشد.")
    check(g.fill_min <= g.fill_max, "کمترین شارژ نباید از بیشترین بیشتر باشد.")
    check(not g.join or g.channel, "اول کانال را ثبت کنید.")
    check(not g.drip or g.drip_channel or g.channel, "اول کانال را ثبت کنید.")
    check(not g.drip or g.drip_plan or g.trial_plan, "اول پلن اکانت خودکار را انتخاب کنید.")
    check(g.single or g.bulk, "خرید تکی و خرید انبوه با هم خاموش نمی‌شوند؛ مشتری دیگر راهی برای خرید ندارد.")
    check(not g.hand or g.hand_link or g.hand_qr, "دست‌کم یکی از «لینک» و «عکس QR» باید روشن بماند.")
    check(not g.stars or g.star_price, "اول بنویسید هر استارز را چند تومان حساب کنیم.")
    c.execute("INSERT INTO resource VALUES('growth','main',?,1) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",
              (g.model_dump_json(),))
    shop.audit(c, admin, "growth", ",".join(fields))
    return g


# ---- discounts nobody has to type a code for

def used(c, uid, tag, since=0):
    return any(json.loads(r[0]).get("deal") == tag for r in c.execute(
        "SELECT snapshot FROM sale WHERE uid=? AND created>=? AND state IN ('pending_review','approved','revoked')",
        (uid, since)))


def deal(c, uid, plan, service=None):
    """(percent, tag) of the best discount this member has for this plan."""
    import partner
    import perks

    g = load(c)
    if plan["category"] == "panel" and not g.panels:
        return 0, ""
    m = c.execute("SELECT agent,percents,offer,offer_from,offer_until,registered FROM member WHERE id=?", (uid,)).fetchone()
    own, sale = partner.percent(m, plan), perks.offer(c, g, plan)[0]
    best = (sale, "sale") if sale > own else (own, "agent" if own else "")
    if m["offer"] > best[0] and m["offer_until"] > now() and not used(c, uid, "offer", m["offer_from"]):
        best = m["offer"], "offer"
    if (g.first and not service and g.first_percent > best[0] and (not g.first_days or m["registered"] > now() - g.first_days * 86400) and not used(c, uid, "first") and not c.execute(
            f"SELECT 1 FROM sale WHERE uid=? AND state IN ('approved','revoked') AND {PAID}", (uid,)).fetchone()):
        best = g.first_percent, "first"
    return best


def bulk_rate(c, uid, g, plan):
    import partner
    import perks

    m = c.execute("SELECT agent,percents FROM member WHERE id=?", (uid,)).fetchone()
    return max(g.bulk_percent, partner.percent(m, plan), perks.offer(c, g, plan)[0])


def off(price, percent):
    return (price * percent + 50) // 100


def claim(c, uid, tag):
    """One open order at a time may hold a personal discount. An older one that was not
    paid gives it up; a gateway link cannot be taken back, so that one is waited for."""
    if tag in ("agent", "sale"):
        return  # These are on every order.
    c.execute("SELECT id FROM member WHERE id=?" + shop.lock, (uid,)).fetchone()
    check(not used(c, uid, tag, c.execute("SELECT offer_from FROM member WHERE id=?", (uid,)).fetchone()[0]
                   if tag == "offer" else 0), "این تخفیف قبلاً استفاده شده است؛ دوباره شروع کنید.")
    for r in list(c.execute("SELECT id,method,snapshot FROM sale WHERE uid=? AND state='quoted'", (uid,))):
        if json.loads(r["snapshot"]).get("deal") == tag:
            check(r["method"] != "gateway",
                  "یک سفارش باز با همین تخفیف دارید؛ از «سفارش‌ها» پرداختش کنید یا چند دقیقه بعد دوباره امتحان کنید.")
            c.execute("UPDATE sale SET state='expired' WHERE id=?", (r["id"],))


# ---- orders that do not come from the catalogue

def record(c, uid, snap, amount, idem, mark, service=None):
    id = key()
    c.execute(
        """INSERT INTO sale(id,uid,requested,snapshot,amount,coupon,expires,method,state,created,paid,request_hash,idem,unique_price)
        VALUES(?,?,?,?,?,'',?,'wallet','approved',?,?,?,?,0)""",
        (id, uid, service, json.dumps(snap), amount, now(), now(), now(), mark, idem))
    return id


def hand_over(c, uid, id, by_hand=False):
    from stock import allocate

    if by_hand or not allocate(c, id):
        shop.tell_owner(c, shop.WAITING.format(id), ("📦 دیدن سفارش", "i", id))
    shop.audit(c, uid, "approved", id)
    return id


def trials(c, g, uid=None):
    """The plans a trial is given from, the first one first; with `uid`, those this member may still take."""
    ids = list(dict.fromkeys([g.trial_plan, *g.trial_more]))
    found = {r["id"]: dict(json.loads(r["body"]), id=r["id"]) for r in c.execute(
        f"SELECT id,body FROM resource WHERE kind='plan' AND id IN ({','.join('?' * len(ids))})", ids)}
    return [found[id] for id in ids if id in found and (not uid or may_try(c, g, uid, id))]


def may_try(c, g, uid, plan=None):
    """Whether this member may still take a trial account, of this plan or of any."""
    m = c.execute("SELECT trial,agent,tester FROM member WHERE id=?", (uid,)).fetchone()
    if not g.trial or m["trial"] is None or g.trial_agents and m["agent"] or m["tester"]:
        return g.trial
    each = g.trial_each and g.trial_more
    if g.trial_max == 1 and not each:
        return False
    taken = [json.loads(r[0])["plan"].get("id") for r in c.execute("SELECT snapshot FROM sale WHERE uid=? AND request_hash='trial'", (uid,))]
    if not each:
        return len(taken) < g.trial_max
    return any(taken.count(id) < g.trial_max for id in ([plan] if plan else [g.trial_plan, *g.trial_more]))


def trial(c, uid, id=None):
    g = load(c)
    id = id or g.trial_plan
    row = c.execute("SELECT body FROM resource WHERE kind='plan' AND id=?", (id,)).fetchone()
    check(g.trial and row and id in (g.trial_plan, *g.trial_more), "اکانت تست فعلاً فعال نیست.")
    # Locked first: two presses must not bring one more than allowed.
    c.execute("SELECT id FROM member WHERE id=?" + shop.lock, (uid,)).fetchone()
    check(may_try(c, g, uid, id), "شما اکانت تست را قبلاً گرفته‌اید.")
    c.execute("UPDATE member SET trial=? WHERE id=?", (now(), uid))
    plan = dict(json.loads(row[0]), id=id)
    check(plan["category"] == "config", "اکانت تست فعلاً فعال نیست.")
    shop.prepare_plan(c, uid, plan)
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    shop.tell_owner(c, f"🎁 اکانت تست گرفته شد\n\n👤 کاربر: {m['fullName']} ({m['username']})", ("👤 کاربر", "m", uid), room="trial")
    return hand_over(c, uid, record(c, uid, {"plan": plan, "discount": 0, "base": 0, "trial": True}, 0,
                                    f"trial/{uid}/{key()}", "trial"))


def extras(g, s, c=None):
    """What may be added to this service: [(what, label, price)]. With `c`, its server has a say."""
    import nodes

    if not g.extra or s["kind"] != "config" or s["paused"] or s["archived"] or 0 < s["ends"] <= now() or c and not nodes.allows(c, "extends", s["id"]):
        return []
    out = []
    if s["capacity"]:
        out += [(f"g{n}", f"{n} گیگابایت", price) for n, price in g.gb_packs or [(n, n * g.gb_price) for n in (5, 10, 20, 50)] if price]
    if s["ends"]:
        out += [(f"d{n}", f"{n} روز", price) for n, price in g.day_packs or [(n, n * g.day_price) for n in (7, 15, 30)] if price]
    return out


def busy(c, sid):
    return c.execute(
        """SELECT 1 FROM sale WHERE requested=? AND (state IN ('quoted','pending_review')
        OR (state='approved' AND delivery<>'delivered'))""", (sid,)).fetchone()


def add(c, uid, sid, what, seen, idem):
    """Extra volume or time for a running service, paid from the wallet."""
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    if done:
        return done[0]
    s = shop.service(c, uid, sid, True)
    found = next((x for x in extras(load(c), s, c) if x[0] == what), None)
    check(found and settings(c).get("sales", True), "این گزینه دیگر در دسترس نیست.")
    _, label, price = found
    check(str(price) == str(seen), "قیمت تغییر کرده است؛ دوباره انتخاب کنید.")
    c.execute("SELECT id FROM service WHERE id=?" + shop.lock, (sid,)).fetchone()
    check(not busy(c, sid), "درخواست قبلی این سرویس هنوز نهایی نشده است.")
    n = int(what[1:])
    plan = dict(id="extra", category="config", title=f"افزایش {label}", price=price, rules="", type_id="",
                days=n if what[0] == "d" else 0, gb=n if what[0] == "g" else 0,
                unlimited_traffic=not s["capacity"])
    home = c.execute("SELECT provider FROM provider_service WHERE service_id=?", (sid,)).fetchone()
    if home and home[0].startswith("wui:"):
        check(settings(c).get("auto"), "تحویل خودکار خاموش است؛ به پشتیبانی پیام دهید.")
        plan["wui_panel"] = home[0].split(":", 1)[1]
    import partner

    id = record(c, uid, {"plan": plan, "discount": 0, "base": price}, price, idem, "extra", sid)
    partner.spend(c, uid, price, "purchase/" + id, f"افزایش {label}")
    # A service no panel is connected to is changed by the owner.
    return hand_over(c, uid, id, not home)


# ---- the worker's round

def rewards(c, g):
    if g.referral:
        for r in list(c.execute(
                f"""SELECT sale.id,sale.uid,sale.snapshot,sale.created,i.id AS inviter FROM sale
                JOIN member b ON b.id=sale.uid JOIN member i ON i.id=b.inviter
                WHERE sale.state='approved' AND sale.delivery='delivered' AND {PAID} AND sale.paid>=?
                AND i.status='approved' AND i.role='user'
                AND NOT EXISTS(SELECT 1 FROM ledger WHERE ref='referral/'||sale.id)""", (g.since.get("referral", 0),))):
            snap = json.loads(r["snapshot"])
            gift = snap["base"] * g.referral_percent // 100
            if not gift or snap["plan"]["category"] == "panel" and not g.panels:
                continue
            if g.referral_once and c.execute(
                    f"SELECT 1 FROM sale WHERE uid=? AND state='approved' AND created<? AND {PAID}",
                    (r["uid"], r["created"])).fetchone():
                continue
            wallet(c, r["inviter"], gift, "referral/" + r["id"], None, "پورسانت خرید زیرمجموعه")
            notify(c, r["inviter"], words.say(c, "gift", amount=f"{gift:,}"))
    import gateways

    gates = {x.id: x for x in gateways.every(c) if x.cashback}
    # A card, a coin or Stars with a percent of its own says so in the order (see shop.bill).
    own_way = c.execute("""SELECT 1 FROM sale WHERE request_hash='topup' AND state='approved' AND paid>? AND snapshot LIKE '%"back": [%'""",
                        (now() - 7 * DAY,)).fetchone()
    if g.cashback or gates or own_way:
        for r in list(c.execute(
                """SELECT sale.id,sale.uid,sale.snapshot,sale.paid FROM sale JOIN member m ON m.id=sale.uid
                WHERE sale.request_hash='topup' AND sale.state='approved' AND sale.delivery='delivered'
                AND (sale.paid>=? OR sale.paid>? AND sale.snapshot LIKE '%"back": [%')
                AND m.status='approved' AND NOT EXISTS(SELECT 1 FROM ledger WHERE ref='cashback/'||sale.id)""",
                (min([x.since for x in gates.values()] + [g.since.get("cashback", 0)] * g.cashback, default=now() + 1), now() - 7 * DAY))):
            snap = json.loads(r["snapshot"])
            if snap.get("then"):
                continue  # It was the price of a purchase, not a top-up of their own.
            base = snap["base"]
            # A gateway with a percent of its own gives that, and not the common one too.
            gate = gates.get((snap.get("gateway") or {}).get("provider"))
            own = gate and r["paid"] >= gate.since
            back = snap.get("back")
            if not own and not back and not (g.cashback and r["paid"] >= g.since.get("cashback", 0)):
                continue
            percent, least = (gate.cashback, gate.cashback_min) if own else back or (g.cashback_percent, g.cashback_min)
            gift = base * percent // 100
            if gift and base >= least:
                wallet(c, r["uid"], gift, "cashback/" + r["id"], None, "کش‌بک شارژ کیف پول")
                notify(c, r["uid"], words.say(c, "cashback", amount=f"{gift:,}"))


def takeback(c, g):
    """The gift of an order that was revoked goes back, as far as the balance reaches."""
    for kind in ("referral", "cashback"):
        for r in list(c.execute(
                f"""SELECT l.ref,l.uid,l.delta FROM sale JOIN ledger l ON l.ref='{kind}/'||sale.id
                JOIN member m ON m.id=l.uid WHERE sale.state='revoked' AND m.status='approved'
                AND NOT EXISTS(SELECT 1 FROM ledger b WHERE b.ref='back/'||l.ref)""")):
            balance = c.execute("SELECT balance FROM member WHERE id=?", (r["uid"],)).fetchone()[0]
            wallet(c, r["uid"], -min(balance, r["delta"]), "back/" + r["ref"], None, "برگشت جایزهٔ سفارش لغوشده")


def renew(c, g):
    """Renew from the wallet what is about to end, with the same plan at a price already paid."""
    import partner
    from salesbot import renewals

    if not g.autorenew or not g.renewal or not settings(c).get("sales", True):
        return
    at = now()
    for s in list(c.execute(
            """SELECT s.* FROM service s JOIN member m ON m.id=s.uid WHERE s.autorenew=1 AND s.archived=0 AND s.paused=0
            AND s.kind='config' AND m.status='approved' AND (s.ends=0 OR s.ends>?)
            AND ((s.ends>0 AND s.ends<=?) OR (s.capacity>0 AND s.used>=s.capacity*0.95))""", (at - 3 * DAY, at + DAY))):
        # W-UI's figures may arrive a little after a renewal; never act on the old ones.
        if busy(c, s["id"]) or c.execute(
                "SELECT 1 FROM sale WHERE requested=? AND state='approved' AND created>?", (s["id"], at - DAY)).fetchone():
            continue
        name = s["label"] or s["title"]
        last, plans = renewals(c, s)
        plan = next((p for p in plans if last and p["id"] == last["id"]), None)
        mark = f"{s['id']}/{s['ends']}/{s['capacity']}"
        if not plan or plan.get("price", 0) > last.get("price", 0) or plan["rules"] != last["rules"]:
            notify(c, s["uid"], f"⚠️ تمدید خودکار انجام نشد\n\n📦 سرویس: {name}\nپلن آن تغییر کرده یا دیگر فروخته نمی‌شود.\n\nلطفاً خودتان تمدیدش کنید.",
                   "autofail/plan/" + mark)
            continue
        price = plan.get("price", 0) - off(plan.get("price", 0), deal(c, s["uid"], plan, s["id"])[0])
        balance = partner.able(c, s["uid"])
        if balance < price:
            notify(c, s["uid"], words.say(c, "short", service=name, amount=f"{price - balance:,}"),
                   "autofail/money/" + mark)
            continue
        c.execute("SAVEPOINT renewal")
        try:
            shop.place(c, s["uid"], shop.Quote(plan=plan["id"], service=s["id"], method="wallet",
                                                rules=plan["rules"], idem="autorenew/" + mark))
            notify(c, s["uid"], words.say(c, "renewed", service=name, amount=f"{price:,}"))
        except HTTPException as error:
            c.execute("ROLLBACK TO SAVEPOINT renewal")
            notify(c, s["uid"], f"⚠️ تمدید خودکار انجام نشد\n\n📦 سرویس: {name}\n📋 علت: {error.detail}", "autofail/other/" + mark)
        c.execute("RELEASE SAVEPOINT renewal")


BOUGHT = f"EXISTS(SELECT 1 FROM sale WHERE sale.uid=m.id AND sale.state IN ('approved','revoked') AND {PAID})"


def quiet(c, g):
    """Members who joined some days ago and never bought."""
    return list(c.execute(
        f"""SELECT m.id FROM member m WHERE m.role='user' AND m.status='approved' AND m.registered<=?
        AND NOT {BOUGHT} AND NOT EXISTS(SELECT 1 FROM notice WHERE id='camp/nobuy/'||m.id)""",
        (now() - g.nobuy_days * DAY,)))


def lapsed(c, g):
    """[(member, when they last paid)] of those who bought once, whose last service ended a week
    ago or more (sooner, they may be about to renew at the full price), and who have not been written to since that purchase."""
    return [(r["id"], r["last"]) for r in c.execute(
        f"""SELECT t.id,t.last FROM (SELECT m.id,max(sale.paid) AS last FROM sale JOIN member m ON m.id=sale.uid
        WHERE m.role='user' AND m.status='approved' AND sale.state='approved' AND {PAID} GROUP BY m.id) t
        WHERE t.last<=? AND NOT EXISTS(SELECT 1 FROM service s WHERE s.uid=t.id AND s.archived=0
        AND (s.ends>? OR s.ends=0 AND (s.capacity=0 OR s.capacity>s.used))) AND NOT EXISTS(SELECT 1 FROM notice WHERE id='camp/away/'||t.id||'/'||t.last)""",
        (now() - g.away_days * DAY, now() - 7 * DAY))]


def firsts(c, most):
    """(how many, the last of them) of the first purchases that took the percent for one."""
    where = """FROM sale WHERE state='approved' AND snapshot LIKE '%"deal": "first"%'"""
    return c.execute("SELECT count(*) " + where).fetchone()[0], list(c.execute(f"SELECT * {where} ORDER BY created DESC,id LIMIT ?", (most,)))


def told(c, kind):
    """How many times a campaign has written to somebody."""
    return c.execute("SELECT count(*) FROM notice WHERE id LIKE ?", (f"camp/{kind}/%",)).fetchone()[0]


def campaigns(c, g):
    at = now()

    def send(kind, id, uid, body, percent):
        hours = getattr(g, kind + "_valid")
        if percent:
            body += f"\n\n🎁 {percent}% تخفیف برای خرید بعدی شما فعال شد و تا {hours} ساعت خودکار حساب می‌شود."
        if notify(c, uid, body, f"camp/{kind}/{id}") and percent:
            c.execute("""UPDATE member SET offer=?,offer_from=?,offer_until=?
                      WHERE id=? AND (offer_until<=? OR offer<=?)""", (percent, at, at + hours * 3600, uid, at, percent))

    if g.nobuy:
        for m in quiet(c, g):
            send("nobuy", m["id"], m["id"], words.say(c, "nobuy"), g.nobuy_percent)
    if g.away:
        for uid, last in lapsed(c, g):
            send("away", f"{uid}/{last}", uid, words.say(c, "away"), g.away_percent)
    if g.unpaid:
        for r in list(c.execute(
                f"""SELECT sale.id,sale.uid,sale.snapshot FROM sale JOIN member m ON m.id=sale.uid
                WHERE m.status='approved' AND sale.state='expired' AND sale.reason IS NULL AND {PAID}
                AND sale.created>=? AND sale.created<=? AND NOT EXISTS(SELECT 1 FROM sale o WHERE o.uid=sale.uid
                AND o.created>=sale.created AND o.state IN ('quoted','pending_review','approved'))""",
                (max(g.since.get("unpaid", 0), at - DAY), at - g.unpaid_minutes * 60))):
            title = json.loads(r["snapshot"])["plan"]["title"]
            send("unpaid", f"{r['uid']}/{at // (7 * DAY)}", r["uid"],
                 words.say(c, "unpaid", plan=title), g.unpaid_percent)
    if g.after:
        for r in list(c.execute(
                f"""SELECT sale.uid,sale.snapshot FROM sale JOIN member m ON m.id=sale.uid WHERE m.status='approved'
                AND sale.state='approved' AND sale.delivery='delivered' AND {PAID} AND sale.paid>=? AND sale.paid<=?""",
                (max(g.since.get("after", 0), at - (g.after_days + 2) * DAY), at - g.after_days * DAY))):
            send("after", f"{r['uid']}/{at // (30 * DAY)}", r["uid"],
                 words.say(c, "after"), g.after_percent)
    if g.ended:
        for r in list(c.execute(
                """SELECT m.id FROM sale JOIN member m ON m.id=sale.uid JOIN service s ON s.id=sale.service_id
                WHERE sale.request_hash='trial' AND m.status='approved' AND NOT EXISTS(SELECT 1 FROM sale p WHERE p.uid=m.id
                AND p.state='approved' AND p.amount>0 AND p.request_hash<>'topup')
                AND sale.created>=? AND ((s.ends>0 AND s.ends<=?) OR (s.capacity>0 AND s.used>=s.capacity))""",
                (g.since.get("ended", 0) - 7 * DAY, at))):
            send("ended", r["id"], r["id"], words.say(c, "tested"), g.ended_percent)
    if g.trial:
        for r in list(c.execute(
                """SELECT sale.uid FROM sale JOIN member m ON m.id=sale.uid WHERE sale.request_hash='trial'
                AND m.status='approved' AND sale.state='approved' AND sale.delivery='delivered'
                AND sale.created>=? AND sale.created<=?""", (at - DAY, at - g.trial_ask * 60))):
            notify(c, r["uid"], words.say(c, "asktest"), "camp/ask/" + r["uid"])


def daily(c, g):
    import club

    club.daily(c, g)


def shop_care(c, g):
    import care

    for step in (care.sweep, care.trust, care.drip):
        step(c, g)


def accounts(c, g):
    import partner
    import perks

    for step in (perks.welcome, partner.debts, partner.purge, perks.income):
        step(c, g)


def ended_news(c, g):
    from perks import ended

    ended(c, g)


STEPS = rewards, takeback, renew, campaigns, daily, shop_care, accounts, ended_news


# ---- the channel lock

joined = {}


def channels(g):
    return [g.channel, *g.more] if g.channel else []


def outside(c, row, peer):
    """The channels this person must join first. When Telegram gives no answer nobody is kept out."""
    from telegram import Unavailable
    import bots

    g = load(c)
    missing = []
    for channel in channels(g) if g.join else []:
        if joined.get((channel, peer), 0) > time.time():
            continue
        try:
            m = bots.client(row).call("getChatMember", chat_id=channel, user_id=int(peer))
            inside = m.get("status") in ("member", "administrator", "creator") or bool(m.get("is_member"))
        except (Unavailable, HTTPException):
            inside = True
        if not inside:
            missing.append(channel)
            continue
        if len(joined) > 10_000:
            joined.clear()
        joined[channel, peer] = time.time() + 600
    return missing


def watch(c, channel):
    """Whether our bot is an admin of this channel, without which it cannot see who joined."""
    from telegram import Unavailable
    import bots

    row = bots.get(c, "sales")
    try:
        m = bots.client(row).call("getChatMember", chat_id=channel, user_id=int(row["identity"]))
        return m.get("status") == "administrator"
    except (Unavailable, ValueError, TypeError):
        return False
