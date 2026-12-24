"""Smaller things the owner may switch on: discounts of a section until a date, a phone number
Telegram itself vouches for, a welcome present, paying only what the wallet lacks, moving a
config to another server, prices in dollars, regular income reports and a watch over servers.
The screens are in perkbot.py and bossbot.py."""
import json
import re
from fastapi import HTTPException
import growth
import shop
import words
from shop import check, notify, now, wallet

DAY = 86400


# ---- a discount for a whole section, until a date

def offer(c, g, plan):
    """The best percent the owner has put on this plan's section or server for now, and until when."""
    live = [x for x in g.offers if x.until > now()]
    if any(x.node for x in live):
        import nodes

        here = nodes.under(c).get(g.custom_plan if plan["id"] == "~custom" else plan["id"], ())
        live = [x for x in live if not x.node or x.node in here]
    live = [x for x in live if x.node or x.type in ("", plan.get("type_id") or "-")]
    best = max(live, key=lambda x: x.percent, default=None)
    return (best.percent, best.until) if best else (0, 0)


# ---- the number behind a Telegram account

def verify(c, uid, contact, sender):
    """Keeps the number Telegram gave us; only the member's own, and for one account only."""
    g = growth.load(c)
    check(isinstance(contact, dict) and str(contact.get("user_id")) == sender, "شمارهٔ خودتان را با همان دکمهٔ پایین صفحه بفرستید.")
    phone = "+" + re.sub(r"\D", "", str(contact.get("phone_number", "")))
    check(re.fullmatch(r"\+[0-9]{7,15}", phone), "این شماره خوانده نشد؛ دوباره بفرستید.")
    check(not g.phone_iran or phone.startswith("+98"), "فقط شماره‌های ایران پذیرفته می‌شود.")
    if shop.pg:
        c.execute("SELECT pg_advisory_xact_lock(70218)")
    check(not c.execute("SELECT 1 FROM member WHERE verified>0 AND phone=? AND id<>?", (phone, uid)).fetchone(),
          "این شماره برای حساب دیگری ثبت شده است؛ به پشتیبانی پیام دهید.")
    c.execute("UPDATE member SET phone=?,verified=? WHERE id=?", (phone, now(), uid))
    shop.audit(c, uid, "phone", uid)


def unverified(c, uid):
    return growth.load(c).phone and not c.execute("SELECT verified FROM member WHERE id=?", (uid,)).fetchone()[0]


# ---- a present for whoever joins and links Telegram

def welcome(c, g):
    if not g.gift:
        return
    for m in list(c.execute("""SELECT id FROM member WHERE role='user' AND status='approved' AND peer IS NOT NULL AND registered>=?
            AND peer<>coalesce((SELECT owner_id FROM bots WHERE kind='sales'),'')
            AND NOT EXISTS(SELECT 1 FROM ledger WHERE ref='welcome/'||member.id)""", (g.since.get("gift", 0),))):
        wallet(c, m["id"], g.gift_amount, "welcome/" + m["id"], None, "هدیهٔ عضویت")
        notify(c, m["id"], words.say(c, "joined", amount=f"{g.gift_amount:,}"))


# ---- paying only what the wallet lacks: a top-up that buys the plan once it arrives

def rest(c, uid, plan, service, code, price, method, destination, idem):
    """The id of a top-up for what is missing. The money is the member's own from the moment it is
    paid, so whatever may happen to the plan meanwhile, none of it is lost."""
    check(growth.load(c).mix, "پرداخت ترکیبی فعلاً فعال نیست.")
    shop.alone(c, plan, service)
    missing = price - c.execute("SELECT balance FROM member WHERE id=?", (uid,)).fetchone()[0]
    check(missing > 0, "موجودی کیف پول برای این خرید کافی است.")
    return shop.topup(c, uid, max(missing, shop.LEAST), method, destination, idem, then=dict(
        plan=plan["id"], title=plan["title"], service=service, code=code, price=price, rules=plan["rules"], cards=plan.get("cards", [])))


def finish(c, r, then):
    """The purchase a top-up was made for, on the terms the member saw."""
    import selling

    c.execute("SAVEPOINT rest")
    try:
        plan = shop.resource(c, "plan", then["plan"])
        code = next((x for x in selling.codes(c) if x["id"] == then["code"]), None)
        percent, _, code = selling.best(c, r["uid"], plan, then["service"], code)
        check(plan.get("price", 0) - growth.off(plan.get("price", 0), percent) <= then["price"], "قیمت این پلن در این فاصله تغییر کرده است.")
        shop.place(c, r["uid"], shop.Quote(plan=plan["id"], service=then["service"], method="wallet", coupon=code,
                                            rules=then["rules"], idem="rest/" + r["id"]), promised=True)
    except HTTPException as error:
        c.execute("ROLLBACK TO SAVEPOINT rest")
        notify(c, r["uid"], f"⚠️ خرید انجام نشد\n\n💎 پلن: {then['title']}\n📋 علت: {error.detail}\n\nپول شما در کیف پول است؛ از «خرید سرویس» دوباره انتخاب کنید.")
    c.execute("RELEASE SAVEPOINT rest")


# ---- another server for the same config

def movable(c, g, s):
    """Where this config lives, (panel, external id), when its owner may move it."""
    if not g.move or s["kind"] != "config" or s["paused"] or 0 < s["ends"] <= now():
        return None
    at = c.execute("SELECT provider,external_id FROM provider_service WHERE service_id=?", (s["id"],)).fetchone()
    return (at["provider"][4:], at["external_id"]) if at and at["provider"].startswith("wui:") else None


def sold_on(c, panel, agent=0):
    """The servers the owner sells configs from to this buyer on this panel; no other is ever offered."""
    import nodes

    out = set()
    for r in c.execute("SELECT w.tunnel,w.tunnels,r.body FROM wui_plan w JOIN resource r ON r.kind='plan' AND r.id=w.plan WHERE w.panel=?", (panel,)):
        if json.loads(r["body"])["category"] == "config":
            out |= set(nodes.tunnels_of(r))
    return set(nodes.open_to(c, agent, panel, sorted(out)))


def soon(g, s):
    """Minutes until this config may be moved again."""
    return max(0, s["moved"] + g.move_minutes * 60 - now() + 59) // 60


def choices(client, external, allowed):
    """([(id, name)], the ids it is on now), as W-UI has them."""
    row = client.request("GET", f"clients/{int(external)}")
    here = {int(x["interfaceId"] if isinstance(x, dict) else x) for x in row.get("interfaceIds") or row.get("accounts") or []}
    return [(t["id"], str(t["name"])) for t in client.tunnels() if t["id"] in allowed], here


def move(client, external, tunnel, allowed):
    check(tunnel in allowed and any(t["id"] == tunnel for t in client.tunnels()), "این سرور دیگر در دسترس نیست.")
    client.request("PATCH", f"clients/{int(external)}", json={"interfaceIds": [tunnel]})


# ---- prices in dollars

def dollar_rate(c, g):
    """Tomans for a dollar: the owner's, else what USDT is traded at; 0 while neither is known."""
    import chains

    if g.dollar_price:
        return g.dollar_price
    row = c.execute("SELECT price,at FROM crypto_rate WHERE symbol='USDT'").fetchone()
    return row["price"] if row and now() - row["at"] <= chains.FRESH else 0


def own_dollars(plan, tomans):
    """Dollars for this much of the price of a plan that has a dollar price of its own, else None."""
    return plan["usd"] / 100 * tomans / plan["price"] if plan and plan.get("usd") and plan.get("price") else None


def dollars(c, g, tomans, plan=None):
    """What this price comes to, in words, or "" while no rate is known."""
    if not (g.dollar and tomans):
        return ""
    own = own_dollars(plan, tomans)
    if own:
        return f"{own:,.2f} دلار"
    rate = dollar_rate(c, g)
    return f"{tomans / rate:,.2f} دلار" if rate else ""


# ---- what came in, every few hours

def last_time(c, g, what):
    """When this report was last written, or the switch turned on."""
    return c.execute("SELECT max(at) FROM updates WHERE id LIKE ?", (what + "/%",)).fetchone()[0] or g.since.get(what, now())


def written(c, what):
    c.execute("INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", (f"{what}/{now()}", now()))


def income(c, g):
    if not g.income:
        return
    last = last_time(c, g, "income")
    if now() - last < g.income_hours * 3600:
        return
    written(c, "income")
    sold = c.execute(f"SELECT count(*),coalesce(sum(amount),0) FROM sale WHERE state='approved' AND {growth.PAID} AND paid>?", (last,)).fetchone()
    filled = c.execute("SELECT coalesce(sum(amount),0) FROM sale WHERE state='approved' AND request_hash='topup' AND paid>?", (last,)).fetchone()[0]
    came = c.execute("SELECT count(*) FROM member WHERE role='user' AND registered>?", (last,)).fetchone()[0]
    shop.tell_owner(c, f"📊 گزارش {g.income_hours} ساعت گذشته\n\n🧾 فروش: {sold[0]} سفارش\n💰 مبلغ فروش: {int(sold[1]):,} تومان\n➕ شارژ کیف پول: {int(filled):,} تومان\n👤 عضو تازه: {came} نفر", room="income")


# ---- which services have ended

def ended(c, g):
    """One message for all that ended since the last round, not one for each."""
    if not g.over:
        return
    rows = []
    for s in list(c.execute("""SELECT s.*,m.fullName FROM service s JOIN member m ON m.id=s.uid WHERE s.archived=0 AND s.paused=0
            AND (s.ends>? AND s.ends<=? OR s.capacity>0 AND s.bytes_per_gb<>1 AND s.used>=s.capacity)""", (max(g.since.get("over", 0), now() - DAY), now()))):
        late = 0 < s["ends"] <= now()
        # What is out of volume stays so, and is told only once; a renewal gives it another capacity.
        mark = f"late/{s['id']}/{s['ends']}" if late else f"empty/{s['id']}/{s['capacity']}"
        if c.execute("INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", (mark, now())).rowcount:
            rows.append((s["id"], f"▫️ {(s['label'] or s['title'])[:40]} · {s['fullName'][:30]} · {'زمان' if late else 'حجم'}"))
    if rows:
        more = f"\n… و {len(rows) - 15} سرویس دیگر" if len(rows) > 15 else ""
        shop.tell_owner(c, f"⌛ {len(rows)} سرویس تمام شد\n\n" + "\n".join(x for _, x in rows[:15]) + more,
                        *[("📦 دیدن سرویس", "v", rows[0][0])] * (len(rows) == 1), room="ended")


# ---- the link, right after the news that it is ready

def hand(config, d):
    """From the worker, over the network: the link of the service in d["hand"], to its owner only."""
    import bots
    import salesbot
    from database import conn

    with conn() as c:
        g = growth.load(c)
        s = c.execute("SELECT * FROM service WHERE id=? AND uid=? AND archived=0 AND kind='config'", (d["hand"], d["uid"])).fetchone()
        links = [x.strip() for x in shop.credential(s).split("\n") if x.strip()] if s else []
    if not (g.hand and links):
        return
    value, shown = links[0], []
    for x in links if g.hand_all else links[:1]:
        if sum(map(len, shown)) + len(x) < 3000:  # What does not fit is on the page of the service.
            shown.append(x)
    ref, name = salesbot.short(s["id"]), salesbot.esc(s["label"] or s["title"])
    screen = (salesbot.page(f"🔗 <b>{name}</b>", salesbot.box("\n\n".join(f"<code>{salesbot.esc(x)}</code>" for x in shown or links[:1])), "👇 لینک را لمس کنید تا کپی شود، بعد در برنامهٔ اتصالتان اضافه کنید."), [
        *([[("📋 کپی لینک", "copy:" + value, salesbot.GO)]] if len(value) <= 256 else []), [("📚 آموزش‌ها", "+z", salesbot.GO), ("📦 سرویس", "+v:" + ref)]])
    if g.hand_link:
        bots.deliver(config, d["peer"], salesbot.for_owner(screen) if d["peer"] == config["owner_id"] else screen)
    if g.hand_qr:
        bots.photo(config, d["peer"], salesbot.picture(config, value, g.logo, g.qrback), f"📸 {s['label'] or s['title']}", "qr.png", "⚠️ QR فرستاده نشد؛ از صفحهٔ سرویس بگیرید.")


# ---- a server that stops answering

# Only what plainly says so; a word we do not know raises no alarm.
DOWN = "down", "error", "failed", "stopped", "offline", "unreachable"
_was, _next = {}, 0


def watch():
    """From the worker's clock, over the network and outside any transaction."""
    global _next
    from database import conn
    from wui import client_for

    if now() < _next:
        return
    with conn() as c:
        g = growth.load(c)
        if not (g.watch or g.health):
            return
        due = g.health and now() - last_time(c, g, "health") >= g.health_hours * 3600
        panels = [(r["id"], r["title"], client_for(c, r["id"])) for r in c.execute("SELECT id,title FROM wui_panel")]
    _next, news, all_ = now() + 300, [], []
    for id, title, client in panels:
        client.timeout = 8
        try:
            state = {(id, ""): (title, True), **{(id, t["id"]): (f"{title} · {t['name']}", str(t["status"]).lower() not in DOWN) for t in client.tunnels()}}
        except Exception:
            state = {(id, ""): (title, False)}
        for key, (name, fine) in state.items():
            all_.append((name, fine))
            # Told at the second look, so one slow answer worries nobody.
            told, seen = _was.get(key, (True, True))
            if fine != told and fine == seen:
                news.append((name, fine))
                told = fine
            _was[key] = told, fine
    if due and all_:
        with conn(True) as c:
            written(c, "health")
            bad = sum(not fine for _, fine in all_)
            shop.tell_owner(c, f"🖥 وضعیت سرورها\n\n{f'🔴 از کار افتاده: {bad}' if bad else '✅ همه روبه‌راه است'}\n" + "\n".join(
                f"{'🟢' if fine else '🔴'} {name[:50]}" for name, fine in all_[:40]), room="server")
    if news and g.watch:
        with conn(True) as c:
            for name, fine in news:
                shop.tell_owner(c, f"✅ سرور برگشت\n\n🖥 سرور: {name}" if fine else f"🔴 سرور پاسخ نمی‌دهد\n\n🖥 سرور: {name}\n\nخرید و اتصال مشتری‌های آن ممکن است قطع باشد.", room="server")
