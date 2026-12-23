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
import shop
from salesbot import (ago, amount, BUY, catalog, esc, GO, jalali, KINDS, own, pick,
                      short, site, size, state, status, STOP, term, volume)
from shop import check, now, notify, settings

HOME = ("🏠 منوی مدیریت", "h")
PAGE = 8
REASONS = ("واریزی دیده نشد.", "مبلغ واریزی با سفارش یکی نیست.", "رسید خوانا نیست؛ رسید روشن‌تری بفرستید.", "این رسید تکراری است.")
MARK = {"approved": ("🟢", "تأییدشده"), "pending": ("🟡", "در انتظار تأیید"), "rejected": ("🔴", "مسدود یا ردشده")}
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
        out.append(("▶️ قبلی", f"{action}:{page - 1}"))
    if (page + 1) * PAGE < total:
        out.append(("◀️ بعدی", f"{action}:{page + 1}"))
    return [out] if out else []


# ---- the front page

WAITING = "state='approved' AND delivery<>'delivered'"


def home(c, admin, origin):
    count = lambda where, *v: c.execute("SELECT count(*) FROM " + where, v).fetchone()[0]
    today = management.report(c, 1, now())["current"][0]
    joins, receipts = count("member WHERE status='pending' AND role='user'"), count("sale WHERE state='pending_review'")
    late = count("sale WHERE " + WAITING)
    s = settings(c)
    lines = ["👑 <b>مدیریت فونیکس وریفای</b>", "",
             f"💰 فروش امروز: <b>{format(today['amount'], ',')} تومان</b> · {str(today['count'])} سفارش",
             f"👤 کاربران: <b>{str(count('''member WHERE role='user' AND status='approved' '''))}</b>",
             "📦 سرویس فعال: <b>" + str(count(
                 "service WHERE archived=0 AND paused=0 AND (ends=0 OR ends>?) AND (capacity=0 OR capacity>used)", now())) + "</b>", "",
             "⏳ <b>منتظر شما</b>" if joins + receipts + late else "✅ کاری منتظر شما نیست."]
    if receipts:
        lines.append(f"🧾 رسید برای بررسی: <b>{receipts}</b>")
    if late:
        lines.append(f"📦 سفارش برای تحویل: <b>{late}</b>")
    if joins:
        lines.append(f"👤 درخواست عضویت: <b>{joins}</b>")
    if s.get("maintenance"):
        lines += ["", "⚠️ سایت در حالت تعمیر است."]
    if not s.get("sales", True):
        lines += ["", "⏸ فروش متوقف است."]
    todo = [(f"{label} · {n}", to, BUY) for label, to, n in (
        ("🧾 رسیدها", "r", receipts), ("📦 تحویل", "d", late), ("👤 عضویت", "j", joins)) if n]
    return "\n".join(lines), ([todo] if todo else []) + [
        [("👥 کاربران", "u:0", GO), ("🧾 سفارش‌ها", "o:0", GO)],
        [("📊 گزارش فروش", "g:7", GO), ("⏳ رو به پایان", "e", GO)],
        [("💎 پلن‌ها", "p"), ("📣 پیام همگانی", "a")],
        [("⚙️ تنظیمات", "l"), ("💾 پشتیبان", "b")],
        [("🔄 به‌روزرسانی", "h"), ("🌐 پنل کامل", site(origin))]]


# ---- orders

def order_button(c, r):
    title = json.loads(r["snapshot"])["plan"]["title"][:20]
    return [(f"{status(r)[0]} {name_of(c, r['uid'])} · {title} · {amount(r['amount'])}", "i:" + short(r["id"]))]


def name_of(c, uid):
    m = c.execute("SELECT fullName,username FROM member WHERE id=?", (uid,)).fetchone()
    return (m["fullName"] or m["username"])[:16] if m else "—"


def receipts(c, admin, origin):
    rows = list(c.execute("SELECT * FROM sale WHERE state='pending_review' ORDER BY created LIMIT 20"))
    return ("🧾 <b>رسیدهای منتظر بررسی</b>\n\nقدیمی‌ترین‌ها اول آمده‌اند." if rows else "✅ رسیدی منتظر بررسی نیست."), [
        order_button(c, r) for r in rows] + [[HOME]]


def deliveries(c, admin, origin):
    rows = list(c.execute(f"SELECT * FROM sale WHERE {WAITING} ORDER BY paid LIMIT 20"))
    return ("📦 <b>سفارش‌های پرداخت‌شده و تحویل‌نشده</b>" if rows else "✅ سفارشی منتظر تحویل نیست."), [
        order_button(c, r) for r in rows] + [[HOME]]


def orders(c, admin, origin, page):
    page = int(page)
    shop.expire(c)
    total = c.execute("SELECT count(*) FROM sale WHERE state<>'expired'").fetchone()[0]
    rows = c.execute("SELECT * FROM sale WHERE state<>'expired' ORDER BY created DESC,id LIMIT ? OFFSET ?", (PAGE, page * PAGE))
    return f"🧾 <b>سفارش‌ها</b> · {total}", [order_button(c, r) for r in rows] + pages("o", page, total) + [[HOME]]


def order(c, admin, origin, ref):
    r = rows_of(c, "sale", ref)
    snap, (mark, label) = json.loads(r["snapshot"]), status(r)
    plan = snap["plan"]
    lines = [f"🧾 <b>سفارش</b> #{ref}", "", f"👤 {name(c, r['uid'])}", f"💎 {esc(plan['title'])}" + (" · تمدید" if r["requested"] else ""),
             f"💰 <b>{amount(r['amount'])}</b> · {METHODS.get(r['method'], r['method'])}", f"{mark} {label}", f"📅 {jalali(r['created'])}"]
    proof = c.execute("SELECT tracking,last4,image IS NOT NULL AS photo FROM proof WHERE sale_id=?", (r["id"],)).fetchone()
    if proof and not proof["tracking"].startswith("telegram/"):
        lines.append(f"📋 پیگیری: <code>{esc(proof['tracking'])}</code>")
    if proof and proof["last4"]:
        lines.append(f"💳 چهار رقم آخر کارت: <code>{esc(proof['last4'])}</code>")
    dest = snap.get("destination") or {}
    if snap.get("units"):
        lines.append(f"🪙 <b>{esc(snap['units'])}</b> {esc(dest['title'])} · {esc(dest['network'])}")
    if r["reason"]:
        lines.append("علت: " + esc(r["reason"]))
    if r["state"] == "pending_review" and r["review_required"]:
        lines += ["", "⚠️ این واریز خودکار پذیرفته نشد؛ با کیف پول خودتان تطبیق دهید." if dest.get("verify") else
                  "⚠️ واریز دیرهنگام بوده یا شرایط پلن تغییر کرده است؛ با حساب خودتان تطبیق دهید."]
    elif r["state"] == "pending_review" and dest.get("verify"):
        lines += ["", "🔄 شبکه در حال بررسی خودکار است و نیازی به کار شما نیست."]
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
        rows.append([("📦 سرویس", "v:" + short(r["service_id"]))])
    return "\n".join(lines), rows + [[("👤 کاربر", "m:" + short(r["uid"])), ("🔙 سفارش‌ها", "o:0")], [HOME]]


def approve_ask(c, admin, origin, ref):
    r = rows_of(c, "sale", ref)
    check(r["state"] == "pending_review", "این رسید دیگر منتظر بررسی نیست.")
    late = ("\n\n⚠️ <b>واریز دیرهنگام بوده، شرایط پلن تغییر کرده یا تراکنش خودکار پذیرفته نشده است.</b> فقط اگر مبلغ را در حساب خود دیده‌اید تأیید کنید."
            if r["review_required"] else "")
    return (f"✅ تأیید پرداخت <b>{amount(r['amount'])}</b> از {name(c, r['uid'])}؟\n\nبا تأیید، سفارش آماده و تحویل می‌شود." + late,
            [[("✅ بله، تأیید کن", f"K:{ref}:{r['review_required']}", BUY)], [("🔙 بازگشت", "i:" + ref)]])


def decide(c, admin, ref, **d):
    shop.settle(c, admin, rows_of(c, "sale", ref)["id"], shop.Decision(**d))


def approve(c, admin, origin, ref, seen):
    decide(c, admin, ref, action="approve", reconciled=seen == "1")
    return order(c, admin, origin, ref)


def reject_ask(c, admin, origin, ref):
    return "❌ <b>رد پرداخت</b>\n\nعلت برای مشتری فرستاده می‌شود.", [
        [(text, f"X:{ref}:{i}", STOP)] for i, text in enumerate(REASONS)] + [
        [("✏️ علت دیگر", "+f:reject:" + ref)], [("🔙 بازگشت", "i:" + ref)]]


def reject(c, admin, origin, ref, index):
    decide(c, admin, ref, action="reject", reason=REASONS[int(index)])
    return order(c, admin, origin, ref)


def retry(c, admin, origin, ref):
    shop.again(c, admin, rows_of(c, "sale", ref)["id"])
    text, rows = order(c, admin, origin, ref)
    return "🔄 دوباره در صف ساخت قرار گرفت.\n\n" + text, rows


def renewed(c, admin, origin, ref):
    decide(c, admin, ref, action="deliver")
    return order(c, admin, origin, ref)


def photo(c, admin, origin, ref, later):
    import bots

    r = rows_of(c, "sale", ref)
    image = c.execute("SELECT image FROM proof WHERE sale_id=?", (r["id"],)).fetchone()
    check(image and image[0], "برای این سفارش عکسی نیست.")
    row, data = bots.get(c, "sales"), bytes(image[0])
    text = f"🧾 #{ref} · {name_of(c, r['uid'])} · {amount(r['amount'])}"
    later.append(lambda: bots.photo(row, row["owner_id"], data, text))


# ---- people

def joins(c, admin, origin):
    rows = list(c.execute("SELECT * FROM member WHERE status='pending' AND role='user' ORDER BY registered LIMIT 20"))
    return ("👤 <b>درخواست‌های عضویت</b>" if rows else "✅ درخواستی منتظر تأیید نیست."), [
        [(f"🟡 {m['fullName'][:24]} · {ago(m['registered'])}", "m:" + short(m["id"]))] for m in rows] + [[HOME]]


def member_button(m):
    return [(f"{MARK[m['status']][0]} {(m['fullName'] or m['username'])[:24]} · {format(m['balance'], ',')}", "m:" + short(m["id"]))]


def members(c, admin, origin, page):
    page = int(page)
    query, values = management.find_people()
    total = c.execute(f"SELECT count(*) FROM ({query}) AS found", values).fetchone()[0]
    rows = c.execute(query + " ORDER BY registered DESC,id LIMIT ? OFFSET ?", values + [PAGE, page * PAGE])
    return (f"👥 <b>کاربران</b> · {total}\n\nبرای جستجو، نام، نام کاربری، شماره یا شناسه را همین‌جا بنویسید.",
            [member_button(m) for m in rows] + pages("u", page, total) + [[HOME]])


def search(c, admin, origin, text):
    named = re.fullmatch(r"#?([0-9a-f]{8})", text)
    if named and any(short(r["id"]) == named[1] for r in c.execute("SELECT id FROM sale")):
        return order(c, admin, origin, named[1])
    query, values = management.find_people(text)
    rows = list(c.execute(query + " ORDER BY registered DESC,id LIMIT 20", values))
    if len(rows) == 1:
        return member(c, admin, origin, short(rows[0]["id"]))
    return f"🔎 <b>{esc(text[:60])}</b>\n\n" + (f"{str(len(rows))} کاربر پیدا شد." if rows else "کاربر یا سفارشی پیدا نشد."), [
        member_button(m) for m in rows] + [[("👥 همهٔ کاربران", "u:0"), HOME]]


def member(c, admin, origin, ref):
    m = person(c, ref)
    mark, label = MARK[m["status"]]
    mine = own(c, m["id"])
    paid = c.execute("SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved' AND snapshot NOT LIKE ?",
                     (m["id"], management.TOPUP)).fetchone()
    lines = [f"👤 <b>{esc(m['fullName'])}</b>", "", f"{mark} {label}", f"نام کاربری: <code>{esc(m['username'])}</code>"]
    lines += [f"{t}: <code>{esc(v)}</code>" for t, v in (("تلفن", m["phone"]), ("تلگرام", m["handle"])) if v]
    lines.append("ربات: " + ("وصل" + ("" if m["alerts"] else "، اعلان خاموش") if m["peer"] else "وصل نیست"))
    lines += [f"📅 عضویت: {jalali(m['registered'])}", "", f"💰 کیف پول: <b>{format(m['balance'], ',')} تومان</b>",
              f"🧾 خرید: <b>{str(paid[0])}</b> سفارش · {format(paid[1], ',')} تومان",
              f"📦 سرویس: <b>{str(sum(state(s)[0] == '🟢' for s in mine))}</b> فعال از {str(len(mine))}"]
    if m["internal_note"]:
        lines += ["", "📋 " + esc(m["internal_note"][:300])]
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
        rows.append([("❌ مسدود کردن", "B:" + ref, STOP)])
    return "\n".join(lines), rows + [[("🔙 کاربران", "u:0"), HOME]]


def judge(c, admin, origin, ref, to, seen):
    management.judge(c, admin, person(c, ref)["id"], to, seen)
    return member(c, admin, origin, ref)


def block(c, admin, origin, ref):
    m = person(c, ref)
    return (f"❌ <b>{esc(m['fullName'])}</b> مسدود شود؟\n\nاز سایت خارج می‌شود و اتصال ربات او قطع می‌شود. سرویس‌هایش روی پنل روشن می‌مانند.",
            [[("❌ بله، مسدود کن", f"J:{ref}:rejected:approved", STOP)], [("🔙 بازگشت", "m:" + ref)]])


def member_orders(c, admin, origin, ref):
    m = person(c, ref)
    rows = list(c.execute("SELECT * FROM sale WHERE uid=? AND state<>'expired' ORDER BY created DESC LIMIT 15", (m["id"],)))
    return f"🧾 <b>سفارش‌های {esc(m['fullName'])}</b>" + ("" if rows else "\n\nسفارشی ندارد."), [
        order_button(c, r) for r in rows] + [[("🔙 بازگشت", "m:" + ref), HOME]]


def credit(c, admin, origin, ref, delta, nonce):
    m = person(c, ref)
    shop.adjust(c, admin, shop.Credit(uid=m["id"], delta=int(delta), reason="تغییر موجودی توسط مدیر", idem="telegram/" + nonce))
    text, rows = member(c, admin, origin, ref)
    return "✅ موجودی تغییر کرد.\n\n" + text, rows


# ---- services

def member_services(c, admin, origin, ref):
    m = person(c, ref)
    return f"📦 <b>سرویس‌های {esc(m['fullName'])}</b>", [
        [(f"{state(s)[0]} {s['label'] or s['title']}", "v:" + short(s["id"]))] for s in own(c, m["id"])[:40]] + [
        [("🔙 بازگشت", "m:" + ref), HOME]]


def service(c, admin, origin, ref):
    s = rows_of(c, "service", ref, "archived=0")
    mark, label = state(s)
    unit = s["bytes_per_gb"]
    lines = [f"{KINDS[s['kind']][0]} <b>{esc(s['label'] or s['title'])}</b>", "", f"👤 {name(c, s['uid'])}", f"{mark} {label}"]
    if unit == 1:
        lines.append(f"👤 سقف: {str(s['capacity'])} کاربر" if s["capacity"] else "👤 کاربر نامحدود")
    else:
        lines.append(f"📊 {size(s['used'], unit)} از " + (size(s["capacity"], unit) if s["capacity"] else "نامحدود"))
    lines.append(f"📅 پایان: {jalali(s['ends'])}" if s["ends"] else "📅 بدون محدودیت زمان")
    rows = []
    # Zero means "no limit"; adding to it would put one on.
    if s["ends"]:
        rows.append([("📅 7 روز بیشتر", f"V:{ref}:d7"), ("📅 30 روز بیشتر", f"V:{ref}:d30")])
    if unit != 1 and s["capacity"]:
        rows.append([("📊 10 گیگ بیشتر", f"V:{ref}:g10"), ("📊 50 گیگ بیشتر", f"V:{ref}:g50")])
    rows.append([("🟢 روشن کردن", f"V:{ref}:on", BUY)] if s["paused"] else [("⏸ تعلیق", f"V:{ref}:off", STOP)])
    return "\n".join(lines), rows + [[("👤 کاربر", "m:" + short(s["uid"])), HOME]]


CHANGES = {"d7": "7 روز به اعتبار اضافه شود؟", "d30": "30 روز به اعتبار اضافه شود؟", "g10": "10 گیگابایت اضافه شود؟",
           "g50": "50 گیگابایت اضافه شود؟", "on": "سرویس روشن شود؟", "off": "سرویس تعلیق و قطع شود؟"}


def change_ask(c, admin, origin, ref, what):
    s = rows_of(c, "service", ref, "archived=0")
    check(what in CHANGES)
    return f"📦 <b>{esc(s['label'] or s['title'])}</b> · {name(c, s['uid'])}\n\n{CHANGES[what]}", [
        [("✅ بله", f"W:{ref}:{what}:{secrets.token_hex(4)}", STOP if what == "off" else BUY)], [("🔙 بازگشت", "v:" + ref)]]


def change(c, admin, origin, ref, what, nonce, later):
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
            head = "✅ انجام شد.\n\n"
        except HTTPException as error:
            head = f"⚠️ {esc(str(error.detail))}\n\n"
        with conn() as c:
            row, (text, rows) = bots.get(c, "sales"), service(c, admin, origin, ref)
        bots.deliver(row, row["owner_id"], (head + text, rows))

    later.append(apply)
    return "⏳ در حال اعمال روی پنل… نتیجه همین‌جا می‌آید.", [[HOME]]


def expiring(c, admin, origin):
    warn = settings(c).get("warn", 5)
    rows = list(c.execute("""SELECT * FROM service WHERE archived=0 AND paused=0 AND
        ((ends>? AND ends<=?) OR (bytes_per_gb<>1 AND capacity>0 AND used>=capacity*0.9 AND used<capacity AND (ends=0 OR ends>?)))
        ORDER BY CASE WHEN ends=0 THEN 1 ELSE 0 END,ends LIMIT 30""", (now(), now() + warn * 86400, now())))

    def left(s):
        if now() < s["ends"] <= now() + warn * 86400:
            return f"{str((s['ends'] - now() + 86399) // 86400)} روز"
        return f"{str(int(s['used'] / s['capacity'] * 100))}% مصرف"

    return ("⏳ <b>سرویس‌های رو به پایان</b>\n\nبه صاحبانشان خودکار هشدار داده می‌شود." if rows else "✅ سرویسی رو به پایان نیست."), [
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
    lines = [f"📊 <b>گزارش {'امروز' if days == 1 else str(days) + ' روز گذشته'}</b>", "",
             f"💰 فروش: <b>{format(paid, ',')} تومان</b>", f"🧾 سفارش: <b>{count}</b>"]
    if before:
        rate = round((paid - before) * 100 / before)
        lines.append(f"نسبت به دورهٔ قبل: {'🟢 ‎+' if rate >= 0 else '🔴 ‎-'}{str(abs(rate))}%")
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
        lines.append("")
        for d in found["current"]:
            lines.append(f"{jalali(d['day'])[5:]} <code>{'▰' * round(d['amount'] / top * 8) or '▱'}</code> {format(d['amount'], ',')}")
    if plans:
        lines += ["", "💎 <b>پرفروش‌ها</b>"] + [f"▫️ {esc(t[:40])} · {n}" for t, n in sorted(plans.items(), key=lambda x: -x[1])[:5]]
    if any(ways.values()):
        lines += ["", "💳 <b>روش پرداخت</b>"] + [
            f"▫️ {METHODS.get(k, k)} · {format(v, ',')}" for k, v in sorted(ways.items(), key=lambda x: -x[1]) if v]
    return "\n".join(lines), [[(("✅ " if days == n else "") + label, f"g:{n}", GO)
                               for n, label in ((1, "امروز"), (7, "7 روز"), (30, "30 روز"))], [HOME]]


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
    return "💎 <b>پلن‌های در حال فروش</b>\n\n" + ("برای تغییر قیمت یا خاموش کردن، پلن را انتخاب کنید." if on else "پلن روشنی نیست."), [
        plan_button(p) for p in on[:60]] + ([[(f"⏸ پلن‌های خاموش · {str(len(off))}", "w")]] if off else []) + [
        [("🌐 ساخت پلن در سایت", site(origin, "catalog"))], [HOME]]


def plans_off(c, admin, origin):
    return "⏸ <b>پلن‌های خاموش</b>\n\nمشتری این‌ها را نمی‌بیند. برای روشن کردن انتخاب کنید.", [
        plan_button(p) for p in plan_rows(c) if not p["on"]][:60] + [[("🔙 پلن‌ها", "p"), HOME]]


def plan(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    sold = c.execute("SELECT count(*) FROM sale WHERE state='approved' AND snapshot LIKE ?",
                     (f'%"id": "{p["id"]}"%',)).fetchone()[0]
    lines = [f"💎 <b>{esc(p['title'])}</b>", "", "🟢 در حال فروش" if p["on"] else "⏸ خاموش",
             f"💰 قیمت: <b>{amount(p.get('price', 0))}</b>"]
    lines += [f"{m} {t}" for m, t in (("📊", volume(p)), ("📅", term(p))) if t] + [f"🧾 فروخته‌شده: <b>{sold}</b>"]
    if p["on"] and p["id"] not in {x["id"] for _, _, items, _ in catalog(c) for x in items}:
        lines += ["", "⚠️ نوع این پلن خاموش است و مشتری آن را نمی‌بیند."]
    seen = p.get("version", 0)
    return "\n".join(lines), [
        [("⏸ خاموش کردن", f"T:{ref}:{seen}", STOP) if p["on"] else ("🟢 روشن کردن", f"T:{ref}:{seen}", BUY),
         ("✏️ تغییر قیمت", "+f:price:" + ref, GO)], [("🔙 پلن‌ها", "p"), HOME]]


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
    return "✅ قیمت تغییر کرد.\n\n" + text, rows


SWITCHES = {"sales": ("فروش", True), "registration": ("ثبت‌نام", True), "auto": ("تحویل خودکار", False), "maintenance": ("حالت تعمیر", False)}


def options(c, admin, origin):
    d = resource(c, "settings", "main")
    lines = ["⚙️ <b>تنظیمات سایت و ربات</b>", ""]
    for k, (label, _) in SWITCHES.items():
        lines.append(f"{'🟢' if getattr(d, k) else '⏸'} {label}: <b>{'روشن' if getattr(d, k) else 'خاموش'}</b>")
    lines += ["", "در حالت تعمیر، سایت و ربات برای مشتری‌ها بسته می‌شود."]
    return "\n".join(lines), [
        [(f"{'خاموش' if getattr(d, k) else 'روشن'} کردن {label}", f"L:{k}:{d.version}",
          STOP if getattr(d, k) != (k == "maintenance") else BUY)] for k, (label, _) in SWITCHES.items()
    ] + [[("🌐 همهٔ تنظیمات", site(origin, "automation")), HOME]]


def switch(c, admin, origin, field, seen, sure=""):
    check(field in SWITCHES)
    d = resource(c, "settings", "main")
    check(str(d.version) == seen, "تنظیمات در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    if field in ("maintenance", "sales") and not sure and getattr(d, field) != (field == "maintenance"):
        text = ("سایت و ربات برای همهٔ مشتری‌ها بسته شود؟" if field == "maintenance" else "فروش و تمدید برای همه متوقف شود؟")
        return "⚠️ " + text, [[("✅ بله", f"Q:{field}:{seen}", STOP)], [("🔙 بازگشت", "l")]]
    shop.store(c, admin, d.model_copy(update={field: not getattr(d, field)}))
    return options(c, admin, origin)


def switch_sure(c, admin, origin, field, seen):
    return switch(c, admin, origin, field, seen, "yes")


# ---- messages to everyone

CROWDS = {"all": ("همهٔ کاربران", ""),
          "panel": ("دارندگان پنل", " AND EXISTS (SELECT 1 FROM service WHERE uid=member.id AND archived=0 AND kind='panel')"),
          "config": ("دارندگان کانفیگ", " AND EXISTS (SELECT 1 FROM service WHERE uid=member.id AND archived=0 AND kind='config')")}


def crowd(c, to):
    check(to in CROWDS)
    return [r["id"] for r in c.execute("SELECT id FROM member WHERE role='user' AND status='approved'" + CROWDS[to][1])]


def broadcast(c, admin, origin):
    return "📣 <b>پیام همگانی</b>\n\nدر اطلاعیه‌های سایت می‌نشیند و به هر کس ربات را وصل کرده، در تلگرام هم می‌رسد. گیرنده‌ها را انتخاب کنید.", [
        [(f"{label} · {str(len(crowd(c, k)))}", "+f:" + k, GO)] for k, (label, _) in CROWDS.items()] + [[HOME]]


def broadcast_send(c, admin, origin, to, nonce, told):
    people = crowd(c, to)
    text = told.partition(CUT)[2].strip()
    check(text, "متن پیام پیدا نشد؛ دوباره بنویسید.")
    once(c, nonce)
    for uid in people:
        notify(c, uid, text)
    shop.audit(c, admin, "broadcast", to)
    return f"✅ پیام برای <b>{str(len(people))}</b> کاربر در صف ارسال قرار گرفت.", [[HOME]]


# ---- backup

def backup(c, admin, origin):
    last = c.execute("SELECT state,result,due FROM jobs WHERE kind='backup' AND state='done' ORDER BY due DESC LIMIT 1").fetchone()
    waiting = c.execute("SELECT 1 FROM jobs WHERE kind='backup' AND (state='running' OR (state='ready' AND due<=?)) LIMIT 1", (now(),)).fetchone()
    return ("💾 <b>پشتیبان‌گیری</b>\n\n" + ("⏳ یک نسخه در حال ساخت است." if waiting else
            "نسخهٔ تازه روی سرور ساخته می‌شود. دانلود و بازگردانی فقط در سایت و با رمز است.")
            + ("" if last or waiting else "\n\nهنوز نسخهٔ موفقی ثبت نشده است.")), [
        [("💾 همین حالا بساز", "N", BUY)], [("🌐 نسخه‌ها در سایت", site(origin, "backup")), HOME]]


def backup_now(c, admin, origin):
    management.request_backup(c, admin)
    return "✅ ساخت نسخهٔ پشتیبان شروع شد.", [[("🔄 وضعیت", "b", GO), HOME]]


# ---- questions answered by typing

ASK = {
    "credit": ("💰 مبلغ را به تومان بنویسید. برای کم کردن، اول آن منفی بگذارید؛ مثلاً ‎-50000", "مبلغ به تومان"),
    "say": ("💬 پیام خود به این کاربر را بنویسید.", "متن پیام"),
    "reject": ("❌ علت رد پرداخت را بنویسید؛ برای مشتری فرستاده می‌شود.", "علت"),
    "deliver": ("🔑 لینک یا مشخصات اتصال را بفرستید؛ همین برای مشتری ثبت می‌شود.", "لینک یا مشخصات"),
    "price": ("✏️ قیمت تازه را به تومان بنویسید.", "قیمت به تومان"),
    **{k: (f"📣 متن پیام برای {label} را بنویسید.", "متن پیام") for k, (label, _) in CROWDS.items()},
}


def ask(c, admin, origin, kind, ref=""):
    check(kind in ASK)
    text, hint = ASK[kind]
    who = ""
    if kind in ("credit", "say"):
        who = f"👤 <b>{esc(person(c, ref)['fullName'])}</b>\n"
    return f"{who}{text}\n\n<code>#{kind}{'_' + ref if ref else ''}</code>", hint


def number(text):
    typed = re.sub(r"[\s,٬،]|تومان", "", text).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹−", "0123456789-"))
    check(re.fullmatch(r"[-+]?[0-9]{1,14}", typed), "مبلغ را فقط با عدد و به تومان بنویسید.")
    return int(typed)


def answered(c, admin, origin, kind, ref, text):
    check(text, "متن خالی است.")
    if kind in CROWDS:
        return f"📣 پیام برای <b>{CROWDS[kind][0]}</b> ({str(len(crowd(c, kind)))} نفر) فرستاده شود؟{CUT}{esc(text)}", [
            [("✅ بفرست", f"A:{kind}:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "h", STOP)]]
    if kind == "credit":
        m, delta = person(c, ref), number(text)
        check(delta, "مبلغ نمی‌تواند صفر باشد.")
        check(m["balance"] + delta >= 0, "موجودی این کاربر کمتر از این مبلغ است.")
        return (f"💰 <b>{format(abs(delta), ',')} تومان</b> {'به کیف پول اضافه' if delta > 0 else 'از کیف پول کم'} شود؟\n\n"
                f"👤 {esc(m['fullName'])}\nموجودی بعد از تغییر: <b>{format(m['balance'] + delta, ',')} تومان</b>"), [
            [("✅ بله", f"c:{ref}:{delta}:{secrets.token_hex(8)}", BUY if delta > 0 else STOP)], [("❌ انصراف", "m:" + ref)]]
    if kind == "say":
        m = person(c, ref)
        notify(c, m["id"], "💬 پیام پشتیبانی: " + text)
        shop.audit(c, admin, "message", m["id"])
        reached = m["peer"] and m["alerts"]
        return "✅ پیام " + ("فرستاده شد." if reached else "در اطلاعیه‌های سایت ثبت شد؛ ربات این کاربر وصل نیست یا اعلانش خاموش است."), [
            [("👤 کاربر", "m:" + ref), HOME]]
    if kind == "price":
        p, value = pick(plan_rows(c), ref), number(text)
        check(0 <= value <= 10**14, "قیمت معتبر نیست.")
        return f"💎 <b>{esc(p['title'])}</b>\n\nقیمت از {amount(p.get('price', 0))} به <b>{amount(value)}</b> تغییر کند؟", [
            [("✅ بله", f"y:{ref}:{value}:{p.get('version', 0)}", BUY)], [("❌ انصراف", "P:" + ref)]]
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
          "Q": (switch_sure, 2), "a": (broadcast, 0), "b": (backup, 0), "N": (backup_now, 0)}
COMMANDS = {"/start": "h", "/admin": "h", "/menu": "h", "/receipts": "r", "/members": "u:0", "/orders": "o:0", "/report": "g:7",
            "/plans": "p", "/settings": "l"}


def act(c, admin, event, origin, later):
    data = event.get("data") or COMMANDS.get(event.get("text", "").strip())
    if data:
        kind, *args = data.split(":")
        if kind == "f" and len(args) in (1, 2):
            return ask(c, admin, origin, *args)
        if kind == "z" and len(args) == 1:
            return photo(c, admin, origin, *args, later)
        if kind == "W" and len(args) == 3:
            return change(c, admin, origin, *args, later)
        if kind == "A" and len(args) == 2:
            return broadcast_send(c, admin, origin, *args, event.get("told", ""))
        view, count = ROUTES.get(kind, (home, 0))
        return view(c, admin, origin, *args) if len(args) == count else home(c, admin, origin)
    if event.get("photo"):
        check(False, "اینجا فقط متن پذیرفته می‌شود.")
    text = event["text"].strip()
    tag = re.search(r"#([a-z]+)(?:_([0-9a-f]{8}))?$", event.get("told", "").strip())
    if tag and tag[1] in ASK:
        return answered(c, admin, origin, tag[1], tag[2] or "", text)
    if text.startswith("/"):
        return home(c, admin, origin)
    return search(c, admin, origin, text[:80])


def owner(c, admin, event, origin, later):
    """The owner's screen, or None when the answer comes on its own (a photo)."""
    c.execute("SAVEPOINT step")
    try:
        out = act(c, admin, event, origin, later)
    except HTTPException as error:
        c.execute("ROLLBACK TO SAVEPOINT step")
        later.clear()
        out = f"⚠️ {esc(str(error.detail))}", [[HOME]]
    c.execute("RELEASE SAVEPOINT step")
    return out
