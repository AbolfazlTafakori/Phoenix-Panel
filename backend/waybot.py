"""The owner's pages for each card and coin, the order of the ways to pay, and what belongs to
one plan: its cards, who bought it, and its end. Also the plans of a trial and the faces of the dice."""
import json
import re
import secrets
import chains
import growth
import salesbot
import shop
from adminbot import name, plan_rows, resource
from salesbot import BUY, GO, STOP, box, esc, hint, onoff, page, pick, short, state
from shop import check
from storebot import digits

PAGE = 10


# ---- a card or a coin

def every(c, kind=None):
    """All of them, as customers see them in order."""
    rows = [shop.Resource(**dict(json.loads(r["body"]), kind=r["kind"], id=r["id"], enabled=bool(r["enabled"])))
            for r in c.execute("SELECT * FROM resource WHERE kind IN ('card','crypto')")]
    return sorted((d for d in rows if kind in (None, d.kind)), key=lambda d: (d.kind, d.position, d.id))


def at(c, ref, seen=None):
    d = next((d for d in every(c) if short(d.id) == ref), None)
    check(d, "این گزینه دیگر در دسترس نیست.")
    check(seen in (None, str(d.version)), "این روش در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    return d


def way(c, admin, origin, ref):
    d = at(c, ref)
    turn = lambda what: f"wt:{ref}:{what}:{d.version}"
    plans = [p["title"] for p in plan_rows(c) if d.id in p.get("cards", [])]
    known = d.kind == "crypto" and d.coin
    return page(f"{'💳' if d.kind == 'card' else '🪙'} <b>{esc(d.title)}</b>", box(
        f"🔑 مقصد: <code>{esc(d.destination)}</code>", f"🌐 شبکه: <b>{esc(d.network)}</b>" if d.kind == "crypto" else "",
        f"💰 نرخ: <b>{'زنده' if d.live else f'{d.price:,} تومان'}</b>" if known else "",
        f"🎁 کش‌بک شارژ: <b>{f'{d.cashback}% از {d.cashback_min:,} تومان به بالا' if d.cashback else 'مثل بقیهٔ روش‌ها'}</b>",
        f"💎 کارت اختصاصی: <b>{esc('، '.join(plans))[:300]}</b>" if plans else "", head="تنظیم فعلی")), [
        [("⏸ خاموش کردن", turn("enabled"), STOP) if d.enabled else ("🟢 روشن کردن", turn("enabled"), BUY)],
        [onoff(d.buy, turn("buy")), ("🛒 برای خرید", turn("buy"))], [onoff(d.fill, turn("fill")), ("💰 برای شارژ کیف پول", turn("fill"))],
        *([[onoff(d.verify, turn("verify")), ("🔄 تأیید خودکار تراکنش", turn("verify"))]] if known else []),
        [("✏️ تغییر شمارهٔ کارت" if d.kind == "card" else "✏️ تغییر آدرس کیف پول", "+f:wdest:" + ref, GO)],
        [("🎁 کش‌بک", "+f:wcash:" + ref)] + ([("✏️ نام", "+f:wname:" + ref)] if d.kind == "card" else []),
        *([[("▲ یک ردیف بالاتر", f"wu:{ref}:{d.version}")]] if d.kind == "card" else []),
        [("🗑 حذف", "wx:" + ref, STOP)], [("🔙 روش‌های پرداخت", "gw")]]


def way_turn(c, admin, origin, ref, what, seen):
    d = at(c, ref, seen)
    check(what in ("enabled", "buy", "fill") or what == "verify" and d.kind == "crypto" and d.coin)
    if what == "enabled":
        priced(c, d)
    shop.store(c, admin, d.model_copy(update={what: not getattr(d, what)}))
    return way(c, admin, origin, ref)


def priced(c, d):
    """A coin that is off has no fresh price, and without one it cannot be turned on."""
    if d.kind == "crypto" and d.coin and d.live and not d.enabled and not chains.rate(c, d.model_dump(), shop.now()):
        chains.keep(c, chains.prices(), shop.now())


def coins(c, admin, origin):
    return page("🪙 <b>افزودن رمزارز</b>", "کدام ارز و شبکه؟ بعد فقط آدرس کیف پول خودتان را می‌فرستید.",
                hint("قیمت با نرخ زنده حساب می‌شود.")), [
        [(f"🪙 {x['title']} · {x['network']}", "+f:coin:" + short(k), GO)] for k, x in chains.COINS.items()] + [[("🔙 روش‌های پرداخت", "gw")]]


def coin_of(ref):
    k = next((k for k in chains.COINS if short(k) == ref), None)
    check(k, "این رمزارز شناخته نشد.")
    return k


def way_up(c, admin, origin, ref, seen):
    from storebot import ways

    d = at(c, ref, seen)
    rows = every(c, d.kind)
    i = [x.id for x in rows].index(d.id)
    if i:
        rows[i - 1], rows[i] = rows[i], rows[i - 1]
        for n, x in enumerate(rows):
            if x.position != n:
                shop.store(c, admin, x.model_copy(update={"position": n}))
    return ways(c, admin, origin)


def way_ask(c, admin, origin, ref):
    d = at(c, ref)
    return page("🗑 <b>حذف روش پرداخت</b>", box(f"💳 <b>{esc(d.title)}</b>", f"🔑 <code>{esc(d.destination)}</code>"),
                "برای همیشه حذف می‌شود. اگر فقط موقتاً لازمش ندارید، خاموشش کنید. حذف شود؟"), [
        [("❌ بله، حذف کن", f"wy:{ref}:{d.version}", STOP)], [("🔙 بازگشت", "wa:" + ref)]]


def way_drop(c, admin, origin, ref, seen):
    from storebot import ways

    d = at(c, ref, seen)
    # The order keeps the destination it was given, so that is what tells whose it is.
    check(not any(json.loads(r[0]).get("destination", {}).get("id") == d.id for r in c.execute(
        "SELECT snapshot FROM sale WHERE method=? AND state IN ('quoted','pending_review')", (d.kind,))),
          "سفارشی با همین روش هنوز باز است؛ خاموشش کنید و بعد از تمام شدن آن حذفش کنید.")
    for p in plan_rows(c):
        if d.id in p.get("cards", []):
            check(len(p["cards"]) > 1, f"این تنها کارت پلن «{p['title']}» است؛ اول کارت آن پلن را عوض کنید.")
            plan = resource(c, "plan", p["id"])
            shop.store(c, admin, plan.model_copy(update={"cards": [x for x in plan.cards if x != d.id]}))
    c.execute("DELETE FROM resource WHERE kind=? AND id=?", (d.kind, d.id))
    shop.audit(c, admin, d.kind, d.id)
    return ways(c, admin, origin)


# ---- which way comes first

def order(c, admin, origin):
    g = growth.load(c)
    return page("⚙️ <b>ترتیب روش‌های پرداخت</b>", "روی هر کدام بزنید تا یک ردیف بالاتر برود.", hint("اولین روش، دکمهٔ سبز مشتری است.")), [
        [(salesbot.WAYS[k] + " ▲" * bool(i), f"wm:{k}:{g.version}")] for i, k in enumerate(salesbot.way_order(g))] + [[("🔙 روش‌های پرداخت", "gw")]]


def move(c, admin, origin, key, seen):
    rows = salesbot.way_order(growth.load(c))
    check(key in rows)
    i = rows.index(key)
    if i:
        rows[i - 1], rows[i] = rows[i], rows[i - 1]
        growth.store(c, admin, seen, ways=rows)
    return order(c, admin, origin)


# ---- the cards one plan is paid to

def the_plan(c, ref, seen=None):
    d = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    check(seen in (None, str(d.version)), "این پلن در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    return d


def cards(c, admin, origin, ref):
    d, rows = the_plan(c, ref), every(c, "card")
    return page("💳 <b>کارت‌های این پلن</b>", box(f"💎 پلن: <b>{esc(d.title)}</b>", f"💳 پرداخت به: <b>{f'{len(d.cards)} کارت انتخابی' if d.cards else 'همهٔ کارت‌ها'}</b>"),
                "اگر کارتی انتخاب کنید، این پلن فقط با همان کارت پرداخت می‌شود." if rows else "هنوز کارتی ثبت نکرده‌اید."), [
        [onoff(x.id in d.cards, f"pt:{ref}:{short(x.id)}:{d.version}"), (f"💳 {x.title[:22]} · {x.destination[-4:]}", f"pt:{ref}:{short(x.id)}:{d.version}")] for x in rows] + [
        [("🔙 بازگشت", "pq:" + ref)]]


def card_turn(c, admin, origin, ref, card, seen):
    d, x = the_plan(c, ref, seen), at(c, card)
    check(x.kind == "card")
    shop.store(c, admin, d.model_copy(update={"cards": [y for y in d.cards if y != x.id] if x.id in d.cards else [*d.cards, x.id]}))
    return cards(c, admin, origin, ref)


# ---- who has bought a plan

def sold(c, admin, origin, ref, at_):
    p, skip = pick(plan_rows(c), ref), int(at_) if at_.isdecimal() and len(at_) < 6 else 0
    rows = list(c.execute("""SELECT s.*,max(sale.paid) last FROM service s JOIN sale ON sale.service_id=s.id
        WHERE s.archived=0 AND sale.state='approved' AND sale.snapshot LIKE ? GROUP BY s.id ORDER BY last DESC,s.id LIMIT ? OFFSET ?""",
                          (f'%"id": "{p["id"]}"%', PAGE + 1, skip)))
    turn = [("🔙 قبلی", f"ps:{ref}:{max(0, skip - PAGE)}")] * bool(skip) + [("▶️ بعدی", f"ps:{ref}:{skip + PAGE}")] * (len(rows) > PAGE)
    return page("📦 <b>اکانت‌های این پلن</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>"), "" if rows else "هنوز اکانتی از این پلن نیست."), [
        [(f"{state(s)[0]} {name(c, s['uid'])[:24]} · {(s['label'] or s['title'])[:24]}", "v:" + short(s["id"]))] for s in rows[:PAGE]] + (
        [turn] if turn else []) + [[("🔙 بازگشت", "pq:" + ref)]]


# ---- the end of a plan

def plan_ask(c, admin, origin, ref):
    d = the_plan(c, ref)
    return page("🗑 <b>حذف پلن</b>", box(f"💎 پلن: <b>{esc(d.title)}</b>"),
                "پلن برای همیشه حذف می‌شود. سرویس‌هایی که فروخته‌اید سر جایشان می‌مانند، ولی دیگر با این پلن تمدید نمی‌شوند.\n\nحذف شود؟"), [
        [("❌ بله، حذف کن", f"py:{ref}:{d.version}", STOP)], [("🔙 بازگشت", "pq:" + ref)]]


def plan_drop(c, admin, origin, ref, seen):
    from adminbot import plans

    d, g = the_plan(c, ref, seen), growth.load(c)
    check(d.id not in (g.trial_plan, g.custom_plan, g.drip_plan, *g.trial_more), "این پلن، پایهٔ اکانت تست، اکانت خودکار یا پلن دلخواه است؛ اول آنجا پلن دیگری انتخاب کنید.")
    check(not c.execute("""SELECT 1 FROM sale WHERE snapshot LIKE ? AND (state IN ('quoted','pending_review') OR state='approved' AND delivery<>'delivered')""",
                        (f'%"id": "{d.id}"%',)).fetchone(), "سفارشی از این پلن هنوز باز است؛ اول آن را تمام کنید یا فقط پلن را خاموش کنید.")
    check(not c.execute("SELECT 1 FROM stock WHERE plan=? AND allocated IS NULL", (d.id,)).fetchone(), "این پلن کانفیگ آمادهٔ فروش‌نرفته دارد؛ اول آن‌ها را بردارید.")
    c.execute("DELETE FROM wui_plan WHERE plan=?", (d.id,))
    c.execute("DELETE FROM resource WHERE kind='plan' AND id=?", (d.id,))
    shop.audit(c, admin, "plan", d.id)
    return plans(c, admin, origin)


# ---- more than one plan to try

def tries(c, admin, origin):
    g = growth.load(c)
    rows = sorted((p for p in plan_rows(c) if p["category"] == "config" and p["id"] != g.trial_plan), key=lambda p: (p["id"] not in g.trial_more, bool(p["on"])))
    return page("🎁 <b>پلن‌های تست بیشتر</b>", "مشتری بین پلن تست اصلی و این‌ها انتخاب می‌کند؛ مثلاً یکی برای هر سرور.",
                hint("سهم هر نفر برای همه روی هم است، مگر «سهم جدا برای هر پلن» را روشن کنید.")), [
        [onoff(p["id"] in g.trial_more, f"tn:{short(p['id'])}:{g.version}"), (f"💎 {p['title'][:40]}", f"tn:{short(p['id'])}:{g.version}")] for p in rows[:40]] + [
        [("🔙 بازگشت", "E:trial")]]


def tries_turn(c, admin, origin, ref, seen):
    g, id = growth.load(c), pick([p for p in plan_rows(c) if p["category"] == "config"], ref)["id"]
    check(id != g.trial_plan)
    more = [x for x in g.trial_more if x != id] if id in g.trial_more else [*g.trial_more, id]
    check(len(more) <= 8, "حداکثر 8 پلن می‌توانید اضافه کنید.")
    growth.store(c, admin, seen, trial_more=more)
    return tries(c, admin, origin)


# ---- answers

ASK = {
    "coin": ("🪙 <b>آدرس کیف پول</b>\n\nآدرس کیف پول خودتان را در همین شبکه بفرستید. ⚠️ پول مشتری مستقیم به همین آدرس می‌رود؛ کپی کنید و دستی ننویسید.", "آدرس کیف پول"),
    "wdest": ("✏️ <b>مقصد تازه</b>\n\nشمارهٔ 16 رقمی کارت یا آدرس کیف پول تازه را بفرستید. ⚠️ سفارش‌های بازِ قبلی با همان مقصد قبلی می‌مانند.", "شماره کارت یا آدرس"),
    "wcash": ("🎁 <b>کش‌بک این روش</b>\n\nدرصد و کمترین مبلغ شارژ را بنویسید؛ مثلاً <b>5 100000</b>\n\n<i>جای کش‌بک عمومی می‌نشیند و برای سفارش‌های بعد از این است. برای حذف، فقط - بنویسید.</i>", "درصد و کمترین مبلغ"),
    "wname": ("✏️ <b>نام کارت</b>\n\nنامی را که مشتری روی دکمه می‌بیند بنویسید (تا 40 حرف).", "نام کارت"),
    "faces": ("🎯 <b>جایزهٔ هر عدد تاس</b>\n\nشش مبلغ به تومان، از عدد 1 تا 6 و هر کدام در یک خط بنویسید. 0 یعنی پوچ.\n\n<i>مثلاً:\n0\n0\n5000\n10000\n15000\n20000</i>", "شش مبلغ در شش خط"),
}


def about(c, kind, ref):
    if kind == "coin":
        x = chains.COINS[coin_of(ref)]
        return f"🪙 <b>{x['title']} · {x['network']}</b>"
    return f"💳 <b>{esc(at(c, ref).title)}</b>" if ref else ""


def answered(c, admin, origin, kind, ref, text):
    if kind == "faces":
        from adminbot import feature

        given = [re.sub(r"[,٬\s]", "", x) for x in digits(text).strip().split("\n") if x.strip()]
        check(len(given) == 6 and all(re.fullmatch(r"\d{1,9}", x) for x in given), "شش عدد لازم است؛ هر کدام در یک خط.")
        growth.store(c, admin, growth.load(c).version, wheel_faces=[int(x) for x in given])
        return feature(c, admin, origin, "wheel")
    if kind == "coin":
        d = shop.Resource(kind="crypto", id="coin-" + secrets.token_hex(4), title="x", coin=coin_of(ref), destination=text.strip()[:200], live=True, enabled=False)
        check(not any(x.coin == d.coin and x.destination == d.destination for x in every(c, "crypto")), "همین آدرس برای همین ارز ثبت شده است.")
        shop.store(c, admin, d)  # First what was typed: a wrong address is told before any price is asked for.
        priced(c, d)
        if chains.rate(c, d.model_dump(), shop.now()):
            shop.store(c, admin, d.model_copy(update={"enabled": True}))
        return way(c, admin, origin, short(d.id))
    d, text = at(c, ref), text.strip()
    if kind == "wdest":
        from storebot import luhn

        to = re.sub(r"\D", "", digits(text)) if d.kind == "card" else text
        check(d.kind != "card" or len(to) == 16 and luhn(to), "شمارهٔ 16 رقمی کارت درست نیست.")
        check(0 < len(to) <= 200 and not re.search(r"\s", to), "آدرس را در یک خط و بدون فاصله بفرستید.")
        if d.enabled and d.live and not chains.rate(c, d.model_dump(), shop.now()):
            chains.keep(c, chains.prices(), shop.now())
        change = {"destination": to}
    elif kind == "wname":
        check(d.kind == "card" and 0 < len(text) <= 40 and "\n" not in text, "نام باید یک خط و حداکثر 40 حرف باشد.")
        change = {"title": text}
    else:
        found = re.fullmatch(r"\s*(\d{1,2})(?:\s+(\d{1,10}))?\s*", digits(text))
        check(text == "-" or found and 1 <= int(found[1]) <= 50, "درصد 1 تا 50 و بعد کمترین مبلغ را بنویسید؛ مثلاً 5 100000")
        change = dict(cashback=0, cashback_min=0) if text == "-" else dict(cashback=int(found[1]), cashback_min=int(found[2] or 0))
    shop.store(c, admin, d.model_copy(update=change))
    return way(c, admin, origin, ref)


ROUTES = {"wa": (way, 1), "wt": (way_turn, 3), "wu": (way_up, 2), "wx": (way_ask, 1), "wy": (way_drop, 2), "wo": (order, 0), "wk": (coins, 0), "wm": (move, 2),
          "pk": (cards, 1), "pt": (card_turn, 3), "ps": (sold, 2), "pd": (plan_ask, 1), "py": (plan_drop, 2), "tm": (tries, 0), "tn": (tries_turn, 2)}
LATER = {}
