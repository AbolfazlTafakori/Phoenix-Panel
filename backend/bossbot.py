"""The owner's screens for perks.py and partner.py: what one member is allowed, discounts of a
section, ready answers for tickets, ready-made configs, packs of volume and time, and the
bot's words in a file. See adminbot.py."""
import json
import re
import secrets
import club
import growth
import partner
import salesbot
import shop
import stock
import words
from adminbot import HOME, name, once, order_button, person, plan_rows, resource
from salesbot import BUY, GO, STOP, amount, box, esc, hint, jalali, onoff, page, pick, short
from shop import check, now

DAY = 86400


def save(c, admin, **fields):
    return growth.store(c, admin, growth.load(c).version, **fields)


def digits(text):
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٪٬،", "0123456789%,,")).replace(",", "").replace("%", "")


def sections(c):
    """[(id, title)] of every section, on or off, in the shop's order; then plans without one."""
    rows = sorted((dict(json.loads(r["body"]), id=r["id"]) for r in c.execute("SELECT id,body FROM resource WHERE kind='type'")),
                  key=lambda x: (x.get("position", 0), x["id"]))
    return [(x["id"], x["title"]) for x in rows]


# ---- what one member is allowed

def allowed(c, admin, origin, ref):
    p, g = person(c, ref), growth.load(c)
    m, mine = partner.terms(c, p["id"]), salesbot.own(c, p["id"])
    most, titles, off = partner.line(c, p["id"], g, m), dict(sections(c)), [s for s in mine if s["paused"] and s["halted"] == partner.OWNER]
    own = [f"{esc(titles[k])}: <b>{v}%</b>" for k, v in json.loads(m["percents"]).items() if k in titles]
    guests = c.execute("SELECT count(*) FROM member WHERE inviter=?", (p["id"],)).fetchone()[0]
    earned = c.execute("SELECT coalesce(sum(delta),0) FROM ledger WHERE uid=? AND ref LIKE 'referral/%'", (p["id"],)).fetchone()[0]
    inviter = p["inviter"] and name(c, p["inviter"])
    return page(f"⚙️ <b>دسترسی‌های {esc(p['fullName'])}</b>",
                box(f"🛒 سقف خرید روزانه: <b>{m['daymax'] or 'ندارد'}</b>", f"💳 کارت به کارت: <b>{'بسته' if m['nocard'] else 'باز'}</b>",
                    f"👤 شمارهٔ تأییدشده: <b>{'دارد' if p['verified'] else 'ندارد'}</b>", head="محدودیت‌ها"),
                box(f"💳 سقف اعتبار: <b>{most:,} تومان</b>", f"🧾 بدهی: <b>{m['debt']:,} تومان</b>",
                    f"📅 مهلت: <b>{jalali(m['owes'] + g.lend_days * DAY)}</b>" if m["debt"] else "",
                    "⚠️ خرید اعتباری در تنظیمات خاموش است." if (m["line"] or m["debt"]) and not g.lend else "", head="💰 خرید اعتباری"),
                box(*own, head="🎁 تخفیف هر دسته") if own else "",
                box(f"👤 معرف: <b>{inviter or 'ندارد'}</b>", f"👥 دعوت‌شده: <b>{guests}</b>", f"💰 پورسانت: <b>{int(earned):,} تومان</b>")), [
        [("✏️ سقف خرید روزانه", "+f:daymax:" + ref), ("✏️ سقف اعتبار", "+f:line:" + ref)],
        [onoff(not m["nocard"], "uc:" + ref), ("💳 کارت به کارت", "uc:" + ref)],
        [onoff(bool(p["verified"]), "uv:" + ref), ("👤 شماره تأیید شده", "uv:" + ref)],
        [onoff(bool(p["tester"]), "un:" + ref), ("🎁 تست بدون سقف", "un:" + ref)],
        *([[("🎁 تخفیف هر دسته", "+f:percents:" + ref)]] if m["agent"] and titles else []),
        [("🧾 پرداختی‌ها", "pw:" + ref)],
        *([[(f"🟢 روشن کردن سرویس‌ها · {len(off)}", "uO:" + ref, BUY)]] if off else []),
        *([[("⏸ خاموش کردن همهٔ سرویس‌ها", "uo:" + ref, STOP)]] if any(not s["paused"] for s in mine) else []),
        [("🔙 بازگشت", "m:" + ref)]]


def turn(field):
    def press(c, admin, origin, ref):
        uid = person(c, ref)["id"]
        c.execute(f"UPDATE member SET {field} WHERE id=?", (uid,))
        shop.audit(c, admin, "member", uid)
        return allowed(c, admin, origin, ref)
    return press


def verified(c, admin, origin, ref):
    m = person(c, ref)
    # Without a number too: that is how the owner lets in somebody Telegram has none for.
    c.execute("UPDATE member SET verified=? WHERE id=?", (0 if m["verified"] else now(), m["id"]))
    shop.audit(c, admin, "member", m["id"])
    return allowed(c, admin, origin, ref)


def stop_ask(c, admin, origin, ref):
    m = person(c, ref)
    n = sum(not s["paused"] for s in salesbot.own(c, m["id"]))
    check(n, "سرویس روشنی ندارد.")
    return page("⏸ <b>خاموش کردن همهٔ سرویس‌ها</b>", box(f"👤 کاربر: <b>{esc(m['fullName'])}</b>", f"📦 سرویس: <b>{n}</b>"),
                "روی پنل هم خاموش می‌شوند و مشتری نمی‌تواند خودش روشن کند. زمان سرویس‌ها می‌گذرد.", "انجام شود؟"), [
        [("❌ بله، خاموش کن", f"uq:{ref}:{secrets.token_hex(4)}", STOP)], [("🔙 بازگشت", "ul:" + ref)]]


def powered(on):
    def press(c, admin, origin, ref, *nonce):
        if nonce:
            once(c, *nonce)
        n = partner.power(c, person(c, ref)["id"], on, partner.OWNER)
        shop.audit(c, admin, "member", person(c, ref)["id"])
        return page("✅ <b>در صف انجام قرار گرفت</b>", box(f"📦 سرویس: <b>{n}</b>"), hint("روی پنل یکی‌یکی انجام می‌شود؛ چند لحظه بعد نگاه کنید.")), [
            [("🔙 بازگشت", "ul:" + ref)]]
    return press


def payments(c, admin, origin, ref):
    m = person(c, ref)
    rows = list(c.execute("SELECT * FROM sale WHERE uid=? AND method<>'wallet' AND state IN ('approved','pending_review','rejected','revoked') ORDER BY created DESC LIMIT 15", (m["id"],)))
    total = c.execute("SELECT coalesce(sum(amount),0) FROM sale WHERE uid=? AND method<>'wallet' AND state='approved'", (m["id"],)).fetchone()[0]
    return page(f"🧾 <b>پرداختی‌های {esc(m['fullName'])}</b>", box(f"💰 جمع واریزی: <b>{int(total):,} تومان</b>") if rows else box("پرداختی ندارد.")), [
        order_button(c, r) for r in rows] + [[("🔙 بازگشت", "ul:" + ref)]]


# ---- a percent off a section, until a date

def places(c, node=False):
    """{(section, server): title} of what a percent may be put on."""
    if node:
        import nodebot
        import nodes

        known = {p["id"] for p in nodebot.panel_rows(c)}
        return {("", n["id"]): n["name"] or n["title"] for n in nodes.every(c).values() if n["panel"] in known}
    return {(id, ""): title for id, title in (("", "همهٔ دسته‌ها"), ("-", "پلن‌های بدون دسته"), *sections(c))}


def offers(c, admin, origin, node=False):
    titles = places(c, node)
    live = [x for x in growth.load(c).offers if x.until > now() and bool(x.node) == node and (x.type, x.node) in titles]
    return page("🖥 <b>تخفیف سرور</b>" if node else "🎁 <b>تخفیف هر دسته</b>",
                f"تا تاریخی که می‌گویید، روی همهٔ پلن‌{'هایی که از آن سرور فروخته می‌شوند' if node else 'های آن دسته'} حساب می‌شود و مشتری قیمت قبلی را هم می‌بیند." if titles else
                "هنوز سروری از پنل خوانده نشده است؛ از «مدیریت سرورها» آن‌ها را بخوانید.",
                box(*(f"▫️ {esc(titles[x.type, x.node])}: <b>{x.percent}%</b> تا {jalali(x.until)}" for x in live), head="الان روشن است") if live else box("الان تخفیفی روشن نیست."),
                hint("با تخفیف‌های دیگر جمع نمی‌شود؛ بیشترین حساب می‌شود.")), [
        [(f"🗑 برداشتن {titles[x.type, x.node][:30]}", "oD:" + mark_of(x.type, x.node), STOP)] for x in live] + [
        [(f"➕ {title[:40]}", "+f:offer:" + mark_of(*k))] for k, title in titles.items() if k[0] != "-"][:40] + [[("🔙 مدیریت تخفیف‌ها", "cp")]]


def node_offers(c, admin, origin):
    return offers(c, admin, origin, True)


def mark_of(type, node):
    return short(node or type or "*")


def offer_place(c, ref):
    """((section, server), title) behind a button."""
    found = next(((k, title) for k, title in {**places(c), **places(c, True)}.items() if mark_of(*k) == ref), None)
    check(found, "این دسته یا سرور دیگر نیست.")
    return found


def offer_put(c, admin, origin, at, *new):
    save(c, admin, offers=[x.model_dump() for x in growth.load(c).offers if (x.type, x.node) != at and x.until > now()] + list(new))
    return offers(c, admin, origin, bool(at[1]))


def offer_drop(c, admin, origin, ref):
    return offer_put(c, admin, origin, offer_place(c, ref)[0])


# ---- ready answers

def answers(c, admin, origin):
    g = growth.load(c)
    return page("💬 <b>پاسخ‌های آماده</b>", "در صفحهٔ هر تیکت، با یک لمس فرستاده می‌شوند.",
                box(*(f"💬 <b>{esc(k)}</b>: {esc(v[:60])}" for k, v in g.answers.items())) or box("هنوز پاسخی ننوشته‌اید.")), [
        [(f"🗑 {k}", "aD:" + short(k), STOP)] for k in g.answers] + [[("➕ پاسخ تازه", "+f:answer", BUY)], [("🔙 تیکت‌ها", "tl")]]


def answer_drop(c, admin, origin, ref):
    save(c, admin, answers={k: v for k, v in growth.load(c).answers.items() if short(k) != ref})
    return answers(c, admin, origin)


def answer_pick(c, admin, origin, ref):
    import deskbot

    t, g = deskbot.one(c, ref), growth.load(c)
    check(g.answers, "هنوز پاسخ آماده‌ای نوشته نشده است.")
    return page("💬 <b>پاسخ آماده</b>", box(f"👤 {name(c, t['uid'])}", *(f"<b>{esc(k)}</b>: {esc(v[:80])}" for k, v in g.answers.items())), "کدام فرستاده شود؟"), [
        [(k, f"aS:{ref}:{short(k)}", GO)] for k in g.answers] + [[("🔙 بازگشت", "tv:" + ref)]]


def answer_send(c, admin, origin, ref, which):
    import deskbot

    text = next((v for k, v in growth.load(c).answers.items() if short(k) == which), None)
    check(text, "این پاسخ دیگر نیست.")
    return deskbot.replied(c, admin, ref, text)


# ---- configs made beforehand

def shelf(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    left = c.execute("SELECT count(*) FROM stock WHERE plan=? AND allocated IS NULL", (p["id"],)).fetchone()[0]
    gone = c.execute("SELECT count(*) FROM stock WHERE plan=? AND allocated IS NOT NULL", (p["id"],)).fetchone()[0]
    wired = c.execute("SELECT 1 FROM wui_plan WHERE plan=?", (p["id"],)).fetchone()
    return page(f"📦 <b>کانفیگ‌های آمادهٔ {esc(p['title'])}</b>", box(f"📦 مانده: <b>{left}</b>", f"✅ فروخته: <b>{gone}</b>"),
                "⚠️ این پلن به پنل وصل است و کانفیگش همان‌جا ساخته می‌شود؛ تا جدا نشود، از این‌ها فروخته نمی‌شود." if wired else
                "هر خرید، یکی از این‌ها را به ترتیب می‌گیرد. اکانت آمادهٔ هر برنامه‌ای را هم می‌توانید همین‌جا بگذارید.",
                "⚠️ «تحویل خودکار» خاموش است؛ تا روشن نشود خودتان باید تحویل دهید." if not shop.settings(c).get("auto") else ""), [
        [("➕ افزودن کانفیگ", "+f:stock:" + ref, BUY)], *([[("🗑 پاک کردن مانده‌ها", "sD:" + ref, STOP)]] if left else []), [("🔙 بازگشت", "pq:" + ref)]]


def shelf_ask(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    left = c.execute("SELECT count(*) FROM stock WHERE plan=? AND allocated IS NULL", (p["id"],)).fetchone()[0]
    return page("🗑 <b>پاک کردن کانفیگ‌های آماده</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>", f"📦 پاک می‌شود: <b>{left}</b>"), "برگشت‌پذیر نیست. پاک شود؟"), [
        [("❌ بله، پاک کن", "sY:" + ref, STOP)], [("🔙 بازگشت", "sk:" + ref)]]


def shelf_clear(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    c.execute("DELETE FROM stock WHERE plan=? AND allocated IS NULL", (p["id"],))
    shop.audit(c, admin, "stock", p["id"])
    return shelf(c, admin, origin, ref)


def shelved(c, admin, origin, ref, text):
    """One config in each line; where empty lines part them, each part is one."""
    p = pick(plan_rows(c), ref)
    parts = [x.strip() for x in (re.split(r"\n\s*\n", text) if re.search(r"\S\s*\n\s*\n\s*\S", text) else text.split("\n")) if x.strip()]
    check(0 < len(parts) <= 2000, "تا 2000 کانفیگ در یک فایل بفرستید.")
    made = sum(bool(stock.put(c, admin, p["id"], x)) for x in dict.fromkeys(parts))
    shown, rows = shelf(c, admin, origin, ref)
    return page(f"✅ {made} کانفیگ اضافه شد." + (f" {len(parts) - made} مورد تکراری بود." if made < len(parts) else ""), shown), rows


def starts_on(c, admin, origin, ref, seen):
    d = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    check(str(d.version) == seen, "این پلن در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    check(d.category == "config", "این گزینه فقط برای کانفیگ است.")
    shop.store(c, admin, d.model_copy(update={"on_first": not d.on_first}))
    import storebot

    return storebot.plan_more(c, admin, origin, ref)


def coupon_public(c, admin, origin, ref, seen):
    import deskbot

    d = resource(c, "coupon", pick(deskbot.coupons(c), ref)["id"])
    check(str(d.version) == seen, "این کد در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"public": not d.public}))
    return deskbot.coupon(c, admin, origin, ref)


# ---- the words of the bot, in a file

KEPT = dict(welcome=str, terms=str, labels=dict, words=dict, topics=dict, answers=dict)


def words_out(c, admin, later, to):
    import bots

    g, row = growth.load(c), bots.get(c, "sales")
    ours = {k: v[2] for k, v in words.WORDS.items()}
    data = json.dumps({**{k: getattr(g, k) for k in KEPT}, "words": {**ours, **g.words}, "labels": {**salesbot.TITLES, **g.labels}}, ensure_ascii=False, indent=1).encode()
    later.append(lambda: bots.document(row, to, "texts.json", data, "📤 متن‌های ربات؛ ویرایشش کنید و از «ورود متن‌ها» برگردانید."))


def words_in(c, admin, origin, text):
    from deskbot import texts

    try:
        given = json.loads(text)
        assert isinstance(given, dict) and given and not set(given) - set(KEPT)
        assert all(isinstance(given.get(k, kind()), kind) for k, kind in KEPT.items())
    except (ValueError, AssertionError):
        check(False, "این فایل، فایل متن‌های همین ربات نیست.")
    for k, v in given.get("words", {}).items():
        check(k in words.WORDS and isinstance(v, str), f"متن «{str(k)[:30]}» شناخته نشد.")
        why = words.wrong(k, v)
        check(not why, f"«{words.WORDS[k][1]}»: {why}")
    for k, v in given.get("labels", {}).items():
        check(k in salesbot.TITLES and isinstance(v, str) and 0 < len(v) <= 40 and "\n" not in v, f"نام دکمهٔ «{str(k)[:30]}» درست نیست.")
    # What is the same as ours is not kept, so a later change of ours still reaches it.
    if "words" in given:
        given["words"] = {k: v for k, v in given["words"].items() if v.strip() and v != words.WORDS[k][2]}
    if "labels" in given:
        given["labels"] = {k: v for k, v in given["labels"].items() if v != salesbot.TITLES[k]}
    save(c, admin, **given)
    shown, rows = texts(c, admin, origin)
    return page("✅ متن‌ها جایگزین شدند.", shown), rows


# ---- answers

ASK = {
    "daymax": ("🛒 <b>سقف خرید روزانه</b>\n\nدر هر شبانه‌روز چند سفارش تازه؟ تمدید حساب نمی‌شود.\n\n<i>0 یعنی بدون سقف.</i>", "عدد"),
    "line": ("💳 <b>سقف خرید اعتباری</b>\n\nتا چند تومان می‌تواند بدهکار شود؟\n\n<i>0 یعنی خرید اعتباری نداشته باشد.</i>", "مبلغ به تومان"),
    "percents": ("🎁 <b>تخفیف هر دسته</b>\n\nهر خط، شمارهٔ دسته و درصد؛ مثلاً <b>1 20</b>. دسته‌ای که ننویسید، درصد کلی خودش را دارد.\n\n<i>برای حذف همه، فقط - بنویسید.</i>", "شماره و درصد"),
    "offer": ("🎁 <b>تخفیف تا یک تاریخ</b>\n\nدرصد و مدت به روز را بنویسید؛ مثلاً <b>20 3</b> یعنی 20 درصد تا سه روز دیگر.", "درصد و روز"),
    "answer": ("💬 <b>پاسخ آماده</b>\n\nخط اول نام کوتاهش و از خط دوم، متنی که برای مشتری می‌رود.", "نام، بعد متن"),
    "stock": ("📦 <b>افزودن کانفیگ آماده</b>\n\nهر خط یک کانفیگ؛ یا فایل txt بفرستید. اگر هر کدام چند خط است، بینشان یک خط خالی بگذارید.", "هر خط یک کانفیگ"),
    "wordsin": ("📥 <b>ورود متن‌ها</b>\n\nفایل texts.json را که از «خروجی متن‌ها» گرفته‌اید و ویرایش کرده‌اید، بفرستید.\n\n<i>جای متن‌های فعلی را می‌گیرد.</i>", "فایل texts.json"),
    "packs": ("📊 <b>بسته‌های آمادهٔ حجم</b>\n\nهر خط، گیگابایت و قیمت به تومان؛ مثلاً <b>10 45000</b>\n\n<i>جای «قیمت هر گیگ» را می‌گیرد. برای حذف، فقط - بنویسید.</i>", "گیگابایت و قیمت"),
    "dayp": ("📅 <b>بسته‌های آمادهٔ زمان</b>\n\nهر خط، تعداد روز و قیمت به تومان؛ مثلاً <b>30 60000</b>\n\n<i>جای «قیمت هر روز» را می‌گیرد. برای حذف، فقط - بنویسید.</i>", "روز و قیمت"),
}
FILES = {"stock", "wordsin"}  # a text file will do as well


def about(c, kind, ref):
    if kind in ("daymax", "line", "percents"):
        who = f"👤 <b>{esc(person(c, ref)['fullName'])}</b>"
        return who if kind != "percents" else who + "\n" + "\n".join(f"<b>{i}.</b> {esc(title)}" for i, (_, title) in enumerate(sections(c), 1))
    if kind == "offer":
        (_, node), title = offer_place(c, ref)
        return f"{'🖥' if node else '📋'} <b>{esc(title)}</b>"
    return f"💎 <b>{esc(pick(plan_rows(c), ref)['title'])}</b>" if kind == "stock" else ""


def pairs(text, hint_):
    out = []
    for x in digits(text).split("\n"):
        if x.strip():
            found = re.fullmatch(r"\s*(\d{1,6})\s+(\d{1,12})\s*(تومان|روز)?\s*", x)
            check(found, hint_)
            out.append([int(found[1]), int(found[2])])
    return out


def answered(c, admin, origin, kind, ref, text):
    from adminbot import feature, number

    clear = text.strip() == "-"
    if kind == "stock":
        return shelved(c, admin, origin, ref, text)
    if kind == "wordsin":
        return words_in(c, admin, origin, text)
    if kind in ("daymax", "line"):
        value, uid = number(text), person(c, ref)["id"]
        check(0 <= value <= (1000 if kind == "daymax" else 10**11), "این مقدار پذیرفته نیست.")
        c.execute(f"UPDATE member SET {kind}=? WHERE id=?", (value, uid))
        shop.audit(c, admin, "member", uid)
        return allowed(c, admin, origin, ref)
    if kind == "percents":
        known, uid = sections(c), person(c, ref)["id"]
        rows = [] if clear else pairs(text, "هر خط شمارهٔ دسته و درصد باشد؛ مثلاً 1 20")
        check(all(1 <= i <= len(known) and 0 <= p <= 90 for i, p in rows), "شمارهٔ دسته یا درصد درست نیست؛ درصد تا 90.")
        c.execute("UPDATE member SET percents=? WHERE id=?", (json.dumps({known[i - 1][0]: p for i, p in rows}), uid))
        shop.audit(c, admin, "member", uid)
        return allowed(c, admin, origin, ref)
    if kind == "offer":
        at, rows = offer_place(c, ref)[0], pairs(text, "درصد و تعداد روز را بنویسید؛ مثلاً 20 3")
        check(len(rows) == 1 and 1 <= rows[0][0] <= 90 and 1 <= rows[0][1] <= 365, "درصد 1 تا 90 و مدت 1 تا 365 روز باشد.")
        return offer_put(c, admin, origin, at, dict(type=at[0], node=at[1], percent=rows[0][0], until=now() + rows[0][1] * DAY))
    if kind == "answer":
        title, _, body = text.strip().partition("\n")
        check(body.strip() and len(title) <= 40 and len(body) <= 1500, "خط اول نام (تا 40 حرف) و از خط دوم متن پاسخ (تا 1500 حرف) را بنویسید.")
        have = {**growth.load(c).answers, title.strip(): body.strip()}
        check(len(have) <= 20, "حداکثر 20 پاسخ آماده می‌توانید داشته باشید.")
        save(c, admin, answers=have)
        return answers(c, admin, origin)
    rows = [] if clear else pairs(text, "هر خط، مقدار و قیمت به تومان باشد؛ مثلاً 10 45000")
    check(len(rows) <= 12 and all(n and p for n, p in rows), "تا 12 بسته با مقدار و قیمت بیشتر از صفر بنویسید.")
    save(c, admin, **{"gb_packs" if kind == "packs" else "day_packs": sorted(rows)})
    return feature(c, admin, origin, "extra")


ROUTES = {"ul": (allowed, 1), "uc": (turn("nocard=1-nocard"), 1), "uv": (verified, 1), "un": (turn("tester=1-tester"), 1), "uo": (stop_ask, 1), "uq": (powered(False), 2), "uO": (powered(True), 1),
          "pw": (payments, 1), "of": (offers, 0), "ov": (node_offers, 0), "oD": (offer_drop, 1), "an": (answers, 0), "aD": (answer_drop, 1), "aR": (answer_pick, 1), "aS": (answer_send, 2),
          "sk": (shelf, 1), "sD": (shelf_ask, 1), "sY": (shelf_clear, 1), "pf": (starts_on, 2), "cu": (coupon_public, 2)}
LATER = {"xw": (words_out, 0)}
