"""The customer's screens for perks.py and partner.py: giving one's number, the list of codes,
paying only what the wallet lacks, another server, and what a reseller has to look after."""
import json
import re
import secrets
import growth
import nodes
import partner
import perks
import selling
import shop
from carebot import afterwards, fresh
from salesbot import (BUY, GO, HOME, STOP, amount, box, coded, days_left, destination, esc, fingerprint, hint, jalali, methods,
                      oops, order, own, page, pick, question, renewals, service, shelf, short, state)
from shop import check, now

DAY = 86400


# ---- the number behind the account

def phone_ask(c, why=""):
    """A real keyboard, the only one on which Telegram offers somebody's own number."""
    return page(oops(why) if why else "", "👤 <b>تأیید شماره</b>", "برای استفاده از ربات، یک بار شمارهٔ همین تلگرام را بفرستید.",
                box("👇 دکمهٔ پایین صفحه را بزنید؛ لازم نیست چیزی بنویسید."),
                hint("فقط شمارهٔ ایران پذیرفته می‌شود." if growth.load(c).phone_iran else "شماره فقط برای پشتیبانی نگه داشته می‌شود.")), {
        "keyboard": [[{"text": "ارسال شمارهٔ من", "request_contact": True}]], "resize_keyboard": True, "one_time_keyboard": True}


def phoned(c, uid, contact, sender):
    """The answer to that; the front page follows it, for a message cannot hold both keyboards."""
    from fastapi import HTTPException

    try:
        perks.verify(c, uid, contact, sender)
    except HTTPException as error:
        return phone_ask(c, str(error.detail))
    return "✅ <b>شمارهٔ شما تأیید شد</b>", {"remove_keyboard": True}


# ---- codes the owner shows to everybody

def public(c, uid):
    out = []
    for x in selling.codes(c) if growth.load(c).code_list else []:
        spent = c.execute("SELECT count(*) FROM sale WHERE coupon=? AND state IN ('quoted','pending_review','approved','revoked')", (x["id"],)).fetchone()[0]
        if x.get("public") and spent < x["limit"] and not shop.coupon_refused(c, uid, x):
            out.append(x)
    return out


def codes(c, uid, origin):
    rows = public(c, uid)[:20]
    return page("🎁 <b>کدهای تخفیف</b>", box(*(f"🎁 <code>{esc(x['id'])}</code>: <b>{x['percent']}%</b> تخفیف" for x in rows)) or box("الان کدی برای شما نیست."),
                hint("کد را کپی کنید و در صفحهٔ خرید، «کد تخفیف دارم» را بزنید.") if rows else ""), [
        [(f"📋 کپی {x['id']}"[:60], "copy:" + x["id"], GO)] for x in rows] + [[("🛒 خرید سرویس", "b", BUY)], [HOME]]


# ---- the wallet first, the rest another way

def wanted(c, uid, ref, on, seen):
    """(plan, service, code, price) of an order page, unless it has changed since."""
    s = pick(own(c, uid), on) if on != "-" else None
    p = pick(renewals(c, s)[1] if s else [p for _, _, items, _ in shelf(c, uid) for p in items], ref)
    percent, _, code = selling.best(c, uid, p, s and s["id"], coded(c, seen[6:]))
    check(fingerprint(p, percent) == seen[:6], "این پلن همین حالا تغییر کرد؛ دوباره از «خرید سرویس» انتخاب کنید.")
    return p, s, code, p.get("price", 0) - growth.off(p.get("price", 0), percent)


def rest_ask(c, uid, origin, ref, on, seen, nonce):
    check(growth.load(c).mix, "پرداخت ترکیبی فعلاً فعال نیست.")
    p, _, _, price = wanted(c, uid, ref, on, seen)
    balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    check(0 < balance < price, "موجودی کیف پول تغییر کرده است؛ دوباره انتخاب کنید.")
    missing = max(price - balance, shop.LEAST)
    more = missing - (price - balance)
    return page("💰 <b>بخشی از کیف پول، بقیه از راه دیگر</b>", box(
        f"💎 پلن: <b>{esc(p['title'])}</b>", f"💳 قیمت: <b>{amount(price)}</b>", f"💰 از کیف پول: <b>{amount(price - missing + more)}</b>",
        f"➕ پرداخت شما: <b>{amount(missing)}</b>"), "بعد از تأیید پرداخت، پلن خودکار خریده می‌شود.",
        f"▫️ کمترین پرداخت {amount(shop.LEAST)} است؛ {amount(more)} در کیف پول می‌ماند." if more else "", "👇 بقیه را از کدام راه می‌پردازید؟"), methods(
        c, f"my:{ref}:{on}:{{}}:{seen}:{nonce}", uid, plan=p) + [[("🔙 بازگشت", f"p:{ref}:{on}")]]


def rest_pay(c, uid, origin, ref, on, method, dest, seen, nonce):
    idem = f"telegram/{nonce}/rest/{method}/{dest}"
    done = c.execute("SELECT id FROM sale WHERE uid=? AND idem=?", (uid, idem)).fetchone()
    if not done:
        p, s, code, price = wanted(c, uid, ref, on, seen)
        kind, target = destination(c, method, dest)
        check(kind != "wallet")
        done = {"id": perks.rest(c, uid, p, s and s["id"], code, price, kind, target, idem)}
    return order(c, uid, origin, short(done["id"]))


# ---- a gateway asked again

def gate_check(c, uid, origin, ref, later):
    import gateways

    id = pick(c.execute("SELECT id FROM sale WHERE uid=? AND method='gateway' ORDER BY created DESC", (uid,)), ref)["id"]
    if not selling.tries(c, uid, "gate", 60):
        return oops("همین حالا چند بار بررسی کردیم؛ کمی بعد دوباره بزنید."), [[HOME]]
    return afterwards(c, uid, later, lambda: gateways.settle(id), lambda c, _: order(c, uid, origin, ref))


# ---- another server

def is_agent(c, uid):
    return c.execute("SELECT agent FROM member WHERE id=?", (uid,)).fetchone()[0]


def move_look(c, uid, origin, ref, later):
    from wui import client_for

    g, s = growth.load(c), pick(own(c, uid), ref)
    at = perks.movable(c, g, s)
    check(at, "تغییر سرور برای این سرویس در دسترس نیست.")
    left, back = perks.soon(g, s), [("🔙 بازگشت", "v:" + ref)]
    check(not left, f"این سرویس را تازه جابه‌جا کرده‌اید؛ {left} دقیقه دیگر دوباره می‌توانید.")
    client, allowed = client_for(c, at[0]), perks.sold_on(c, at[0], is_agent(c, uid))

    def shown(c, found):
        rows, here = [(id, nodes.called(c, at[0], id, name)) for id, name in found[0]], found[1]
        other = [x for x in rows if x[0] not in here]
        if len(here) > 1:  # Moving would leave it only one of them.
            return page("🔄 <b>تغییر سرور</b>", box("این سرویس همین حالا روی چند سرور کار می‌کند؛ در برنامه، سرور دیگری را انتخاب کنید.")), [back]
        if not other:
            return page("🔄 <b>تغییر سرور</b>", box("سرور دیگری برای جابه‌جایی نیست.")), [back]
        return page("🔄 <b>تغییر سرور</b>", box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>", *(f"✅ الان: <b>{esc(name)}</b>" for id, name in rows if id in here)),
                    "سرور یا پروتکل تازه را انتخاب کنید. حجم و زمان عوض نمی‌شود.", "⚠️ فایل قبلی از کار می‌افتد؛ بعد از تغییر، فایل تازه را از همان لینک بگیرید."), [
            [(f"🖥 {name[:40]}", f"lg:{ref}:{id}:{secrets.token_hex(4)}", GO)] for id, name in other[:40]] + [back]

    return afterwards(c, uid, later, lambda: perks.choices(client, at[1], allowed), shown)


def move_do(c, uid, origin, ref, tunnel, nonce, later):
    import live
    from database import conn
    from wui import client_for

    g, s = growth.load(c), pick(own(c, uid), ref)
    at = perks.movable(c, g, s)
    check(at and tunnel.isdecimal(), "تغییر سرور برای این سرویس در دسترس نیست.")
    fresh(c, uid, nonce)
    # Claimed first: a second press while the panel answers must not move it again.
    check(c.execute("UPDATE service SET moved=? WHERE id=? AND moved<=?", (now(), s["id"], now() - g.move_minutes * 60)).rowcount,
          "این سرویس را تازه جابه‌جا کرده‌اید؛ کمی بعد دوباره بزنید.")
    client, allowed = client_for(c, at[0]), perks.sold_on(c, at[0], is_agent(c, uid))

    def work():
        try:
            perks.move(client, at[1], int(tunnel), allowed)
        except Exception:
            with conn(True) as c:
                c.execute("UPDATE service SET moved=? WHERE id=?", (s["moved"], s["id"]))
            raise
        live.forget("wui:" + at[0], at[1])
        with conn(True) as c:
            c.execute("UPDATE service SET place=? WHERE id=?", (int(tunnel), s["id"]))
            shop.audit(c, uid, "move", s["id"])

    return afterwards(c, uid, later, work, lambda c, _: (
        page("✅ <b>سرور عوض شد</b>", "لینکتان همان است؛ بازش کنید و فایل یا QR تازه را بردارید."),
        [[("🔗 لینک اتصال و QR", f"L:{ref}:0", BUY)], [("📦 سرویس", "v:" + ref, GO)], [HOME]]))


# ---- what a reseller looks after

def desk(c, uid):
    """The lines and buttons a reseller has on the page of reselling."""
    g, m = growth.load(c), partner.terms(c, uid)
    count = lambda since: c.execute(f"SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved' AND paid>=? AND {growth.PAID}", (uid, since)).fetchone()
    today, month = count(now() - DAY), count(now() - 30 * DAY)
    mine = own(c, uid)
    most = partner.line(c, uid, g, m)
    names = {r["id"]: json.loads(r["body"])["title"] for r in c.execute("SELECT id,body FROM resource WHERE kind='type'")}
    percents = [f"▫️ {esc(names[k])}: <b>{v}%</b>" for k, v in json.loads(m["percents"]).items() if k in names]
    parts = [box(f"📅 24 ساعت: <b>{today[0]}</b> خرید · {int(today[1]):,} تومان", f"📅 30 روز: <b>{month[0]}</b> خرید · {int(month[1]):,} تومان",
                 f"📦 کانفیگ فعال: <b>{sum(state(s)[0] == '🟢' for s in mine)}</b> از {len(mine)}", head="📊 کارکرد شما"),
             box(*percents, head="🎁 تخفیف هر دسته") if percents else ""]
    if most or m["debt"]:
        end = m["owes"] + g.lend_days * DAY
        parts.append(box(f"💳 سقف: <b>{most:,} تومان</b>", f"🧾 بدهی: <b>{m['debt']:,} تومان</b>",
                         (f"📅 مهلت: <b>{jalali(end)}</b>" if end > now() else "🔴 مهلت پرداخت گذشته است") if m["debt"] else "", head="💰 خرید اعتباری"))
    rows = [[("🔎 جستجوی کانفیگ‌ها", "+as", GO)], [("✏️ پیشوند نام", "+ap", GO), ("✏️ پسوند نام", "+az", GO)]]
    if m["debt"]:
        rows.insert(0, [("💳 پرداخت بدهی", f"e:{max(m['debt'] - m['balance'], g.fill_min)}", BUY)])
    return parts, rows


def seek_ask(c, uid, origin):
    return question("seek", "🔎 <b>جستجوی کانفیگ</b>", "بخشی از نام یا لینک کانفیگ خودتان را بنویسید."), "نام یا لینک"


def sought(c, uid, origin, text):
    import club

    if not selling.tries(c, uid, "seek", 60):
        return oops("چند بار جستجو کرده‌اید؛ کمی بعد دوباره بزنید."), [[HOME]]
    again = [[("🔎 جستجوی دیگر", "+as", GO)], [("📦 سرویس‌های من", "s", GO)], [HOME]]
    if "://" in text:
        found = club.find_link(c, text)
        rows = [found] if found and found["uid"] == uid else []
    else:
        rows = [s for s in own(c, uid) if text.strip().lower() in f"{s['label']} {s['title']}".lower()][:30]
    return page("🔎 <b>نتیجهٔ جستجو</b>", box(f"📦 پیدا شد: <b>{len(rows)}</b>") if rows else box("چیزی پیدا نشد.")), [
        [(f"{state(s)[0]} {s['label'] or s['title']}"[:60], "v:" + short(s["id"]))] for s in rows] + again


def naming(field, called, where):
    """(the question, what is done with its answer) for the beginning or the end of a reseller's names."""
    def ask(c, uid, origin):
        m = partner.terms(c, uid)
        check(m["agent"], "این بخش برای همکاران فروش است.")
        return question(field, f"✏️ <b>{called} نام کانفیگ‌ها</b>", box(f"▫️ الان: <b>{esc(m[field]) or 'ندارد'}</b>"),
                        f"2 تا 12 حرف انگلیسی یا عدد بنویسید تا {where} نام کانفیگ‌های تازهٔ شما بیاید.", hint("برای حذف، فقط - بنویسید.")), "مثلاً alishop"

    return ask, lambda c, uid, origin, text: named(c, uid, origin, field, text)


def named(c, uid, origin, field, text):
    from clubbot import agent

    check(partner.terms(c, uid)["agent"], "این بخش برای همکاران فروش است.")
    text = "" if text.strip() == "-" else text.strip()
    check(re.fullmatch("([A-Za-z0-9]{2,12})?", text), "فقط 2 تا 12 حرف انگلیسی یا عدد بنویسید.")
    c.execute(f"UPDATE member SET {field}=? WHERE id=?", (text, uid))
    shown, rows = agent(c, uid, origin)
    return page("✅ ذخیره شد.", shown), rows


prefix_ask, prefixed = naming("prefix", "پیشوند", "اول")
suffix_ask, suffixed = naming("suffix", "پسوند", "آخر")

ROUTES = {"dc": (codes, 0), "mx": (rest_ask, 4), "my": (rest_pay, 6), "as": (seek_ask, 0), "ap": (prefix_ask, 0), "az": (suffix_ask, 0)}
LATER = {"gk": (gate_check, 1), "lc": (move_look, 1), "lg": (move_do, 3)}
