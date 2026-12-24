"""What each helper may do, a page for each card and coin, the cards and the end of a plan, trials
to choose from, the dice, and the switches of what customers may do themselves."""
import json
from unittest.mock import Mock, patch
import test_club as base
import care
import carebot
import naming
import waybot
import worker
from test_club import DAY, ORIGIN, OWNER, adminbot, bots, club, clubbot, deskbot, growth, partner, perks, salesbot, shop, short, unittest

HELPER = "55555"


class Ways(base.Care):
    def g(self):
        return growth.load(self.c)

    def refused(self, call, *args, **more):
        with self.assertRaises(shop.HTTPException):
            call(*args, **more)

    def body(self, kind, id):
        return json.loads(self.one("SELECT body FROM resource WHERE kind=? AND id=?", kind, id))

    def setUp(self):
        super().setUp()
        self.c.execute("DELETE FROM resource WHERE kind='card'")

    def buy_with(self, card):
        return shop.place(self.c, self.ann, shop.Quote(plan="p", method="card", destination=card, rules="r", idem="test/" + shop.key()))["id"]

    def card(self, id, **more):
        self.res("card", id, title=id, destination="6037991234567893", **more)

    # ---- helpers

    def test_every_button_has_an_owner(self):
        """A new button is either in an area a helper may get or on this list, never forgotten."""
        mine = {"hp", "ht", "hc", "hq", "hx", "xp", "cl", "pc", "cc"}
        parts = [adminbot, *adminbot.parts()]
        buttons = {k for x in parts for k in (*x.ROUTES, *getattr(x, "LATER", {}))} | {"z", "W", "A"}
        areas = set().union(*(a[1] for a in club.AREAS.values()))
        self.assertEqual(buttons - areas - mine - {"h", "J", "E", "F", "FT"}, set())
        self.assertEqual(areas & mine, set())
        self.assertEqual(areas - buttons - {"tf"}, set())
        asks = {k for x in parts for k in x.ASK}
        given = set().union(*(a[2] for a in club.AREAS.values()))
        self.assertEqual(asks - given - {"helper", "post", "grow"}, set())
        self.assertEqual(given - asks, set())
        self.assertLessEqual(set(club.ABOUT), set(adminbot.GROWTH))

    def test_powers(self):
        self.on(helpers={HELPER: "علی"})
        refused = lambda data: "فقط برای مدیر" in self.desk(data, to=HELPER)[0]
        self.assertTrue(refused("p"))
        self.assertFalse(refused("u:0"))
        turn = lambda area: self.desk(f"hc:{HELPER}:{area}:{self.g().version}")
        turn("plan")
        self.assertFalse(refused("p"))
        self.assertFalse(refused("E:trial"))
        self.assertTrue(refused("E:stars"))
        self.assertTrue(refused("f:grow:" + short("star_price")))
        self.assertIn("p", self.actions(self.desk("h", to=HELPER)))
        turn("user")
        self.assertTrue(refused("u:0"))
        self.assertIn("فقط برای مدیر", self.desk(text="annie", to=HELPER)[0])
        for data in ("hp", f"ht:{HELPER}", f"hc:{HELPER}:ways:{self.g().version}", "xp:u", "f:helper", "cl"):
            self.assertTrue(refused(data), data)
        # An old page changes nothing, and neither does an area that is not one.
        for bad in (f"hc:{HELPER}:ways:0", f"hc:{HELPER}:nope:{self.g().version}", f"hc:1:ways:{self.g().version}"):
            self.assertIn("⚠️", self.desk(bad)[0])
        # Blocking is not letting in.
        self.assertTrue(refused(f"J:{short(self.ann)}:rejected:approved"))
        turn("ban")
        self.assertFalse(refused(f"J:{short(self.ann)}:rejected:approved"))
        # Gone and back, they begin again.
        self.desk("hx:" + HELPER)
        self.assertEqual((self.g().helpers, self.g().powers), ({}, {}))

    def test_news_follows_the_areas(self):
        self.on(helpers={HELPER: "علی"}, powers={HELPER: ["tick"]})
        shop.tell_owner(self.c, "receipt", ("a", "i", "1"))
        self.assertEqual([j for j in self.own_jobs() if j.get("to") == HELPER], [])

    def test_all_areas(self):
        """With everything open, a helper still meets no page that breaks and nothing of the owner's own."""
        self.on(helpers={HELPER: "علی"}, powers={HELPER: list(club.AREAS)})
        screen = self.desk("h", to=HELPER)
        for data in {a.lstrip("+") for a in self.actions(screen)}:
            shown = self.desk(data, to=HELPER)
            self.assertNotIn("فقط برای مدیر", shown[0], data)
            self.assertFalse([b for r in shown[1] if isinstance(shown[1], list) for b in r if b[1].startswith("app:")], data)

    # ---- the ways to pay

    def test_a_card_of_its_own(self):
        self.card("one", position=1)
        self.card("two", position=2)
        labels = lambda **more: [r[0][0] for r in salesbot.methods(self.c, "{}", self.ann, **more)]
        self.assertEqual([x.rsplit(" ", 1)[1] for x in labels()], ["one", "two"])
        self.desk(f"wu:{short('two')}:{self.body('card', 'two').get('version', 0)}")
        self.assertEqual([x.rsplit(" ", 1)[1] for x in labels()], ["two", "one"])
        turn = lambda what: self.desk(f"wt:{short('one')}:{what}:{self.body('card', 'one')['version']}")
        turn("buy")
        self.assertEqual((len(labels()), len(labels(fill=True))), (1, 2))
        self.refused(self.buy_with, "one")
        turn("buy")
        # A plan that is paid to one card is not paid to another, by the bot or the site.
        self.desk(f"pt:{short('p')}:{short('one')}:{self.body('plan', 'p').get('version', 0)}")
        plan = dict(self.body("plan", "p"), id="p")
        self.assertEqual(plan["cards"], ["one"])
        self.assertEqual(len(labels(plan=plan)), 1)
        self.refused(self.buy_with, "two")
        sale = self.buy_with("one")
        # Neither the only card of a plan nor one somebody is paying to goes away.
        drop = lambda id: self.desk(f"wy:{short(id)}:{self.body('card', id)['version']}")[0]
        self.assertIn("باز است", drop("one"))
        self.c.execute("UPDATE sale SET state='expired' WHERE id=?", (sale,))
        self.assertIn("تنها کارت", drop("one"))
        self.assertNotIn("⚠️", drop("two"))
        self.assertIsNone(self.c.execute("SELECT 1 FROM resource WHERE id='two'").fetchone())

    def test_the_site_keeps_what_it_does_not_know(self):
        self.card("one", buy=False, cashback=5)
        d = shop.Resource(kind="card", id="one", title="نو", destination="6037991234567893")
        kept = shop.kept(self.c, d)
        self.assertEqual((kept.title, kept.buy, kept.cashback), ("نو", False, 5))

    def test_cashback_of_a_way(self):
        self.card("one")
        self.desk(text="10 50000", told="#wcash_" + short("one"))
        self.assertEqual((self.body("card", "one")["cashback"], self.body("card", "one")["cashback_min"]), (10, 50_000))
        for amount, balance in ((40_000, 40_000), (100_000, 150_000)):
            id = shop.topup(self.c, self.ann, amount, "card", "one", "t/%d" % amount)
            self.settle(id)
            for _ in range(2):  # Once, however often the clock comes round.
                growth.rewards(self.c, self.g())
            self.assertEqual(self.balance(self.ann), balance)

    def settle(self, id):
        r = self.c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone()
        self.c.execute("UPDATE sale SET state='approved',paid=?,delivery='delivered' WHERE id=?", (shop.now(), id))
        shop.wallet(self.c, r["uid"], json.loads(r["snapshot"])["base"], "topup/" + id, None, "x")

    def test_order_of_ways(self):
        self.card("one")
        self.on(stars=True, star_price=1000)
        labels = lambda: [r[0][0] for r in salesbot.methods(self.c, "{}", self.ann)]
        self.assertIn("کارت", labels()[0])
        self.desk(f"wm:stars:{self.g().version}")
        self.assertIn("استارز", labels()[0])
        self.assertEqual(salesbot.methods(self.c, "{}", self.ann)[0][0][2], salesbot.BUY)
        self.on(star_buy=False)
        self.assertEqual(len(labels()), 1)

    # ---- plans

    def test_end_of_a_plan(self):
        drop = lambda id: self.desk(f"py:{short(id)}:{self.body('plan', id).get('version', 0)}")[0]
        self.on(trial=True, trial_plan="small")
        self.assertIn("⚠️", drop("small"))
        self.pay(self.ann, 300_000)
        self.buy(self.ann)
        waiting = self.buy(self.ann, deliver=False)
        self.assertIn("⚠️", drop("p"))
        shop.deliver(self.c, self.c.execute("SELECT * FROM sale WHERE id=?", (waiting,)).fetchone(), "vless://x")
        self.assertIn("Test annie", str(self.desk(f"ps:{short('p')}:0")[1]))
        self.assertNotIn("⚠️", drop("p"))
        # What was sold stays, and opens.
        sid = self.one("SELECT id FROM service LIMIT 1")
        self.assertNotIn("⚠️", self.tap(self.ann, "v:" + short(sid))[0])
        self.assertNotIn("⚠️", self.desk("v:" + short(sid))[0])

    def test_trials_to_choose_from(self):
        self.on(trial=True, trial_plan="small", trial_max=1)
        self.desk(f"tn:{short('p')}:{self.g().version}")
        self.assertEqual(self.g().trial_more, ["p"])
        picks = lambda: [a for a in self.actions(self.tap(self.ann, "T")) if a.startswith("gt:")]
        self.assertEqual(len(picks()), 2)
        self.assertNotIn("⚠️", self.tap(self.ann, "gt:" + short("p"))[0])
        self.assertEqual(json.loads(self.one("SELECT snapshot FROM sale"))["plan"]["id"], "p")
        self.assertIn("⚠️", self.tap(self.ann, "gt:" + short("small"))[0])
        self.on(trial_each=True)
        self.assertIn("⚠️", self.tap(self.ann, "gt:" + short("p"))[0])
        self.assertNotIn("⚠️", self.tap(self.ann, "gt:" + short("small"))[0])
        self.assertIn("⚠️", self.tap(self.ann, "gt:" + short("small"))[0])

    def test_trial_warning(self):
        self.on(trial=True, trial_plan="small", trial_hours=5)
        self.tap(self.ann, "gt:" + short("small"))
        sale = self.c.execute("SELECT * FROM sale").fetchone()
        sid = shop.deliver(self.c, sale, "vless://x") if sale["delivery"] != "delivered" else sale["service_id"]
        told = lambda: self.notices(self.ann).count("اکانت تست رو به پایان")
        for hours, count in ((20, 0), (4, 1), (3, 1)):
            self.c.execute("UPDATE service SET ends=? WHERE id=?", (shop.now() + hours * 3600, sid))
            self.scan()
            self.assertEqual(told(), count, hours)

    def scan(self):
        with patch("worker.conn", self.same_conn()):
            worker.scan()

    def same_conn(self):
        from contextlib import contextmanager

        @contextmanager
        def one(*_):
            yield self.c
        return one

    def test_endless_size(self):
        self.on(custom=True, custom_plan="p", custom_gb_price=1000, custom_day_price=100)
        self.refused(base.selling.custom, self.c, 0, 30)
        self.on(custom_endless=5000)
        plan = base.selling.custom(self.c, 0, 30)
        self.assertEqual((plan["price"], plan["unlimited_traffic"]), (150_000, True))
        screen = self.tap(self.ann, "S:10:30")
        self.assertIn("S:0:30", self.actions(screen))
        endless = self.tap(self.ann, "S:0:30")
        self.assertIn("نامحدود", endless[0])
        self.assertIn("150,000", endless[0])

    # ---- what customers may do themselves

    def test_top_up_limits(self):
        self.card("one")
        self.on(fill_min=50_000, fill_max=300_000)
        self.refused(shop.topup, self.c, self.ann, 20_000, "card", "one", "a")
        self.refused(shop.topup, self.c, self.ann, 400_000, "card", "one", "b")
        shop.topup(self.c, self.ann, 60_000, "card", "one", "c")
        self.assertNotIn("⚠️", self.tap(self.ann, "w")[0])
        self.on(fill=False)
        self.refused(shop.topup, self.c, self.ann, 60_000, "card", "one", "d")
        self.assertIn("بسته", self.tap(self.ann, "w")[0])

    def test_no_renewal_no_rename(self):
        self.pay(self.ann, 500_000)
        self.buy(self.ann)
        sid = self.one("SELECT id FROM service")
        page = self.actions(self.tap(self.ann, "v:" + short(sid)))
        self.assertIn("+rn:" + short(sid), page)
        self.on(renewal=False, rename=False)
        page = self.actions(self.tap(self.ann, "v:" + short(sid)))
        self.assertNotIn("+rn:" + short(sid), page)
        self.assertIn("⚠️", self.tap(self.ann, "rn:" + short(sid))[0])
        self.refused(self.buy, self.ann, service=sid)
        self.on(renewal=True)
        self.buy(self.ann, service=sid)

    def test_giving_up_a_config(self):
        self.pay(self.ann, 500_000)
        self.buy(self.ann)
        sid = self.one("SELECT id FROM service")
        self.assertIn("⚠️", self.tap(self.ann, "hi:" + short(sid))[0])
        self.on(discard=True)
        self.assertIn("⚠️", self.tap(self.ann, "hi:" + short(sid))[0])  # Not on a panel, so nothing could cut it.
        self.c.execute("INSERT INTO provider_service VALUES(?,'wui:p1','7')", (sid,))
        ask = self.tap(self.ann, "hi:" + short(sid))
        self.assertIn("پول باقی‌مانده", ask[0])
        self.assertIn("⚠️", self.tap(self.bob, "hi:" + short(sid))[0])
        self.tap(self.ann, next(a for a in self.actions(ask) if a.startswith("hy:")))
        self.assertEqual(self.one("SELECT archived FROM service"), 1)
        job = json.loads(self.one("SELECT body FROM jobs WHERE kind='power'"))
        self.assertEqual((job["id"], job["drop"], job["gone"]), (sid, True, True))

    def test_left(self):
        self.res("plan", "few", title="کم", category="config", days=30, gb=10, price=1000, type_id="t", rules="r", cap=5)
        page = lambda: self.tap(self.ann, f"p:{short('few')}:-")[0]
        self.assertNotIn("مانده برای فروش", page())
        self.on(left=True)
        self.assertIn("مانده برای فروش: <b>5", page())

    def test_the_link_comes_with_the_news(self):
        self.pay(self.ann, 500_000)
        self.c.execute("UPDATE member SET peer='5',bot='77',linkedAt=1,alerts=1 WHERE id=?", (self.ann,))
        self.on(hand=True)
        id = self.buy(self.ann, deliver=False)
        r = self.c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone()
        sid = shop.deliver(self.c, r, "vless://secret-link")
        shop.is_ready(self.c, r, sid)
        job = json.loads(self.one("SELECT body FROM jobs WHERE kind='alert' AND body LIKE '%\"hand\"%'"))
        self.assertEqual(job["hand"], sid)
        self.assertNotIn("secret-link", json.dumps(job) + self.notices(self.ann))  # It is written down nowhere.
        config = {"id": "77", "owner_id": OWNER, "username": "x"}
        with patch("database.conn", self.same_conn()), patch("bots.deliver") as sent, patch("bots.photo") as photo:
            perks.hand(config, dict(job, peer="5", uid=self.ann))
            self.assertIn("vless://secret-link", sent.call_args.args[2][0])
            self.assertEqual(photo.call_count, 1)
            perks.hand(config, dict(job, peer="6", uid=self.bob))  # Not hers, so nothing is sent.
            self.assertEqual(sent.call_count, 1)

    def test_dice(self):
        self.on(wheel=True, wheel_buyers=False, wheel_dice=True)
        self.desk(text="0\n0\n5000\n10000\n15000\n۲۰٬۰۰۰", told="#faces")
        self.assertEqual(self.g().wheel_faces, [0, 0, 5000, 10000, 15000, 20000])
        self.assertIn("wd", self.actions(self.tap(self.ann, "wh")))
        self.assertIn("⚠️", self.tap(self.ann, "ws")[0])
        self.c.execute("UPDATE member SET peer='5' WHERE id=?", (self.ann,))

        def throw(result):
            later = []
            with patch("database.conn", self.same_conn()), patch("carebot.conn", self.same_conn(), create=True), patch("time.sleep"), patch("bots.deliver") as sent, \
                    patch("bots.get", return_value={"id": "77", "owner_id": OWNER}), patch("bots.client") as client:
                client.return_value.call.side_effect = result
                shown = salesbot.member(self.c, self.ann, {"data": "wd", "told": ""}, ORIGIN, None, later)
                for job in later:
                    job()
            return shown, sent
        throw(bots.Refused("no"))
        self.assertEqual((self.balance(self.ann), self.one("SELECT spun FROM member WHERE id=?", self.ann) or 0), (0, 0))  # The turn is still theirs.
        _, sent = throw([{"dice": {"value": 6}}])
        self.assertEqual(self.balance(self.ann), 20_000)
        self.assertIn("20,000", str(sent.call_args))
        shown, _ = throw([{"dice": {"value": 6}}])
        self.assertIn("⚠️", shown[0])
        self.assertEqual(self.balance(self.ann), 20_000)

    # ---- news for the owner

    def test_ended(self):
        self.on(over=True)
        self.pay(self.ann, 500_000)
        for _ in range(2):
            self.buy(self.ann)
        self.c.execute("UPDATE service SET ends=?", (shop.now() - 1,))
        g = self.g()
        g.since["over"] = shop.now() - 100
        for _ in range(2):
            perks.ended(self.c, g)
        news = [j["body"] for j in self.own_jobs() if j["body"].startswith("⌛")]
        self.assertEqual(len(news), 1)
        self.assertIn("2 سرویس", news[0])

    def test_suffix(self):
        self.assertEqual(naming.account_name("", "abc", "annie", "pv-abc", "ali", "vip"), "ali-" + naming.account_name("", "abc", "annie", "pv-abc") + "-vip")
        long = naming.account_name("", "abc", "annie", "x" * 80, "ali", "vip")
        self.assertTrue(len(long) <= 60 and long.endswith("-vip"))
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.ann,))
        self.say(self.ann, "vip", self.tap(self.ann, "az")[0])
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        self.c.execute("INSERT INTO wui_plan(plan,panel,tunnel) VALUES('p','p1',1)")
        plan = shop.prepare_plan(self.c, self.ann, dict(self.body("plan", "p"), id="p"))
        self.assertEqual((plan.get("suffix"), plan.get("prefix")), ("vip", None))


for name in [n for n in dir(base.Care) if n.startswith("test_")]:
    if name not in vars(Ways):
        setattr(Ways, name, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Ways)


if __name__ == "__main__":
    unittest.main()
