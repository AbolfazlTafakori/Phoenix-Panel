"""The customer's screens for care.py: adding a config by its link, pausing, hiding and
rescuing a service. Whatever the panel must do is done after our reply, by afterwards()."""
import secrets
from fastapi import HTTPException
import bots
import care
import growth
import selling
import shop
from database import conn
from salesbot import BUY, GO, HOME, STOP, box, esc, for_owner, oops, own, page, pick, question, service, short
from shop import check, now


def afterwards(c, uid, later, work, shown):
    """Runs `work` once our reply is out, since the panel answers over the network, then sends
    shown(c, what it returned). What it refuses is shown as the reason."""
    def run():
        try:
            head, result = "", work()
        except HTTPException as error:
            head, result = oops(str(error.detail)), None
        except Exception:
            head, result = oops("پنل پاسخ نداد؛ کمی بعد دوباره امتحان کنید یا به پشتیبانی پیام دهید."), None
        with conn() as c:
            row, peer = bots.get(c, "sales"), c.execute("SELECT peer FROM member WHERE id=?", (uid,)).fetchone()[0]
            screen = (head, [[HOME]]) if head else shown(c, result)
        bots.deliver(row, peer, for_owner(screen) if peer == row["owner_id"] else screen)

    later.append(run)
    return page("⏳ <b>در حال انجام…</b>", "نتیجه همین‌جا می‌آید."), [[HOME]]


def fresh(c, uid, nonce):
    check(c.execute("INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", (f"care/{uid}/{nonce}", now())).rowcount, "این کار همین حالا انجام شد.")


# ---- a config made elsewhere

def claim_ask(c, uid, origin):
    check(growth.load(c).claim, "افزودن کانفیگ فعلاً فعال نیست.")
    return question("claim", "➕ <b>افزودن کانفیگ</b>", "لینک سابسکریپشن را بفرستید تا همان سرویس به «سرویس‌های من» اضافه شود و از همین‌جا مصرف و تمدیدش را ببینید."), "لینک سابسکریپشن"


def claimed(c, uid, origin, text, later):
    if not selling.tries(c, uid, "claim", 5):
        return oops("چند بار امتحان کرده‌اید؛ یک ساعت بعد دوباره بزنید."), [[HOME]]
    panels = care.claimable(c, uid, text)

    def work():
        found = care.look_on(panels, text)
        check(found, "این لینک روی سرورهای ما پیدا نشد. لینک را کامل و بدون تغییر بفرستید.")
        with conn(True) as c:
            return care.keep(c, uid, *found)

    def shown(c, sid):
        text, rows = service(c, uid, origin, short(sid))
        return page("✅ کانفیگ به سرویس‌های شما اضافه شد.", text), rows

    return afterwards(c, uid, later, work, shown)


# ---- pausing, hiding, one help after the end

def extras(c, g, s, ref):
    """The buttons of these on the page of a service."""
    rows = []
    if care.may_rescue(g, s):
        rows.append([("🚀 کمک اضطراری (یک بار)", "re:" + ref, BUY)])
    if care.may_halt(g, s):
        rows.append([("🟢 روشن کردن سرویس", "ha:" + ref, BUY) if s["paused"] else ("⏸ خاموش کردن موقت", "ha:" + ref, STOP)])
    if care.may_hide(c, s):
        rows.append([("🗑 حذف از فهرست" if care.over(s) else "🗑 حذف کانفیگ", "hi:" + ref, STOP)])
    return rows


def hide_ask(c, uid, origin, ref):
    s = pick(own(c, uid), ref)
    check(care.may_hide(c, s), "فقط سرویس تمام‌شده را می‌توانید حذف کنید.")
    return page("🗑 <b>حذف کانفیگ</b>", box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>"),
                "⚠️ بعد از حذف، دیگر نمی‌توانید همین سرویس را تمدید کنید." if care.over(s) else
                "⚠️ این سرویس هنوز اعتبار دارد. با حذف، همین حالا برای همیشه قطع می‌شود و پول باقی‌مانده‌اش برنمی‌گردد.", "حذف شود؟"), [
        [("❌ بله، حذف کن", "hy:" + ref, STOP)], [("🔙 بازگشت", "v:" + ref)]]


def hide(c, uid, origin, ref):
    care.hide(c, uid, pick(own(c, uid), ref))
    return "✅ <b>از فهرست شما حذف شد</b>", [[("📦 سرویس‌های من", "s", GO)], [HOME]]


ASKS = {"ha": ("⏸ <b>خاموش یا روشن کردن سرویس</b>", "وقتی خاموش است، هیچ دستگاهی وصل نمی‌شود؛ زمان سرویس ولی می‌گذرد.", "انجام شود؟", "hg"),
        "re": ("🚀 <b>کمک اضطراری</b>", "سرویستان تمام شده و الان نمی‌توانید تمدید کنید؟ یک بار، کمی زمان و حجم مهمان ما باشید.", "فعال شود؟", "rg")}


def ask(kind):
    def screen(c, uid, origin, ref):
        s, g = pick(own(c, uid), ref), growth.load(c)
        check((care.may_halt if kind == "ha" else care.may_rescue)(g, s), "این کار برای این سرویس در دسترس نیست.")
        title, about, sure, go = ASKS[kind]
        gift = box(*[f"📅 زمان: <b>{g.rescue_days} روز</b>"] * bool(s["ends"]), *[f"📊 حجم: <b>{g.rescue_gb} گیگابایت</b>"] * bool(s["capacity"])) if kind == "re" else ""
        return page(title, box(f"📦 سرویس: <b>{esc(s['label'] or s['title'])}</b>"), about, gift, sure), [
            [("✅ بله", f"{go}:{ref}:{secrets.token_hex(4)}", BUY)], [("🔙 بازگشت", "v:" + ref)]]
    return screen


def do(plan):
    """A press that changes the service on the panel, then keeps what goes with it."""
    def press(c, uid, origin, ref, nonce, later):
        s = pick(own(c, uid), ref)
        fresh(c, uid, nonce)
        change, after = plan(c, uid, s)

        def work():
            try:
                shop.change(s["id"], change, lambda c: uid)
            except Exception:
                # It did not happen, so a help that was claimed is not spent.
                with conn(True) as c:
                    c.execute("UPDATE service SET rescued=0 WHERE id=? AND ?=1", (s["id"], int(after is None)))
                raise
            if after:
                with conn(True) as c:
                    c.execute(after, (s["id"],))

        return afterwards(c, uid, later, work, lambda c, _: service(c, uid, origin, ref))
    return press


ROUTES = {"cm": (claim_ask, 0), "hi": (hide_ask, 1), "hy": (hide, 1), "ha": (ask("ha"), 1), "re": (ask("re"), 1)}
LATER = {"hg": (do(care.halting), 2), "rg": (do(care.rescuing), 2)}
