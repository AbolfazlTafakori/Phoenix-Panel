"""The owner's screens for the shop itself: figures and files, plans and their sections,
ways of paying, lessons, the servers behind the plans, a raffle. See adminbot.py."""
import csv
import io
import json
import re
import secrets
import care
import growth
import gateways
import salesbot
import shop
from adminbot import HOME, once, person, plan_rows, resource
from salesbot import BUY, GO, STOP, amount, box, esc, hint, jalali, onoff, page, pick, short
from shop import check, now

DAY = 86400


# ---- figures, and the same in a file

def figures(c, admin, origin):
    one = lambda query, *v: c.execute("SELECT " + query, v).fetchone()[0]
    paid = lambda since: int(one(f"coalesce(sum(amount),0) FROM sale WHERE state='approved' AND {growth.PAID} AND paid>=?", since))
    at = now()
    rows = [(one("count(*) FROM member WHERE role='user'"), "👥 همهٔ کاربران"),
            (one(f"count(DISTINCT uid) FROM sale WHERE state='approved' AND {growth.PAID}"), "👤 خریداران"),
            (one(f"count(*) FROM member WHERE role='user' AND NOT EXISTS(SELECT 1 FROM sale WHERE uid=member.id AND state='approved' AND {growth.PAID})"), "💤 بدون خرید"),
            (one("count(*) FROM member WHERE role='user' AND status='rejected'"), "⏸ مسدود"),
            (one("count(*) FROM member WHERE role='user' AND trial IS NOT NULL"), "🎁 تست گرفته‌اند"),
            (one("count(*) FROM member WHERE role='user' AND agent>0"), "💼 همکاران"),
            (one(f"count(*) FROM sale WHERE state='approved' AND {growth.PAID}"), "🧾 فروش"),
            (one("count(*) FROM service WHERE archived=0"), "📦 سرویس‌ها"),
            (one("count(*) FROM node WHERE live=1"), "🖥 سرورها"),
            (one("count(*) FROM resource WHERE kind='type' AND enabled=1"), "📋 دسته‌ها"),
            (one("count(*) FROM resource WHERE kind='plan' AND enabled=1"), "💎 پلن‌ها"),
            (amount(paid(at - DAY)) if paid(at - DAY) else "0", "💰 فروش 24 ساعت"), (amount(paid(at - 7 * DAY)) if paid(at - 7 * DAY) else "0", "💰 فروش 7 روز"),
            (amount(paid(at - 30 * DAY)) if paid(at - 30 * DAY) else "0", "💰 فروش 30 روز"), (amount(paid(0)) if paid(0) else "0", "💰 همهٔ فروش")]
    return page("📊 <b>آمار کلی ربات</b>", hint("نمودار و مقایسه در گزارش فروش است.")), [
        [(f"{value:,}" if isinstance(value, int) else value, "st"), (label, "st")] for value, label in rows] + [
        [("📈 گزارش فروش", "g:7", GO), ("⏳ رو به پایان", "e", GO)], [("📥 خروجی سفارش‌ها", "xp:o"), ("📥 خروجی کاربران", "xp:u")], [HOME]]


def export(c, admin, what, later, to):
    import bots

    check(what in ("o", "u"))
    out = io.StringIO()
    file = csv.writer(out)
    if what == "u":
        file.writerow(["شناسه", "نام", "نام کاربری", "تلفن", "تلگرام", "وضعیت", "موجودی", "عضویت"])
        for m in c.execute("SELECT * FROM member WHERE role='user' ORDER BY registered"):
            file.writerow([safe(m[k]) for k in ("id", "fullName", "username", "phone", "handle", "status", "balance")] + [jalali(m["registered"])])
    else:
        file.writerow(["شناسه", "کاربر", "پلن", "مبلغ", "روش", "وضعیت", "تحویل", "تاریخ"])
        for r in c.execute("SELECT sale.*,m.username FROM sale JOIN member m ON m.id=sale.uid ORDER BY sale.created"):
            file.writerow([r["id"], safe(r["username"]), safe(json.loads(r["snapshot"])["plan"]["title"]), r["amount"], r["method"], r["state"], r["delivery"], jalali(r["created"])])
    row = bots.get(c, "sales")
    shop.audit(c, admin, "export", what)
    # The mark in front is how Excel knows the letters.
    data, name = out.getvalue().encode("utf-8-sig"), ("users" if what == "u" else "orders") + ".csv"
    later.append(lambda: bots.document(row, to, name, data, "📥 خروجی کاربران" if what == "u" else "📥 خروجی سفارش‌ها"))


def safe(value):
    """A name that begins like a formula must not run in the owner's Excel."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in "=+-@\t\r" and not re.fullmatch(r"[+-]?\d+", text) else text


# ---- a plan, field by field

FIELDS = {"pname": ("title", "✏️ نام"), "psize": ("days", "📅 مدت و حجم"), "pbody": ("body", "📋 توضیح"),
          "pafter": ("after", "💬 پیام بعد از خرید"), "pcap": ("cap", "📦 ظرفیت فروش"), "pusd": ("usd", "💰 قیمت دلاری")}


def plan_more(c, admin, origin, ref):
    import bots

    p = pick(plan_rows(c), ref)
    seen, name = p.get("version", 0), (bots.get(c, "sales") or {}).get("username") or ""
    link = f"https://t.me/{name}?start=p_{ref}"
    return page(f"💎 <b>{esc(p['title'])}</b>", box(
        f"📋 توضیح: {esc(p.get('body', '')[:160]) or 'ندارد'}", f"💬 پیام بعد از خرید: {esc(p.get('after', '')[:160]) or 'ندارد'}",
        f"💰 قیمت دلاری: <b>{format(p['usd'] / 100, ',.2f') + ' دلار' if p.get('usd') else 'با نرخ روز'}</b>", f"📦 ظرفیت فروش: <b>{p.get('cap') or 'بدون سقف'}</b>", f"👥 برای: <b>{'همکاران فروش' if p.get('agents') else 'همه'}</b>"),
        box(f"<code>{esc(link)}</code>", head="🔗 لینک خرید مستقیم")), [
        [("📋 کپی لینک خرید", "copy:" + link)], [(label, f"+f:{tag}:{ref}") for tag, (_, label) in list(FIELDS.items())[:2]],
        [(label, f"+f:{tag}:{ref}") for tag, (_, label) in list(FIELDS.items())[2:4]],
        [(FIELDS["pcap"][1], f"+f:pcap:{ref}"), ("👥 برای همه باز شود" if p.get("agents") else "💼 فقط برای همکاران", f"pa:{ref}:{seen}")],
        [("📦 کانفیگ‌های آماده", "sk:" + ref), ("👥 اکانت‌های این پلن", f"ps:{ref}:0")],
        [("💳 کارت‌های این پلن", "pk:" + ref), (FIELDS["pusd"][1], "+f:pusd:" + ref)],
        [("🖥 سرورهای این پلن", "nl:" + ref), ("📋 دستهٔ پلن", "nk:" + ref)],
        *([[onoff(p.get("on_first"), f"pf:{ref}:{seen}"), ("⏳ شروع از اولین اتصال", f"pf:{ref}:{seen}")]] if p["category"] == "config" else []),
        [("➕ پلن تازه از روی این", "+f:pcopy:" + ref, BUY)], [("🗑 حذف پلن", "pd:" + ref, STOP)], [("🔙 بازگشت", "P:" + ref)]]


def plan_agents(c, admin, origin, ref, seen):
    d = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    check(str(d.version) == seen, "این پلن در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"agents": not d.agents}))
    return plan_more(c, admin, origin, ref)


def digits(text):
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))


def plan_set(c, admin, origin, kind, ref, text):
    d = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    if kind == "psize":
        found = re.fullmatch(r"\s*(\d{1,4})\s+(\d{1,7}|-)\s*", digits(text))
        check(found and (d.category == "panel" or int(found[1])), "اول روز و بعد گیگابایت را بنویسید؛ مثلاً 30 50 (برای حجم نامحدود به جای عدد - بگذارید).")
        endless = found[2] == "-"
        check(not endless or d.category == "config", "حجم نامحدود فقط برای کانفیگ است.")
        change = dict(days=int(found[1]), unlimited_traffic=endless, **({} if endless else {"gb": max(1, int(found[2]))}))
    elif kind == "pcap":
        check(digits(text).strip().isdecimal(), "فقط عدد بنویسید؛ 0 یعنی بدون سقف.")
        change = {"cap": int(digits(text))}
    elif kind == "pusd":
        value = digits(text).strip().removesuffix("$").strip()
        check(re.fullmatch(r"\d{1,6}(\.\d{1,2})?", value), "قیمت را به دلار بنویسید؛ مثلاً 2.5")
        change = {"usd": round(float(value) * 100)}
    else:
        field = FIELDS[kind][0]
        value = "" if text.strip() == "-" and field != "title" else text.strip()
        check(field != "title" or 0 < len(value) <= 60, "نام باید بین 1 تا 60 حرف باشد.")
        check(len(value) <= 600, "متن حداکثر 600 حرف باشد.")
        change = {field: value}
    shop.store(c, admin, d.model_copy(update=change))
    return plan_more(c, admin, origin, ref)


def plan_copy(c, admin, origin, ref, text):
    """Another plan like this one, made in the same place on the panel."""
    old = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    lines = [x.strip() for x in digits(text).strip().split("\n") if x.strip()]
    check(len(lines) == 3 and re.fullmatch(r"\d+", re.sub(r"[,٬\s]", "", lines[1])), "در سه خط بنویسید: نام، قیمت به تومان، و روز و گیگابایت؛ مثلاً 30 50")
    id = "bot-" + secrets.token_hex(5)
    shop.store(c, admin, old.model_copy(update=dict(id=id, title=lines[0][:60], price=int(re.sub(r"[,٬\s]", "", lines[1])), old_price=0, version=0, enabled=False)))
    c.execute("INSERT INTO wui_plan(plan,panel,tunnel,tunnels) SELECT ?,panel,tunnel,tunnels FROM wui_plan WHERE plan=?", (id, old.id))
    shown, rows = plan_set(c, admin, origin, "psize", short(id), lines[2])
    return page("✅ پلن تازه ساخته شد و هنوز <b>خاموش</b> است؛ نگاهش کنید و بعد روشنش کنید.", shown), rows


# ---- sections

def sections(c, admin, origin):
    rows = sorted((dict(json.loads(r["body"]), id=r["id"], on=r["enabled"]) for r in c.execute("SELECT id,body,enabled FROM resource WHERE kind='type'")),
                  key=lambda x: (not x["on"], x.get("position", 0), x["id"]))
    return page("📋 <b>دسته‌های فروش</b>", "روی وضعیت بزنید تا خاموش یا روشن شود؛ روی نام، تا نام و توضیحش را عوض کنید." if rows else "هنوز دسته‌ای نساخته‌اید."), [
        [onoff(x["on"], f"kx:{short(x['id'])}:{x.get('version', 0)}"), (f"{salesbot.colour(x)} {x['title'][:40]}", "kv:" + short(x["id"]))] for x in rows[:40]] + [
        [("➕ دستهٔ تازه", "+f:knew", BUY)], [("🎛 ترتیب دسته‌ها", "po:s:-")], [("🔙 پلن‌ها", "p")]]


def type_of(c, ref):
    return resource(c, "type", pick(c.execute("SELECT id FROM resource WHERE kind='type'"), ref)["id"])


def section_switch(c, admin, origin, ref, seen):
    d = type_of(c, ref)
    check(str(d.version) == seen, "این دسته در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"enabled": not d.enabled}))
    return sections(c, admin, origin)


def section(c, admin, origin, ref):
    d = type_of(c, ref)
    n = sum(p.get("type_id") == d.id for p in plan_rows(c))
    return page(f"📋 <b>{esc(d.title)}</b>", box(f"💎 پلن: <b>{n}</b>", f"📋 توضیح: {esc(d.body[:300]) or 'ندارد'}", *("✅ " + esc(x) for x in d.features[:8]))), [
        [("✏️ نام", "+f:kname:" + ref), ("📋 توضیح", "+f:kbody:" + ref)], [("✅ ویژگی‌ها", "+f:kfeat:" + ref)],
        *([[("➕ پلن تازه در این دسته", "+f:pnew:" + ref, BUY)]] if d.category == "config" else []), [("🗑 حذف دسته", "kd:" + ref, STOP)], [("🔙 دسته‌ها", "kt")]]


# ---- ways of paying

def ways(c, admin, origin):
    import waybot

    g, rows = growth.load(c), []
    rows.append([onoff(gateways.offered(c) or gateways.offered(c, True), "yg"), ("💳 درگاه‌های آنلاین", "yg")])
    for d in waybot.every(c):
        ref = short(d.id)
        rows.append([onoff(d.enabled, f"gt:{d.kind[1]}:{ref}:{d.version}"), (("💳 " if d.kind == "card" else "🪙 ") + f"{d.title[:22]} · {d.destination[-4:]}", "wa:" + ref)])
    rows.append([onoff(g.stars, "E:stars"), ("⭐ استارز تلگرام", "E:stars")])
    return page("💳 <b>روش‌های پرداخت</b>", "روی وضعیت بزنید تا برای مشتری خاموش یا روشن شود؛ روی نام، تا تنظیماتش باز شود.",
                hint("کیف پول همیشه هست.")), rows + [
        [("🎛 ترتیب روش‌ها", "wo"), ("➕ افزودن کارت", "+f:card", BUY)], [("🪙 افزودن رمزارز", "wk")],
        [("🧾 تأیید خودکار رسید", "E:trust"), ("💳 شرط‌های کارت به کارت", "E:card_buyers")], [("🔙 بخش مالی", "fi")]]


def way_switch(c, admin, origin, code, ref, seen):
    import waybot

    kind = {"a": "card", "r": "crypto"}.get(code)
    check(kind)
    d = resource(c, kind, pick(c.execute("SELECT id FROM resource WHERE kind=?", (kind,)), ref)["id"])
    check(str(d.version) == seen, "این روش در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    waybot.priced(c, d)
    shop.store(c, admin, d.model_copy(update={"enabled": not d.enabled}))
    return ways(c, admin, origin)


# ---- lessons

def lessons(c, admin, origin):
    rows = [dict(json.loads(r["body"]), id=r["id"], on=r["enabled"]) for r in c.execute("SELECT id,body,enabled FROM resource WHERE kind='lesson' ORDER BY id")]
    return page("📚 <b>آموزش اتصال</b>", "روی وضعیت بزنید تا خاموش یا روشن شود؛ روی عنوان، تا متنش را ببینید." if rows else
                "الان راهنمای آمادهٔ ربات (اندروید، آیفون، ویندوز و مک) نشان داده می‌شود. با اولین آموزش خودتان، آن‌ها کنار می‌روند."), [
        [onoff(x["on"], f"lt:{short(x['id'])}:{x.get('version', 0)}"), (f"📚 {x['title'][:40]}", "lw:" + short(x["id"]))] for x in rows[:40]] + [
        [("➕ آموزش تازه", "+f:lesson", BUY)], [("🌐 ویدیو و جزئیات در پنل", salesbot.desk(origin, "lessons"))], [("🔙 تنظیمات ربات", "tx")]]


def lesson_of(c, ref):
    return resource(c, "lesson", pick(c.execute("SELECT id FROM resource WHERE kind='lesson'"), ref)["id"])


def lesson(c, admin, origin, ref):
    d = lesson_of(c, ref)
    steps = [x for x in d.steps.split("\n") if x.strip()]
    return page(f"📚 <b>{esc(d.title)}</b>", box(*(f"<b>{i}.</b> {esc(x[:200])}" for i, x in enumerate(steps[:10], 1))) if steps else esc(d.body[:600])), [
        [("✏️ نوشتن دوباره", "+f:lesson:" + ref, GO)], [("🗑 حذف", "lD:" + ref, STOP)], [("🔙 آموزش‌ها", "le")]]


def lesson_switch(c, admin, origin, ref, seen):
    d = lesson_of(c, ref)
    check(str(d.version) == seen, "این آموزش در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"enabled": not d.enabled}))
    return lessons(c, admin, origin)


def lesson_ask(c, admin, origin, ref):
    return page("🗑 <b>حذف آموزش</b>", box(f"📚 <b>{esc(lesson_of(c, ref).title)}</b>"), "حذف شود؟"), [
        [("❌ بله، حذف کن", "lY:" + ref, STOP)], [("🔙 بازگشت", "lw:" + ref)]]


def lesson_drop(c, admin, origin, ref):
    d = lesson_of(c, ref)
    c.execute("DELETE FROM resource WHERE kind='lesson' AND id=?", (d.id,))
    shop.audit(c, admin, "lesson", d.id)
    return lessons(c, admin, origin)


# ---- the servers behind the plans

def lost(c, live):
    """Services whose account is no longer on the panel, by the panel's own word."""
    rows = list(c.execute("""SELECT p.*,s.title,s.uid FROM provider_service p JOIN service s ON s.id=p.service_id
        WHERE s.archived=0 AND p.provider LIKE 'wui:%'"""))
    seen, _ = live.pull(rows)
    return [r for r in rows if (r["provider"], r["external_id"]) in seen and seen[r["provider"], r["external_id"]][1] is None]


def orphans(c, admin, later, to):
    import live
    from database import conn
    from nodebot import behind

    def work():
        with conn() as c:
            return lost(c, live)

    return behind(c, later, to, work, lambda c, gone: orphans_ask(gone))


def orphans_ask(gone):
    if not gone:
        return page("🗑 <b>سرویس‌های یتیم</b>", box("✅ همهٔ سرویس‌ها روی پنل هستند؛ چیزی برای حذف نیست.")), [[HOME]]
    return page("🗑 <b>سرویس‌های یتیم</b>", "اکانت این‌ها روی پنل نیست و دیگر کار نمی‌کنند.", box(*(f"▫️ {esc(r['title'][:40])}" for r in gone[:15]), f"… و {len(gone) - 15} تای دیگر" if len(gone) > 15 else ""),
                "از فهرست مشتری‌ها جمع شوند؟"), [[("❌ بله، جمع کن", f"oy:{secrets.token_hex(4)}", STOP)], [("🔙 بازگشت", "h")]]


def orphans_hide(c, admin, origin, nonce):
    import live

    once(c, nonce)
    gone = lost(c, live)
    for r in gone:
        c.execute("UPDATE service SET archived=1 WHERE id=?", (r["service_id"],))
        shop.audit(c, admin, "archive", r["service_id"])
    return page("✅ <b>انجام شد</b>", box(f"🗑 جمع شد: <b>{len(gone)}</b>")), [[HOME]]


# ---- a raffle among resellers

def raffle(c, admin, origin, value, nonce):
    check(value.isdecimal() and 0 < int(value) <= 10**9)
    once(c, nonce)
    uid, n = care.raffle(c, admin, int(value), nonce)
    m = person(c, short(uid))
    return page("🎉 <b>برنده مشخص شد</b>", box(f"👤 برنده: <b>{esc(m['fullName'])}</b>", f"💰 جایزه: <b>{int(value):,} تومان</b>", f"👥 شرکت‌کننده: <b>{n}</b>")), [
        [("👤 کاربر", "m:" + short(uid), GO)], [("🔙 همکاران فروش", "gl")]]


# ---- answers

ASK = {
    "pname": ("✏️ <b>نام پلن</b>\n\nنام تازه را بنویسید.", "نام پلن"),
    "psize": ("📅 <b>مدت و حجم</b>\n\nاول روز و بعد گیگابایت را با فاصله بنویسید؛ مثلاً <b>30 50</b>\n\n<i>برای حجم نامحدود به جای گیگابایت - بگذارید.</i>", "30 50"),
    "pbody": ("📋 <b>توضیح پلن</b>\n\nتوضیحی که پیش از پرداخت دیده می‌شود. برای حذف، فقط - بنویسید.", "توضیح"),
    "pafter": ("💬 <b>پیام بعد از خرید</b>\n\nهمراه خبر آماده شدن سرویس فرستاده می‌شود. برای حذف، فقط - بنویسید.", "پیام"),
    "pcap": ("📦 <b>ظرفیت فروش</b>\n\nاز این پلن حداکثر چند عدد فروخته شود؟ 0 یعنی بدون سقف.", "عدد"),
    "pusd": ("💰 <b>قیمت دلاری</b>\n\nقیمت این پلن را به دلار بنویسید؛ مثلاً <b>2.5</b>\n\n<i>در «قیمت به دلار» و درگاه‌های رمزارزی به جای نرخ روز می‌نشیند. 0 یعنی با نرخ روز حساب شود.</i>", "دلار"),
    "pcopy": ("➕ <b>پلن تازه</b>\n\nدر سه خط بنویسید: نام، قیمت به تومان، و روز و گیگابایت. بقیهٔ تنظیمات و سرورها از همین پلن برداشته می‌شود.\n\n<i>مثلاً:\nیک‌ماهه ۵۰ گیگ\n250000\n30 50</i>", "نام، قیمت، روز و گیگ"),
    "kname": ("✏️ <b>نام دسته</b>\n\nنام تازه را بنویسید.", "نام دسته"),
    "kbody": ("📋 <b>توضیح دسته</b>\n\nجملهٔ اولش در فهرست دسته‌ها هم دیده می‌شود.", "توضیح"),
    "kfeat": ("✅ <b>ویژگی‌های دسته</b>\n\nهر ویژگی را در یک خط بنویسید (تا 8 خط).", "هر خط یک ویژگی"),
    "knew": ("➕ <b>دستهٔ تازه</b>\n\nنام دستهٔ کانفیگ را بنویسید. بعد پلن‌هایش را از پنل وب به آن وصل کنید.", "نام دسته"),
    "card": ("💳 <b>افزودن کارت</b>\n\nخط اول شمارهٔ کارت و خط دوم نام بانک و صاحب کارت را بنویسید.", "شماره کارت، بعد نام"),
    "lesson": ("📚 <b>آموزش اتصال</b>\n\nخط اول عنوان و از خط دوم، هر خط یک قدم. اگر خطی فقط لینک باشد، دکمهٔ ویدیو می‌شود.", "عنوان و قدم‌ها"),
    "raffle": ("🎉 <b>قرعه‌کشی همکاران</b>\n\nجایزه چند تومان باشد؟ یکی از همکارانی که در 30 روز گذشته خرید کرده، به قرعه برنده می‌شود.", "مبلغ به تومان"),
    "contact": ("💬 <b>اکانت پشتیبانی</b>\n\nآیدی تلگرام پشتیبانی را بنویسید؛ مثلاً ‎@support\n\n<i>برای حذف، فقط - بنویسید.</i>", "@support"),
}
# Kept as Telegram's id of a picture the owner sends.
PICTURES = {"banner": ("👥 <b>بنر دعوت</b>\n\nعکسی بفرستید که همراه لینک دعوت به مشتری داده شود.\n\n<i>برای حذف، فقط - بنویسید.</i>", "عکس بنر"),
            "logo": ("📸 <b>لوگوی وسط QR</b>\n\nیک عکس مربعی بفرستید تا وسط QR مشتری‌ها بنشیند.\n\n<i>برای حذف، فقط - بنویسید.</i>", "عکس لوگو"),
            "qrback": ("📸 <b>پس‌زمینهٔ QR</b>\n\nعکسی بفرستید که QR وسط آن بنشیند؛ بهتر است مربعی و دست‌کم 600 پیکسل باشد.\n\n<i>برای حذف، فقط - بنویسید.</i>", "عکس پس‌زمینه"),
            "weblogo": ("📸 <b>لوگوی سایت</b>\n\nیک عکس مربعی بفرستید تا به جای نشان سایت و پنل کاربران بنشیند.\n\n<i>برای برگشت به نشان اول، فقط - بنویسید.</i>", "عکس لوگو")}
ASK.update(PICTURES)


def about(c, kind, ref):
    if ref and kind[0] == "p":
        return f"💎 <b>{esc(pick(plan_rows(c), ref)['title'])}</b>"
    return f"<b>{esc((type_of if kind[0] == 'k' else lesson_of)(c, ref).title)}</b>" if ref else ""


def pictured(c, admin, origin, kind, photo):
    from deskbot import save, texts

    if kind == "weblogo":
        import nodebot

        return nodebot.site_logo(c, admin, origin, photo)
    save(c, admin, **{kind: photo})
    shown, rows = texts(c, admin, origin)
    return page("✅ عکس ذخیره شد.", shown), rows


def answered(c, admin, origin, kind, ref, text):
    from adminbot import number
    from deskbot import save, texts

    if kind == "pcopy":
        return plan_copy(c, admin, origin, ref, text)
    if kind in FIELDS:
        return plan_set(c, admin, origin, kind, ref, text)
    if kind in PICTURES:
        check(text.strip() == "-", "یک عکس بفرستید، یا برای حذف فقط - بنویسید.")
        return pictured(c, admin, origin, kind, "")
    if kind == "contact":
        name = "" if text.strip() == "-" else "@" + re.sub(r"^(https?://)?(t\.me/)?@?", "", text.strip()).strip("/")
        save(c, admin, contact=name)
        return texts(c, admin, origin)
    if kind == "raffle":
        value = number(text)
        check(0 < value <= 10**9, "مبلغ معتبر نیست.")
        return page("🎉 <b>قرعه‌کشی همکاران</b>", box(f"💰 جایزه: <b>{value:,} تومان</b>"), "همین حالا یک برنده انتخاب و جایزه به کیف پولش واریز شود؟"), [
            [("✅ بله، قرعه بکش", f"ra:{value}:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "gl", STOP)]]
    if kind == "card":
        number_, _, title = digits(text).strip().partition("\n")
        number_, title = re.sub(r"\D", "", number_), title.strip()
        check(len(number_) == 16 and luhn(number_) and title, "خط اول شمارهٔ 16 رقمی کارت و خط دوم نام بانک و صاحب کارت را بنویسید.")
        shop.store(c, admin, shop.Resource(kind="card", id="card-" + secrets.token_hex(4), title=title[:80], destination=number_))
        return ways(c, admin, origin)
    if kind == "lesson":
        title, *steps = [x.strip() for x in text.strip().split("\n") if x.strip()]
        link = next((x for x in steps if re.fullmatch(r"https://\S+", x)), "")
        check(steps and len(title) <= 80, "خط اول عنوان (تا 80 حرف) و از خط دوم قدم‌ها را بنویسید.")
        change = dict(title=title, steps="\n".join(x for x in steps if x != link), video=link[:500])
        d = lesson_of(c, ref).model_copy(update=change) if ref else shop.Resource(kind="lesson", id="bot-" + secrets.token_hex(5), **change)
        shop.store(c, admin, d)
        return lessons(c, admin, origin)
    if kind == "knew":
        name = " ".join(text.split())
        check(0 < len(name) <= 60, "نام دسته باید بین 1 تا 60 حرف باشد.")
        shop.store(c, admin, shop.Resource(kind="type", id="bot-" + secrets.token_hex(5), title=name))
        return sections(c, admin, origin)
    d = type_of(c, ref)
    if kind == "kname":
        change = {"title": " ".join(text.split())[:60]}
    elif kind == "kbody":
        change = {"body": text.strip()[:1000]}
    else:
        change = {"features": [x.strip()[:100] for x in text.split("\n") if x.strip()][:8]}
    shop.store(c, admin, d.model_copy(update=change))
    return section(c, admin, origin, ref)


def luhn(digits_):
    """Every Iranian bank card passes this; a mistyped one does not."""
    return sum(sum(divmod(int(x) * (2 - i % 2), 10)) if (int(x) * (2 - i % 2)) > 9 else int(x) * (2 - i % 2) for i, x in enumerate(digits_)) % 10 == 0


ROUTES = {"st": (figures, 0), "pq": (plan_more, 1), "pa": (plan_agents, 2), "kt": (sections, 0), "kx": (section_switch, 2), "kv": (section, 1),
          "gw": (ways, 0), "gt": (way_switch, 3), "le": (lessons, 0), "lw": (lesson, 1), "lt": (lesson_switch, 2), "lD": (lesson_ask, 1), "lY": (lesson_drop, 1),
          "oy": (orphans_hide, 1), "ra": (raffle, 2)}
LATER = {"xp": (export, 1), "or": (orphans, 0)}
