"""The sales bot's screens: glass buttons under one message that changes in place.

A linked member buys, renews and pays here through the very same functions the site
uses. A screen is (text, rows); text is Telegram HTML, so everything that comes from
the database goes through esc(). A button is (label, action[, style]).
"""
import colorsys
import hashlib
import html
import io
import json
import re
import secrets
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo
from fastapi import HTTPException
import botemoji
import chains
import growth
import selling
import shop
import words
from shop import bought, check, now, renewal_block, settings

KINDS = {"panel": ("🖥", "پنل نمایندگی"), "config": ("⚡", "کانفیگ")}
GO, BUY, STOP = "primary", "success", "danger"
HOME = ("🏠 منوی اصلی", "h")
esc = html.escape
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u23E9-\u23FA\u2B00-\u2BFF]\ufe0f?")


# ---- wording

def amount(value):
    return f"{value:,}" + " تومان" if value else "رایگان"


def size(value, unit):
    gb = value / unit
    if unit == 2**30 and gb >= 1024:
        return f"{round(gb / 1024, 2):g}" + " ترابایت"
    return f"{round(gb, 2):g}" + " گیگابایت"


def ago(at):
    days = (now() - at) // 86400
    return f"{days} روز پیش" if days else "امروز"


def jalali(at):
    """A Tehran date in the Persian calendar, as customers read dates."""
    d = datetime.fromtimestamp(at, ZoneInfo("Asia/Tehran"))
    past = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334][d.month - 1]
    leap = d.year + (d.month > 2)
    days = 355666 + 365 * d.year + (leap + 3) // 4 - (leap + 99) // 100 + (leap + 399) // 400 + d.day + past
    year = -1595 + 33 * (days // 12053)
    days %= 12053
    year, days = year + 4 * (days // 1461), days % 1461
    if days > 365:
        year, days = year + (days - 1) // 365, (days - 1) % 365
    month, day = (days // 31 + 1, days % 31 + 1) if days < 186 else ((days - 186) // 30 + 7, (days - 186) % 30 + 1)
    return f"{year}/{month:02}/{day:02}"


def short(id):
    # Telegram allows 64 bytes in a button, too few for two or three of our ids.
    return hashlib.sha256(id.encode()).hexdigest()[:8]


def pick(rows, ref):
    row = next((r for r in rows if short(r["id"]) == ref), None)
    check(row, "این گزینه دیگر در دسترس نیست.")
    return row


# ---- the shape of every message: a title, what is known in a quoted card, then what to do

def box(*lines, head=""):
    lines = [f"<b>{head}</b>"] * bool(head) + [x for x in lines if x]
    return "<blockquote>" + "\n".join(lines) + "</blockquote>" if lines else ""


def page(*parts):
    return "\n\n".join(x for x in parts if x)


def hint(text):
    return f"<i>{text}</i>"


def question(tag, *parts):
    """Asks for a typed answer; the tag comes back with it."""
    return page(*parts, f"<code>#{tag}</code>")


def oops(text):
    return page("⚠️ <b>انجام نشد</b>", box(esc(text)))


def letter(body):
    """A message written ahead of time, as plain text. One that starts with a title of its own
    and an empty line is dressed like a screen; any other is shown as it was written."""
    head, _, rest = body.partition("\n\n")
    if not rest or "\n" in head or len(head) > 80 or not EMOJI.match(head):
        return ("" if EMOJI.match(body) else "🔔 ") + esc(body)
    if head.startswith("💬"):
        return page(f"<b>{esc(head)}</b>", box(esc(rest)))
    card, _, after = rest.partition("\n\n")
    known = lambda line: re.sub(r"^([^:<>]{1,30}): (.+)$", r"\1: <b>\2</b>", esc(line))
    return page(f"<b>{esc(head)}</b>", box(*map(known, card.split("\n"))), esc(after))


# ---- Telegram's shape

# What a colour says. Green: go on, pay, take. Blue: what is yours and the people behind it.
# Red: cannot be undone, or is waiting for the owner. All else stays dark, and its picture
# tells it apart; where everything is coloured nothing stands out. A blue button that starts
# with one of these is such an "all else".
CALM = set("🌐🔎⚙🎛✏📚📋📣⏳🎯💼🎁📤🔄⭐📸🔳🪙💵🔺🔶💠⏸📌➕🛒💾📜📈🏠🔔📅")


def button(item, icons):
    label, action, *style = item
    if style == [GO] and label[0] in CALM:
        style = []
    out = {"text": label[:60]}
    found = EMOJI.match(label)
    icon = found and icons.get("b", {}).get(found[0].rstrip("\ufe0f"))
    if icon and label[found.end():].strip():
        out.update(text=label[found.end():].strip()[:60], icon_custom_emoji_id=icon)
    if style:
        out["style"] = style[0]
    if action.startswith(("https://", "http://")):
        out["url"] = action
    elif action.startswith("app:"):
        out["web_app"] = {"url": action[4:]}
    elif action.startswith("copy:"):
        out["copy_text"] = {"text": action[5:][:256]}
    else:
        out["callback_data"] = action
    return out


def dress(text, icons):
    """Premium emoji in place of the plain ones; never inside <code>, where Telegram refuses them."""
    icons = (icons or {}).get("t")
    if not icons:
        return text

    def swap(m):
        icon = icons.get(m[0].rstrip("\ufe0f"))
        return f'<tg-emoji emoji-id="{icon}">{m[0]}</tg-emoji>' if icon else m[0]

    return "".join(part if part.startswith("<code>") else EMOJI.sub(swap, part)
                   for part in re.split(r"(<code>.*?</code>)", text, flags=re.S))


def airy(text):
    """Telegram on phones draws an emoji over the word after it, so three spaces keep them apart."""
    return re.sub(f"({EMOJI.pattern}) +(?=\\S)", "\\1\u00a0\u00a0 ", text)


def unaired(text):
    """What was written, from a message as Telegram gives it back."""
    return re.sub(f"({EMOJI.pattern})[ \u00a0]{{2,}}", r"\1 ", text)


def for_owner(screen):
    """A customer's screen as the owner sees it: "~" tells its buttons from those of the owner's
    menu, which use the same letters; "desk" is the way into that menu."""
    text, rows = screen
    if isinstance(rows, (str, dict)):
        return screen

    def turn(action):
        if action.startswith(("https://", "http://", "app:", "copy:")):
            return action
        return "h" if action == "desk" else "+~" + action[1:] if action.startswith("+") else "~" + action

    return text, [[(b[0], turn(b[1]), *b[2:]) for b in row] for row in rows]


def outside_app(screen):
    """The same screen for a shop whose owner has turned the mini app off: the site opens in a browser."""
    text, rows = screen
    if isinstance(rows, (str, dict)):
        return screen

    def turn(action):
        if not action.startswith("app:"):
            return action
        at, _, query = action[4:].partition("?")
        given = dict(x.split("=", 1) for x in query.split("&") if "=" in x)
        root = at.removesuffix("/app")
        return root + (f"/?selection={given['selection']}" if "selection" in given else "/#" + given["page"] if "page" in given else "")

    return text, [[(b[0], turn(b[1]), *b[2:]) for b in row] for row in rows]


def desk(origin, page=""):
    """The same for the owner's panel, whoever the site is signed in as."""
    return site(origin, page, desk=True)


def site(origin, page="", selection="", desk=False):
    """The button action that opens a page of the site inside Telegram, signed in."""
    if not origin.startswith("https://"):
        return origin + (f"/?selection={selection}" if selection else "/#" + page if page else "")
    given = "&".join(f"{k}={v}" for k, v in (("page", page), ("selection", selection), ("desk", "1" * desk)) if v)
    return f"app:{origin}/app" + ("?" + given if given else "")


def message(chat, screen, icons=None):
    """Rows of buttons, or a string: the hint of a question to be answered by typing, or a
    keyboard as Telegram takes it."""
    text, rows = screen
    out = {"chat_id": chat, "text": dress(airy(text), icons), "parse_mode": "HTML",
           "link_preview_options": {"is_disabled": True}}
    if isinstance(rows, str):
        out["reply_markup"] = {"force_reply": True, "input_field_placeholder": rows}
    elif isinstance(rows, dict):
        out["reply_markup"] = rows
    elif rows:
        out["reply_markup"] = {"inline_keyboard": [[button(b, icons or {}) for b in row] for row in rows]}
    return out


def icons(row):
    have = json.loads((row or {}).get("emoji") or "{}")
    # Of another version: not checked with Telegram yet, so the plain ones for now.
    return have if have.get("v") == botemoji.VERSION else {}


# ---- the catalogue

def catalog(c, agents=False):
    """The sections customers see, in the site's order: [(id, title, [plan, …], category)]."""
    return c.once("resource", f"catalog/{agents}", lambda: read_catalog(c, agents))


def shelf(c, uid):
    """The catalogue as this member may buy from it: not what has no server left for them."""
    import nodes

    agent = is_agent(c, uid)
    out, shut = catalog(c, agent), nodes.shut(c, agent)
    if not shut:
        return out
    left = [(id, title, [p for p in plans if p["id"] not in shut], kind) for id, title, plans, kind in out]
    return [s for s in left if s[2]]


def is_agent(c, uid):
    return bool(c.once("member", "agent/" + uid, lambda: c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()[0]))


def read_catalog(c, agents):
    rows = {"type": [], "plan": []}
    for r in c.execute("SELECT kind,id,body,enabled FROM resource WHERE kind IN ('type','plan')"):
        rows[r["kind"]].append(dict(json.loads(r["body"]), id=r["id"], on=r["enabled"]))
    for kind in rows:
        rows[kind].sort(key=lambda x: (x.get("position", 0), x["id"]))
    plans = [p for p in rows["plan"] if p["on"] and (agents or not p.get("agents"))]
    out = [(t["id"], t["title"], [p for p in plans if p.get("type_id") == t["id"] and p["category"] == t["category"]], t["category"])
           for t in rows["type"] if t["on"]]
    out += [("kind/" + kind, name, [p for p in plans if not p.get("type_id") and p["category"] == kind], kind)
            for kind, (_, name) in KINDS.items()]
    return [s for s in out if s[2]]


def meter(p):
    return p.get("reseller_meter", "traffic") if p["category"] == "panel" else "traffic"


def volume(p):
    if meter(p) != "traffic":
        return f"{str(p.get('user_limit', 0))} کاربر" if p.get("user_limit") else ""
    if p.get("unlimited_traffic"):
        return "حجم نامحدود"
    return size(p["gb"] * 2**30, 2**30) if p["category"] == "panel" else str(p["gb"]) + " گیگابایت"


def term(p):
    if meter(p) == "users":
        return ""
    return str(p["days"]) + " روز" if p.get("days") else "بدون محدودیت زمان"


def fingerprint(p, percent=0):
    """What the customer saw; a button from before a change of price must not buy."""
    seen = [p.get(k) for k in ("price", "days", "gb", "user_limit", "rules", "unlimited_traffic")] + [percent] * bool(percent)
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()[:6]


def renewals(c, s):
    """(plan it was bought with, plans it may be renewed with), as on the site."""
    import nodes

    last = bought(c, s["id"])
    if s["paused"] or s["archived"] or not growth.load(c).renewal or not nodes.allows(c, "renews", s["id"]):
        return last, []
    mapping = c.execute(
        "SELECT provider,external_id FROM provider_service WHERE service_id=?", (s["id"],)).fetchone()
    panels = {r["plan"]: r["panel"] for r in c.execute("SELECT plan,panel FROM wui_plan")}
    plans = [p for _, _, items, _ in catalog(c, is_agent(c, s["uid"])) for p in items
             if not renewal_block(s, last, mapping, panels.get(p["id"]), p)]
    plans.sort(key=lambda p: not (last and p["id"] == last["id"]))
    return last, plans


# ---- screens

def days_left(s):
    return (s["ends"] - now() + 86399) // 86400


def nudge(c, uid, mine):
    """The one thing worth doing now, or that there is none."""
    alive = [s for s in mine if state(s)[0] == "🟢"]
    soon = min((s for s in alive if s["ends"]), key=lambda s: s["ends"], default=None)
    if soon and days_left(soon) <= 5:
        return f"⏳ فقط <b>{days_left(soon)} روز</b> تا پایان <b>{esc(soon['label'] or soon['title'])}</b> مانده است.\nهمین حالا تمدید کنید تا وسط کارتان قطع نشود."
    if c.execute("SELECT 1 FROM sale WHERE uid=? AND state='quoted' AND expires>? LIMIT 1", (uid, now())).fetchone():
        return "💳 سفارشتان آماده است و فقط پرداختش مانده.\nاز «حساب کاربری» و بعد «سفارش‌ها» تمامش کنید."
    if not mine:
        return "⚡ اولین سرویستان را انتخاب کنید؛ لینک اتصال همین‌جا به دستتان می‌رسد."
    if not alive:
        return "🔴 سرویستان تمام شده و اتصالتان قطع است.\nاز «سرویس‌های من» تمدید کنید و دوباره وصل شوید."
    return "✅ همه‌چیز روبه‌راه است؛ با خیال راحت وصل بمانید."


def home(c, uid, origin):
    import bots

    m = c.execute("SELECT * FROM member WHERE id=?", (uid,)).fetchone()
    mine = own(c, uid)
    active = sum(state(s)[0] == "🟢" for s in mine)
    g = growth.load(c)
    known = box(f"📦 سرویس فعال: <b>{active}</b> از {len(mine)}" if mine else "", f"💰 موجودی: <b>{m['balance']:,} تومان</b>", head="حساب شما")
    if g.welcome:
        text = page("🔥 <b>فونیکس وریفای</b>", esc(g.welcome.replace("{name}", m["fullName"])), nudge(c, uid, mine), known)
    elif mine:
        text = page(words.screen(c, "back", name=m["fullName"]), nudge(c, uid, mine), known)
    else:
        text = page(words.screen(c, "new", name=m["fullName"]), box(
            "<b>1.</b> پلنی را که به کارتان می‌آید انتخاب کنید", "<b>2.</b> همین‌جا پرداخت کنید", "<b>3.</b> لینک را بگیرید و وصل شوید"),
            "🎁 هنوز مطمئن نیستید؟ اول رایگان تست کنید، بعد تصمیم بگیرید." if growth.may_try(c, g, uid) else
            "💬 بین پلن‌ها مانده‌اید؟ از پشتیبانی بپرسید تا با هم انتخاب کنیم.", known if m["balance"] else "")
    if g.contact:
        text = page(text, f"💬 پشتیبانی آنلاین: {g.contact}")
    shown = dict(offered(c, g), T=growth.may_try(c, g, uid), ag=g.agents or m["agent"])
    links = {"ot:" + short(x["id"]): x for x in g.links}

    def press(k):
        if k in links:
            return links[k]["title"], links[k]["value"] if links[k]["kind"] == "url" else k
        if k == "a":
            return "🔔 اعلان: روشن" if m["alerts"] else "🔕 اعلان: خاموش", "a"
        return titled(g, k), site(origin) if k == "site" else MENU_ACTIONS.get(k, k), *front(k)

    # One left alone by what is off takes the whole row.
    rows = [[press(k) for k in row if shown.get(k, True)] for row in arranged(g)[0]]
    if m["peer"] and m["peer"] == (bots.get(c, "sales") or {}).get("owner_id"):
        rows.append([("⚙️ مدیریت ربات", "desk", GO)])
    return text, [r for r in rows if r]


# The front page, row by row, until the owner arranges it; the first of a row is on the left.
MENU = [["site"], ["ag"], ["s", "b"], ["T"], ["dc"], ["w"], ["u", "I"], ["z", "tk"], ["ck"], ["ru", "wh"]]
# These have a place in the account page, so the front page does without them.
ASIDE = ["o", "n", "a"]


def front(k):
    """The colour of a button of the front page: only taking a service is green."""
    return [BUY] if k in ("b", "T") else [GO] if k in ("s", "u") else []


def arranged(g):
    """(the rows of the front page, what the owner keeps off it), every button in exactly one of them."""
    known = [*TITLES, "a", *("ot:" + short(x["id"]) for x in g.links)]
    left = dict.fromkeys(known)
    hidden = [k for k in (g.hidden if g.layout else ASIDE) if k in left]
    for k in hidden:
        left.pop(k, None)
    rows = []
    for row in g.layout or MENU:
        row = [k for k in dict.fromkeys(row) if k in left]
        for k in row:
            left.pop(k)
        if row:
            rows.append(row)
    # Made after the owner arranged the page: at the end, links two in a row.
    fresh = [k for k in left if k.startswith("ot:")]
    return rows + [[k] for k in left if k not in fresh] + [fresh[i:i + 2] for i in range(0, len(fresh), 2)], list(dict.fromkeys(hidden))


def offered(c, g):
    """The buttons of features that may be off, and whether each is on."""
    return {"T": g.trial, "I": g.referral, "wh": g.wheel, "ag": g.agents, "ru": bool(g.terms),
            "dc": g.code_list and any(x.get("public") for x in selling.codes(c))}


MENU_ACTIONS = {"ck": "lo"}
TITLES = {"b": "🛒 خرید سرویس", "T": "🎁 دریافت اکانت تست (رایگان)", "s": "📦 سرویس‌های من", "o": "🧾 سفارش‌ها",
          "u": "👤 حساب کاربری", "w": "💰 شارژ کیف پول", "wh": "🎯 گردونهٔ شانس", "I": "👥 زیرمجموعه‌گیری",
          "ck": "🔎 افزودن و بررسی کانفیگ", "dc": "🎁 کدهای تخفیف", "ag": "💼 همکاری در فروش", "n": "📣 اطلاعیه‌ها", "z": "📚 آموزش‌ها",
          "ru": "📋 قوانین", "tk": "💬 پشتیبانی", "site": "🌐 ورود به سایت"}


def titled(g, k):
    """What this button is called now; without an emoji of its own it keeps ours."""
    name = g.labels.get(k)
    return TITLES[k] if not name else name if EMOJI.match(name) else TITLES[k].split(" ", 1)[0] + " " + name


def lessons_of(c):
    return c.once("resource", "lessons", lambda: read_lessons(c))


def read_lessons(c):
    rows = [dict(json.loads(r["body"]), id=r["id"]) for r in c.execute(
        "SELECT id,body FROM resource WHERE kind='lesson' AND enabled=1")]
    if not rows:
        import care

        return care.guides(growth.load(c))
    return sorted(rows, key=lambda x: (x.get("position", 0), x["id"]))


def lessons(c, uid, origin):
    rows = lessons_of(c)
    apps = [] if not rows or rows[0].get("ours") or not growth.load(c).apps else [[("📥 برنامه‌های اتصال", "dv", GO)]]
    return page(words.screen(c, "lessons"), "💬 جایی گیر کردید؟ به پشتیبانی بنویسید تا با هم درستش کنیم."), [
        [(x["title"] if x.get("ours") else f"📚 {x['title'][:40]}", "j:" + short(x["id"]), GO)] for x in rows[:40]] + apps + [[("💬 پشتیبانی", "tk", GO)], [HOME]]


def downloads(c, uid, origin):
    """The apps of every device, for a shop whose lessons are the owner's own."""
    import care

    rows = care.guides(growth.load(c))
    return page("📥 <b>برنامه‌های اتصال</b>", "برنامهٔ دستگاه خودتان را بزنید تا صفحهٔ دانلودش باز شود."), [
        [(f"{x['title'].split(' ', 1)[0]} {name.removeprefix('📥 ')} · {x['title'].split(' ', 1)[1]}", link)] for x in rows for name, link in x["links"]] + [[("🔙 آموزش‌ها", "z")]]


def lesson(c, uid, origin, ref):
    x = pick(lessons_of(c), ref)
    steps = [s.strip() for s in x.get("steps", "").split("\n") if s.strip()]
    text = [f"📚 <b>آموزش {esc(x['title'].split(' ', 1)[1])}</b>" if x.get("ours") else f"📚 <b>{esc(x['title'])}</b>"]
    # Cut before escaping: half an entity would make Telegram refuse the message.
    if x.get("body"):
        text.append(esc(x["body"][:1200]))
    if steps:
        text.append(box(*(f"<b>{i}.</b> {esc(s[:200])}" for i, s in enumerate(steps[:10], 1)), head="قدم‌به‌قدم"))
    if len(steps) > 10 or len(x.get("body", "")) > 1200:
        text.append(hint("متن کامل در سایت است."))
    video = x.get("video", "")
    # A file uploaded to the site needs the member's session, so it opens in there.
    rows = [[("🎬 دیدن ویدیو", video if video.startswith("https://") else site(origin, "lessons"), BUY)]] if video else []
    if x.get("ours"):
        return page(*text), [[(label, link, BUY)] for label, link in x["links"]] + [[("📦 سرویس‌های من", "s", GO)], [("🔙 آموزش‌ها", "z")]]
    return page(*text), rows + [[("🌐 دیدن در سایت", site(origin, "lessons"), GO)], [("🔙 آموزش‌ها", "z")]]


def support(c, uid, origin):
    return question("support", "💬 <b>پیام به پشتیبانی</b>", "مشکلتان را بنویسید؛ یک آدم واقعی می‌خواند و جواب می‌دهد.",
                    hint("پاسخ همین‌جا برایتان می‌آید.")), "پیام به پشتیبانی"


def buy(c, uid, origin):
    if not settings(c).get("sales", True):
        return page(words.screen(c, "off"), hint("سرویس‌های فعلی شما سر جایشان هستند و کار می‌کنند.")), [[HOME]]
    sections = shelf(c, uid)
    kinds = {s[3] for s in sections}
    start = {k: starts(p for s in sections if s[3] == k for p in s[2]) for k in kinds}
    own_size = [[("🎛 خودم اندازه‌اش را تعیین می‌کنم", "S:20:30", GO)]] if growth.load(c).custom else []
    if not kinds and not own_size:
        return page("🛒 <b>خرید سرویس</b>", box("فعلاً پلنی برای فروش نیست.")), [[HOME]]
    about = {"config": ("⚡ برای خودم و خانواده‌ام", "کار، تماس تصویری، ویدیو و شبکه‌های اجتماعی؛ روی گوشی و کامپیوتر.\nلینک را می‌گیرید و وصل می‌شوید."),
             "panel": ("🖥 برای کسب‌وکارم", "مشتری و سودش مال شما، سرور و زیرساختش با ما.\nپنل آماده تحویل می‌گیرید؛ دانش فنی لازم نیست.")}
    return page(words.screen(c, "buy"),
                *(box(text, "💰 " + start[k], head=head) for k, (head, text) in about.items() if k in kinds),
                box("نه یک گیگ بیشتر، نه یک روز اضافه؛ فقط پول چیزی را می‌دهید که لازم دارید.", head="⚙️ اندازهٔ خودم") if own_size else "",
                hint("انتخاب کردن هنوز خرید نیست؛ اول قیمت و جزئیات را می‌بینید.")), [
        [(label, "c:" + kind, style)] for kind, label, style in (("config", "⚡ برای خودم می‌خواهم", BUY), ("panel", "🖥 برای فروش می‌خواهم", GO)) if kind in kinds
    ] + own_size + [[HOME]]


def starts(plans):
    """Where the prices begin, also by the day: a small number is easier to weigh."""
    p = min(plans, key=lambda p: p.get("price", 0))
    daily = round(p.get("price", 0) / p["days"], -2) if p.get("days", 0) > 1 and meter(p) != "users" else 0
    return f"از <b>{amount(p.get('price', 0))}</b>" + (f"؛ یعنی روزی حدود {daily:,.0f} تومان" if daily else "")


def category(c, uid, origin, kind):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    check(kind in KINDS)
    sections = [s for s in shelf(c, uid) if s[3] == kind]
    check(sections, "فعلاً پلنی در این دسته نیست.")
    if len(sections) == 1:
        return section(c, uid, origin, short(sections[0][0]))
    cards, buttons = [], []
    for id, title, plans, _ in sections[:40]:
        d = described(c, id)
        buttons.append([(f"{colour(d)} {title}", "t:" + short(id), GO)])
        # Its first words say what it is; the rest is on its own page.
        first = re.split(r"[؛.\n]", d.get("body", "").strip())[0].strip()
        cards.append(box(esc(first[:160]), "💰 " + starts(plans), head=f"{colour(d)} {esc(title)}"))
    return page(words.screen(c, kind), *cards[:10],
                hint("روی هرکدام بزنید تا ببینید دقیقاً چه می‌گیرید.")), buttons + [[("🔙 بازگشت", "b")]]


def described(c, id):
    """What the owner wrote about a section on the site."""
    return c.once("resource", "types", lambda: {r["id"]: json.loads(r["body"]) for r in c.execute("SELECT id,body FROM resource WHERE kind='type'")}).get(id, {})


def colour(d):
    """The section's own colour on the site, as the nearest mark there is."""
    if not re.fullmatch("#[0-9a-fA-F]{6}", d.get("color") or ""):
        return "💎"
    h, light, s = colorsys.rgb_to_hls(*(int(d["color"][i:i + 2], 16) / 255 for i in (1, 3, 5)))
    if s < .15 or light > .75:
        return "🤍"
    return next(mark for top, mark in ((.04, "❤️"), (.11, "🧡"), (.19, "💛"), (.46, "💚"), (.7, "💙"), (.92, "💜"), (1.1, "❤️")) if h <= top)


def bargain(plans):
    """(the plan that costs least for what it gives, that price in words), or None."""
    if len(plans) < 2 or any(not p.get("price") for p in plans):
        return None
    people = [p.get("user_limit", 0) if p["category"] == "panel" and meter(p) != "traffic" else
              p.get("device_limit", 1) if p["category"] == "config" and p.get("unlimited_traffic") else 0 for p in plans]
    if all(people) and len({term(p) for p in plans}) == 1:
        sizes, unit = people, "هر کاربر"
    elif not any(people) and all(p.get("gb") and not p.get("unlimited_traffic") and meter(p) == "traffic" for p in plans):
        sizes, unit = [p["gb"] for p in plans], "هر گیگ"
    else:
        return None
    each = [p["price"] / n for p, n in zip(plans, sizes)]
    low = min(each)
    return (plans[each.index(low)], f"{unit} {round(low):,} تومان") if low < max(each) * .99 else None


def section(c, uid, origin, ref):
    found = next((s for s in shelf(c, uid) if short(s[0]) == ref), None)
    check(found, "این گزینه دیگر در دسترس نیست.")
    _, title, plans, kind = found
    alone = sum(s[3] == kind for s in shelf(c, uid)) == 1
    plans, d = plans[:30], described(c, found[0])
    # What is on the buttons is not said again: here is what they have in common and which is worth most.
    terms, sizes = list(dict.fromkeys(map(term, plans))), list(dict.fromkeys(map(volume, plans)))
    facts = [x for x in d.get("features") or [] if x.strip()][:6]
    shared = [f"📅 مدت: {'، '.join(x for x in terms[:4] if x)}" if any(terms) else "",
              f"📊 {sizes[0]}" if len(sizes) == 1 and sizes[0] and not facts else ""]
    best = bargain(plans)
    more = f"⭐ <b>پیشنهاد ما: {esc(best[0]['title'])}</b>\n{best[1]}؛ کمترین قیمت در این دسته." if best else ""

    def label(p):
        plain = p["title"][:32]
        # Said only when the name does not tell the size.
        size = "" if re.search("گیگ|ترا|نامحدود|کاربر", plain) or not volume(p) else " · " + volume(p)
        return f"{'⭐' if best and p is best[0] else KINDS[kind][0]} {plain}{size} · {amount(p.get('price', 0))}"[:60]

    import perks

    found = [perks.offer(c, growth.load(c), p) for p in plans]
    percent, until = max(found)
    here = "همهٔ این پلن‌ها" if len(set(found)) == 1 else "بعضی از این پلن‌ها"
    return page(f"{colour(d)} <b>{esc(title)}</b>", f"🎁 <b>{percent}% تخفیف</b> روی {here}، تا {jalali(until)}" if percent else "", esc(d.get("body", "").strip()[:500]) if not facts else "",
                box(*("✅ " + esc(x[:100]) for x in facts), *shared, head="با این سرویس چه می‌گیرید؟" if facts else "در همهٔ این پلن‌ها") if facts or any(shared) else "",
                box(more) if more else "", hint("پلنتان را بزنید؛ تا خودتان تأیید نکنید، پولی پرداخت نمی‌شود.")), [
        [(label(p), f"p:{short(p['id'])}:-", BUY if not best or p is best[0] else GO)] for p in plans
    ] + [[("🔙 بازگشت", "b" if alone else "c:" + kind)]]


COIN_MARKS = {"USDT": "💵", "TRX": "🔺", "BNB": "🔶", "GRAM": "💠"}


# In the order customers see them, until the owner puts them otherwise.
WAYS = {"gateway": "💳 درگاه آنلاین", "card": "💳 کارت به کارت", "stars": "⭐ استارز تلگرام", "crypto": "🪙 رمزارز"}


def way_order(g):
    return list(dict.fromkeys([k for k in g.ways if k in WAYS] + [*WAYS]))


def methods(c, action, uid=None, fill=False, plan=None):
    """A button for every way of paying that is set up, and open to this member; {} in the
    action takes the way. A `plan` may be paid to some of the cards only."""
    import gateways
    import partner

    gates = gateways.offered(c, fill)
    g, only = growth.load(c), (plan or {}).get("cards")
    found = {k: [] for k in WAYS}
    found["gateway"] = [[("💳 پرداخت آنلاین" if len(gates) == 1 and not g.title else f"💳 {g.name}", action.format("g:" + ("-" if g.id == "resid" else short(g.id))), BUY)] for g in gates]
    cards, coins = [], []
    for r in c.execute("SELECT kind,id,body FROM resource WHERE kind IN ('card','crypto') AND enabled=1 ORDER BY kind,id"):
        d = json.loads(r["body"])
        if not d.get("fill" if fill else "buy", True):
            continue
        if r["kind"] == "card":
            if only and r["id"] not in only or uid and partner.no_card(c, uid):
                continue
            cards.append((d.get("position", 0), [(f"💳 کارت به کارت · {d['title']}", action.format("c:" + short(r["id"])), GO)]))
        elif chains.rate(c, d, now()):
            known = list(chains.COINS)
            place = known.index(d["coin"]) if d.get("coin") else len(known)
            name = chains.COINS[d["coin"]]["symbol"] if d.get("coin") else d["title"]
            coins.append((place, (f"{COIN_MARKS.get(name, '🪙')} {name} · {d['network']}", action.format("x:" + short(r["id"])), GO)))
    coins = [button for _, button in sorted(coins, key=lambda x: x[0])]
    found["card"] = [row for _, row in sorted(cards, key=lambda x: x[0])]
    found["crypto"] = [coins[i:i + 2] for i in range(0, len(coins), 2)]
    if g.stars and (g.star_fill if fill else g.star_buy):
        found["stars"] = [[("⭐ استارز تلگرام", action.format("s:-"), GO)]]
    return first_green([row for k in way_order(g) for row in found[k]])


def first_green(rows):
    """Of the ways to pay, the quickest is the green one."""
    return [[(*b[:2], GO if i else BUY) for b in row] for i, row in enumerate(rows)]


def destination(c, method, dest):
    kind = {"w": "wallet", "g": "gateway", "c": "card", "x": "crypto", "s": "stars"}.get(method)
    check(kind)
    if dest == "-":
        return kind, ""
    return kind, pick(c.execute("SELECT id FROM resource WHERE kind=? AND enabled=1", (kind,)), dest)["id"]


def rule_lines(p):
    rules = p.get("rules", "").strip()
    if len(rules) <= 3:
        return []
    return [box(esc(rules[:1500]), "متن کامل در سایت است." if len(rules) > 1500 else "", head="📋 قوانین"),
            hint("با ادامهٔ خرید، قوانین را می‌پذیرید.")]


def coded(c, cref):
    return next((x for x in selling.codes(c) if short(x["id"]) == cref), None) if cref else None


def plan_page(c, uid, origin, ref, service="-", cref=""):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    s = pick(own(c, uid), service) if service != "-" else None
    plans = renewals(c, s)[1] if s else [p for _, _, items, _ in shelf(c, uid) for p in items]
    p = pick(plans, ref)
    import partner
    import perks

    g = growth.load(c)
    percent, tag, code = selling.best(c, uid, p, s and s["id"], coded(c, cref))
    full = p.get("price", 0)
    price = full - growth.off(full, percent)
    title, lines = "🔄 <b>یک قدم تا ادامهٔ سرویس</b>" if s else "🧾 <b>یک قدم تا وصل شدن</b>" if p["category"] == "config" else "🧾 <b>یک قدم تا شروع فروش</b>", []
    if s:
        lines.append(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>")
    lines.append(f"💎 پلن: <b>{esc(p['title'])}</b>")
    if volume(p):
        lines.append(f"📊 حجم: <b>{volume(p)}</b>" if meter(p) == "traffic" else f"👤 ظرفیت: <b>{volume(p)}</b>")
    if term(p):
        lines.append(f"📅 مدت: <b>{term(p)}</b>")
    if g.left and p.get("cap"):
        lines.append(f"📦 مانده برای فروش: <b>{max(0, p['cap'] - shop.sold(c, p['id']))} عدد</b>")
    if p["category"] == "config" and p.get("device_limit", 1) > 1:
        lines.append(f"👤 اتصال هم‌زمان: <b>{p['device_limit']} کاربر</b>")
    old = max(p.get("old_price", 0), full)
    if percent:
        name = {"sale": "این روزها", "first": "خرید اول", "code": f"کد {esc(code)}", "agent": "همکاری"}.get(tag, "ویژهٔ شما")
        lines.append(f"🎁 تخفیف {name}: <b>{percent}%</b>")
    lines.append(f"💰 مبلغ قابل پرداخت: {f'<s>{amount(old)}</s> ' if old > price else ''}<b>{amount(price)}</b>")
    abroad = perks.dollars(c, g, price, p)
    if abroad:
        lines.append(f"▫️ به دلار: <b>{abroad}</b>")
    if old > price:
        lines.append(f"🎉 سود شما از این خرید: <b>{amount(old - price)}</b>")
    if s and not g.stack and p["category"] == "config":
        lines.append("⚠️ حجم و زمان باقی‌مانده به دورهٔ تازه <b>اضافه نمی‌شود</b>.")
    notice = described(c, p.get("type_id") or "").get("important_notice", "").strip()
    lines, note = [title, hint(esc(p["body"].strip()[:300])) if p.get("body", "").strip() else "", box(*lines),
                   box(esc(notice[:500]), head="⚠️ پیش از خرید بدانید") if notice and not s else "",
                   *rule_lines(p)], "👇 روش پرداخت را بزنید؛ نتیجه را همین‌جا خبر می‌دهیم."
    key = f"{ref}:{service}"
    # The code travels with what was seen, eight letters after its six.
    tail = f"{fingerprint(p, percent)}{short(code) if code else ''}:{secrets.token_hex(4)}"
    rows = []
    if not price and (s or p["category"] != "config" or not p.get("price") or g.single):
        rows.append([("✅ فعال‌سازی رایگان", f"y:{key}:w:-:{tail}", BUY)])
        note = "🎉 چیزی برای پرداخت نیست؛ فقط فعالش کنید."
    else:
        rows = methods(c, f"y:{key}:{{}}:{tail}", uid, plan=p)
        balance, able = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0], partner.able(c, uid)
        if able >= price:
            rows = first_green([[(f"💰 کیف پول · موجودی {amount(balance)}" if balance >= price else f"💰 خرید اعتباری · تا {amount(able)}", f"q:{key}:w:-:{tail}")], *rows])
        elif rows and g.mix and balance:
            rows.append([(f"💰 {amount(balance)} از کیف پول، بقیه از راه دیگر", f"mx:{key}:{tail}", GO)])
        elif rows:
            rows.append([("➕ شارژ کیف پول", "w", GO)])
        if not rows:
            note = "فعلاً روش پرداختی فعال نیست؛ به پشتیبانی پیام دهید."
        elif not code and any(not shop.coupon_refused(c, uid, x) for x in selling.codes(c)):
            rows.append([("🎁 کد تخفیف دارم", f"+D:{ref}:{service}", GO)])
        many = not s and p["category"] == "config" and g.bulk
        if many and not g.single:
            rows, note = [], "این پلن به صورت چندتایی فروخته می‌شود؛ تعداد را در قدم بعد انتخاب کنید."
        if many:
            rows.append([("🛒 خرید انبوه", "B:" + ref, GO)])
    back = f"r:{service}" if s else "t:" + short(next(id for id, _, items, _ in shelf(c, uid) if p in items))
    return page(*lines, note), rows + [[("🔙 بازگشت", back)]]


def confirm(c, uid, origin, ref, service, method, dest, seen, nonce):
    p = pick([p for _, _, items, _ in shelf(c, uid) for p in items], ref)
    percent = selling.best(c, uid, p, None if service == "-" else pick(own(c, uid), service)["id"], coded(c, seen[6:]))[0]
    if fingerprint(p, percent) != seen[:6]:
        return plan_page(c, uid, origin, ref, service, seen[6:])
    price = p.get("price", 0) - growth.off(p.get("price", 0), percent)
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    return (page("💰 <b>پرداخت از کیف پول</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>", f"💳 مبلغ: <b>{amount(price)}</b>",
                                                     f"💰 موجودی بعد از خرید: <b>{max(0, balance - price):,} تومان</b>",
                                                     f"🧾 به بدهی شما اضافه می‌شود: <b>{price - balance:,} تومان</b>" if price > balance else ""), "با تأیید شما، مبلغ از کیف پول کم و سفارش همان لحظه ثبت می‌شود."),
            [[("✅ بله، پرداخت کن", f"y:{ref}:{service}:{method}:{dest}:{seen}:{nonce}", BUY)],
             [("❌ انصراف", f"p:{ref}:{service}", STOP)]])


def place(c, uid, origin, ref, service, method, dest, seen, nonce):
    s = pick(own(c, uid), service) if service != "-" else None
    idem = f"telegram/{nonce}/{method}/{dest}"
    # A second tap on the same button opens the order the first one made.
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    if done:
        return order(c, uid, origin, short(done["id"]))
    p = pick([p for _, _, items, _ in shelf(c, uid) for p in items], ref)
    percent, _, code = selling.best(c, uid, p, s and s["id"], coded(c, seen[6:]))
    if fingerprint(p, percent) != seen[:6]:
        text, rows = plan_page(c, uid, origin, ref, service, seen[6:])
        return page("⚠️ این پلن همین حالا تغییر کرد؛ مشخصات تازه را ببینید.", text), rows
    kind, target = destination(c, method, dest)
    made = shop.place(c, uid, shop.Quote(plan=p["id"], service=s and s["id"], method=kind, coupon=code,
                                         destination=target, rules=p["rules"], idem=idem))
    return order(c, uid, origin, short(made["id"]))


def own(c, uid):
    return list(c.execute(
        "SELECT * FROM service WHERE uid=? AND archived=0 ORDER BY paused,CASE WHEN ends=0 THEN 1 ELSE 0 END,ends DESC", (uid,)))


def state(s):
    counted = s["bytes_per_gb"] == 1
    if s["paused"]:
        return "⏸", "تعلیق‌شده"
    if 0 < s["ends"] <= now():
        return "🔴", "منقضی‌شده"
    if not counted and s["capacity"] and s["used"] >= s["capacity"]:
        return "🔴", "حجم تمام شده"
    return "🟢", "فعال"


def services(c, uid, origin):
    rows = own(c, uid)
    if not rows:
        return page(words.screen(c, "none"), box("⚡ پلن را انتخاب کنید", "🔗 لینک را همین‌جا بگیرید", "✅ وصل شوید")), [
            [("🛒 خرید سرویس", "b", BUY)], [HOME]]
    lines, buttons = [], []
    for kind, (mark, name) in KINDS.items():
        mine = [s for s in rows if s["kind"] == kind]
        active = sum(state(s)[0] == "🟢" for s in mine)
        lines.append(f"{mark} {name}: " + (f"<b>{active}</b> فعال از {str(len(mine))}" if mine else "ندارید"))
        if mine:
            buttons.append([(f"{mark} {name} · {str(len(mine))}", "l:" + kind, GO)])
    return page("📦 <b>سرویس‌های من</b>", box(*lines), nudge(c, uid, rows)), buttons + [[HOME]]


def listing(c, uid, origin, kind):
    check(kind in KINDS)
    mark, name = KINDS[kind]
    rows = [s for s in own(c, uid) if s["kind"] == kind]
    check(rows, "در این دسته سرویسی ندارید.")

    def left(s):
        if state(s)[0] != "🟢":
            return state(s)[1]
        rest = "" if s["bytes_per_gb"] == 1 or not s["capacity"] else size(s["capacity"] - s["used"], s["bytes_per_gb"]) + " مانده"
        return " · ".join(x for x in (f"{days_left(s)} روز مانده" if s["ends"] else "", rest) if x) or "بدون محدودیت"

    return page(f"{mark} <b>{name}</b>", box(*(f"{state(s)[0]} {esc((s['label'] or s['title'])[:40])}: <b>{left(s)}</b>" for s in rows[:20])),
                hint("روی سرویس بزنید تا لینک، مصرف و تمدیدش باز شود.")), [
        [(f"{state(s)[0]} {s['label'] or s['title']}", "v:" + short(s["id"]))] for s in rows[:40]] + [
        [("🔙 بازگشت", "s")]]


def onoff(on, action):
    """The left half of a row that names a switch on its right."""
    return ("✅ روشن", action, BUY) if on else ("❌ خاموش", action)


def service(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    mark, name = state(s)
    # The table under it has the rest.
    lines, share = [], 0
    used, unit = s["used"], s["bytes_per_gb"]
    if unit != 1 and s["capacity"]:
        share = min(1, used / s["capacity"])
        lines += [f"📊 مصرف: <b>{size(used, unit)}</b> از {size(s['capacity'], unit)}",
                  f"<code>{'▰' * round(share * 10)}{'▱' * (10 - round(share * 10))}</code> {int(share * 100)}%"]
    elif unit != 1:
        lines.append(f"📊 مصرف تا امروز: <b>{size(used, unit)}</b>")
    if s["ends"] > now():
        lines.append(f"⏳ اعتبار: <b>{days_left(s)} روز مانده</b>")
    elif s["waits"] and not s["ends"]:
        lines.append(f"⏳ اعتبار: <b>{s['waits']} روز</b> از اولین اتصال")
    ending = mark != "🟢" or share >= .8 or 0 < s["ends"] <= now() + 5 * 86400
    last, plans = renewals(c, s)
    bought = c.execute("SELECT min(paid) FROM sale WHERE service_id=? AND uid=?", (s["id"], uid)).fetchone()[0]
    rest = "نامحدود" if not s["capacity"] else f"{s['capacity']} کاربر" if unit == 1 else size(max(0, s["capacity"] - used), unit)
    kind = s["type"] or (last or {}).get("type_id")
    kind = kind and c.execute("SELECT body FROM resource WHERE kind='type' AND id=?", (kind,)).fetchone()
    # The facts as a table: the value on the left, its name on the right.
    rows = [[(value, "v:" + ref), (label, "v:" + ref)] for value, label in (
        (s["title"][:40], "💎 نام پلن"), (json.loads(kind[0])["title"][:40] if kind else "", "📋 دسته‌بندی"), (jalali(bought) if bought else "", "📅 تاریخ خرید"),
        (jalali(s["ends"]) if s["ends"] else "از اولین اتصال" if s["waits"] else "نامحدود", "⏳ تاریخ انقضا"),
        (rest, "👥 ظرفیت" if unit == 1 else "📊 حجم باقی‌مانده"), (f"{mark} {name}", "⚙️ وضعیت")) if value]
    if s["kind"] == "config" and mark == "🟢":
        rows.append([("🔗 لینک اتصال و QR", f"L:{ref}:0", GO if ending and plans else BUY)])
    g = growth.load(c)
    act = [("🔄 تمدید سرویس", "r:" + ref, *[BUY] * ending)] if plans else []
    if growth.extras(g, s, c):
        act.append(("➕ افزایش حجم و زمان", "E:" + ref, GO))
    rows += [act] if act else []
    if g.autorenew and s["kind"] == "config" and (s["ends"] or s["capacity"]) and (
            s["autorenew"] or last and any(p["id"] == last["id"] for p in plans)):
        rows.append([onoff(s["autorenew"], "R:" + ref), ("🔄 تمدید خودکار", "R:" + ref)])
    rows.append([onoff(not s["mute"], "m:" + ref), ("🔔 هشدار سرویس", "m:" + ref)])
    import carebot
    import perks

    rows += carebot.extras(c, g, s, ref)
    if perks.movable(c, g, s):
        rows.append([("🔄 تغییر سرور و پروتکل", "lc:" + ref)])
    rows.append([("✏️ تغییر نام", "+rn:" + ref, GO)] * g.rename + (
        [("📤 انتقال کانفیگ", "+A:" + ref, GO)] if g.transfer and s["kind"] == "config" and not s["paused"] else []))
    rows.append([("🔑 اطلاعات اتصال در سایت", site(origin, "hub"), GO)])
    note = ("⏳ چیزی به پایانش نمانده؛ همین حالا تمدید کنید تا وسط کارتان قطع نشود." if ending and plans else "") if mark == "🟢" else "🔴 اتصال این سرویس قطع است؛ تمدیدش کنید و دوباره وصل شوید." if plans else "💬 به پشتیبانی پیام دهید تا بررسی کنیم."
    return page(f"{KINDS[s['kind']][0]} <b>{esc(s['label'] or s['title'])}</b>", box(*lines), note), [r for r in rows if r] + [[("🔙 بازگشت", "l:" + s["kind"])]]


def renew(c, uid, origin, ref):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    s = pick(own(c, uid), ref)
    last, plans = renewals(c, s)
    check(plans, "برای این سرویس فعلاً پلن تمدیدی نیست؛ به پشتیبانی پیام دهید.")
    return (page(words.screen(c, "renew"), box(f"📦 {esc(s['label'] or s['title'])}", f"{state(s)[0]} {state(s)[1]}"), "با چه پلنی تمدید شود؟"),
            [[(("⭐ پلن فعلی · " if last and p["id"] == last["id"] else "")
               + f"{p['title'][:28]} · {amount(p.get('price', 0))}", f"p:{short(p['id'])}:{ref}", BUY)] for p in plans[:30]]
            + [[("🔙 بازگشت", "v:" + ref)]])


def status(r):
    return {
        "quoted": ("⏳", "در انتظار پرداخت"), "pending_review": ("🕓", "رسید در حال بررسی"),
        "rejected": ("❌", "پرداخت رد شد"), "revoked": ("❌", "لغو شد"), "expired": ("⌛", "مهلت پرداخت گذشت"),
        "approved": ("✅", "انجام شد" if r["service_id"] is None else "تحویل شد") if r["delivery"] == "delivered" else ("⚙️", "پرداخت شد؛ در حال آماده‌سازی"),
    }.get(r["state"], ("▫️", r["state"]))


def orders(c, uid, origin):
    shop.expire(c)
    rows = list(c.execute(
        "SELECT * FROM sale WHERE uid=? AND state<>'expired' ORDER BY created DESC LIMIT 10", (uid,)))
    if not rows:
        return page("🧾 <b>سفارش‌های من</b>", "هنوز سفارشی ندارید. اولین خریدتان از همین‌جا شروع می‌شود."), [[("🛒 خرید سرویس", "b", BUY)], [HOME]]
    done = c.execute("SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved'", (uid,)).fetchone()
    open_ = sum(r["state"] == "quoted" for r in rows)
    return page("🧾 <b>سفارش‌های من</b>", box(f"✅ خرید موفق: <b>{done[0]}</b>", f"💰 جمع خرید: <b>{int(done[1]):,} تومان</b>",
                                              f"⏳ منتظر پرداخت شما: <b>{open_}</b>" if open_ else ""), hint("ده سفارش آخر:")), [
        [(f"{status(r)[0]} {json.loads(r['snapshot'])['plan']['title'][:28]} · {ago(r['created'])}", "i:" + short(r["id"]))]
        for r in rows] + [[HOME]]


def order(c, uid, origin, ref):
    shop.expire(c)
    r = pick(c.execute("SELECT * FROM sale WHERE uid=? ORDER BY created DESC", (uid,)), ref)
    snap, (mark, name) = json.loads(r["snapshot"]), status(r)
    lines = [f"🧾 <b>سفارش</b> #{ref}", box(
        f"💎 پلن: <b>{esc(snap['plan']['title'])}</b>", f"💰 مبلغ: <b>{amount(r['amount'])}</b>", f"{mark} وضعیت: <b>{name}</b>",
        "📋 علت: " + esc(r["reason"]) if r["reason"] and r["state"] in ("rejected", "revoked") else "",
        f"⏳ مهلت پرداخت: <b>{(r['expires'] - now() + 59) // 60} دقیقه</b>" if r["state"] == "quoted" else "")]
    rows, check_again = [], [("🔄 بررسی وضعیت", "i:" + ref, GO)]
    if r["state"] == "quoted":
        dest = snap.get("destination") or {}
        card = r["method"] == "gateway" and snap["gateway"].get("card")
        if card:
            total = int(float(snap["gateway"]["total"]))
            lines += [box(f"💳 {esc(' · '.join(x for x in (card['bank'], card['holder']) if x) or 'کارت مقصد')}", f"<code>{esc(card['number'])}</code>",
                          f"💰 مبلغ واریز: <b>{total:,} تومان</b>", head="واریز به کارت"),
                      "دقیقاً همین مبلغ واریز را بزنید، بعد 📸 <b>عکس رسید</b> را همین‌جا بفرستید.", hint("مبلغ واریز برای شناسایی پرداخت شماست؛ رُندش نکنید.")]
            rows = [[("📋 کپی شماره کارت", "copy:" + card["number"], GO), ("📋 کپی مبلغ", f"copy:{total}", GO)],
                    [("💳 پرداخت در صفحهٔ درگاه", snap["gateway"]["url"])], [("🔄 بررسی وضعیت", "gk:" + ref, GO)]]
        elif r["method"] == "gateway":
            lines.append("💳 سفارشتان آماده است و فقط پرداختش مانده.\nدکمهٔ زیر را بزنید؛ به محض تأیید، همین‌جا خبرتان می‌کنیم.")
            asks = snap["gateway"]["provider"] != "resid"  # These are asked, not waited for.
            rows = [[("💳 پرداخت آنلاین", snap["gateway"]["url"], BUY)], [("🔄 بررسی وضعیت", "gk:" + ref, GO)] if asks else check_again]
        elif r["method"] == "stars":
            lines.append(box(f"⭐ مقدار: <b>{snap['stars']['count']:,} استارز</b>", head="پرداخت با استارز") + "\n\nدکمهٔ زیر را بزنید؛ پرداخت همین‌جا در تلگرام انجام می‌شود.")
            rows = [[(f"⭐ پرداخت {snap['stars']['count']:,} استارز", snap["stars"]["url"], BUY)], check_again]
        elif r["method"] == "card":
            lines += [box(f"💳 {esc(dest['title'])}", f"<code>{esc(dest['destination'])}</code>", head="واریز به کارت"),
                      "دقیقاً همین مبلغ را واریز کنید، بعد 📸 <b>عکس رسید</b> را همین‌جا بفرستید.",
                      hint("شماره کارت با لمس کپی می‌شود.")]
            rows = [[("📋 کپی شماره کارت", "copy:" + dest["destination"], GO), ("📋 کپی مبلغ", f"copy:{r['amount']}", GO)]]
        else:
            coin = chains.COINS.get(dest.get("coin"))
            lines.append(box(f"🪙 مقدار: <b>{esc(snap['units'])}</b> {esc(coin['symbol'] if coin else dest.get('asset') or dest['title'])}",
                             f"🌐 شبکه: <b>{esc(dest['network'])}</b>", f"<code>{esc(dest['destination'])}</code>", head="واریز رمزارز"))
            if coin:
                lines.append("⚠️ فقط روی همین شبکه بفرستید و مقداری که به مقصد می‌رسد دقیقاً همین عدد باشد؛ کارمزد برداشت را جدا حساب کنید.")
            lines.append("بعد از واریز، <b>شناسهٔ تراکنش (TXID)</b> را همین‌جا بفرستید."
                         + (" پرداخت خودکار تأیید می‌شود." if dest.get("verify") else ""))
            rows = [[("📋 کپی آدرس", "copy:" + dest["destination"], GO), ("📋 کپی مقدار", "copy:" + snap["units"], GO)]]
        if r["method"] not in ("gateway", "stars"):
            rows.append([("❌ لغو سفارش", "x:" + ref, STOP)])
    elif r["state"] == "expired" and not r["reason"] and r["method"] in ("card", "crypto"):
        lines.append("اگر پیش از پایان مهلت واریز کرده‌اید، رسید را در پاسخ به همین پیام بفرستید و دوباره پرداخت نکنید.")
    elif r["state"] in ("pending_review", "approved") and r["delivery"] != "delivered":
        lines.append("✅ کار شما تمام است؛ بقیه‌اش با ماست.\nبه محض آماده شدن، همین‌جا خبرتان می‌کنیم.")
        rows = [check_again]
    elif r["delivery"] == "delivered" and snap["plan"]["category"] == "wallet" and r["state"] == "approved":
        rows = [[("💰 کیف پول", "w", BUY)]]
    elif r["delivery"] == "delivered" and r["service_id"]:
        # It may have been handed over, suspended or used up since.
        s, sid = next((s for s in own(c, uid) if s["id"] == r["service_id"]), None), short(r["service_id"])
        if s and s["kind"] == "config" and state(s)[0] == "🟢":
            rows.append([("🔗 لینک اتصال و QR", f"L:{sid}:0", BUY)])
        if s:
            rows.append([("📦 مشاهدهٔ سرویس", "v:" + sid, GO)])
            lines.append("🎉 سرویستان آماده است؛ همین حالا وصل شوید!" if s["kind"] == "config" else "🎉 پنلتان آماده است؛ فروش را شروع کنید!")
    return page(*lines), rows + [[("🔙 سفارش‌ها", "o")]]


def cancel(c, uid, origin, ref):
    # Not for the gateway: its link would still take the money.
    r = pick(c.execute("SELECT id FROM sale WHERE uid=? AND state='quoted' AND method NOT IN ('gateway','stars')", (uid,)), ref)
    c.execute("UPDATE sale SET state='expired',reason='لغو توسط مشتری' WHERE id=? AND state='quoted'", (r["id"],))
    return page("✅ <b>سفارش لغو شد</b>", "هر وقت خواستید، پلن‌ها همین‌جا منتظر شما هستند."), [[("🛒 خرید سرویس", "b", BUY)], [HOME]]


def account(c, uid, origin):
    m = c.execute("SELECT * FROM member WHERE id=?", (uid,)).fetchone()
    mine = own(c, uid)
    who = [f"👤 نام: <b>{esc(m['fullName'])}</b>", f"🔑 نام کاربری: <code>{esc(m['username'])}</code>",
           f"📋 شناسه: <code>{esc(uid)}</code>", f"📅 عضویت: <b>{jalali(m['registered'])}</b>"]
    lines = [f"💰 موجودی: <b>{m['balance']:,} تومان</b>"]
    for kind, (mark, name) in KINDS.items():
        rows = [s for s in mine if s["kind"] == kind]
        lines.append(f"{mark} {name}: <b>{str(sum(state(s)[0] == '🟢' for s in rows))}</b> فعال از {str(len(rows))}")
    paid = c.execute("SELECT count(*) FROM sale WHERE uid=? AND state='approved'", (uid,)).fetchone()[0]
    lines.append(f"🧾 سفارش موفق: <b>{paid}</b>")
    return page("👤 <b>حساب کاربری</b>", box(*who, head="مشخصات شما"), box(*lines, head="کیف پول و سرویس‌ها")), [
        [("➕ شارژ کیف پول", "w", BUY)],
        [("🧾 گردش حساب", "g", GO), ("🧾 سفارش‌ها", "o", GO)], [("📣 اطلاعیه‌ها", "n", GO)],
        [onoff(m["alerts"], "au"), ("🔔 اعلان تلگرام", "au")],
        [("🌐 ویرایش حساب در سایت", site(origin, "hub"), GO)], [HOME]]


def ledger(c, uid, origin):
    rows = list(c.execute("SELECT delta,reason,created FROM ledger WHERE uid=? ORDER BY created DESC LIMIT 12", (uid,)))
    text = [box(f"{'🟢 ‎+' if r['delta'] > 0 else '🔴 ‎-'}<b>{abs(r['delta']):,} تومان</b>",
                f"{esc(r['reason'][:80])} · {jalali(r['created'])}") for r in rows]
    return page("🧾 <b>گردش حساب</b>", *(text or [box("هنوز گردشی ندارید.")])), [[("🔙 بازگشت", "u")]]


SUMS = 100_000, 200_000, 500_000, 1_000_000, 2_000_000, 5_000_000


def wallet(c, uid, origin):
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    g = growth.load(c)
    if not g.fill or not methods(c, "{}", uid, True):
        return page("💰 <b>کیف پول</b>", box(f"💰 موجودی: <b>{balance:,} تومان</b>"),
                    "شارژ کیف پول فعلاً بسته است." if not g.fill else "فعلاً روش پرداختی برای شارژ فعال نیست؛ به پشتیبانی پیام دهید."), (
            [[("📤 انتقال موجودی", "+sh", GO)]] if g.shift else []) + [[("🧾 گردش حساب", "g", GO)], [HOME]]
    sums = [("💰 " + amount(x), f"e:{x}") for x in SUMS if g.fill_min <= x <= g.fill_max] or [("💰 " + amount(g.fill_min), f"e:{g.fill_min}")]
    return page(words.screen(c, "wallet"), box(f"💰 موجودی: <b>{balance:,} تومان</b>"),
                f"🎁 با شارژ از {amount(g.cashback_min)} به بالا، <b>{g.cashback_percent}%</b> هدیه می‌گیرید." if g.cashback and g.cashback_percent else "",
                "✏️ مبلغ دیگری می‌خواهید؟ به تومان همین‌جا بنویسید."), [
        sums[i:i + 2] for i in range(0, len(sums), 2)] + (
        [[("📤 انتقال موجودی", "+sh", GO)]] if g.shift else []) + [[("🧾 گردش حساب", "g", GO)], [HOME]]


def fill(c, uid, origin, value):
    g = growth.load(c)
    check(g.fill, "شارژ کیف پول فعلاً بسته است.")
    check(value.isdecimal() and g.fill_min <= int(value) <= g.fill_max,
          f"مبلغ شارژ باید بین {g.fill_min:,} و {g.fill_max:,} تومان باشد.")
    value = int(value)
    return page("➕ <b>شارژ کیف پول</b>", box(f"💰 مبلغ شارژ: <b>{amount(value)}</b>"), "از کدام راه پرداخت می‌کنید؟"), methods(
        c, f"f:{value}:{{}}:{secrets.token_hex(4)}", uid, True) + [[("🔙 بازگشت", "w")]]


def fund(c, uid, origin, value, method, dest, nonce):
    idem = f"telegram/{nonce}/{method}/{dest}"
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    kind, target = destination(c, method, dest)
    return order(c, uid, origin, short(done["id"] if done else shop.topup(c, uid, int(value), kind, target, idem)))


def alerts(c, uid, origin):
    c.execute("UPDATE member SET alerts=1-alerts WHERE id=?", (uid,))
    return home(c, uid, origin)


def account_alerts(c, uid, origin):
    alerts(c, uid, origin)
    return account(c, uid, origin)


def mute(c, uid, origin, ref):
    c.execute("UPDATE service SET mute=1-mute WHERE id=?", (pick(own(c, uid), ref)["id"],))
    return service(c, uid, origin, ref)


def notices(c, uid, origin):
    rows = list(c.execute("SELECT body,created FROM notice WHERE uid=? ORDER BY created DESC LIMIT 8", (uid,)))
    text = [box(esc(re.sub(r"\n{2,}", "\n", r["body"][:400])), hint(ago(r["created"]))) for r in rows]
    return page("📣 <b>اطلاعیه‌ها</b>", *(text or [box("اطلاعیه‌ای ندارید.")])), [[HOME]]


# ---- invitations, the free trial, extras and automatic renewal

def invite(c, uid, origin):
    g = growth.load(c)
    check(g.referral, "زیرمجموعه‌گیری فعلاً فعال نیست.")
    link = f"{origin}/?ref={short(uid)}"
    people = c.execute("SELECT count(*) FROM member WHERE inviter=?", (uid,)).fetchone()[0]
    bought_by = c.execute(f"""SELECT count(*) FROM sale JOIN member m ON m.id=sale.uid
                          WHERE m.inviter=? AND sale.state='approved' AND {growth.PAID}""", (uid,)).fetchone()[0]
    income = c.execute("""SELECT coalesce(sum(delta),0) FROM ledger WHERE uid=?
                       AND (ref LIKE 'referral/%' OR ref LIKE 'back/referral/%')""", (uid,)).fetchone()[0]
    each = "از اولین خرید هر نفر" if g.referral_once else "از هر خرید آن‌ها"
    text = "من از فونیکس وریفای استفاده می‌کنم؛ تو هم با این لینک عضو شو:"
    return page(words.screen(c, "invite"), f"لینکتان را بفرستید؛ {each} <b>{g.referral_percent}%</b> به کیف پولتان می‌آید.",
                box(f"<code>{esc(link)}</code>", head="🔗 لینک دعوت شما"),
                box(f"👤 زیرمجموعه‌ها: <b>{people}</b>", f"🛒 خریدهایشان: <b>{bought_by}</b>", f"💰 درآمد شما: <b>{income:,} تومان</b>", head="📊 آمار شما"),
                hint("لینک با لمس کپی می‌شود.")), [
        *([[("🎁 گرفتن بنر آماده", "bn")]] if g.banner else []),
        [("👥 اشتراک به مخاطبین", f"https://t.me/share/url?url={quote(link, safe='')}&text={quote(text)}", BUY)],
        [("📋 کپی لینک", "copy:" + link, GO)], [HOME]]


def trial(c, uid, origin):
    g = growth.load(c)
    check(g.trial and growth.trials(c, g), "اکانت تست فعلاً فعال نیست.")
    mine = growth.trials(c, g, uid)
    check(mine, "شما اکانت تست را قبلاً گرفته‌اید.")
    if len(mine) > 1:
        return page(words.screen(c, "trial"), "رایگان است؛ یکی را انتخاب کنید و همین حالا بگیرید." + (" از هر کدام سهم جدا دارید." if g.trial_each else "")), [
            [(f"🎁 {p['title'][:24]} · {volume(p)} · {term(p)}"[:60], "gt:" + short(p["id"]), GO if i else BUY)] for i, p in enumerate(mine)] + [[HOME]]
    p = mine[0]
    return (page(words.screen(c, "trial"),
                 box(f"📊 حجم: <b>{volume(p)}</b>", f"📅 مدت: <b>{term(p)}</b>", "💰 هزینه: <b>رایگان</b>"), "بدون پرداخت و بدون تعهد" + ("؛ هر نفر یک بار." if g.trial_max == 1 else f"؛ هر نفر تا {g.trial_max} بار.")),
            [[("🎁 همین حالا رایگان بگیرید", "gt:" + short(p["id"]), BUY)], [HOME]])


def trial_take(c, uid, origin, ref=None):
    id = pick(growth.trials(c, growth.load(c)), ref)["id"] if ref else None
    return order(c, uid, origin, short(growth.trial(c, uid, id)))


def rated(c, uid, origin, stars):
    if stars == "0":
        return page("🎉 <b>خوشحالیم که وصل شدید!</b>", "از یک تا پنج، چه امتیازی به سرویس تست می‌دهید؟"), [
            [(f"⭐ {n}", f"K:{n}") for n in range(1, 6)], [HOME]]
    check(stars in "12345" and len(stars) == 1)
    check(c.execute("SELECT trial FROM member WHERE id=?", (uid,)).fetchone()[0] is not None)
    check(c.execute("INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", ("rate/" + uid, now())).rowcount,
          "امتیاز شما قبلاً ثبت شده است.")
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    shop.tell_owner(c, f"⭐ امتیاز به اکانت تست\n\n👤 کاربر: {m['fullName']} ({m['username']})\n⭐ امتیاز: {stars} از 5", ("👤 کاربر", "m", uid), room="trial")
    return page("✅ <b>ممنون از امتیازتان</b>", "اگر راضی بودید، حالا وقت سرویس اصلی است؛ پلنتان را انتخاب کنید و وصل بمانید."), [[("🛒 خرید سرویس", "b", BUY)], [HOME]]


def extra(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    found = growth.extras(growth.load(c), s, c)
    check(found, "برای این سرویس افزایش حجم یا زمان نیست.")
    rows = [(f"{'📊' if what[0] == 'g' else '📅'} {label} · {amount(price)}", f"X:{ref}:{what}", GO) for what, label, price in found]
    return (page(words.screen(c, "extra"), box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>"), hint("لینکتان عوض نمی‌شود و هزینه از کیف پول کم می‌شود.")),
            [[r] for r in rows] + [[("🔙 بازگشت", "v:" + ref)]])


def extra_ask(c, uid, origin, ref, what):
    s = pick(own(c, uid), ref)
    found = next((x for x in growth.extras(growth.load(c), s, c) if x[0] == what), None)
    check(found, "این گزینه دیگر در دسترس نیست.")
    _, label, price = found
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    text = page("➕ <b>افزایش سرویس</b>", box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>", f"➕ افزایش: <b>{label}</b>",
                                              f"💳 هزینه: <b>{amount(price)}</b>", f"💰 موجودی شما: <b>{balance:,} تومان</b>"))
    import partner

    if partner.able(c, uid) < price:
        return page(text, f"⚠️ {price - balance:,} تومان دیگر لازم است."), [
            [("➕ شارژ کیف پول", "w", BUY)], [("🔙 بازگشت", "E:" + ref)]]
    return page(text, "انجام شود؟"), [[("✅ بله، پرداخت کن", f"Y:{ref}:{what}:{price}:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "E:" + ref, STOP)]]


def extra_buy(c, uid, origin, ref, what, price, nonce):
    s = pick(own(c, uid), ref)
    return order(c, uid, origin, short(growth.add(c, uid, s["id"], what, price, f"telegram/{nonce}/extra")))


def autorenew(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    check(growth.load(c).autorenew, "تمدید خودکار فعلاً فعال نیست.")
    c.execute("UPDATE service SET autorenew=1-autorenew WHERE id=?", (s["id"],))
    text, rows = service(c, uid, origin, ref)
    return page("" if s["autorenew"] else "✅ یک روز مانده به پایان، یا وقتی 95% حجم مصرف شد، با همان پلن از کیف پول تمدید می‌شود.", text), rows


# ---- connection links

def items_of(c, uid, ref):
    s = pick(own(c, uid), ref)
    # A panel's address and password stay on the site.
    check(s["kind"] == "config", "اطلاعات پنل فقط در سایت نشان داده می‌شود.")
    check(state(s)[0] == "🟢", "این سرویس الان فعال نیست.")
    return s, [x.strip() for x in shop.credential(s).split("\n") if x.strip()]


def at_of(items, at):
    check(at.isdecimal() and int(at) < len(items), "این لینک دیگر در دسترس نیست.")
    return int(at)


def link(c, uid, origin, ref, at):
    s, items = items_of(c, uid, ref)
    at = at_of(items, at)
    value = items[at]
    kind = "لینک سابسکریپشن" if re.match(r"https?://", value, re.I) else "لینک کانفیگ" if "://" in value else "مشخصات اتصال"
    # Telegram copies at most 256 letters with a button; a longer one is copied by touching it.
    rows = [([("📋 کپی لینک", "copy:" + value, GO)] if len(value) <= 256 else []) + [("🔳 دریافت QR", f"Q:{ref}:{at}", GO)]]
    others = [(("✅ " if i == at else "") + f"لینک {i + 1}", f"L:{ref}:{i}") for i in range(min(len(items), 20))]
    if len(items) > 1:
        rows += [others[i:i + 4] for i in range(0, len(others), 4)]
    if growth.load(c).rotate and c.execute("SELECT 1 FROM provider_service WHERE service_id=? AND provider LIKE 'wui:%'", (s["id"],)).fetchone():
        rows.append([("🔑 تعویض لینک", "ro:" + ref, GO)])
    return page(f"🔗 <b>{esc(s['label'] or s['title'])}</b>", box(f"<code>{esc(value)}</code>", head=kind),
                "👇 لینک را لمس کنید تا کپی شود، بعد در برنامهٔ اتصالتان اضافه کنید.", "⚠️ این لینک فقط مال شماست؛ هرکس داشته باشد از سرویس شما مصرف می‌کند."), rows + [
        [("📚 آموزش‌ها", "z", GO)], [("🔙 بازگشت", "v:" + ref)]]


def rotate_ask(c, uid, origin, ref):
    s = items_of(c, uid, ref)[0]
    check(growth.load(c).rotate, "تعویض لینک فعلاً فعال نیست.")
    return page(words.screen(c, "rotate"), box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>"),
                "⚠️ همهٔ دستگاه‌ها، دستگاه خودتان هم، قطع می‌شوند و باید لینک تازه را در آن‌ها بگذارید. حجم و زمان عوض نمی‌شود."), [
        [("✅ بله، لینک تازه بده", f"ry:{ref}:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "v:" + ref, STOP)]]


def rotate(c, uid, origin, ref, nonce, later):
    import carebot
    import club

    s = pick(own(c, uid), ref)
    client, external = club.rotate(c, uid, s["id"])
    if not selling.tries(c, uid, "rotate", 3):
        return oops("چند بار لینک را عوض کرده‌اید؛ یک ساعت بعد دوباره بزنید."), [[("🔙 بازگشت", "v:" + ref)]]
    carebot.fresh(c, uid, nonce)

    def shown(c, _):
        text, rows = link(c, uid, origin, ref, "0")
        return page("✅ <b>لینک تازه آماده است</b>", "لینک قبلی دیگر کار نمی‌کند.", text), rows

    return carebot.afterwards(c, uid, later, lambda: club.rotated(client, external, uid, s["id"]), shown)


def qr(c, uid, origin, ref, at, later):
    import bots

    s, items = items_of(c, uid, ref)
    value, g = items[at_of(items, at)], growth.load(c)
    row, peer = bots.get(c, "sales"), c.execute("SELECT peer FROM member WHERE id=?", (uid,)).fetchone()[0]
    later.append(lambda: bots.photo(row, peer, picture(row, value, g.logo, g.qrback), f"📸 {s['label'] or s['title']}", "qr.png",
                                    "⚠️ QR فرستاده نشد؛ کمی بعد دوباره بزنید."))


def picture(row, value, logo, back=""):
    if back:
        return laid(row, picture(row, value, logo), back)
    import qrcode

    if logo:
        return marked(row, value, logo)
    buf = io.BytesIO()
    qrcode.make(value).save(buf, format="PNG")
    return buf.getvalue()


def fetched(row, id):
    """A picture of the owner's by Telegram's id of it; the last few are remembered."""
    import bots

    if id not in LOGOS:
        while len(LOGOS) > 1:
            LOGOS.pop(next(iter(LOGOS)))
        LOGOS[id] = bots.client(row).download(id, 2_000_000)
    return LOGOS[id]


def laid(row, code, back):
    """The code in the middle of the owner's picture, still large enough to be scanned."""
    import bots
    from PIL import Image

    try:
        base = Image.open(io.BytesIO(fetched(row, back))).convert("RGB")
        base.thumbnail((1280, 1280))
        side = min(base.size) * 3 // 5
        check(side >= 300, "")
        base.paste(Image.open(io.BytesIO(code)).convert("RGB").resize((side, side), Image.NEAREST if side % 10 == 0 else Image.LANCZOS),
                   tuple((x - side) // 2 for x in base.size))
    except (bots.Unavailable, OSError, HTTPException):
        return code
    buf = io.BytesIO()
    base.save(buf, format="PNG")
    return buf.getvalue()


def marked(row, value, logo):
    """A QR with the owner's picture in its middle, small enough for the rest to be read."""
    import bots
    import qrcode
    from PIL import Image

    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
    code.add_data(value)
    code.make(fit=True)
    out, buf = code.make_image().convert("RGB"), io.BytesIO()
    try:
        side = out.size[0] // 5
        mark = Image.open(io.BytesIO(fetched(row, logo))).convert("RGB")
        mark.thumbnail((side, side))
        at = tuple((out.size[0] - x) // 2 for x in mark.size)
        out.paste("white", (at[0] - 6, at[1] - 6, at[0] + mark.size[0] + 6, at[1] + mark.size[1] + 6))
        out.paste(mark, at)
    except (bots.Unavailable, OSError):
        pass  # A plain code still connects.
    out.save(buf, format="PNG")
    return buf.getvalue()


LOGOS = {}


# ---- discount codes and handing over, answered by typing

def code_ask(c, uid, origin, ref, service):
    return question(f"off_{ref}_{service}", "🎁 <b>کد تخفیف</b>", "کد تخفیف خود را بنویسید تا روی همین سفارش حساب شود."), "کد تخفیف"


def code_given(c, uid, origin, ref, service, text):
    back = [[("🔙 بازگشت به خرید", f"p:{ref}:{service}")], [HOME]]
    if not selling.tries(c, uid, "code"):
        return oops("چند بار کد زده‌اید؛ یک ساعت بعد دوباره امتحان کنید."), back
    code, why = selling.find_code(c, text, uid)
    if not code:
        return oops(why), [[("🎁 کد دیگر", f"+D:{ref}:{service}", GO)], *back]
    text, rows = plan_page(c, uid, origin, ref, service, short(code["id"]))
    used = f"کد {esc(code['id'])}" in text
    return page("✅ کد تخفیف اعمال شد." if used else "✅ تخفیف فعلی شما از این کد بیشتر است؛ همان حساب شد.", text), rows


def give_ask(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    check(growth.load(c).transfer, "انتقال کانفیگ فعلاً فعال نیست.")
    check(not growth.busy(c, s["id"]), "این سرویس سفارش نیمه‌کاره دارد؛ اول آن را تمام یا لغو کنید.")
    return question(f"give_{ref}", "📤 <b>انتقال کانفیگ</b>", box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>"),
                    "نام کاربری گیرنده در فونیکس وریفای را بنویسید.", hint("گیرنده آن را در «حساب کاربری» ربات خودش می‌بیند.")), "نام کاربری گیرنده"


def give_to(c, uid, origin, ref, text):
    s = pick(own(c, uid), ref)
    back = [[("🔙 بازگشت", "v:" + ref)]]
    if not selling.tries(c, uid, "give"):
        return oops("چند بار امتحان کرده‌اید؛ یک ساعت بعد دوباره بزنید."), back
    to = selling.receiver(c, uid, text)
    if not to:
        return oops("کاربری با این نام پیدا نشد."), [[("✏️ دوباره می‌نویسم", "+A:" + ref, GO)], *back]
    return page("📤 <b>انتقال کانفیگ</b>", box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>", f"👤 گیرنده: <code>{esc(to['username'])}</code>"),
                "⚠️ برگشت‌پذیر نیست: از فهرست شما حذف می‌شود و لینک اتصال آن همان می‌ماند.", "منتقل شود؟"), [
        [("✅ بله مطمئنم", f"P:{ref}:{short(to['id'])}", BUY)], [("❌ نه، منصرف شدم", "v:" + ref, STOP)]]


def given(c, uid, origin, ref, to):
    check(growth.load(c).transfer, "انتقال کانفیگ فعلاً فعال نیست.")
    who = pick(c.execute("SELECT id,username FROM member WHERE role='user' AND status='approved'"), to)
    selling.give(c, uid, pick(own(c, uid), ref)["id"], who["id"])
    return page("✅ <b>کانفیگ منتقل شد</b>", box(f"👤 گیرنده: <code>{esc(who['username'])}</code>")), [[("📦 سرویس‌های من", "s", GO)], [HOME]]


# ---- several at once, and a plan of one's own size

def bulk_plan(c, uid, ref):
    g = growth.load(c)
    p = pick([p for _, _, items, kind in shelf(c, uid) for p in items if kind == "config" and p.get("price")], ref)
    check(g.bulk and settings(c).get("sales", True), "خرید انبوه فعلاً فعال نیست.")
    percent = growth.bulk_rate(c, uid, g, p)
    return g, p, p["price"] - growth.off(p["price"], percent), percent


def bulk(c, uid, origin, ref):
    g, p, each, percent = bulk_plan(c, uid, ref)
    counts = sorted({n for n in (2, 3, 5, 10, 15) if n < g.bulk_max} | {g.bulk_max})
    return (page(words.screen(c, "bulk"), box(f"💎 پلن: <b>{esc(p['title'])}</b>", f"💰 هر عدد: <b>{amount(each)}</b>",
                                             f"🎁 تخفیف حساب‌شده: <b>{percent}%</b>" if percent else ""), "چند عدد می‌خواهید؟"),
            [[(f"{n} عدد · {amount(n * each)}", f"N:{ref}:{n}", GO)] for n in counts] + [[("🔙 بازگشت", f"p:{ref}:-")]])


def counted(g, count):
    check(count.isdecimal() and 2 <= int(count) <= g.bulk_max, "این تعداد در دسترس نیست.")
    return int(count)


def short_of(value):
    """The button that fills the wallet with what is missing."""
    return ("➕ شارژ کیف پول", f"e:{max(value, shop.LEAST)}", BUY)


def bulk_ask(c, uid, origin, ref, count):
    g, p, each, percent = bulk_plan(c, uid, ref)
    n = counted(g, count)
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    text = page("🧾 <b>پیش‌فاکتور خرید انبوه</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>", f"📦 تعداد: <b>{n} عدد</b>",
                f"💳 قیمت نهایی: <b>{amount(n * each)}</b>", f"💰 موجودی شما: <b>{balance:,} تومان</b>"), *rule_lines(p))
    back = [("🔙 بازگشت", "B:" + ref)]
    import partner

    if partner.able(c, uid) < n * each:
        return page(text, f"⚠️ خرید انبوه از کیف پول است و {n * each - balance:,} تومان دیگر لازم دارید."), [
            [short_of(n * each - balance)], back]
    return page(text, "همه یک‌جا از کیف پول پرداخت شود؟"), [[("💰 پرداخت با موجودی", f"O:{ref}:{n}:{fingerprint(p, percent)}:{secrets.token_hex(4)}", BUY)], back]


def bulk_buy(c, uid, origin, ref, count, seen, nonce):
    idem = f"telegram/{nonce}/bulk"
    if not c.execute("SELECT 1 FROM sale WHERE uid=? AND idem=?", (uid, idem + "/0")).fetchone():
        g, p, _, percent = bulk_plan(c, uid, ref)
        n = counted(g, count)
        if fingerprint(p, percent) != seen:
            text, rows = bulk_ask(c, uid, origin, ref, count)
            return page("⚠️ این پلن همین حالا تغییر کرد؛ مشخصات تازه را ببینید.", text), rows
        selling.many(c, uid, p, n, idem)
    text, rows = orders(c, uid, origin)
    return page("✅ خرید انبوه ثبت شد و کانفیگ‌ها یکی‌یکی تحویل می‌شوند.", text), rows


def sized(c, gb, days):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    check(gb.isdecimal() and days.isdecimal() and len(gb) < 6 and len(days) < 6)
    return selling.custom(c, int(gb), int(days))


def custom(c, uid, origin, gb, days):
    g = growth.load(c)
    check(gb.isdecimal() and days.isdecimal())
    fit = lambda value, most: min(max(value, 1), most)
    endless = gb == "0" and g.custom_endless
    gb, days = 0 if endless else fit(int(gb), g.custom_gb_max), fit(int(days), g.custom_days_max)
    p = sized(c, str(gb), str(days))
    steps = lambda sizes, at: [[(f"‎-{n}", at(-n)) for n in sizes], [(f"‎+{n}", at(n)) for n in sizes]]
    volume_rows = steps((1, 10, 50), lambda n: f"S:{fit(gb + n, g.custom_gb_max)}:{days}")
    day_rows = steps((1, 7, 30), lambda n: f"S:{gb}:{fit(days + n, g.custom_days_max)}")
    return page(words.screen(c, "custom"),
                box(f"▫️ هر گیگ: <b>{amount(g.custom_gb_price)}</b>", f"▫️ هر روز: <b>{amount(g.custom_day_price)}</b>" if g.custom_day_price else "",
                    f"▫️ هر روز با حجم نامحدود: <b>{amount(g.custom_endless)}</b>" if g.custom_endless else "", head="تعرفه"),
                box("📊 حجم: <b>نامحدود</b>" if endless else f"📊 حجم: <b>{gb} گیگابایت</b> (تا {g.custom_gb_max})", f"📅 مدت: <b>{days} روز</b> (تا {g.custom_days_max})",
                    f"💰 قیمت: <b>{amount(p['price'])}</b>", head="سرویس شما")), [
        [("📊 حجم (گیگابایت)", f"S:{gb}:{days}", GO)], *([] if endless else volume_rows),
        *([[("📊 حجم مشخص", f"S:10:{days}") if endless else ("📊 حجم نامحدود", f"S:0:{days}", GO)]] if g.custom_endless else []), [("📅 مدت (روز)", f"S:{gb}:{days}", GO)], *day_rows,
        [("✅ ادامه و پرداخت", f"Z:{gb}:{days}", BUY)], [("🔙 بازگشت", "b")]]


def custom_page(c, uid, origin, gb, days):
    p = sized(c, gb, days)
    percent = growth.deal(c, uid, p)[0]
    price = p["price"] - growth.off(p["price"], percent)
    lines = ["🧾 <b>یک قدم تا وصل شدن</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>", f"🎁 تخفیف: <b>{percent}%</b>" if percent else "",
                                              f"💰 مبلغ قابل پرداخت: <b>{amount(price)}</b>"), *rule_lines(p)]
    action = f"W:{gb}:{days}:{{}}:{fingerprint(p, percent)}:{secrets.token_hex(4)}"
    import partner

    rows = methods(c, action, uid, plan=p)
    balance = partner.able(c, uid)
    if balance >= price:
        rows.append([(f"💰 پرداخت {amount(price)} با موجودی", action.format("w:-"), GO)])
    elif rows:
        rows.append([short_of(price - balance)])
    lines.append("👇 روش پرداخت را بزنید؛ نتیجه را همین‌جا خبر می‌دهیم." if rows else "فعلاً روش پرداختی فعال نیست؛ به پشتیبانی پیام دهید.")
    return page(*lines), rows + [[("🔙 بازگشت", f"S:{gb}:{days}")]]


def custom_buy(c, uid, origin, gb, days, method, dest, seen, nonce):
    idem = f"telegram/{nonce}/{method}/{dest}"
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    if done:
        return order(c, uid, origin, short(done["id"]))
    p = sized(c, gb, days)
    if fingerprint(p, growth.deal(c, uid, p)[0]) != seen:
        text, rows = custom_page(c, uid, origin, gb, days)
        return page("⚠️ قیمت همین حالا تغییر کرد؛ مشخصات تازه را ببینید.", text), rows
    kind, target = destination(c, method, dest)
    return order(c, uid, origin, short(selling.place_custom(c, uid, p, kind, target, idem)["id"]))


# ---- the channel lock

TXID = r"[0-9A-Za-z]{40,100}|(https?://)?[\w+/=.#%:-]{43,250}"


def open_to_all(event):
    """Support, and what proves a payment already made, work without joining the channel."""
    import clubbot

    tag = clubbot.tagged(event.get("told"))
    return bool(event.get("photo") or event.get("data", "").split(":")[0] in ("k", "i", *clubbot.SUPPORT)
                or event.get("told", "").strip().endswith("#support")
                or tag and tag[1] in ("topic", "reply")
                or re.fullmatch(TXID, event.get("text", "").strip(), re.A))


def locked(c, channels, event):
    return page(words.screen(c, "lock"), box("❌ هنوز عضو نشده‌اید.") if event.get("data") == "J" else ""), [
        *([("📣 عضویت در کانال" + (" " + x if len(channels) > 1 else ""), "https://t.me/" + x[1:], BUY)] for x in channels), [("✅ عضو شدم", "J", GO)], [("💬 پشتیبانی", "tk", GO)]]


ROUTES = {"h": (home, 0), "b": (buy, 0), "c": (category, 1), "l": (listing, 1), "u": (account, 0), "g": (ledger, 0),
          "w": (wallet, 0), "e": (fill, 1), "f": (fund, 4), "t": (section, 1), "p": (plan_page, 2), "q": (confirm, 6), "y": (place, 6),
          "s": (services, 0), "v": (service, 1), "r": (renew, 1), "o": (orders, 0), "i": (order, 1),
          "x": (cancel, 1), "a": (alerts, 0), "au": (account_alerts, 0), "m": (mute, 1), "n": (notices, 0),
          "z": (lessons, 0), "dv": (downloads, 0), "j": (lesson, 1), "k": (support, 0),
          "I": (invite, 0), "T": (trial, 0), "G": (trial_take, 0), "gt": (trial_take, 1), "K": (rated, 1), "J": (home, 0),
          "E": (extra, 1), "X": (extra_ask, 2), "Y": (extra_buy, 4), "R": (autorenew, 1),
          "L": (link, 2), "ro": (rotate_ask, 1), "D": (code_ask, 2), "A": (give_ask, 1), "P": (given, 2),
          "B": (bulk, 1), "N": (bulk_ask, 2), "O": (bulk_buy, 4), "S": (custom, 2), "Z": (custom_page, 2), "W": (custom_buy, 6)}
COMMANDS = {"/start": "h", "/menu": "h", "/plans": "b", "/services": "s", "/status": "s", "/orders": "o", "/account": "u", "/wallet": "w", "/help": "tk"}


def passed_on(r):
    """The gateway's part of an order whose receipt goes on to the gateway, else None."""
    found = json.loads(r["snapshot"]).get("gateway") if r["method"] == "gateway" else None
    return found if found and found.get("card") else None


def waiting(c, uid, methods, told):
    """The one order a receipt or transaction id belongs to."""
    shop.expire(c)
    rows = [r for r in c.execute(
        "SELECT * FROM sale WHERE uid=? AND state IN ('quoted','expired') AND created>? ORDER BY created DESC",
        (uid, now() - 3 * 86400)) if r["reason"] is None and (r["method"] in methods or "card" in methods and passed_on(r))]
    named = re.search(r"#([0-9a-f]{8})", told or "")
    if named:
        rows = [r for r in rows if short(r["id"]) == named[1]]
    else:
        rows = [r for r in rows if r["state"] == "quoted"] or rows
    check(rows, "سفارشی در انتظار رسید ندارید.")
    check(len(rows) == 1, "چند سفارش باز دارید؛ رسید را در پاسخ (Reply) به پیام همان سفارش بفرستید.")
    return rows[0]


def receipt(c, uid, origin, event, download):
    r = waiting(c, uid, ("card",), event.get("told"))
    data, there = download(event["photo"]), passed_on(r)
    if there:
        import gateways

        gateways.noapay_receipt(gateways.one(c, there["provider"]), there, data)
        return page("✅ <b>رسید به درگاه رسید.</b>", box(f"🧾 سفارش: <b>#{short(r['id'])}</b>", f"💰 مبلغ: <b>{amount(r['amount'])}</b>"),
                    "درگاه رسید را بررسی می‌کند. به محض تأیید، سرویستان همین‌جا آماده می‌شود."), [
            [("🔄 بررسی وضعیت", "gk:" + short(r["id"]), GO)], [HOME]]
    digits = re.search(r"(?<!\d)\d{4}(?!\d)", event.get("text", "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    shop.record_proof(c, uid, r["id"], "telegram/" + r["id"], digits[0] if digits else "", data)
    return page(words.screen(c, "receipt"), box(f"🧾 سفارش: <b>#{short(r['id'])}</b>", f"💰 مبلغ: <b>{amount(r['amount'])}</b>")), [
        [("🧾 وضعیت سفارش", "i:" + short(r["id"]), GO)], [HOME]]


def transaction(c, uid, origin, event):
    r = waiting(c, uid, ("crypto",), event.get("told"))
    check(not c.execute("SELECT 1 FROM proof WHERE tracking=?", (event["text"],)).fetchone(), "این تراکنش قبلاً ثبت شده است.")
    done = shop.record_proof(c, uid, r["id"], event["text"], "", None)
    return page("✅ <b>تراکنش ثبت شد.</b>", box(f"🧾 سفارش: <b>#{short(r['id'])}</b>", f"💰 مبلغ: <b>{amount(r['amount'])}</b>"),
                "در حال بررسی خودکار روی شبکه است؛ معمولاً چند دقیقه طول می‌کشد. نتیجه را همین‌جا خبر می‌دهیم."
                if done.get("checking") else "بعد از تأیید، نتیجه را همین‌جا خبر می‌دهیم."), [
        [("🧾 وضعیت سفارش", "i:" + short(r["id"]), GO)], [HOME]]


def act(c, uid, event, origin, download, later):
    import carebot
    import clubbot
    import perkbot

    tag = clubbot.tagged(event.get("told"))
    if "data" in event:
        name, *args = event["data"].split(":")
        if name == "Q" and len(args) == 2:
            return qr(c, uid, origin, *args, later)
        if name == "ry" and len(args) == 2:
            return rotate(c, uid, origin, *args, later)
        slow = carebot.LATER.get(name) or perkbot.LATER.get(name) or clubbot.LATER.get(name)
        if slow and len(args) == slow[1]:
            return slow[0](c, uid, origin, *args, later)
        if name == "bn":
            return clubbot.banner(c, uid, origin, later)
        if name == "tf" and len(args) == 1:
            return clubbot.picture(c, uid, *args, later)
        view, count = ROUTES.get(name) or clubbot.ROUTES.get(name) or carebot.ROUTES.get(name) or perkbot.ROUTES.get(name) or (home, 0)
        return view(c, uid, origin, *args) if len(args) == count else home(c, uid, origin)
    if event.get("photo"):
        if tag and tag[1] in ("topic", "reply") or event.get("told", "").strip().endswith("#support"):
            return clubbot.pictured(c, uid, tag, event)
        check(not tag, "اینجا فقط متن پذیرفته می‌شود.")
        return receipt(c, uid, origin, event, download)
    if event.get("told", "").strip().endswith("#support"):
        return clubbot.wrote(c, uid, event["text"])
    text = event["text"].strip()
    if event.get("told", "").strip().endswith("#claim") and text and not text.startswith("/"):
        return carebot.claimed(c, uid, origin, text, later)
    if tag and text and not text.startswith("/"):
        return clubbot.answered(c, uid, origin, tag, text)
    asked = re.search(r"#(off|give)_([0-9a-f]{8})(?:_([0-9a-f]{8}|-))?$", event.get("told", "").strip())
    if asked and text and not text.startswith("/"):
        if asked[1] == "give":
            return give_to(c, uid, origin, asked[2], text)
        return code_given(c, uid, origin, asked[2], asked[3] or "-", text)
    if text in COMMANDS:
        return {**ROUTES, **clubbot.ROUTES}[COMMANDS[text]][0](c, uid, origin)
    if re.fullmatch(TXID, text, re.A):
        return transaction(c, uid, origin, event)
    typed = re.sub(r"[\s,٬،]|تومان", "", text).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    if re.fullmatch(r"[0-9]{4,12}", typed):
        return fill(c, uid, origin, typed)
    if text.startswith("/"):
        return None
    text, rows = home(c, uid, origin)
    return page("🔎 این پیام را متوجه نشدم؛ لطفاً از دکمه‌ها انتخاب کنید.", text), rows


def member(c, uid, event, origin, download, later=None):
    """A screen, or None to stay silent. What a refused step had begun is undone;
    what must follow the reply, like a picture, goes into `later`."""
    c.execute("SAVEPOINT step")
    try:
        out = act(c, uid, event, origin, download, [] if later is None else later)
    except HTTPException as error:
        c.execute("ROLLBACK TO SAVEPOINT step")
        out = oops(str(error.detail)), [[("🧾 سفارش‌ها", "o"), ("📦 سرویس‌ها", "s")], [HOME]]
    c.execute("RELEASE SAVEPOINT step")
    return out


def alert(body, renew=None, origin=""):
    """A notice as Telegram shows it. "+" keeps the notice and opens a new message."""
    rows = [[("🔄 تمدید سرویس", "+r:" + short(renew), BUY)]] if renew else []
    rows.append([("🏠 منوی اصلی", "+h", GO)] + ([("🌐 ورود به سایت", site(origin), GO)] if origin.startswith("https://") else []))
    if body.startswith("💬"):
        rows.insert(0, [("💬 پاسخ", "+k", BUY)])
        return letter(body), rows
    if body.startswith("🧪"):
        return letter(body), [[("👍 وصل شدم", "+K:0", BUY), ("👎 وصل نمی‌شود", "+k", STOP)], *rows]
    if body.startswith("🎁"):
        return letter(body), [[("🛒 خرید سرویس", "+b", BUY)], *rows]
    return letter(body), rows
