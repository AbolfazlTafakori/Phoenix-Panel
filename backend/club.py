"""Tickets, money between members, the wheel of luck, resellers, finding a service by its
link, and who else hears what the owner hears. The screens are in clubbot.py and deskbot.py."""
import json
import re
import secrets
from datetime import datetime, timedelta
from urllib.parse import unquote
from zoneinfo import ZoneInfo
import growth
import shop
from shop import check, key, notify, now, wallet

DAY = 86400
TOPICS = {"tech": ("⚡", "مشکل اتصال"), "pay": ("💳", "پرداخت و سفارش"), "etc": ("💬", "سؤال دیگر")}

# News with a group of its own, if the owner wishes.
ROOMS = {"receipt": "🧾 رسید و پرداخت", "order": "📦 سفارش و تحویل", "ticket": "💬 تیکت‌ها", "join": "👤 عضو تازه", "trial": "🎁 اکانت تست",
         "income": "📊 گزارش درآمد", "server": "🖥 وضعیت سرورها", "ended": "⌛ پایان سرویس‌ها"}

# What the owner may leave to a helper: {area: (title, buttons, questions answered by typing)}.
# A button that is in none of them is the owner's alone; see test_powers.
AREAS = {k: (title, frozenset(buttons.split()), frozenset(asks.split())) for k, (title, buttons, asks) in {
    "pay": ("🧾 سفارش و رسید", "r k K x X o i z qu", "reject"),
    "send": ("📦 تحویل سفارش", "d t D o i", "deliver"),
    "join": ("👤 تأیید عضویت", "j m", ""),
    "tick": ("💬 تیکت‌ها", "tl tw tv tq tf aR aS", "reply"),
    "user": ("👥 اطلاعات کاربران", "u m s S v ps", "say find whom"),
    "stat": ("📊 آمار و گزارش", "st g e tt tp xu", ""),
    "bal": ("💰 تغییر موجودی و اعتبار", "c ul uc uv pw", "credit daymax line"),
    "srv": ("⚡ تغییر و تعلیق سرویس‌ها", "V W uo uq uO to un", ""),
    "ban": ("🔴 مسدود کردن کاربر", "B", ""),
    "mint": ("🔑 ساخت انبوه اکانت", "mk mb mi mp mq my ml mf", "many"),
    "cast": ("📣 پیام و هدیهٔ همگانی", "a A cx up uy pl pg gf gh gj gq gd gc gk ta ty fi", "all panel config agent gift ungift present revive"),
    "serv": ("🖥 سرورها", "sv or oy nr np nd nt nw nl nj", "ntitle nname ncap"),
    "sect": ("📋 دسته‌های فروش", "kt kx kv po pm kd ky", "kname kbody kfeat knew"),
    "plan": ("💎 پلن‌ها", "p w P T y pq pa pf sk sD sY po pm pk pt pd py ps tm tn M O nk nm", "dripch pusd pnew price pname psize pbody pafter pcap pcopy stock"),
    "words": ("🔗 دکمه‌ها و متن‌ها", "tx lk lj lq lx lb lz ly la lm lr wd wg wv wz tg tz tD tR le lw lt lD lY an aD xw ns nv nz nb ni",
              "label link linkname linkbody subject word welcome terms lesson contact wordsin answer banner logo qrback weblogo napp device"),
    "disc": ("🎁 تخفیف‌ها", "cp fu cv cs cu ct ca of ov oD cm", "coupon each offer"),
    "deal": ("💼 همکاران فروش", "gl gr gz gv gu gx gy ga gs ra gn na", "percents raffle"),
    "ways": ("💳 درگاه‌ها و کارت‌ها", "fi gw gt yg ye yt yu yd yy yk yc ym wa wt wu wx wy wo wm wk", "gkey gcash gname card wcash wname coin wdest"),
    "set": ("⚙️ تنظیمات ربات", "tx cr l L Q lp cm jx rc rx rd ro b N", "channel report room packs dayp faces"),
}.items()}
# What a helper has until the owner says otherwise.
USUAL = "pay", "send", "join", "tick", "user"
# The page of a feature belongs to the area it is about; the rest are the settings of the bot.
ABOUT = {"stars": "ways", "card_buyers": "ways", "trust": "ways", "fill": "ways", "cashback": "ways", "lend": "ways", "dollar": "ways", "mix": "ways", "first": "disc", "nobuy": "disc", "away": "disc", "unpaid": "disc", "after": "disc", "ended": "disc",
         "custom": "plan", "drip": "plan", "trial": "plan", "agents": "deal"}


def areas(c, peer):
    """The areas this helper works in."""
    return growth.load(c).powers.get(peer, USUAL)


def may(action, areas=USUAL):
    """Whether a helper with these areas may press this button of the owner's menu."""
    name, *args = action.lstrip("+").split(":")
    if name == "h":
        return True
    if name in ("E", "F", "FT", "M", "O") or name == "f" and args[:1] == ["grow"]:
        feature = args[0] if args else ""
        if name == "f":
            from adminbot import grown

            feature = (grown(args[-1]) or ("",))[0]
        return ABOUT.get(feature, "set") in areas
    if name == "f":
        return bool(args) and any(args[0] in AREAS[k][2] for k in areas if k in AREAS)
    if name == "J":
        # Letting people in is one thing, and blocking a member or taking one back another.
        return ("join" if args[-1:] == ["pending"] else "ban") in areas
    return any(name in AREAS[k][1] for k in areas if k in AREAS)


# ---- tickets

def topics(c):
    """{key: (mark, name)} of what a ticket may be about, as the owner has it."""
    split = lambda x: tuple(x.split(" ", 1)) if " " in x else ("💬", x)
    return {k: split(v) for k, v in growth.load(c).topics.items()} or TOPICS


def about(c, key):
    """The name of a ticket's subject, also of one the owner has since removed."""
    return (topics(c).get(key) or TOPICS.get(key) or ("💬", "گفتگو"))[1]


def line(c, ticket, mine, text, photo=None):
    """The id of the new line."""
    # Two lines in one second still keep their order.
    last = c.execute("SELECT max(created) FROM ticket_line WHERE ticket=?", (ticket,)).fetchone()[0] or 0
    at = max(now() * 1000, last + 1)
    id = key()
    c.execute("INSERT INTO ticket_line(id,ticket,mine,body,created,photo) VALUES(?,?,?,?,?,?)", (id, ticket, int(mine), text, at, photo))
    c.execute("UPDATE ticket SET state=?,updated=? WHERE id=?", ("open" if mine else "answered", now(), ticket))
    return id


def pictures(c, ticket):
    """The newest pictures of a ticket, oldest first."""
    return list(c.execute("SELECT id,mine,photo FROM ticket_line WHERE ticket=? AND photo IS NOT NULL ORDER BY created DESC LIMIT 4", (ticket,)))[::-1]


def write(c, uid, text, topic="etc", ticket=None, photo=None):
    """A member's words, into this ticket, else a new one. Without a topic asked for,
    what they write goes on in the ticket that is already open."""
    text = text.strip() or "📸 عکس" * bool(photo)
    check(text, "متن خالی است.")
    if ticket is None and topic == "etc":
        row = c.execute("SELECT id FROM ticket WHERE uid=? AND state<>'closed' ORDER BY updated DESC LIMIT 1", (uid,)).fetchone()
        ticket = row and row[0]
    if ticket is None:
        check(topic in topics(c) or topic == "etc")
        ticket = key()
        c.execute("INSERT INTO ticket(id,uid,topic,state,created,updated) VALUES(?,?,?,'open',?,?)", (ticket, uid, topic, now(), now()))
    id = line(c, ticket, True, text, photo)
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    shop.tell_owner(c, f"💬 تیکت از {m['fullName']} ({m['username']})\n\n{text}",
                    ("💬 پاسخ", "f:reply", ticket), *[("📸 دیدن عکس", "tf", id)] * bool(photo), ("👤 کاربر", "m", uid), room="ticket")
    return ticket


def answer(c, admin, ticket, text, photo=None):
    text = text or "📸 عکس"
    line(c, ticket["id"], False, text, photo)
    notify(c, ticket["uid"], "💬 پاسخ پشتیبانی\n\n" + text, photo=photo)
    shop.audit(c, admin, "message", ticket["uid"])


def thread(c, ticket, room=3000):
    """The newest lines that fit, oldest first: [(mine, text)]."""
    out = []
    for r in c.execute("SELECT mine,body FROM ticket_line WHERE ticket=? ORDER BY created DESC LIMIT 20", (ticket,)):
        body = r["body"][:500] + ("…" if len(r["body"]) > 500 else "")
        # An escaped letter takes up to six places.
        room -= len(body) + 5 * sum(body.count(x) for x in "&<>\"'") + 40
        if room < 0:
            break
        out.append((r["mine"], body))
    return out[::-1]


# ---- a message to many, which can still be stopped

def cast(c, people, nonce, text="", copy=None, pin=False):
    """`copy` is (the owner's chat, their message, whether to forward it): anything Telegram can
    send. Its words, if any, are also written among the site's notices."""
    for uid in people:
        what = dict(cast=nonce, copy=copy, pin=pin)
        if text:
            notify(c, uid, text, **what)
        else:
            shop.push(c, uid, key(), **what)


def casting(c, nonce=None):
    """(id, sent, waiting) of this message to many, or of the last one; None when there is none."""
    if not nonce:
        row = c.execute("SELECT body FROM jobs WHERE kind='alert' AND body LIKE ? ORDER BY due DESC LIMIT 1", ('%"cast": "%',)).fetchone()
        if not row:
            return None
        nonce = json.loads(row[0])["cast"]
    states = {r["state"]: r["n"] for r in c.execute("SELECT state,count(*) AS n FROM jobs WHERE kind='alert' AND body LIKE ? GROUP BY state",
                                                    (f'%"cast": "{nonce}"%',))}
    return nonce, states.get("done", 0), states.get("ready", 0) + states.get("running", 0)


def uncast(c, admin, nonce):
    """Those it has not reached yet are not written to, on the site either."""
    mine = (f'%"cast": "{nonce}"%',)
    c.execute("DELETE FROM notice WHERE id IN (SELECT id FROM jobs WHERE kind='alert' AND state='ready' AND body LIKE ?)", mine)
    n = c.execute("UPDATE jobs SET state='cancelled' WHERE kind='alert' AND state='ready' AND body LIKE ?", mine).rowcount
    shop.audit(c, admin, "uncast", nonce)
    return n


# ---- several accounts at once, for the owner to hand out

def shopper(c):
    """The account the owner buys with, made the first time it is needed. It has no
    password: it is opened from the owner's Telegram only."""
    import bots

    bot, _, owner = bots.sales(c)
    if not bot or not owner:
        return None
    found = c.execute("SELECT id,status FROM member WHERE role='user' AND bot=? AND peer=?", (bot, owner)).fetchone()
    if found:
        return found["id"] if found["status"] == "approved" else None
    admin = c.execute("SELECT fullName FROM member WHERE role='admin'").fetchone()
    uid = "PV-" + secrets.token_hex(8).upper()
    c.execute("""INSERT INTO member(id,username,fullName,phone,handle,salt,password,role,status,registered,bot,peer,linkedAt,alerts)
                 VALUES(?,?,?,'','',?,'!','user','approved',?,?,?,?,1)""",
              (uid, "owner_shop_" + secrets.token_hex(3), admin["fullName"] if admin else "مدیر", secrets.token_hex(16), now(), bot, owner, now()))
    return uid


def mint(c, admin, plan, count, nonce, node=None):
    uid = shopper(c)
    check(uid, "حساب خرید مدیر در دسترس نیست؛ اول ربات فروش را وصل کنید.")
    check(1 <= count <= 50, "هر بار بین 1 تا 50 اکانت.")
    for i in range(count):
        shop.granted(c, admin, shop.Grant(uid=uid, plan=plan, idem=f"telegram/{nonce}/mint/{i}"), quiet=True, node=node)


def minted(c, nonce):
    """The orders of one batch, in their order."""
    return sorted(c.execute("SELECT * FROM sale WHERE idem LIKE ?", (f"telegram/{nonce}/mint/%",)), key=lambda r: int(r["idem"].rsplit("/", 1)[1]))


# ---- another link for the same service

def rotate(c, uid, sid):
    """Reads what must be asked of the panel; the asking is slow and is done by turned()."""
    from wui import client_for

    check(growth.load(c).rotate, "تعویض لینک فعلاً فعال نیست.")
    s = c.execute("SELECT * FROM service WHERE id=? AND uid=? AND archived=0 AND paused=0 AND kind='config'", (sid, uid)).fetchone()
    link = c.execute("SELECT provider,external_id FROM provider_service WHERE service_id=?", (sid,)).fetchone()
    check(s and link and link["provider"].startswith("wui:") and link["external_id"].isdecimal(), "لینک این سرویس خودکار عوض نمی‌شود؛ به پشتیبانی پیام دهید.")
    check(not growth.busy(c, sid), "این سرویس سفارش نیمه‌کاره دارد؛ اول آن را تمام یا لغو کنید.")
    return client_for(c, link["provider"].removeprefix("wui:")), link["external_id"]


def rotated(client, external, uid, sid):
    """Every old file stops working on the panel, then the new link is kept."""
    from database import conn

    link = client.rotate(external)
    with conn(True) as c:
        check(c.execute("UPDATE service SET credential=? WHERE id=? AND uid=? AND archived=0",
                        (shop.cipher().encrypt(link.encode()).decode(), sid, uid)).rowcount, "سرویس یافت نشد.")
        shop.audit(c, uid, "rotate", sid)


# ---- the services a link belongs to

def find_link(c, text):
    """The service this link or text connects to, or None."""
    wanted = text.strip().split("#")[0]
    if len(wanted) < 12:
        return None
    box = shop.cipher()
    for s in c.execute("SELECT * FROM service WHERE archived=0 AND kind='config'"):
        try:
            value = box.decrypt(s["credential"].encode()).decode()
        except Exception:
            continue  # Sealed with another key: it is not something we can compare.
        if any(x.strip().split("#")[0] == wanted for x in value.split("\n")):
            return s
    return None


def named(c, text, most=20):
    """The services that go by this name, or a part of it: the customer's own, the one on the
    panel, or what stands after # in a ready-made link."""
    from naming import account_name
    from management import normalize

    wanted = normalize(text)
    if len(wanted) < 3:
        return []
    rows = {s["id"]: s for s in c.execute("SELECT * FROM service WHERE archived=0 ORDER BY id")}
    names = {id: [s["label"]] for id, s in rows.items()}
    made = set()
    for r in c.execute("SELECT id,service_id,snapshot FROM sale WHERE service_id IS NOT NULL AND requested IS NULL"):
        made.add(r["service_id"])
        if r["service_id"] in rows and '"wui_panel"' in r["snapshot"]:
            p = json.loads(r["snapshot"])["plan"]
            names[r["service_id"]].append(account_name(p.get("username_template"), r["id"], p.get("buyer_name", ""), "pv-" + r["id"],
                                                       p.get("prefix", ""), p.get("suffix", "")))
    for id in rows.keys() - made:
        names[id].append(rows[id]["title"])  # Brought by its link, it is called what the panel calls it.
    found = [rows[id] for id, xs in names.items() if any(wanted in normalize(x or "") for x in xs)]
    if not found:
        for s in rows.values():
            if s["kind"] == "config" and wanted in normalize(" ".join(unquote(x.partition("#")[2]) for x in sealed(s).split("\n"))):
                found.append(s)
    return found[:most]


def sealed(s):
    try:
        return shop.cipher().decrypt(s["credential"].encode()).decode()
    except Exception:
        return ""


# ---- money from one member to another

def send(c, uid, to, value, nonce):
    g = growth.load(c)
    check(g.shift, "انتقال موجودی فعلاً فعال نیست.")
    check(g.shift_min <= value <= 10**12, f"حداقل انتقال {g.shift_min:,} تومان است.")
    ref = f"shift/{uid}/{nonce}"
    if c.execute("SELECT 1 FROM ledger WHERE ref=?", (ref,)).fetchone():
        return
    # Always in the same order, so two people sending to each other never wait for ever.
    people = {}
    for id in sorted((uid, to)):
        people[id] = c.execute("SELECT username,balance,status,role FROM member WHERE id=?" + shop.lock, (id,)).fetchone()
    check(uid != to and people[to] and people[to]["status"] == "approved" and people[to]["role"] == "user", "این کاربر در دسترس نیست.")
    check(people[uid]["balance"] >= value, "موجودی کیف پول شما کافی نیست.")
    wallet(c, uid, -value, ref, uid, f"انتقال به {people[to]['username']}")
    wallet(c, to, value, ref + "/in", uid, f"انتقال از {people[uid]['username']}")
    shop.audit(c, uid, "shift", to)
    notify(c, to, f"💰 کیف پول شما شارژ شد\n\n💰 مبلغ: {value:,} تومان\n👤 فرستنده: {people[uid]['username']}")


# ---- the wheel

def turn(c, uid):
    """Seconds until this member's next turn; None when the wheel is not for them."""
    g = growth.load(c)
    if not g.wheel or g.wheel_buyers and not c.execute(
            f"SELECT 1 FROM sale WHERE uid=? AND state='approved' AND {growth.PAID}", (uid,)).fetchone():
        return None
    last = c.execute("SELECT spun FROM member WHERE id=?", (uid,)).fetchone()[0]
    return max(0, last + g.wheel_days * DAY - now())


def claim(c, uid):
    """Takes this member's turn before anything is won with it; when that was."""
    left = turn(c, uid)
    check(left is not None, "گردونهٔ شانس برای شما فعال نیست.")
    g, at = growth.load(c), now()
    check(left == 0 and c.execute("UPDATE member SET spun=? WHERE id=? AND spun<=?", (at, uid, at - g.wheel_days * DAY)).rowcount,
          "نوبت بعدی شما هنوز نرسیده است.")
    return at


def won(c, uid, prize, at):
    if prize:
        wallet(c, uid, prize, f"wheel/{uid}/{at}", None, "جایزهٔ گردونهٔ شانس")
    return prize


def spin(c, uid):
    """The prize in toman; 0 is a turn without one."""
    at, g = claim(c, uid), growth.load(c)
    if secrets.randbelow(100) >= g.wheel_chance:
        return 0
    steps = (g.wheel_max - g.wheel_min) // 1000
    return won(c, uid, g.wheel_min + 1000 * secrets.randbelow(steps + 1), at)


# ---- who else hears the owner's news

def listeners(c, buttons, room="order"):
    """Where a message to the owner also goes: [(place, buttons)]."""
    g = growth.load(c)
    # These were news of orders before they had a place of their own.
    place = g.rooms.get(room) or room in ("income", "server", "ended") and g.rooms.get("order") or g.report
    out = [(place, ())] if place else []
    theirs = ((peer, [b for b in buttons if may(b[1], areas(c, peer))]) for peer in g.helpers)
    return out + [(peer, mine) for peer, mine in theirs if mine]


def listens(c, to):
    g = growth.load(c)
    return to in (g.report, *g.rooms.values(), *growth.channels(g), g.drip_channel or None) or to in g.helpers


def daily(c, g):
    """Yesterday's sales, once, after midnight in Tehran."""
    if not g.daily:
        return
    from management import TOPUP

    midnight = datetime.now(ZoneInfo("Asia/Tehran")).replace(hour=0, minute=0, second=0, microsecond=0)
    end, start = int(midnight.timestamp()), int((midnight - timedelta(days=1)).timestamp())
    if g.since.get("daily", 0) >= end or not c.execute(
            "INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", (f"daily/{end}", now())).rowcount:
        return
    sold = c.execute("SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE state='approved' AND paid>=? AND paid<? AND snapshot NOT LIKE ?",
                     (start, end, TOPUP)).fetchone()
    filled = c.execute("SELECT coalesce(sum(amount),0) FROM sale WHERE state='approved' AND paid>=? AND paid<? AND snapshot LIKE ?",
                       (start, end, TOPUP)).fetchone()[0]
    joined = c.execute("SELECT count(*) FROM member WHERE role='user' AND registered>=? AND registered<?", (start, end)).fetchone()[0]
    shop.tell_owner(c, f"📊 گزارش دیروز\n\n💰 فروش: {sold[1]:,} تومان\n🧾 سفارش: {sold[0]} عدد\n➕ شارژ کیف پول: {filled:,} تومان\n👤 عضو تازه: {joined} نفر", room="income")


# ---- the owner's presents

def coupon(c, admin, text):
    """A code from one line: its name, percent, how many times it may be used, and how
    many of those by one person."""
    typed = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٪", "0123456789%")).split()
    each = typed.pop() if len(typed) == 4 else "0"
    check(len(typed) == 3 and re.fullmatch(r"[0-9]{1,3}", each) and re.fullmatch(r"[A-Za-z0-9_-]{3,30}", typed[0])
          and re.fullmatch(r"[0-9]{1,3}%?", typed[1]) and re.fullmatch(r"[0-9]{1,7}", typed[2]),
          "با فاصله بنویسید: کد، درصد، تعداد کل و اگر خواستید سقف هر نفر. مثلاً YALDA 20 100 1")
    id, percent, limit = typed[0], int(typed[1].rstrip("%")), int(typed[2])
    check(1 <= percent <= 100 and limit >= 1, "درصد باید بین 1 و 100 و تعداد دست‌کم 1 باشد.")
    check(not any(r["id"].lower() == id.lower() for r in c.execute("SELECT id FROM resource WHERE kind='coupon'")), "این کد قبلاً ساخته شده است.")
    shop.store(c, admin, shop.Resource(kind="coupon", id=id, title=id, percent=percent, limit=limit, each=int(each)))
    return id


def tops(c, what):
    """[(member id, name, figure)] of the ten first."""
    from management import TOPUP

    bought = "SELECT uid,sum(amount) AS n FROM sale WHERE state='approved' AND snapshot {} LIKE ? GROUP BY uid"
    query, values = {
        "buy": (bought.format("NOT"), (TOPUP,)),
        "deal": (bought.format("NOT").replace("GROUP", "AND uid IN (SELECT id FROM member WHERE agent>0) GROUP"), (TOPUP,)),
        "cust": (bought.format("NOT").replace("GROUP", "AND uid IN (SELECT id FROM member WHERE agent=0) GROUP"), (TOPUP,)),
        "fill": (bought.format(""), (TOPUP,)),
        "have": ("SELECT uid,count(*) AS n FROM service WHERE archived=0 AND paused=0 AND (ends=0 OR ends>?) AND (capacity=0 OR capacity>used) GROUP BY uid", (now(),)),
        "rich": ("SELECT id AS uid,balance AS n FROM member WHERE role='user'", ()),
    }[what]
    return [(r["id"], r["fullName"] or r["username"], r["n"]) for r in c.execute(
        f"SELECT m.id,m.fullName,m.username,t.n FROM ({query}) t JOIN member m ON m.id=t.uid WHERE t.n>0 ORDER BY t.n DESC,m.id LIMIT 10", values)]


def link_of(text):
    """(title, address or text) of a button the owner describes: a title, then what it opens."""
    title, _, value = text.strip().partition("\n")
    title, value = title.strip(), value.strip()
    check(title and value and len(title) <= 40, "خط اول نام دکمه (تا 40 حرف) و از خط دوم لینک یا متن آن را بنویسید.")
    return title, value


def is_url(value):
    return bool(re.fullmatch(r"https?://[^\s/]+\.[^\s/]+\S*", value))
