"""Invitations, trial, automatic discounts, cashback, auto-renewal, extras, follow-ups, channel lock."""
import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet

tmp = tempfile.TemporaryDirectory()
url = os.getenv("PV_TEST_URL")
if url:
    from sqlalchemy import create_engine

    schema = "test_" + secrets.token_hex(8)
    with create_engine(url).begin() as c:
        c.exec_driver_sql("CREATE SCHEMA " + schema)
    url += "?options=-csearch_path%3D" + schema
os.environ.update(DATABASE_URL=url or "sqlite:///" + tmp.name + "/db", PV_ORIGIN="https://testserver", PV_KEY=Fernet.generate_key().decode())
from alembic import command
from alembic.config import Config

command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import access as a
import adminbot
import growth
import salesbot
import selling
import shop
from fastapi import HTTPException
from fastapi.testclient import TestClient
from salesbot import short

DAY, ORIGIN = 86400, "https://testserver"


class Rollback(Exception):
    pass


class Case(unittest.TestCase):
    def setUp(self):
        self.ctx = a.conn(True)
        self.c = c = self.ctx.__enter__()
        make = lambda name, admin=False: a.create(
            c, a.Signup(username=name, fullName="Test " + name, password="x" * 16, handle="" if admin else "@" + name + "x"), "", "h", admin)
        self.admin, self.ann, self.bob = make("owner", True), make("annie"), make("bobby")
        c.execute("UPDATE member SET status='approved',registered=? WHERE role='user'", (shop.now(),))
        self.res("settings", "main", title="s", auto=True, unique_price=False)
        self.res("type", "t", title="اکونومی", category="config")
        for id, price, on in (("p", 100_000, 1), ("small", 5_000, 0)):
            self.res("plan", id, on, title="پلن " + id, category="config", days=30, gb=50, price=price, type_id="t", rules="r")
        self.res("card", "k", title="ملت", destination="6104330000000000")

    def tearDown(self):
        self.ctx.__exit__(Rollback, Rollback(), None)

    def res(self, kind, id, on=1, **body):
        d = shop.Resource(kind=kind, id=id, **body).model_dump()
        self.c.execute("INSERT INTO resource VALUES(?,?,?,?) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",
                       (kind, id, json.dumps(d), on))

    def on(self, **fields):
        return growth.store(self.c, self.admin, growth.load(self.c).version, **fields)

    def one(self, sql, *v):
        return self.c.execute(sql, v).fetchone()[0]

    def balance(self, uid):
        return self.one("SELECT balance FROM member WHERE id=?", uid)

    def pay(self, uid, amount):
        self.c.execute("UPDATE member SET balance=? WHERE id=?", (amount, uid))

    def buy(self, uid, method="wallet", service=None, deliver=True):
        out = shop.place(self.c, uid, shop.Quote(plan="p", service=service, method=method, destination="k" if method == "card" else "",
                                                 rules="r", idem="test/" + secrets.token_hex(8)))
        if deliver:
            self.deliver(out["id"])
        return out["id"]

    def deliver(self, id):
        r = self.c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone()
        return shop.deliver(self.c, r, "vless://test")

    def round(self, times=2):
        for _ in range(times):
            for step in growth.STEPS:
                step(self.c, growth.load(self.c))

    def tap(self, uid, data):
        return salesbot.member(self.c, uid, {"data": data}, ORIGIN, None)

    def actions(self, screen):
        out = [b[1] for row in screen[1] for b in row]
        for x in out:
            if not x.startswith(("https:", "app:", "copy:")):
                self.assertLessEqual(len(x), 64)
        return out

    def test_off_by_default(self):
        home = self.actions(self.tap(self.ann, "h"))
        self.assertFalse({"T", "I"} & set(home))
        for data in ("T", "G", "I"):
            self.assertIn("⚠️", self.tap(self.ann, data)[0])
        self.pay(self.ann, 100_000)
        self.buy(self.ann)
        self.assertEqual(self.balance(self.ann), 0)
        self.c.execute("DELETE FROM notice")
        self.round()
        self.assertEqual(self.one("SELECT count(*) FROM notice"), 0)

    def test_referral(self):
        self.on(referral=True, referral_percent=10)
        self.c.execute("UPDATE member SET inviter=? WHERE id=?", (self.ann, self.bob))
        self.pay(self.bob, 300_000)
        self.buy(self.bob, deliver=False)
        self.round()
        self.assertEqual(self.balance(self.ann), 0)
        first = self.one("SELECT id FROM sale")
        self.deliver(first)
        self.round()
        self.assertEqual(self.balance(self.ann), 10_000)
        text, _ = screen = self.tap(self.ann, "I")
        self.assertIn(f"{ORIGIN}/?ref={short(self.ann)}", text)
        self.assertIn("10,000", text)
        self.actions(screen)
        # What was already spent cannot be taken back, the rest is, once.
        self.pay(self.ann, 4_000)
        self.c.execute("UPDATE sale SET state='revoked' WHERE id=?", (first,))
        self.round()
        self.assertEqual(self.balance(self.ann), 0)
        # Not from top-ups, and with "once" not from a second order.
        self.on(referral_once=True)
        self.c.execute("UPDATE sale SET state='approved',created=created-10 WHERE id=?", (first,))
        self.buy(self.bob)
        self.round()
        self.assertEqual(self.balance(self.ann), 0)

    def test_nothing_older_is_rewarded(self):
        self.c.execute("UPDATE member SET inviter=? WHERE id=?", (self.ann, self.bob))
        self.pay(self.bob, 100_000)
        self.buy(self.bob)
        self.c.execute("UPDATE sale SET paid=paid-100")
        self.on(referral=True)
        self.round()
        self.assertEqual(self.balance(self.ann), 0)

    def test_first_purchase(self):
        self.on(first=True, first_percent=20)
        page = self.tap(self.ann, f"p:{short('p')}:-")
        self.assertIn("80,000", page[0])
        pay = next(x for x in self.actions(page) if x.startswith("y:") and ":c:" in x)
        self.tap(self.ann, pay)
        # A second open order takes the discount over from the first.
        self.buy(self.ann, "card", deliver=False)
        self.assertEqual(self.one("SELECT count(*) FROM sale WHERE state='quoted'"), 1)
        self.assertEqual(self.one("SELECT count(*) FROM sale WHERE amount=80000"), 2)
        self.pay(self.ann, 200_000)
        self.buy(self.ann)
        self.assertEqual(self.balance(self.ann), 120_000)
        self.buy(self.ann)
        self.assertEqual(self.balance(self.ann), 20_000)

    def test_coupon_and_first_do_not_add_up(self):
        self.on(first=True, first_percent=20)
        self.c.execute("INSERT INTO resource VALUES('coupon','OFF',?,1)", (json.dumps(dict(id="OFF", percent=50, limit=1)),))
        q = lambda coupon: shop.place(self.c, self.ann, shop.Quote(plan="p", method="wallet", coupon=coupon, rules="r", idem="t/" + secrets.token_hex(8)))
        self.pay(self.ann, 200_000)
        self.assertEqual(q("OFF")["amount"], 50_000)
        self.assertEqual(self.one("SELECT coupon FROM sale"), "OFF")

    def test_stale_price_button(self):
        self.on(first=True)
        self.pay(self.ann, 500_000)
        page = self.tap(self.ann, f"p:{short('p')}:-")
        old = next(x for x in self.actions(page) if x.startswith("q:"))
        self.on(first=False)
        self.tap(self.ann, "y" + old[1:])
        self.assertEqual(self.one("SELECT count(*) FROM sale"), 0)

    def test_trial(self):
        self.on(trial_plan="small")
        self.on(trial=True)
        self.assertIn("T", self.actions(self.tap(self.ann, "h")))
        self.assertIn("gt:" + short("small"), self.actions(self.tap(self.ann, "T")))
        self.tap(self.ann, "G")
        self.assertIn("⚠️", self.tap(self.ann, "G")[0])
        self.assertEqual(self.one("SELECT count(*) FROM sale"), 1)
        id = self.one("SELECT id FROM sale")
        sid = self.deliver(id)
        self.assertNotIn("T", self.actions(self.tap(self.ann, "h")))
        self.c.execute("UPDATE sale SET created=created-7200")
        self.on(ended=True, ended_percent=30)
        self.round()
        self.assertEqual(self.one("SELECT count(*) FROM notice WHERE id LIKE 'camp/ask/%'"), 1)
        self.c.execute("UPDATE service SET used=capacity WHERE id=?", (sid,))
        self.round()
        self.assertEqual(self.one("SELECT offer FROM member WHERE id=?", self.ann), 30)
        # The trial does not use up the discount; one purchase does.
        self.pay(self.ann, 170_000)
        self.buy(self.ann)
        self.assertEqual(self.balance(self.ann), 100_000)
        self.buy(self.ann)
        self.assertEqual(self.balance(self.ann), 0)
        self.assertIn("امتیاز", self.tap(self.ann, "K:0")[0])
        self.assertIn("ممنون", self.tap(self.ann, "K:5")[0])
        self.assertIn("⚠️", self.tap(self.ann, "K:5")[0])
        self.assertIn("⚠️", self.tap(self.bob, "K:5")[0])

    def test_cashback(self):
        self.on(cashback=True, cashback_percent=10, cashback_min=200_000)
        for value in (100_000, 200_000):
            id = shop.topup(self.c, self.ann, value, "card", "k", "top/" + secrets.token_hex(8))
            self.c.execute("UPDATE sale SET state='approved',paid=? WHERE id=?", (shop.now(), id))
            from stock import allocate
            allocate(self.c, id)
        self.round()
        self.assertEqual(self.balance(self.ann), 320_000)

    def test_autorenew(self):
        self.on(autorenew=True)
        self.pay(self.ann, 250_000)
        self.buy(self.ann)
        sid = self.one("SELECT id FROM service")
        ends = shop.now() + 3600
        self.c.execute("UPDATE service SET ends=?", (ends,))
        self.c.execute("UPDATE sale SET created=created-?", (29 * DAY,))
        self.round()
        self.assertEqual(self.balance(self.ann), 150_000)
        self.assertIn("روشن", self.tap(self.ann, "R:" + short(sid))[0] + str(self.tap(self.ann, "v:" + short(sid))[1]))
        self.round()
        self.assertEqual(self.balance(self.ann), 50_000)
        self.assertEqual(self.one("SELECT count(*) FROM sale WHERE requested=?", sid), 1)
        self.deliver(self.one("SELECT id FROM sale WHERE requested=?", sid))
        self.round()
        self.assertEqual(self.balance(self.ann), 50_000)
        self.assertEqual(self.one("SELECT ends FROM service"), ends + 30 * DAY)
        # Next time the balance is short: one message, no order.
        self.c.execute("UPDATE service SET ends=?", (ends,))
        self.c.execute("UPDATE sale SET created=created-?", (29 * DAY,))
        self.round()
        self.assertEqual(self.one("SELECT count(*) FROM notice WHERE id LIKE 'autofail/%'"), 1)
        self.assertEqual(self.one("SELECT count(*) FROM sale"), 2)
        # A dearer plan is never taken without asking.
        self.pay(self.ann, 900_000)
        self.res("plan", "p", title="پلن p", category="config", days=30, gb=50, price=150_000, type_id="t", rules="r")
        self.round()
        self.assertEqual(self.balance(self.ann), 900_000)

    def test_extras(self):
        self.on(gb_price=1_000, day_price=500)
        self.on(extra=True)
        self.pay(self.ann, 112_000)
        self.buy(self.ann)
        s = dict(self.c.execute("SELECT * FROM service").fetchone())
        ref = short(s["id"])
        self.assertIn("E:" + ref, self.actions(self.tap(self.ann, "v:" + ref)))
        self.assertIn(f"X:{ref}:g10", self.actions(self.tap(self.ann, "E:" + ref)))
        go = next(x for x in self.actions(self.tap(self.ann, f"X:{ref}:g10")) if x.startswith("Y:"))
        self.tap(self.ann, go)
        self.tap(self.ann, go)
        self.assertEqual(self.balance(self.ann), 2_000)
        self.deliver(self.one("SELECT id FROM sale WHERE request_hash='extra'"))
        after = self.c.execute("SELECT * FROM service").fetchone()
        self.assertEqual((after["capacity"], after["ends"] - s["ends"] < 5), (s["capacity"] + 10 * 10**9, True))
        self.assertEqual(shop.bought(self.c, s["id"])["id"], "p")
        self.assertIn("لازم است", self.tap(self.ann, f"X:{ref}:d30")[0])
        self.assertIn("⚠️", self.tap(self.ann, f"Y:{ref}:d30:1:abcd1234")[0])
        self.assertIn("⚠️", self.tap(self.bob, f"Y:{ref}:d30:15000:abcd1234")[0])
        self.assertEqual(self.balance(self.ann), 2_000)

    def test_campaigns(self):
        at = shop.now()
        self.c.execute("UPDATE member SET registered=? WHERE id=?", (at - 10 * DAY, self.ann))
        self.on(nobuy=True, nobuy_percent=25, unpaid=True, after=True)
        self.round()
        self.assertEqual([r["uid"] for r in self.c.execute("SELECT uid FROM notice WHERE id LIKE 'camp/nobuy/%'")], [self.ann])
        self.assertEqual(growth.deal(self.c, self.ann, {"category": "config"}), (25, "offer"))
        self.c.execute("UPDATE member SET offer_until=? WHERE id=?", (at - 1, self.ann))
        self.assertEqual(growth.deal(self.c, self.ann, {"category": "config"}), (0, ""))
        g = growth.load(self.c)
        self.c.execute("UPDATE resource SET body=? WHERE kind='growth'",
                       (g.model_copy(update={"since": {}}).model_dump_json(),))
        self.buy(self.bob, "card", deliver=False)
        self.c.execute("UPDATE sale SET state='expired',created=?", (at - 3600,))
        self.round()
        self.assertEqual(self.one("SELECT count(*) FROM notice WHERE id LIKE 'camp/unpaid/%'"), 1)
        self.pay(self.bob, 100_000)
        id = self.buy(self.bob)
        self.c.execute("UPDATE sale SET paid=? WHERE id=?", (at - 3 * DAY - 60, id))
        self.round()
        self.assertEqual(self.one("SELECT count(*) FROM notice WHERE id LIKE 'camp/after/%'"), 1)

    def test_channel(self):
        with patch.object(growth, "watch", return_value=True):
            adminbot.owner(self.c, self.admin, {"text": "https://t.me/mychannel", "told": "x #channel"}, ORIGIN, [])
        self.on(join=True)

        class Fake:
            state = "left"

            def call(self, method, **fields):
                assert (method, fields["chat_id"]) == ("getChatMember", "@mychannel")
                if self.state == "down":
                    raise a.bots.Unavailable()
                return {"status": self.state}

        fake = Fake()
        growth.joined.clear()
        with patch.object(a.bots, "client", return_value=fake):
            self.assertEqual(growth.outside(self.c, {}, "5"), ["@mychannel"])
            fake.state = "down"
            self.assertEqual(growth.outside(self.c, {}, "5"), [])
            growth.joined.clear()
            fake.state = "member"
            self.assertEqual(growth.outside(self.c, {}, "5"), [])
        self.assertIn("https://t.me/mychannel", self.actions(salesbot.locked(self.c, ["@mychannel"], {"data": "J"})))
        for event, free in (({"data": "k"}, True), ({"data": "b"}, False), ({"photo": "x"}, True), ({"text": "a" * 64}, True),
                            ({"text": "/start"}, False), ({"text": "hi", "told": "… #support"}, True)):
            self.assertEqual(salesbot.open_to_all(event), free, event)

    def test_owner_screens(self):
        see = lambda **event: adminbot.owner(self.c, self.admin, event, ORIGIN, [])
        self.assertEqual(len({short(f) for v in adminbot.GROWTH.values() for f, *_ in v[2]}),
                         len({f for v in adminbot.GROWTH.values() for f, *_ in v[2]}))
        for k in adminbot.GROWTH:
            self.assertIn("E:" + k, self.actions(see(data="lp" if k in adminbot.MORE else "l")))
            self.actions(see(data="E:" + k))
        text, hint = see(data="f:grow:" + short("first_percent"))
        self.assertEqual(hint, "عدد")
        told = text.replace("<code>", "").replace("</code>", "")
        self.assertIn("35%", see(text="۳۵", told=told)[0])
        self.assertIn("⚠️", see(text="95", told=told)[0])
        go = next(x for x in self.actions(see(data="E:first")) if x.startswith("F:first:first"))
        see(data=go)
        self.assertTrue(growth.load(self.c).first)
        self.assertIn("⚠️", see(data=go)[0])
        # What is not ready yet cannot be turned on.
        for k in ("trial", "extra", "join"):
            self.assertIn("⚠️", see(data=f"F:{k}:{k}:{growth.load(self.c).version}")[0])
        self.assertIn("⚠️", see(data=f"F:first:version:{growth.load(self.c).version}") [0] + "⚠️")
        choose = next(x for x in self.actions(see(data="M:trial")) if x.startswith("O:trial:" + short("small")))
        self.assertIn("پلن small", see(data=choose)[0])

    # ---- links, codes, handing over, several at once, own size

    def own(self, uid, credential="vless://one"):
        self.pay(uid, 100_000)
        id = self.buy(uid, deliver=False)
        return shop.deliver(self.c, self.c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone(), credential)

    def code(self, id="OFF", percent=50, limit=5):
        self.c.execute("INSERT INTO resource VALUES('coupon',?,?,1)", (id, json.dumps(dict(id=id, percent=percent, limit=limit))))

    def say(self, uid, text, told):
        return salesbot.member(self.c, uid, {"text": text, "told": told.replace("<code>", "").replace("</code>", "")}, ORIGIN, None)

    def test_link_and_qr(self):
        ref = short(self.own(self.ann, "https://sub.example/a?x=1&y=2\nvless://" + "b" * 400))
        self.assertIn(f"L:{ref}:0", self.actions(self.tap(self.ann, "v:" + ref)))
        text, _ = screen = self.tap(self.ann, f"L:{ref}:0")
        self.assertIn("https://sub.example/a?x=1&amp;y=2", text)
        self.assertIn("copy:https://sub.example/a?x=1&y=2", self.actions(screen))
        # Too long for a copy button.
        self.assertFalse([x for x in self.actions(self.tap(self.ann, f"L:{ref}:1")) if x.startswith("copy:")])
        for data in (f"L:{ref}:2", f"L:{ref}:-1", f"Q:{ref}:9"):
            self.assertIn("⚠️", self.tap(self.ann, data)[0])
        self.assertNotIn("sub.example", self.tap(self.bob, f"L:{ref}:0")[0])
        later, sent = [], []
        self.assertIsNone(salesbot.member(self.c, self.ann, {"data": f"Q:{ref}:0"}, ORIGIN, None, later))
        with patch.object(a.bots, "photo", side_effect=lambda *x: sent.append(x)):
            later[0]()
        self.assertEqual(sent[0][2][:4], b"\x89PNG")
        self.c.execute("UPDATE service SET paused=1")
        self.assertNotIn("sub.example", self.tap(self.ann, f"L:{ref}:0")[0])

    def test_code_typed_in_the_bot(self):
        self.code()
        self.pay(self.ann, 500_000)
        page = f"p:{short('p')}:-"
        self.assertIn(f"+D:{short('p')}:-", self.actions(self.tap(self.ann, page)))
        ask, _ = self.tap(self.ann, f"D:{short('p')}:-")
        self.assertIn("معتبر نیست", self.say(self.ann, "nope", ask)[0])
        text, _ = found = self.say(self.ann, "off", ask)
        self.assertIn("50,000", text)
        go = next(x for x in self.actions(found) if x.startswith("q:"))
        sure = self.tap(self.ann, go)
        self.assertIn("50,000", sure[0])
        self.tap(self.ann, next(x for x in self.actions(sure) if x.startswith("y:")))
        self.assertEqual(self.balance(self.ann), 450_000)
        self.assertEqual(self.one("SELECT coupon FROM sale"), "OFF")
        # A code turned off meanwhile does not quietly charge the full price.
        found = self.say(self.ann, "OFF", ask)
        self.c.execute("UPDATE resource SET enabled=0 WHERE kind='coupon'")
        self.tap(self.ann, "y" + next(x for x in self.actions(found) if x.startswith("q:"))[1:])
        self.assertEqual(self.balance(self.ann), 450_000)

    def test_code_that_makes_it_free_and_guessing(self):
        self.code("GIFT", 100, 1)
        ask, _ = self.tap(self.ann, f"D:{short('p')}:-")
        found = self.say(self.ann, "GIFT", ask)
        self.tap(self.ann, next(x for x in self.actions(found) if x.startswith("y:")))
        self.assertEqual(self.one("SELECT amount FROM sale WHERE state='approved'"), 0)
        self.assertIn("ظرفیت", self.say(self.bob, "GIFT", ask)[0])
        for _ in range(12):
            last = self.say(self.bob, "guess", ask)[0]
        self.assertIn("یک ساعت", last)

    def test_the_better_discount_wins_in_the_bot(self):
        self.code("OFF", 10)
        self.on(first=True, first_percent=30)
        found = self.say(self.ann, "OFF", self.tap(self.ann, f"D:{short('p')}:-")[0])
        self.assertIn("بیشتر", found[0])
        self.assertIn("70,000", found[0])

    def test_give(self):
        sid = self.own(self.ann)
        ref = short(sid)
        self.assertIn("⚠️", self.tap(self.ann, "A:" + ref)[0])
        self.on(transfer=True)
        self.c.execute("UPDATE service SET autorenew=1,label='x'")
        ask, _ = self.tap(self.ann, "A:" + ref)
        self.assertIn("پیدا نشد", self.say(self.ann, "annie", ask)[0])
        go = next(x for x in self.actions(self.say(self.ann, "@Bobby", ask)) if x.startswith("P:"))
        self.assertIn("⚠️", self.tap(self.bob, go)[0])
        # Not while an order for it is open.
        self.buy(self.ann, "card", sid, deliver=False)
        self.assertIn("⚠️", self.tap(self.ann, go)[0])
        self.c.execute("UPDATE sale SET state='expired' WHERE requested IS NOT NULL")
        self.assertIn("✅", self.tap(self.ann, go)[0])
        s = self.c.execute("SELECT * FROM service").fetchone()
        self.assertEqual((s["uid"], s["autorenew"], s["label"]), (self.bob, 0, ""))
        self.assertIn("⚠️", self.tap(self.ann, go)[0])
        self.assertIn("vless://one", self.tap(self.bob, f"L:{ref}:0")[0])
        self.assertIn("⚠️", self.tap(self.ann, f"L:{ref}:0")[0])

    def test_bulk(self):
        ref = short("p")
        self.assertNotIn("B:" + ref, self.actions(self.tap(self.ann, f"p:{ref}:-")))
        self.on(bulk=True, bulk_max=5, bulk_percent=10, first=True)
        self.assertIn("B:" + ref, self.actions(self.tap(self.ann, f"p:{ref}:-")))
        self.assertIn(f"N:{ref}:3", self.actions(self.tap(self.ann, "B:" + ref)))
        self.pay(self.ann, 269_999)
        self.assertIn("e:10000", self.actions(self.tap(self.ann, f"N:{ref}:3")))
        self.pay(self.ann, 300_000)
        go = next(x for x in self.actions(self.tap(self.ann, f"N:{ref}:3")) if x.startswith("O:"))
        self.tap(self.ann, go)
        self.tap(self.ann, go)
        self.assertEqual((self.one("SELECT count(*) FROM sale"), self.balance(self.ann)), (3, 30_000))
        # All or nothing.
        poor = go.rsplit(":", 1)[0] + ":ffffffff"
        self.assertIn("⚠️", self.tap(self.ann, poor)[0])
        self.assertEqual((self.one("SELECT count(*) FROM sale"), self.balance(self.ann)), (3, 30_000))
        self.assertIn("⚠️", self.tap(self.ann, f"N:{ref}:6")[0])

    def custom_on(self):
        self.on(custom_plan="small", custom_gb_price=1_000, custom_day_price=100, custom_gb_max=100, custom_days_max=60)
        self.on(custom=True)

    def test_own_size(self):
        self.assertIn("⚠️", self.tap(self.ann, "S:20:30")[0])
        self.custom_on()
        self.assertIn("S:20:30", self.actions(self.tap(self.ann, "b")))
        self.assertIn("23,000", self.tap(self.ann, "S:20:30")[0])
        self.assertIn("106,000", self.tap(self.ann, "S:900:900")[0])
        self.assertIn("⚠️", self.tap(self.ann, "Z:101:30")[0])
        self.pay(self.ann, 50_000)
        go = next(x for x in self.actions(self.tap(self.ann, "Z:37:45")) if ":w:" in x)
        self.tap(self.ann, go)
        self.tap(self.ann, go)
        self.assertEqual(self.balance(self.ann), 50_000 - 41_500)
        self.deliver(self.one("SELECT id FROM sale"))
        s = self.c.execute("SELECT * FROM service").fetchone()
        self.assertEqual((s["capacity"], round((s["ends"] - shop.now()) / DAY)), (37 * 10**9, 45))
        # Renewed with the plans of its type; there is no "same plan" to renew by itself.
        last, plans = salesbot.renewals(self.c, s)
        self.assertEqual([p["id"] for p in plans], ["p"])
        self.on(autorenew=True)
        self.assertNotIn("R:" + short(s["id"]), self.actions(self.tap(self.ann, "v:" + short(s["id"]))))

    def paid_by_card(self, id):
        shop.record_proof(self.c, self.ann, id, "track" + id, "1234", id.encode())
        return self.one("SELECT review_required FROM sale WHERE id=?", id)

    def test_receipt_of_unchanged_terms(self):
        self.custom_on()
        self.tap(self.ann, next(x for x in self.actions(self.tap(self.ann, "Z:10:10")) if ":c:" in x))
        self.assertEqual(self.paid_by_card(self.one("SELECT id FROM sale")), 0)
        self.tap(self.ann, next(x for x in self.actions(self.tap(self.ann, "Z:10:10")) if ":c:" in x))
        self.on(custom_gb_price=2_000)
        self.assertEqual(self.paid_by_card(self.one("SELECT id FROM sale WHERE state='quoted'")), 1)
        # A plan made on W-UI carries more than the owner wrote; that is no change of terms.
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('w','w','https://w.example','x')")
        self.c.execute("INSERT INTO wui_plan(plan,panel,tunnel) VALUES('p','w',1)")
        self.assertEqual(self.paid_by_card(self.buy(self.ann, "card", deliver=False)), 0)

    def test_worker_buttons(self):
        for body, first in (("🧪 x", "+K:0"), ("🎁 x", "+b"), ("x", "+h")):
            self.assertEqual(self.actions(salesbot.alert(body, None, ORIGIN))[0], first)


class Join(unittest.TestCase):
    def test_signup_with_link(self):
        body = lambda name, **x: dict(username=name, fullName="Test user", password=secrets.token_urlsafe(16), handle="@" + name + "abc", **x)
        client = lambda: TestClient(a.app, base_url=ORIGIN, headers={"origin": ORIGIN, "x-pv": "1"})
        self.assertEqual(client().post("/account/register", json=body("carol")).status_code, 200)
        with a.conn(True) as c:
            carol = c.execute("SELECT id FROM member WHERE username='carol'").fetchone()[0]
            c.execute("UPDATE member SET status='approved' WHERE id=?", (carol,))
        for name, ref in (("david", short(carol)), ("erica", "nothere1")):
            self.assertEqual(client().post("/account/register", json=body(name, ref=ref)).status_code, 200)
        with a.conn() as c:
            got = {r["username"]: r["inviter"] for r in c.execute("SELECT username,inviter FROM member")}
        self.assertEqual((got["david"], got["erica"]), (carol, None))
        self.assertIn("ثبت", client().get("/?ref=" + short(carol)).text)


if __name__ == "__main__":
    unittest.main()
