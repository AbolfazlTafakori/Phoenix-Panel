"""The owner's side of the sales bot: the daily work of the panel under glass buttons.

Every step runs the site's own functions, so its rules and its audit log hold here too.
Nothing is remembered between two messages: a question carries a tag (#credit_1a2b3c4d)
that comes back with the owner's reply, and a confirmation carries what it confirms.
Backup files, panel tokens and passwords stay on the site, behind its password.
"""
import json
import re
import secrets
from fastapi import HTTPException
import management
import chains
import club
import growth
import shop
import words
from salesbot import (ago, amount, box, BUY, catalog, esc, GO, hint, jalali, KINDS, onoff, oops, own, page as sheet, pick,
                      question, short, desk as site, size, state, status, STOP, term, volume)
from shop import check, now, notify, settings

HOME = ("🏠 منوی مدیریت", "h")
PAGE = 8
REASONS = ("واریزی دیده نشد.", "مبلغ واریزی با سفارش یکی نیست.", "رسید خوانا نیست؛ رسید روشن‌تری بفرستید.", "این رسید تکراری است.")
MARK = {"approved": ("🟢", "تأییدشده"), "pending": ("⏳", "در انتظار تأیید"), "rejected": ("🔴", "مسدود یا ردشده")}
METHODS = {"gateway": "درگاه آنلاین", "card": "کارت به کارت", "crypto": "رمزارز", "wallet": "کیف پول"}
CUT = "\n\n———\n"


def rows_of(c, table, ref, where="1=1"):
    found = pick(c.execute(f"SELECT id FROM {table} WHERE {where}"), ref)
    return c.execute(f"SELECT * FROM {table} WHERE id=?", (found["id"],)).fetchone()


def person(c, ref):
    return rows_of(c, "member", ref, "role='user'")


def name(c, uid):
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    return esc(m["fullName"] or m["username"]) if m else "—"


def once(c, nonce):
    """A second tap on the same confirmation does nothing."""
    check(c.execute("INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", ("admin/" + nonce, now())).rowcount,
          "این کار همین حالا انجام شد.")


def pages(action, page, total):
    out = []
    if page > 0:
        out.append(("➡️ قبلی", f"{action}:{page - 1}"))
    if (page + 1) * PAGE < total:
        out.append(("⬅️ بعدی", f"{action}:{page + 1}"))
    return [out] if out else []


# ---- the front page

WAITING = "state='approved' AND delivery<>'delivered'"


def menu(origin):
    """Red waits for you, green brings money, blue is people and orders, dark is settings."""
    return [
        [("🔗 آدرس پنل وب", "ad")],
        [("🌐 پنل وب", site(origin), GO)],
        [("📊 آمار کلی", "st", GO), ("💬 پیام خصوصی", "+f:whom", GO)],
        [("📊 آمار پنل‌ها", "xu", GO), ("🧾 سفارش‌ها", "o:0", GO)],
        [("👥 مدیریت کاربران", "u:0", GO)],
        [("⚡ ساخت انبوه اکانت", "mk", GO), ("🎯 هدیهٔ حجم و زمان", "gf", GO)],
        [("🔎 جستجوی کانفیگ کاربر", "+f:find", GO)],
        [("🖥 مدیریت و تنظیمات سرورها", "sv")],
        [("📋 مدیریت دسته‌ها", "kt")],
        [("💎 مدیریت پلن‌ها", "p", BUY)],
        [("💬 بخش پیام‌ها", "a", GO)],
        [("📤 ساخت پست کانال", "cl", GO)],
        [("🎁 مدیریت تخفیف‌ها", "cp", BUY), ("🔗 مدیریت دکمه‌ها", "lk")],
        [("⚙️ تنظیمات ربات", "tx", GO), ("💰 بخش مالی", "fi", BUY)],
        [("💬 تیکت‌ها", "tl", GO)],
        [("💼 همکاری در فروش", "gl", GO), ("❌ رد همکار", "gz", STOP)],
        [("👤 همکاران مدیریت", "hp")],
        [("🎉 قرعه‌کشی همکاران", "+f:raffle")],
        [("🎛 چیدمان کلیدهای اصلی", "ly", GO)],
        [("🔄 ریست اکانت تست", "ta", GO)],
        [("⭐ برترین‌ها", "tt", GO)],
        [("🗑 حذف سرویس یتیم", "or", STOP)],
        [("🔄 به‌روزرسانی", "h")], [("🏠 برگشت به منوی اصلی", "~h")]]


def home(c, admin, origin):
    count = lambda where, *v: c.execute("SELECT count(*) FROM " + where, v).fetchone()[0]
    today = management.report(c, 1, now())["current"][0]
    joins, receipts = count("member WHERE status='pending' AND role='user'"), count("sale WHERE state='pending_review'")
    late = count("sale WHERE " + WAITING)
    asked = count("ticket WHERE state='open'")
    s = settings(c)
    running = count("service WHERE archived=0 AND paused=0 AND (ends=0 OR ends>?) AND (capacity=0 OR capacity>used)", now())
    people = count("member WHERE role='user' AND status='approved'")
    todo = [(f"{label} · {n}", to, STOP) for label, to, n in (
        ("🧾 رسیدها", "r", receipts), ("📦 تحویل", "d", late), ("👤 عضویت", "j", joins), ("💬 تیکت", "tl", asked)) if n]
    text = sheet("👑 <b>مدیریت فونیکس وریفای</b>",
                 box(f"💰 فروش: <b>{today['amount']:,} تومان</b>", f"🧾 سفارش: <b>{today['count']}</b>", head="امروز"),
                 box(f"👥 کاربران: <b>{people}</b>", f"📦 سرویس فعال: <b>{running}</b>", head="فروشگاه"),
                 f"⏳ <b>{joins + receipts + late + asked} کار</b> منتظر شماست؛ دکمه‌های قرمز را ببینید." if todo else "✅ کاری منتظر شما نیست.",
                 "⚠️ سایت در حالت تعمیر است." if s.get("maintenance") else "",
                 "" if s.get("sales", True) else "⏸ فروش متوقف است.")
    return text, [todo[i:i + 2] for i in range(0, len(todo), 2)] + menu(origin)


# ---- orders

def order_button(c, r):
    title = json.loads(r["snapshot"])["plan"]["title"][:20]
    return [(f"{status(r)[0]} {name_of(c, r['uid'])} · {title} · {amount(r['amount'])}", "i:" + short(r["id"]))]


def name_of(c, uid):
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    return (m["fullName"] or m["username"])[:16] if m else "—"


def receipts(c, admin, origin):
    rows = list(c.execute("SELECT * FROM sale WHERE state='pending_review' ORDER BY created LIMIT 20"))
    return sheet("🧾 <b>رسیدهای منتظر بررسی</b>", hint("قدیمی‌ترین‌ها اول آمده‌اند.") if rows else box("✅ رسیدی منتظر بررسی نیست.")), [
        order_button(c, r) for r in rows] + [[HOME]]


def deliveries(c, admin, origin):
    rows = list(c.execute(f"SELECT * FROM sale WHERE {WAITING} ORDER BY paid LIMIT 20"))
    return sheet("📦 <b>سفارش‌های منتظر تحویل</b>", hint("پولشان رسیده است و هنوز تحویل نشده‌اند.") if rows else box("✅ سفارشی منتظر تحویل نیست.")), [
        order_button(c, r) for r in rows] + [[HOME]]


def orders(c, admin, origin, page):
    page = int(page)
    shop.expire(c)
    total = c.execute("SELECT count(*) FROM sale WHERE state<>'expired'").fetchone()[0]
    rows = c.execute("SELECT * FROM sale WHERE state<>'expired' ORDER BY created DESC,id LIMIT ? OFFSET ?", (PAGE, page * PAGE))
    return sheet("🧾 <b>سفارش‌ها</b>", box(f"📦 تعداد: <b>{total}</b>"), hint("تازه‌ترین‌ها اول آمده‌اند.")), [order_button(c, r) for r in rows] + pages("o", page, total) + [[("⏳ پرداخت‌های ناتمام", "qu", GO)], [HOME]]


def order(c, admin, origin, ref):
    r = rows_of(c, "sale", ref)
    snap, (mark, label) = json.loads(r["snapshot"]), status(r)
    plan = snap["plan"]
    lines = [f"👤 مشتری: <b>{name(c, r['uid'])}</b>", f"💎 پلن: <b>{esc(plan['title'])}</b>" + (" · تمدید" if r["requested"] else ""),
             f"{mark} وضعیت: <b>{label}</b>", f"📅 تاریخ: <b>{jalali(r['created'])}</b>"]
    if r["reason"]:
        lines.append("📋 علت: " + esc(r["reason"]))
    paid, note = [f"💰 مبلغ: <b>{amount(r['amount'])}</b>", f"💳 روش: <b>{METHODS.get(r['method'], r['method'])}</b>"], ""
    proof = c.execute("SELECT tracking,last4,image IS NOT NULL AS photo FROM proof WHERE sale_id=?", (r["id"],)).fetchone()
    if proof and not proof["tracking"].startswith("telegram/"):
        paid.append(f"📋 پیگیری: <code>{esc(proof['tracking'])}</code>")
    if proof and proof["last4"]:
        paid.append(f"💳 چهار رقم آخر کارت: <code>{esc(proof['last4'])}</code>")
    dest = snap.get("destination") or {}
    if snap.get("units"):
        paid.append(f"🪙 مقدار: <b>{esc(snap['units'])}</b> {esc(dest['title'])} · {esc(dest['network'])}")
    if r["state"] == "pending_review" and r["review_required"]:
        note = ("⚠️ این واریز خودکار پذیرفته نشد؛ با کیف پول خودتان تطبیق دهید." if dest.get("verify") else
                "⚠️ واریز دیرهنگام بوده یا شرایط پلن تغییر کرده است؛ با حساب خودتان تطبیق دهید.")
    elif r["state"] == "pending_review" and dest.get("verify"):
        note = "🔄 شبکه در حال بررسی خودکار است و نیازی به کار شما نیست."
    rows = []
    if proof and dest.get("coin"):
        rows.append([("🌐 دیدن تراکنش در شبکه", chains.page(dest["coin"], proof["tracking"]), GO)])
    if proof and proof["photo"]:
        rows.append([("📸 دیدن رسید", "z:" + ref, GO)])
    if r["state"] == "pending_review":
        rows.append([("✅ تأیید پرداخت", "k:" + ref, BUY), ("❌ رد", "x:" + ref, STOP)])
    if r["state"] == "approved" and r["delivery"] != "delivered":
        rows.append([("🔄 ساخت دوباره", "t:" + ref, GO)])
        if not plan.get("wui_panel"):
            rows.append([("✅ ثبت تمدید", "D:" + ref, BUY)] if r["requested"]
                        else [("🔑 تحویل دستی", "+f:deliver:" + ref, BUY)])
    if r["service_id"]:
        rows.append([("📦 سرویس", "v:" + short(r["service_id"]), GO)])
    return sheet(f"🧾 <b>سفارش</b> #{ref}", box(*lines, head="مشخصات سفارش"), box(*paid, head="پرداخت"), note), rows + [
        [("👤 کاربر", "m:" + short(r["uid"])), ("🔙 سفارش‌ها", "o:0")]]


def approve_ask(c, admin, origin, ref):
    r = rows_of(c, "sale", ref)
    check(r["state"] == "pending_review", "این رسید دیگر منتظر بررسی نیست.")
    late = ("⚠️ <b>واریز دیرهنگام بوده، شرایط پلن تغییر کرده یا تراکنش خودکار پذیرفته نشده است.</b> فقط اگر مبلغ را در حساب خود دیده‌اید تأیید کنید."
            if r["review_required"] else "")
    return (sheet("✅ <b>تأیید پرداخت</b>", box(f"👤 مشتری: <b>{name(c, r['uid'])}</b>", f"💰 مبلغ: <b>{amount(r['amount'])}</b>"), late,
                  "با تأیید، سفارش آماده و تحویل می‌شود. تأیید می‌کنید؟"),
            [[("✅ بله، تأیید کن", f"K:{ref}:{r['review_required']}", BUY)], [("🔙 بازگشت", "i:" + ref)]])


def decide(c, admin, ref, **d):
    shop.settle(c, admin, rows_of(c, "sale", ref)["id"], shop.Decision(**d))


def approve(c, admin, origin, ref, seen):
    decide(c, admin, ref, action="approve", reconciled=seen == "1")
    return order(c, admin, origin, ref)


def reject_ask(c, admin, origin, ref):
    return sheet("❌ <b>رد پرداخت</b>", "علت را انتخاب کنید.", hint("همین متن برای مشتری فرستاده می‌شود.")), [
        [(text, f"X:{ref}:{i}", STOP)] for i, text in enumerate(REASONS)] + [
        [("✏️ علت دیگر", "+f:reject:" + ref)], [("🔙 بازگشت", "i:" + ref)]]


def reject(c, admin, origin, ref, index):
    decide(c, admin, ref, action="reject", reason=REASONS[int(index)])
    return order(c, admin, origin, ref)


def retry(c, admin, origin, ref):
    shop.again(c, admin, rows_of(c, "sale", ref)["id"])
    text, rows = order(c, admin, origin, ref)
    return sheet("🔄 دوباره در صف ساخت قرار گرفت.", text), rows


def renewed(c, admin, origin, ref):
    decide(c, admin, ref, action="deliver")
    return order(c, admin, origin, ref)


def photo(c, admin, origin, ref, later, to):
    import bots

    r = rows_of(c, "sale", ref)
    image = c.execute("SELECT image FROM proof WHERE sale_id=?", (r["id"],)).fetchone()
    check(image and image[0], "برای این سفارش عکسی نیست.")
    row, data = bots.get(c, "sales"), bytes(image[0])
    text = f"🧾 #{ref} · {name_of(c, r['uid'])} · {amount(r['amount'])}"
    later.append(lambda: bots.photo(row, to or row["owner_id"], data, text))


# ---- people

def joins(c, admin, origin):
    rows = list(c.execute("SELECT * FROM member WHERE status='pending' AND role='user' ORDER BY registered LIMIT 20"))
    return sheet("👤 <b>درخواست‌های عضویت</b>", "برای تأیید یا رد، یکی را انتخاب کنید." if rows else box("✅ درخواستی منتظر تأیید نیست.")), [
        [(f"⏳ {m['fullName'][:24]} · {ago(m['registered'])}", "m:" + short(m["id"]))] for m in rows] + [[HOME]]


def member_button(m):
    return [(f"{MARK[m['status']][0]} {(m['fullName'] or m['username'])[:24]} · {format(m['balance'], ',')}", "m:" + short(m["id"]))]


def members(c, admin, origin, page):
    page = int(page)
    query, values = management.find_people()
    total = c.execute(f"SELECT count(*) FROM ({query}) AS found", values).fetchone()[0]
    rows = c.execute(query + " ORDER BY registered DESC,id LIMIT ? OFFSET ?", values + [PAGE, page * PAGE])
    return (sheet("👥 <b>کاربران</b>", box(f"👤 تعداد: <b>{total}</b>"),
                  "🔎 برای جستجو، نام، نام کاربری، شماره، شناسه یا لینک کانفیگ را همین‌جا بنویسید."),
            [member_button(m) for m in rows] + pages("u", page, total) + [[HOME]])


def search(c, admin, origin, text):
    named = re.fullmatch(r"#?([0-9a-f]{8})", text)
    if named and any(short(r["id"]) == named[1] for r in c.execute("SELECT id FROM sale")):
        return order(c, admin, origin, named[1])
    query, values = management.find_people(text)
    rows = list(c.execute(query + " ORDER BY registered DESC,id LIMIT 20", values))
    if len(rows) == 1:
        return member(c, admin, origin, short(rows[0]["id"]))
    return sheet("🔎 <b>نتیجهٔ جستجو</b>", box(f"📋 عبارت: <b>{esc(text[:60])}</b>", f"👤 {len(rows)} کاربر پیدا شد." if rows else "کاربر یا سفارشی پیدا نشد.")), [
        member_button(m) for m in rows] + [[("👥 همهٔ کاربران", "u:0"), HOME]]


def member(c, admin, origin, ref):
    m = person(c, ref)
    mark, label = MARK[m["status"]]
    mine = own(c, m["id"])
    paid = c.execute("SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved' AND snapshot NOT LIKE ?",
                     (m["id"], management.TOPUP)).fetchone()
    who = [f"{mark} وضعیت: <b>{label}</b>", f"🔑 نام کاربری: <code>{esc(m['username'])}</code>"]
    who += [f"{t}: <code>{esc(v)}</code>" for t, v in (("▫️ تلفن", m["phone"]), ("▫️ تلگرام", m["handle"])) if v]
    who += ["💬 ربات: <b>" + ("وصل" + ("" if m["alerts"] else "، اعلان خاموش") if m["peer"] else "وصل نیست") + "</b>",
            f"📅 عضویت: <b>{jalali(m['registered'])}</b>"]
    trade = [f"💰 موجودی: <b>{m['balance']:,} تومان</b>", f"🧾 خرید: <b>{paid[0]}</b> سفارش · {paid[1]:,} تومان",
             f"📦 سرویس: <b>{sum(state(s)[0] == '🟢' for s in mine)}</b> فعال از {len(mine)}",
             f"💼 همکار فروش: <b>{m['agent']}%</b> تخفیف" if m["agent"] else "",
             f"🧾 بدهی: <b>{m['debt']:,} تومان</b>" if m["debt"] else ""]
    if m["status"] == "pending":
        rows = [[("✅ تأیید عضویت", f"J:{ref}:approved:pending", BUY), ("❌ رد", f"J:{ref}:rejected:pending", STOP)]]
    elif m["status"] == "rejected":
        rows = [[("✅ فعال‌سازی دوباره", f"J:{ref}:approved:rejected", BUY)]]
    else:
        rows = [[("💰 تغییر موجودی", "+f:credit:" + ref, GO), ("💬 پیام", "+f:say:" + ref, GO)]]
        if mine:
            rows.append([("📦 سرویس‌ها", "s:" + ref, GO), ("🧾 سفارش‌ها", "S:" + ref, GO)])
        else:
            rows.append([("🧾 سفارش‌ها", "S:" + ref, GO)])
        rows.append([("⚙️ دسترسی‌ها، اعتبار و پرداختی‌ها", "ul:" + ref)])
        rows.append([("💼 همکاری در فروش", "ga:" + ref, GO)] + ([("🔄 تست دوباره", "to:" + ref, GO)] if m["trial"] else []))
        rows.append([("❌ مسدود کردن", "B:" + ref, STOP)])
    return sheet(f"👤 <b>{esc(m['fullName'])}</b>", box(*who, head="مشخصات کاربر"), box(*trade, head="خرید و موجودی"),
                 box(esc(m["internal_note"][:300]), head="📋 یادداشت") if m["internal_note"] else ""), rows + [[("🔙 کاربران", "u:0")]]


def judge(c, admin, origin, ref, to, seen):
    management.judge(c, admin, person(c, ref)["id"], to, seen)
    return member(c, admin, origin, ref)


def block(c, admin, origin, ref):
    m = person(c, ref)
    return (sheet("❌ <b>مسدود کردن کاربر</b>", box(f"👤 {esc(m['fullName'])}"),
                  "از سایت خارج می‌شود و اتصال ربات او قطع می‌شود. سرویس‌هایش روی پنل روشن می‌مانند.", "مسدود شود؟"),
            [[("❌ بله، مسدود کن", f"J:{ref}:rejected:approved", STOP)], [("🔙 بازگشت", "m:" + ref)]])


def member_orders(c, admin, origin, ref):
    m = person(c, ref)
    rows = list(c.execute("SELECT * FROM sale WHERE uid=? AND state<>'expired' ORDER BY created DESC LIMIT 15", (m["id"],)))
    return sheet(f"🧾 <b>سفارش‌های {esc(m['fullName'])}</b>", "" if rows else box("سفارشی ندارد.")), [
        order_button(c, r) for r in rows] + [[("🔙 بازگشت", "m:" + ref)]]


def credit(c, admin, origin, ref, delta, nonce):
    m = person(c, ref)
    shop.adjust(c, admin, shop.Credit(uid=m["id"], delta=int(delta), reason="تغییر موجودی توسط مدیر", idem="telegram/" + nonce))
    text, rows = member(c, admin, origin, ref)
    return sheet("✅ موجودی تغییر کرد.", text), rows


# ---- services

def member_services(c, admin, origin, ref):
    m = person(c, ref)
    return f"📦 <b>سرویس‌های {esc(m['fullName'])}</b>", [
        [(f"{state(s)[0]} {s['label'] or s['title']}", "v:" + short(s["id"]))] for s in own(c, m["id"])[:40]] + [
        [("🔙 بازگشت", "m:" + ref)]]


def service(c, admin, origin, ref):
    s = rows_of(c, "service", ref, "archived=0")
    mark, label = state(s)
    unit = s["bytes_per_gb"]
    lines = [f"👤 مشتری: <b>{name(c, s['uid'])}</b>", f"{mark} وضعیت: <b>{label}</b>"]
    if unit == 1:
        lines.append(f"👥 ظرفیت: <b>{s['capacity']} کاربر</b>" if s["capacity"] else "👥 ظرفیت: <b>نامحدود</b>")
    else:
        lines.append(f"📊 مصرف: <b>{size(s['used'], unit)}</b> از " + (size(s["capacity"], unit) if s["capacity"] else "نامحدود"))
    lines.append(f"📅 پایان: <b>{jalali(s['ends'])}</b>" if s["ends"] else "📅 اعتبار: <b>بدون محدودیت زمان</b>")
    rows = []
    # Zero means "no limit"; adding to it would put one on.
    if s["ends"]:
        rows.append([("📅 7 روز بیشتر", f"V:{ref}:d7"), ("📅 30 روز بیشتر", f"V:{ref}:d30")])
    if unit != 1 and s["capacity"]:
        rows.append([("📊 10 گیگ بیشتر", f"V:{ref}:g10"), ("📊 50 گیگ بیشتر", f"V:{ref}:g50")])
    rows.append([("🟢 روشن کردن", f"V:{ref}:on", BUY)] if s["paused"] else [("⏸ تعلیق", f"V:{ref}:off", STOP)])
    return sheet(f"{KINDS[s['kind']][0]} <b>{esc(s['label'] or s['title'])}</b>", box(*lines, head="اطلاعات سرویس")), rows + [
        [("👤 کاربر", "m:" + short(s["uid"])), HOME]]


CHANGES = {"d7": "7 روز به اعتبار اضافه شود؟", "d30": "30 روز به اعتبار اضافه شود؟", "g10": "10 گیگابایت اضافه شود؟",
           "g50": "50 گیگابایت اضافه شود؟", "on": "سرویس روشن شود؟", "off": "سرویس تعلیق و قطع شود؟"}


def change_ask(c, admin, origin, ref, what):
    s = rows_of(c, "service", ref, "archived=0")
    check(what in CHANGES)
    return sheet("⚙️ <b>تغییر سرویس</b>", box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>", f"👤 مشتری: <b>{name(c, s['uid'])}</b>"), CHANGES[what]), [
        [("✅ بله", f"W:{ref}:{what}:{secrets.token_hex(4)}", STOP if what == "off" else BUY)], [("🔙 بازگشت", "v:" + ref)]]


def change(c, admin, origin, ref, what, nonce, later, to):
    s = rows_of(c, "service", ref, "archived=0")
    check(what in CHANGES)
    once(c, nonce)
    d = shop.Manage(paused=bool(s["paused"]) if what[0] in "dg" else what == "off",
                    days=int(what[1:]) if what[0] == "d" else 0, gb=int(what[1:]) if what[0] == "g" else 0)

    def apply():
        # The W-UI panel answers over the network, so this runs after our reply.
        import bots
        from database import conn

        try:
            shop.change(s["id"], d, lambda c: admin)
            head = "✅ <b>انجام شد</b>"
        except HTTPException as error:
            head = oops(str(error.detail))
        with conn() as c:
            row, (text, rows) = bots.get(c, "sales"), service(c, admin, origin, ref)
        bots.deliver(row, to or row["owner_id"], (sheet(head, text), rows))

    later.append(apply)
    return sheet("⏳ <b>در حال اعمال روی پنل…</b>", "نتیجه همین‌جا می‌آید."), [[HOME]]


def expiring(c, admin, origin):
    warn = settings(c).get("warn", 5)
    rows = list(c.execute("""SELECT * FROM service WHERE archived=0 AND paused=0 AND
        ((ends>? AND ends<=?) OR (bytes_per_gb<>1 AND capacity>0 AND used>=capacity*0.9 AND used<capacity AND (ends=0 OR ends>?)))
        ORDER BY CASE WHEN ends=0 THEN 1 ELSE 0 END,ends LIMIT 30""", (now(), now() + warn * 86400, now())))

    def left(s):
        if now() < s["ends"] <= now() + warn * 86400:
            return f"{str((s['ends'] - now() + 86399) // 86400)} روز"
        return f"{str(int(s['used'] / s['capacity'] * 100))}% مصرف"

    return sheet("⏳ <b>سرویس‌های رو به پایان</b>", hint("به صاحبانشان خودکار هشدار داده می‌شود.") if rows else box("✅ سرویسی رو به پایان نیست.")), [
        [(f"{KINDS[s['kind']][0]} {name_of(c, s['uid'])} · {(s['label'] or s['title'])[:18]} · {left(s)}", "v:" + short(s["id"]))]
        for s in rows] + [[HOME]]


# ---- report

def report(c, admin, origin, days):
    days = int(days)
    check(days in (1, 7, 30))
    found = management.report(c, days, now())
    total = lambda part: sum(d["amount"] for d in found[part])
    count, before, paid = sum(d["count"] for d in found["current"]), total("previous"), total("current")
    start = found["current"][0]["day"]
    heading, more = f"📊 <b>گزارش {'امروز' if days == 1 else str(days) + ' روز گذشته'}</b>", []
    lines = [f"💰 فروش: <b>{paid:,} تومان</b>", f"🧾 سفارش: <b>{count}</b>"]
    if before:
        rate = round((paid - before) * 100 / before)
        lines.append(f"📈 نسبت به دورهٔ قبل: {'🟢 ‎+' if rate >= 0 else '🔴 ‎-'}{str(abs(rate))}%")
    lines.append("👤 عضو تازه: <b>" + str(c.execute(
        "SELECT count(*) FROM member WHERE role='user' AND registered>=?", (start,)).fetchone()[0]) + "</b>")
    plans, ways = {}, {}
    for r in c.execute("SELECT snapshot,amount,method FROM sale WHERE state='approved' AND paid>=? AND snapshot NOT LIKE ?",
                       (start, management.TOPUP)):
        title = json.loads(r["snapshot"])["plan"]["title"]
        plans[title] = plans.get(title, 0) + 1
        ways[r["method"]] = ways.get(r["method"], 0) + r["amount"]
    if days == 7 and paid:
        top = max(d["amount"] for d in found["current"])
        more.append(box(*(f"{jalali(d['day'])[5:]} <code>{'▰' * round(d['amount'] / top * 8) or '▱'}</code> {d['amount']:,}"
                          for d in found["current"]), head="📅 روز به روز"))
    if plans:
        more.append(box(*(f"▫️ {esc(t[:40])}: <b>{n}</b>" for t, n in sorted(plans.items(), key=lambda x: -x[1])[:5]), head="💎 پرفروش‌ها"))
    if any(ways.values()):
        more.append(box(*(f"▫️ {METHODS.get(k, k)}: <b>{v:,} تومان</b>" for k, v in sorted(ways.items(), key=lambda x: -x[1]) if v), head="💳 روش پرداخت"))
    return sheet(heading, box(*lines), *more), [[(("✅ " if days == n else "") + label, f"g:{n}", GO)
                               for n, label in ((1, "امروز"), (7, "7 روز"), (30, "30 روز"))], [("⭐ برترین مشتری‌ها", "tt", GO)], [HOME]]


# ---- plans and settings

def resource(c, kind, id):
    row = c.execute("SELECT * FROM resource WHERE kind=? AND id=?", (kind, id)).fetchone()
    if not row:
        return shop.Resource(kind=kind, id=id, title="تنظیمات")
    return shop.Resource(**dict(json.loads(row["body"]), kind=kind, id=id, enabled=bool(row["enabled"])))


def plan_rows(c):
    rows = [dict(json.loads(r["body"]), id=r["id"], on=r["enabled"])
            for r in c.execute("SELECT id,body,enabled FROM resource WHERE kind='plan'")]
    return sorted(rows, key=lambda p: (not p["on"], p.get("position", 0), p["id"]))


def plan_button(p):
    # Many plans share a title and differ in volume.
    about = [p["title"][:24], "" if volume(p) in ("", p["title"]) else volume(p), amount(p.get("price", 0))]
    return [(("🟢 " if p["on"] else "⏸ ") + " · ".join(x for x in about if x), "P:" + short(p["id"]))]


def plans(c, admin, origin):
    rows = plan_rows(c)
    on, off = [p for p in rows if p["on"]], [p for p in rows if not p["on"]]
    return sheet("💎 <b>پلن‌ها</b>", box(f"🟢 در حال فروش: <b>{len(on)}</b>", f"⏸ خاموش: <b>{len(off)}</b>"),
                 "برای تغییر قیمت یا خاموش کردن، پلن را انتخاب کنید." if on else "پلن روشنی نیست."), [
        plan_button(p) for p in on[:60]] + ([[(f"⏸ پلن‌های خاموش · {str(len(off))}", "w", GO)]] if off else []) + [
        [("🎛 ویرایش ترتیب", "po:s:-", GO), ("⚙️ پلن دلخواه", "E:custom", GO)],
        [("📋 دسته‌ها", "kt"), ("🌐 ساخت پلن در سایت", site(origin, "catalog"), GO)], [HOME]]


def plans_off(c, admin, origin):
    return sheet("⏸ <b>پلن‌های خاموش</b>", "برای روشن کردن، پلن را انتخاب کنید.", hint("مشتری این‌ها را نمی‌بیند.")), [
        plan_button(p) for p in plan_rows(c) if not p["on"]][:60] + [[("🔙 پلن‌ها", "p")]]


def plan(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    sold = c.execute("SELECT count(*) FROM sale WHERE state='approved' AND snapshot LIKE ?",
                     (f'%"id": "{p["id"]}"%',)).fetchone()[0]
    lines = ["🟢 وضعیت: <b>در حال فروش</b>" if p["on"] else "⏸ وضعیت: <b>خاموش</b>", f"💰 قیمت: <b>{amount(p.get('price', 0))}</b>"]
    lines += [f"{m}: <b>{t}</b>" for m, t in (("📊 حجم", volume(p)), ("📅 مدت", term(p))) if t] + [f"🧾 فروخته‌شده: <b>{sold}</b>"]
    note = ""
    if p["on"] and p["id"] not in {x["id"] for _, _, items, _ in catalog(c) for x in items}:
        note = "⚠️ نوع این پلن خاموش است و مشتری آن را نمی‌بیند."
    seen = p.get("version", 0)
    return sheet(f"💎 <b>{esc(p['title'])}</b>", box(*lines), note), [
        [("⏸ خاموش کردن", f"T:{ref}:{seen}", STOP) if p["on"] else ("🟢 روشن کردن", f"T:{ref}:{seen}", BUY),
         ("✏️ تغییر قیمت", "+f:price:" + ref, GO)], [("⚙️ همهٔ تنظیمات این پلن", "pq:" + ref)], [("🔙 پلن‌ها", "p")]]


def plan_store(c, admin, ref, seen, **fields):
    d = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    check(str(d.version) == seen, "این پلن در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={k: v(d) for k, v in fields.items()}))


def plan_toggle(c, admin, origin, ref, seen):
    plan_store(c, admin, ref, seen, enabled=lambda d: not d.enabled)
    return plan(c, admin, origin, ref)


def price(c, admin, origin, ref, value, seen):
    plan_store(c, admin, ref, seen, price=lambda d: int(value))
    text, rows = plan(c, admin, origin, ref)
    return sheet("✅ قیمت تغییر کرد.", text), rows


SWITCHES = {"sales": ("فروش", True), "registration": ("ثبت‌نام", True), "auto": ("تحویل خودکار", False), "maintenance": ("حالت تعمیر", False)}


def options(c, admin, origin):
    d, g = resource(c, "settings", "main"), growth.load(c)
    return sheet("⚙️ <b>وضعیت دکمه‌ها و امکانات</b>", "هر امکانی را که لازم ندارید خاموش کنید.",
                 box("✅ روی <b>وضعیت</b> بزنید تا روشن یا خاموش شود", "⚙️ روی <b>نام</b> بزنید تا تنظیماتش باز شود"),
                 hint("در حالت تعمیر، سایت و ربات برای مشتری‌ها بسته می‌شود.")), [[("وضعیت", "l"), ("قابلیت", "l")]] + [
        [onoff(getattr(d, k), f"L:{k}:{d.version}"), (label, f"L:{k}:{d.version}")] for k, (label, _) in SWITCHES.items()
    ] + feature_rows(g, [k for k in GROWTH if k not in MORE], "l") + [[("➕ امکانات بیشتر", "lp")]] + [[("🌐 همهٔ تنظیمات", site(origin, "automation"), GO)], [("🔙 تنظیمات ربات", "tx")]]


def feature_rows(g, keys, page):
    """State on the left, the feature on the right. Turning "nobuy" or "away" on writes to people at once,
    so those are only switched on their own page, where it says to how many."""
    return [[onoff(getattr(g, k), f"FT:{k}:{page}:{g.version}" if k not in ("nobuy", "away") or getattr(g, k) else "E:" + k),
             (GROWTH[k][0], "E:" + k)] for k in keys]


def feature_flip(c, admin, origin, key, page, seen):
    check(key in GROWTH and page in ("l", "cm", "lp"))
    on = getattr(growth.load(c), key)
    check(key not in ("nobuy", "away", "purge") or on, "این یکی را از صفحهٔ خودش روشن کنید.")
    growth.store(c, admin, seen, **{key: not on})
    return {"l": options, "cm": campaigns, "lp": more_options}[page](c, admin, origin)


def more_options(c, admin, origin):
    return sheet("➕ <b>امکانات بیشتر</b>", "روی وضعیت بزنید تا روشن یا خاموش شود؛ روی نام، تا تنظیماتش باز شود."), feature_rows(
        growth.load(c), MORE, "lp") + [[("🔙 بازگشت", "l")]]


CAMPAIGNS = "nobuy", "away", "unpaid", "after", "ended"


def campaigns(c, admin, origin):
    return sheet("🎁 <b>کمپین‌های تخفیف خودکار</b>", "برای تنظیم زمان، تخفیف و متن هر کمپین، روی نامش بزنید.",
                 box(*(f"{GROWTH[k][0]}: <b>{growth.told(c, k)}</b>" for k in CAMPAIGNS), head="📤 فرستاده‌شده تا امروز")), [
        [state, (when(growth.load(c), k), to)] for k, (state, (_, to)) in zip(CAMPAIGNS, feature_rows(growth.load(c), CAMPAIGNS, "cm"))] + [
        [("🔙 مدیریت تخفیف‌ها", "cp")]]


def when(g, key):
    """A campaign with the time it waits, if it does."""
    field, _, unit = GROWTH[key][2][0]
    return GROWTH[key][0] + ("" if unit == "%" else f" ({getattr(g, field)}{unit})")


def firsts(c, admin, origin):
    count, rows = growth.firsts(c, 20)
    return sheet("📋 <b>خریدهای اول با تخفیف</b>", box(f"🛒 تعداد: <b>{count}</b>"), hint("20 خرید آخر آمده است.") if count > 20 else ""), [
        order_button(c, r) for r in rows] + [[("🔙 بازگشت", "E:first")]]


# What is a length, not a time to wait.
LENGTHS = "drip_days", "rescue_days", "first_days"


def times(c, admin, origin):
    """Every waiting time of the bot on one page, whatever feature it belongs to."""
    g = growth.load(c)
    rows = [[(f"{getattr(g, f):,}{unit}", f"+f:grow:{short(f)}", GO), (f"{title} · {label}"[:60], "E:" + key)]
            for key, (title, _, numbers, _) in GROWTH.items() if key not in CAMPAIGNS
            for f, label, unit in numbers if unit in (" روز", " ساعت", " دقیقه") and f not in LENGTHS]
    return sheet("🕓 <b>زمان‌بندی کارهای خودکار</b>", box("✏️ روی <b>زمان</b> بزنید تا عوضش کنید", "⚙️ روی <b>نام</b> بزنید تا بقیهٔ تنظیماتش باز شود"),
                 hint("زمان هر کمپین در صفحهٔ خودش است.")), rows + [[("🎁 کمپین‌های تخفیف خودکار", "cm")], [("🔙 تنظیمات ربات", "tx")]]


def switch(c, admin, origin, field, seen, sure=""):
    check(field in SWITCHES)
    d = resource(c, "settings", "main")
    check(str(d.version) == seen, "تنظیمات در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    if field in ("maintenance", "sales") and not sure and getattr(d, field) != (field == "maintenance"):
        text = ("سایت و ربات برای همهٔ مشتری‌ها بسته شود؟" if field == "maintenance" else "فروش و تمدید برای همه متوقف شود؟")
        return sheet("⚠️ <b>مطمئن هستید؟</b>", text), [[("✅ بله", f"Q:{field}:{seen}", STOP)], [("🔙 بازگشت", "l")]]
    shop.store(c, admin, d.model_copy(update={field: not getattr(d, field)}))
    return options(c, admin, origin)


def switch_sure(c, admin, origin, field, seen):
    return switch(c, admin, origin, field, seen, "yes")


# ---- what brings customers and keeps them

# feature: (title, what it does, [(number field, label, unit)], [(switch, label)])
GROWTH = {
    "referral": ("👥 زیرمجموعه‌گیری", "هر مشتری لینک دعوت خودش را می‌گیرد و از خرید کسانی که با آن ثبت‌نام کنند، در کیف پول پورسانت می‌گیرد. اگر سفارش لغو شود، پورسانتش هم برمی‌گردد.",
                 [("referral_percent", "مقدار پورسانت", "%")], [("referral_once", "فقط از اولین خرید")]),
    "trial": ("🎁 اکانت تست", "هر کاربر این پلن را رایگان می‌گیرد. کمی بعد ربات می‌پرسد وصل شده یا نه، و امتیازش به شما می‌رسد.",
              [("trial_max", "سهم هر نفر", " بار"), ("trial_ask", "پرسش بعد از", " دقیقه"), ("trial_hours", "هشدار زمان، مانده به پایان", " ساعت"), ("trial_mb", "هشدار حجم باقی‌مانده", " مگابایت")],
              [("trial_agents", "بدون سقف برای همکاران"), ("trial_each", "سهم جدا برای هر پلن")]),
    "first": ("🛒 تخفیف خرید اول", "روی اولین خرید پولی هر کاربر خودکار حساب می‌شود. با کد تخفیف جمع نمی‌شود؛ هرکدام بیشتر باشد.",
              [("first_percent", "مقدار تخفیف", "%"), ("first_days", "فقط تا چند روز بعد از عضویت", " روز")], []),
    "cashback": ("💰 کش‌بک شارژ", "با شارژ کیف پول، درصدی از مبلغ هدیه داده می‌شود.",
                 [("cashback_percent", "مقدار کش‌بک", "%"), ("cashback_min", "حداقل شارژ", " تومان")], []),
    "autorenew": ("🔄 تمدید خودکار", "مشتری برای هر کانفیگ روشنش می‌کند تا نزدیک پایان، با همان پلن از کیف پول تمدید شود.", [], []),
    "extra": ("➕ حجم و زمان اضافه", "مشتری به کانفیگ فعال خودش حجم یا روز اضافه می‌کند و از کیف پول می‌پردازد. قیمت صفر یعنی آن گزینه نباشد.",
              [("gb_price", "قیمت هر گیگ", " تومان"), ("day_price", "قیمت هر روز", " تومان")], []),
    "bulk": ("🛒 خرید انبوه", "مشتری چند کانفیگ از یک پلن را یک‌جا و از کیف پول می‌خرد. تخفیف خرید اول و کد تخفیف روی آن نمی‌آید.",
             [("bulk_max", "حداکثر تعداد", " عدد"), ("bulk_percent", "تخفیف خرید انبوه", "%")], []),
    "custom": ("⚙️ پلن دلخواه", "مشتری حجم و مدت را خودش انتخاب می‌کند. نوع، سرور، قوانین و تعداد کاربر از پلن پایه می‌آید. قیمت صفر برای حجم نامحدود یعنی فروخته نشود.",
               [("custom_gb_price", "قیمت هر گیگ", " تومان"), ("custom_day_price", "قیمت هر روز", " تومان"),
                ("custom_endless", "هر روز با حجم نامحدود", " تومان"),
                ("custom_gb_max", "حداکثر حجم", " گیگ"), ("custom_days_max", "حداکثر مدت", " روز")], []),
    "transfer": ("📤 انتقال کانفیگ", "مشتری کانفیگ خودش را به کاربر دیگری می‌دهد. لینک اتصال عوض نمی‌شود، پس فرستنده هم آن را دارد؛ به هر دو گفته می‌شود.", [], []),
    "shift": ("💰 انتقال موجودی", "مشتری از کیف پول خودش به کیف پول کاربر دیگری پول می‌فرستد. برگشت‌پذیر نیست و به گیرنده خبر داده می‌شود.",
              [("shift_min", "حداقل انتقال", " تومان")], []),
    "wheel": ("🎯 گردونهٔ شانس", "مشتری هر چند روز یک بار می‌چرخاند و با شانسی که شما تعیین می‌کنید، اعتبار کیف پول می‌برد.",
              [("wheel_days", "فاصلهٔ هر نوبت", " روز"), ("wheel_chance", "شانس بردن", "%"), ("wheel_min", "کمترین جایزه", " تومان"),
               ("wheel_max", "بیشترین جایزه", " تومان")], [("wheel_buyers", "فقط برای خریداران"), ("wheel_dice", "با تاس تلگرام")]),
    "rotate": ("🔑 تعویض لینک", "مشتری لینک اتصال کانفیگ خودش را عوض می‌کند تا هر کس لینک قبلی را دارد قطع شود. فقط برای سرویس‌هایی که روی پنل W-UI ساخته شده‌اند.", [], []),
    "claim": ("➕ افزودن کانفیگ با لینک", "مشتری لینک سابسکریپشنی را که جای دیگری از پنل شما گرفته می‌فرستد و سرویس به حسابش می‌آید. سرویسی که صاحب دارد، دوباره داده نمی‌شود.", [], []),
    "halt": ("🔄 مکث سرویس توسط مشتری", "مشتری سرویس خودش را موقتاً خاموش و روشن می‌کند. زمان سرویس در این مدت می‌گذرد.", [], []),
    "rescue": ("🚀 کمک اضطراری", "وقتی سرویس تمام شد، مشتری فقط یک بار کمی زمان و حجم رایگان می‌گیرد تا فرصت تمدید داشته باشد.",
               [("rescue_days", "زمان", " روز"), ("rescue_gb", "حجم", " گیگ")], []),
    "stars": ("⭐ استارز تلگرام", "پرداخت داخل خود تلگرام با استارز. استارزها در حساب ربات شما جمع می‌شود.", [("star_price", "ارزش هر استارز", " تومان"), ("star_cashback", "کش‌بک شارژ", "%"), ("star_cashback_min", "حداقل شارژ برای کش‌بک", " تومان")],
              [("star_buy", "برای خرید"), ("star_fill", "برای شارژ کیف پول")]),
    "trust": ("✅ تأیید خودکار رسید", "اگر رسید کارتِ مشتریِ سابقه‌دار را تا این مدت کسی بررسی نکرد، خودکار تأیید می‌شود؛ هر نفر روزی یک بار. ⚠️ واریز را بعداً خودتان ببینید.",
              [("trust_minutes", "بعد از چند دقیقه", " دقیقه"), ("trust_max", "حداکثر مبلغ", " تومان"), ("trust_hours", "فقط سفارش‌های تازه‌تر از", " ساعت")], []),
    "sweep": ("📦 جمع کردن تمام‌شده‌ها", "کانفیگی که این چند روز از پایانش گذشته، از فهرست مشتری برداشته می‌شود. روی پنل چیزی حذف نمی‌شود.", [("sweep_days", "چند روز بعد از پایان", " روز")], []),
    "drip": ("🎁 اکانت خودکار کانال", "هر چند ساعت یک اکانت ساخته و لینکش در کانال گذاشته می‌شود.",
             [("drip_hours", "هر چند ساعت", " ساعت"), ("drip_gb", "حجم", " گیگ"), ("drip_days", "مدت", " روز")], []),
    "agents": ("💼 همکاری در فروش", "مشتری از ربات درخواست همکاری می‌دهد و شما درصد تخفیف همیشگی او را تعیین می‌کنید. خاموش کردن، فقط درخواست تازه را می‌بندد.",
               [("agent_percent", "تخفیفی که نوشته می‌شود", "%")], []),
    "join": ("📣 عضویت اجباری", "تا مشتری عضو کانال نشود، ربات جز پشتیبانی و رسید چیزی نشان نمی‌دهد. ربات فروش باید مدیر کانال باشد.", [], []),
    "nobuy": ("💤 کاربران بدون خرید", "به هر کسی که این چند روز بعد از ثبت‌نام خرید نکرده، یک بار پیام و تخفیف می‌دهد.",
              [("nobuy_days", "چند روز بعد از عضویت", " روز"), ("nobuy_percent", "تخفیف", "%"), ("nobuy_valid", "مهلت تخفیف", " ساعت")], []),
    "away": ("👋 مشتری قدیمی", "به مشتری سابقی که این چند روز خرید نکرده و دست‌کم یک هفته از پایان سرویسش گذشته، پیام و تخفیف می‌دهد؛ بعد از هر خرید فقط یک بار.",
             [("away_days", "چند روز بعد از آخرین خرید", " روز"), ("away_percent", "تخفیف", "%"), ("away_valid", "مهلت تخفیف", " ساعت")], []),
    "unpaid": ("🧾 فاکتور پرداخت‌نشده", "به کسی که سفارشش را پرداخت نکرده یادآوری می‌کند؛ حداکثر هفته‌ای یک بار.",
               [("unpaid_minutes", "چند دقیقه بعد", " دقیقه"), ("unpaid_percent", "تخفیف", "%"), ("unpaid_valid", "مهلت تخفیف", " ساعت")], []),
    "after": ("⭐ پیگیری بعد از خرید", "چند روز بعد از خرید حال مشتری را می‌پرسد؛ حداکثر ماهی یک بار.",
              [("after_days", "چند روز بعد", " روز"), ("after_percent", "تخفیف", "%"), ("after_valid", "مهلت تخفیف", " ساعت")], []),
    "ended": ("⏳ پایان اکانت تست", "وقتی اکانت تست تمام شد و خریدی نبود، یک بار پیام و تخفیف می‌دهد.",
              [("ended_percent", "تخفیف", "%"), ("ended_valid", "مهلت تخفیف", " ساعت")], []),
}
MORE = {
    "phone": ("👤 تأیید شمارهٔ تلفن", "پیش از هر کاری، مشتری باید شمارهٔ همان تلگرام را با دکمهٔ خود تلگرام بفرستد. هر شماره فقط برای یک حساب است.", [], [("phone_iran", "فقط شمارهٔ ایران")]),
    "invited": ("👥 ثبت‌نام فقط با دعوت", "در سایت فقط کسی ثبت‌نام می‌کند که با لینک یکی از مشتری‌ها آمده باشد.", [], []),
    "gift": ("🎁 هدیهٔ عضویت", "هر کسی که عضو شود و تلگرامش را وصل کند، یک بار این مبلغ را در کیف پول می‌گیرد. فقط برای عضوهای بعد از روشن کردن.",
             [("gift_amount", "مبلغ هدیه", " تومان")], []),
    "mix": ("💰 پرداخت ترکیبی", "اگر موجودی کیف پول کم باشد، مشتری فقط کسری را از راه دیگر می‌پردازد و پلن خودکار خریده می‌شود.", [], []),
    "move": ("🔄 تغییر سرور و پروتکل", "مشتری کانفیگ خودش را روی یکی دیگر از سرورهایی می‌برد که پلن‌های شما از آن فروخته می‌شوند. حجم و زمان عوض نمی‌شود.",
             [("move_minutes", "فاصلهٔ دو تغییر", " دقیقه")], []),
    "dollar": ("💰 قیمت به دلار", "کنار قیمت تومان، معادل دلاری هم نوشته می‌شود. نرخ صفر یعنی نرخ زندهٔ تتر؛ برای آن باید یک رمزارز با نرخ زنده روشن باشد.",
               [("dollar_price", "نرخ دلار", " تومان")], []),
    "lend": ("💳 خرید اعتباری", "کسی که برایش سقف اعتبار نوشته‌اید (از صفحهٔ کاربر)، بدون موجودی هم می‌خرد و بدهکار می‌شود. شارژ کیف پول اول بدهی را صاف می‌کند. "
             "«درصد خودکار» به همکاری که سقف جدا ندارد، به همین نسبت از خرید 30 روزش اعتبار می‌دهد.",
             [("lend_days", "مهلت پرداخت", " روز"), ("lend_warn", "یادآوری پیش از پایان", " ساعت"), ("lend_share", "درصد خودکار", "%")],
             [("lend_stop", "خاموش شدن سرویس‌ها بعد از مهلت")]),
    "card_buyers": ("💳 کارت فقط برای خریداران", "شماره کارت فقط به کسی نشان داده می‌شود که قبلاً یک پرداخت تأییدشده داشته باشد؛ پس باید راه پرداخت دیگری هم باز باشد. مبلغ اضافه، چند تومانی است که سفارش‌های کارت را از هم جدا می‌کند و همیشه کار می‌کند.",
                    [("card_from", "کمترین مبلغ اضافه", " تومان"), ("card_to", "بیشترین مبلغ اضافه", " تومان")], []),
    "income": ("📊 گزارش درآمد", "هر چند ساعت، فروش و شارژ و عضو تازهٔ همان مدت برایتان نوشته می‌شود.", [("income_hours", "هر چند ساعت", " ساعت")], []),
    "watch": ("🖥 خبر قطع شدن سرور", "هر پنج دقیقه سرورهای پنل بررسی می‌شوند؛ اگر یکی از کار بیفتد یا برگردد، خبرتان می‌کنیم.", [], []),
    "purge": ("⏳ پاک شدن خودکار از پنل", "کانفیگی که این چند روز از پایانش گذشته، برای همیشه از روی پنل پاک می‌شود. ⚠️ برگشت‌پذیر نیست و دیگر تمدید نمی‌شود.",
              [("purge_days", "چند روز بعد از پایان", " روز")], []),
    "fill": ("➕ شارژ کیف پول", "اگر خاموش باشد، مشتری نمی‌تواند کیف پولش را شارژ کند؛ موجودی قبلی و خرید سر جایش است.",
             [("fill_min", "کمترین شارژ", " تومان"), ("fill_max", "بیشترین شارژ", " تومان")], []),
    "stack": ("➕ تمدید تجمعی", "حجم و زمان باقی‌مانده با تمدید جمع می‌شود. اگر خاموش باشد، دوره از همان لحظه از نو شروع می‌شود و باقی‌مانده می‌سوزد؛ پیش از پرداخت به مشتری گفته می‌شود.", [], []),
    "miniapp": ("🌐 مینی‌اپ", "دکمه‌های سایت برای مشتری داخل خود تلگرام باز می‌شوند. اگر خاموش باشد، در مرورگر باز می‌شوند و مشتری آنجا وارد حسابش می‌شود.", [], []),
    "renewal": ("🔄 تمدید سرویس", "اگر خاموش باشد، نه مشتری و نه تمدید خودکار سرویسی را تمدید نمی‌کند.", [], []),
    "rename": ("✏️ تغییر نام سرویس", "مشتری برای سرویس خودش نام دلخواه می‌گذارد.", [], []),
    "left": ("📦 نمایش موجودی پلن", "برای پلنی که ظرفیت فروش دارد، تعداد باقی‌مانده پیش از خرید نوشته می‌شود.", [], []),
    "discard": ("📦 حذف کانفیگ توسط مشتری", "مشتری کانفیگ فعال خودش را هم می‌تواند حذف کند. ⚠️ از روی پنل هم پاک می‌شود و پولی برنمی‌گردد.", [], []),
    "hand": ("🔗 لینک همراه خبر آماده شدن", "به محض آماده شدن سرویس، لینک اتصال در پیام جدا فرستاده می‌شود و مشتری لازم نیست دنبالش بگردد.", [], [("hand_link", "لینک"), ("hand_all", "همهٔ لینک‌های سرویس"), ("hand_qr", "عکس QR")]),
    "single": ("🛒 خرید تکی", "اگر خاموش باشد، کانفیگ پولی فقط چندتایی و از «خرید انبوه» ربات فروخته می‌شود؛ خرید از سایت هم بسته می‌شود. تمدید، تست و نمایندگی سر جایشان هستند.", [], []),
    "health": ("🖥 گزارش وضعیت سرورها", "هر چند ساعت، وضعیت همهٔ سرورهای پنل در یک پیام برایتان نوشته می‌شود.", [("health_hours", "هر چند ساعت", " ساعت")], []),
    "over": ("⌛ خبر پایان سرویس‌ها", "سرویس‌هایی که زمان یا حجمشان تمام می‌شود، در یک پیام برایتان نوشته می‌شوند.", [], []),
}
GROWTH.update(MORE)
PANELS = {"referral", "first"}
BASE = {"trial": ("trial_plan", "پلن تست"), "custom": ("custom_plan", "پلن پایه"), "drip": ("drip_plan", "پلن اکانت")}
# The page a feature belongs to, when it is not only on the list of them all.
BACK = {"stars": "gw", "trust": "gw", "card_buyers": "gw", "fill": "fi", "cashback": "fi", "lend": "fi", "dollar": "fi", "mix": "fi",
        "first": "cp", "referral": "tx", "drip": "tx", "rescue": "tx", "join": "tx"}
# The words each campaign sends; see words.py.
SAYS = {"nobuy": "nobuy", "away": "away", "unpaid": "unpaid", "after": "after", "ended": "tested", "drip": "drip"}


def feature(c, admin, origin, key):
    check(key in GROWTH)
    g, (title, about, numbers, more) = growth.load(c), GROWTH[key]
    on = getattr(g, key)
    more = more + [("panels", "پنل نمایندگی هم")] * (key in PANELS)
    lines, note = ["🟢 وضعیت: <b>روشن</b>" if on else "⏸ وضعیت: <b>خاموش</b>"], ""
    lines += [f"▫️ {label}: <b>{getattr(g, f):,}{unit}</b>" for f, label, unit in numbers]
    rows = [[(f"✏️ {label}", f"+f:grow:{short(f)}", GO)] for f, label, _ in numbers]
    rows += [[(f"{'🟢' if getattr(g, f) else '⏸'} {label}", f"F:{key}:{f}:{g.version}")] for f, label in more]
    if key in BASE:
        field, label = BASE[key]
        p = next((p for p in plan_rows(c) if p["id"] == getattr(g, field)), None)
        lines.append(f"▫️ {label}: <b>{esc(p['title']) if p else 'انتخاب نشده'}</b>")
        rows.append([(f"💎 انتخاب {label}", "M:" + key, GO)])
    if key == "trial":
        lines.append(f"▫️ پلن‌های تست بیشتر: <b>{len(g.trial_more) or 'ندارد'}</b>")
        rows.append([("🎁 پلن‌های تست بیشتر", "tm")])
        note = hint("هشدار صفر یعنی مثل بقیهٔ سرویس‌ها.")
    if key == "trust":
        note = hint("صفر برای «سفارش‌های تازه‌تر از» یعنی بدون محدودیت.")
    if key == "wheel":
        lines.append("🎯 جایزهٔ تاس: <b>" + "، ".join(f"{x:,}" if x else "پوچ" for x in g.wheel_faces) + "</b>")
        rows.append([("🎯 جایزهٔ هر عدد تاس", "+f:faces")])
        note = hint("با تاس، شانس و کمترین و بیشترین جایزه به کار نمی‌آید.") if g.wheel_dice else ""
    if key == "extra":
        for tag, field, label, unit in (("packs", "gb_packs", "📊 بسته‌های حجم", "گیگابایت"), ("dayp", "day_packs", "📅 بسته‌های زمان", "روز")):
            packs = getattr(g, field)
            lines += [f"{label}: <b>" + ("، ".join(f"{n} {unit} {p:,}" for n, p in packs) if packs else "ندارد") + "</b>"]
            rows.append([(label, "+f:" + tag)])
    if key == "join":
        places = growth.channels(g)
        lines += [f"📣 <b>{esc(x)}</b>" for x in places] or ["▫️ کانال: <b>ثبت نشده</b>"]
        rows += [[(f"🗑 حذف {x}", "jx:" + short(x), STOP)] for x in places]
        if len(places) < 5:
            rows.append([("➕ افزودن کانال", "+f:channel", GO)])
    if key == "purge" and not on:
        note = "⚠️ با روشن کردن، از همین حالا کانفیگ‌های قدیمی‌تر از این مدت پاک می‌شوند."
    if key == "drip":
        own = g.drip_channel or g.channel
        lines.append(f"📣 کانال: <b>{esc(own) or 'ثبت نشده'}</b>")
        rows.append([("📣 کانال جدا برای این کار", "+f:dripch")])
        note = hint("صفر یعنی همان حجم و مدت خود پلن. حجم و مدت دلخواه فقط برای پلنی است که به پنل وصل باشد. اگر پلنی انتخاب نکنید، پلن تست ساخته می‌شود.")
    if key in CAMPAIGNS:
        lines.append(f"📤 فرستاده‌شده: <b>{growth.told(c, key)}</b>")
    if key == "first":
        used = growth.firsts(c, 0)[0]
        lines.append(f"🛒 استفاده‌شده: <b>{used}</b> سفارش")
        rows += [[("📋 لیست خریدهای اول با تخفیف", "fu", GO)]] if used else []
    if key in SAYS:
        rows.append([("✏️ متن پیام", "wv:" + SAYS[key])])
    if key == "away" and not on:
        note = f"⚠️ با روشن کردن، همین حالا برای <b>{len(growth.lapsed(c, g))}</b> مشتری فرستاده می‌شود."
    if key == "nobuy" and not on:
        note = f"⚠️ با روشن کردن، همین حالا برای <b>{len(growth.quiet(c, g))}</b> کاربر فرستاده می‌شود."
    rows.insert(0, [("⏸ خاموش کردن", f"F:{key}:{key}:{g.version}", STOP) if on else ("🟢 روشن کردن", f"F:{key}:{key}:{g.version}", BUY)])
    said = box(esc(words.written(c, SAYS[key])), head="متن پیام") if key in SAYS else ""
    return sheet(f"<b>{title}</b>", about, box(*lines, head="تنظیم فعلی"), said, note), rows + [[("🔙 بازگشت", BACK.get(key) or ("cm" if key in CAMPAIGNS else "lp" if key in MORE else "l"))]]


def feature_switch(c, admin, origin, key, field, seen):
    check(key in GROWTH and field in (key, "panels", *(f for f, _ in GROWTH[key][3])))
    growth.store(c, admin, seen, **{field: not getattr(growth.load(c), field)})
    return feature(c, admin, origin, key)


def base_plans(c, admin, origin, key):
    check(key in BASE)
    rows = [p for p in plan_rows(c) if p["category"] == "config"]
    check(rows, "هنوز پلن کانفیگی نساخته‌اید.")
    # Off first: a plan made only for this is not on sale.
    rows.sort(key=lambda p: bool(p["on"]))
    seen = growth.load(c).version
    return (sheet(f"💎 <b>{BASE[key][1]}</b>", "یک پلن انتخاب کنید.", hint("اگر نمی‌خواهید خودش فروخته شود، خاموش بودنش اشکالی ندارد.")),
            [[(plan_button(p)[0][0], f"O:{key}:{short(p['id'])}:{seen}")] for p in rows[:40]] + [[("🔙 بازگشت", "E:" + key)]])


def base_choose(c, admin, origin, key, ref, seen):
    check(key in BASE)
    growth.store(c, admin, seen, **{BASE[key][0]: pick([p for p in plan_rows(c) if p["category"] == "config"], ref)["id"]})
    return feature(c, admin, origin, key)


def grown(field):
    """(feature, label) of a number, from its short name."""
    return next(((k, f, label) for k, v in GROWTH.items() for f, label, _ in v[2] if short(f) == field), None)


# ---- messages to everyone

CROWDS = {"all": ("همهٔ کاربران", ""),
          "panel": ("دارندگان پنل", " AND EXISTS (SELECT 1 FROM service WHERE uid=member.id AND archived=0 AND kind='panel')"),
          "config": ("دارندگان کانفیگ", " AND EXISTS (SELECT 1 FROM service WHERE uid=member.id AND archived=0 AND kind='config')"),
          "agent": ("همکاران فروش", " AND agent>0")}


def crowd(c, to):
    check(to in CROWDS)
    return [r["id"] for r in c.execute("SELECT id FROM member WHERE role='user' AND status='approved'" + CROWDS[to][1])]


def broadcast(c, admin, origin):
    last = club.casting(c)
    lines, rows = "", []
    if last:
        nonce, sent, waits = last
        lines = box(f"📤 رسیده: <b>{sent}</b>", f"⏳ در صف: <b>{waits}</b>", head="آخرین پیام همگانی")
        rows = [[("❌ لغو باقی‌ماندهٔ ارسال", "cx:" + nonce, STOP)]] if waits else []
    return sheet("📣 <b>بخش پیام‌ها</b>", "به چه کسانی پیام می‌دهید؟", lines,
                 hint("متن، عکس، ویدیو یا فایل بفرستید، یا پیامی را فروارد کنید. متن در اطلاعیه‌های سایت هم می‌نشیند.")), [
        [(f"{label} · {len(crowd(c, k))}", "+f:" + k, GO)] for k, (label, _) in CROWDS.items()] + rows + [
        [("📌 برداشتن سنجاق از همهٔ گفتگوها", "up")], [("📤 ساخت پست کانال", "cl")], [HOME]]


def broadcast_send(c, admin, origin, to, nonce, told, pin=False):
    people = crowd(c, to)
    text = told.partition(CUT)[2].strip()
    check(text, "متن پیام پیدا نشد؛ دوباره بنویسید.")
    return cast(c, admin, to, people, nonce, text=text, pin=pin)


def cast(c, admin, to, people, nonce, **what):
    check(re.fullmatch("[0-9a-f]{8}", nonce))
    once(c, nonce)
    club.cast(c, people, nonce, **what)
    shop.audit(c, admin, "broadcast", to)
    return sheet("✅ <b>پیام در صف ارسال قرار گرفت</b>", box(f"👥 گیرنده: <b>{len(people)}</b> کاربر"),
                 hint("تا وقتی همه نگرفته‌اند، می‌توانید باقی‌مانده را لغو کنید.")), [
        [("⏳ وضعیت ارسال", "a", GO)], [("❌ لغو باقی‌ماندهٔ ارسال", "cx:" + nonce, STOP)], [HOME]]


def cast_ask(c, to, event):
    """Something other than plain words, shown by its kind; it goes out exactly as it was sent here."""
    check(event.get("id"), "این پیام خوانده نشد؛ دوباره بفرستید.")
    kind = "پیام فرواردشده" if event.get("forwarded") else "عکس" if event.get("photo") else "ویدیو، فایل یا پیام بلند"
    nonce, id = secrets.token_hex(4), event["id"]
    said = (event.get("said") or "").strip()
    rows = [[("✅ بفرست", f"cc:{to}:{id}:c-:{nonce}", BUY), ("📌 بفرست و سنجاق کن", f"cc:{to}:{id}:cp:{nonce}", GO)]]
    if event.get("forwarded"):
        rows.append([("📤 با نام فرستندهٔ اصلی", f"cc:{to}:{id}:f-:{nonce}", GO)])
    return sheet("📣 <b>پیام همگانی</b>", box(f"👥 گیرنده: <b>{CROWDS[to][0]}</b> · {len(crowd(c, to))} نفر", f"📤 محتوا: <b>{kind}</b>"),
                 esc(said[:300]) if said else "", "⚠️ تا پایان ارسال، پیام اصلی را از این گفتگو پاک نکنید.\n\nهمین فرستاده شود؟"), rows + [[("❌ انصراف", "h", STOP)]]


def cast_copy(c, admin, origin, to, id, how, nonce):
    import bots

    check(id.isdecimal() and re.fullmatch("[cf][-p]", how))
    return cast(c, admin, to, crowd(c, to), nonce, copy=(bots.sales(c)[2], int(id), how[0] == "f"), pin=how[1] == "p")


def cast_stop(c, admin, origin, nonce):
    check(re.fullmatch("[0-9a-f]{8}", nonce))
    n = club.uncast(c, admin, nonce)
    text, rows = broadcast(c, admin, origin)
    return sheet(f"✅ ارسال به {n} نفر لغو شد." if n else "✅ چیزی در صف نمانده بود.", text), rows


def unpin_ask(c, admin, origin):
    return sheet("📌 <b>برداشتن سنجاق</b>", "همهٔ پیام‌هایی که ربات در گفتگوی مشتری‌ها سنجاق کرده برداشته شود؟"), [
        [("✅ بله، بردار", "uy:" + secrets.token_hex(4), BUY)], [("❌ انصراف", "a", STOP)]]


def unpin_all(c, admin, origin, nonce):
    once(c, nonce)
    people = crowd(c, "all")
    for uid in people:
        shop.push(c, uid, shop.key(), unpin=True)
    return sheet("✅ <b>برداشتن سنجاق‌ها شروع شد</b>", box(f"👥 گفتگو: <b>{len(people)}</b>")), [[HOME]]


# ---- backup

def backup(c, admin, origin):
    last = c.execute("SELECT state,result,due FROM jobs WHERE kind='backup' AND state='done' ORDER BY due DESC LIMIT 1").fetchone()
    waiting = c.execute("SELECT 1 FROM jobs WHERE kind='backup' AND (state='running' OR (state='ready' AND due<=?)) LIMIT 1", (now(),)).fetchone()
    return sheet("📥 <b>پشتیبان‌گیری</b>", box("⏳ یک نسخه در حال ساخت است." if waiting else f"✅ آخرین نسخه: <b>{ago(last['due'])}</b>" if last else
                                                 "هنوز نسخهٔ موفقی ثبت نشده است."),
                 hint("نسخهٔ تازه روی سرور ساخته می‌شود. دانلود و بازگردانی فقط در سایت و با رمز است.")), [
        [("💾 همین حالا بساز", "N", BUY)], [("🌐 نسخه‌ها در سایت", site(origin, "backup"), GO)], [HOME]]


def backup_now(c, admin, origin):
    management.request_backup(c, admin)
    return sheet("✅ <b>ساخت نسخهٔ پشتیبان شروع شد</b>", "چند لحظه بعد وضعیت را ببینید."), [[("🔄 وضعیت", "b", GO), HOME]]


# ---- questions answered by typing

ASK = {
    "credit": ("💰 <b>تغییر موجودی</b>\n\nمبلغ را به تومان بنویسید.\n\n<i>برای کم کردن، اول آن منفی بگذارید؛ مثلاً ‎-50000</i>", "مبلغ به تومان"),
    "say": ("💬 <b>پیام به کاربر</b>\n\nپیام خود را بنویسید؛ در ربات و سایت به او می‌رسد.", "متن پیام"),
    "reject": ("❌ <b>رد پرداخت</b>\n\nعلت را بنویسید؛ همین متن برای مشتری فرستاده می‌شود.", "علت"),
    "deliver": ("🔑 <b>تحویل سفارش</b>\n\nلینک یا مشخصات اتصال را بفرستید؛ همین برای مشتری ثبت می‌شود.", "لینک یا مشخصات"),
    "price": ("✏️ <b>تغییر قیمت</b>\n\nقیمت تازه را به تومان بنویسید.", "قیمت به تومان"),
    "find": ("🔎 <b>جستجوی کانفیگ کاربر</b>\n\nنام کانفیگ، لینک کانفیگ، یا نام، نام کاربری، شماره و شناسهٔ مشتری را بنویسید.", "نام کانفیگ، لینک یا نام مشتری"),
    "grow": ("✏️ <b>مقدار تازه</b>\n\nفقط عدد بنویسید.", "عدد"),
    "dripch": ("📣 <b>کانال اکانت خودکار</b>\n\nاول ربات فروش را مدیر کانال کنید، بعد آیدی کانال عمومی را بنویسید؛ مثلاً ‎@mychannel\n\n<i>برای برگشت به کانال اول فروشگاه، فقط - بنویسید.</i>", "@channel"),
    "channel": ("📣 <b>ثبت کانال فروشگاه</b>\n\nاول ربات فروش را مدیر کانال کنید، بعد آیدی کانال عمومی را بنویسید؛ مثلاً ‎@mychannel", "@channel"),
    **{k: (f"📣 <b>پیام همگانی</b>\n\nپیام برای <b>{label}</b> را بنویسید؛ یا عکس، ویدیو و فایل بفرستید، یا پیامی را فروارد کنید.\n\n<i>اگر چیزی غیر از متن می‌فرستید، آن را در پاسخ (Reply) به همین پیام بفرستید.</i>", "متن پیام") for k, (label, _) in CROWDS.items()},
}


def parts():
    """The other modules of the owner's menu; each has ROUTES, LATER and ASK like this one."""
    import bossbot
    import deskbot
    import gatebot
    import nodebot
    import officebot
    import storebot
    import waybot

    return deskbot, officebot, storebot, bossbot, gatebot, waybot, nodebot


def asker(kind):
    """The module that asks this question and takes its answer; None when it is this one."""
    return next((x for x in parts() if kind in x.ASK), None)


def ask(c, admin, origin, kind, ref=""):
    at = asker(kind)
    found = at.ASK[kind] if at else ASK.get(kind)
    check(found)
    text, placeholder = found
    title, text = text.split("\n\n", 1)
    if kind in (*CROWDS, "post"):
        # A forwarded message cannot be a reply, so what was asked last is remembered.
        c.execute("DELETE FROM updates WHERE id LIKE 'owner/asks/%'")
        c.execute("INSERT INTO updates VALUES(?,?)", ("owner/asks/" + kind, now()))
    who = at.about(c, kind, ref) if at else ""
    if kind in ("credit", "say"):
        who = f"👤 <b>{esc(person(c, ref)['fullName'])}</b>"
    if kind == "price":
        who = f"💎 <b>{esc(pick(plan_rows(c), ref)['title'])}</b>"
    if kind == "deliver":
        r = rows_of(c, "sale", ref)
        who = f"👤 <b>{name(c, r['uid'])}</b> · {esc(json.loads(r['snapshot'])['plan']['title'])}"
    if kind == "grow":
        found = grown(ref)
        check(found)
        who = f"⚙️ <b>{found[2]}</b>"
    return question(kind + ("_" + ref if ref else ""), title, box(who) if who else "", text), placeholder


def number(text):
    typed = re.sub(r"[\s,٬،]|تومان", "", text).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹−", "0123456789-"))
    check(re.fullmatch(r"[-+]?[0-9]{1,14}", typed), "مبلغ را فقط با عدد و به تومان بنویسید.")
    return int(typed)


def answered(c, admin, origin, kind, ref, text):
    check(text, "متن خالی است.")
    at = asker(kind)
    if at:
        return at.answered(c, admin, origin, kind, ref, text)
    if kind == "find":
        return find(c, admin, origin, text)
    if kind in CROWDS:
        nonce = secrets.token_hex(4)
        return sheet("📣 <b>پیام همگانی</b>", box(f"👥 گیرنده: <b>{CROWDS[kind][0]}</b> · {len(crowd(c, kind))} نفر"), "این پیام فرستاده شود؟") + CUT + esc(text), [
            [("✅ بفرست", f"A:{kind}:{nonce}", BUY), ("📌 بفرست و سنجاق کن", f"A:{kind}:{nonce}:pin", GO)], [("❌ انصراف", "h", STOP)]]
    if kind == "credit":
        m, delta = person(c, ref), number(text)
        check(delta, "مبلغ نمی‌تواند صفر باشد.")
        check(m["balance"] + delta >= 0, "موجودی این کاربر کمتر از این مبلغ است.")
        return sheet("💰 <b>تغییر موجودی</b>", box(f"👤 کاربر: <b>{esc(m['fullName'])}</b>", f"{'➕ افزایش' if delta > 0 else '🔴 کاهش'}: <b>{abs(delta):,} تومان</b>",
                     f"💰 موجودی بعد از تغییر: <b>{m['balance'] + delta:,} تومان</b>"),
                     f"{'به کیف پول اضافه' if delta > 0 else 'از کیف پول کم'} شود؟"), [
            [("✅ بله", f"c:{ref}:{delta}:{secrets.token_hex(8)}", BUY if delta > 0 else STOP)], [("❌ انصراف", "m:" + ref, STOP)]]
    if kind == "say":
        m = person(c, ref)
        notify(c, m["id"], "💬 پیام پشتیبانی\n\n" + text)
        shop.audit(c, admin, "message", m["id"])
        reached = m["peer"] and m["alerts"]
        return (sheet("✅ <b>پیام فرستاده شد</b>", box(f"👤 گیرنده: <b>{esc(m['fullName'])}</b>")) if reached else
                sheet("✅ <b>پیام در سایت ثبت شد</b>", "ربات این کاربر وصل نیست یا اعلانش خاموش است؛ پیام را در اطلاعیه‌های سایت می‌بیند.")), [
            [("👤 کاربر", "m:" + ref), HOME]]
    if kind == "price":
        p, value = pick(plan_rows(c), ref), number(text)
        check(0 <= value <= 10**14, "قیمت معتبر نیست.")
        return sheet("✏️ <b>تغییر قیمت</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>", f"▫️ قیمت فعلی: {amount(p.get('price', 0))}", f"💰 قیمت تازه: <b>{amount(value)}</b>"), "تغییر کند؟"), [
            [("✅ بله", f"y:{ref}:{value}:{p.get('version', 0)}", BUY)], [("❌ انصراف", "P:" + ref, STOP)]]
    if kind == "grow":
        found = grown(ref)
        check(found)
        growth.store(c, admin, growth.load(c).version, **{found[1]: number(text)})
        return feature(c, admin, origin, found[0])
    if kind in ("channel", "dripch"):
        channel = "@" + re.sub(r"^(https?://)?(t\.me/)?@?", "", text).strip("/")
    if kind == "dripch":
        check(text == "-" or growth.watch(c, channel), "ربات فروش مدیر این کانال نیست یا کانال پیدا نشد.")
        growth.store(c, admin, growth.load(c).version, drip_channel="" if text == "-" else channel)
        return feature(c, admin, origin, "drip")
    if kind == "channel":
        g = growth.load(c)
        places = [x for x in growth.channels(g) if x.lower() != channel.lower()] + [channel]
        check(len(places) <= 5, "حداکثر 5 کانال می‌توانید داشته باشید.")
        check(growth.watch(c, channel), "ربات فروش مدیر این کانال نیست یا کانال پیدا نشد.")
        growth.store(c, admin, g.version, channel=places[0], more=places[1:])
        return feature(c, admin, origin, "join")
    if kind == "reject":
        decide(c, admin, ref, action="reject", reason=text)
    elif kind == "deliver":
        decide(c, admin, ref, action="deliver", credential=text)
    return order(c, admin, origin, ref)


ROUTES = {"h": (home, 0), "r": (receipts, 0), "d": (deliveries, 0), "j": (joins, 0), "o": (orders, 1), "i": (order, 1),
          "k": (approve_ask, 1), "K": (approve, 2), "x": (reject_ask, 1), "X": (reject, 2), "t": (retry, 1), "D": (renewed, 1),
          "u": (members, 1), "m": (member, 1), "J": (judge, 3), "B": (block, 1), "S": (member_orders, 1), "c": (credit, 3),
          "s": (member_services, 1), "v": (service, 1), "V": (change_ask, 2), "e": (expiring, 0), "g": (report, 1),
          "p": (plans, 0), "w": (plans_off, 0), "P": (plan, 1), "T": (plan_toggle, 2), "y": (price, 3), "l": (options, 0), "L": (switch, 2),
          "Q": (switch_sure, 2), "a": (broadcast, 0), "cc": (cast_copy, 4), "cx": (cast_stop, 1), "up": (unpin_ask, 0), "uy": (unpin_all, 1), "b": (backup, 0), "N": (backup_now, 0),
          "FT": (feature_flip, 3), "lp": (more_options, 0), "cm": (campaigns, 0), "cr": (times, 0), "fu": (firsts, 0), "E": (feature, 1), "F": (feature_switch, 3), "M": (base_plans, 1), "O": (base_choose, 3)}
COMMANDS = {"/admin": "h", "/receipts": "r", "/members": "u:0", "/orders": "o:0", "/report": "g:7",
            "/plans": "p", "/settings": "tx", "/tickets": "tl"}


def tagged(event):
    """The question of ours this answers."""
    return re.search(r"#([a-z]+)(?:_([0-9a-f]{8}))?$", event.get("told", "").strip())


def takes_anything(c, event):
    """Whether the owner was asked for a message of any kind, to be passed on as it is."""
    asked = c.execute("SELECT id FROM updates WHERE id LIKE 'owner/asks/%' AND at>?", (now() - 1800,)).fetchone()
    if asked and not event.get("told"):
        event["told"] = "#" + asked["id"].rsplit("/", 1)[1]
    tag = tagged(event)
    return bool(tag and tag[1] in (*CROWDS, "post"))


def takes_file(c, event, to=None):
    """Whether the owner, or this helper, was asked for a text file."""
    import bossbot

    tag = tagged(event)
    return bool(tag and tag[1] in bossbot.FILES and (not to or club.may("f:" + tag[1], club.areas(c, to))))


def act(c, admin, event, origin, later, to=None):
    import bots
    import deskbot
    import officebot
    import storebot

    # `to` is the helper who did this; without one it is the owner.
    allowed = lambda action: not to or club.may(action, club.areas(c, to))
    front = lambda c, admin, origin: deskbot.helper_home(c, admin, origin, to) if to else home(c, admin, origin)
    data = event.get("data") or COMMANDS.get(event.get("text", "").strip())
    if data:
        check(allowed(data), "این بخش فقط برای مدیر است.")
        kind, *args = data.split(":")
        if kind == "f" and len(args) in (1, 2):
            return ask(c, admin, origin, *args)
        if kind == "z" and len(args) == 1:
            return photo(c, admin, origin, *args, later, to)
        if kind == "W" and len(args) == 3:
            return change(c, admin, origin, *args, later, to)
        if kind == "A" and (len(args) == 2 or args[2:] == ["pin"]):
            return broadcast_send(c, admin, origin, *args[:2], event.get("told", ""), len(args) == 3)
        if kind == "tf" and len(args) == 1:
            return officebot.picture(c, *args, later, to)
        slow = next((x.LATER[kind] for x in parts() if kind in x.LATER), None)
        if slow and len(args) == slow[1]:
            return slow[0](c, admin, *args, later, to or bots.sales(c)[2])
        view, count = ROUTES.get(kind) or next((x.ROUTES[kind] for x in parts() if kind in x.ROUTES), (home, 0))
        return front(c, admin, origin) if view is home or len(args) != count else view(c, admin, origin, *args)
    text, tag = event["text"].strip(), tagged(event)
    if event.get("photo") or event.get("odd"):
        check(tag and tag[1] in (*CROWDS, *storebot.PICTURES, "post", "reply") and (tag[1] in (*CROWDS, "post") or event.get("photo")), "اینجا فقط متن پذیرفته می‌شود.")
        # What is copied to others is copied from the owner's own chat; a helper sends words only.
        check(allowed("f:" + tag[1]) and (not to or tag[1] not in (*CROWDS, "post")), "این بخش فقط برای مدیر است.")
        if tag[1] in storebot.PICTURES:
            return storebot.pictured(c, admin, origin, tag[1], event["photo"])
        if tag[1] == "reply":
            return deskbot.replied(c, admin, tag[2] or "", text, event["photo"])
        return officebot.post_ask(c, event) if tag[1] == "post" else cast_ask(c, tag[1], event)
    if tag and tag[1] == "post" and not to:
        return officebot.post_ask(c, event)
    if tag and (tag[1] in ASK or asker(tag[1])):
        check(allowed(f"f:{tag[1]}:{tag[2] or ''}"), "این بخش فقط برای مدیر است.")
        return answered(c, admin, origin, tag[1], tag[2] or "", text)
    if text.startswith("/"):
        return front(c, admin, origin)
    check(allowed("f:find"), "این بخش فقط برای مدیر است.")
    return find(c, admin, origin, text)


def by_name(c, admin, origin, text):
    """The services of this name; None when the words are rather about a customer or an order."""
    if re.fullmatch(r"#?[0-9a-f]{8}", text):
        return None
    rows = club.named(c, text)
    query, values = management.find_people(text)
    people = list(c.execute(query + " ORDER BY registered DESC,id LIMIT 10", values)) if rows else []
    if not rows or len(people) == 1 and all(s["uid"] == people[0]["id"] for s in rows):
        return None
    if len(rows) == 1 and not people:
        return service(c, admin, origin, short(rows[0]["id"]))
    return sheet("🔎 <b>نتیجهٔ جستجو</b>", box(f"📋 عبارت: <b>{esc(text[:60])}</b>", f"📦 سرویس: <b>{len(rows)}</b>", f"👤 کاربر: <b>{len(people)}</b>" if people else ""),
                 hint("فقط 20 سرویس اول آمده است؛ نام را کامل‌تر بنویسید.") if len(rows) == 20 else ""), [
        [(f"📦 {(s['label'] or s['title'])[:26]} · {name_of(c, s['uid'])}", "v:" + short(s["id"]), GO)] for s in rows] + [
        member_button(m) for m in people] + [[("🔎 جستجوی دوباره", "+f:find", GO)], [HOME]]


def find(c, admin, origin, text):
    if "://" in text:
        s = club.find_link(c, text)
        check(s, "این لینک در سرویس‌ها پیدا نشد.")
        return service(c, admin, origin, short(s["id"]))
    return by_name(c, admin, origin, text[:80]) or search(c, admin, origin, text[:80])


def owner(c, admin, event, origin, later, to=None):
    """The owner's screen, or None when the answer comes on its own (a photo). `to` is
    the Telegram id of a helper: they see less, and what they do is logged as theirs."""
    c.execute("SAVEPOINT step")
    try:
        out = act(c, admin, event, origin, later, to)
        if to:
            shop.audit(c, admin, "helper", f"{to} {event.get('data') or event.get('told', '')[-40:].strip()}"[:120])
    except HTTPException as error:
        c.execute("ROLLBACK TO SAVEPOINT step")
        later.clear()
        out = oops(str(error.detail)), [[HOME]]
    c.execute("RELEASE SAVEPOINT step")
    if to and out and not isinstance(out[1], str):
        # The site is signed in to as the owner, so it is not for them either.
        ours, mine = lambda action: action.startswith(("app:", origin)), club.areas(c, to)
        rows = [[b for b in row if not ours(b[1]) and (b[1].startswith(("copy:", "https://")) or club.may(b[1], mine))] for row in out[1]]
        rows = [row for row in rows if row]
        out = out[0], rows if any(b[1] == "h" or b[0].startswith("🔙") for row in rows for b in row) else rows + [[HOME]]
    return out
