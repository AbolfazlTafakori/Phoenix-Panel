"""The owner's pages for the panels and their servers (see nodes.py), a plan from nothing and what it
is sold on, the apps of each device, and the picture of the site. Also a few ways straight in from
the menu: the address of the web panel, a private message, a reseller to let go of."""
import base64
import json
import re
import secrets
from urllib.parse import urlsplit
import care
import growth
import nodes
import shop
from adminbot import HOME, member_button, person, plan_rows, resource
from salesbot import BUY, EMOJI, GO, STOP, box, esc, hint, onoff, page, pick, short
from shop import check, cipher, key, now
from storebot import digits

UP = ("up", "active", "running", "online")
SWITCHES = {"sells": "🛒 فروش تازه", "renews": "🔄 تمدید سرویس‌ها", "extends": "➕ حجم و زمان اضافه"}


# ---- straight in from the menu

def address(c, admin, origin):
    return page("🔗 <b>آدرس پنل وب</b>", box(f"<code>{esc(origin)}</code>"), "در هر مرورگری باز می‌شود؛ با نام کاربری و رمز مدیر وارد شوید.",
                hint("لینک ورود بدون رمز نمی‌سازیم؛ هر کس به آن می‌رسید، صاحب فروشگاه می‌شد.")), [
        [("📋 کپی آدرس", "copy:" + origin, GO)], [("🌐 باز کردن در مرورگر", origin)], [HOME]]


def farewell(c, admin, origin):
    rows = list(c.execute("SELECT id,fullName,username,agent FROM member WHERE role='user' AND agent>0 ORDER BY agent DESC,id LIMIT 40"))
    return page("❌ <b>پایان همکاری</b>", "تخفیف همیشگی‌اش برداشته می‌شود و به خودش هم گفته می‌شود. سرویس‌هایش سر جایشان می‌مانند." if rows else "الان همکاری ندارید."), [
        [(f"❌ {(r['fullName'] or r['username'])[:30]} · {r['agent']}%", "na:" + short(r["id"]), STOP)] for r in rows] + [
        [("🔙 همکاران فروش", "gl")]]


def farewell_ask(c, admin, origin, ref):
    m = person(c, ref)
    check(m["agent"], "این کاربر همکار نیست.")
    return page("❌ <b>پایان همکاری</b>", box(f"👤 همکار: <b>{esc(m['fullName'])}</b>", f"🎁 تخفیف: <b>{m['agent']}%</b>"), "همکاری پایان یابد؟"), [
        [("❌ بله، پایان بده", f"gs:{ref}:0", STOP)], [("🔙 بازگشت", "gn")]]


# ---- panels

def panel_rows(c):
    return list(c.execute("SELECT * FROM wui_panel ORDER BY title,id"))


def node_keys(c, action, panels=None):
    """A button for each server the panels have now, or those of `panels`; its panel is named when there are several."""
    titles = {p["id"]: p["title"] for p in panel_rows(c) if panels is None or p["id"] in panels}
    return [[(f"🖥 {(n['name'] or n['title'])[:34]}" + (f" · {titles[n['panel']][:16]}" if len(titles) > 1 else ""), f"{action}:{short(n['id'])}", GO)]
            for n in list(nodes.every(c).values())[:40] if n["live"] and n["panel"] in titles]


def servers(c, admin, origin):
    panels, known, holds = panel_rows(c), nodes.every(c), nodes.holds(c)
    rows = []
    for p in panels:
        rows.append([(f"⚙️ {p['title'][:40]}", "np:" + short(p["id"]), GO)])
        for (panel, t), n in known.items():
            if panel == p["id"]:
                mark = "🔴" if not n["live"] else "⏸" if not n["sells"] else "🟢"
                rows.append([(f"{mark} {(n['name'] or n['title'])[:40]} · {holds.get((panel, t), 0)} سرویس", "nd:" + short(n["id"]))])
    return page("🖥 <b>مدیریت سرورها</b>", box(f"🌐 پنل: <b>{len(panels)}</b>", f"🖥 سرور: <b>{len(known)}</b>") if panels else "هنوز پنلی وصل نکرده‌اید.",
                "روی هر سرور بزنید تا نام، فروش، تمدید و ظرفیتش را تنظیم کنید." if known else "«خواندن از پنل‌ها» را بزنید تا سرورها اینجا بیایند." if panels else ""), rows + (
        [[("🔄 خواندن از پنل‌ها", "nr", GO)], [("📊 آمار پنل‌ها", "xu", GO)]] if panels else []) + [[("➕ ثبت پنل تازه", "+f:nnew", BUY)], [HOME]]


def behind(c, later, to, work, shown):
    """Runs `work` over the network once our reply is out, then sends shown(c, its result)."""
    import bots
    from database import conn

    row = bots.get(c, "sales")

    def run():
        found = work()
        with conn(True) as c:
            screen = shown(c, found)
        bots.deliver(row, to, screen)

    later.append(run)
    return page("⏳ <b>در حال پرسیدن از پنل‌ها…</b>", "نتیجه همین‌جا می‌آید."), [[HOME]]


def clients(c):
    from wui import client_for

    panels = [(p["id"], p["title"], client_for(c, p["id"])) for p in panel_rows(c)]
    check(panels, "هنوز پنلی وصل نکرده‌اید.")
    return panels


def scan(c, admin, later, to):
    panels = clients(c)

    def work():
        out = []
        for id, title, client in panels:
            try:
                out.append((id, title, client.tunnels()))
            except Exception:
                out.append((id, title, None))
        return out

    def shown(c, found):
        for id, _, tunnels in found:
            if tunnels is not None and c.execute("SELECT 1 FROM wui_panel WHERE id=?", (id,)).fetchone():
                nodes.saw(c, id, tunnels)
        text, rows = servers(c, admin, "")
        return page(*(f"⚠️ پنل «{esc(title)}» پاسخ نداد." for _, title, tunnels in found if tunnels is None), text), rows

    return behind(c, later, to, work, shown)


def online(client, most=10):
    """How many accounts are connected this moment; None when there are too many to look through."""
    n = 0
    for number in range(1, most + 1):
        answer = client.request("GET", "clients", params={"perPage": 200, "page": number, "status": "active"})
        n += sum(int(x.get("onlineNow") or 0) > 0 for x in answer["items"])
        if number * 200 >= answer["total"]:
            return n
    return None


def figures(c, admin, later, to):
    panels = clients(c)

    def work():
        cards = []
        for _, title, client in panels:
            try:
                count = lambda **q: client.request("GET", "clients", params={"perPage": 1, **q})["total"]
                tunnels, live = client.tunnels(), online(client)
                cards.append(box(f"👥 اکانت: <b>{count()}</b>", *([f"⚡ آنلاین: <b>{live}</b>"] if live is not None else []), f"🟢 فعال: <b>{count(status='active')}</b>",
                                 f"⌛ منقضی: <b>{count(status='expired')}</b>", f"🔴 حجم تمام: <b>{count(status='exhausted')}</b>", f"⏸ خاموش: <b>{count(status='disabled')}</b>",
                                 *(f"{'🟢' if t['status'] in UP else '▫️'} {esc(str(t['name'])[:40])}: {esc(str(t['status']))}" for t in tunnels[:20]),
                                 head=f"🖥 {esc(title[:40])} · {len(tunnels)} سرور"))
            except Exception:
                cards.append(box("⚠️ پاسخ نداد.", head=f"🖥 {esc(title[:40])}"))
        return cards

    return behind(c, later, to, work, lambda c, cards: (page("📊 <b>آمار پنل‌ها</b>", *cards), [[("🔄 به‌روزرسانی", "xu", GO)], [("🖥 مدیریت سرورها", "sv", GO)], [HOME]]))


def panel(c, admin, origin, ref):
    p = pick(panel_rows(c), ref)
    p = c.execute("SELECT * FROM wui_panel WHERE id=?", (p["id"],)).fetchone()
    n = c.execute("SELECT count(*) FROM provider_service p JOIN service s ON s.id=p.service_id WHERE s.archived=0 AND p.provider=?", ("wui:" + p["id"],)).fetchone()[0]
    plans = c.execute("SELECT count(*) FROM wui_plan WHERE panel=?", (p["id"],)).fetchone()[0]
    return page(f"⚙️ <b>{esc(p['title'])}</b>", box(f"🌐 آدرس: <code>{esc(p['base_url'])}</code>", f"📦 سرویس مشتری: <b>{n}</b>", f"💎 پلن وصل‌شده: <b>{plans}</b>")), [
        [("✏️ نام پنل", "+f:ntitle:" + ref), ("🔑 تغییر آدرس و توکن", "+f:nlogin:" + ref)], [("🗑 حذف پنل", "nx:" + ref, STOP)], [("🔙 سرورها", "sv")]]


def panel_ask(c, admin, origin, ref):
    p = pick(panel_rows(c), ref)
    why = nodes.busy(c, p["id"])
    check(not why, why)
    plans = c.execute("SELECT count(*) FROM wui_plan WHERE panel=?", (p["id"],)).fetchone()[0]
    return page("🗑 <b>حذف پنل</b>", box(f"⚙️ پنل: <b>{esc(p['title'])}</b>", f"💎 پلن وصل‌شده: <b>{plans}</b>"),
                "فقط از فروشگاه برداشته می‌شود؛ روی خود پنل چیزی پاک نمی‌شود. پلن‌های وصل به آن دیگر خودکار تحویل نمی‌شوند.\n\nحذف شود؟"), [
        [("❌ بله، حذف کن", "ny:" + ref, STOP)], [("🔙 بازگشت", "np:" + ref)]]


def panel_drop(c, admin, origin, ref):
    p = pick(panel_rows(c), ref)
    nodes.forget(c, p["id"])
    shop.audit(c, admin, "wui-forget", p["id"])
    return servers(c, admin, origin)


def reach(url, token):
    """(base address, client, its servers) of a panel that surely answers; refuses anything else."""
    from wui import WUI, discover

    at = urlsplit(url)
    check(at.scheme == "https" and at.hostname and not (at.username or at.password or at.query or at.fragment), "آدرس کامل پنل را با https بنویسید.")
    check(token.startswith("wuo_"), "توکن اپراتور W-UI با wuo_ شروع می‌شود.")
    base = at.geturl().rstrip("/")
    client = WUI(base, token)
    client.timeout = 8
    return base, client, discover(client)


# ---- one server

def node_of(c, ref):
    return pick(list(nodes.every(c).values()), ref)


def node(c, admin, origin, ref):
    n = node_of(c, ref)
    held = nodes.holds(c).get((n["panel"], n["tunnel"]), 0)
    title = c.execute("SELECT title FROM wui_panel WHERE id=?", (n["panel"],)).fetchone()[0]
    names = [p["title"] for p in plan_rows(c) if (n["panel"], n["tunnel"]) in bound(c).get(p["id"], ())]
    return page(f"🖥 <b>{esc(n['name'] or n['title'])}</b>", "" if n["live"] else "⚠️ این سرور دیگر روی پنل نیست.",
                box(f"⚙️ پنل: <b>{esc(title)}</b>", f"▫️ نام روی پنل: <b>{esc(n['title'])}</b>", f"📦 سرویس فعال: <b>{held}</b>" + (f" از {n['cap']}" if n["cap"] else ""),
                    f"👥 فروش به: <b>{nodes.WHO[n['who']]}</b>", f"💎 پلن: <b>{'، '.join(map(esc, names[:6])) or 'ندارد'}</b>"),
                hint("پلنی که همهٔ سرورهایش بسته باشد، از فروش کنار می‌رود. سرویس‌های فروخته‌شده دست نمی‌خورند.")), [
        [onoff(n[k], f"nt:{ref}:{k}:{1 - n[k]}"), (label, f"nt:{ref}:{k}:{1 - n[k]}")] for k, label in SWITCHES.items()] + [
        [(("✅ " if n["who"] == k else "") + label, f"nw:{ref}:{k or 'all'}")] for k, label in nodes.WHO.items()] + [
        [("✏️ نام و پرچم", "+f:nname:" + ref), ("📦 ظرفیت", "+f:ncap:" + ref)], [("🔙 سرورها", "sv")]]


def node_set(c, admin, ref, field, value):
    n = node_of(c, ref)
    c.execute(f"UPDATE node SET {field}=? WHERE id=?", (value, n["id"]))
    shop.audit(c, admin, "node", n["id"])


def node_turn(c, admin, origin, ref, what, on):
    check(what in SWITCHES and on in ("0", "1"))
    node_set(c, admin, ref, what, int(on))
    return node(c, admin, origin, ref)


def node_who(c, admin, origin, ref, who):
    who = "" if who == "all" else who
    check(who in nodes.WHO)
    node_set(c, admin, ref, "who", who)
    return node(c, admin, origin, ref)


# ---- what a plan is sold on, and where it stands

def bound(c):
    """{plan: {(panel, tunnel)}}."""
    return c.once("wui_plan", "bound", lambda: {r["plan"]: {(r["panel"], t) for t in nodes.tunnels_of(r)} for r in c.execute("SELECT * FROM wui_plan")})


def plan_servers(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    mine, known = bound(c).get(p["id"], set()), nodes.every(c)
    titles = {x["id"]: x["title"] for x in panel_rows(c)}
    many = len(titles) > 1
    label = lambda n: f"🖥 {(n['name'] or n['title'])[:34]}" + (f" · {titles[n['panel']][:18]}" if many else "")
    rows = [] if p["category"] == "panel" else [
        [onoff(at in mine, f"nj:{ref}:{short(n['id'])}:{int(at not in mine)}"), (label(n), f"nj:{ref}:{short(n['id'])}:{int(at not in mine)}")] for at, n in list(known.items())[:45]]
    return page("🖥 <b>سرورهای این پلن</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>", *(f"✅ {esc(nodes.called(c, *at))}" for at in sorted(mine))),
                "سرور پنل نمایندگی را از پنل وب انتخاب کنید، چون دسترسی نماینده باید بررسی شود." if p["category"] == "panel" else
                "خریدار روی همهٔ سرورهای روشن اکانت می‌گیرد. همهٔ سرورهای یک پلن باید از یک پنل باشند." if known else
                "هنوز سروری اینجا نیست؛ اول از «مدیریت سرورها»، «خواندن از پنل‌ها» را بزنید."), rows + [[("🖥 مدیریت سرورها", "sv", GO)], [("🔙 بازگشت", "pq:" + ref)]]


def plan_server(c, admin, origin, ref, at, on):
    p, n = pick(plan_rows(c), ref), node_of(c, at)
    check(p["category"] == "config" and on in ("0", "1"))
    mine = {t for panel_, t in bound(c).get(p["id"], ()) if panel_ == n["panel"]}
    check(on == "0" or n["live"], "این سرور دیگر روی پنل نیست.")
    mine = sorted(mine | {n["tunnel"]} if on == "1" else mine - {n["tunnel"]})
    if mine:
        c.execute("""INSERT INTO wui_plan(plan,panel,tunnel,tunnels) VALUES(?,?,?,?) ON CONFLICT(plan) DO UPDATE SET
                  panel=excluded.panel,tunnel=excluded.tunnel,tunnels=excluded.tunnels""", (p["id"], n["panel"], mine[0], json.dumps(mine)))
    else:
        c.execute("DELETE FROM wui_plan WHERE plan=? AND panel=?", (p["id"], n["panel"]))
    shop.audit(c, admin, "wui-bind", p["id"])
    return plan_servers(c, admin, origin, ref)


def types(c, category):
    return [t for t in (dict(json.loads(r["body"]), id=r["id"]) for r in c.execute("SELECT id,body FROM resource WHERE kind='type' ORDER BY id")) if t["category"] == category]


def plan_section(c, admin, origin, ref):
    p = pick(plan_rows(c), ref)
    seen = p.get("version", 0)
    return page("📋 <b>دستهٔ این پلن</b>", box(f"💎 پلن: <b>{esc(p['title'])}</b>"), "در کدام دسته فروخته شود؟",
                hint("هر سرویس فقط با پلن‌های دستهٔ خودش تمدید می‌شود.")), [
        [(("✅ " if p.get("type_id") == t["id"] else "📋 ") + t["title"][:40], f"nm:{ref}:{short(t['id'])}:{seen}")] for t in types(c, p["category"])[:40]] + [[("🔙 بازگشت", "pq:" + ref)]]


def plan_moved(c, admin, origin, ref, to, seen):
    from storebot import plan_more

    d = resource(c, "plan", pick(plan_rows(c), ref)["id"])
    check(str(d.version) == seen, "این پلن در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    shop.store(c, admin, d.model_copy(update={"type_id": pick(types(c, d.category), to)["id"]}))
    return plan_more(c, admin, origin, ref)


def section_idle(c, type):
    """The plans that go with a section: those that are off and were never sold. Any other keeps it."""
    g, rows = growth.load(c), [p for p in plan_rows(c) if p.get("type_id") == type]
    used = [p for p in rows if p["on"] or p["id"] in (g.trial_plan, g.custom_plan, g.drip_plan, *g.trial_more) or shop.sold(c, p["id"])
            or c.execute("SELECT 1 FROM stock WHERE plan=?", (p["id"],)).fetchone()
            or c.execute("SELECT 1 FROM sale WHERE state IN ('quoted','pending_review') AND snapshot LIKE ?", (f'%"id": "{p["id"]}"%',)).fetchone()]
    check(not used, f"{len(used)} پلن در این دسته در حال فروش است یا فروش داشته؛ اول آن‌ها را به دستهٔ دیگری ببرید یا حذف کنید.")
    return rows


def section_ask(c, admin, origin, ref):
    from storebot import type_of

    d = type_of(c, ref)
    idle = section_idle(c, d.id)
    return page("🗑 <b>حذف دسته</b>", box(f"📋 دسته: <b>{esc(d.title)}</b>", *([f"💎 همراه با {len(idle)} پلن خاموش که هیچ‌وقت فروش نداشته"] if idle else [])), "برای همیشه حذف شود؟"), [
        [("❌ بله، حذف کن", f"ky:{ref}:{d.version}", STOP)], [("🔙 بازگشت", "kv:" + ref)]]


def section_drop(c, admin, origin, ref, seen):
    from storebot import sections, type_of

    d = type_of(c, ref)
    check(str(d.version) == seen, "این دسته در این فاصله تغییر کرده است؛ دوباره بازش کنید.")
    for p in section_idle(c, d.id):
        c.execute("DELETE FROM wui_plan WHERE plan=?", (p["id"],))
        c.execute("DELETE FROM resource WHERE kind='plan' AND id=?", (p["id"],))
        shop.audit(c, admin, "plan", p["id"])
    c.execute("DELETE FROM resource WHERE kind='type' AND id=?", (d.id,))
    c.execute("UPDATE service SET type='' WHERE type=?", (d.id,))
    g = growth.load(c)
    if any(x.type == d.id for x in g.offers):
        growth.store(c, admin, g.version, offers=[x.model_dump() for x in g.offers if x.type != d.id])
    shop.audit(c, admin, "type", d.id)
    return sections(c, admin, origin)


# ---- the apps of each device

def devices(c, admin, origin):
    g = growth.load(c)
    return page("📥 <b>تنظیمات دستگاه‌ها</b>", "برنامه‌هایی که مشتری برای هر دستگاه، در «آموزش اتصال» می‌بیند."), [
        [(f"{title} · {len(care.apps(g, k))} برنامه", "nv:" + short(k))] for k, title in care.devices(g).items()] + (
        [[("➕ دستگاه تازه", "+f:device", BUY)]] if len(g.devices) < 8 else []) + [[("🔙 تنظیمات ربات", "tx")]]


def device_of(c, ref):
    k = next((k for k in care.devices(growth.load(c)) if short(k) == ref), None)
    check(k, "این دستگاه پیدا نشد.")
    return k


def device(c, admin, origin, ref):
    k, g = device_of(c, ref), growth.load(c)
    rows = care.apps(g, k)
    return page(f"<b>{esc(care.devices(g)[k])}</b>", box(*(f"▫️ {esc(title)}\n{esc(link)}" for title, link in rows)) if rows else "برنامه‌ای ندارد و به مشتری نشان داده نمی‌شود."), [
        [(f"🗑 حذف {title.removeprefix('📥 ')}", f"nz:{ref}:{short(link)}", STOP)] for title, link in rows] + [[("➕ افزودن برنامه", "+f:napp:" + ref, BUY)]] + (
        [[("✏️ نام دستگاه", "+f:device:" + ref, GO), ("🗑 حذف دستگاه", "nb:" + ref, STOP)]] if k in g.devices else []) + [[("🔙 دستگاه‌ها", "ns")]]


def device_ask(c, admin, origin, ref):
    g, k = growth.load(c), device_of(c, ref)
    check(k in g.devices, "دستگاه‌های خود ربات حذف نمی‌شوند؛ برنامه‌هایش را بردارید تا به مشتری نشان داده نشود.")
    return page("🗑 <b>حذف دستگاه</b>", box(f"<b>{esc(g.devices[k])}</b>", f"📥 برنامه: <b>{len(care.apps(g, k))}</b>"), "با برنامه‌هایش حذف شود؟"), [
        [("❌ بله، حذف کن", "ni:" + ref, STOP)], [("🔙 بازگشت", "nv:" + ref)]]


def device_drop(c, admin, origin, ref):
    g, k = growth.load(c), device_of(c, ref)
    check(k in g.devices, "این دستگاه پیدا نشد.")
    left = lambda x: {a: b for a, b in x.items() if a != k}
    growth.store(c, admin, g.version, devices=left(g.devices), apps=left(g.apps))
    return devices(c, admin, origin)


def app_drop(c, admin, origin, ref, link):
    g, k = growth.load(c), device_of(c, ref)
    growth.store(c, admin, g.version, apps={**g.apps, k: [x for x in care.apps(g, k) if short(x[1]) != link]})
    return device(c, admin, origin, ref)


# ---- answers

ASK = {
    "whom": ("💬 <b>پیام خصوصی</b>\n\nشناسهٔ عددی تلگرام، نام، نام کاربری یا شمارهٔ مشتری را بنویسید؛ بعد متن پیام را می‌پرسم.", "شناسه، نام یا شماره"),
    "nnew": ("➕ <b>ثبت پنل تازه</b>\n\nدر سه خط بنویسید: نام، آدرس پنل ادمین W-UI با https، و توکن اپراتور.\n\n<i>توکن رمز شده نگه داشته می‌شود. بعد از ثبت، پیام خودتان را از این گفتگو پاک کنید.</i>", "نام، آدرس، توکن"),
    "nlogin": ("🔑 <b>آدرس و توکن پنل</b>\n\nدر دو خط بنویسید: آدرس پنل ادمین W-UI با https، و توکن اپراتور.\n\n<i>باید همان پنل باشد؛ اگر سرویس‌های فعلی رویش نباشند، ثبت نمی‌شود. بعد از ثبت، پیام خودتان را پاک کنید.</i>", "آدرس، بعد توکن"),
    "ntitle": ("✏️ <b>نام پنل</b>\n\nنامی را که خودتان می‌بینید بنویسید (تا 40 حرف).", "نام پنل"),
    "nname": ("✏️ <b>نام و پرچم سرور</b>\n\nنامی را که مشتری هنگام تغییر سرور می‌بیند بنویسید (تا 40 حرف)؛ پرچم کشور را هم اولش بگذارید.\n\n<i>برای برگشت به نام پنل، فقط - بنویسید.</i>", "نام سرور"),
    "ncap": ("📦 <b>ظرفیت سرور</b>\n\nحداکثر چند سرویس فعال روی این سرور باشد؟ وقتی پر شد، فروش تازه‌اش بسته می‌شود.\n\n<i>0 یعنی بدون سقف.</i>", "عدد"),
    "pnew": ("➕ <b>پلن تازه</b>\n\nدر سه خط بنویسید: نام، قیمت به تومان، و روز و گیگابایت.\n\n<i>مثلاً:\nیک‌ماهه ۵۰ گیگ\n250000\n30 50</i>", "نام، قیمت، روز و گیگ"),
    "device": ("📥 <b>دستگاه</b>\n\nنام دستگاه را بنویسید (تا 30 حرف)؛ مثلاً <b>تلویزیون اندروید</b>", "نام دستگاه"),
    "napp": ("➕ <b>برنامهٔ تازه</b>\n\nخط اول نام برنامه و خط دوم لینک دانلودش را بنویسید.", "نام، بعد لینک"),
}


def about(c, kind, ref):
    if kind in ("nname", "ncap"):
        n = node_of(c, ref)
        return f"🖥 <b>{esc(n['name'] or n['title'])}</b>"
    if kind in ("nlogin", "ntitle"):
        return f"⚙️ <b>{esc(pick(panel_rows(c), ref)['title'])}</b>"
    if kind == "pnew":
        return f"📋 <b>{esc(pick(types(c, 'config'), ref)['title'])}</b>"
    return f"<b>{esc(care.devices(growth.load(c))[device_of(c, ref)])}</b>" if kind == "napp" or kind == "device" and ref else ""


def answered(c, admin, origin, kind, ref, text):
    from adminbot import ask

    lines = [x.strip() for x in text.strip().split("\n") if x.strip()]
    if kind == "whom":
        import management

        query, values = management.find_people(text.strip())
        rows = list(c.execute(query + " ORDER BY registered DESC,id LIMIT 20", values))
        exact = [m for m in rows if m["telegram"] == digits(text).strip()]
        rows = exact or rows
        if len(rows) == 1:
            return ask(c, admin, origin, "say", short(rows[0]["id"]))
        return page("💬 <b>پیام خصوصی</b>", "به کدام یکی؟" if rows else "کاربری پیدا نشد؛ دوباره امتحان کنید."), [
            [(member_button(m)[0][0], "+f:say:" + short(m["id"]))] for m in rows] + [[("🔎 جستجوی دوباره", "+f:whom", GO)], [HOME]]
    if kind == "nnew":
        check(len(lines) == 3 and len(lines[0]) <= 40, "در سه خط بنویسید: نام (تا 40 حرف)، آدرس و توکن.")
        base, _, found = reach(*lines[1:])
        check(not c.execute("SELECT 1 FROM wui_panel WHERE base_url=?", (base,)).fetchone(), "این پنل قبلاً ثبت شده است.")
        id = key()
        c.execute("INSERT INTO wui_panel VALUES(?,?,?,?)", (id, lines[0], base, cipher().encrypt(lines[2].encode()).decode()))
        nodes.saw(c, id, found)
        shop.audit(c, admin, "wui-connect", id)
        shown, rows = servers(c, admin, origin)
        return page(f"✅ پنل وصل شد و {len(found)} سرور دارد. حالا پیام خودتان را که توکن دارد پاک کنید.", shown), rows
    if kind == "nlogin":
        p = pick(panel_rows(c), ref)
        check(len(lines) == 2, "در دو خط بنویسید: آدرس و توکن.")
        base, client, found = reach(*lines)
        r = c.execute("""SELECT p.external_id FROM provider_service p JOIN service s ON s.id=p.service_id
            WHERE s.archived=0 AND s.kind='config' AND p.provider=? LIMIT 1""", ("wui:" + p["id"],)).fetchone()
        if r:
            try:
                client.request("GET", f"clients/{int(r['external_id'])}")
            except ValueError:
                check(False, "سرویس‌های فعلی شما روی این پنل نیستند؛ آدرس و توکن همان پنل را بدهید یا پنل تازه ثبت کنید.")
        raw = cipher().decrypt(p["token"].encode()).decode()
        kept = json.loads(raw) if raw.startswith("{") else {}
        token = json.dumps(dict(kept, token=lines[1])) if kept else lines[1]
        c.execute("UPDATE wui_panel SET base_url=?,token=? WHERE id=?", (base, cipher().encrypt(token.encode()).decode(), p["id"]))
        nodes.saw(c, p["id"], found)
        shop.audit(c, admin, "wui-connect", p["id"])
        shown, rows = panel(c, admin, origin, ref)
        return page("✅ آدرس و توکن تازه ثبت شد. حالا پیام خودتان را پاک کنید.", shown), rows
    if kind == "ntitle":
        check(len(lines) == 1 and len(lines[0]) <= 40, "نام باید یک خط و حداکثر 40 حرف باشد.")
        c.execute("UPDATE wui_panel SET title=? WHERE id=?", (lines[0], pick(panel_rows(c), ref)["id"]))
        return panel(c, admin, origin, ref)
    if kind == "nname":
        check(len(lines) == 1 and len(lines[0]) <= 40, "نام باید یک خط و حداکثر 40 حرف باشد.")
        node_set(c, admin, ref, "name", "" if lines[0] == "-" else lines[0])
        return node(c, admin, origin, ref)
    if kind == "ncap":
        value = digits(text).strip()
        check(re.fullmatch(r"\d{1,6}", value), "فقط عدد بنویسید؛ 0 یعنی بدون سقف.")
        node_set(c, admin, ref, "cap", int(value))
        return node(c, admin, origin, ref)
    if kind == "device":
        g, name = growth.load(c), " ".join(text.split())
        check(0 < len(name) <= 30, "نام دستگاه باید بین 1 تا 30 حرف باشد.")
        mark = EMOJI.match(name)
        name = f"{mark[0]} {name[mark.end():].strip() or 'دستگاه'}" if mark else "🖥 " + name
        k = device_of(c, ref) if ref else "x" + secrets.token_hex(4)
        check(ref == "" or k in g.devices, "نام دستگاه‌های خود ربات عوض نمی‌شود.")
        check(ref or len(g.devices) < 8, "حداکثر 8 دستگاه می‌توانید اضافه کنید.")
        growth.store(c, admin, g.version, devices={**g.devices, k: name})
        return device(c, admin, origin, short(k))
    if kind == "napp":
        g, k = growth.load(c), device_of(c, ref)
        check(len(lines) == 2 and len(lines[0]) <= 40 and re.fullmatch(r"https://[^\s/]+\.[^\s/]+\S*", lines[1]) and len(lines[1]) <= 300, "خط اول نام (تا 40 حرف) و خط دوم لینک کامل با https باشد.")
        rows = [x for x in care.apps(g, k) if x[1] != lines[1]] + [lines]
        check(len(rows) <= 10, "برای هر دستگاه حداکثر 10 برنامه می‌توانید داشته باشید.")
        growth.store(c, admin, g.version, apps={**g.apps, k: rows})
        return device(c, admin, origin, ref)
    from storebot import plan_set

    type = pick(types(c, "config"), ref)
    price = re.sub(r"[,٬\s]", "", digits(lines[1])) if len(lines) == 3 else ""
    check(re.fullmatch(r"\d{1,14}", price), "در سه خط بنویسید: نام، قیمت به تومان، و روز و گیگابایت؛ مثلاً 30 50")
    id = "bot-" + secrets.token_hex(5)
    shop.store(c, admin, shop.Resource(kind="plan", id=id, category="config", type_id=type["id"], title=lines[0][:60], price=int(price), enabled=False))
    plan_set(c, admin, origin, "psize", short(id), lines[2])
    shown, rows = plan_servers(c, admin, origin, short(id))
    return page("✅ پلن ساخته شد و هنوز <b>خاموش</b> است. سرورش را انتخاب کنید، بعد از صفحهٔ پلن روشنش کنید.", shown), rows


# ---- the picture of the site

def site_logo(c, admin, origin, photo):
    """Kept here and not as Telegram's id of it, since a browser asks us for it."""
    import bots
    from deskbot import texts

    if photo:
        try:
            data = bots.client(bots.get(c, "sales")).download(photo, 1_000_000)
        except bots.Unavailable:
            check(False, "عکس خوانده نشد؛ عکسی کوچک‌تر از یک مگابایت بفرستید.")
        check(data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[8:12] == b"WEBP", "یک عکس معمولی بفرستید.")
        c.execute("INSERT INTO resource VALUES('logo','main',?,1) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body", (json.dumps({"at": now(), "data": base64.b64encode(data).decode()}),))
    else:
        c.execute("DELETE FROM resource WHERE kind='logo'")
    shop.audit(c, admin, "logo", "site")
    shown, rows = texts(c, admin, origin)
    return page("✅ لوگوی سایت عوض شد." if photo else "✅ لوگوی اول سایت برگشت.", shown), rows


ROUTES = {"ad": (address, 0), "gn": (farewell, 0), "na": (farewell_ask, 1), "sv": (servers, 0), "np": (panel, 1), "nx": (panel_ask, 1), "ny": (panel_drop, 1),
          "nd": (node, 1), "nt": (node_turn, 3), "nw": (node_who, 2), "nl": (plan_servers, 1), "nj": (plan_server, 3), "nk": (plan_section, 1), "nm": (plan_moved, 3),
          "kd": (section_ask, 1), "ky": (section_drop, 2), "ns": (devices, 0), "nv": (device, 1), "nz": (app_drop, 2), "nb": (device_ask, 1), "ni": (device_drop, 1)}
LATER = {"nr": (scan, 0), "xu": (figures, 0)}
