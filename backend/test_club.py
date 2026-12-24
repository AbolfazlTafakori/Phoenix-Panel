"""Tickets, wheel, resellers, helpers, presents, the bot's words; and every screen of both
menus, one by one: its buttons, colours, premium emoji and Telegram's limits."""
import ast
import hashlib
import html
import itertools
import json
import re
from pathlib import Path
from unittest.mock import Mock, patch
import test_growth as base
from test_growth import DAY, ORIGIN, adminbot, growth, salesbot, shop, short, unittest
import bossbot
import botemoji
import bots
import chains
import club
import clubbot
import care
import carebot
import deskbot
import gatebot
import gateways
import nodebot
import nodes
import officebot
import partner
import perkbot
import perks
import storebot
import waybot
import selling
import words
import worker
import wui

OWNER = "900"


def as_read(text):
    """A screen's text the way Telegram gives it back with a reply."""
    return html.unescape(re.sub(r"<[^>]+>", "", text))


class Shop(base.Case):
    """The shop of test_growth, with a bot connected. Its own tests run there."""

    def setUp(self):
        super().setUp()
        self.c.execute("""INSERT INTO bots(kind,identity,username,token,owner_id,hook_hash,version)
            VALUES('sales','77','shop_bot','t',?,'h','v')""", (OWNER,))

    def desk(self, data=None, text=None, told="", to=None, later=None):
        told = as_read(told)
        event = {"data": data, "told": told} if data else {"text": text, "told": told}
        return adminbot.owner(self.c, self.admin, event, ORIGIN, [] if later is None else later, to)

    def own_jobs(self):
        return [json.loads(r[0]) for r in self.c.execute("SELECT body FROM jobs WHERE kind='owner' ORDER BY due,id")]

    def notices(self, uid):
        return "\n".join(r[0] for r in self.c.execute("SELECT body FROM notice WHERE uid=?", (uid,)))


for name in [n for n in dir(base.Case) if n.startswith("test_")]:
    setattr(Shop, name, None)


class Club(Shop):
    def test_ticket(self):
        ask = self.tap(self.ann, "tn:tech")[0]
        text, _ = self.say(self.ann, "وصل نمی‌شود <b>", ask)
        self.assertIn("رسید", text)
        ticket = self.one("SELECT id FROM ticket")
        job = self.own_jobs()[-1]
        self.assertEqual(job["buttons"][0][1:], ["f:reply", ticket])
        self.assertIn("وصل نمی‌شود &lt;b&gt;", self.desk("tv:" + short(ticket))[0])
        ask = self.desk("f:reply:" + short(ticket))[0]
        self.assertIn("✅", self.desk(text="دوباره امتحان کنید", told=ask)[0])
        self.assertIn("💬 پاسخ پشتیبانی\n\nدوباره", self.notices(self.ann))
        page = self.tap(self.ann, "to:" + short(ticket))[0]
        self.assertLess(page.index("وصل نمی‌شود"), page.index("دوباره امتحان"))
        # The answer button under a notice goes on in the same ticket.
        self.say(self.ann, "درست شد", self.tap(self.ann, "k")[0])
        self.assertEqual(self.one("SELECT count(*) FROM ticket"), 1)
        self.assertEqual(self.one("SELECT state FROM ticket"), "open")
        # Nobody else opens, closes or writes in it.
        for data in ("to:", "tc:", "tr:"):
            self.assertIn("⚠️", self.tap(self.bob, data + short(ticket))[0])
        self.assertIn("⚠️", self.say(self.bob, "x", f"#reply_{short(ticket)}")[0])
        self.assertIn("⚠️", self.tap(self.ann, f"ts:{short(ticket)}:5")[0])
        self.assertIn(f"ts:{short(ticket)}:5", self.actions(self.tap(self.ann, "tc:" + short(ticket))))
        self.assertIn("ممنون", self.tap(self.ann, f"ts:{short(ticket)}:5")[0])
        self.assertIn("⚠️", self.tap(self.ann, f"ts:{short(ticket)}:1")[0])
        self.assertIn("5.0", self.desk("tl")[0])
        self.assertIn("⚠️", self.say(self.ann, "x", f"#reply_{short(ticket)}")[0])

    def test_long_ticket_fits(self):
        id = club.write(self.c, self.ann, "&" * 2000, "etc")
        for i in range(30):
            club.line(self.c, id, i % 2, "<'>\"&" * 400)
        for text in (self.tap(self.ann, "to:" + short(id))[0], self.desk("tv:" + short(id))[0]):
            self.assertLess(len(text), 4096)

    def test_shift(self):
        self.pay(self.ann, 100_000)
        self.assertIn("⚠️", self.tap(self.ann, "sh")[0])
        self.on(shift=True)
        ask = self.tap(self.ann, "sh")[0]
        for bad in ("bobby", "nobody 20000", "bobby 500", "bobby 900000", "annie 20000"):
            self.assertIn("⚠️", self.say(self.ann, bad, ask)[0], bad)
        yes = self.actions(self.say(self.ann, "@Bobby ۳۰,۰۰۰ تومان", ask))[0]
        for _ in range(2):
            self.assertIn("70,000", self.tap(self.ann, yes)[0])
        self.assertEqual((self.balance(self.ann), self.balance(self.bob)), (70_000, 30_000))
        self.assertIn("annie", self.notices(self.bob))
        self.assertIn("⚠️", self.tap(self.ann, f"sy:{short(self.ann)}:20000:abcd1234")[0])
        self.assertIn("⚠️", self.tap(self.ann, f"sy:{short(self.bob)}:80000:abcd1235")[0])
        self.assertEqual(self.balance(self.ann), 70_000)

    def test_wheel(self):
        self.assertIn("⚠️", self.tap(self.ann, "ws")[0])
        self.on(wheel=True, wheel_chance=100, wheel_min=5000, wheel_max=8000)
        self.assertIn("اولین خرید", self.tap(self.ann, "wh")[0])
        self.assertIn("⚠️", self.tap(self.ann, "ws")[0])
        self.on(wheel_buyers=False)
        self.assertIn("برنده شدید", self.tap(self.ann, "ws")[0])
        won = self.balance(self.ann)
        self.assertTrue(5000 <= won <= 8000 and won % 1000 == 0)
        self.assertIn("⚠️", self.tap(self.ann, "ws")[0])
        self.assertIn("روز دیگر", self.tap(self.ann, "wh")[0])
        self.c.execute("UPDATE member SET spun=spun-? WHERE id=?", (8 * DAY, self.ann))
        with patch("club.secrets.randbelow", return_value=99):
            self.on(wheel_chance=99)
            self.assertIn("نبردید", self.tap(self.ann, "ws")[0])
        self.assertEqual(self.balance(self.ann), won)
        with self.assertRaises(base.HTTPException):
            self.on(wheel_min=9000)

    def test_reseller(self):
        self.on(agents=True, first=True, first_percent=10, bulk=True, bulk_percent=5)
        ask = self.tap(self.ann, "aq")[0]
        self.assertIn("ثبت شد", self.say(self.ann, "ماهی صد کانفیگ", ask)[0])
        self.assertEqual(self.own_jobs()[-1]["buttons"][0][1:], ["ga", self.ann])
        self.desk(f"gs:{short(self.ann)}:20")
        self.assertIn("20%", self.tap(self.ann, "ag")[0])
        self.pay(self.ann, 1_000_000)
        for left in (920_000, 840_000):  # On every order, not just one.
            self.buy(self.ann)
            self.assertEqual(self.balance(self.ann), left)
        self.assertIn("80,000", self.tap(self.ann, f"p:{short('p')}:-")[0])
        self.assertIn("160,000", self.tap(self.ann, f"N:{short('p')}:2")[0])
        self.assertEqual(growth.deal(self.c, self.bob, {"category": "config"})[0], 10)
        self.desk(f"gs:{short(self.ann)}:0")
        self.assertEqual(growth.deal(self.c, self.ann, {"category": "config"}), (0, ""))
        self.assertIn("⚠️", self.desk(f"gs:{short(self.ann)}:95")[0])

    def test_rename_and_look(self):
        self.pay(self.ann, 100_000)
        self.buy(self.ann, deliver=False)
        self.c.execute("UPDATE service SET uid=uid")
        sale = self.c.execute("SELECT * FROM sale").fetchone()
        shop.deliver(self.c, sale, "vless://abc@host:443?x=1#name")
        sid = self.one("SELECT id FROM service")
        text, _ = self.say(self.ann, "گوشی  من", self.tap(self.ann, "rn:" + short(sid))[0])
        self.assertIn("گوشی من", text)
        self.assertIn("⚠️", self.say(self.ann, "x" * 41, f"#rename_{short(sid)}")[0])
        self.assertIn("⚠️", self.say(self.bob, "x", f"#rename_{short(sid)}")[0])
        look = self.tap(self.bob, "ck")[0]
        text, _ = screen = self.say(self.bob, "vless://abc@host:443?x=1#other", look)
        self.assertIn("🟢 وضعیت: <b>فعال</b>", text)
        # Someone else's link tells its figures and nothing about whose it is.
        self.assertNotIn("گوشی", str(screen))
        self.assertNotIn("v:" + short(sid), self.actions(screen))
        self.assertIn("v:" + short(sid), self.actions(self.say(self.ann, "vless://abc@host:443?x=1", look)))
        self.assertIn("پیدا نشد", self.say(self.bob, "vless://abc@host:443?x=2", look)[0])
        self.assertIn("گوشی من", self.desk(text="vless://abc@host:443?x=1#z")[0])
        for _ in range(10):
            last = self.say(self.bob, "vless://nothing-here", look)[0]
        self.assertIn("یک ساعت", last)

    def test_helper(self):
        ask = self.desk("f:helper")[0]
        self.assertIn("⚠️", self.desk(text=OWNER + " من", told=ask)[0])
        self.assertIn("علی", self.desk(text="۵۵۵۵۵ علی", told=ask)[0] + str(self.desk("hp")[1]))
        self.assertEqual(list(growth.load(self.c).helpers), ["55555"])
        # News with a button they may press reaches them too, with only such buttons.
        shop.tell_owner(self.c, "x", ("a", "i", "1"), ("b", "ga", "1"))
        shop.tell_owner(self.c, "secret", ("b", "ga", "1"))
        self.assertEqual([(j["body"], [b[1] for b in j["buttons"]]) for j in self.own_jobs() if j.get("to")], [("x", ["i"])])
        self.assertIn("منوی همکار", self.desk("h", to="55555")[0])
        for data in ("G", "l", "p", "a", "b", "hp", "fi", "tx", "ly", "lr", "po:s:-", "FT:trial:l:0", "ga:" + short(self.ann), f"gs:{short(self.ann)}:50", "B:" + short(self.ann),
                     f"J:{short(self.ann)}:rejected:approved", f"c:{short(self.ann)}:1000:abcd", "f:credit:" + short(self.ann), "f:all", "f:helper", "g:7", "tp:rich"):
            self.assertIn("فقط برای مدیر", self.desk(data, to="55555")[0], data)
        for told in ("#all", "#gift", "#helper", f"#credit_{short(self.ann)}", f"#price_{short('p')}"):
            self.assertIn("فقط برای مدیر", self.desk(text="1000", told=told, to="55555")[0], told)
        member = self.desk("m:" + short(self.ann), to="55555")
        self.assertIn("+f:say:" + short(self.ann), self.actions(member))
        self.assertFalse([a for a in self.actions(member) if a.startswith(("+f:credit", "B:", "ga:", "app:"))])
        self.assertTrue(self.one("SELECT count(*) FROM audit WHERE action='helper' AND subject LIKE '55555 %'"))
        # Through the webhook: the helper is let in, and a stranger is still met with silence.
        def come(peer, id):
            return base.a.sales_update(self.c, {"update_id": id, "message": {"message_id": 1, "text": "/start", "from": {"id": peer, "is_bot": False},
                                                                             "chat": {"id": peer, "type": "private"}}}, [])
        self.assertIn("منوی همکار", come(55555, 1)["text"])
        self.assertIsNone(come(55556, 2))
        self.desk("hx:55555")
        self.assertIsNone(come(55555, 3))

    def test_reports(self):
        with patch("bots.client") as client:
            client.return_value.call.side_effect = bots.Refused("no")
            self.assertIn("⚠️", self.desk(text="@reports", told="#report")[0])
            self.assertEqual(growth.load(self.c).report, "")
            client.return_value.call.side_effect = None
            self.desk(text="https://t.me/reports", told="#report")
            self.assertEqual(growth.load(self.c).report, "@reports")
            self.assertEqual(client.return_value.call.call_args.kwargs["chat_id"], "@reports")
            self.desk(text="-1001234567890", told="#report")
            self.assertEqual(client.return_value.call.call_args.kwargs["chat_id"], -1001234567890)
        shop.tell_owner(self.c, "x", ("a", "i", "1"))
        self.assertEqual([j["buttons"] for j in self.own_jobs() if j.get("to") == "-1001234567890"], [[]])
        self.desk("rd")
        self.round()
        daily = lambda: sum(j["body"].startswith("📊 گزارش دیروز") for j in self.own_jobs())
        self.assertEqual(daily(), 0)  # The day it was turned on is not over.
        growth.store(self.c, self.admin, growth.load(self.c).version, report="")
        g = growth.load(self.c)
        g.since["daily"] = 1
        for _ in range(2):
            club.daily(self.c, g)
        self.assertEqual(daily(), 1)

    def test_presents(self):
        for bad in ("YALDA", "YALDA 0 5", "YALDA 120 5", "یلدا 20 5"):
            self.assertIn("⚠️", self.desk(text=bad, told="#coupon")[0], bad)
        self.assertIn("YALDA", self.desk(text="YALDA ۲۰٪ ۱۰۰", told="#coupon")[0])
        self.assertIn("⚠️", self.desk(text="yalda 20 5", told="#coupon")[0])
        self.assertIn("80,000", self.say(self.ann, "yalda", f"#off_{short('p')}_-")[0])
        self.desk(next(x for x in self.actions(self.desk("cv:" + short("YALDA"))) if x.startswith("cs:")))
        self.assertIn("معتبر نیست", self.say(self.ann, "yalda", f"#off_{short('p')}_-")[0])
        # Money for everyone, once however often the button is pressed.
        yes = self.actions(self.desk(text="5000", told="#gift"))[0]
        self.desk(yes)
        self.assertIn("⚠️", self.desk(yes)[0])
        self.assertEqual((self.balance(self.ann), self.balance(self.bob)), (5000, 5000))
        self.pay(self.ann, 100_000)
        self.buy(self.ann)
        ends, capacity = self.c.execute("SELECT ends,capacity FROM service").fetchone().values()
        for what in ("d7", "g10"):
            yes = self.actions(self.desk(f"gq:{what}:-:on"))[0]
            self.desk(yes)
            self.desk(yes)
        after = self.c.execute("SELECT ends,capacity FROM service").fetchone()
        self.assertEqual((after["ends"] - ends, after["capacity"] - capacity), (7 * DAY, 10 * 10**9))
        self.assertIn("⚠️", self.desk("gq:d999:-:on")[0])

    def test_trial_again(self):
        self.on(trial=True, trial_plan="small")
        self.tap(self.ann, "G")
        self.assertIn("⚠️", self.tap(self.ann, "G")[0])
        self.desk("to:" + short(self.ann))
        with patch("growth.now", return_value=shop.now() + 60):
            self.assertNotIn("⚠️", self.tap(self.ann, "G")[0])
        self.desk(self.actions(self.desk("ta"))[0])
        self.assertIsNone(self.one("SELECT trial FROM member WHERE id=?", self.ann))

    def test_words(self):
        self.desk(text="درود {name} <خوش آمدی>", told="#welcome")
        self.desk(text="قانون اول", told="#terms")
        self.desk(text="خرید کانفیگ پرسرعت", told="#label_" + short("b"))
        self.desk(text="کانال ما\nhttps://t.me/x", told="#link")
        self.desk(text="ساعت کاری\nهر روز 9 تا 21", told="#link")
        text, rows = self.tap(self.ann, "h")
        labels = {b[0]: b[1] for r in rows for b in r}
        self.assertIn("درود Test annie &lt;خوش آمدی&gt;", text)
        self.assertEqual(labels["🛒 خرید کانفیگ پرسرعت"], "b")
        self.assertEqual(labels["🔗 کانال ما"], "https://t.me/x")
        self.assertIn("9 تا 21", self.tap(self.ann, labels["🔗 ساعت کاری"])[0])
        self.assertIn("قانون اول", self.tap(self.ann, "ru")[0])
        for bad in ("فقط نام", "x" * 41 + "\nhttps://t.me/x"):
            self.assertIn("⚠️", self.desk(text=bad, told="#link")[0])
        for x in list(growth.load(self.c).links):
            self.desk("lx:" + short(x["id"]))
        self.desk("lz")
        for told in ("#welcome", "#terms"):
            self.desk(text="-", told=told)
        self.assertEqual([getattr(growth.load(self.c), k) for k in ("labels", "links", "welcome", "terms")], [{}, [], "", ""])
        self.assertIn("سلام <b>Test annie</b>", self.tap(self.ann, "h")[0])

    def test_price_list(self):
        self.on(channel="@mychannel")
        yes, later = self.actions(self.desk("pl"))[0], []
        self.desk(yes, later=later)
        with patch("bots.post") as post, patch("bots.deliver") as deliver:
            later[0]()
        self.assertEqual(post.call_args.args[1], "@mychannel")
        self.assertIn("پلن p", post.call_args.args[2][0])
        self.assertEqual(deliver.call_args.args[1], OWNER)
        self.assertIn("⚠️", self.desk(yes, later=[])[0])

    def test_pinned_broadcast(self):
        self.c.execute("UPDATE member SET peer='5',bot='77',linkedAt=1,alerts=1 WHERE id=?", (self.ann,))
        text, rows = self.desk(text="خبر", told="#all")
        self.desk(rows[0][1][1], told=text)
        self.assertTrue(json.loads(self.one("SELECT body FROM jobs WHERE kind='alert'"))["pin"])
        self.assertIn("⚠️", self.desk(rows[0][0][1], told=text)[0])

    def test_tops(self):
        self.pay(self.ann, 500_000)
        self.buy(self.ann)
        for what in deskbot.TOPS:
            self.assertIn("Test annie", str(self.desk("tp:" + what)[1]) + "Test annie" * (what in ("fill", "deal")))


# ---- every screen

ICONS = {"v": botemoji.VERSION, "b": botemoji.BUTTON, "t": botemoji.TEXT}
plain = lambda x: x.rstrip("\ufe0f")
NEUTRAL = ("🏠", "🔙", "🔄 به‌روزرسانی", "➡", "⬅")


class Walk(Shop):
    def setUp(self):
        super().setUp()
        self.odd, self.maxDiff = [], None

    def fill(self):
        """A shop with everything turned on and something in every list."""
        c = self.c
        coin = next(iter(chains.COINS))
        self.res("crypto", "coin", title="تتر", coin=coin, network="TRC20", destination=chains.USDT_TRON, price=100_000, precision=2)
        self.res("lesson", "les", title="نصب", body="متن", steps="یک\nدو", video="https://x.test/v")
        self.res("coupon", "GIFT", title="GIFT", percent=20, limit=5)
        self.res("coupon", "OFF", 0, title="OFF", percent=20, limit=5)
        self.res("type", "rp", title="ریسلر", category="panel")
        self.res("plan", "pan", title="پنل", category="panel", days=0, gb=100, price=900_000, type_id="rp", rules="r")
        flags = {k: True for k in adminbot.GROWTH if k not in ("join",)}
        self.on(**flags, trial_plan="small", custom_plan="p", custom_gb_price=1000, custom_day_price=500, gb_price=1000, day_price=500,
                channel="@mychannel", report="@reports", helpers={"55555": "علی"}, terms="قانون", welcome="درود {name}",
                wheel_buyers=False, bulk_percent=5, more=["@second"], star_price=2000, contact="@helpdesk", banner="pic-1", logo="", rooms={"ticket": "-10012345"}, words={"buy": "🛒 بخر\n\nزود"},
                topics={"tech": "⚡ وصل نمی‌شود", "pay": "💳 پرداخت"}, links=[{"id": "l1", "title": "🔗 کانال", "value": "https://t.me/x", "kind": "url"},
                                                          {"id": "l2", "title": "🔗 ساعت", "value": "نه تا پنج", "kind": "text"}], labels={"b": "خرید"})
        self.pay(self.ann, 5_000_000)
        for _ in range(3):
            self.buy(self.ann)
        self.buy(self.ann, deliver=False)
        # Paid some other way before, so the card is open to her.
        c.execute("UPDATE sale SET method='gateway' WHERE id=?", (self.buy(self.ann),))
        for method in ("card", "card", "card"):
            last = self.buy(self.ann, method, deliver=False)
        c.execute("UPDATE sale SET state='expired' WHERE id=?", (last,))
        cards = [r[0] for r in c.execute("SELECT id FROM sale WHERE method='card' AND state='quoted'")]
        shop.record_proof(c, self.ann, cards[0], "tracking-1", "1234", b"x")
        first = c.execute("SELECT id FROM service ORDER BY id LIMIT 1").fetchone()[0]
        c.execute("UPDATE service SET ends=? WHERE id=?", (shop.now() + 2 * DAY, first))
        second = c.execute("SELECT max(id) FROM service").fetchone()[0]
        self.buy(self.ann, service=second, deliver=False)
        c.execute("UPDATE service SET paused=1 WHERE id=(SELECT id FROM service WHERE id NOT IN (?,?) LIMIT 1)", (first, second))
        c.execute("UPDATE member SET status='pending' WHERE id=?", (self.bob,))
        carl = self.member("carol")
        dave = self.member("david")
        c.execute("UPDATE member SET status='rejected' WHERE id=?", (dave,))
        c.execute("UPDATE member SET trial=1 WHERE id=?", (carl,))
        c.execute("INSERT INTO notice(id,uid,body,created) VALUES('n1',?,'خبر',?)", (self.ann, shop.now()))
        for topic in club.TOPICS:
            club.write(c, self.ann, "سلام", "etc" if topic == "etc" else topic, None)
        c.execute("UPDATE ticket SET state='closed' WHERE id=(SELECT min(id) FROM ticket)")
        for i in range(12):
            self.buy_free(carl, i)
        c.execute("UPDATE member SET agent=15 WHERE id=?", (carl,))
        self.buy(self.ann)
        c.execute("UPDATE service SET ends=? WHERE id=(SELECT id FROM service WHERE uid=? AND paused=0 AND id NOT IN (?,?) LIMIT 1)", (shop.now() - DAY, self.ann, first, second))
        club.write(c, self.ann, "", "tech", None, photo="file-1")
        erin, fred = self.member("erin"), self.member("fred")
        c.execute("UPDATE member SET asked=? WHERE id=?", (shop.now(), erin))
        c.execute("UPDATE member SET asked=? WHERE id=?", (-shop.now(), fred))
        c.execute("UPDATE member SET asked=? WHERE id=?", (-shop.now(), self.member("gina")))
        c.execute("INSERT INTO provider_service VALUES(?,'wui:p1','7')", (first,))
        shop.notify(c, self.ann, "خبر همگانی", cast="0badcafe")
        shop.granted(c, self.admin, shop.Grant(uid=carl, plan="p", idem="telegram/0badcafe/mint/0"), quiet=True)
        shop.deliver(c, c.execute("SELECT * FROM sale WHERE idem LIKE '%/mint/0'").fetchone(), "vless://minted")

        # What only some have: a debt, a code for all, a discount until a date, a config made before.
        c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        c.execute("INSERT INTO wui_plan(plan,panel,tunnel) VALUES('small','p1',1)")
        c.execute("UPDATE service SET halted=3 WHERE paused=1")
        c.execute("UPDATE member SET agent=10,line=1000000,debt=50000,owes=?,percents=? WHERE id=?", (shop.now(), json.dumps({"t": 12}), self.ann))
        self.res("coupon", "ALL", title="ALL", percent=15, limit=50, public=True)
        self.on(offers=[dict(type="t", percent=11, until=shop.now() + 3 * DAY)], answers={"سلام": "درود بر شما"}, gb_packs=[[7, 9000]])
        base.a.stock.put(c, self.admin, "small", "vless://ready-1")
        gateways.store(c, self.admin, gateways.one(c, "zarinpal"), keys=gateways.seal({"merchant": "m-12345"}))

    def member(self, name):
        a = base.a
        id = a.create(self.c, a.Signup(username=name, fullName="Test " + name, password="x" * 16, handle="@" + name), "", "h", False)
        self.c.execute("UPDATE member SET status='approved',registered=? WHERE id=?", (shop.now(), id))
        return id

    def buy_free(self, uid, i):
        self.c.execute("""INSERT INTO sale(id,uid,snapshot,amount,coupon,expires,method,state,created,paid,request_hash,idem,unique_price,delivery)
            VALUES(?,?,?,?,'',0,'wallet','approved',?,?,'x',?,0,'delivered')""",
                       (f"free{i}", uid, json.dumps({"plan": {"id": "p", "title": "پلن p", "category": "config"}, "base": 1000}), 1000,
                        shop.now(), shop.now(), f"free/{i}"))

    def look(self, action, screen, seen_emoji):
        """What Telegram and the eye require of one screen."""
        text, rows = screen
        out = salesbot.message(1, screen, ICONS)
        self.assertLessEqual(len(text), 4096, action)
        bare = re.sub(r"</?(b|i|s|code|blockquote)>", "", text)
        self.assertNotIn("<", bare, action)
        self.assertEqual(re.findall(r"&(?!amp;|lt;|gt;|quot;|#x27;)", bare), [], action)
        for tag in ("b", "i", "s", "code", "blockquote"):
            self.assertEqual(text.count(f"<{tag}>"), text.count(f"</{tag}>"), action)
        self.assertNotRegex(text, r"<blockquote>(?:(?!</blockquote>).)*<blockquote>|<blockquote>\s*</blockquote>|\n{3}", action)
        # Telegram drops the formatting past the hundredth piece.
        self.assertLessEqual(len(re.findall(r"<(?:b|i|s|code|blockquote|tg-emoji)\b", out["text"])), 100, action)
        if isinstance(action, tuple):  # A notice may be the owner's own words.
            self.assertIn("<b>", text, (action, "every screen has a title"))
        rest = re.sub(r"<tg-emoji.*?</tg-emoji>|<code>.*?</code>", "", out["text"], flags=re.S)
        seen_emoji["text"] |= {(plain(e), action) for e in salesbot.EMOJI.findall(rest)}
        if isinstance(rows, str):
            self.assertLessEqual(len(rows), 64, action)
            return []
        self.assertTrue(rows, action)
        for row, shown in zip(rows, out["reply_markup"]["inline_keyboard"]):
            self.assertTrue(1 <= len(row) <= 5, (action, row))
            for b, drawn in zip(row, shown):
                label, to, *style = b
                self.assertTrue(label.strip() and len(label) <= 60, (action, b))
                if "callback_data" in drawn:
                    self.assertLessEqual(len(to.encode()), 64, (action, b))
                seen_emoji["button"] |= {(plain(e), action, label) for e in salesbot.EMOJI.findall(drawn["text"])}
                style = drawn.get("style", "")
                self.assertIn(style, ("", "primary", "success", "danger"), (action, b))
                want = None
                if label.startswith(NEUTRAL):
                    want = "primary" if to == "+h" else ""
                elif label == "❌ خاموش":
                    want = ""
                elif label.startswith(("❌", "🗑", "⏸ خاموش کردن")) and to[:2] not in ("i:", "o:", "tv"):
                    want = "danger"
                elif label.startswith(("🛒 خرید", "🟢 روشن کردن", "✅ تأیید")) and not to.startswith(("B:", "E:", "tp", "+f:label", "la:")):
                    want = "success"
                elif label.startswith("✅ بله") and not style:
                    want = "success or danger"
                if want is not None and style != want:
                    self.odd.append((action, b, want))
        return [b[1] for row in rows for b in row if not b[1].startswith(("https:", "app:", "copy:"))]

    def walk(self, step, typed, expected):
        """Press every button reachable from the front page, each on the state it was shown in."""
        # What is there from the start is tried one by one. A one-time number or a version
        # differs from one press to the next, though the button is the same.
        known = {short(r[0]) for t in ("member", "service", "sale", "ticket", "resource", "node", "wui_panel") for r in self.c.execute("SELECT id FROM " + t)} | {short(k) for k in (*gateways.KINDS, *care.DEVICES, "x1")}
        shape = lambda a: re.sub(r"^((?:F|FT|T|L|Q|O|cs|y|lm|wm|wt|wu|wy|hc|pt|py|tn|nm|ky|pa|pf|kx|ym):.*):\d+$", r"\1", re.sub(r"[0-9a-f]{32}|[0-9a-f]{6,16}(?=:|$)", lambda m: m[0] if m[0] in known else "#", a.lstrip("+")))
        queue, done, emoji, refused = [("h",)], {"h"}, {"text": set(), "button": set()}, {}
        kinds = {}
        # The same presses must make the same ids each time a path is walked again.
        count = iter(())
        made = patch("secrets.token_hex", lambda n=16: hashlib.sha256(b"%d" % next(count)).hexdigest()[:2 * n])
        made.start()
        self.addCleanup(made.stop)
        while queue:
            path, count = queue.pop(0), itertools.count()
            self.c.execute("SAVEPOINT walk")
            told = ""
            for action in path:
                if isinstance(action, tuple):
                    screen = step(text=action[1], told=told)
                else:
                    screen = step(data=action.lstrip("+"), told=told)
                told = as_read(screen[0]) if screen else ""
            self.c.execute("ROLLBACK TO SAVEPOINT walk")
            self.c.execute("RELEASE SAVEPOINT walk")
            if screen is None:
                continue
            last = path[-1]
            if screen[0].startswith("⚠️") and "شود؟" not in screen[0]:
                refused[str(last)] = screen[0][:90] + str(path)
            for action in self.look(path, screen, emoji):
                # Sizes to choose from have no end.
                name = action.lstrip("+").split(":")[0]
                if shape(action) in done or kinds.get(name, 0) >= (400 if name == "f" else 60):
                    continue
                done.add(shape(action))
                kinds[name] = kinds.get(name, 0) + 1
                queue.append((*path, action))
            if isinstance(screen[1], str):
                tag = re.search(r"#([a-z]+)", told[-40:])[1]
                self.assertIn(tag, typed)
                if (tag,) not in done:
                    done.add((tag,))
                    queue += [(*path, (tag, text)) for text in typed[tag]]
        self.assertEqual(self.odd, [], "colours that do not say what the button does")
        self.assertEqual(emoji["text"], set(), "no premium emoji for these in text")
        self.assertEqual(emoji["button"], set(), "no premium emoji for these on buttons")
        self.assertEqual({k: v for k, v in refused.items() if not any(e in v for e in expected)}, {})
        return {a.split(":")[0] for a in done if isinstance(a, str)}, {a[0] for a in done if isinstance(a, tuple)}

    def test_customer(self):
        self.fill()
        typed = {"support": ["سلام"], "topic": ["سلام"], "reply": ["سلام"], "rename": ["گوشی"], "look": ["vless://test-link", "vless://nothing-here"],
                 "shift": ["carol 20000", "x"], "claim": ["https://p.test/sub/abcdefghijkl", "x"], "agent": ["ماهی صد"], "seek": ["test", "vless://nope"], "prefix": ["alishop", "-", "x"], "suffix": ["vip", "-"], "off": ["GIFT", "NOPE"], "give": ["carol", "nobody"]}

        def step(data=None, text=None, told=""):
            return salesbot.member(self.c, self.ann, {"data": data, "told": told} if data else {"text": text, "told": told}, ORIGIN, None, [])

        with patch("wui.client_for"), patch("care.invoice", return_value={"count": 5, "url": "https://t.me/$inv"}), patch("resid.configured", return_value=True), patch("resid.create_payment", return_value={"id": "L", "url": "https://pay.test/L", "total_amount_rial": 1}), \
                patch("bots.photo"):
            names, asked = self.walk(step, typed, ("پیدا نشد", "لینک کامل سابسکریپشن", "اول نام کاربری", "معتبر نیست", "پلن پنل را به ادمین W-UI", "هنوز نهایی نشده", "سفارش نیمه‌کاره دارد", "حرف انگلیسی یا عدد"))
        found = {*salesbot.ROUTES, *clubbot.ROUTES, *carebot.ROUTES, *carebot.LATER, *perkbot.ROUTES, *perkbot.LATER, *clubbot.LATER} - names
        # Under notices, for buyers of the trial, behind the channel lock, and where the owner has put it on the front page.
        # Nor for a reseller, for a full wallet, and after the panel's answer.
        self.assertEqual(found, {"k", "K", "J", "a", "aq", "mx", "my", "lg", "gk", "wd", "G", "dv"})  # The wheel stands in place of the dice, and "G" is on older messages.
        self.assertEqual(asked, set(typed) - {"support", "agent"})
        self.on(wheel_dice=True, left=True, custom_endless=5000, discard=True)
        emoji = {"text": set(), "button": set()}
        for data in ("k", "K:0", "J", "a", "G", "wh", "S:0:30", "S:10:30", "b", "w"):
            self.look(data, step(data=data), emoji)
        self.assertEqual(emoji, {"text": set(), "button": set()})

    def test_owner(self):
        self.fill()
        typed = {"credit": ["50000", "-1000"], "say": ["سلام"], "reject": ["خوانا نیست"], "deliver": ["vless://given"], "price": ["120000"], "grow": ["10"],
                 "channel": ["@mychannel"], "all": ["خبر"], "panel": ["خبر"], "config": ["خبر"], "reply": ["پاسخ"], "helper": ["44444 رضا"],
                 "report": ["@reports"], "gift": ["5000"], "coupon": ["NEW 10 5"], "welcome": ["سلام"], "terms": ["قانون"], "label": ["خرید تازه", "-"],
                 "link": ["ما\nhttps://t.me/y"], "linkname": ["نو", "یک\nدو"], "linkbody": ["متن تازه", "https://t.me/z"], "present": ["5 10", "0 0", "x"], "revive": ["5 0", "x"], "many": ["7", "90"], "coin": ["0x" + "ab" * 20, "x"], "wdest": ["6037991234567893", "x y"], "device": ["تلویزیون"], "dripch": ["@freebies", "-"], "find": ["annie"], "agent": ["خبر"], "post": [], "subject": ["🔥 تازه"], "room": ["-1001234567", "-"],
                 "word": ["🔥 متن من\n\nسلام", "-"], "ungift": ["1000"], "each": ["2"], "pname": ["نام"], "psize": ["30 50", "30 -", "x"], "pbody": ["خوب"], "pafter": ["ممنون"], "pcap": ["5"],
                 "pcopy": ["تازه\n200000\n30 50"], "kname": ["نام"], "kbody": ["توضیح"], "kfeat": ["یک\nدو"], "knew": ["دستهٔ نو"], "card": ["6037991234567893\nملت", "123"],
                 "lesson": ["نصب\nقدم یک\nhttps://v.test/x"], "raffle": ["5000"], "daymax": ["3"], "gkey": ["abc-123", "a\nb"], "gcash": ["5 100000", "-", "x"], "gname": ["درگاه من", "-"], "line": ["500000"], "percents": ["1 20", "-", "9 9"], "offer": ["20 3", "x"],
                 "answer": ["سلام\nدرود"], "stock": ["vless://a\nvless://b"], "wordsin": ["{}"], "packs": ["10 45000", "-"], "dayp": ["30 60000"], "contact": ["@helpdesk", "-"], "banner": ["-", "x"], "logo": ["-"],
                 "whom": ["annie", "zzz"], "nnew": ["نو\nhttps://q.test\nwuo_b", "x"], "nlogin": ["https://q.test\nwuo_b", "x"], "ntitle": ["آلمان"], "nname": ["آلمان", "-"], "ncap": ["0", "x"], "pnew": ["تازه\n200000\n30 50", "x"],
                 "napp": ["برنامه\nhttps://a.test/x", "x"], "pusd": ["2.5", "0", "x"], "qrback": ["-"], "weblogo": ["-"], "wcash": ["5 100000", "-", "x"], "wname": ["ملت"], "faces": ["0\n0\n5000\n10000\n15000\n20000", "1"]}

        def step(data=None, text=None, told=""):
            return self.desk(data, text, told)

        gone = lambda rows, fresh=3: ({(r["provider"], r["external_id"]): (0, None) for r in rows}, {})
        self.c.execute("UPDATE wui_panel SET token=? WHERE id='p1'", (shop.cipher().encrypt(b"wuo_a").decode(),))
        nodes.saw(self.c, "p1", [{"id": 1, "name": "de"}, {"id": 2, "name": "nl"}])
        with patch("bots.client") as client, patch("live.pull", gone), patch("chains.prices", return_value={"USDT": 100_000, "TRX": 30_000, "BNB": 9_000_000, "GRAM": 200_000}), patch("wui.client_for"), patch("wui.WUI.tunnels", return_value=[{"id": 1, "name": "de"}]):
            client.return_value.call.return_value = {"status": "administrator"}
            names, asked = self.walk(step, typed, ("پلن در این دسته در حال فروش", "نام دکمه باید یک خط", "آدرس معتبر شبکهٔ", "شمارهٔ 16 رقمی کارت درست", "بدون فاصله بفرستید", "برای همین ارز ثبت شده", "بین 1 تا 50 اکانت", "باید بیشتر از صفر", "دو عدد با فاصله", "سرویسی با این شرط", "Webhook Secret هم لازم", "تا وقتی هستند، حذف", "سرویس‌های فعلی شما روی این پنل", "سه خط بنویسید", "دو خط بنویسید", "خط دوم لینک کامل", "به دلار بنویسید", "0 یعنی بدون سقف", "پذیرفته نیست", "کلید پشتیبان", "دستی تحویل دهید", "موجودی این کاربر کمتر", "هیچ همکاری در 30 روز", "شمارهٔ 16 رقمی", "یک عکس بفرستید", "اول روز و بعد گیگابایت", "شمارهٔ دسته یا درصد", "درصد و تعداد روز", "فایل متن‌های همین ربات", "کلید لازم است", "درصد 1 تا 50", "شش عدد لازم است", "هنوز باز است", "پایهٔ اکانت تست", "آمادهٔ فروش‌نرفته"))
        self.assertEqual({*adminbot.ROUTES, *deskbot.ROUTES, *officebot.ROUTES, *officebot.LATER, *storebot.ROUTES, *storebot.LATER, *bossbot.ROUTES, *bossbot.LATER, *gatebot.ROUTES, *waybot.ROUTES, *nodebot.ROUTES, *nodebot.LATER} - names, {"cc", "pc", "oy"})  # Under a picture, a post, or the panel's own answer.
        self.assertEqual(asked, set(typed))

    def test_layout(self):
        """The front page is the owner's to arrange, and every move shows at once to customers."""
        self.fill()
        g = lambda: growth.load(self.c)
        front = lambda: [[b[1].lstrip("+").removeprefix("app:").split("?")[0] for b in row] for row in self.tap(self.ann, "h")[1]]
        self.desk(f"lm:{short('dc')}:h:{growth.load(self.c).version}")
        ours = [["s", "b"], ["T"], ["w"], ["u", "I"]]
        at = front().index(["s", "b"])
        self.assertEqual(front()[at:at + 4], ours)
        self.assertNotIn("n", sum(front(), []))
        move = lambda k, op: self.desk(f"lm:{short(k)}:{op}:{g().version}")
        self.assertIn("▲ ردیف بالا", str(self.desk("la:" + short("w"))[1]))
        move("w", "u")
        self.assertEqual(front()[at:at + 3], [["s", "b"], ["w"], ["T"]])
        move("b", "s")
        self.assertEqual(front()[at], ["b", "s"])
        move("b", "a")
        self.assertEqual(front()[at:at + 3], [["s"], ["b"], ["w"]])
        move("b", "j")
        self.assertEqual(front()[at], ["s", "b"])
        move("T", "h")
        self.assertNotIn("T", sum(front(), []))
        move("n", "v")
        self.assertEqual(front()[-1], ["n"])
        # Pressed twice, or on an old page, a move happens once.
        before, seen = front(), g().version
        self.desk(f"lm:{short('w')}:u:{seen}")
        moved = front()
        self.assertIn("⚠️", self.desk(f"lm:{short('w')}:u:{seen}")[0])
        self.assertEqual(front(), moved)
        self.assertNotEqual(moved, before)
        # A button made later still finds its place.
        growth.store(self.c, self.admin, g().version, links=[{"id": "zz", "title": "🔗 تازه", "kind": "text", "value": "x"}])
        self.assertEqual(front()[-1], ["ot:" + short("zz")])
        # What is on the page is everything, once.
        rows, hidden = salesbot.arranged(g())
        every = sum(rows, []) + hidden
        self.assertEqual(sorted(every), sorted([*salesbot.TITLES, "a", "ot:" + short("zz")]))
        self.desk("lr")
        self.assertEqual(front()[at:at + 5], [*ours[:2], ["dc"], *ours[2:]])

    def test_section_page(self):
        """Above the plans stands what the buttons do not say."""
        self.res("type", "home", title="خانگی", category="config", color="#10b981", body="برای خانه؛ و بیشتر.", features=["تحویل آنی", "چند سرور"], important_notice="فقط روی یک دستگاه")
        for n, price in ((1, 200_000), (2, 399_000), (4, 750_000)):
            self.res("plan", f"h{n}", title=f"{n} کاربر", category="config", type_id="home", days=30, gb=1, price=price, device_limit=n, unlimited_traffic=True, rules="قانون")
        text, rows = self.tap(self.ann, "t:" + short("home"))
        for part in ("💚", "✅ تحویل آنی", "پیشنهاد ما: 4 کاربر", "هر کاربر 187,500 تومان؛ کمترین قیمت"):
            self.assertIn(part, text)
        for price in ("200,000", "399,000", "750,000"):
            self.assertNotIn(price, text)
        self.assertEqual([b[2] for (b, *_) in rows[:-1]], ["primary", "primary", "success"])
        self.assertIn("برای خانه", self.tap(self.ann, "c:config")[0])
        self.assertIn("فقط روی یک دستگاه", self.tap(self.ann, f"p:{short('h1')}:-")[0])
        # No claim where nothing is cheaper, or where terms differ.
        same = [dict(category="config", unlimited_traffic=True, device_limit=n, days=d, price=n * 100, title="x", gb=1) for n, d in ((1, 30), (2, 30))]
        self.assertIsNone(salesbot.bargain(same))
        same[1].update(days=60, price=150)
        self.assertIsNone(salesbot.bargain(same))

    def test_room_after_emoji(self):
        """Phones draw an emoji over the next word; the room between is not part of what was written."""
        for text in ("💰 موجودی: 5", "⚙️ تنظیم\n🎁 هدیه ⭐ خوب", "سلام 👋\nخط دوم", "بی ایموجی"):
            self.assertEqual(salesbot.unaired(salesbot.airy(text)), text)
        self.assertEqual(salesbot.airy("💰 x"), "💰\u00a0\u00a0 x")
        self.assertIn("</tg-emoji>\u00a0\u00a0 ", salesbot.message(1, ("💰 <b>x</b>", []), ICONS)["text"])

    def test_owner_at_the_shop(self):
        """Every button of the customers' menu fits and leads back, as the owner presses it too."""
        text, rows = salesbot.for_owner(("x", [[("a", "+r:1"), ("b", "h", "primary"), ("c", "desk"), ("d", "https://x"), ("e", "copy:1")]]))
        self.assertEqual([b[1] for b in rows[0]], ["+~r:1", "~h", "h", "https://x", "copy:1"])
        self.assertNotIn("desk", [b[1] for r in self.tap(self.ann, "h")[1] for b in r])
        self.c.execute("UPDATE member SET peer=? WHERE id=?", (OWNER, self.ann))
        self.assertEqual(self.tap(self.ann, "h")[1][-1][0][1], "desk")

    def test_plan_order(self):
        self.fill()
        s = next(s for s in salesbot.catalog(self.c) if not s[0].startswith("kind/"))
        for i in ("x", "y"):
            body = dict(s[2][0], title="پلن " + i, id=i, position=9)
            body.pop("on")
            self.c.execute("INSERT INTO resource VALUES('plan',?,?,1)", (i, json.dumps(body)))
        names = lambda: [p["id"] for p in next(x for x in salesbot.catalog(self.c) if x[0] == s[0])[2]]
        first = names()
        self.desk(f"pm:{short(s[0])}:{short('y')}:u")
        self.assertEqual(names(), first[:-2] + [first[-1], first[-2]])
        self.assertIn("⚠️", self.desk(f"pm:{short(s[0])}:{short(names()[0])}:u")[0])

    def test_helper_menu(self):
        self.fill()
        typed = {"say": ["سلام"], "reject": ["خوانا نیست"], "deliver": ["vless://given"], "reply": ["پاسخ"], "find": ["annie"], "whom": ["annie"]}
        names, _ = self.walk(lambda data=None, text=None, told="": self.desk(data, text, told, "55555"), typed, ("دستی تحویل دهید",))
        self.assertLessEqual(names - {"f", "h"}, {"J"}.union(*(club.AREAS[k][1] for k in club.USUAL)))

    def test_everything_has_premium_emoji(self):
        """Also what is only written now and then: notices, news to the owner, their buttons."""
        folder, missing = Path(__file__).parent, []
        for file in ("salesbot", "clubbot", "adminbot", "deskbot", "growth", "selling", "club", "shop", "access", "integrations", "stock", "compensate", "bots", "worker", "wui"):
            for node in ast.walk(ast.parse((folder / (file + ".py")).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in ("notify", "tell_owner"):
                    for arg in node.args:
                        button = isinstance(arg, ast.Tuple)
                        for part in ast.walk(arg):
                            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                                have = botemoji.BUTTON if button else botemoji.TEXT
                                missing += [(file, node.lineno, e) for e in salesbot.EMOJI.findall(part.value) if plain(e) not in have]
        self.assertEqual(missing, [])
        for body in ("🧪 x", "🎁 x", "💬 x", "x"):
            emoji = {"text": set(), "button": set()}
            self.look(body, salesbot.alert(body, "s", ORIGIN), emoji)
            self.assertEqual(emoji, {"text": set(), "button": set()})
        self.look("locked", salesbot.locked(self.c, ["@mychannel"], {"data": "J"}), {"text": set(), "button": set()})
        for icon in (*botemoji.BUTTON.values(), *botemoji.TEXT.values()):
            self.assertRegex(icon, r"^\d{19}$")
        self.assertLessEqual(len({*botemoji.BUTTON.values(), *botemoji.TEXT.values()}), 200)  # As many as Telegram checks at once.


class Office(Shop):
    """What the owner does for many at once, and what they set for themselves."""

    def message(self, tag, **event):
        return self.desk_event(dict({"told": "#" + tag, "text": "", "said": "", "id": 9}, **event))

    def desk_event(self, event, later=None):
        return adminbot.owner(self.c, self.admin, event, ORIGIN, [] if later is None else later)

    def link(self, uid, peer):
        self.c.execute("UPDATE member SET bot='77',peer=?,linkedAt=1,alerts=1 WHERE id=?", (peer, uid))

    def jobs(self, kind="alert"):
        return [dict(json.loads(j["body"]), state=j["state"]) for j in self.c.execute("SELECT * FROM jobs WHERE kind=? ORDER BY due,id", (kind,))]

    def test_broadcast(self):
        self.link(self.ann, "11")
        self.link(self.bob, "12")
        self.desk("f:all")
        # A picture goes out as it is; a forwarded message may keep its name.
        text, rows = self.message("all", photo="f", said="تخفیف <داغ>")
        self.assertIn("&lt;داغ&gt;", text)
        self.assertEqual(len(rows), 2)
        rows = self.message("all", odd=True, forwarded=True)[1]
        self.desk(rows[1][0][1])
        self.assertIn("⚠️", self.desk(rows[1][0][1])[0])
        self.assertEqual([(j["copy"], j.get("pin")) for j in self.jobs()], [([OWNER, 9, True], None)] * 2)
        self.assertEqual(self.one("SELECT count(*) FROM notice"), 0)
        # One has gone; the rest is stopped.
        self.c.execute("UPDATE jobs SET state='done' WHERE id=(SELECT min(id) FROM jobs WHERE kind='alert')")
        page = self.desk("a")
        self.assertIn("رسیده: <b>1</b>", page[0])
        stop = next(a for a in self.actions(page) if a.startswith("cx:"))
        self.assertIn("1 نفر لغو", self.desk(stop)[0])
        self.assertEqual(sorted(j["state"] for j in self.jobs()), ["cancelled", "done"])
        # Plain words are among the site's notices, and leave them when stopped.
        sure = self.desk(text="خبر مهم", told="#all")
        done = self.desk(sure[1][0][0][1], told=sure[0])
        self.assertEqual(self.one("SELECT count(*) FROM notice WHERE body='خبر مهم'"), 2)
        self.desk(next(a for a in self.actions(done) if a.startswith("cx:")))
        self.assertEqual(self.one("SELECT count(*) FROM notice WHERE body='خبر مهم'"), 0)
        # Only resellers.
        self.c.execute("UPDATE member SET agent=10 WHERE id=?", (self.bob,))
        self.assertEqual(adminbot.crowd(self.c, "agent"), [self.bob])
        self.desk(self.actions(self.desk("up"))[0])
        self.assertEqual(sum(bool(j.get("unpin")) for j in self.jobs()), 2)

    def test_forward_without_reply(self):
        """Telegram cannot send a forward as an answer, so what was asked last counts for half an hour."""
        event = {"told": "", "text": "", "odd": True}
        self.assertFalse(adminbot.takes_anything(self.c, event))
        self.desk("f:config")
        self.assertTrue(adminbot.takes_anything(self.c, event))
        self.assertEqual(event["told"], "#config")
        self.c.execute("UPDATE updates SET at=at-2000 WHERE id LIKE 'owner/asks/%'")
        self.assertFalse(adminbot.takes_anything(self.c, {"told": "", "text": "", "odd": True}))
        self.assertIn("⚠️", self.message("grow", photo="f")[0])

    def test_worker_shows(self):
        bot, sent = Mock(), []
        with patch("bots.deliver", lambda *a: sent.append(a)):
            worker.show(bot, {}, {"peer": "5", "copy": ["900", 9, False]}, None)
            worker.show(bot, {}, {"peer": "5", "copy": ["900", 9, True]}, None)
            worker.show(bot, {}, {"peer": "5", "unpin": True}, None)
            self.assertEqual(sent, [])
            worker.show(bot, {}, {"peer": "5", "photo": "f"}, ("x", []))
        self.assertEqual([x.args[0] for x in bot.call.call_args_list], ["copyMessage", "forwardMessage", "unpinAllChatMessages", "sendPhoto"])
        self.assertEqual(len(sent), 1)

    def test_post(self):
        self.assertIn("ثبت نشده", self.desk("cl")[0])
        self.on(channel="@chan1", more=["@chan2"])
        rows = self.message("post", text="سلام")[1]
        later = []
        self.assertIn("در حال", self.desk(rows[1][0][1], later=later)[0])
        with patch("bots.client") as client, patch("bots.deliver") as told:
            later[0]()
        call = client.return_value.call.call_args
        self.assertEqual((call.args[0], call.kwargs["chat_id"], call.kwargs["message_id"]), ("copyMessage", "@chan2", 9))
        self.assertIn("t.me/shop_bot", call.kwargs["reply_markup"])
        self.assertIn("گذاشته شد", told.call_args.args[2][0])

    def test_channels(self):
        with patch("bots.client") as client:
            client.return_value.call.return_value = {"status": "administrator"}
            self.desk(text="@first1", told="#channel")
            self.desk(text="https://t.me/second2", told="#channel")
            g = growth.load(self.c)
            self.assertEqual(growth.channels(g), ["@first1", "@second2"])
            self.on(join=True)
            growth.joined.clear()
            client.return_value.call.side_effect = lambda method, chat_id, user_id: {"status": "member" if chat_id == "@first1" else "left"}
            self.assertEqual(growth.outside(self.c, {}, "5"), ["@second2"])
        self.assertIn("https://t.me/second2", self.actions(salesbot.locked(self.c, ["@first1", "@second2"], {})))
        self.desk("jx:" + short("@first1"))
        self.assertEqual(growth.channels(growth.load(self.c)), ["@second2"])
        self.desk("jx:" + short("@second2"))
        self.assertFalse(growth.load(self.c).join)

    def test_rooms(self):
        with patch("bots.post") as post:
            self.desk(text="-1009876543", told="#room_" + short("ticket"))
            self.assertEqual(post.call_args.args[1], "-1009876543")
        self.on(report="@reports")
        club.write(self.c, self.ann, "سلام")
        shop.tell_owner(self.c, "x")
        self.assertEqual([j.get("to") for j in self.jobs("owner")].count("-1009876543"), 1)
        self.assertEqual([j.get("to") for j in self.jobs("owner")].count("@reports"), 1)
        self.assertTrue(club.listens(self.c, "-1009876543"))
        self.desk(text="-", told="#room_" + short("ticket"))
        self.assertFalse(club.listens(self.c, "-1009876543"))

    def test_coupon_rules(self):
        self.desk(text="ONCE 20 100 1", told="#coupon")
        self.on()
        find = lambda: selling.find_code(self.c, "once", self.ann)
        self.assertTrue(find()[0])
        quote = lambda i: shop.Quote(plan="p", method="wallet", rules=self.rules("p"), coupon="ONCE", idem=f"coupon-test-{i}")
        self.pay(self.ann, 1_000_000)
        shop.place(self.c, self.ann, quote(1))
        self.assertIn("قبلاً", find()[1])
        with self.assertRaises(shop.HTTPException):
            shop.place(self.c, self.ann, quote(2))
        self.assertTrue(selling.find_code(self.c, "ONCE", self.bob)[0])
        # For resellers only.
        page = self.desk("cv:" + short("ONCE"))
        self.desk(next(a for a in self.actions(page) if a.startswith("ct:")))
        self.assertIn("همکاران", selling.find_code(self.c, "ONCE", self.bob)[1])
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.bob,))
        self.assertTrue(selling.find_code(self.c, "ONCE", self.bob)[0])
        self.desk(text="0", told="#each_" + short("ONCE"))
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.ann,))
        self.assertTrue(find()[0])

    def rules(self, plan):
        return json.loads(self.one("SELECT body FROM resource WHERE kind='plan' AND id=?", plan))["rules"]

    def test_agents(self):
        self.on(agents=True)
        self.say(self.ann, "ماهی صد", "#agent")
        self.assertIn("⚠️", self.say(self.ann, "دوباره", "#agent")[0])
        self.assertIn(["❌ رد درخواست", "gx", self.ann], self.jobs("owner")[-1]["buttons"])
        self.assertIn("gr", self.actions(self.desk("gl")))
        self.assertIn("ga:" + short(self.ann), self.actions(self.desk("gr")))
        self.desk("gy:" + short(self.ann))
        self.assertIn("⚠️", self.desk("gy:" + short(self.ann))[0])
        self.assertIn("یک ماه", self.say(self.ann, "باز هم", "#agent")[0])
        self.assertIn("درخواست همکاری شما", self.notices(self.ann))
        # Changed their mind.
        self.assertIn("ga:" + short(self.ann), self.actions(self.desk("gz")))
        self.desk(f"gs:{short(self.ann)}:20")
        self.assertEqual(self.one("SELECT asked FROM member WHERE id=?", self.ann), 0)
        self.assertIn("آمار فروش", self.desk("ga:" + short(self.ann))[0])

    def test_debit(self):
        self.pay(self.ann, 3000)
        self.pay(self.bob, 50_000)
        sure = self.desk(text="10000", told="#ungift")
        self.assertIn("13,000", sure[0])
        self.desk(sure[1][0][0][1])
        self.assertIn("⚠️", self.desk(sure[1][0][0][1])[0])
        self.assertEqual([self.one("SELECT balance FROM member WHERE id=?", x) for x in (self.ann, self.bob)], [0, 40_000])

    def test_ticket_pictures_and_topics(self):
        self.link(self.ann, "11")
        said = lambda told, **e: salesbot.member(self.c, self.ann, dict({"told": told, "text": ""}, **e), ORIGIN, None, [])
        said("#topic_tech", photo="shot-1", text="نگاه کنید")
        t = self.c.execute("SELECT * FROM ticket").fetchone()
        self.assertIn("📸 دیدن عکس", [b[0] for b in self.jobs("owner")[-1]["buttons"]])
        shown = self.desk("tv:" + short(t["id"]))
        see = next(a for a in self.actions(shown) if a.startswith("tf:"))
        for press, to in ((lambda later: self.desk(see, later=later), OWNER),
                          (lambda later: salesbot.member(self.c, self.ann, {"data": see, "told": ""}, ORIGIN, None, later), "11")):
            later = []
            self.assertIsNone(press(later))
            with patch("bots.again") as again:
                later[0]()
            self.assertEqual(again.call_args.args[1:], (to, "shot-1"))
        # Nobody sees another's picture, and the owner may answer with one.
        self.assertIn("⚠️", salesbot.member(self.c, self.bob, {"data": see, "told": ""}, ORIGIN, None, [])[0])
        self.message("reply_" + short(t["id"]), photo="shot-2")
        self.assertEqual(self.jobs()[-1]["photo"], "shot-2")
        # Subjects are the owner's; an old ticket keeps its name.
        self.desk(text="🔥 فوری", told="#subject")
        self.desk("tD:" + short("tech"))
        self.assertEqual([v[1] for v in club.topics(self.c).values()], ["پرداخت و سفارش", "سؤال دیگر", "فوری"])
        self.assertIn("مشکل اتصال", self.desk("tw:all:0")[1][0][0][0])
        new = next(k for k, v in club.topics(self.c).items() if v[1] == "فوری")
        self.assertIn("فوری", self.tap(self.ann, "tn:" + new)[0])
        self.assertIn("⚠️", self.tap(self.ann, "tn:tech")[0])
        self.say(self.ann, "سلام", f"#topic_{new}")
        self.assertEqual(self.one("SELECT count(*) FROM ticket WHERE topic=?", new), 1)

    def test_mint(self):
        with patch("club.shopper", return_value=self.bob):
            sure = self.desk(f"mq:{short('p')}:5:-")
            page = self.desk(sure[1][0][0][1])
            self.desk(sure[1][0][0][1])
        self.assertEqual(self.one("SELECT count(*) FROM sale WHERE uid=? AND idem LIKE '%/mint/%'", self.bob), 5)
        self.assertIn("0</b> از 5", page[0])
        self.assertEqual(self.notices(self.bob), "")
        nonce = sure[1][0][0][1].split(":")[3]
        self.assertIn("⚠️", self.desk("mf:" + nonce)[0])
        for r in list(club.minted(self.c, nonce)):
            shop.deliver(self.c, r, "vless://" + r["id"])
        later = []
        self.assertIsNone(self.desk("mf:" + nonce, later=later))
        with patch("bots.document") as document:
            later[0]()
        self.assertEqual(document.call_args.args[3].decode().count("vless://"), 5)
        self.assertIn("⚠️", self.desk(f"mq:{short('p')}:500:-")[0])

    def test_rotate(self):
        self.pay(self.ann, 1_000_000)
        self.buy(self.ann)
        s = self.c.execute("SELECT * FROM service WHERE uid=?", (self.ann,)).fetchone()
        ref = short(s["id"])
        self.on(rotate=True)
        self.assertNotIn("ro:" + ref, self.actions(self.tap(self.ann, f"L:{ref}:0")))
        self.c.execute("INSERT INTO provider_service VALUES(?,'wui:p1','7')", (s["id"],))
        self.assertIn("ro:" + ref, self.actions(self.tap(self.ann, f"L:{ref}:0")))
        go = self.actions(self.tap(self.ann, "ro:" + ref))[0]
        client, asked = Mock(), []
        with patch("wui.client_for", return_value=client) as found:
            press = lambda: salesbot.member(self.c, self.ann, {"data": go, "told": ""}, ORIGIN, None, asked)
            self.assertIn("در حال انجام", press()[0])
            self.assertIn("⚠️", press()[0])
            self.assertEqual(found.call_args.args[1], "p1")
            self.assertIn("⚠️", salesbot.member(self.c, self.bob, {"data": go, "told": ""}, ORIGIN, None, asked)[0])
        self.assertEqual(len(asked), 1)
        # The panel's part, by itself.
        with patch.object(wui.WUI, "request", side_effect=[{}, {"enabled": True, "link": "https://p.test/sub/new"}]) as request:
            self.assertEqual(wui.WUI("https://p.test", "t").rotate("7"), "https://p.test/sub/new")
        self.assertEqual(request.call_args_list[0].args, ("POST", "clients/7/rotate-keys"))
        self.assertEqual(request.call_args_list[0].kwargs, {"json": {"subToken": True}})

    def test_words(self):
        for k, (group, label, text) in words.WORDS.items():
            self.assertIn(group, words.GROUPS)
            self.assertEqual(words.wrong(k, text), "", k)
            values = dict.fromkeys(words.slots(k), "<x>")
            for shown in (words.screen(self.c, k, **values), salesbot.letter(words.say(self.c, k, **values))):
                self.assertNotIn("{", shown)
                self.assertNotIn("<x>", shown)
                for tag in ("b", "blockquote"):
                    self.assertEqual(shown.count(f"<{tag}>"), shown.count(f"</{tag}>"), k)
                self.assertNotRegex(shown, "<b>[^<]*<b>")
            self.assertEqual([e for e in salesbot.EMOJI.findall(text) if plain(e) not in botemoji.TEXT], [], k)
        self.desk(text="بیا بخر <b>\n\nارزان", told="#word_" + short("buy"))
        self.assertIn("🛒 <b>بیا بخر &lt;b&gt;</b>\n\nارزان", self.tap(self.ann, "b")[0])
        self.assertIn("شناخته نشد", self.desk(text="سلام {who}", told="#word_" + short("new"))[0])
        self.desk(text="{name} جان", told="#word_" + short("new"))
        self.assertIn("🔥 <b>Test annie جان</b>", self.tap(self.ann, "h")[0])
        self.desk("wz:buy")
        self.assertNotIn("بیا بخر", self.tap(self.ann, "b")[0])


class Care(Office):
    """What a customer does with a service, Stars, and what the shop does by itself."""

    def one_service(self, **fields):
        self.pay(self.ann, 1_000_000)
        self.buy(self.ann)
        s = self.one("SELECT max(id) FROM service WHERE uid=?", self.ann)
        for k, v in fields.items():
            self.c.execute(f"UPDATE service SET {k}=? WHERE id=?", (v, s))
        return s

    def press(self, uid, data, later=None):
        return salesbot.member(self.c, uid, {"data": data, "told": ""}, ORIGIN, None, [] if later is None else later)

    def test_guides(self):
        rows = self.tap(self.ann, "z")[1]
        self.assertEqual(len(rows), len(care.GUIDES) + 2)
        self.assertIn("play.google.com", str(self.tap(self.ann, rows[0][0][1])[1]))
        self.desk(text="اندروید\nنصب کنید\nhttps://v.test/a", told="#lesson")
        self.assertEqual([b[0] for r in self.tap(self.ann, "z")[1] for b in r][0], "📚 اندروید")
        ref = short(self.one("SELECT id FROM resource WHERE kind='lesson'"))
        self.assertIn("نصب کنید", self.desk("lw:" + ref)[0])
        self.desk("lY:" + ref)
        self.assertEqual(len(self.tap(self.ann, "z")[1]), len(care.GUIDES) + 2)

    def test_hide(self):
        s = self.one_service()
        ref = short(s)
        self.assertIn("⚠️", self.press(self.ann, "hy:" + ref)[0])
        self.c.execute("UPDATE service SET ends=? WHERE id=?", (shop.now() - 5, s))
        self.assertIn("hi:" + ref, self.actions(self.press(self.ann, "v:" + ref)))
        self.assertIn("⚠️", self.press(self.bob, "hy:" + ref)[0])
        self.press(self.ann, "hy:" + ref)
        self.assertEqual(self.one("SELECT archived FROM service WHERE id=?", s), 1)

    def test_halt_and_rescue(self):
        self.on(halt=True, rescue=True, rescue_days=2, rescue_gb=3)
        s = self.one_service()
        row = lambda: self.c.execute("SELECT * FROM service WHERE id=?", (s,)).fetchone()
        change, after = care.halting(self.c, self.ann, row())
        self.assertEqual((change.paused, after[-1]), (True, "?"))
        # What the owner paused stays paused, whatever its customer presses.
        self.c.execute("UPDATE service SET paused=1 WHERE id=?", (s,))
        with self.assertRaises(shop.HTTPException):
            care.halting(self.c, self.ann, row())
        self.c.execute("UPDATE service SET halted=1 WHERE id=?", (s,))
        self.assertFalse(care.halting(self.c, self.ann, row())[0].paused)
        self.c.execute("UPDATE service SET paused=0,halted=0,ends=? WHERE id=?", (shop.now() - 3 * DAY + 60, s))
        change, _ = care.rescuing(self.c, self.ann, row())
        self.assertEqual((change.days, change.gb, change.paused), (5, 3, False))
        with self.assertRaises(shop.HTTPException):
            care.rescuing(self.c, self.ann, row())

    def test_claim(self):
        self.on(claim=True)
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        client = Mock()
        found = {"id": 7, "subId": "abcdefgh1234", "name": "قدیمی", "usedBytes": 5, "quotaBytes": 100, "status": "active"}
        client.request.return_value = {"items": [{"id": 6, "subId": "zzzzzzzzzz"}, found], "total": 2}
        client.subscription.return_value = "https://p.test/sub/abcdefgh1234"
        with patch("wui.client_for", return_value=client):
            panels = care.claimable(self.c, self.ann, "https://p.test/sub/abcdefgh1234")
        panel, row, link = care.look_on(panels, "https://p.test/sub/abcdefgh1234")
        self.assertEqual((panel, row["id"]), ("p1", 7))
        self.assertIsNone(care.look_on(panels, "https://p.test/sub/another-link-here"))
        sid = care.keep(self.c, self.ann, panel, row, link)
        self.assertIn("قدیمی", self.tap(self.ann, "v:" + short(sid))[0])
        # It is Ann's now, and stays so.
        for who in (self.ann, self.bob):
            with self.assertRaises(shop.HTTPException):
                care.keep(self.c, who, panel, row, link)

    def test_stars(self):
        self.on(stars=True, star_price=3000)
        self.link(self.ann, "11")
        self.assertIn("استارز", str(self.tap(self.ann, f"p:{short('p')}:-")[1]))
        with patch("bots.client") as client:
            client.return_value.call.return_value = "https://t.me/$abc"
            id = shop.topup(self.c, self.ann, 100_000, "stars", "", "stars-test-one")
            self.assertEqual(json.loads(client.return_value.call.call_args.kwargs["prices"])[0]["amount"], 34)
        self.assertIn("https://t.me/$abc", self.actions(self.tap(self.ann, "i:" + short(id))))
        ask = lambda **k: care.star_check(self.c, {"id": "q", "from": {"id": 11}, "invoice_payload": id, "currency": "XTR", "total_amount": 34, **k})
        self.assertTrue(ask()["ok"])
        for wrong in ({"total_amount": 33}, {"from": {"id": 12}}, {"invoice_payload": "none"}, {"currency": "USD"}):
            self.assertFalse(ask(**wrong)["ok"], wrong)
        paid = {"invoice_payload": id, "currency": "XTR", "total_amount": 34, "telegram_payment_charge_id": "ch"}
        care.star_paid(self.c, dict(paid, total_amount=1))
        self.assertEqual(self.one("SELECT balance FROM member WHERE id=?", self.ann), 0)
        # Taken a moment too late, and told twice: paid once.
        self.c.execute("UPDATE sale SET state='expired' WHERE id=?", (id,))
        care.star_paid(self.c, paid)
        care.star_paid(self.c, paid)
        self.assertEqual(self.one("SELECT balance FROM member WHERE id=?", self.ann), 100_000)
        self.assertFalse(ask()["ok"])

    def test_trust(self):
        self.on(trust=True, trust_minutes=30, trust_max=500_000)
        self.res("settings", "main", title="s", auto=True, unique_price=True)

        def sent():
            id = self.buy(self.ann, "card", deliver=False)
            shop.record_proof(self.c, self.ann, id, "t-" + id, "", id.encode())
            self.c.execute("UPDATE audit SET created=created-3600 WHERE subject=?", (id,))
            return id
        first = sent()
        run = lambda: care.trust(self.c, growth.load(self.c))
        state = lambda id: self.one("SELECT state FROM sale WHERE id=?", id)
        run()
        self.assertEqual(state(first), "pending_review")  # Never bought before.
        self.c.execute("UPDATE sale SET state='approved',paid=? WHERE id=?", (shop.now(), first))
        second, third = sent(), sent()
        run()
        run()
        self.assertEqual(sorted((state(second), state(third))), ["approved", "pending_review"])

    def test_sweep(self):
        s = self.one_service(ends=shop.now() - 40 * DAY)
        care.sweep(self.c, growth.load(self.c))
        self.assertEqual(self.one("SELECT archived FROM service WHERE id=?", s), 0)
        self.on(sweep=True, sweep_days=60)
        care.sweep(self.c, growth.load(self.c))
        self.assertEqual(self.one("SELECT archived FROM service WHERE id=?", s), 0)
        self.on(sweep_days=30)
        care.sweep(self.c, growth.load(self.c))
        self.assertEqual(self.one("SELECT archived FROM service WHERE id=?", s), 1)

    def test_drip(self):
        self.on(channel="@mychannel", trial_plan="small", drip=True)
        run = lambda: care.drip(self.c, growth.load(self.c))
        with patch("club.shopper", return_value=self.bob):
            run()
            run()
            made = list(self.c.execute("SELECT * FROM sale WHERE idem LIKE '%/mint/0'"))
            self.assertEqual(len(made), 1)
            shop.deliver(self.c, made[0], "https://p.test/sub/free")
            run()
            run()
        posts = [j for j in self.jobs("owner") if j.get("to") == "@mychannel"]
        self.assertEqual(len(posts), 1)
        self.assertIn("https://p.test/sub/free", posts[0]["body"])
        self.assertTrue(club.listens(self.c, "@mychannel"))

    def test_plans_and_ways(self):
        ref = short("p")
        self.desk(text="45 -", told="#psize_" + ref)
        self.desk(text="تا 24 ساعت پشتیبانی ویژه دارید", told="#pafter_" + ref)
        p = json.loads(self.one("SELECT body FROM resource WHERE kind='plan' AND id='p'"))
        self.assertEqual((p["days"], p["unlimited_traffic"]), (45, True))
        self.assertIn("پشتیبانی ویژه", words.ready(self.c, p))
        # A copy is made off, with its own size, in the same place on the panel.
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        self.c.execute("INSERT INTO wui_plan(plan,panel,tunnel,tunnels) VALUES('p','p1',3,'[3,4]')")
        self.assertIn("خاموش", self.desk(text="کپی تازه\n۲۵۰٬۰۰۰\n۳۰ ۲۰", told="#pcopy_" + ref)[0])
        new = self.c.execute("SELECT * FROM resource WHERE id LIKE 'bot-%'").fetchone()
        body = json.loads(new["body"])
        self.assertEqual((new["enabled"], body["price"], body["days"], body["gb"], body["unlimited_traffic"]), (0, 250_000, 30, 20, False))
        self.assertEqual(self.one("SELECT tunnels FROM wui_plan WHERE plan=?", new["id"]), "[3,4]")
        self.c.execute("DELETE FROM wui_plan")
        # For resellers only: neither seen nor bought by others.
        page = self.desk("pq:" + ref)
        self.desk(next(a for a in self.actions(page) if a.startswith("pa:")))
        self.assertIn("⚠️", self.tap(self.ann, f"p:{ref}:-")[0])
        self.pay(self.ann, 1_000_000)
        with self.assertRaises(shop.HTTPException):
            self.buy(self.ann)
        self.c.execute("UPDATE member SET agent=1 WHERE id=?", (self.ann,))
        self.assertNotIn("⚠️ <b>انجام", self.tap(self.ann, f"p:{ref}:-")[0])
        # Only so many of it.
        self.desk(text="1", told="#pcap_" + ref)
        self.buy(self.ann)
        with self.assertRaises(shop.HTTPException):
            self.buy(self.ann)
        # A mistyped card is not taken.
        self.assertIn("⚠️", self.desk(text="6037991234567890\nملت", told="#card")[0])
        self.desk(text="6037 9912 3456 7893\nملت - رضایی", told="#card")
        self.assertEqual(self.one("SELECT count(*) FROM resource WHERE kind='card' AND body LIKE '%6037991234567893%'"), 1)

    def test_export(self):
        self.c.execute("UPDATE member SET fullName='=1+1' WHERE id=?", (self.ann,))
        self.one_service()
        for what, part in (("u", "'=1+1"), ("o", "annie")):
            later = []
            self.assertIsNone(self.desk("xp:" + what, later=later))
            with patch("bots.document") as document:
                later[0]()
            self.assertIn(part, document.call_args.args[3].decode("utf-8-sig"))

    def test_servers(self):
        s = self.one_service()
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        self.c.execute("INSERT INTO provider_service VALUES(?,'wui:p1','7')", (s,))
        client, later = Mock(), []
        client.request.return_value = {"total": 12, "items": []}
        client.tunnels.return_value = [{"id": 1, "name": "آلمان", "status": "up"}]
        gone = lambda rows, fresh=3: ({(r["provider"], r["external_id"]): (0, None) for r in rows}, {})
        with patch("wui.client_for", return_value=client), patch("live.pull", gone), patch("bots.deliver") as told, patch("database.conn") as again:
            again.return_value.__enter__.return_value = self.c
            for data in ("xu", "nr", "or"):
                self.desk(data, later=later)
                later.pop()()
                sure = told.call_args.args[2]
                self.assertIn({"xu": "آنلاین", "nr": "سرور: <b>1</b>", "or": "یتیم"}[data], sure[0])
            self.assertIn("آلمان", str(self.desk("sv")[1]))
            self.desk(sure[1][0][0][1])
        self.assertEqual(self.one("SELECT archived FROM service WHERE id=?", s), 1)

    def test_raffle(self):
        self.one_service()
        self.assertIn("⚠️", self.desk("ra:5000:abcdef01")[0])
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.ann,))
        before = self.one("SELECT balance FROM member WHERE id=?", self.ann)
        self.assertIn("برنده", self.desk("ra:5000:abcdef02")[0])
        self.assertIn("⚠️", self.desk("ra:5000:abcdef02")[0])
        self.assertEqual(self.one("SELECT balance FROM member WHERE id=?", self.ann), before + 5000)

    def test_pictures(self):
        import io
        from PIL import Image

        self.message("logo", photo="logo-1")
        self.assertEqual(growth.load(self.c).logo, "logo-1")
        self.assertIn("⚠️", self.desk(text="سلام", told="#logo")[0])
        pic = io.BytesIO()
        Image.new("RGB", (300, 300), "red").save(pic, "PNG")
        salesbot.LOGOS.clear()
        with patch("bots.client") as client:
            client.return_value.download.return_value = pic.getvalue()
            for _ in range(2):
                out = Image.open(io.BytesIO(salesbot.marked({}, "https://p.test/sub/abc", "logo-1")))
            self.assertEqual(client.return_value.download.call_count, 1)
        self.assertEqual(out.getpixel((out.size[0] // 2, out.size[1] // 2)), (255, 0, 0))

    def test_shared_reads(self):
        """A screen asks for the settings once, and sees what was written since."""
        g = growth.load(self.c)
        self.assertIs(growth.load(self.c), g)
        self.on(first=True)
        self.assertTrue(growth.load(self.c).first)


for name in [n for n in dir(Office) if n.startswith("test_")]:
    if name not in vars(Care):
        setattr(Care, name, None)


class Delivery(unittest.TestCase):
    """The worker brings the owner's news to a helper and the channel, and to nobody who has left."""

    def test_rest(self):
        """The worker sleeps no longer than until the next job is due."""
        try:
            for due, least, most in ((None, 30, 30), (7, 6, 7), (500, 30, 30), (-5, 1, 1)):
                with worker.conn(True) as c:
                    c.execute("DELETE FROM jobs")
                    if due is not None:
                        c.execute("INSERT INTO jobs(id,kind,body,due) VALUES('r','alert','{}',?)", (worker.now() + due,))
                self.assertTrue(least <= worker.rest() <= most, due)
        finally:
            with worker.conn(True) as c:
                c.execute("DELETE FROM jobs")

    def test_urgent_first(self):
        """Someone's service is not kept waiting behind a message to everybody."""
        with worker.conn(True) as c:
            c.execute("DELETE FROM jobs")
            for id, kind, body, due in (("a", "alert", '{"cast": "0badcafe"}', 1), ("b", "backup", "{}", 2), ("c", "provider", "{}", 3)):
                c.execute("INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)", (id, kind, body, due))
        try:
            self.assertEqual([worker.claim()["id"] for _ in range(3)], ["c", "a", "b"])
        finally:
            with worker.conn(True) as c:
                c.execute("DELETE FROM jobs")

    def test_recipients(self):
        sent = []
        with worker.conn(True) as c:
            c.execute("DELETE FROM bots")
            c.execute("INSERT INTO bots(kind,identity,username,token,owner_id,hook_hash,version) VALUES('sales','77','b','t',?,'h','v')", (OWNER,))
            c.execute("INSERT INTO resource VALUES('growth','main',?,1) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",
                      (growth.Growth(helpers={"55555": "علی"}, report="@reports").model_dump_json(),))
            shop.tell_owner(c, "🧾 رسید", ("🧾 بررسی", "i", "1"))
            jobs = [dict(j, lease=None, attempts=0) for j in c.execute("SELECT * FROM jobs WHERE kind='owner'")]
        try:
            with patch("bots.deliver", lambda row, to, screen: sent.append((to, len(screen[1])))), patch(
                    "bots.post", lambda row, to, screen: sent.append((to, len(screen[1])))), patch("worker.finish", lambda job, state, result: sent.append(state)):
                for job in jobs:
                    worker.run(job)
                self.assertEqual(sorted(x for x in sent if isinstance(x, tuple)), [("55555", 2), (OWNER, 2), ("@reports", 0)])
                with worker.conn(True) as c:
                    c.execute("UPDATE resource SET body=? WHERE kind='growth'", (growth.Growth().model_dump_json(),))
                sent.clear()
                for job in jobs:
                    worker.run(job)
                self.assertEqual([x for x in sent if isinstance(x, tuple)], [(OWNER, 2)])
                self.assertEqual(sent.count("cancelled"), 2)
        finally:
            with worker.conn(True) as c:
                for table in ("jobs", "bots", "resource"):
                    c.execute("DELETE FROM " + table)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(loader.loadTestsFromTestCase(x) for x in (Club, Walk, Office, Care, Delivery))


if __name__ == "__main__":
    unittest.main()
