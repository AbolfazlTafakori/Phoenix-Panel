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
from fastapi import HTTPException
import shop
from bot_selection import handoff
from shop import bought, check, now, renewal_block, settings

KINDS = {"config": "کانفیگ", "panel": "پنل نمایندگی"}
GO, BUY, STOP = "primary", "success", "danger"
HOME = ("🏠 منوی اصلی", "h")
esc = html.escape
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u23E9-\u23FA\u2B50]\ufe0f?")


# ---- wording

def fa(value):
    return str(value).translate(str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫"))


def amount(value):
    return fa(f"{value:,}") + " تومان" if value else "رایگان"


def size(value, unit):
    gb = value / unit
    if unit == 2**30 and gb >= 1024:
        return fa(f"{round(gb / 1024, 2):g}") + " ترابایت"
    return fa(f"{round(gb, 2):g}") + " گیگابایت"


def ago(at):
    days = (now() - at) // 86400
    return f"{fa(days)} روز پیش" if days else "امروز"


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
    icon = found and icons.get(found[0].rstrip("\ufe0f"))
    if icon and label[found.end():].strip():
        out.update(text=label[found.end():].strip()[:60], icon_custom_emoji_id=icon)
    if style:
        out["style"] = style[0]
    if action.startswith(("https://", "http://")):
        out["url"] = action
    elif action.startswith("copy:"):
        out["copy_text"] = {"text": action[5:][:256]}
    else:
        out["callback_data"] = action
    return out


def dress(text, icons):
    """Premium emoji in place of the plain ones; never inside <code>, where Telegram refuses them."""
    if not icons:
        return text

    def swap(m):
        icon = icons.get(m[0].rstrip("\ufe0f"))
        return f'<tg-emoji emoji-id="{icon}">{m[0]}</tg-emoji>' if icon else m[0]

    return "".join(part if part.startswith("<code>") else EMOJI.sub(swap, part)
                   for part in re.split(r"(<code>.*?</code>)", text, flags=re.S))


def message(chat, screen, icons=None):
    text, rows = screen
    out = {"chat_id": chat, "text": dress(text, icons or {}), "parse_mode": "HTML",
           "link_preview_options": {"is_disabled": True}}
    if rows:
        out["reply_markup"] = {"inline_keyboard": [[button(b, icons or {}) for b in row] for row in rows]}
    return out


def icons(row):
    return json.loads((row or {}).get("emoji") or "{}")


# ---- the catalogue

def catalog(c):
    """The sections customers see, in the site's order: [(id, title, [plan, …])]."""
    rows = {"type": [], "plan": []}
    for r in c.execute("SELECT kind,id,body,enabled FROM resource WHERE kind IN ('type','plan')"):
        rows[r["kind"]].append(dict(json.loads(r["body"]), id=r["id"], on=r["enabled"]))
    for kind in rows:
        rows[kind].sort(key=lambda x: (x.get("position", 0), x["id"]))
    plans = [p for p in rows["plan"] if p["on"]]
    out = [(t["id"], t["title"], [p for p in plans if p.get("type_id") == t["id"] and p["category"] == t["category"]])
           for t in rows["type"] if t["on"]]
    out += [("kind/" + kind, name, [p for p in plans if not p.get("type_id") and p["category"] == kind])
            for kind, name in KINDS.items()]
    return [s for s in out if s[2]]


def meter(p):
    return p.get("reseller_meter", "traffic") if p["category"] == "panel" else "traffic"


def volume(p):
    if meter(p) != "traffic":
        return f"{fa(p.get('user_limit', 0))} کاربر" if p.get("user_limit") else ""
    if p.get("unlimited_traffic"):
        return "حجم نامحدود"
    return size(p["gb"] * 2**30, 2**30) if p["category"] == "panel" else fa(p["gb"]) + " گیگابایت"


def term(p):
    if meter(p) == "users":
        return ""
    return fa(p["days"]) + " روز" if p.get("days") else "بدون محدودیت زمان"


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
    plans = [p for _, _, items in catalog(c) for p in items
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
            f"📦 سرویس فعال: <b>{fa(active)}</b> از {fa(len(mine))}",
            f"💰 کیف پول: <b>{fa(format(m['balance'], ','))} تومان</b>"]
    if soon is not None and soon <= 5 * 86400:
        text.append(f"⏳ نزدیک‌ترین پایان اعتبار: <b>{fa((soon + 86399) // 86400)} روز دیگر</b>")
    return "\n".join(text), [
        [("🛒 خرید سرویس", "b", BUY)],
        [("📦 سرویس‌های من", "s", GO), ("🧾 سفارش‌ها", "o", GO)],
        [("📣 اطلاعیه‌ها", "n"), ("🔔 اعلان: روشن" if m["alerts"] else "🔕 اعلان: خاموش", "a")],
        [("🌐 ورود به سایت", origin)],
    ]


def buy(c, uid, origin):
    if not settings(c).get("sales", True):
        return "⏸ فروش موقتاً متوقف است.", [[HOME]]
    sections = catalog(c)
    if not sections:
        return "فعلاً پلنی برای فروش نیست.", [[HOME]]
    return "🛒 <b>خرید سرویس</b>\n\nنوع سرویس را انتخاب کنید.", [
        [(f"💎 {title}", "t:" + short(id), GO)] for id, title, _ in sections[:40]] + [[HOME]]


def section(c, uid, origin, ref):
    found = next((s for s in catalog(c) if short(s[0]) == ref), None)
    check(found, "این گزینه دیگر در دسترس نیست.")
    _, title, plans = found
    plans = plans[:30]
    lines = [f"💎 <b>{esc(title)}</b>", ""]
    for p in plans:
        lines.append(f"▫️ <b>{esc(p['title'])}</b>\n     " + " · ".join(x for x in (volume(p), term(p)) if x))
    return "\n".join(lines), [
        [(f"{p['title'][:32]} · {amount(p.get('price', 0))}", f"p:{short(p['id'])}:-", BUY)] for p in plans
    ] + [[("🔙 بازگشت", "b"), HOME]]


def plan_page(c, uid, origin, ref, service="-"):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    s = pick(own(c, uid), service) if service != "-" else None
    plans = renewals(c, s)[1] if s else [p for _, _, items in catalog(c) for p in items]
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
        lines.append(f"👤 {fa(p['device_limit'])} کاربر هم‌زمان")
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
        import resid

        if resid.configured():
            rows.append([("💳 پرداخت آنلاین", f"y:{key}:g:-:{tail}", BUY)])
        for r in c.execute("SELECT kind,id,body FROM resource WHERE kind IN ('card','crypto') AND enabled=1 ORDER BY kind,id"):
            d = json.loads(r["body"])
            label = f"💳 کارت به کارت · {d['title']}" if r["kind"] == "card" else f"🪙 {d['title']} · {d['network']}"
            rows.append([(label, f"y:{key}:{'c' if r['kind'] == 'card' else 'x'}:{short(r['id'])}:{tail}", GO)])
        balance = c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
        if balance >= price:
            rows.append([(f"💰 کیف پول · موجودی {amount(balance)}", f"q:{key}:w:-:{tail}", GO)])
        if not rows:
            lines += ["", "فعلاً روش پرداختی فعال نیست؛ به پشتیبانی پیام دهید."]
        elif c.execute("SELECT 1 FROM resource WHERE kind='coupon' AND enabled=1").fetchone():
            rows.append([("🎁 کد تخفیف دارم", origin + "/?selection=" + handoff(c, uid, p["id"], s and s["id"]))])
    back = f"r:{service}" if s else "t:" + short(next(id for id, _, items in catalog(c) if p in items))
    return "\n".join(lines), rows + [[("🔙 بازگشت", back), HOME]]


def confirm(c, uid, origin, ref, service, method, dest, seen, nonce):
    p = pick([p for _, _, items in catalog(c) for p in items], ref)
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
    p = pick([p for _, _, items in catalog(c) for p in items], ref)
    if fingerprint(p) != seen:
        text, rows = plan_page(c, uid, origin, ref, service)
        return "⚠️ این پلن تغییر کرده است؛ مشخصات تازه را ببینید.\n\n" + text, rows
    kind = {"w": "wallet", "g": "gateway", "c": "card", "x": "crypto"}[method]
    target = "" if dest == "-" else pick(
        c.execute("SELECT id FROM resource WHERE kind=? AND enabled=1", (kind,)), dest)["id"]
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
    return "📦 <b>سرویس‌های من</b>\n\nبرای دیدن مصرف و تمدید، سرویس را انتخاب کنید.", [
        [(f"{state(s)[0]} {s['label'] or s['title']}", "v:" + short(s["id"]))] for s in rows[:40]] + [[HOME]]


def service(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    mark, name = state(s)
    lines = [f"📦 <b>{esc(s['label'] or s['title'])}</b>", "", f"{mark} {name}"]
    used, unit = s["used"], s["bytes_per_gb"]
    if unit == 1:
        lines.append(f"👤 سقف: <b>{fa(s['capacity'])} کاربر</b>" if s["capacity"] else "👤 کاربر نامحدود")
    elif s["capacity"]:
        share = min(1, used / s["capacity"])
        lines += [f"📊 مصرف: <b>{size(used, unit)}</b> از {size(s['capacity'], unit)}",
                  f"<code>{'▰' * round(share * 10)}{'▱' * (10 - round(share * 10))}</code> {fa(int(share * 100))}٪"]
    else:
        lines.append(f"📊 مصرف: <b>{size(used, unit)}</b> · حجم نامحدود")
    if s["ends"] > now():
        lines.append(f"📅 اعتبار: <b>{fa((s['ends'] - now() + 86399) // 86400)} روز مانده</b>")
    elif not s["ends"]:
        lines.append("📅 بدون محدودیت زمان")
    rows = [[("🔄 تمدید سرویس", "r:" + ref, BUY)]] if renewals(c, s)[1] else []
    rows.append([("🔕 هشدار این سرویس: خاموش" if s["mute"] else "🔔 هشدار این سرویس: روشن", "m:" + ref)])
    rows.append([("🌐 اطلاعات اتصال در سایت", origin + "/#hub")])
    return "\n".join(lines), rows + [[("🔙 بازگشت", "s"), HOME]]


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
        "approved": ("✅", "تحویل شد") if r["delivery"] == "delivered" else ("⚙️", "پرداخت شد؛ در حال آماده‌سازی"),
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
        lines += ["", f"⏳ مهلت پرداخت: <b>{fa((r['expires'] - now() + 59) // 60)} دقیقه</b>"]
        dest = snap.get("destination") or {}
        if r["method"] == "gateway":
            lines.append("بعد از پرداخت، نتیجه همین‌جا خبر داده می‌شود.")
            rows = [[("💳 پرداخت آنلاین", snap["gateway"]["url"], BUY)], check_again]
        elif r["method"] == "card":
            lines += ["", f"💳 {esc(dest['title'])}", f"<code>{esc(dest['destination'])}</code>", "",
                      "دقیقاً همین مبلغ را واریز کنید، بعد 📸 <b>عکس رسید</b> را همین‌جا بفرستید."]
            rows = [[("📋 کپی شماره کارت", "copy:" + dest["destination"], GO), ("📋 کپی مبلغ", f"copy:{r['amount']}", GO)]]
        else:
            lines += ["", f"🪙 <b>{esc(snap['units'])}</b> {esc(dest.get('asset') or dest['title'])} · شبکهٔ {esc(dest['network'])}",
                      f"<code>{esc(dest['destination'])}</code>", "",
                      "بعد از واریز، <b>شناسهٔ تراکنش (TXID)</b> را همین‌جا بفرستید."]
            rows = [[("📋 کپی آدرس", "copy:" + dest["destination"], GO), ("📋 کپی مقدار", "copy:" + snap["units"], GO)]]
        if r["method"] != "gateway":
            rows.append([("❌ لغو سفارش", "x:" + ref, STOP)])
    elif r["state"] == "expired" and not r["reason"] and r["method"] in ("card", "crypto"):
        lines += ["", "اگر پیش از پایان مهلت واریز کرده‌اید، رسید را در پاسخ به همین پیام بفرستید و دوباره پرداخت نکنید."]
    elif r["state"] in ("pending_review", "approved") and r["delivery"] != "delivered":
        rows = [check_again]
    elif r["delivery"] == "delivered" and r["service_id"]:
        rows = [[("📦 مشاهدهٔ سرویس", "v:" + short(r["service_id"]), BUY)]]
    return "\n".join(lines), rows + [[("🔙 سفارش‌ها", "o"), HOME]]


def cancel(c, uid, origin, ref):
    # Not for the gateway: its link would still take the money.
    r = pick(c.execute("SELECT id FROM sale WHERE uid=? AND state='quoted' AND method<>'gateway'", (uid,)), ref)
    c.execute("UPDATE sale SET state='expired',reason='لغو توسط مشتری' WHERE id=? AND state='quoted'", (r["id"],))
    return "✅ سفارش لغو شد.", [[("🛒 خرید سرویس", "b", BUY)], [HOME]]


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


ROUTES = {"h": (home, 0), "b": (buy, 0), "t": (section, 1), "p": (plan_page, 2), "q": (confirm, 6), "y": (place, 6),
          "s": (services, 0), "v": (service, 1), "r": (renew, 1), "o": (orders, 0), "i": (order, 1),
          "x": (cancel, 1), "a": (alerts, 0), "m": (mute, 1), "n": (notices, 0)}
COMMANDS = {"/start": "h", "/menu": "h", "/plans": "b", "/services": "s", "/status": "s", "/orders": "o"}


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
    shop.record_proof(c, uid, r["id"], event["text"], "", None)
    return "✅ <b>تراکنش ثبت شد.</b>\n\nبعد از تأیید، نتیجه را همین‌جا خبر می‌دهیم.", [
        [("🧾 وضعیت سفارش", "i:" + short(r["id"]), GO)], [HOME]]


def act(c, uid, event, origin, download):
    if "data" in event:
        name, *args = event["data"].split(":")
        view, count = ROUTES.get(name, (home, 0))
        return view(c, uid, origin, *args) if len(args) == count else home(c, uid, origin)
    if event.get("photo"):
        return receipt(c, uid, origin, event, download)
    text = event["text"].strip()
    if text in COMMANDS:
        return ROUTES[COMMANDS[text]][0](c, uid, origin)
    if re.fullmatch(r"[0-9A-Za-z]{40,100}", text):
        return transaction(c, uid, origin, event)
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


def owner(c, origin):
    count = lambda where: fa(c.execute("SELECT count(*) FROM " + where).fetchone()[0])
    return ("🔥 <b>پنل مدیریت فونیکس</b>\n\n"
            f"👤 عضویت در انتظار تأیید: <b>{count('''member WHERE status='pending' ''')}</b>\n"
            f"🧾 رسید در انتظار بررسی: <b>{count('''sale WHERE state='pending_review' ''')}</b>\n"
            f"📦 سفارش در انتظار تحویل: <b>{count('''sale WHERE state='approved' AND delivery<>'delivered' ''')}</b>"), [
        [("🔄 به‌روزرسانی", "h", GO), ("🌐 پنل مدیریت", origin, BUY)]]


def alert(body, renew=None, origin=""):
    """A notice as Telegram shows it. "+" keeps the notice and opens a new message."""
    rows = [[("🔄 تمدید سرویس", "+r:" + short(renew), BUY)]] if renew else []
    rows.append([("🏠 منوی اصلی", "+h", GO)] + ([("🌐 ورود به سایت", origin)] if origin.startswith("https://") else []))
    return "🔔 " + esc(body), rows
