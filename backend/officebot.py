"""More of the owner's screens: posts for the channels, a batch of accounts, resellers and
their requests, groups for each kind of news, the subjects of tickets, and every text the
bot says. See adminbot.py and deskbot.py."""
import json
import re
import secrets
from fastapi import HTTPException
import club
import growth
import salesbot
import shop
import words
from adminbot import HOME, once, person, plan_rows
from salesbot import BUY, GO, STOP, ago, amount, box, esc, hint, page, pick, short
from shop import check, notify, now


def save(c, admin, **fields):
    return growth.store(c, admin, growth.load(c).version, **fields)


# ---- a post in the shop's channels

def post(c, admin, origin):
    places = growth.channels(growth.load(c))
    if not places:
        return page("📤 <b>ساخت پست کانال</b>", "هنوز کانالی ثبت نشده است.", "اول کانال فروشگاه را ثبت کنید؛ ربات باید مدیر آن باشد."), [
            [("➕ افزودن کانال", "+f:channel", BUY)], [HOME]]
    return page("📤 <b>ساخت پست کانال</b>", box(*(f"📣 {esc(x)}" for x in places)),
                "پستتان را بنویسید یا عکس و ویدیو بفرستید؛ پیش از گذاشتن، تأیید می‌گیریم."), [
        [("✏️ پست تازه", "+f:post", BUY)], [("📋 گذاشتن لیست قیمت", "pl")], [HOME]]


def post_ask(c, event):
    """The owner's own message, to be copied as it stands, with its formatting."""
    check(event.get("id"), "این پیام خوانده نشد؛ دوباره بفرستید.")
    places, id = growth.channels(growth.load(c)), event["id"]
    check(places, "اول کانال را ثبت کنید.")
    nonce = secrets.token_hex(4)
    rows = [[(f"✅ با دکمهٔ خرید در {x}", f"pc:{id}:1:{i}:{nonce}", BUY)] for i, x in enumerate(places)]
    rows += [[(f"📤 بدون دکمه در {x}", f"pc:{id}:0:{i}:{nonce}")] for i, x in enumerate(places)]
    return page("📤 <b>این پست گذاشته شود؟</b>", "همان پیامی که فرستادید، بدون تغییر در کانال می‌نشیند.",
                hint("تا پیش از گذاشته شدن، آن را از این گفتگو پاک نکنید.")), rows + [[("❌ انصراف", "cl", STOP)]]


def post_send(c, admin, id, button, at, nonce, later, to):
    import bots
    from telegram import Unavailable

    places = growth.channels(growth.load(c))
    check(id.isdecimal() and at.isdecimal() and int(at) < len(places))
    once(c, nonce + at)
    row, place = bots.get(c, "sales"), places[int(at)]
    shop.audit(c, admin, "post", place)
    keys = {"reply_markup": json.dumps(salesbot.message(1, ("", [[("🛒 خرید از ربات", "https://t.me/" + row["username"], BUY)]]),
                                                        salesbot.icons(row))["reply_markup"])} if button == "1" else {}

    def put():
        try:
            bots.client(row).call("copyMessage", chat_id=place, from_chat_id=int(row["owner_id"]), message_id=int(id), **keys)
            done = page("✅ <b>پست گذاشته شد</b>", box(f"📣 کانال: <b>{esc(place)}</b>"))
        except Unavailable:
            done = salesbot.oops("تلگرام نپذیرفت؛ ربات باید در کانال مدیر باشد و پیام اصلی پاک نشده باشد.")
        bots.deliver(row, to, (done, [[("📤 پست تازه", "cl", GO)], [HOME]]))

    later.append(put)
    return page("⏳ <b>در حال گذاشتن پست…</b>", "نتیجه همین‌جا می‌آید."), [[HOME]]


# ---- a batch of accounts

COUNTS = 1, 5, 10, 20, 30, 50


def mint_node(c, ref):
    import nodebot

    return None if ref == "-" else nodebot.node_of(c, ref)


def mintable(c, node):
    """The plans an account may be made from here: on sale, and of the panel this server is on."""
    here = node and {r["plan"] for r in c.execute("SELECT plan FROM wui_plan WHERE panel=?", (node["panel"],))}
    return [p for p in plan_rows(c) if p["category"] == "config" and p["on"] and (not node or p["id"] in here)]


def mint_box(c, node, *lines):
    return box(f"🖥 سرور: <b>{esc(node['name'] or node['title']) if node else 'سرورهای خود پلن'}</b>", *lines)


def mint(c, admin, origin):
    import nodebot

    batches = {}
    for r in c.execute("SELECT idem,snapshot,created,delivery FROM sale WHERE idem LIKE 'telegram/%/mint/%' ORDER BY created DESC LIMIT 300"):
        b = batches.setdefault(r["idem"].split("/")[1], [json.loads(r["snapshot"])["plan"]["title"], r["created"], 0, 0])
        b[2] += r["delivery"] == "delivered"
        b[3] += 1
    some = {p["id"] for p in mintable(c, None)}
    panels = {r["panel"] for r in c.execute("SELECT plan,panel FROM wui_plan") if r["plan"] in some}
    return page("⚡ <b>ساخت انبوه اکانت</b>", "چند اکانت را یک‌جا بسازید و لینک‌هایشان را در یک فایل بگیرید.\n\nروی کدام سرور ساخته شوند؟" if some else "هنوز پلن کانفیگ روشنی ندارید.",
                hint("رایگان ساخته می‌شوند و در حساب خرید خودتان می‌نشینند.")), (
        [[("🖥 سرورهای خود پلن", "mb:-", GO)]] + nodebot.node_keys(c, "mb", panels) if some else []) + [
        [(f"📥 {title[:20]} · {done} از {all_} · {ago(at)}", "ml:" + nonce, GO)] for nonce, (title, at, done, all_) in list(batches.items())[:5]] + [[HOME]]


def mint_section(c, admin, origin, at):
    from bossbot import sections

    node = mint_node(c, at)
    count = {}
    for p in mintable(c, node):
        count[p.get("type_id") or ""] = count.get(p.get("type_id") or "", 0) + 1
    check(count, "پلن روشنی روی پنل این سرور ندارید.")
    return page("⚡ <b>ساخت انبوه اکانت</b>", mint_box(c, node), "از کدام دسته؟"), [
        [(f"📋 {title[:40]} · {count[id]} پلن", f"mi:{at}:{short(id or '*')}", GO)] for id, title in [*sections(c), ("", "بدون دسته")] if id in count] + [
        [("🔙 بازگشت", "mk")]]


def mint_plans(c, admin, origin, at, section):
    node = mint_node(c, at)
    plans = [p for p in mintable(c, node) if short(p.get("type_id") or "*") == section]
    check(plans, "در این دسته پلن روشنی نیست.")
    return page("⚡ <b>ساخت انبوه اکانت</b>", mint_box(c, node), "کدام پلن؟"), [
        [(f"💎 {p['title'][:34]} · {amount(p.get('price', 0))}", f"mp:{short(p['id'])}:{at}", GO)] for p in plans[:40]] + [[("🔙 بازگشت", "mb:" + at)]]


def mint_count(c, admin, origin, ref, at):
    node = mint_node(c, at)
    p = pick(mintable(c, node), ref)
    found = [(f"{n} عدد", f"mq:{ref}:{n}:{at}") for n in COUNTS]
    return page("⚡ <b>ساخت انبوه اکانت</b>", mint_box(c, node, f"💎 پلن: <b>{esc(p['title'])}</b>"), "چند اکانت ساخته شود؟"), [
        found[:3], found[3:], [("✏️ تعداد دلخواه", "+f:many:" + short(f"{ref}/{at}"), GO)], [("🔙 بازگشت", f"mi:{at}:{short(p.get('type_id') or '*')}")]]


def mint_pair(c, ref):
    """(plan, server) by the one short name a question has room for."""
    import nodes

    for at in ("-", *(short(n["id"]) for n in nodes.every(c).values())):
        for p in mintable(c, mint_node(c, at)):
            if short(f"{short(p['id'])}/{at}") == ref:
                return p, at
    check(False, "این پلن یا سرور دیگر در دسترس نیست.")


def mint_ask(c, admin, origin, ref, count, at):
    node = mint_node(c, at)
    p = pick(mintable(c, node), ref)
    check(count.isdecimal() and 1 <= int(count) <= 50, "هر بار بین 1 تا 50 اکانت.")
    return page("⚡ <b>ساخت انبوه اکانت</b>", mint_box(c, node, f"💎 پلن: <b>{esc(p['title'])}</b>", f"📦 تعداد: <b>{int(count)} عدد</b>"),
                "⚠️ همه واقعاً روی پنل ساخته می‌شوند.\n\nساخته شود؟"), [
        [("✅ بله، بساز", f"my:{ref}:{int(count)}:{secrets.token_hex(4)}:{at}", BUY)], [("❌ انصراف", "mk", STOP)]]


def mint_do(c, admin, origin, ref, count, nonce, at):
    check(count.isdecimal() and re.fullmatch("[0-9a-f]{8}", nonce))
    node = mint_node(c, at)
    club.mint(c, admin, pick(mintable(c, node), ref)["id"], int(count), nonce, node and (node["panel"], node["tunnel"]))
    return batch(c, admin, origin, nonce)


def batch(c, admin, origin, nonce):
    rows = club.minted(c, nonce)
    check(rows, "این دسته پیدا نشد.")
    done, odd = sum(r["delivery"] == "delivered" for r in rows), sum(r["delivery"] not in ("delivered", "pending") for r in rows)
    keys = [[("📥 دریافت فایل لینک‌ها", "mf:" + nonce, BUY)]] if done else []
    if done < len(rows):
        keys.append([("🔄 بررسی دوباره", "ml:" + nonce)])
    return page("⚡ <b>اکانت‌های ساخته‌شده</b>", box(f"💎 پلن: <b>{esc(json.loads(rows[0]['snapshot'])['plan']['title'])}</b>",
                f"✅ آماده: <b>{done}</b> از {len(rows)}", f"⚠️ نیاز به بررسی: <b>{odd}</b>" if odd else ""),
                "" if done == len(rows) else "پنل یکی‌یکی می‌سازد؛ چند لحظه بعد دوباره نگاه کنید."), keys + [[("🔙 بازگشت", "mk")]]


def mint_file(c, admin, nonce, later, to):
    import bots

    lines = []
    for r in club.minted(c, nonce):
        s = c.execute("SELECT * FROM service WHERE id=? AND archived=0", (r["service_id"],)).fetchone() if r["service_id"] else None
        if s:
            lines.append(shop.credential(s).strip())
    check(lines, "هنوز لینکی آماده نیست.")
    row = bots.get(c, "sales")
    shop.audit(c, admin, "mint", nonce)
    text = "\n\n".join(f"{i}\n{x}" for i, x in enumerate(lines, 1))
    later.append(lambda: bots.document(row, to, f"accounts-{nonce}.txt", text.encode(), f"📥 {len(lines)} اکانت"))


# ---- resellers

def sold(c, uid, since=0):
    return c.execute(f"SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved' AND paid>=? AND {growth.PAID}", (uid, since)).fetchone()


def agents(c, admin, origin):
    rows = list(c.execute("SELECT id,fullName,username,agent FROM member WHERE role='user' AND agent>0 ORDER BY agent DESC,id"))
    asked = c.execute("SELECT count(*) FROM member WHERE role='user' AND agent=0 AND asked>0 AND status='approved'").fetchone()[0]
    refused = c.execute("SELECT count(*) FROM member WHERE role='user' AND agent=0 AND asked<0").fetchone()[0]
    month = {r["id"]: sold(c, r["id"], now() - 30 * 86400) for r in rows}
    rows.sort(key=lambda r: -month[r["id"]][1])
    keys = (
        [[(f"⏳ درخواست‌های منتظر · {asked}", "gr", STOP)]] if asked else []) + [
        [(f"💼 {(r['fullName'] or r['username'])[:18]} · {r['agent']}% · {int(month[r['id']][1]):,}", "ga:" + short(r["id"]))] for r in rows[:40]] + (
        [[(f"⏸ ردشده‌ها · {refused}", "gz")]] if refused else []) + (
        [[("📣 پیام به همهٔ همکاران", "+f:agent", GO)], [("❌ پایان همکاری", "gn", STOP)]] if rows else []) + [[("⚙️ تنظیم همکاری", "E:agents")], [HOME]]
    return page("💼 <b>همکاران فروش</b>", box(f"👥 همکار: <b>{len(rows)}</b>", f"💰 خرید 30 روز گذشته: <b>{int(sum(x[1] for x in month.values())):,} تومان</b>",
                f"⏳ درخواست منتظر: <b>{asked}</b>" if asked else ""), hint("پرفروش‌ترین‌های این ماه اول آمده‌اند.") if rows else "هنوز همکاری ندارید."), keys


def requests(c, admin, origin):
    rows = list(c.execute("SELECT id,fullName,username,asked FROM member WHERE role='user' AND agent=0 AND asked>0 ORDER BY asked LIMIT 40"))
    return page("⏳ <b>درخواست‌های همکاری</b>", "قدیمی‌ترین‌ها اول آمده‌اند." if rows else "✅ چیزی اینجا نیست."), [
        [(f"👤 {(r['fullName'] or r['username'])[:24]} · {ago(r['asked'])}", "ga:" + short(r["id"]))] for r in rows] + [[("🔙 همکاران فروش", "gl")]]


def refused(c, admin, origin):
    rows = list(c.execute("SELECT id,fullName,username,asked FROM member WHERE role='user' AND agent=0 AND asked<0 ORDER BY asked LIMIT 40"))
    return page("❌ <b>همکاران ردشده</b>", "این‌ها تا یک ماه نمی‌توانند دوباره درخواست بدهند. با «آزاد کردن»، همین حالا می‌توانند." if rows else "✅ کسی اینجا نیست.",
                hint("با زدن نام، می‌توانید مستقیم برایش تخفیف همکاری تعیین کنید.") if rows else ""), [
        [("✅ آزاد کردن", "gv:" + short(r["id"]), BUY), (f"👤 {(r['fullName'] or r['username'])[:24]} · {ago(-r['asked'])}", "ga:" + short(r["id"]))] for r in rows] + (
        [[("✅ آزادسازی همه", "gu", BUY)]] if len(rows) > 1 else []) + [[("⏳ درخواست‌های منتظر", "gr", GO), ("💼 همکاران فروش", "gl", GO)], [HOME]]


def free(c, admin, origin, *ref):
    who = [person(c, *ref)["id"]] if ref else [r["id"] for r in c.execute("SELECT id FROM member WHERE role='user' AND agent=0 AND asked<0")]
    n = sum(c.execute("UPDATE member SET asked=0 WHERE id=? AND asked<0 AND agent=0", (uid,)).rowcount for uid in who)
    check(n, "کسی در این فهرست نمانده است.")
    for uid in who:
        shop.audit(c, admin, "agent", uid)
    text, rows = refused(c, admin, origin)
    return page(f"✅ {n} نفر آزاد شدند و می‌توانند دوباره درخواست بدهند.", text), rows


def refuse_ask(c, admin, origin, ref):
    m = person(c, ref)
    check(m["asked"] > 0 and not m["agent"], "این درخواست دیگر منتظر نیست.")
    return page("❌ <b>رد درخواست همکاری</b>", box(f"👤 کاربر: <b>{esc(m['fullName'])}</b>"), "محترمانه به او خبر داده می‌شود و تا یک ماه دوباره نمی‌تواند درخواست بدهد.\n\nرد شود؟"), [
        [("❌ بله، رد کن", "gy:" + ref, STOP)], [("🔙 بازگشت", "ga:" + ref)]]


def refuse(c, admin, origin, ref):
    m = person(c, ref)
    check(c.execute("UPDATE member SET asked=? WHERE id=? AND asked>0 AND agent=0", (-now(), m["id"])).rowcount, "این درخواست دیگر منتظر نیست.")
    shop.audit(c, admin, "agent", m["id"])
    notify(c, m["id"], "💼 درخواست همکاری شما\n\nممنون که به ما اعتماد کردید. فعلاً نمی‌توانیم این همکاری را شروع کنیم.\n\nخرید و پشتیبانی شما مثل همیشه برقرار است.")
    return requests(c, admin, origin)


# ---- a group for each kind of news

def rooms(c, admin, origin):
    g = growth.load(c)
    return page("📊 <b>گروه‌های جدا</b>", "هر نوع خبر را به گروه یا کانال خودش بفرستید.", box(*(
        f"{label}: <b>{esc(g.rooms.get(k) or g.report or 'فقط خودتان')}</b>" for k, label in club.ROOMS.items())),
                hint("خودتان همیشه خبر را می‌گیرید. گروه را خصوصی نگه دارید؛ نام مشتری‌ها در خبر هست.")), [
        [(g.rooms.get(k) or "ثبت نشده", "+f:room:" + short(k)), (label, "+f:room:" + short(k))] for k, label in club.ROOMS.items()] + [
        [("🔙 کانال گزارش", "rc")]]


# ---- the subjects of tickets

def topics(c, admin, origin):
    now_there = club.topics(c)
    return page("💬 <b>دسته‌های تیکت</b>", "مشتری یکی از این‌ها را انتخاب می‌کند و بعد پیامش را می‌نویسد.",
                hint("برای تغییر نام یا حذف، روی دسته بزنید.")), [
        [(f"{mark} {title}", "tz:" + short(k), GO)] for k, (mark, title) in now_there.items()] + (
        [[("➕ دستهٔ تازه", "+f:subject", BUY)]] if len(now_there) < 8 else []) + (
        [[("🔄 برگشت به دسته‌های اول", "tR", STOP)]] if growth.load(c).topics else []) + [[("🔙 تیکت‌ها", "tl")]]


def topic_of(c, ref):
    found = next(((k, " ".join(v)) for k, v in club.topics(c).items() if short(k) == ref), None)
    check(found, "این دسته دیگر نیست.")
    return found


def topic(c, admin, origin, ref):
    k, title = topic_of(c, ref)
    n = c.execute("SELECT count(*) FROM ticket WHERE topic=?", (k,)).fetchone()[0]
    return page(f"💬 <b>{esc(title.split(' ', 1)[-1])}</b>", box(f"💬 تیکت‌های این دسته: <b>{n}</b>"), "با حذف دسته، گفتگوهای قبلی پاک نمی‌شوند."), [
        [("✏️ تغییر نام", "+f:subject:" + ref, GO)], [("🗑 حذف دسته", "tD:" + ref, STOP)], [("🔙 دسته‌های تیکت", "tg")]]


def labelled(c):
    return {k: " ".join(v) for k, v in club.topics(c).items()}


def topic_drop(c, admin, origin, ref):
    k, now_there = topic_of(c, ref)[0], labelled(c)
    check(len(now_there) > 1, "دست‌کم یک دسته باید بماند.")
    save(c, admin, topics={x: y for x, y in now_there.items() if x != k})
    return topics(c, admin, origin)


def topics_reset(c, admin, origin):
    save(c, admin, topics={})
    return topics(c, admin, origin)


def picture(c, ref, later, to):
    """A picture a customer sent with a ticket, to whoever pressed: the owner or a helper."""
    import bots

    r = pick(c.execute("SELECT id,photo FROM ticket_line WHERE photo IS NOT NULL"), ref)
    row = bots.get(c, "sales")
    later.append(lambda: bots.again(row, to or row["owner_id"], r["photo"]))


# ---- everything the bot says

def texts(c, admin, origin):
    own = growth.load(c).words
    count = lambda g: sum(k in own for k, v in words.WORDS.items() if v[0] == g)
    return page("✏️ <b>متن پیام‌های ربات</b>", "هر متنی را که دوست ندارید به زبان خودتان بنویسید.",
                box(f"📋 همهٔ متن‌ها: <b>{len(words.WORDS)}</b>", f"✏️ تغییریافته: <b>{len(own)}</b>")), [
        [(title + (f" · {count(g)}" if count(g) else ""), "wg:" + g)] for g, title in words.GROUPS.items()] + [[("🔙 تنظیمات ربات", "tx")]]


def group(c, admin, origin, g):
    check(g in words.GROUPS)
    own = growth.load(c).words
    mark, _, title = words.GROUPS[g].partition(" ")
    return page(f"{mark} <b>{title}</b>", hint("✏️ یعنی متن خودتان در کار است.")), [
        [(("✏️ " if k in own else "📋 ") + v[1], "wv:" + k)] for k, v in words.WORDS.items() if v[0] == g] + [[("🔙 متن پیام‌ها", "wd")]]


def word(c, admin, origin, k):
    check(k in words.WORDS)
    slots = words.slots(k)
    return page(f"✏️ <b>{words.WORDS[k][1]}</b>", box(esc(words.written(c, k)), head="متن فعلی"),
                ("هرجا این‌ها را بگذارید، ربات مقدارش را می‌نویسد: " + " ".join(f"<code>{{{x}}}</code>" for x in slots)) if slots else ""), [
        [("✏️ نوشتن متن تازه", "+f:word:" + short(k), BUY)]] + (
        [[("🔄 برگشت به متن اول", "wz:" + k, STOP)]] if k in growth.load(c).words else []) + [[("🔙 بازگشت", "wg:" + words.WORDS[k][0])]]


def word_reset(c, admin, origin, k):
    save(c, admin, words={x: y for x, y in growth.load(c).words.items() if x != k})
    return word(c, admin, origin, k)


# ---- less money in every wallet

def debit_all(c, admin, origin, value, nonce):
    check(value.isdecimal() and 0 < int(value) <= 10**9)
    once(c, nonce)
    n = 0
    for r in list(c.execute("SELECT id,balance FROM member WHERE role='user' AND status='approved' AND balance>0 ORDER BY id")):
        part = min(int(value), r["balance"])
        shop.adjust(c, admin, shop.Credit(uid=r["id"], delta=-part, reason="اصلاح موجودی توسط مدیر", idem=f"telegram/{nonce}/{r['id']}"))
        notify(c, r["id"], f"💰 موجودی کیف پول شما تغییر کرد\n\n🔴 کاهش: {part:,} تومان\n💰 موجودی: {r['balance'] - part:,} تومان\n\nاگر سؤالی دارید، به پشتیبانی بنویسید.")
        n += 1
    return page("✅ <b>اعتبار کم شد</b>", box(f"👥 کاربر: <b>{n}</b>")), [[HOME]]


# ---- of the channels and the codes

def channel_drop(c, admin, origin, ref):
    from adminbot import feature

    g = growth.load(c)
    left = [x for x in growth.channels(g) if short(x) != ref]
    save(c, admin, channel=left[0] if left else "", more=left[1:], **({} if left else {"join": False}))
    return feature(c, admin, origin, "join")


def coupon_who(c, admin, origin, ref, seen):
    from adminbot import resource
    from deskbot import coupon, coupons

    d = resource(c, "coupon", pick(coupons(c), ref)["id"])
    check(str(d.version) == seen, "این کد در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"agents": not d.agents}))
    return coupon(c, admin, origin, ref)


# ---- answers

ASK = {
    "post": ("📤 <b>پست کانال</b>\n\nپستتان را همین‌جا بنویسید، یا عکس، ویدیو یا فایل بفرستید، یا پیامی را فروارد کنید.", "متن پست"),
    "subject": ("💬 <b>دستهٔ تیکت</b>\n\nنام دسته را بنویسید (تا 30 حرف)؛ اگر با ایموجی شروع شود، همان کنارش می‌آید.", "نام دسته"),
    "room": ("📊 <b>گروه خبرها</b>\n\nاول ربات فروش را عضو گروه یا مدیر کانال کنید، بعد آیدی آن را بنویسید: ‎@mygroup یا شناسهٔ عددی که با ‎- شروع می‌شود.\n\n<i>برای حذف، فقط - بنویسید.</i>", "@group"),
    "word": (f"✏️ <b>متن تازه</b>\n\nمتن را بنویسید (تا {words.LIMIT} حرف). خط اول عنوان است؛ بعد یک خط خالی و بقیهٔ متن.\n\n<i>برای برگشت به متن اول، فقط - بنویسید.</i>", "متن تازه"),
    "ungift": ("💰 <b>کاهش اعتبار همگانی</b>\n\nاز هر کیف پول چند تومان کم شود؟ فقط عدد بنویسید.\n\n<i>موجودی هیچ‌کس منفی نمی‌شود.</i>", "مبلغ به تومان"),
    "many": ("✏️ <b>تعداد دلخواه</b>\n\nچند اکانت ساخته شود؟ عددی بین 1 تا 50 بنویسید.", "تعداد"),
    "each": ("🎁 <b>سقف هر نفر</b>\n\nهر نفر چند بار از این کد استفاده کند؟ 0 یعنی بدون سقف.", "عدد"),
}


def key_of(ref, keys):
    found = next((k for k in keys if short(k) == ref), None)
    check(found)
    return found


def about(c, kind, ref):
    if kind == "word":
        k = key_of(ref, words.WORDS)
        slots = words.slots(k)
        return f"<b>{words.WORDS[k][1]}</b>" + ("\nجای‌خالی‌ها: " + " ".join("{" + x + "}" for x in slots) if slots else "")
    if kind == "room":
        return f"<b>{club.ROOMS[key_of(ref, club.ROOMS)]}</b>"
    if kind == "many":
        return f"💎 <b>{esc(mint_pair(c, ref)[0]['title'])}</b>"
    if kind == "subject" and ref:
        return f"<b>{esc(topic_of(c, ref)[1])}</b>"
    if kind == "each":
        from deskbot import coupons

        return f"<b>{esc(pick(coupons(c), ref)['id'])}</b>"
    return ""


def answered(c, admin, origin, kind, ref, text):
    from adminbot import number, resource

    if kind == "word":
        k, own = key_of(ref, words.WORDS), growth.load(c).words
        why = "" if text == "-" else words.wrong(k, text)
        check(not why, why)
        save(c, admin, words={**{x: y for x, y in own.items() if x != k}, **({} if text == "-" else {k: text})})
        return word(c, admin, origin, k)
    if kind == "many":
        p, at = mint_pair(c, ref)
        return mint_ask(c, admin, origin, short(p["id"]), str(max(0, number(text))), at)
    if kind == "subject":
        text, now_there = " ".join(text.split()), labelled(c)
        check(0 < len(text) <= 30, "نام دسته باید بین 1 تا 30 حرف باشد.")
        mark = salesbot.EMOJI.match(text)
        title = f"{mark[0]} {text[mark.end():].strip()}" if mark and text[mark.end():].strip() else "💬 " + text
        k = topic_of(c, ref)[0] if ref else secrets.token_hex(3)
        check(ref or len(now_there) < 8, "حداکثر 8 دسته می‌توانید داشته باشید.")
        save(c, admin, topics={**now_there, k: title})
        return topics(c, admin, origin)
    if kind == "room":
        return room_set(c, admin, origin, key_of(ref, club.ROOMS), text.strip())
    if kind == "each":
        from deskbot import coupon, coupons

        value = number(text)
        check(0 <= value <= 1000, "عددی بین 0 تا 1000 بنویسید.")
        shop.store(c, admin, resource(c, "coupon", pick(coupons(c), ref)["id"]).model_copy(update={"each": value}))
        return coupon(c, admin, origin, ref)
    value = number(text)
    check(0 < value <= 10**9, "مبلغ معتبر نیست.")
    parts = [min(value, r[0]) for r in c.execute("SELECT balance FROM member WHERE role='user' AND status='approved' AND balance>0")]
    check(parts, "کیف پول همه خالی است.")
    return page("💰 <b>کاهش اعتبار همگانی</b>", box(f"👥 کاربر دارای موجودی: <b>{len(parts)}</b>", f"🔴 از هر نفر: <b>تا {value:,} تومان</b>",
                f"🧾 جمع کل: <b>{sum(parts):,} تومان</b>"), "⚠️ به همهٔ آن‌ها خبر داده می‌شود.\n\nکم شود؟"), [
        [("✅ بله، کم کن", f"gk:{value}:{secrets.token_hex(4)}", STOP)], [("❌ انصراف", "fi", STOP)]]


def room_set(c, admin, origin, k, to):
    import bots
    from telegram import Unavailable

    others = {x: y for x, y in growth.load(c).rooms.items() if x != k}
    if to != "-":
        if not re.fullmatch(r"-[0-9]{5,16}", to):
            to = "@" + re.sub(r"^(https?://)?(t\.me/)?@?", "", to).strip("/")
        others[k] = to
    save(c, admin, rooms=others)
    if to != "-":
        try:
            bots.post(bots.get(c, "sales"), to, (f"✅ خبرهای «{club.ROOMS[k].split(' ', 1)[1]}» در این گروه نوشته می‌شود.", []))
        except (Unavailable, HTTPException, ValueError, TypeError):
            check(False, "ربات نتوانست در این گروه بنویسد؛ باید عضو گروه یا مدیر کانال باشد.")
    return rooms(c, admin, origin)


ROUTES = {"cl": (post, 0), "mk": (mint, 0), "mb": (mint_section, 1), "mi": (mint_plans, 2), "mp": (mint_count, 2), "mq": (mint_ask, 3), "my": (mint_do, 4), "ml": (batch, 1),
          "gl": (agents, 0), "gr": (requests, 0), "gz": (refused, 0), "gv": (free, 1), "gu": (free, 0), "gx": (refuse_ask, 1), "gy": (refuse, 1),
          "ro": (rooms, 0), "tg": (topics, 0), "tz": (topic, 1), "tD": (topic_drop, 1), "tR": (topics_reset, 0),
          "wd": (texts, 0), "wg": (group, 1), "wv": (word, 1), "wz": (word_reset, 1), "gk": (debit_all, 2), "jx": (channel_drop, 1),
          "ct": (coupon_who, 2)}
# These answer over the network, after our reply.
LATER = {"pc": (post_send, 4), "mf": (mint_file, 1)}
