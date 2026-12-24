"""What a customer does with a service of theirs beyond buying it, Telegram Stars, and the
small work the shop does by itself: hiding what is long over, trusting a known buyer's
receipt, a daily present in the channel. The screens are in carebot.py and storebot.py."""
import json
import math
import re
import secrets
import club
import growth
import shop
import words
from shop import check, key, now

DAY = 86400

# Shown until the owner writes lessons of their own.
GUIDES = [
    dict(id="wg-android", title="🤖 اندروید", links=[("📥 WireGuard", "https://play.google.com/store/apps/details?id=com.wireguard.android"),
                                                     ("📥 AmneziaWG", "https://play.google.com/store/apps/details?id=org.amnezia.awg")]),
    dict(id="wg-iphone", title="🍏 آیفون و آیپد", links=[("📥 WireGuard", "https://apps.apple.com/app/wireguard/id1441195209"),
                                                         ("📥 AmneziaWG", "https://apps.apple.com/app/amneziawg/id6478942365")]),
    dict(id="wg-windows", title="🪟 ویندوز و مک", links=[("📥 WireGuard", "https://www.wireguard.com/install/"),
                                                         ("📥 OpenVPN", "https://openvpn.net/client/")]),
]
STEPS = "\n".join(("یکی از برنامه‌های زیر را نصب کنید.",
                   "در ربات «سرویس‌های من» را باز کنید، سرویستان را بزنید و «لینک اتصال و QR» را بگیرید.",
                   "لینک را در مرورگر همان دستگاه باز کنید؛ فایل یا QR هر سرور آنجاست.",
                   "فایل را با برنامه باز کنید یا QR را در برنامه اسکن کنید.",
                   "اتصال را روشن کنید. اگر یک سرور کند بود، فایل سرور دیگری را اضافه کنید."))


DEVICES = {x["id"]: x["title"] for x in GUIDES} | {"linux": "🖥 لینوکس"}


def devices(g):
    """{id: name} of ours and of those the owner has added."""
    return DEVICES | g.devices


def apps(g, device):
    """[[name, link]] of a device: the owner's, else ours."""
    return g.apps[device] if device in g.apps else [list(x) for x in next((x["links"] for x in GUIDES if x["id"] == device), [])]


def guides(g):
    return [dict(id=k, title=title, links=apps(g, k), steps=STEPS, ours=True) for k, title in devices(g).items() if apps(g, k)]


# ---- a service made elsewhere, by its link

def claimable(c, uid, text):
    """The panels to ask for the account behind this link; refuses what is somebody's already."""
    from wui import client_for

    check(growth.load(c).claim, "افزودن کانفیگ فعلاً فعال نیست.")
    check(re.search(r"https?://\S{12,}", text), "لینک کامل سابسکریپشن را بفرستید.")
    return [(r["id"], client_for(c, r["id"])) for r in c.execute("SELECT id FROM wui_panel ORDER BY id")]


def look_on(panels, text):
    """(panel, the client W-UI has under this link), or None. Asks over the network."""
    for id, client in panels:
        page = 1
        while page <= 25:
            answer = client.request("GET", "clients", params={"perPage": 200, "page": page})
            for row in answer["items"]:
                if len(str(row.get("subId") or "")) >= 8 and str(row["subId"]) in text:
                    return id, row, client.subscription(row["id"])
            if page * 200 >= answer["total"]:
                break
            page += 1
    return None


def keep(c, uid, panel, row, link):
    """The found account becomes a service of this member, unless it has an owner."""
    from live import client_state

    provider, external = "wui:" + panel, str(row["id"])
    if shop.pg:
        c.execute("SELECT pg_advisory_xact_lock(70217)")
    held = c.execute("""SELECT s.uid FROM provider_service p JOIN service s ON s.id=p.service_id
        WHERE p.provider=? AND p.external_id=? AND s.archived=0""", (provider, external)).fetchone()
    check(not held, "این سرویس در حساب خودتان است." if held and held["uid"] == uid else "این سرویس قبلاً در حساب دیگری ثبت شده است.")
    is_now, sid = client_state(row), key()
    check(not is_now["off"], "این سرویس روی پنل خاموش است؛ به پشتیبانی پیام دهید.")
    c.execute("DELETE FROM provider_service WHERE provider=? AND external_id=?", (provider, external))
    c.execute("""INSERT INTO service(id,uid,kind,title,credential,ends,capacity,used,bytes_per_gb) VALUES(?,?,'config',?,?,?,?,?,?)""",
              (sid, uid, str(row.get("name") or "کانفیگ")[:80], shop.cipher().encrypt(link.encode()).decode(),
               is_now["ends"], is_now["capacity"], is_now["used"], 10**9))
    c.execute("INSERT INTO provider_service VALUES(?,?,?)", (sid, provider, external))
    shop.audit(c, uid, "claim", sid)
    return sid


# ---- pausing, hiding, and one help after the end

def over(s):
    return 0 < s["ends"] <= now() or bool(s["capacity"] and s["bytes_per_gb"] != 1 and s["used"] >= s["capacity"])


def may_hide(c, s):
    """What has ended; what still works only when the owner lets them, and when it can be cut on the panel."""
    return over(s) or bool(growth.load(c).discard and s["kind"] == "config" and (not s["paused"] or s["halted"] == 1) and c.execute(
        "SELECT 1 FROM provider_service WHERE service_id=? AND provider LIKE 'wui:%'", (s["id"],)).fetchone())


def hide(c, uid, s):
    check(may_hide(c, s), "فقط سرویس تمام‌شده را می‌توانید حذف کنید.")
    check(over(s) or not c.execute("""SELECT 1 FROM sale WHERE requested=? AND (state IN ('quoted','pending_review')
        OR state='approved' AND delivery<>'delivered')""", (s["id"],)).fetchone(), "برای این سرویس یک تمدید باز دارید؛ اول آن را تمام یا لغو کنید.")
    check(not growth.busy(c, s["id"]), "این سرویس سفارش نیمه‌کاره دارد؛ اول آن را تمام یا لغو کنید.")
    c.execute("UPDATE service SET archived=1 WHERE id=?", (s["id"],))
    shop.audit(c, uid, "archive", s["id"])
    if not over(s):  # It still works, so it is taken off the panel too.
        c.execute("INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
                  ("drop/" + s["id"], "power", json.dumps({"id": s["id"], "drop": True, "gone": True}), now()))


def may_halt(g, s):
    return g.halt and s["kind"] == "config" and not over(s) and (not s["paused"] or s["halted"] == 1)


def halting(c, uid, s):
    """The change to ask of the panel, and what to keep once it is done."""
    check(may_halt(growth.load(c), s), "این سرویس را فقط پشتیبانی روشن یا خاموش می‌کند.")
    off = not s["paused"]
    return shop.Manage(paused=off, days=0, gb=0), "UPDATE service SET halted=%d WHERE id=?" % off


def may_rescue(g, s):
    return g.rescue and s["kind"] == "config" and not s["paused"] and not s["rescued"] and over(s)


def rescuing(c, uid, s):
    g = growth.load(c)
    check(may_rescue(g, s), "کمک اضطراری برای این سرویس در دسترس نیست.")
    # Claimed first: two presses must not bring it twice.
    check(c.execute("UPDATE service SET rescued=1 WHERE id=? AND rescued=0", (s["id"],)).rowcount, "کمک اضطراری این سرویس استفاده شده است.")
    late = math.ceil(max(0, now() - s["ends"]) / DAY) if s["ends"] else 0
    return shop.Manage(paused=False, days=late + g.rescue_days if s["ends"] else 0, gb=g.rescue_gb if s["capacity"] else 0), None


# ---- Telegram Stars

def stars_for(g, tomans):
    return math.ceil(tomans / g.star_price)


def invoice(c, id, title, tomans):
    """How many Stars an order costs, and the link that takes them."""
    import bots
    from telegram import Unavailable

    g = growth.load(c)
    check(g.stars and g.star_price, "پرداخت با استارز فعلاً فعال نیست.")
    count = stars_for(g, tomans)
    check(count <= 100_000, "این مبلغ برای استارز زیاد است؛ روش دیگری انتخاب کنید.")
    try:
        link = bots.client(bots.get(c, "sales")).call(
            "createInvoiceLink", title=title[:32], description=f"سفارش {id[:8]} در فونیکس وریفای", payload=id, currency="XTR",
            prices=json.dumps([{"label": title[:32], "amount": count}]))
    except Unavailable:
        check(False, "تلگرام صورت‌حساب استارز را نساخت؛ کمی بعد دوباره امتحان کنید.", 502)
    return dict(count=count, url=link)


def star_order(c, id):
    return c.execute("SELECT * FROM sale WHERE id=? AND method='stars'" + shop.lock, (str(id),)).fetchone()


def star_check(c, query):
    """The answer Telegram waits for before it takes the Stars."""
    r = star_order(c, query.get("invoice_payload"))
    peer = str((query.get("from") or {}).get("id"))
    fine = (r and r["state"] == "quoted" and r["expires"] > now() and query.get("currency") == "XTR"
            and query.get("total_amount") == json.loads(r["snapshot"])["stars"]["count"]
            and c.execute("SELECT 1 FROM member WHERE id=? AND peer=? AND status='approved'", (r["uid"], peer)).fetchone())
    answer = dict(method="answerPreCheckoutQuery", pre_checkout_query_id=str(query.get("id")), ok=bool(fine))
    return answer if fine else dict(answer, error_message="مهلت این سفارش تمام شده است؛ از ربات سفارش تازه بسازید.")


def star_paid(c, paid):
    """Telegram has taken the Stars; also when that came a moment after the deadline."""
    from stock import allocate

    r = star_order(c, paid.get("invoice_payload"))
    if not r or r["state"] not in ("quoted", "expired"):
        return
    snap = json.loads(r["snapshot"])
    if paid.get("currency") != "XTR" or paid.get("total_amount") != snap["stars"]["count"]:
        return
    snap["stars"]["charge"] = str(paid.get("telegram_payment_charge_id"))[:200]
    c.execute("UPDATE sale SET state='approved',paid=?,snapshot=? WHERE id=?", (now(), json.dumps(snap), r["id"]))
    shop.audit(c, None, "approve", r["id"])
    shop.notify(c, r["uid"], words.say(c, "stars", count=snap["stars"]["count"]))
    if not allocate(c, r["id"]):
        shop.tell_owner(c, shop.WAITING.format(r["id"]), ("📦 دیدن سفارش", "i", r["id"]))


# ---- by itself, now and then (see growth.STEPS)

def sweep(c, g):
    """What ended long ago leaves the customer's list; nothing is touched on the panel."""
    if g.sweep:
        c.execute("""UPDATE service SET archived=1 WHERE archived=0 AND kind='config' AND ends>0 AND ends<=?
            AND NOT EXISTS(SELECT 1 FROM sale WHERE requested=service.id AND (state IN ('quoted','pending_review')
            OR (state='approved' AND delivery<>'delivered')))""", (now() - g.sweep_days * DAY,))


def trust(c, g):
    """The card receipt of someone who has bought before is accepted when nobody has looked at it in time."""
    if not g.trust:
        return
    admin, done = c.execute("SELECT id FROM member WHERE role='admin'").fetchone(), set()
    for r in list(c.execute("""SELECT sale.id,sale.uid,sale.amount FROM sale JOIN proof ON proof.sale_id=sale.id JOIN member m ON m.id=sale.uid
            WHERE sale.method='card' AND sale.state='pending_review' AND sale.created>? AND sale.review_required=0 AND sale.unique_price=1 AND sale.amount<=?
            AND m.status='approved' AND (SELECT max(created) FROM audit WHERE subject=sale.id)<=?
            AND EXISTS(SELECT 1 FROM sale old WHERE old.uid=sale.uid AND old.state='approved' AND old.amount>0 AND old.method<>'wallet')
            AND NOT EXISTS(SELECT 1 FROM updates WHERE updates.id='trust/'||sale.uid AND updates.at>?) ORDER BY sale.created""",
            (now() - g.trust_hours * 3600 if g.trust_hours else 0, g.trust_max, now() - g.trust_minutes * 60, now() - DAY))):
        # One a day for each buyer: a false receipt costs one order, not many.
        if r["uid"] in done:
            continue
        done.add(r["uid"])
        c.execute("DELETE FROM updates WHERE id=?", ("trust/" + r["uid"],))
        c.execute("INSERT INTO updates VALUES(?,?)", ("trust/" + r["uid"], now()))
        shop.settle(c, admin["id"], r["id"], shop.Decision(action="approve"))
        shop.tell_owner(c, f"✅ رسید خودکار تأیید شد\n\n💰 مبلغ: {r['amount']:,} تومان\nکسی تا {g.trust_minutes} دقیقه بررسی‌اش نکرد؛ لطفاً واریز را در حساب ببینید.",
                        ("🧾 دیدن سفارش", "i", r["id"]), room="receipt")


def drip(c, g):
    """One short account for everybody in the channel, every so many hours."""
    place, base = g.drip_channel or g.channel, g.drip_plan or g.trial_plan
    if not (g.drip and place and base):
        return
    admin = c.execute("SELECT id FROM member WHERE role='admin'").fetchone()
    for r in list(c.execute("SELECT id FROM updates WHERE id LIKE 'drip/%'")):
        _, nonce, state = r["id"].split("/")
        order = club.minted(c, nonce)
        if state == "made" and order and order[0]["service_id"]:
            s = c.execute("SELECT * FROM service WHERE id=?", (order[0]["service_id"],)).fetchone()
            c.execute("DELETE FROM updates WHERE id=?", (r["id"],))
            c.execute("INSERT INTO updates VALUES(?,?)", (f"drip/{nonce}/sent", now()))
            shop.to_place(c, place, words.say(c, "drip", link=shop.credential(s).split("\n")[0]))
    if not c.execute("SELECT 1 FROM updates WHERE id LIKE 'drip/%' AND at>?", (now() - g.drip_hours * 3600,)).fetchone():
        from stock import allocate

        # The trial plan need not be on sale, so it is recorded as the trial itself is.
        uid, nonce = club.shopper(c), secrets.token_hex(4)
        row = c.execute("SELECT body FROM resource WHERE kind='plan' AND id=?", (base,)).fetchone()
        if not uid or not row:
            return
        plan = json.loads(row[0])
        shop.prepare_plan(c, uid, plan, manual=True)
        if plan.get("wui_panel"):  # What is taken from the ready ones is as it is.
            plan.update({"gb": g.drip_gb, "unlimited_traffic": False} if g.drip_gb else {}, **({"days": g.drip_days} if g.drip_days else {}))
        allocate(c, growth.record(c, uid, {"plan": plan, "discount": 0, "base": 0, "granted_by": admin["id"], "drip": True}, 0, f"telegram/{nonce}/mint/0", "grant"))
        c.execute("INSERT INTO updates VALUES(?,?)", (f"drip/{nonce}/made", now()))


# ---- a present for one of the resellers

def raffle(c, admin, value, nonce):
    """A reseller who bought in the last thirty days, by chance; each has the same one."""
    found = [r["id"] for r in c.execute("""SELECT id FROM member m WHERE role='user' AND status='approved' AND agent>0
        AND EXISTS(SELECT 1 FROM sale WHERE sale.uid=m.id AND sale.state='approved' AND sale.paid>=? AND """ + growth.PAID + ") ORDER BY id", (now() - 30 * DAY,))]
    check(found, "هیچ همکاری در 30 روز گذشته خرید نکرده است.")
    uid = secrets.choice(found)
    shop.adjust(c, admin, shop.Credit(uid=uid, delta=value, reason="قرعه‌کشی همکاران", idem=f"telegram/{nonce}/raffle"))
    shop.notify(c, uid, f"🎉 شما برندهٔ قرعه‌کشی همکاران شدید!\n\n💰 جایزه: {value:,} تومان\nبه کیف پول شما اضافه شد.")
    return uid, len(found)
