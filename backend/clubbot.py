"""More of the customer's screens: tickets, checking a link, money to another member, the
wheel of luck, reselling, the rules and the buttons the owner adds. See salesbot.py."""
import re
import secrets
import club
import growth
import selling
import shop
import words
from salesbot import BUY, GO, HOME, STOP, ago, amount, box, esc, hint, jalali, oops, own, page, pick, question, short, size, state
from shop import check, now

STATES = {"open": ("⏳", "منتظر پاسخ پشتیبانی"), "answered": ("✅", "پاسخ داده شد"), "closed": ("⏸", "بسته")}


def mine(c, uid, ref):
    found = pick(c.execute("SELECT id FROM ticket WHERE uid=?", (uid,)), ref)
    return c.execute("SELECT * FROM ticket WHERE id=?", (found["id"],)).fetchone()


# ---- tickets

def tickets(c, uid, origin):
    rows = list(c.execute("SELECT * FROM ticket WHERE uid=? ORDER BY updated DESC LIMIT 8", (uid,)))
    topics = [(f"{mark} {name}", "+tn:" + k, GO) for k, (mark, name) in club.topics(c).items()]
    text = page(words.screen(c, "support"),
                box("⏳ منتظر پاسخ", "✅ پاسخ داده شد", "⏸ بسته", head="گفتگوهای شما") if rows else "", hint("یک آدم واقعی می‌خواند و جوابش همین‌جا می‌آید."))
    contact = growth.load(c).contact
    return text, ([[("💬 گفتگوی مستقیم", "https://t.me/" + contact[1:], BUY)]] if contact else []) + [topics[i:i + 2] for i in range(0, len(topics), 2)] + [
        [(f"{STATES[t['state']][0]} {club.about(c, t['topic'])} · {ago(t['updated'])}", "to:" + short(t["id"]))] for t in rows] + [[HOME]]


def ticket_ask(c, uid, origin, topic):
    check(topic in club.topics(c), "این موضوع دیگر در دسترس نیست.")
    mark, name = club.topics(c)[topic]
    ask = "نام سرویس و خطایی را که می‌بینید هم بنویسید." if topic == "tech" else "شمارهٔ سفارش را هم بنویسید." if topic == "pay" else "سؤالتان را بنویسید."
    return question(f"topic_{topic}", f"{mark} <b>{name}</b>", ask, hint("هرچه کامل‌تر بنویسید، زودتر حل می‌شود. عکس هم می‌توانید بفرستید.")), "پیام به پشتیبانی"


def ticket(c, uid, origin, ref):
    t = mine(c, uid, ref)
    mark, name = STATES[t["state"]]
    lines = [f"💬 <b>{esc(club.about(c, t['topic']))}</b>\n{mark} {name} · {jalali(t['created'])}"]
    lines += [box(esc(body), head="👤 شما" if me else "💬 پشتیبانی") for me, body in club.thread(c, t["id"])]
    if t["state"] == "closed":
        rows = [] if t["stars"] else [[(f"⭐ {n}", f"ts:{ref}:{n}") for n in range(1, 6)]]
        if rows:
            lines.append("⭐ از یک تا پنج، چه امتیازی به پشتیبانی می‌دهید؟")
    else:
        rows = [[("✏️ نوشتن پیام", "+tr:" + ref, BUY)], [("❌ بستن گفتگو", "tc:" + ref, STOP)]]
    rows = picture_rows(c, t["id"]) + rows
    return page(*lines), rows + [[("🔙 پشتیبانی", "tk")]]


def reply_ask(c, uid, origin, ref):
    check(mine(c, uid, ref)["state"] != "closed", "این گفتگو بسته شده است؛ گفتگوی تازه باز کنید.")
    return question(f"reply_{ref}", "✏️ <b>ادامهٔ گفتگو</b>", "پیام خود را بنویسید یا عکس بفرستید."), "پیام به پشتیبانی"


def ticket_close(c, uid, origin, ref):
    c.execute("UPDATE ticket SET state='closed',updated=? WHERE id=?", (now(), mine(c, uid, ref)["id"]))
    return ticket(c, uid, origin, ref)


def ticket_stars(c, uid, origin, ref, stars):
    t = mine(c, uid, ref)
    check(len(stars) == 1 and stars in "12345" and t["state"] == "closed")
    check(c.execute("UPDATE ticket SET stars=? WHERE id=? AND stars=0", (int(stars), t["id"])).rowcount, "امتیاز شما قبلاً ثبت شده است.")
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    shop.tell_owner(c, f"⭐ امتیاز به پشتیبانی\n\n👤 کاربر: {m['fullName']} ({m['username']})\n⭐ امتیاز: {stars} از 5", ("💬 دیدن گفتگو", "tv", t["id"]), room="ticket")
    return page("✅ <b>ممنون از امتیازتان</b>", "نظر شما کمک می‌کند بهتر پشتیبانی کنیم."), [[("🔙 پشتیبانی", "tk")]]


def picture_rows(c, ticket):
    shots = [(f"📸 عکس {i}", "tf:" + short(r["id"]), GO) for i, r in enumerate(club.pictures(c, ticket), 1)]
    return [shots[i:i + 2] for i in range(0, len(shots), 2)]


def picture(c, uid, ref, later):
    """A picture of one of this member's tickets; nothing else answers the button."""
    import bots

    r = pick(c.execute("SELECT l.id,l.photo FROM ticket_line l JOIN ticket t ON t.id=l.ticket WHERE t.uid=? AND l.photo IS NOT NULL", (uid,)), ref)
    row, peer = bots.get(c, "sales"), c.execute("SELECT peer FROM member WHERE id=?", (uid,)).fetchone()[0]
    later.append(lambda: bots.again(row, peer, r["photo"]))


def pictured(c, uid, tag, event):
    """A photo sent as the answer to one of our questions about a ticket."""
    if tag and tag[1] == "reply":
        t = mine(c, uid, tag[2] or "")
        check(t["state"] != "closed", "این گفتگو بسته شده است؛ گفتگوی تازه باز کنید.")
        return wrote(c, uid, event.get("text", ""), ticket=t["id"], photo=event["photo"])
    return wrote(c, uid, event.get("text", ""), tag[2] if tag else "etc", photo=event["photo"])


def wrote(c, uid, text, topic="etc", ticket=None, photo=None):
    if not selling.tries(c, uid, "support", 10):
        return oops("پیام‌های شما رسیده است؛ کمی بعد دوباره بنویسید."), [[HOME]]
    id = club.write(c, uid, text, topic, ticket, photo)
    return words.screen(c, "wrote"), [[("💬 دیدن گفتگو", "to:" + short(id), GO)], [HOME]]


# ---- a service's name, and whose link this is

def rename_ask(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    check(growth.load(c).rename, "تغییر نام فعلاً بسته است.")
    return question(f"rename_{ref}", "✏️ <b>تغییر نام سرویس</b>", box(f"📦 نام فعلی: <b>{esc(s['label'] or s['title'])}</b>"),
                    "نام تازه را بنویسید.", hint("فقط خودتان این نام را می‌بینید.")), "نام سرویس"


def renamed(c, uid, origin, ref, text):
    import salesbot

    text = " ".join(text.split())
    check(growth.load(c).rename, "تغییر نام فعلاً بسته است.")
    check(0 < len(text) <= 40, "نام باید بین 1 تا 40 حرف باشد.")
    c.execute("UPDATE service SET label=? WHERE id=?", (text, pick(own(c, uid), ref)["id"]))
    shown, rows = salesbot.service(c, uid, origin, ref)
    return page("✅ نام سرویس تغییر کرد.", shown), rows


def lookup(c, uid, origin):
    """What a link can be used for: its state, or making it one's own."""
    claim = growth.load(c).claim
    return page("🔎 <b>افزودن و بررسی کانفیگ</b>", box("🔎 <b>بررسی:</b> ببینید چقدر حجم و زمان دارد", "➕ <b>افزودن:</b> سرویسی را که جای دیگری گرفته‌اید به حسابتان بیاورید" if claim else "")), [
        [("🔎 بررسی یک لینک", "+ck", GO)], *([[("➕ افزودن به سرویس‌های من", "+cm", BUY)]] if claim else []), [HOME]]


def banner(c, uid, origin, later):
    """The owner's picture with this member's own link under it, to be passed on."""
    import bots

    g = growth.load(c)
    check(g.referral and g.banner, "بنر دعوت فعلاً آماده نیست.")
    row, peer = bots.get(c, "sales"), c.execute("SELECT peer FROM member WHERE id=?", (uid,)).fetchone()[0]
    caption = words.say(c, "banner", link=f"{origin}/?ref={short(uid)}")
    later.append(lambda: bots.again(row, peer, g.banner, caption))


def look_ask(c, uid, origin):
    return question("look", "🔎 <b>استعلام کانفیگ</b>", "لینک را بفرستید؛ همان لحظه می‌گوییم چقدر حجم و زمان دارد."), "لینک کانفیگ"


def looked(c, uid, origin, text):
    again = [[("🔎 لینک دیگر", "+ck", GO)], [HOME]]
    if not selling.tries(c, uid, "look"):
        return oops("چند بار امتحان کرده‌اید؛ یک ساعت بعد دوباره بزنید."), [[HOME]]
    s = club.find_link(c, text)
    if not s:
        return oops("این لینک در سرویس‌های ما پیدا نشد. لینک را کامل و بدون تغییر بفرستید."), again
    mark, name = state(s)
    unit = s["bytes_per_gb"]
    lines = [f"{mark} وضعیت: <b>{name}</b>",
             f"📊 مصرف: <b>{size(s['used'], unit)}</b> از {size(s['capacity'], unit) if s['capacity'] else 'نامحدود'}"]
    if s["ends"]:
        left = max(0, s["ends"] - now() + 86399) // 86400
        lines.append(f"📅 اعتبار: <b>{left} روز مانده</b>" if s["ends"] > now() else "📅 اعتبار: <b>تمام شده</b>")
    else:
        lines.append("📅 اعتبار: <b>بدون محدودیت زمان</b>")
    if s["uid"] == uid:
        again.insert(0, [("📦 این سرویس شماست", "v:" + short(s["id"]), GO)])
    return page("🔎 <b>وضعیت این کانفیگ</b>", box(*lines)), again


# ---- money to another member

def shift_ask(c, uid, origin):
    g = growth.load(c)
    check(g.shift, "انتقال موجودی فعلاً فعال نیست.")
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    return question("shift", "📤 <b>انتقال موجودی</b>", box(f"💰 موجودی شما: <b>{balance:,} تومان</b>", f"▫️ حداقل انتقال: <b>{g.shift_min:,} تومان</b>"),
                    "نام کاربری گیرنده و مبلغ را با فاصله بنویسید؛ مثلاً <code>ali 50000</code>"), "نام کاربری و مبلغ"


def shift_to(c, uid, origin, text):
    g = growth.load(c)
    check(g.shift, "انتقال موجودی فعلاً فعال نیست.")
    back = [[("✏️ دوباره می‌نویسم", "+sh", GO)], [("🔙 کیف پول", "w")]]
    if not selling.tries(c, uid, "shift"):
        return oops("چند بار امتحان کرده‌اید؛ یک ساعت بعد دوباره بزنید."), [[HOME]]
    typed = re.fullmatch(r"(\S+)\s+([0-9][0-9,٬،\s]*)(تومان)?", text.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    if not typed:
        return oops("اول نام کاربری و بعد مبلغ را بنویسید؛ مثلاً ali 50000"), back
    to, value = selling.receiver(c, uid, typed[1]), int(re.sub(r"\D", "", typed[2])[:13])
    if not to:
        return oops("کاربری با این نام پیدا نشد."), back
    if value < g.shift_min:
        return oops(f"حداقل انتقال {g.shift_min:,} تومان است."), back
    if value > c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]:
        return oops("موجودی کیف پول شما کافی نیست."), [[("➕ شارژ کیف پول", "w", BUY)], *back]
    return (page("📤 <b>انتقال موجودی</b>", box(f"👤 گیرنده: <code>{esc(to['username'])}</code>", f"💰 مبلغ: <b>{amount(value)}</b>"),
                 "⚠️ برگشت‌پذیر نیست.", "منتقل شود؟"), [
        [("✅ بله، منتقل کن", f"sy:{short(to['id'])}:{value}:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "w", STOP)]])


def shifted(c, uid, origin, to, value, nonce):
    check(value.isdecimal() and re.fullmatch(r"[0-9a-f]{8}", nonce))
    club.send(c, uid, pick(c.execute("SELECT id FROM member WHERE role='user' AND status='approved'"), to)["id"], int(value), nonce)
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    return page("✅ <b>انتقال انجام شد</b>", box(f"📤 مبلغ: <b>{amount(int(value))}</b>", f"💰 موجودی شما: <b>{balance:,} تومان</b>")), [[("🧾 گردش حساب", "g", GO)], [HOME]]


# ---- the wheel

def waits(left):
    return f"{(left + 86399) // 86400} روز" if left > 86400 else f"{(left + 3599) // 3600} ساعت"


def wheel(c, uid, origin):
    left, g = club.turn(c, uid), growth.load(c)
    check(g.wheel, "گردونهٔ شانس فعلاً فعال نیست.")
    text = page(words.screen(c, "wheel"),
                box(*(f"🎯 {i}: <b>{amount(x) if x else 'پوچ'}</b>" for i, x in enumerate(g.wheel_faces, 1)), head="جایزهٔ هر عدد تاس") if g.wheel_dice else "",
                box("" if g.wheel_dice else f"🎁 جایزه: <b>تا {amount(g.wheel_max)}</b>", f"⏳ نوبت: <b>هر {g.wheel_days} روز یک بار</b>"))
    if left is None:
        return page(text, "🛒 با اولین خریدتان، گردونه هم برای شما باز می‌شود."), [[("🛒 خرید سرویس", "b", BUY)], [HOME]]
    if left:
        return page(text, f"⏳ نوبت بعدی شما: <b>{waits(left)} دیگر</b>"), [[HOME]]
    return text, [[("🎯 تاس بینداز", "wd", BUY) if g.wheel_dice else ("🎯 بچرخان", "ws", BUY)], [HOME]]


def thrown(c, uid, origin, later):
    """The dice is Telegram's own: it falls before the customer's eyes and nobody here chooses it."""
    import time
    import bots
    from carebot import afterwards
    from database import conn

    g = growth.load(c)
    check(g.wheel_dice, "گردونه تغییر کرده است؛ دوباره بازش کنید.")
    before = c.execute("SELECT spun FROM member WHERE id=?", (uid,)).fetchone()[0]
    at = club.claim(c, uid)
    row, peer = bots.get(c, "sales"), c.execute("SELECT peer FROM member WHERE id=?", (uid,)).fetchone()[0]

    def work():
        try:
            value = int(bots.client(row).call("sendDice", chat_id=int(peer), emoji="🎲")["dice"]["value"])
        except Exception:
            with conn(True) as c:  # Nothing was thrown, so the turn is still theirs.
                c.execute("UPDATE member SET spun=? WHERE id=? AND spun=?", (before, uid, at))
            check(False, "تلگرام تاس را نینداخت؛ نوبتتان سر جایش است، کمی بعد دوباره بزنید.")
        with conn(True) as c:
            prize = club.won(c, uid, g.wheel_faces[value - 1], at)
        time.sleep(3)  # Until it has stopped rolling.
        return prize

    return afterwards(c, uid, later, work, prized)


def spun(c, uid, origin):
    check(not growth.load(c).wheel_dice, "گردونه تغییر کرده است؛ دوباره بازش کنید.")
    return prized(c, club.spin(c, uid))


def prized(c, prize):
    after = f"⏳ نوبت بعدی: <b>{growth.load(c).wheel_days} روز دیگر</b>"
    if not prize:
        return page("🎯 <b>این بار چیزی نبردید</b>", "چیزی از شما کم نشد؛ نوبت بعدی دوباره امتحان کنید.", after), [[HOME]]
    return page("🎉 <b>تبریک، برنده شدید!</b>", box(f"🎁 جایزه: <b>{amount(prize)}</b>", "💰 به کیف پول شما اضافه شد."), after), [[("💰 کیف پول", "w", GO)], [HOME]]


# ---- reselling

def agent(c, uid, origin):
    g, m = growth.load(c), c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()
    if m["agent"]:
        import perkbot

        parts, rows = perkbot.desk(c, uid)
        sold = c.execute(f"SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved' AND {growth.PAID}", (uid,)).fetchone()
        return page("💼 <b>همکاری در فروش</b>", "شما همکار فونیکس وریفای هستید؛ از همراهی‌تان ممنونیم.",
                    box(f"🎁 تخفیف همیشگی: <b>{m['agent']}%</b>", f"🧾 خرید موفق: <b>{sold[0]} سفارش</b>", f"💰 جمع خرید: <b>{sold[1]:,} تومان</b>"),
                    *parts, hint("تخفیف روی هر خرید و تمدید کانفیگ خودکار حساب می‌شود.")), [
            [("🛒 خرید سرویس", "b", BUY)], *rows, [HOME]]
    check(g.agents, "همکاری در فروش فعلاً فعال نیست.")
    return page(words.screen(c, "agent"),
                box(f"🎁 تا <b>{g.agent_percent}%</b> تخفیف همیشگی روی هر خرید و تمدید", "✅ بعد از تأیید مدیر، خودکار حساب می‌شود", head="مزیت همکاری"),
                "چند خط از کارتان بنویسید؛ مدیر بررسی می‌کند و جواب همین‌جا می‌آید."), [[("✏️ ارسال درخواست", "+aq", BUY)], [HOME]]


def agent_ask(c, uid, origin):
    check(growth.load(c).agents, "همکاری در فروش فعلاً فعال نیست.")
    return question("agent", "💼 <b>درخواست همکاری</b>", "چند خط دربارهٔ کارتان بنویسید: کجا می‌فروشید و ماهی چند کانفیگ؟"), "معرفی کوتاه"


def agent_asked(c, uid, origin, text):
    check(growth.load(c).agents and text, "همکاری در فروش فعلاً فعال نیست.")
    asked = c.execute("SELECT asked FROM member WHERE id=?", (uid,)).fetchone()[0]
    check(asked <= 0, "درخواست شما رسیده است؛ منتظر پاسخ مدیر بمانید.")
    check(now() + asked > 30 * 86400, "درخواست قبلی شما پذیرفته نشد؛ یک ماه بعد دوباره بفرستید یا با پشتیبانی صحبت کنید.")
    c.execute("UPDATE member SET asked=? WHERE id=?", (now(), uid))
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    shop.tell_owner(c, f"💼 درخواست همکاری تازه\n\n👤 کاربر: {m['fullName']} ({m['username']})\n\n{text}", ("✅ تعیین تخفیف همکار", "ga", uid), ("❌ رد درخواست", "gx", uid), ("👤 کاربر", "m", uid))
    return page("✅ <b>درخواست شما ثبت شد</b>", "مدیر بررسی می‌کند و جوابش همین‌جا به دستتان می‌رسد."), [[HOME]]


# ---- what the owner writes

def terms(c, uid, origin):
    return page("📋 <b>قوانین</b>", box(esc(growth.load(c).terms) or "هنوز قوانینی نوشته نشده است.")), [[HOME]]


def own_text(c, uid, origin, ref):
    x = pick(growth.load(c).links, ref)
    return f"<b>{esc(x['title'])}</b>\n\n{esc(x['value'])}", [[HOME]]


ROUTES = {"tk": (tickets, 0), "tn": (ticket_ask, 1), "to": (ticket, 1), "tr": (reply_ask, 1), "tc": (ticket_close, 1), "ts": (ticket_stars, 2),
          "rn": (rename_ask, 1), "ck": (look_ask, 0), "lo": (lookup, 0), "sh": (shift_ask, 0), "sy": (shifted, 3), "wh": (wheel, 0), "ws": (spun, 0),
          "ag": (agent, 0), "aq": (agent_ask, 0), "ru": (terms, 0), "ot": (own_text, 1)}
LATER = {"wd": (thrown, 0)}
TAG = re.compile(r"#(topic|reply|rename|look|shift|agent|seek|prefix|suffix)(?:_([0-9a-z]{1,8}))?$")
SUPPORT = {"tk", "tn", "to", "tr", "tc", "ts"}


def tagged(told):
    return TAG.search((told or "").strip())


def answered(c, uid, origin, tag, text):
    kind, ref = tag[1], tag[2] or ""
    if kind == "topic":
        return wrote(c, uid, text, ref)
    if kind == "reply":
        t = mine(c, uid, ref)
        check(t["state"] != "closed", "این گفتگو بسته شده است؛ گفتگوی تازه باز کنید.")
        return wrote(c, uid, text, ticket=t["id"])
    if kind == "rename":
        return renamed(c, uid, origin, ref, text)
    import perkbot

    return {"look": looked, "shift": shift_to, "agent": agent_asked, "seek": perkbot.sought, "prefix": perkbot.prefixed, "suffix": perkbot.suffixed}[kind](c, uid, origin, text)
