"""More of the owner's screens: tickets, helpers, the report channel, presents, discount
codes, top lists, and the words and buttons of the bot. See adminbot.py."""
import json
import re
import secrets
import club
import growth
import salesbot
import shop
from adminbot import HOME, crowd, member, name, name_of, once, order_button, person, resource
from salesbot import BUY, GO, STOP, ago, amount, box, catalog, esc, hint, jalali, onoff, page, pick, short, term, volume
from shop import check, now, notify

STATES = {"open": ("⏳", "منتظر پاسخ شما"), "answered": ("✅", "پاسخ داده شد"), "closed": ("⏸", "بسته")}


def save(c, admin, **fields):
    """One change to the settings; nothing here was shown long enough ago to be stale."""
    return growth.store(c, admin, growth.load(c).version, **fields)


def helper_home(c, admin, origin, to):
    from adminbot import menu

    mine = club.areas(c, to)
    count = lambda where: c.execute("SELECT count(*) FROM " + where).fetchone()[0]
    todo = [("🧾 رسیدها", "r", count("sale WHERE state='pending_review'")),
            ("📦 تحویل", "d", count("sale WHERE state='approved' AND delivery<>'delivered'")),
            ("👤 عضویت", "j", count("member WHERE status='pending' AND role='user'")),
            ("💬 تیکت‌ها", "tl", count("ticket WHERE state='open'"))]
    todo = [x for x in todo if club.may(x[1], mine)]
    rows = [[("👥 کاربران", "u:0", GO), ("🧾 سفارش‌ها", "o:0", GO)]]
    # Whatever else the owner has left to them, as it stands in the owner's own menu; see adminbot.owner.
    have = {"h", "~h", "u:0", "o:0", *(to for _, to, _ in todo)}
    rows += [[b for b in row if b[1] not in have] for row in menu(origin)]
    return page("👥 <b>منوی همکار</b>", box(*(f"{label}: <b>{n}</b>" for label, _, n in todo if n), head="⏳ کارهای منتظر")
                if any(n for *_, n in todo) else box("✅ کاری منتظر نیست.")), [
        [(f"{label} · {n}", to, *[STOP] * bool(n)) for label, to, n in todo[i:i + 2]] for i in (0, 2)] + [
        row for row in rows if row] + [[("🔄 به‌روزرسانی", "h")]]


# ---- tickets

def one(c, ref):
    return c.execute("SELECT * FROM ticket WHERE id=?", (pick(c.execute("SELECT id FROM ticket"), ref)["id"],)).fetchone()


def tickets(c, admin, origin):
    rows = list(c.execute("SELECT * FROM ticket ORDER BY CASE state WHEN 'open' THEN 0 WHEN 'answered' THEN 1 ELSE 2 END,updated DESC LIMIT 20"))
    stars = c.execute("SELECT count(*),avg(stars*1.0) FROM ticket WHERE stars>0").fetchone()
    waits = c.execute("SELECT count(*) FROM ticket WHERE state='open'").fetchone()[0]
    return page("💬 <b>تیکت‌ها</b>", box(f"⏳ منتظر پاسخ: <b>{waits}</b>", f"⭐ امتیاز پشتیبانی: <b>{float(stars[1]):.1f}</b> از 5 ({stars[0]} نظر)" if stars[0] else ""),
                hint("منتظر پاسخ‌ها اول آمده‌اند.") if rows else "هنوز پیامی نرسیده است."), [[(f"{STATES[t['state']][0]} {name_of(c, t['uid'])} · {club.about(c, t['topic'])} · {ago(t['updated'])}", "tv:" + short(t["id"]))]
                  for t in rows] + [[("💬 پاسخ‌های آماده", "an")], [HOME]]


def ticket(c, admin, origin, ref):
    t = one(c, ref)
    mark, label = STATES[t["state"]]
    lines = [f"💬 <b>{esc(club.about(c, t['topic']))}</b> · {name(c, t['uid'])}\n{mark} {label} · {jalali(t['created'])}" + (f" · ⭐ {t['stars']}" if t["stars"] else "")]
    lines += [box(esc(body), head="👤 مشتری" if theirs else "👑 پشتیبانی") for theirs, body in club.thread(c, t["id"])]
    shots = [(f"📸 عکس {i}", "tf:" + short(r["id"]), GO) for i, r in enumerate(club.pictures(c, t["id"]), 1)]
    rows = [shots[i:i + 2] for i in range(0, len(shots), 2)] + [[("✏️ پاسخ", "+f:reply:" + ref, BUY)] + [("💬 پاسخ آماده", "aR:" + ref)] * bool(growth.load(c).answers)]
    if t["state"] != "closed":
        rows.append([("❌ بستن گفتگو", "tq:" + ref, STOP)])
    return page(*lines), rows + [[("👤 کاربر", "m:" + short(t["uid"]), GO)], [("🔙 تیکت‌ها", "tl")]]


def ticket_close(c, admin, origin, ref):
    t = one(c, ref)
    if c.execute("UPDATE ticket SET state='closed',updated=? WHERE id=? AND state<>'closed'", (now(), t["id"])).rowcount:
        notify(c, t["uid"], "⭐ گفتگوی شما بسته شد\n\nاز «پشتیبانی» می‌توانید به آن امتیاز بدهید.")
    return ticket(c, admin, origin, ref)


# ---- helpers and the report channel

def helpers(c, admin, origin):
    g = growth.load(c)
    return page("👥 <b>همکاران</b>", "همکار، منوی خودش را در همین ربات می‌بیند و خبر کارهایش هم به او می‌رسد.",
                box(*(f"👤 {esc(title)}: <b>{len(club.areas(c, peer))} بخش</b>" for peer, title in g.helpers.items())) if g.helpers else box("هنوز همکاری ندارید."),
                "برای تعیین دسترسی، روی نام همکار بزنید." if g.helpers else ""), [
        [(f"👤 {title[:24]} · {peer}", "ht:" + peer, GO)] for peer, title in g.helpers.items()] + [
        [("➕ افزودن همکار", "+f:helper", BUY)], [("🔙 تنظیمات ربات", "tx")]]


def helper(c, admin, origin, peer):
    g = growth.load(c)
    check(peer in g.helpers, "این گزینه دیگر در دسترس نیست.")
    mine = club.areas(c, peer)
    return page(f"👤 <b>دسترسی‌های {esc(g.helpers[peer])}</b>", box(f"🔑 شناسه: <code>{peer}</code>", f"✅ باز: <b>{len(mine)}</b> از {len(club.AREAS)}"),
                "روی هر بخش بزنید تا برای این همکار باز یا بسته شود.",
                "⚠️ «درگاه‌ها و کارت‌ها» یعنی همکار می‌تواند مقصد پول را عوض کند؛ فقط به کسی بدهید که کاملاً به او اعتماد دارید.",
                hint("مدیریت همکاران، خروجی کاربران و سفارش‌ها، پست کانال و پنل وب همیشه فقط با خودتان است.")), [
        [onoff(k in mine, f"hc:{peer}:{k}:{g.version}"), (title, f"hc:{peer}:{k}:{g.version}")] for k, (title, *_) in club.AREAS.items()] + [
        [("❌ برداشتن همکار", "hq:" + peer, STOP)], [("🔙 همکاران", "hp")]]


def helper_turn(c, admin, origin, peer, area, seen):
    g = growth.load(c)
    check(peer in g.helpers and area in club.AREAS, "این گزینه دیگر در دسترس نیست.")
    mine = set(club.areas(c, peer)) ^ {area}
    growth.store(c, admin, seen, powers={**g.powers, peer: [k for k in club.AREAS if k in mine]})
    return helper(c, admin, origin, peer)


def helper_ask(c, admin, origin, peer):
    g = growth.load(c)
    check(peer in g.helpers, "این گزینه دیگر در دسترس نیست.")
    return page("❌ <b>برداشتن دسترسی</b>", box(f"👤 {esc(g.helpers[peer])}", f"🔑 شناسه: <code>{peer}</code>"), "دسترسی این همکار برداشته شود؟"), [
        [("✅ بله، بردار", "hx:" + peer, STOP)], [("🔙 بازگشت", "ht:" + peer)]]


def helper_drop(c, admin, origin, peer):
    g, left = growth.load(c), lambda x: {k: v for k, v in x.items() if k != peer}
    # Were they to return, they would begin again with the usual.
    save(c, admin, helpers=left(g.helpers), powers=left(g.powers))
    return helpers(c, admin, origin)


def reports(c, admin, origin):
    g = growth.load(c)
    rows = [[("✏️ تغییر کانال" if g.report else "➕ ثبت کانال", "+f:report", GO)]]
    if g.report:
        rows.append([("❌ حذف کانال", "rx", STOP)])
    return page("📊 <b>کانال گزارش</b>", "رسید، سفارش، عضویت و تیکت تازه، علاوه بر خودتان در این کانال هم نوشته می‌شود.",
                box(f"📣 کانال: <b>{esc(g.report) or 'ثبت نشده'}</b>", f"{'🟢' if g.daily else '⏸'} گزارش هر شب: <b>{'روشن' if g.daily else 'خاموش'}</b>", head="تنظیم فعلی"),
                "⚠️ نام مشتری‌ها در گزارش هست؛ کانال را خصوصی نگه دارید."), rows + [
        [("⏸ خاموش کردن گزارش شبانه", "rd", STOP) if g.daily else ("🟢 روشن کردن گزارش شبانه", "rd", BUY)], [("📊 گروه جدا برای هر خبر", "ro")], [("🔙 تنظیمات ربات", "tx")]]


def reports_off(c, admin, origin):
    save(c, admin, report="")
    return reports(c, admin, origin)


def reports_daily(c, admin, origin):
    save(c, admin, daily=not growth.load(c).daily)
    return reports(c, admin, origin)


# ---- presents

def finance(c, admin, origin):
    held = c.execute("SELECT coalesce(sum(balance),0) FROM member WHERE role='user'").fetchone()[0]
    waits = c.execute("SELECT count(*) FROM sale WHERE state='pending_review'").fetchone()[0]
    return page("💰 <b>بخش مالی</b>", box(f"💰 موجودی کیف پول کاربران: <b>{held:,} تومان</b>", f"🧾 رسید برای بررسی: <b>{waits}</b>")), [
        [("🎁 افزایش اعتبار همگانی", "+f:gift", GO), ("💰 کاهش اعتبار همگانی", "+f:ungift")], [("💳 روش‌های پرداخت", "gw"), ("🧾 رسیدها", "r", GO)],
        [("🛒 بیشترین خرید", "tp:buy", GO), ("➕ بیشترین شارژ", "tp:fill", GO)], [("⭐ برترین‌ها", "tt", GO)],
        [("⏳ پرداخت‌های ناقص", "qu", GO)], [HOME]]


def coupons(c):
    return sorted((dict(json.loads(r["body"]), id=r["id"], on=r["enabled"]) for r in c.execute(
        "SELECT id,body,enabled FROM resource WHERE kind='coupon'")), key=lambda x: (not x["on"], x["id"]))


def coupon_list(c, admin, origin):
    rows = coupons(c)
    return page("🎁 <b>مدیریت تخفیف‌ها</b>", box(f"🟢 فعال: <b>{sum(bool(x['on']) for x in rows)}</b> از {len(rows)}") if rows else box("هنوز کدی نساخته‌اید."),
                "برای دیدن آمار و خاموش یا روشن کردن، کد را انتخاب کنید." if rows else ""), [
        [(f"{'🟢' if x['on'] else '⏸'} {x['id'][:24]} · {x['percent']}%", "cv:" + short(x["id"]))] for x in rows[:40]] + [
        [("➕ افزودن کد تخفیف", "+f:coupon", BUY)], [("🎁 تخفیف هر دسته", "of")],
        [("🛒 تخفیف اولین خرید", "E:first", GO), ("🎁 کمپین‌های تخفیف خودکار", "cm", GO)], [HOME]]


def coupon(c, admin, origin, ref):
    x = pick(coupons(c), ref)
    used = c.execute("SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE coupon=? AND state IN ('approved','revoked')", (x["id"],)).fetchone()
    return page("🎁 <b>کد تخفیف</b>", box(
        f"🔑 کد: <code>{esc(x['id'])}</code>", "🟢 وضعیت: <b>فعال</b>" if x["on"] else "⏸ وضعیت: <b>خاموش</b>", f"💎 تخفیف: <b>{x['percent']}%</b>",
        f"📊 استفاده: <b>{used[0]}</b> از {x['limit']}",
        f"👤 سقف هر نفر: <b>{x.get('each') or 'ندارد'}</b>", f"👥 برای: <b>{'همکاران فروش' if x.get('agents') else 'همه'}</b>", f"💰 فروش با این کد: <b>{used[1]:,} تومان</b>"), hint("کد با لمس کپی می‌شود.")), [
        [("📋 کپی کد", "copy:" + x["id"], GO)],
        [("✏️ سقف هر نفر", "+f:each:" + ref), ("👥 برای همه باز شود" if x.get("agents") else "💼 فقط برای همکاران", f"ct:{ref}:{x['version']}")],
        [onoff(x.get("public"), f"cu:{ref}:{x['version']}"), ("👥 نمایش به مشتری‌ها", f"cu:{ref}:{x['version']}")],
        [("⏸ خاموش کردن", f"cs:{ref}:{x['version']}", STOP) if x["on"] else ("🟢 روشن کردن", f"cs:{ref}:{x['version']}", BUY)],
        [("🔙 کدها", "cp")]]


def coupon_switch(c, admin, origin, ref, seen):
    d = resource(c, "coupon", pick(coupons(c), ref)["id"])
    check(str(d.version) == seen, "این کد در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"enabled": not d.enabled}))
    return coupon(c, admin, origin, ref)


def credit_all(c, admin, origin, value, nonce):
    check(value.isdecimal() and 0 < int(value) <= 10**9)
    once(c, nonce)
    people = crowd(c, "all")
    for uid in people:
        shop.adjust(c, admin, shop.Credit(uid=uid, delta=int(value), reason="هدیهٔ فونیکس وریفای", idem=f"telegram/{nonce}/{uid}"))
        notify(c, uid, f"🎁 یک هدیه برای شما\n\n💰 مبلغ: {int(value):,} تومان\nبه کیف پول شما اضافه شد.")
    return page("✅ <b>هدیه داده شد</b>", box(f"👥 گیرنده: <b>{len(people)}</b> کاربر", f"💰 هر نفر: <b>{int(value):,} تومان</b>")), [[HOME]]


SIZES = {"d": ("📅", "روز", (1, 3, 7, 30)), "g": ("📊", "گیگابایت", (1, 5, 10, 20))}


def service_gift(c, admin, origin):
    return page("🎁 <b>هدیه به همهٔ سرویس‌های فعال</b>", "چه مقدار هدیه بدهیم؟",
                hint("روی پنل هم اعمال می‌شود. سرویسی که سقف زمان یا حجم ندارد، تغییر نمی‌کند.")), [
        [(f"{mark} {n} {unit}", f"gq:{k}{n}", GO) for n in sizes[i:i + 2]] for k, (mark, unit, sizes) in SIZES.items() for i in (0, 2)] + [
        [HOME]]


def gift_ask(c, admin, origin, what):
    import compensate

    check(what[:1] in SIZES and what[1:].isdecimal() and int(what[1:]) in SIZES[what[0]][2])
    label = f"{what[1:]} {SIZES[what[0]][1]}"
    found = compensate.prepare(c, admin, compensate.Adjustment(
        **{"days" if what[0] == "d" else "gb": int(what[1:])}, reason=f"{label} هدیه به سرویس شما اضافه شد."))
    check(found["count"], "سرویس فعالی نیست.")
    return page("🎁 <b>هدیه به سرویس‌ها</b>", box(f"➕ هدیه: <b>{label}</b>", f"📦 سرویس فعال: <b>{found['count']}</b>"), "اضافه شود؟",
                hint("این تأیید 5 دقیقه اعتبار دارد.")), [
        [("✅ بله، هدیه بده", "gd:" + found["id"], BUY)], [("❌ انصراف", "gf", STOP)]]


def gift_done(c, admin, origin, id):
    import compensate

    result = compensate.grant(c, admin, id, "🎁 یک هدیه برای شما\n\n")
    return page("✅ <b>هدیه ثبت شد</b>", box(f"📦 سرویس: <b>{sum(result.values())}</b>"), "تا چند دقیقهٔ دیگر روی پنل هم اعمال می‌شود."), [[HOME]]


def trial_all(c, admin, origin):
    n = c.execute("SELECT count(*) FROM member WHERE role='user' AND trial IS NOT NULL").fetchone()[0]
    check(n, "هنوز کسی اکانت تست نگرفته است.")
    return page("🔄 <b>اجازهٔ دوبارهٔ اکانت تست</b>", box(f"👥 گرفته‌اند: <b>{n}</b> کاربر"), "همهٔ آن‌ها بتوانند یک بار دیگر بگیرند؟"), [
        [("✅ بله", f"ty:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "h", STOP)]]


def trial_free(c, admin, origin, nonce):
    once(c, nonce)
    n = c.execute("UPDATE member SET trial=NULL WHERE role='user' AND trial IS NOT NULL").rowcount
    shop.audit(c, admin, "trial", "all")
    return page("✅ <b>انجام شد</b>", f"{n} کاربر دوباره می‌توانند اکانت تست بگیرند."), [[HOME]]


def trial_one(c, admin, origin, ref):
    m = person(c, ref)
    c.execute("UPDATE member SET trial=NULL WHERE id=?", (m["id"],))
    shop.audit(c, admin, "trial", m["id"])
    text, rows = member(c, admin, origin, ref)
    return page("✅ این کاربر دوباره می‌تواند اکانت تست بگیرد.", text), rows


# ---- resellers

def agent(c, admin, origin, ref):
    m = person(c, ref)
    from officebot import sold

    month, ever = sold(c, m["id"], now() - 30 * 86400), sold(c, m["id"])
    alive = c.execute("SELECT count(*) FROM service WHERE uid=? AND archived=0 AND paused=0 AND (ends=0 OR ends>?)", (m["id"], now())).fetchone()[0]
    choices = sorted({5, 10, 15, 20, 25, 30, 40, growth.load(c).agent_percent})
    buttons = [(("✅ " if m["agent"] == n else "") + f"{n}%", f"gs:{ref}:{n}", BUY) for n in choices]
    return page("💼 <b>همکاری در فروش</b>", box(f"👤 کاربر: <b>{esc(m['fullName'])}</b>",
                f"🎁 تخفیف همیشگی: <b>{m['agent']}%</b>" if m["agent"] else "⏸ هنوز همکار نیست."),
                box(f"🧾 خرید 30 روز: <b>{int(month[1]):,} تومان</b> · {month[0]} سفارش", f"💰 همهٔ خریدها: <b>{int(ever[1]):,} تومان</b> · {ever[0]} سفارش",
                    f"📦 کانفیگ فعال: <b>{alive}</b>", head="آمار فروش"), "درصد تخفیف را انتخاب کنید.", hint("روی هر خرید و تمدید کانفیگ او حساب می‌شود.")), [
        buttons[i:i + 4] for i in range(0, len(buttons), 4)] + (
        [[("❌ پایان همکاری", f"gs:{ref}:0", STOP)]] if m["agent"] else [[("❌ رد درخواست", "gx:" + ref, STOP)]] if m["asked"] > 0 else []) + [[("👤 کاربر", "m:" + ref, GO)], [("🔙 همکاران فروش", "gl")]]


def agent_set(c, admin, origin, ref, percent):
    m = person(c, ref)
    check(percent.isdecimal() and 0 <= int(percent) <= 90 and m["status"] == "approved")
    if m["agent"] != int(percent):
        c.execute("UPDATE member SET agent=?,asked=0 WHERE id=?", (int(percent), m["id"]))
        shop.audit(c, admin, "agent", m["id"])
        notify(c, m["id"], f"💼 همکاری شما تأیید شد\n\n🎁 تخفیف همیشگی: {percent}%\nروی هر خرید و تمدید کانفیگ خودکار حساب می‌شود." if int(percent)
               else "💼 پایان همکاری در فروش\n\nهمکاری شما پایان یافت و تخفیف آن برداشته شد.")
    return agent(c, admin, origin, ref)


# ---- lists

TOPS = {"buy": ("🛒 بیشترین خرید", " تومان"), "deal": ("💼 بیشترین خرید همکار", " تومان"), "cust": ("👤 بیشترین خرید مشتری", " تومان"), "have": ("📦 بیشترین سرویس", " سرویس فعال"),
        "fill": ("➕ بیشترین شارژ", " تومان"), "rich": ("💰 بیشترین موجودی", " تومان")}


def top_lists(c, admin, origin):
    first = [(v, club.tops(c, k)[:1]) for k, v in TOPS.items()]
    return page("🏆 <b>برترین‌ها</b>", box(*(f"{title}: <b>{esc(top[0][1][:22])}</b> · {top[0][2]:,}{unit}" for (title, unit), top in first if top),
                                          head="نفر اول هر لیست") if any(top for _, top in first) else box("هنوز کسی نیست.")), [[(v[0], "tp:" + k)] for k, v in TOPS.items()] + [[HOME]]


def tops(c, admin, origin, what):
    check(what in TOPS)
    title, unit = TOPS[what]
    rows = club.tops(c, what)
    return page(f"🏆 <b>{title.split(' ', 1)[1]}</b>", "ده نفر اول؛ برای دیدن کاربر، نامش را بزنید." if rows else box("هنوز کسی نیست.")), [
        [(f"{i}. {who[:22]} · {n:,}{unit}", "m:" + short(id))] for i, (id, who, n) in enumerate(rows, 1)] + [
        [("🔙 برترین‌ها", "tt")]]


def unpaid(c, admin, origin):
    shop.expire(c)
    rows = list(c.execute("""SELECT * FROM sale WHERE state IN ('quoted','expired') AND reason IS NULL AND created>?
        ORDER BY created DESC LIMIT 20""", (now() - 3 * 86400,)))
    return page("⏳ <b>پرداخت‌های ناتمام</b>", hint("سفارش‌های سه روز گذشته که پولشان نرسیده است.") if rows else box("✅ پرداخت ناتمامی نیست.")), [
        order_button(c, r) for r in rows] + [[("🔙 سفارش‌ها", "o:0")]]


# ---- the words and buttons of the bot

def texts(c, admin, origin):
    g = growth.load(c)
    return page("⚙️ <b>تنظیمات ربات</b>", box(
        f"👋 متن استارت: <b>{'نوشتهٔ شما' if g.welcome else 'پیش‌فرض'}</b>", f"📋 قوانین: <b>{'نوشته شده' if g.terms else 'نوشته نشده'}</b>",
        f"✏️ دکمه‌های تغییرنام‌یافته: <b>{len(g.labels)}</b>",
        f"📣 عضویت اجباری: <b>{'، '.join(map(esc, growth.channels(g))) if g.join else 'خاموش'}</b>", f"📊 کانال گزارش: <b>{esc(g.report) or 'ندارد'}</b>", head="الان ربات این‌طور است")), [
        [("🎛 وضعیت دکمه‌ها", "l"), ("📣 تنظیمات کانال", "E:join")],
        [("👥 مدیریت همکاران", "hp"), ("📊 کانال گزارش", "rc")],
        [("👥 تنظیمات زیرمجموعه", "E:referral")],
        [("✏️ ویرایش متن دکمه‌ها", "lb"), ("✏️ ویرایش متن استارت", "+f:welcome")],
        [("✏️ متن پیام‌های ربات", "wd"), ("💬 دسته‌های تیکت", "tg")],
        [("📋 متن قوانین", "+f:terms"), ("📚 آموزش اتصال", "le")],
        [("💬 اکانت پشتیبانی", "+f:contact"), ("👥 بنر دعوت", "+f:banner")],
        [("📤 خروجی متن‌ها", "xw"), ("📥 ورود متن‌ها", "+f:wordsin")],
        [("🔳 لوگوی وسط QR", "+f:logo"), ("📸 پس‌زمینهٔ QR", "+f:qrback")],
        [("📸 لوگوی سایت", "+f:weblogo"), ("📥 تنظیمات دستگاه‌ها", "ns")],
        [("🎁 اکانت خودکار کانال", "E:drip"), ("⌛ پایان اکانت", "E:rescue")],
        [("💾 پشتیبان‌گیری", "b")], [HOME]]


# ---- where every button of the customers' front page stands

def called(g, k):
    link = next((x for x in g.links if "ot:" + short(x["id"]) == k), None)
    return link["title"] if link else "🔔 اعلان" if k == "a" else salesbot.titled(g, k)


def layout(c, admin, origin, ref="-"):
    """The front page itself; press a button, then say where it goes."""
    g = growth.load(c)
    (rows, hidden), offered = salesbot.arranged(g), salesbot.offered(c, g)
    chosen = next((k for row in rows for k in row if short(k) == ref), None)

    def cell(k):
        name = called(g, k)
        if k == chosen:
            return "✅ " + (salesbot.EMOJI.sub("", name).strip() or name), "la:-", BUY
        return ("⏸ " + salesbot.EMOJI.sub("", name).strip(), "la:" + short(k)) if not offered.get(k, True) else (name, "la:" + short(k), *salesbot.front(k))

    out, go = [[cell(k) for k in row] for row in rows], lambda op: f"lm:{ref}:{op}:{g.version}"
    if chosen:
        at = next(i for i, row in enumerate(rows) if chosen in row)
        moves = [("▼ ردیف پایین", go("d"))] * (at < len(rows) - 1) + [("▲ ردیف بالا", go("u"))] * (at > 0)
        out += [[("—— جابه‌جایی ——", "la:" + ref)]] + ([moves] if moves else [])
        if len(rows[at]) > 1:
            out.append([("⇄ جابه‌جایی با کناری", go("s")), ("▬ تمام‌عرض", go("a"))])
        elif at and len(rows[at - 1]) == 1:
            out.append([("▲ کنار دکمهٔ بالایی", go("j"))])
        if sum(map(len, rows)) > 1:
            out.append([("❌ برداشتن از منو", go("h"), STOP)])
    elif hidden:
        out.append([("—— بیرون از منو ——", "la:-")])
        spare = [("➕ " + salesbot.EMOJI.sub("", called(g, k)).strip(), f"lm:{short(k)}:v:{g.version}", BUY) for k in hidden]
        out += [spare[i:i + 2] for i in range(0, len(spare), 2)]
    return page("⚙️ <b>چیدمان کلیدهای اصلی</b>", "منوی مشتری همین شکلی است. روی هر دکمه بزنید تا جایش را عوض کنید." if not chosen else
                box(f"✅ انتخاب‌شده: <b>{esc(called(g, chosen))}</b>") + "\n\nحالا بگویید کجا برود.",
                hint("دکمه‌های ⏸ تا وقتی امکانشان خاموش است، به مشتری نشان داده نمی‌شوند.") if not chosen else ""), out + (
        [[("🔄 برگشت به چیدمان اول", "lr", STOP)]] if g.layout and not chosen else []) + [[("🔙 بازگشت", "la:-")] if chosen else [HOME]]


def layout_move(c, admin, origin, ref, op, seen):
    g = growth.load(c)
    rows, hidden = salesbot.arranged(g)
    k = next((k for k in [*(k for row in rows for k in row), *hidden] if short(k) == ref), None)
    check(k and (op == "v") == (k in hidden), "این دکمه جابه‌جا شده است؛ دوباره بازش کنید.")
    at = next((i for i, row in enumerate(rows) if k in row), 0)
    if op == "v":
        hidden.remove(k)
        rows.append([k])
    elif op == "h":
        check(sum(map(len, rows)) > 1, "منو نمی‌تواند خالی باشد.")
        rows[at].remove(k)
        hidden.append(k)
    elif op in ("u", "d"):
        to = at + (1 if op == "d" else -1)
        check(0 <= to < len(rows))
        rows[at], rows[to] = rows[to], rows[at]
    elif op == "s":
        rows[at].reverse()
    elif op == "a":
        check(len(rows[at]) > 1)
        rows[at].remove(k)
        rows.insert(at + 1, [k])
    elif op == "j":
        check(at and len(rows[at]) == len(rows[at - 1]) == 1)
        rows[at - 1] += rows.pop(at)
    else:
        check(False)
    growth.store(c, admin, seen, layout=[row for row in rows if row], hidden=hidden)
    return layout(c, admin, origin, "-" if op == "h" else ref)


def layout_reset(c, admin, origin):
    save(c, admin, layout=[], hidden=[])
    return layout(c, admin, origin)


# ---- the order of sections and plans in the shop

def ordered(c, group):
    """(resource kind, [(id, title)]) of the sections, or of the plans of one section, as customers see them."""
    if group == "s":
        return "type", [(id, title) for id, title, *_ in catalog(c) if not id.startswith("kind/")]
    found = next((s for s in catalog(c) if short(s[0]) == group), None)
    check(found, "این دسته دیگر در حال فروش نیست.")
    return "plan", [(p["id"], " · ".join(x for x in (p["title"][:28], volume(p) if volume(p) != p["title"] else "", amount(p.get("price", 0))) if x))
                    for p in found[2]]


def order_page(c, admin, origin, group, ref):
    kind, items = ordered(c, group)
    at = next((i for i, (id, _) in enumerate(items) if short(id) == ref), None)
    out = [[(("✅ " if i == at else "💎 ") + title, f"po:{group}:{short(id)}", *([BUY] if i == at else [GO]))] for i, (id, title) in enumerate(items[:40])]
    if at is not None:
        moves = [("▼ پایین", f"pm:{group}:{ref}:d")] * (at < len(items) - 1) + [("▲ بالا", f"pm:{group}:{ref}:u")] * (at > 0)
        out += [moves] if moves else []
    if group == "s":
        # Plans without a section of their own stand under their kind.
        out += [[(f"📋 ترتیب پلن‌های {title[:30]}", f"po:{short(id)}:-", GO)] for id, title, plans, _ in catalog(c)
                if len(plans) > 1 and (at is None or items[at][0] == id)][:20]
    return page("⚙️ <b>ترتیب دسته‌ها</b>" if group == "s" else "⚙️ <b>ترتیب پلن‌ها</b>",
                "مشتری همین ترتیب را می‌بیند. یکی را انتخاب کنید و بالا یا پایین ببرید." if items else box("هنوز دسته‌ای نساخته‌اید.")), out + [
        [("🔙 پلن‌ها", "p") if group == "s" else ("🔙 دسته‌ها", "po:s:-")]]


def order_move(c, admin, origin, group, ref, way):
    kind, items = ordered(c, group)
    ids = [id for id, _ in items]
    at = next((i for i, id in enumerate(ids) if short(id) == ref), None)
    to = -1 if at is None else at + (1 if way == "d" else -1)
    check(way in ("u", "d") and 0 <= to < len(ids), "بیشتر از این جابه‌جا نمی‌شود.")
    ids[at], ids[to] = ids[to], ids[at]
    for i, id in enumerate(ids, 1):
        d = resource(c, kind, id)
        if d.position != i:
            shop.store(c, admin, d.model_copy(update={"position": i}))
    return order_page(c, admin, origin, group, ref)


def labels(c, admin, origin):
    g = growth.load(c)
    buttons = [(salesbot.titled(g, k), "+f:label:" + short(k), GO) for k in salesbot.TITLES]
    return (page("✏️ <b>نام دکمه‌های منو</b>", "دکمه‌ای را که می‌خواهید نامش عوض شود انتخاب کنید.", hint("بخش‌های خاموش هم در این فهرست هستند.")),
            [buttons[i:i + 2] for i in range(0, len(buttons), 2)] + (
        [[("🔄 برگشت همه به نام اول", "lz", STOP)]] if g.labels else []) + [[("🔙 تنظیمات ربات", "tx")]])


def labels_reset(c, admin, origin):
    save(c, admin, labels={})
    return labels(c, admin, origin)


def links(c, admin, origin):
    g = growth.load(c)
    return page("🔗 <b>دکمه‌های اضافه</b>", "برای مشتری در منوی اصلی می‌آیند.",
                box(*(f"▫️ {esc(x['title'])}: {'یک لینک باز می‌کند' if x['kind'] == 'url' else 'یک متن نشان می‌دهد'}" for x in g.links)), hint("برای حذف، روی دکمه بزنید.") if g.links else ""), [
        [("🗑 " + salesbot.EMOJI.sub("", x["title"]).strip(), "lq:" + short(x["id"]), STOP)] for x in g.links] + (
        [[("➕ دکمهٔ تازه", "+f:link", BUY)]] if len(g.links) < 10 else []) + [[HOME]]


def link_ask(c, admin, origin, ref):
    x = pick(growth.load(c).links, ref)
    return page("🗑 <b>حذف دکمه</b>", box(f"<b>{esc(x['title'])}</b>", esc(x["value"][:500])), "حذف شود؟"), [
        [("✅ بله، حذف کن", "lx:" + ref, STOP)], [("🔙 بازگشت", "lk")]]


def link_drop(c, admin, origin, ref):
    x = pick(growth.load(c).links, ref)
    save(c, admin, links=[y for y in growth.load(c).links if y["id"] != x["id"]])
    return links(c, admin, origin)


# ---- the price list in the channel

def price_list(c):
    out, room, some = ["🛒 <b>لیست قیمت فونیکس وریفای</b>"], 3400, False
    for _, title, plans, _ in catalog(c):
        lines = []
        for p in plans:
            about = " · ".join(x for x in (volume(p), term(p)) if x and x != p["title"])
            line = f"▫️ {esc(p['title'])}{' · ' + about if about else ''}: <b>{amount(p.get('price', 0))}</b>"
            room -= len(line) + 1
            if room < 0:
                break
            lines.append(line)
        if lines:
            some = True
            out.append(f"💎 <b>{esc(title)}</b>\n" + box(*lines))
        if room < 0:
            out.append("…")
            break
    return page(*out, hint("برای خرید، دکمهٔ زیر را بزنید.")), some


def prices(c, admin, origin):
    text, some = price_list(c)
    check(some, "پلنی در حال فروش نیست.")
    channel = growth.load(c).channel
    if not channel:
        return page("📣 <b>لیست قیمت در کانال</b>", box("هنوز کانالی ثبت نشده است."), "اول کانال فروشگاه را ثبت کنید؛ ربات باید مدیر آن باشد."), [
            [("✏️ ثبت کانال", "+f:channel", GO)], [HOME]]
    return page(f"📣 این متن در کانال <b>{esc(channel)}</b> گذاشته شود؟", "———", text), [
        [("✅ بله، بفرست", f"pg:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "h", STOP)]]


def prices_send(c, admin, nonce, later, to):
    import bots
    from telegram import Unavailable

    channel, (text, some) = growth.load(c).channel, price_list(c)
    check(channel and some)
    once(c, nonce)
    row = bots.get(c, "sales")
    shop.audit(c, admin, "prices", channel)

    def post():
        try:
            bots.post(row, channel, (text, [[("🛒 خرید از ربات", "https://t.me/" + row["username"], BUY)]]))
            done = page("✅ <b>لیست قیمت در کانال گذاشته شد</b>", box(f"📣 کانال: <b>{esc(channel)}</b>"))
        except Unavailable:
            done = salesbot.oops("تلگرام نپذیرفت؛ ربات باید در کانال مدیر باشد و اجازهٔ ارسال پیام داشته باشد.")
        try:
            bots.deliver(row, to, (done, [[HOME]]))
        except Unavailable:
            pass

    later.append(post)
    return page("⏳ <b>در حال ارسال به کانال…</b>", "نتیجه همین‌جا می‌آید."), [[HOME]]


# ---- answers

ASK = {
    "reply": ("✏️ <b>پاسخ به تیکت</b>\n\nپاسخ خود را بنویسید یا عکس بفرستید؛ در ربات به مشتری می‌رسد.", "متن پاسخ"),
    "helper": ("👥 <b>افزودن همکار</b>\n\nشناسهٔ عددی تلگرام همکار و نامش را با فاصله بنویسید؛ مثلاً <b>123456789 علی</b>\n\n<i>همکار باید یک بار ربات را Start کرده باشد.</i>", "شناسه و نام"),
    "report": ("📊 <b>ثبت کانال گزارش</b>\n\nاول ربات فروش را مدیر کانال کنید، بعد آیدی کانال را بنویسید: ‎@mychannel یا برای کانال خصوصی شناسهٔ عددی‌اش که با ‎-100 شروع می‌شود.", "@channel"),
    "gift": ("💰 <b>هدیه به کیف پول همه</b>\n\nبه هر کاربر چند تومان هدیه داده شود؟ فقط عدد بنویسید.", "مبلغ به تومان"),
    "coupon": ("🎁 <b>ساخت کد تخفیف</b>\n\nکد، درصد، تعداد کل و سقف هر نفر را با فاصله بنویسید؛ مثلاً <b>YALDA 20 100 1</b>\n\n<i>سقف هر نفر را ننویسید، یعنی بدون سقف.</i>", "YALDA 20 100 1"),
    "welcome": ("👋 <b>متن خوش‌آمد</b>\n\nمتن را بنویسید (تا 600 حرف). هرجا {name} بگذارید، نام مشتری می‌آید.\n\n<i>برای برگشت به متن اول، فقط - بنویسید.</i>", "متن خوش‌آمد"),
    "terms": ("📋 <b>متن قوانین</b>\n\nقوانین فروشگاه را بنویسید (تا 2000 حرف).\n\n<i>برای حذف، فقط - بنویسید.</i>", "متن قوانین"),
    "label": ("✏️ <b>تغییر نام دکمه</b>\n\nنام تازه را بنویسید (تا 40 حرف).\n\n<i>برای برگشت به نام اول، فقط - بنویسید.</i>", "نام دکمه"),
    "link": ("🔗 <b>دکمهٔ تازه</b>\n\nخط اول نام دکمه را بنویسید و از خط دوم لینک یا متنی را که باز می‌کند.", "نام دکمه، بعد لینک یا متن"),
}


def label_of(ref):
    return next((k for k in salesbot.TITLES if short(k) == ref), None)


def about(c, kind, ref):
    """The line above a question: whom or what it is about."""
    if kind == "reply":
        return f"💬 <b>{name(c, one(c, ref)['uid'])}</b>"
    if kind == "label":
        k = label_of(ref)
        check(k)
        return f"<b>{esc(salesbot.titled(growth.load(c), k))}</b>"
    return ""


def replied(c, admin, ref, text, photo=None):
    club.answer(c, admin, one(c, ref), text, photo)
    m = c.execute("SELECT peer,alerts FROM member WHERE id=?", (one(c, ref)["uid"],)).fetchone()
    return (page("✅ <b>پاسخ فرستاده شد</b>", "همین حالا در تلگرام به مشتری می‌رسد.") if m["peer"] and m["alerts"] else
            page("✅ <b>پاسخ ثبت شد</b>", "ربات این کاربر وصل نیست یا اعلانش خاموش است؛ پاسخ را در سایت می‌بیند.")), [
        [("💬 دیدن گفتگو", "tv:" + ref, GO)], [("🔙 تیکت‌ها", "tl")]]


def answered(c, admin, origin, kind, ref, text):
    from adminbot import number

    if kind == "reply":
        return replied(c, admin, ref, text)
    if kind == "helper":
        import bots

        typed = re.fullmatch(r"([1-9][0-9]{4,15})\s+(.{1,40})", text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
        check(typed, "اول شناسهٔ عددی و بعد نام را بنویسید؛ مثلاً 123456789 علی")
        check(typed[1] != bots.sales(c)[2], "این شناسهٔ خودتان است.")
        g = growth.load(c)
        check(len(g.helpers) < 10, "حداکثر 10 همکار می‌توانید داشته باشید.")
        save(c, admin, helpers={**g.helpers, typed[1]: typed[2].strip()})
        shown, rows = helper(c, admin, origin, typed[1])
        return page("✅ همکار اضافه شد؛ با /start منوی خودش را می‌بیند.", shown), rows
    if kind == "report":
        import bots
        from telegram import Unavailable

        to = text.strip()
        if not re.fullmatch(r"-100[0-9]{5,13}", to):
            to = "@" + re.sub(r"^(https?://)?(t\.me/)?@?", "", to).strip("/")
        save(c, admin, report=to)
        try:
            bots.post(bots.get(c, "sales"), to, ("✅ گزارش‌های فونیکس وریفای در این کانال نوشته می‌شود.", []))
        except (Unavailable, ValueError, TypeError):
            check(False, "ربات نتوانست در این کانال بنویسد؛ باید مدیر آن باشد و اجازهٔ ارسال پیام داشته باشد.")
        return reports(c, admin, origin)
    if kind == "gift":
        value, people = number(text), len(crowd(c, "all"))
        check(0 < value <= 10**9, "مبلغ معتبر نیست.")
        check(people, "هنوز کاربری ندارید.")
        return page("💰 <b>هدیه به کیف پول همه</b>", box(f"👥 گیرنده: <b>{people}</b> کاربر", f"💰 هر نفر: <b>{value:,} تومان</b>",
                    f"🧾 جمع کل: <b>{value * people:,} تومان</b>"), "اضافه شود؟"), [
            [("✅ بله، هدیه بده", f"gc:{value}:{secrets.token_hex(4)}", BUY)], [("❌ انصراف", "h", STOP)]]
    if kind == "coupon":
        return coupon(c, admin, origin, short(club.coupon(c, admin, text)))
    clear = text == "-"
    if kind in ("welcome", "terms"):
        check(clear or len(text) <= (600 if kind == "welcome" else 2000), "متن بلندتر از حد مجاز است.")
        save(c, admin, **{kind: "" if clear else text})
        return texts(c, admin, origin)
    if kind == "label":
        k, now_named = label_of(ref), growth.load(c).labels
        check(k)
        check(clear or len(text) <= 40 and "\n" not in text, "نام دکمه باید یک خط و حداکثر 40 حرف باشد.")
        save(c, admin, labels={**{x: y for x, y in now_named.items() if x != k}, **({} if clear else {k: text})})
        return labels(c, admin, origin)
    title, value = club.link_of(text)
    if not salesbot.EMOJI.match(title):
        title = "🔗 " + title
    save(c, admin, links=growth.load(c).links + [
        {"id": secrets.token_hex(4), "title": title, "value": value, "kind": "url" if club.is_url(value) else "text"}])
    return links(c, admin, origin)


ROUTES = {"tl": (tickets, 0), "tv": (ticket, 1), "tq": (ticket_close, 1), "hp": (helpers, 0), "ht": (helper, 1), "hc": (helper_turn, 3), "hq": (helper_ask, 1), "hx": (helper_drop, 1),
          "rc": (reports, 0), "rx": (reports_off, 0), "rd": (reports_daily, 0), "fi": (finance, 0), "tt": (top_lists, 0), "ly": (layout, 0), "la": (layout, 1), "lm": (layout_move, 3), "lr": (layout_reset, 0),
          "po": (order_page, 2), "pm": (order_move, 3), "cp": (coupon_list, 0), "cv": (coupon, 1),
          "cs": (coupon_switch, 2), "gc": (credit_all, 2), "gf": (service_gift, 0), "gq": (gift_ask, 1), "gd": (gift_done, 1),
          "ta": (trial_all, 0), "ty": (trial_free, 1), "to": (trial_one, 1), "ga": (agent, 1), "gs": (agent_set, 2), "tp": (tops, 1),
          "qu": (unpaid, 0), "tx": (texts, 0), "lb": (labels, 0), "lz": (labels_reset, 0), "lk": (links, 0), "lq": (link_ask, 1),
          "lx": (link_drop, 1), "pl": (prices, 0)}
LATER = {"pg": (prices_send, 1)}
