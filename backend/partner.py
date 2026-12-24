"""What one member is allowed: a reseller's credit and own percents, a daily limit, and
whether they see the bank card. The screens are in perkbot.py and bossbot.py.

Credit is a loan into the wallet, so a balance is never below zero and the ledger always
adds up to it. What comes into the wallet later pays the loan back first."""
import json
import shop
from shop import check, key, now, notify, wallet

DAY = 86400


def terms(c, uid, write=False):
    return c.execute("SELECT balance,agent,line,debt,owes,daymax,nocard,percents,prefix,suffix FROM member WHERE id=?"
                     + (shop.lock if write else ""), (uid,)).fetchone()


# ---- buying on credit

def bought(c, uid, since):
    import growth

    return int(c.execute(f"SELECT coalesce(sum(amount),0) FROM sale WHERE uid=? AND state='approved' AND paid>=? AND {growth.PAID}",
                         (uid, since)).fetchone()[0])


def line(c, uid, g, m):
    """The most this member may owe: what the owner wrote, else a share of what a reseller buys in a month."""
    if not g.lend:
        return 0
    if m["line"] or not (g.lend_share and m["agent"]):
        return m["line"]
    return bought(c, uid, now() - 30 * DAY) * g.lend_share // 100


def overdue(g, m):
    return bool(m["debt"]) and now() > m["owes"] + g.lend_days * DAY


def room(c, uid, m=None):
    """What may still be borrowed."""
    import growth

    g, m = growth.load(c), m or terms(c, uid)
    return 0 if overdue(g, m) else max(0, line(c, uid, g, m) - m["debt"])


def able(c, uid):
    """What this member can pay with now, credit included."""
    m = terms(c, uid)
    return m["balance"] + room(c, uid, m)


def spend(c, uid, value, ref, reason):
    """Pays for an order from the wallet; what is missing is borrowed, when that is allowed."""
    m = terms(c, uid, True)
    short = value - m["balance"]
    if short > 0:
        check(short <= room(c, uid, m), "موجودی یا وضعیت حساب مناسب نیست.")
        wallet(c, uid, short, "loan/" + ref, None, "خرید اعتباری")
        c.execute("UPDATE member SET debt=debt+?,owes=CASE WHEN debt=0 THEN ? ELSE owes END WHERE id=?", (short, now(), uid))
    wallet(c, uid, -value, ref, uid, reason)


def repay(c, uid):
    """Whatever is in the wallet goes to the debt first."""
    m = terms(c, uid, True)
    part = min(m["balance"], m["debt"])
    if not part:
        return
    wallet(c, uid, -part, "repay/" + key(), None, "تسویهٔ خرید اعتباری")
    left = m["debt"] - part
    c.execute("UPDATE member SET debt=?,owes=CASE WHEN ?=0 THEN 0 ELSE owes END WHERE id=?", (left, left, uid))
    notify(c, uid, f"💰 بدهی شما {'تسویه' if not left else 'کم'} شد\n\n💳 پرداخت: {part:,} تومان\n🧾 مانده: {left:,} تومان")
    if not left:
        power(c, uid, True, DEBT)


# ---- all the services of one member at once

# Who switched a service off, in service.halted: 1 the customer, then these.
DEBT, OWNER = 2, 3


def power(c, uid, on, mark):
    """Asks the worker to stop or start the services of a member; it starts only what the same reason stopped."""
    rows = list(c.execute("SELECT id FROM service WHERE uid=? AND archived=0 AND "
                          + ("paused=1 AND halted=?" if on else "paused=0 AND ?>0"), (uid, mark)))
    for r in rows:
        c.execute("INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)",
                  ("power/" + key(), "power", json.dumps({"id": r["id"], "on": on, "mark": mark}), now()))
    return len(rows)


def carry(job):
    """The worker's side of power() and drop()."""
    from database import conn

    d = json.loads(job["body"])
    with conn() as c:
        s = c.execute("SELECT * FROM service WHERE id=?", (d["id"],)).fetchone()
        owes = s and c.execute("SELECT debt FROM member WHERE id=?", (s["uid"],)).fetchone()[0]
    if not s or s["archived"] and not d.get("drop"):
        return "cancelled"
    if d.get("drop"):
        return erase(s, d.get("gone"))
    # Paid, or paused by somebody else, while this waited its turn.
    if bool(s["paused"]) != d["on"] or d["on"] and s["halted"] != d["mark"] or d["mark"] == DEBT and bool(owes) == d["on"]:
        return "cancelled"
    shop.change(d["id"], shop.Manage(paused=not d["on"], days=0, gb=0), lambda c: None)
    with conn(True) as c:
        c.execute("UPDATE service SET halted=? WHERE id=?", (0 if d["on"] else d["mark"], d["id"]))
    return "done"


def debts(c, g):
    """Reminds who owes, and stops the services of who is late."""
    if not g.lend:
        return
    for m in list(c.execute("SELECT id,balance,debt,owes FROM member WHERE debt>0 AND status='approved'")):
        if m["balance"]:
            repay(c, m["id"])
            continue
        end = m["owes"] + g.lend_days * DAY
        if now() > end:
            if notify(c, m["id"], f"⚠️ مهلت پرداخت بدهی گذشت\n\n🧾 بدهی: {m['debt']:,} تومان\n\n" + (
                    "سرویس‌های شما تا تسویه خاموش می‌شوند؛ با شارژ کیف پول، خودکار روشن می‌شوند." if g.lend_stop else
                    "تا تسویه، خرید اعتباری بسته است."), f"debt/late/{m['id']}/{m['owes']}") and g.lend_stop:
                power(c, m["id"], False, DEBT)
        elif now() > end - g.lend_warn * 3600:
            notify(c, m["id"], f"⏳ یادآوری بدهی\n\n🧾 بدهی: {m['debt']:,} تومان\n📅 مهلت: {max(1, (end - now()) // 3600)} ساعت دیگر\n\nکیف پول را شارژ کنید تا خودکار تسویه شود.",
                   f"debt/soon/{m['id']}/{m['owes']}")


# ---- configs that ended long ago, taken off the panel for good

def purge(c, g):
    if not g.purge:
        return
    for s in list(c.execute("""SELECT s.id FROM service s JOIN provider_service p ON p.service_id=s.id
            WHERE s.kind='config' AND s.ends>0 AND s.ends<=? AND p.provider LIKE 'wui:%'
            AND NOT EXISTS(SELECT 1 FROM jobs WHERE jobs.id='drop/'||s.id)
            AND NOT EXISTS(SELECT 1 FROM sale WHERE requested=s.id AND (state IN ('quoted','pending_review')
            OR (state='approved' AND delivery<>'delivered'))) LIMIT 50""", (now() - g.purge_days * DAY,))):
        c.execute("INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)", ("drop/" + s["id"], "power", json.dumps({"id": s["id"], "drop": True}), now()))


def erase(s, gone=False):
    """Deletes one ended config on W-UI, unless the panel itself says it still has time. One its
    owner has given up (`gone`, see care.hide) goes whatever it has left."""
    import growth
    import live
    from database import conn
    from wui import client_for

    with conn() as c:
        g = growth.load(c)
        at = c.execute("SELECT provider,external_id FROM provider_service WHERE service_id=?", (s["id"],)).fetchone()
        if not (g.purge or gone) or not at or not at["provider"].startswith("wui:"):
            return "cancelled"
        client = client_for(c, at["provider"][4:])
    path = f"clients/{int(at['external_id'])}"
    try:
        there = live.client_state(client.request("GET", path))
    except ValueError as error:
        if getattr(error, "status", None) != 404:
            raise
        there = None
    if there and not gone and not 0 < there["ends"] <= now() - g.purge_days * DAY:
        return "cancelled"
    if there:
        client.request("DELETE", path)
    with conn(True) as c:
        c.execute("UPDATE service SET archived=1 WHERE id=?", (s["id"],))
        c.execute("DELETE FROM provider_service WHERE service_id=?", (s["id"],))
        shop.audit(c, None, "archive", s["id"])
    return "done"


# ---- a reseller's own percents, the daily limit, the card

def percent(m, plan):
    """What a reseller gets off this plan: their own for its section, else the one for everything."""
    return json.loads(m["percents"] or "{}").get(plan.get("type_id") or "-", m["agent"]) if m["agent"] else 0


def within(c, uid):
    """Refuses one purchase more than the owner allows this member in a day."""
    most = c.execute("SELECT daymax FROM member WHERE id=?" + shop.lock, (uid,)).fetchone()[0]
    if most:
        done = c.execute("""SELECT count(*) FROM sale WHERE uid=? AND requested IS NULL AND created>? AND request_hash<>'topup'
            AND state IN ('quoted','pending_review','approved')""", (uid, now() - DAY)).fetchone()[0]
        check(done < most, f"سقف خرید شما {most} سفارش در شبانه‌روز است؛ فردا دوباره بیایید یا به پشتیبانی پیام دهید.")


def no_card(c, uid):
    """Why this member may not pay to the bank card, or ""."""
    import growth

    hidden = c.execute("SELECT nocard FROM member WHERE id=?", (uid,)).fetchone()[0]
    if hidden:
        return "کارت به کارت برای حساب شما فعال نیست؛ روش دیگری انتخاب کنید."
    if growth.load(c).card_buyers and not c.execute(
            "SELECT 1 FROM sale WHERE uid=? AND state='approved' AND method NOT IN ('wallet','manual') AND amount>0", (uid,)).fetchone():
        return "کارت به کارت بعد از اولین پرداخت شما باز می‌شود؛ روش دیگری انتخاب کنید."
    return ""
