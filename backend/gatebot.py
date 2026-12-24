"""The owner's pages for gateways.py: keys, and for each gateway what it is offered for."""
import re
import gateways
from adminbot import HOME
from bossbot import digits
from gateways import KINDS, one, opened, ready, seal, store
from salesbot import BUY, GO, STOP, box, esc, hint, onoff, page, short
from shop import check, now


def at(c, ref):
    return one(c, next((g.id for g in gateways.every(c) if short(g.id) == ref), ""))


def gates(c, admin, origin):
    rows = gateways.every(c)
    return page("💳 <b>درگاه‌های پرداخت</b>", "روی نام هر درگاه بزنید تا کلید و تنظیماتش باز شود.",
                box(f"✅ روشن: <b>{sum(g.enabled and ready(g) for g in rows)}</b> از {len(rows)}"),
                hint("ترتیب همین‌جا، ترتیب دکمه‌های مشتری است.")), [
        [onoff(g.enabled and ready(g), "ye:" + short(g.id)), (f"💳 {g.name}", "ye:" + short(g.id))] for g in rows] + [[("🔙 روش‌های پرداخت", "gw")]]


def gate(c, admin, origin, ref):
    g = at(c, ref)
    on, turn = g.enabled and ready(g), lambda what: f"yt:{ref}:{what}:{g.version}"
    kind = KINDS.get(g.id)
    keys = opened(g) if kind and g.keys else {}
    masked = [f"🔑 {esc((kind.keys | kind.extra)[k])}: <code>…{esc(v[-4:])}</code>" for k, v in keys.items() if k in kind.keys | kind.extra]
    return page(f"💳 <b>{esc(g.name)}</b>",
                box(*(masked or (["🔑 کلید: <b>وارد نشده</b>"] if kind else [f"🔑 کلید: <b>{'از تنظیمات سرور' if ready(g) else 'روی سرور تنظیم نشده'}</b>"])),
                    f"🎁 کش‌بک شارژ: <b>{f'{g.cashback}% از {g.cashback_min:,} تومان به بالا' if g.cashback else 'مثل بقیهٔ روش‌ها'}</b>",
                    f"💰 کارمزد: <b>{gateways.PAYERS[g.payer]}</b>" if g.id == "noapay" else "",
                    f"🪙 ارز پایه: <b>{gateways.COINS.get(g.coin, 'انتخاب خود پلیسیو')}</b>" if g.id == "plisio" else "", head="تنظیم فعلی"),
                f"کلید را از پنل <b>{kind.site}</b> بگیرید و آنجا دامنهٔ سایت خودتان را ثبت کنید." if kind else "",
                hint("قیمت به دلار تبدیل می‌شود؛ نرخ از «قیمت به دلار» یا نرخ زندهٔ تتر می‌آید.") if kind and kind.crypto else "",
                hint("پیش از روشن کردن برای همه، یک خرید کوچک را خودتان تا آخر امتحان کنید.") if kind else ""), [
        *([[("⏸ خاموش کردن", turn("enabled"), STOP) if on else ("🟢 روشن کردن", turn("enabled"), BUY)]] if ready(g) else []),
        *([[("🔑 وارد کردن کلید" if not g.keys else "🔑 تغییر کلید", "+f:gkey:" + ref, GO)]] if kind else []),
        [onoff(g.buy, turn("buy")), ("🛒 برای خرید", turn("buy"))], [onoff(g.fill, turn("fill")), ("💰 برای شارژ کیف پول", turn("fill"))],
        [("🎁 کش‌بک", "+f:gcash:" + ref), ("✏️ نام", "+f:gname:" + ref)], [("▲ یک ردیف بالاتر", f"yu:{ref}:{g.version}")],
        *([[("💰 کارمزد با چه کسی؟", turn("payer"))], [onoff(g.inside, turn("inside")), ("💳 پرداخت داخل ربات", turn("inside"))]] if g.id == "noapay" else []),
        *([[("🪙 ارز پایه", "yc:" + ref)]] if g.id == "plisio" else []),
        *([[("🔄 بررسی کلید", "yk:" + ref, GO)]] if keys and kind.probe else []),
        *([[("🗑 پاک کردن کلید", "yd:" + ref, STOP)]] if g.keys else []), [("🔙 درگاه‌ها", "yg")]]


def fresh(g, seen):
    check(str(g.version) == seen, "این درگاه در این فاصله تغییر کرده است؛ دوباره بازش کنید.")


def turn(c, admin, origin, ref, what, seen):
    g = at(c, ref)
    fresh(g, seen)
    check(what in ("enabled", "buy", "fill", "payer", "inside"))
    if what == "payer":
        ways = list(gateways.PAYERS)
        store(c, admin, g, payer=ways[(ways.index(g.payer) + 1) % len(ways)])
    else:
        check(what != "inside" or g.inside or g.keys and opened(g).get("secret"),
              "برای پرداخت داخل ربات Webhook Secret هم لازم است؛ «تغییر کلید» را بزنید و در خط دوم بنویسیدش.")
        store(c, admin, g, **{what: not getattr(g, what)})
    return gate(c, admin, origin, ref)


def coins(c, admin, origin, ref):
    g = at(c, ref)
    rows = [("", "انتخاب خود پلیسیو"), *gateways.COINS.items()]
    return page("🪙 <b>ارز پایه</b>", "صفحهٔ پرداخت پلیسیو با این ارز باز می‌شود؛ مشتری همان‌جا می‌تواند ارز دیگری بردارد.",
                hint("همین ارز باید در پنل پلیسیو هم روشن باشد.")), [
        [onoff(g.coin == k, f"ym:{ref}:{k or '-'}:{g.version}"), (name, f"ym:{ref}:{k or '-'}:{g.version}")] for k, name in rows] + [[("🔙 بازگشت", "ye:" + ref)]]


def coin(c, admin, origin, ref, what, seen):
    g = at(c, ref)
    fresh(g, seen)
    check(what in ("-", *gateways.COINS))
    store(c, admin, g, coin="" if what == "-" else what)
    return coins(c, admin, origin, ref)


def probe(c, admin, ref, later, to):
    from nodebot import behind

    g = at(c, ref)
    kind = KINDS.get(g.id)
    check(kind and kind.probe and g.keys, "این کلید را فقط با یک خرید کوچک می‌شود امتحان کرد.")
    keys = opened(g)

    def work():
        try:
            return kind.probe(keys)
        except gateways.Refused as error:
            return ["🔴 درگاه این کلید را نپذیرفت.", f"📋 پاسخ: <code>{esc(str(error)[:120])}</code>"]
        except (gateways.httpx.HTTPError, KeyError, TypeError):
            return ["⚠️ اتصال به درگاه برقرار نشد؛ کمی بعد دوباره بزنید."]

    return behind(c, later, to, work, lambda c, lines: (page("🔄 <b>بررسی کلید</b>", box(*lines, head=esc(g.name))), [[("🔙 بازگشت", "ye:" + ref)]]))


def up(c, admin, origin, ref, seen):
    g = at(c, ref)
    fresh(g, seen)
    order = [x.id for x in gateways.every(c)]
    i = order.index(g.id)
    if i:
        order[i - 1], order[i] = order[i], order[i - 1]
        for n, x in [(order.index(x.id), x) for x in gateways.every(c)]:
            if x.position != n:
                store(c, admin, x, position=n)
    return gates(c, admin, origin)


def drop_ask(c, admin, origin, ref):
    g = at(c, ref)
    return page("🗑 <b>پاک کردن کلید</b>", box(f"💳 درگاه: <b>{esc(g.name)}</b>"),
                "درگاه خاموش می‌شود و پرداخت‌های نیمه‌کاره‌اش دیگر خودکار تأیید نمی‌شوند. پاک شود؟"), [
        [("❌ بله، پاک کن", f"yy:{ref}:{g.version}", STOP)], [("🔙 بازگشت", "ye:" + ref)]]


def drop(c, admin, origin, ref, seen):
    g = at(c, ref)
    fresh(g, seen)
    store(c, admin, g, enabled=False, keys="")
    return gate(c, admin, origin, ref)


ASK = {
    "gkey": ("🔑 <b>کلید درگاه</b>\n\nهر کدام را در یک خط و به همین ترتیب بنویسید.\n\n<i>رمز شده نگه داشته می‌شود. بعد از ثبت، پیام خودتان را از این گفتگو پاک کنید.</i>", "کلید"),
    "gcash": ("🎁 <b>کش‌بک این درگاه</b>\n\nدرصد و کمترین مبلغ شارژ را بنویسید؛ مثلاً <b>5 100000</b>\n\n<i>جای کش‌بک عمومی می‌نشیند. برای حذف، فقط - بنویسید.</i>", "درصد و کمترین مبلغ"),
    "gname": ("✏️ <b>نام درگاه</b>\n\nنامی را که مشتری روی دکمه می‌بیند بنویسید (تا 40 حرف).\n\n<i>برای برگشت به نام اول، فقط - بنویسید.</i>", "نام درگاه"),
}


def about(c, kind, ref):
    g = at(c, ref)
    return f"💳 <b>{esc(g.name)}</b>" + ("\n" + "\n".join(f"<b>{i}.</b> {esc(x)}" for i, x in enumerate([*KINDS[g.id].keys.values(), *(x + " (اختیاری)" for x in KINDS[g.id].extra.values())], 1)) if kind == "gkey" and g.id in KINDS else "")


def answered(c, admin, origin, kind, ref, text):
    g, text = at(c, ref), text.strip()
    if kind == "gkey":
        check(g.id in KINDS, "کلید این درگاه روی سرور تنظیم می‌شود.")
        kind_ = KINDS[g.id]
        names, given = [*kind_.keys, *kind_.extra], [x.strip() for x in text.split("\n") if x.strip()]
        check(len(kind_.keys) <= len(given) <= len(names) and all(re.fullmatch(r"[\x21-\x7e]{3,300}", x) for x in given),
              f"{len(kind_.keys)} کلید لازم است؛ هر کدام در یک خط و بدون فاصله.")
        store(c, admin, g, keys=seal(dict(zip(names, given))), inside=g.inside and (not kind_.extra or len(given) == len(names)))
    elif kind == "gname":
        check(0 < len(text) <= 40 and "\n" not in text, "نام باید یک خط و حداکثر 40 حرف باشد.")
        store(c, admin, g, title="" if text == "-" else text)
    else:
        found = re.fullmatch(r"\s*(\d{1,2})(?:\s+(\d{1,10}))?\s*", digits(text))
        check(text == "-" or found and 1 <= int(found[1]) <= 50, "درصد 1 تا 50 و بعد کمترین مبلغ را بنویسید؛ مثلاً 5 100000")
        store(c, admin, g, **(dict(cashback=0, cashback_min=0) if text == "-" else dict(cashback=int(found[1]), cashback_min=int(found[2] or 0), since=now())))
    return gate(c, admin, origin, ref)


ROUTES = {"yg": (gates, 0), "ye": (gate, 1), "yt": (turn, 3), "yu": (up, 2), "yd": (drop_ask, 1), "yy": (drop, 2),
          "yc": (coins, 1), "ym": (coin, 3)}
LATER = {"yk": (probe, 1)}
