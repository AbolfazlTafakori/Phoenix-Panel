"""Buying several at once, a plan of the customer's own size, codes typed in the bot,
connection links, and handing a config over to another member."""
import hashlib
import json
from fastapi import HTTPException
import growth
import shop
from shop import check, now, notify

# Not a name a plan can have, so it never meets one of the owner's.
CUSTOM = "~custom"


def tries(c, uid, what, most=10):
    """Counts guesses. The caller must answer, not refuse: a refusal would undo the count."""
    bucket = hashlib.sha256(f"{what}:{uid}".encode()).hexdigest()
    c.execute("DELETE FROM rate WHERE until<=?", (now(),))
    c.execute("INSERT INTO rate VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET hits=rate.hits+1", (bucket, now() + 3600))
    return c.execute("SELECT hits FROM rate WHERE bucket=?", (bucket,)).fetchone()[0] <= most


# ---- discount codes

def codes(c):
    return [dict(json.loads(r["body"]), id=r["id"]) for r in c.execute(
        "SELECT id,body FROM resource WHERE kind='coupon' AND enabled=1")]


def find_code(c, text, uid):
    """(code, "") or (None, why not)."""
    rows = codes(c)
    code = next((x for x in rows if x["id"] == text), None) or next((x for x in rows if x["id"].lower() == text.lower()), None)
    if not code:
        return None, "این کد تخفیف معتبر نیست."
    spent = c.execute("SELECT count(*) FROM sale WHERE coupon=? AND state IN ('quoted','pending_review','approved','revoked')",
                      (code["id"],)).fetchone()[0]
    if spent >= code["limit"]:
        return None, "ظرفیت این کد تخفیف تمام شده است."
    why = shop.coupon_refused(c, uid, code)
    return (None, why) if why else (code, "")


def best(c, uid, plan, service, code):
    """(percent, tag, code to send with the order), chosen exactly as shop.place() will."""
    percent, tag = growth.deal(c, uid, plan, service)
    if code and not shop.coupon_refused(c, uid, code) and code["percent"] >= percent:
        return code["percent"], "code", code["id"]
    return percent, tag, ""


# ---- several at once, from the wallet

def many(c, uid, plan, count, idem):
    g = growth.load(c)
    check(g.bulk and plan["category"] == "config" and plan.get("price") and 2 <= count <= g.bulk_max,
          "خرید انبوه این پلن فعال نیست.")
    for i in range(count):
        shop.place(c, uid, shop.Quote(plan=plan["id"], method="wallet", rules=plan["rules"], idem=f"{idem}/{i}"),
                   deal=(growth.bulk_rate(c, uid, g, plan), "bulk"), quiet=True)
    notify(c, uid, f"🛒 خرید انبوه ثبت شد\n\n💎 پلن: {plan['title']}\n📦 تعداد: {count} عدد\n\nکانفیگ‌ها یکی‌یکی تحویل می‌شوند.")


# ---- a plan of the customer's own size

def custom(c, gb, days):
    g = growth.load(c)
    row = c.execute("SELECT body FROM resource WHERE kind='plan' AND id=?", (g.custom_plan,)).fetchone()
    check(g.custom and row, "پلن دلخواه فعلاً فعال نیست.")
    # No gigabytes is no limit, where the owner sells that.
    check((1 <= gb <= g.custom_gb_max or gb == 0 and g.custom_endless) and 1 <= days <= g.custom_days_max, "این مقدار بیرون از محدوده است.")
    base = json.loads(row[0])
    check(base["category"] == "config", "پلن دلخواه فعلاً فعال نیست.")
    if not gb:
        return dict(base, id=CUSTOM, title=f"پلن دلخواه · نامحدود · {days} روز", gb=1, days=days, old_price=0,
                    price=days * g.custom_endless, unlimited_traffic=True)
    return dict(base, id=CUSTOM, title=f"پلن دلخواه · {gb} گیگ · {days} روز", gb=gb, days=days, old_price=0,
                price=gb * g.custom_gb_price + days * g.custom_day_price, unlimited_traffic=False)


def place_custom(c, uid, plan, method, destination, idem):
    # Made on the panel and servers of the plan the owner chose for it.
    ready = shop.prepare_plan(c, uid, dict(plan, id=growth.load(c).custom_plan))
    return shop.place(c, uid, shop.Quote(plan=CUSTOM, method=method, destination=destination, rules=plan["rules"], idem=idem),
                      plan=dict(ready, id=CUSTOM))


def same(c, plan):
    """Whether an ordered plan of this kind is still sold on the same terms."""
    try:
        fresh = custom(c, 0 if plan.get("unlimited_traffic") else plan["gb"], plan["days"])
    except HTTPException:
        return False
    return all(plan.get(k) == v for k, v in fresh.items())


# ---- handing over

def receiver(c, uid, name):
    return c.execute("SELECT id,username FROM member WHERE username=? AND id<>? AND role='user' AND status='approved'",
                     (name.strip().lstrip("@").lower(), uid)).fetchone()


def give(c, uid, sid, to):
    check(growth.load(c).transfer, "انتقال کانفیگ فعلاً فعال نیست.")
    s = shop.service(c, uid, sid, True)
    check(s["kind"] == "config" and not s["paused"] and not s["archived"], "این سرویس قابل انتقال نیست.")
    check(not growth.busy(c, sid), "این سرویس سفارش نیمه‌کاره دارد؛ اول آن را تمام یا لغو کنید.")
    people = {r["id"]: r["username"] for r in c.execute("SELECT id,username FROM member WHERE id IN (?,?) AND status='approved' AND role='user'", (uid, to))}
    check(uid != to and len(people) == 2, "این کاربر در دسترس نیست.")
    # What the last owner chose for it, paying from their wallet above all, stays with them.
    c.execute("UPDATE service SET uid=?,label='',mute=0,autorenew=0 WHERE id=? AND uid=?", (to, sid, uid))
    shop.audit(c, uid, "give", sid)
    notify(c, uid, f"📤 کانفیگ منتقل شد\n\n📦 سرویس: {s['title']}\n👤 گیرنده: {people[to]}")
    notify(c, to, f"📥 یک کانفیگ به شما رسید\n\n📦 سرویس: {s['title']}\n👤 فرستنده: {people[uid]}\n\n⚠️ فرستنده هم لینک اتصال آن را دارد.")
