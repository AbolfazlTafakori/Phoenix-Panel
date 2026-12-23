"""The sales bot's screens: glass buttons under one message that changes in place.

A linked member buys, renews and pays here through the very same functions the site
uses. A screen is (text, rows); text is Telegram HTML, so everything that comes from
the database goes through esc(). A button is (label, action[, style]).
"""
import hashlib
import html
import json
import re
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from fastapi import HTTPException
import botemoji
import chains
import shop
from bot_selection import handoff
from shop import bought, check, now, renewal_block, settings

KINDS = {"panel": ("🖥", "پنل نمایندگی"), "config": ("⚡", "کانفیگ")}
GO, BUY, STOP = "primary", "success", "danger"
HOME = ("🏠 منوی اصلی", "h")
esc = html.escape
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u23E9-\u23FA\u2B50]\ufe0f?")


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


# ---- Telegram's shape

def button(item, icons):
    label, action, *style = item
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


def site(origin, page="", selection=""):
    """The button action that opens a page of the site inside Telegram, signed in."""
    if not origin.startswith("https://"):
        return origin + (f"/?selection={selection}" if selection else "/#" + page if page else "")
    given = "&".join(f"{k}={v}" for k, v in (("page", page), ("selection", selection)) if v)
    return f"app:{origin}/app" + ("?" + given if given else "")


def message(chat, screen, icons=None):
    """Rows of buttons, or a string: the hint of a question to be answered by typing."""
    text, rows = screen
    out = {"chat_id": chat, "text": dress(text, icons), "parse_mode": "HTML",
           "link_preview_options": {"is_disabled": True}}
    if isinstance(rows, str):
        out["reply_markup"] = {"force_reply": True, "input_field_placeholder": rows}
    elif rows:
        out["reply_markup"] = {"inline_keyboard": [[button(b, icons or {}) for b in row] for row in rows]}
    return out


def icons(row):
    have = json.loads((row or {}).get("emoji") or "{}")
    # Of another version: not checked with Telegram yet, so the plain ones for now.
    return have if have.get("v") == botemoji.VERSION else {}


# ---- the catalogue

def catalog(c):
    """The sections customers see, in the site's order: [(id, title, [plan, …], category)]."""
    rows = {"type": [], "plan": []}
    for r in c.execute("SELECT kind,id,body,enabled FROM resource WHERE kind IN ('type','plan')"):
        rows[r["kind"]].append(dict(json.loads(r["body"]), id=r["id"], on=r["enabled"]))
    for kind in rows:
        rows[kind].sort(key=lambda x: (x.get("position", 0), x["id"]))
    plans = [p for p in rows["plan"] if p["on"]]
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


def fingerprint(p):
    """What the customer saw; a button from before a change of price must not buy."""
    seen = [p.get(k) for k in ("price", "days", "gb", "user_limit", "rules", "unlimited_traffic")]
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()[:6]


def renewals(c, s):
    """(plan it was bought with, plans it may be renewed with), as on the site."""
    last = bought(c, s["id"])
    if s["paused"] or s["archived"]:
        return last, []
    mapping = c.execute(
        "SELECT provider,external_id FROM provider_service WHERE service_id=?", (s["id"],)).fetchone()
    panels = {r["plan"]: r["panel"] for r in c.execute("SELECT plan,panel FROM wui_plan")}
    plans = [p for _, _, items, _ in catalog(c) for p in items
             if not renewal_block(s, last, mapping, panels.get(p["id"]), p)]
    plans.sort(key=lambda p: not (last and p["id"] == last["id"]))
    return last, plans


# ---- screens

def home(c, uid, origin):
    m = c.execute("SELECT * FROM member WHERE id=?", (uid,)).fetchone()
    mine = own(c, uid)
    active = sum(state(s)[0] == "🟢" for s in mine)
    soon = min((s["ends"] - now() for s in mine if s["ends"] > now()), default=None)
    text = [f"🔥 <b>فونیکس وریفای</b>\n\nسلام {esc(m['fullName'])} 👋", "",
            f"📦 سرویس فعال: <b>{active}</b> از {str(len(mine))}",
            f"💰 کیف پول: <b>{format(m['balance'], ',')} تومان</b>"]
    if soon is not None and soon <= 5 * 86400:
        text.append(f"⏳ نزدیک‌ترین پایان اعتبار: <b>{str((soon + 86399) // 86400)} روز دیگر</b>")
    return "\n".join(text), [
        [("🛒 خرید سرویس", "b", BUY)],
        [("📦 سرویس‌های من", "s", GO), ("🧾 سفارش‌ها", "o", GO)],
        [("👤 حساب کاربری", "u", GO), ("➕ شارژ کیف پول", "w", GO)],
        [("📣 اطلاعیه‌ها", "n"), ("🔔 اعلان: روشن" if m["alerts"] else "🔕 اعلان: خاموش", "a")],
        ([("📚 آموزش‌ها", "z")] if lessons_of(c) else []) + [("💬 پشتیبانی", "+k")],
        [("🌐 ورود به سایت", site(origin), BUY)],
    ]


def lessons_of(c):
    rows = [dict(json.loads(r["body"]), id=r["id"]) for r in c.execute(
        "SELECT id,body FROM resource WHERE kind='lesson' AND enabled=1")]
    return sorted(rows, key=lambda x: (x.get("position", 0), x["id"]))


def lessons(c, uid, origin):
    rows = lessons_of(c)
    return "📚 <b>آموزش‌ها</b>\n\n" + ("یکی را انتخاب کنید." if rows else "هنوز آموزشی منتشر نشده است."), [
        [(f"📚 {x['title'][:40]}", "j:" + short(x["id"]), GO)] for x in rows[:40]] + [[("💬 پشتیبانی", "+k"), HOME]]


def lesson(c, uid, origin, ref):
    x = pick(lessons_of(c), ref)
    steps = [s.strip() for s in x.get("steps", "").split("\n") if s.strip()]
    text = f"📚 <b>{esc(x['title'])}</b>"
    # Cut before escaping: half an entity would make Telegram refuse the message.
    if x.get("body"):
        text += "\n\n" + esc(x["body"][:1200])
    if steps:
        text += "\n\n" + "\n".join(f"<b>{i}.</b> {esc(s[:200])}" for i, s in enumerate(steps[:10], 1))
    if len(steps) > 10 or len(x.get("body", "")) > 1200:
        text += "\n\n… متن کامل در سایت است."
    video = x.get("video", "")
    # A file uploaded to the site needs the member's session, so it opens in there.
    rows = [[("🎬 دیدن ویدیو", video if video.startswith("https://") else site(origin, "lessons"), BUY)]] if video else []
    return text, rows + [[("🌐 دیدن در سایت", site(origin, "lessons"))], [("🔙 آموزش‌ها", "z"), HOME]]


def support(c, uid, origin):
    return "💬 پیام خود را بنویسید؛ مستقیم به پشتیبانی می‌رسد.\n\n<code>#support</code>", "پیام به پشتیبانی"


def supported(c, uid, text):
    text = text.strip()
    check(text, "متن خالی است.")
    bucket = hashlib.sha256(f"support:{uid}".encode()).hexdigest()
    c.execute("DELETE FROM rate WHERE until<=?", (now(),))
    c.execute("INSERT INTO rate VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET hits=rate.hits+1", (bucket, now() + 3600))
    check(c.execute("SELECT hits FROM rate WHERE bucket=?", (bucket,)).fetchone()[0] <= 6,
          "پیام‌های شما رسیده است؛ کمی بعد دوباره بنویسید.")
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    shop.tell_owner(c, f"💬 پیام پشتیبانی از {m['fullName']} ({m['username']}):\n\n{text}",
                    ("💬 پاسخ", "f:say", uid), ("👤 کاربر", "m", uid))
    return "✅ پیام شما به پشتیبانی رسید. پاسخ همین‌جا فرستاده می‌شود.", [[HOME]]


def buy(c, uid, origin):
    if not settings(c).get("sales", True):
        return "⏸ فروش موقتاً متوقف است.", [[HOME]]
    kinds = {s[3] for s in catalog(c)}
    if not kinds:
        return "فعلاً پلنی برای فروش نیست.", [[HOME]]
    return "🛒 <b>خرید سرویس</b>\n\nچه چیزی لازم دارید؟", [
        [(f"{mark} {name}", "c:" + kind, GO)] for kind, (mark, name) in KINDS.items() if kind in kinds] + [[HOME]]


def category(c, uid, origin, kind):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    check(kind in KINDS)
    sections = [s for s in catalog(c) if s[3] == kind]
    check(sections, "فعلاً پلنی در این دسته نیست.")
    if len(sections) == 1:
        return section(c, uid, origin, short(sections[0][0]))
    mark, name = KINDS[kind]
    return f"{mark} <b>خرید {name}</b>\n\nدسته را انتخاب کنید.", [
        [(f"💎 {title}", "t:" + short(id), GO)] for id, title, _, _ in sections[:40]] + [[("🔙 بازگشت", "b"), HOME]]


def section(c, uid, origin, ref):
    found = next((s for s in catalog(c) if short(s[0]) == ref), None)
    check(found, "این گزینه دیگر در دسترس نیست.")
    _, title, plans, kind = found
    alone = sum(s[3] == kind for s in catalog(c)) == 1
    plans = plans[:30]
    lines = [f"💎 <b>{esc(title)}</b>", ""]
    for p in plans:
        lines.append(f"▫️ <b>{esc(p['title'])}</b>\n     " + " · ".join(x for x in (volume(p), term(p)) if x))
    return "\n".join(lines), [
        [(f"{p['title'][:32]} · {amount(p.get('price', 0))}", f"p:{short(p['id'])}:-", BUY)] for p in plans
    ] + [[("🔙 بازگشت", "b" if alone else "c:" + kind), HOME]]


def methods(c, action):
    """A button for every way of paying that is set up; {} in the action takes the way."""
    import resid

    rows = [[("💳 پرداخت آنلاین", action.format("g:-"), BUY)]] if resid.configured() else []
    coins = []
    for r in c.execute("SELECT kind,id,body FROM resource WHERE kind IN ('card','crypto') AND enabled=1 ORDER BY kind,id"):
        d = json.loads(r["body"])
        if r["kind"] == "card":
            rows.append([(f"💳 کارت به کارت · {d['title']}", action.format("c:" + short(r["id"])), GO)])
        elif chains.rate(c, d, now()):
            known = list(chains.COINS)
            place = known.index(d["coin"]) if d.get("coin") else len(known)
            name = chains.COINS[d["coin"]]["symbol"] if d.get("coin") else d["title"]
            coins.append((place, (f"🪙 {name} · {d['network']}", action.format("x:" + short(r["id"])), GO)))
    coins = [button for _, button in sorted(coins, key=lambda x: x[0])]
    return rows + [coins[i:i + 2] for i in range(0, len(coins), 2)]


def destination(c, method, dest):
    kind = {"w": "wallet", "g": "gateway", "c": "card", "x": "crypto"}.get(method)
    check(kind)
    if dest == "-":
        return kind, ""
    return kind, pick(c.execute("SELECT id FROM resource WHERE kind=? AND enabled=1", (kind,)), dest)["id"]


def plan_page(c, uid, origin, ref, service="-"):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    s = pick(own(c, uid), service) if service != "-" else None
    plans = renewals(c, s)[1] if s else [p for _, _, items, _ in catalog(c) for p in items]
    p = pick(plans, ref)
    price = p.get("price", 0)
    lines = ["🔄 <b>تمدید سرویس</b>" if s else "🛒 <b>تکمیل خرید</b>", ""]
    if s:
        lines.append(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>")
    lines.append(f"💎 پلن: <b>{esc(p['title'])}</b>")
    if volume(p):
        lines.append(f"📊 {volume(p)}")
    if term(p):
        lines.append(f"📅 {term(p)}")
    if p["category"] == "config" and p.get("device_limit", 1) > 1:
        lines.append(f"👤 {str(p['device_limit'])} کاربر هم‌زمان")
    old = p.get("old_price", 0)
    lines.append(f"💰 قیمت: {f'<s>{amount(old)}</s> ' if old > price else ''}<b>{amount(price)}</b>")
    rules = p.get("rules", "").strip()
    if len(rules) > 3:
        lines += ["", "📋 <b>قوانین</b>", esc(rules[:1500])]
        if len(rules) > 1500:
            lines.append("… متن کامل در سایت است.")
        lines += ["", "با ادامهٔ خرید، قوانین را می‌پذیرید."]
    key = f"{ref}:{service}"
    tail = f"{fingerprint(p)}:{secrets.token_hex(4)}"
    rows = []
    if not price:
        rows.append([("✅ فعال‌سازی رایگان", f"y:{key}:w:-:{tail}", BUY)])
    else:
        rows = methods(c, f"y:{key}:{{}}:{tail}")
        balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
        if balance >= price:
            rows.append([(f"💰 کیف پول · موجودی {amount(balance)}", f"q:{key}:w:-:{tail}", GO)])
        elif rows:
            rows.append([("➕ شارژ کیف پول", "w")])
        if not rows:
            lines += ["", "فعلاً روش پرداختی فعال نیست؛ به پشتیبانی پیام دهید."]
        elif c.execute("SELECT 1 FROM resource WHERE kind='coupon' AND enabled=1").fetchone():
            rows.append([("🎁 کد تخفیف دارم", site(origin, selection=handoff(c, uid, p["id"], s and s["id"])))])
    back = f"r:{service}" if s else "t:" + short(next(id for id, _, items, _ in catalog(c) if p in items))
    return "\n".join(lines), rows + [[("🔙 بازگشت", back), HOME]]


def confirm(c, uid, origin, ref, service, method, dest, seen, nonce):
    p = pick([p for _, _, items, _ in catalog(c) for p in items], ref)
    if fingerprint(p) != seen:
        return plan_page(c, uid, origin, ref, service)
    return (f"💰 <b>{amount(p.get('price', 0))}</b> از کیف پول شما کم می‌شود.\n\nپلن: <b>{esc(p['title'])}</b>\nتأیید می‌کنید؟",
            [[("✅ بله، پرداخت کن", f"y:{ref}:{service}:{method}:{dest}:{seen}:{nonce}", BUY)],
             [("❌ انصراف", f"p:{ref}:{service}", STOP)]])


def place(c, uid, origin, ref, service, method, dest, seen, nonce):
    s = pick(own(c, uid), service) if service != "-" else None
    idem = f"telegram/{nonce}/{method}/{dest}"
    # A second tap on the same button opens the order the first one made.
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    if done:
        return order(c, uid, origin, short(done["id"]))
    p = pick([p for _, _, items, _ in catalog(c) for p in items], ref)
    if fingerprint(p) != seen:
        text, rows = plan_page(c, uid, origin, ref, service)
        return "⚠️ این پلن تغییر کرده است؛ مشخصات تازه را ببینید.\n\n" + text, rows
    kind, target = destination(c, method, dest)
    made = shop.place(c, uid, shop.Quote(plan=p["id"], service=s and s["id"], method=kind,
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
        return "📦 هنوز سرویسی ندارید.", [[("🛒 خرید سرویس", "b", BUY)], [HOME]]
    lines, buttons = ["📦 <b>سرویس‌های من</b>", ""], []
    for kind, (mark, name) in KINDS.items():
        mine = [s for s in rows if s["kind"] == kind]
        active = sum(state(s)[0] == "🟢" for s in mine)
        lines.append(f"{mark} {name}: " + (f"<b>{active}</b> فعال از {str(len(mine))}" if mine else "ندارید"))
        if mine:
            buttons.append([(f"{mark} {name} · {str(len(mine))}", "l:" + kind, GO)])
    return "\n".join(lines), buttons + [[HOME]]


def listing(c, uid, origin, kind):
    check(kind in KINDS)
    mark, name = KINDS[kind]
    rows = [s for s in own(c, uid) if s["kind"] == kind]
    check(rows, "در این دسته سرویسی ندارید.")
    return f"{mark} <b>{name}</b>\n\nبرای دیدن مصرف و تمدید، یکی را انتخاب کنید.", [
        [(f"{state(s)[0]} {s['label'] or s['title']}", "v:" + short(s["id"]))] for s in rows[:40]] + [
        [("🔙 بازگشت", "s"), HOME]]


def service(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    mark, name = state(s)
    lines = [f"{KINDS[s['kind']][0]} <b>{esc(s['label'] or s['title'])}</b>", "", f"{mark} {name}"]
    used, unit = s["used"], s["bytes_per_gb"]
    if unit == 1:
        lines.append(f"👤 سقف: <b>{str(s['capacity'])} کاربر</b>" if s["capacity"] else "👤 کاربر نامحدود")
    elif s["capacity"]:
        share = min(1, used / s["capacity"])
        lines += [f"📊 مصرف: <b>{size(used, unit)}</b> از {size(s['capacity'], unit)}",
                  f"<code>{'▰' * round(share * 10)}{'▱' * (10 - round(share * 10))}</code> {str(int(share * 100))}%"]
    else:
        lines.append(f"📊 مصرف: <b>{size(used, unit)}</b> · حجم نامحدود")
    if s["ends"] > now():
        lines.append(f"📅 اعتبار: <b>{str((s['ends'] - now() + 86399) // 86400)} روز مانده</b>")
    elif not s["ends"]:
        lines.append("📅 بدون محدودیت زمان")
    rows = [[("🔄 تمدید سرویس", "r:" + ref, BUY)]] if renewals(c, s)[1] else []
    rows.append([("🔕 هشدار این سرویس: خاموش" if s["mute"] else "🔔 هشدار این سرویس: روشن", "m:" + ref)])
    rows.append([("🔑 اطلاعات اتصال", site(origin, "hub"), GO)])
    return "\n".join(lines), rows + [[("🔙 بازگشت", "l:" + s["kind"]), HOME]]


def renew(c, uid, origin, ref):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    s = pick(own(c, uid), ref)
    last, plans = renewals(c, s)
    check(plans, "برای این سرویس فعلاً پلن تمدیدی نیست؛ به پشتیبانی پیام دهید.")
    return (f"🔄 <b>تمدید {esc(s['label'] or s['title'])}</b>\n\nپلن تمدید را انتخاب کنید.",
            [[(("⭐ پلن فعلی · " if last and p["id"] == last["id"] else "")
               + f"{p['title'][:28]} · {amount(p.get('price', 0))}", f"p:{short(p['id'])}:{ref}", BUY)] for p in plans[:30]]
            + [[("🔙 بازگشت", "v:" + ref), HOME]])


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
        return "🧾 هنوز سفارشی ندارید.", [[("🛒 خرید سرویس", "b", BUY)], [HOME]]
    return "🧾 <b>سفارش‌های من</b>\n\nده سفارش آخر:", [
        [(f"{status(r)[0]} {json.loads(r['snapshot'])['plan']['title'][:28]} · {ago(r['created'])}", "i:" + short(r["id"]))]
        for r in rows] + [[HOME]]


def order(c, uid, origin, ref):
    shop.expire(c)
    r = pick(c.execute("SELECT * FROM sale WHERE uid=? ORDER BY created DESC", (uid,)), ref)
    snap, (mark, name) = json.loads(r["snapshot"]), status(r)
    lines = [f"🧾 <b>سفارش</b> #{ref}", "", f"💎 {esc(snap['plan']['title'])}",
             f"💰 <b>{amount(r['amount'])}</b>", f"{mark} {name}"]
    if r["reason"] and r["state"] in ("rejected", "revoked"):
        lines.append("علت: " + esc(r["reason"]))
    rows, check_again = [], [("🔄 بررسی وضعیت", "i:" + ref, GO)]
    if r["state"] == "quoted":
        lines += ["", f"⏳ مهلت پرداخت: <b>{str((r['expires'] - now() + 59) // 60)} دقیقه</b>"]
        dest = snap.get("destination") or {}
        if r["method"] == "gateway":
            lines.append("بعد از پرداخت، نتیجه همین‌جا خبر داده می‌شود.")
            rows = [[("💳 پرداخت آنلاین", snap["gateway"]["url"], BUY)], check_again]
        elif r["method"] == "card":
            lines += ["", f"💳 {esc(dest['title'])}", f"<code>{esc(dest['destination'])}</code>", "",
                      "دقیقاً همین مبلغ را واریز کنید، بعد 📸 <b>عکس رسید</b> را همین‌جا بفرستید."]
            rows = [[("📋 کپی شماره کارت", "copy:" + dest["destination"], GO), ("📋 کپی مبلغ", f"copy:{r['amount']}", GO)]]
        else:
            coin = chains.COINS.get(dest.get("coin"))
            lines += ["", f"🪙 <b>{esc(snap['units'])}</b> {esc(coin['symbol'] if coin else dest.get('asset') or dest['title'])} · شبکهٔ {esc(dest['network'])}",
                      f"<code>{esc(dest['destination'])}</code>", ""]
            if coin:
                lines += ["⚠️ فقط روی همین شبکه بفرستید و مقداری که به مقصد می‌رسد دقیقاً همین عدد باشد؛ کارمزد برداشت را جدا حساب کنید.", ""]
            lines.append("بعد از واریز، <b>شناسهٔ تراکنش (TXID)</b> را همین‌جا بفرستید."
                         + (" پرداخت خودکار تأیید می‌شود." if dest.get("verify") else ""))
            rows = [[("📋 کپی آدرس", "copy:" + dest["destination"], GO), ("📋 کپی مقدار", "copy:" + snap["units"], GO)]]
        if r["method"] != "gateway":
            rows.append([("❌ لغو سفارش", "x:" + ref, STOP)])
    elif r["state"] == "expired" and not r["reason"] and r["method"] in ("card", "crypto"):
        lines += ["", "اگر پیش از پایان مهلت واریز کرده‌اید، رسید را در پاسخ به همین پیام بفرستید و دوباره پرداخت نکنید."]
    elif r["state"] in ("pending_review", "approved") and r["delivery"] != "delivered":
        rows = [check_again]
    elif r["delivery"] == "delivered" and snap["plan"]["category"] == "wallet" and r["state"] == "approved":
        rows = [[("💰 کیف پول", "w", BUY)]]
    elif r["delivery"] == "delivered" and r["service_id"]:
        rows = [[("📦 مشاهدهٔ سرویس", "v:" + short(r["service_id"]), BUY)]]
    return "\n".join(lines), rows + [[("🔙 سفارش‌ها", "o"), HOME]]


def cancel(c, uid, origin, ref):
    # Not for the gateway: its link would still take the money.
    r = pick(c.execute("SELECT id FROM sale WHERE uid=? AND state='quoted' AND method<>'gateway'", (uid,)), ref)
    c.execute("UPDATE sale SET state='expired',reason='لغو توسط مشتری' WHERE id=? AND state='quoted'", (r["id"],))
    return "✅ سفارش لغو شد.", [[("🛒 خرید سرویس", "b", BUY)], [HOME]]


def account(c, uid, origin):
    m = c.execute("SELECT * FROM member WHERE id=?", (uid,)).fetchone()
    mine = own(c, uid)
    lines = ["👤 <b>حساب کاربری</b>", "", f"نام: <b>{esc(m['fullName'])}</b>", f"نام کاربری: <code>{esc(m['username'])}</code>",
             f"شناسه: <code>{esc(uid)}</code>", f"📅 عضویت: {jalali(m['registered'])}", "",
             f"💰 کیف پول: <b>{format(m['balance'], ',')} تومان</b>"]
    for kind, (mark, name) in KINDS.items():
        rows = [s for s in mine if s["kind"] == kind]
        lines.append(f"{mark} {name}: <b>{str(sum(state(s)[0] == '🟢' for s in rows))}</b> فعال از {str(len(rows))}")
    paid = c.execute("SELECT count(*) FROM sale WHERE uid=? AND state='approved'", (uid,)).fetchone()[0]
    lines.append(f"🧾 سفارش موفق: <b>{paid}</b>")
    return "\n".join(lines), [
        [("➕ شارژ کیف پول", "w", BUY), ("📜 گردش حساب", "g", GO)],
        [("📦 سرویس‌های من", "s", GO), ("🧾 سفارش‌ها", "o", GO)],
        [("🌐 ویرایش حساب در سایت", site(origin, "hub"))], [HOME]]


def ledger(c, uid, origin):
    rows = list(c.execute("SELECT delta,reason,created FROM ledger WHERE uid=? ORDER BY created DESC LIMIT 12", (uid,)))
    text = "\n\n".join(f"{'🟢 ‎+' if r['delta'] > 0 else '🔴 ‎-'}{format(abs(r['delta']), ',')} تومان\n"
                       f"{esc(r['reason'][:80])} · {jalali(r['created'])}" for r in rows)
    return "📜 <b>گردش حساب</b>\n\n" + (text or "هنوز گردشی ندارید."), [[("🔙 بازگشت", "u"), HOME]]


SUMS = 100_000, 200_000, 500_000, 1_000_000, 2_000_000, 5_000_000


def wallet(c, uid, origin):
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    if not methods(c, "{}"):
        return "💰 فعلاً روش پرداختی برای شارژ فعال نیست؛ به پشتیبانی پیام دهید.", [[HOME]]
    sums = [(amount(x), f"e:{x}", GO) for x in SUMS]
    return (f"💰 <b>کیف پول</b>\n\nموجودی: <b>{format(balance, ',')} تومان</b>\n\n"
            "مبلغ شارژ را انتخاب کنید، یا ✏️ مبلغ دلخواه را به تومان همین‌جا بنویسید."), [
        sums[i:i + 2] for i in range(0, len(sums), 2)] + [[("📜 گردش حساب", "g"), HOME]]


def fill(c, uid, origin, value):
    check(value.isdecimal() and shop.TOPUP[0] <= int(value) <= shop.TOPUP[1],
          f"مبلغ شارژ باید بین {format(shop.TOPUP[0], ',')} و {format(shop.TOPUP[1], ',')} تومان باشد.")
    value = int(value)
    return f"➕ <b>شارژ کیف پول</b>\n\n💰 مبلغ: <b>{amount(value)}</b>\n\nروش پرداخت را انتخاب کنید.", methods(
        c, f"f:{value}:{{}}:{secrets.token_hex(4)}") + [[("🔙 بازگشت", "w"), HOME]]


def fund(c, uid, origin, value, method, dest, nonce):
    idem = f"telegram/{nonce}/{method}/{dest}"
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    kind, target = destination(c, method, dest)
    return order(c, uid, origin, short(done["id"] if done else shop.topup(c, uid, int(value), kind, target, idem)))


def alerts(c, uid, origin):
    c.execute("UPDATE member SET alerts=1-alerts WHERE id=?", (uid,))
    return home(c, uid, origin)


def mute(c, uid, origin, ref):
    c.execute("UPDATE service SET mute=1-mute WHERE id=?", (pick(own(c, uid), ref)["id"],))
    return service(c, uid, origin, ref)


def notices(c, uid, origin):
    rows = list(c.execute("SELECT body,created FROM notice WHERE uid=? ORDER BY created DESC LIMIT 8", (uid,)))
    text = "\n\n".join(f"▫️ {esc(r['body'][:400])}\n<i>{ago(r['created'])}</i>" for r in rows)
    return "📣 <b>اطلاعیه‌ها</b>\n\n" + (text or "اطلاعیه‌ای ندارید."), [[HOME]]


ROUTES = {"h": (home, 0), "b": (buy, 0), "c": (category, 1), "l": (listing, 1), "u": (account, 0), "g": (ledger, 0),
          "w": (wallet, 0), "e": (fill, 1), "f": (fund, 4), "t": (section, 1), "p": (plan_page, 2), "q": (confirm, 6), "y": (place, 6),
          "s": (services, 0), "v": (service, 1), "r": (renew, 1), "o": (orders, 0), "i": (order, 1),
          "x": (cancel, 1), "a": (alerts, 0), "m": (mute, 1), "n": (notices, 0),
          "z": (lessons, 0), "j": (lesson, 1), "k": (support, 0)}
COMMANDS = {"/start": "h", "/menu": "h", "/plans": "b", "/services": "s", "/status": "s", "/orders": "o", "/account": "u", "/wallet": "w", "/help": "z"}


def waiting(c, uid, methods, told):
    """The one order a receipt or transaction id belongs to."""
    shop.expire(c)
    rows = [r for r in c.execute(
        "SELECT * FROM sale WHERE uid=? AND state IN ('quoted','expired') AND created>? ORDER BY created DESC",
        (uid, now() - 3 * 86400)) if r["method"] in methods and r["reason"] is None]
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
    data = download(event["photo"])
    digits = re.search(r"(?<!\d)\d{4}(?!\d)", event.get("text", "").translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    shop.record_proof(c, uid, r["id"], "telegram/" + r["id"], digits[0] if digits else "", data)
    return "✅ <b>رسید دریافت شد.</b>\n\nبعد از بررسی، نتیجه را همین‌جا خبر می‌دهیم.", [
        [("🧾 وضعیت سفارش", "i:" + short(r["id"]), GO)], [HOME]]


def transaction(c, uid, origin, event):
    r = waiting(c, uid, ("crypto",), event.get("told"))
    check(not c.execute("SELECT 1 FROM proof WHERE tracking=?", (event["text"],)).fetchone(), "این تراکنش قبلاً ثبت شده است.")
    done = shop.record_proof(c, uid, r["id"], event["text"], "", None)
    return "✅ <b>تراکنش ثبت شد.</b>\n\n" + ("در حال بررسی خودکار روی شبکه است؛ معمولاً چند دقیقه طول می‌کشد. نتیجه را همین‌جا خبر می‌دهیم."
                                            if done.get("checking") else "بعد از تأیید، نتیجه را همین‌جا خبر می‌دهیم."), [
        [("🧾 وضعیت سفارش", "i:" + short(r["id"]), GO)], [HOME]]


def act(c, uid, event, origin, download):
    if "data" in event:
        name, *args = event["data"].split(":")
        view, count = ROUTES.get(name, (home, 0))
        return view(c, uid, origin, *args) if len(args) == count else home(c, uid, origin)
    if event.get("photo"):
        return receipt(c, uid, origin, event, download)
    if event.get("told", "").strip().endswith("#support"):
        return supported(c, uid, event["text"])
    text = event["text"].strip()
    if text in COMMANDS:
        return ROUTES[COMMANDS[text]][0](c, uid, origin)
    if re.fullmatch(r"[0-9A-Za-z]{40,100}|(https?://)?[\w+/=.#%:-]{43,250}", text, re.A):
        return transaction(c, uid, origin, event)
    typed = re.sub(r"[\s,٬،]|تومان", "", text).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    if re.fullmatch(r"[0-9]{4,12}", typed):
        return fill(c, uid, origin, typed)
    if text.startswith("/"):
        return None
    text, rows = home(c, uid, origin)
    return "این پیام را متوجه نشدم؛ از دکمه‌ها انتخاب کنید.\n\n" + text, rows


def member(c, uid, event, origin, download):
    """A screen, or None to stay silent. What a refused step had begun is undone."""
    c.execute("SAVEPOINT step")
    try:
        out = act(c, uid, event, origin, download)
    except HTTPException as error:
        c.execute("ROLLBACK TO SAVEPOINT step")
        out = f"⚠️ {esc(str(error.detail))}", [[("🧾 سفارش‌ها", "o"), ("📦 سرویس‌ها", "s")], [HOME]]
    c.execute("RELEASE SAVEPOINT step")
    return out


def alert(body, renew=None, origin=""):
    """A notice as Telegram shows it. "+" keeps the notice and opens a new message."""
    rows = [[("🔄 تمدید سرویس", "+r:" + short(renew), BUY)]] if renew else []
    rows.append([("🏠 منوی اصلی", "+h", GO)] + ([("🌐 ورود به سایت", site(origin))] if origin.startswith("https://") else []))
    if body.startswith("💬"):
        rows.insert(0, [("💬 پاسخ", "+k", BUY)])
        return esc(body), rows
    return "🔔 " + esc(body), rows
