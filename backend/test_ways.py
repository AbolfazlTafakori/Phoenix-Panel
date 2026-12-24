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
        mine = {"hp", "ht", "hc", "hq", "hx", "xp", "cl", "pc", "cc", "ad", "nx", "ny"}
        parts = [adminbot, *adminbot.parts()]
        buttons = {k for x in parts for k in (*x.ROUTES, *getattr(x, "LATER", {}))} | {"z", "W", "A"}
        areas = set().union(*(a[1] for a in club.AREAS.values()))
        self.assertEqual(buttons - areas - mine - {"h", "J", "E", "F", "FT"}, set())
        self.assertEqual(areas & mine, set())
        self.assertEqual(areas - buttons - {"tf"}, set())
        asks = {k for x in parts for k in x.ASK}
        given = set().union(*(a[2] for a in club.AREAS.values()))
        self.assertEqual(asks - given - {"helper", "post", "grow", "nnew", "nlogin"}, set())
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

    # ---- the servers behind the plans

    def wire(self):
        import nodes

        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test',?)", (shop.cipher().encrypt(b"wuo_a").decode(),))
        self.c.execute("INSERT INTO wui_plan(plan,panel,tunnel,tunnels) VALUES('p','p1',1,'[1, 2]')")
        nodes.saw(self.c, "p1", [{"id": 1, "name": "de"}, {"id": 2, "name": "nl"}, {"id": 3, "name": "fr"}])
        self.c.execute("UPDATE resource SET body=? WHERE kind='settings'", (json.dumps(dict(self.body("settings", "main"), auto=True)),))
        return nodes, lambda t: short(self.one("SELECT id FROM node WHERE tunnel=?", t))

    def shelved(self, uid):
        return {p["id"] for s in salesbot.shelf(self.c, uid) for p in s[2]}

    def test_servers(self):
        nodes, ref = self.wire()
        prepared = lambda **more: shop.prepare_plan(self.c, self.ann, dict(self.body("plan", "p"), id="p"), **more)
        self.assertEqual(prepared()["wui_tunnels"], [1, 2])
        self.desk(f"nt:{ref(1)}:sells:0")
        self.assertEqual((prepared()["wui_tunnel"], prepared()["wui_tunnels"]), (2, [2]))
        self.assertEqual(prepared(manual=True)["wui_tunnels"], [1, 2])  # The owner gives from what they like.
        self.assertIn("p", self.shelved(self.ann))
        self.desk(f"nw:{ref(2)}:agents")
        self.assertNotIn("p", self.shelved(self.ann))
        self.refused(prepared)
        self.c.execute("UPDATE member SET agent=10 WHERE id=?", (self.ann,))
        self.assertIn("p", self.shelved(self.ann))
        self.assertEqual(prepared()["wui_tunnels"], [2])
        self.desk(f"nw:{ref(2)}:buyers")
        self.refused(prepared)
        self.assertEqual(perks.sold_on(self.c, "p1", 10), set())
        self.assertEqual(perks.sold_on(self.c, "p1"), {2})
        # A name of the owner's, and back to the panel's.
        self.desk(text="🇩🇪 آلمان", told=f"#nname_{ref(1)}")
        self.assertEqual(nodes.called(self.c, "p1", 1), "🇩🇪 آلمان")
        self.desk(text="-", told=f"#nname_{ref(1)}")
        self.assertEqual(nodes.called(self.c, "p1", 1), "de")

    def sold_here(self, tunnels=(1,)):
        """A service of ann's that was made on these servers."""
        sid, plan = shop.key(), dict(self.body("plan", "p"), id="p", wui_panel="p1", wui_tunnel=tunnels[0], wui_tunnels=list(tunnels))
        self.c.execute("INSERT INTO service(id,uid,kind,title,credential,ends,capacity,used,bytes_per_gb) VALUES(?,?,'config','x',?,?,?,?,?)",
                       (sid, self.ann, shop.cipher().encrypt(b"vless://x").decode(), shop.now() + 10 * DAY, 50 * 10**9, 20 * 10**9, 10**9))
        self.c.execute("INSERT INTO provider_service VALUES(?,'wui:p1',?)", (sid, str(len(sid)) + str(shop.now())))
        id = growth.record(self.c, self.ann, {"plan": plan, "discount": 0, "base": 0}, 0, shop.key(), "x")
        self.c.execute("UPDATE sale SET state='approved',delivery='delivered',service_id=? WHERE id=?", (sid, id))
        return sid

    def test_server_is_full(self):
        nodes, ref = self.wire()
        sid = self.sold_here()
        self.assertEqual(nodes.holds(self.c), {("p1", 1): 1})
        self.desk(text="1", told=f"#ncap_{ref(1)}")
        self.assertEqual(nodes.open_to(self.c, 0, "p1", [1, 2]), [2])
        self.c.execute("UPDATE service SET place=2 WHERE id=?", (sid,))  # Moved, its place is free again.
        nodes_now = lambda: (self.c.known.clear(), nodes.holds(self.c))[1]
        self.assertEqual(nodes_now(), {("p1", 2): 1})
        self.assertEqual(nodes.open_to(self.c, 0, "p1", [1, 2]), [1, 2])
        self.c.execute("UPDATE service SET ends=? WHERE id=?", (shop.now() - 5, sid))
        self.assertEqual(nodes_now(), {})

    def test_server_without_renewal(self):
        nodes, ref = self.wire()
        sid, row = self.sold_here(), lambda: self.c.execute("SELECT * FROM service WHERE title='x'").fetchone()
        self.on(extra=True, gb_price=1000)
        self.assertTrue(salesbot.renewals(self.c, row())[1])
        self.assertTrue(growth.extras(self.g(), row(), self.c))
        self.desk(f"nt:{ref(1)}:renews:0")
        self.desk(f"nt:{ref(1)}:extends:0")
        self.assertFalse(salesbot.renewals(self.c, row())[1])
        self.assertFalse(growth.extras(self.g(), row(), self.c))
        self.refused(shop.prepare_plan, self.c, self.ann, dict(self.body("plan", "p"), id="p"), sid)
        self.assertTrue(shop.prepare_plan(self.c, self.ann, dict(self.body("plan", "p"), id="p"), sid, manual=True))
        # Closed to new buyers, a server still renews what it has.
        self.desk(f"nt:{ref(1)}:renews:1")
        for t in (1, 2):
            self.desk(f"nt:{ref(t)}:sells:0")
        self.assertNotIn("p", self.shelved(self.ann))
        self.assertTrue(salesbot.renewals(self.c, row())[1])

    def test_renewal_begins_anew(self):
        self.wire()
        sid = self.sold_here()
        plan = lambda: shop.prepare_plan(self.c, self.ann, dict(self.body("plan", "p"), id="p"), sid)
        self.assertNotIn("fresh", plan())
        self.on(stack=False)
        p = plan()
        self.assertTrue(p["fresh"])
        id = growth.record(self.c, self.ann, {"plan": p, "discount": 0, "base": 0}, 0, shop.key(), "x", sid)
        shop.deliver(self.c, self.c.execute("SELECT * FROM sale WHERE id=?", (id,)).fetchone(), "")
        s = self.c.execute("SELECT * FROM service WHERE id=?", (sid,)).fetchone()
        self.assertEqual(s["capacity"], 20 * 10**9 + p["gb"] * 10**9)
        self.assertAlmostEqual(s["ends"], shop.now() + p["days"] * DAY, delta=5)
        # The panel is told the same.
        import wui

        told, w = {}, wui.WUI("https://p.test", "t")
        row = {"id": 5, "quotaBytes": 50 * 10**9, "usedBytes": 20 * 10**9, "expiresAt": "2099-01-01T00:00:00+00:00"}
        w.reconcile = lambda order: {}
        w.request = lambda method, path, json=None, **_: told.update(json) if json else row
        w.renew("o", "5", p)
        self.assertEqual(told["quotaBytes"], (20 + p["gb"]) * 10**9)
        self.assertLess(told["expiresAt"], "2099")
        w.renew("o", "5", {**p, "fresh": False})
        self.assertEqual(told["quotaBytes"], (50 + p["gb"]) * 10**9)
        self.assertGreater(told["expiresAt"], "2099")

    def test_panels(self):
        nodes, ref = self.wire()
        found = [{"id": 7, "name": "tr"}]
        with patch("wui.WUI.tunnels", return_value=found):
            self.assertIn("⚠️", self.desk(text="نو\nhttp://q.test\nwuo_b", told="#nnew")[0])
            self.assertIn("⚠️", self.desk(text="نو\nhttps://q.test\nabc", told="#nnew")[0])
            self.assertIn("وصل شد", self.desk(text="نو\nhttps://q.test\nwuo_b", told="#nnew")[0])
            self.assertIn("قبلاً", self.desk(text="نو\nhttps://q.test\nwuo_b", told="#nnew")[0])
            new = self.one("SELECT id FROM wui_panel WHERE title='نو'")
            self.assertNotIn("wuo_b", self.one("SELECT token FROM wui_panel WHERE id=?", new))
            # Another panel in place of this one would leave its services nowhere.
            sid = self.sold_here()
            with patch("wui.WUI.request", side_effect=ValueError):
                self.assertIn("روی این پنل نیستند", self.desk(text="https://z.test\nwuo_c", told="#nlogin_" + short("p1"))[0])
            with patch("wui.WUI.request", return_value={}):
                self.assertIn("ثبت شد", self.desk(text="https://z.test\nwuo_c", told="#nlogin_" + short("p1"))[0])
        self.assertIn("سرویس مشتری", self.desk("nx:" + short("p1"))[0])
        self.assertIn("سرویس مشتری", self.desk("ny:" + short("p1"))[0])
        self.assertTrue(self.one("SELECT count(*) FROM wui_panel WHERE id='p1'"))
        self.desk("ny:" + short(new))
        self.assertEqual(self.one("SELECT count(*) FROM wui_panel"), 1)
        self.assertEqual(self.one("SELECT count(*) FROM node WHERE panel=?", new), 0)
        # Gone from the panel: kept while a plan needs it, else forgotten.
        nodes.saw(self.c, "p1", [{"id": 1, "name": "de2"}])
        self.assertEqual([(r["tunnel"], r["title"], r["live"]) for r in self.c.execute("SELECT * FROM node ORDER BY tunnel")][:2], [(1, "de2", 1), (2, "nl", 0)])
        self.assertEqual(self.one("SELECT count(*) FROM node WHERE tunnel=3"), 0)

    def test_new_plan(self):
        nodes, ref = self.wire()
        self.desk(text="دستهٔ نو", told="#knew")
        t = next(r["id"] for r in self.c.execute("SELECT id,body FROM resource WHERE kind='type'") if json.loads(r["body"])["title"] == "دستهٔ نو")
        shown = self.desk(text="ماهانه\n250,000\n30 50", told="#pnew_" + short(t))
        id = next(r["id"] for r in self.c.execute("SELECT id,body FROM resource WHERE kind='plan'") if "ماهانه" in r["body"])
        p = self.body("plan", id)
        self.assertEqual((p["price"], p["days"], p["gb"], p["type_id"], p["enabled"]), (250_000, 30, 50, t, False))
        self.assertIn(f"nj:{short(id)}:{ref(3)}:1", self.actions(shown))
        for at in (3, 1):
            self.desk(f"nj:{short(id)}:{ref(at)}:1")
        self.assertEqual(nodes.tunnels_of(self.c.execute("SELECT * FROM wui_plan WHERE plan=?", (id,)).fetchone()), [1, 3])
        self.desk(f"nj:{short(id)}:{ref(3)}:0")
        self.desk(f"nj:{short(id)}:{ref(1)}:0")
        self.assertEqual(self.one("SELECT count(*) FROM wui_plan WHERE plan=?", id), 0)
        # A section goes only when nothing in it is for sale or was ever sold; its idle plans go with it.
        self.desk(f"T:{short(id)}:{self.body('plan', id)['version']}")
        self.assertIn("1 پلن", self.desk("kd:" + short(t))[0])
        self.desk(f"ky:{short(t)}:{self.body('type', t)['version']}")
        self.assertTrue(self.one("SELECT count(*) FROM resource WHERE kind='type' AND id=?", t))
        self.desk(f"T:{short(id)}:{self.body('plan', id)['version']}")
        self.assertIn("4 پلن خاموش", self.desk("kd:" + short(t))[0])
        self.desk(f"ky:{short(t)}:{self.body('type', t)['version']}")
        self.assertFalse(self.one("SELECT count(*) FROM resource WHERE kind='type' AND id=?", t))
        self.assertNotIn(t, [p.get("type_id") for p in adminbot.plan_rows(self.c)])

    def test_dollar_price(self):
        self.on(dollar=True, dollar_price=80_000)
        self.desk(text="2.5", told="#pusd_" + short("p"))
        p = self.body("plan", "p")
        self.assertEqual(p["usd"], 250)
        self.assertEqual(perks.dollars(self.c, self.g(), p["price"], p), "2.50 دلار")
        self.assertEqual(perks.dollars(self.c, self.g(), p["price"] // 2, p), "1.25 دلار")
        self.assertIn("⚠️", self.desk(text="دو", told="#pusd_" + short("p"))[0])

    def test_site_says_the_same(self):
        """What the bot hides or explains, the site does too."""
        nodes, ref = self.wire()
        self.sold_here()
        for r in list(self.c.execute("SELECT * FROM resource")):  # As the shop itself writes them.
            body = dict(json.loads(r["body"]), kind=r["kind"], id=r["id"], enabled=bool(r["enabled"]))
            self.c.execute("UPDATE resource SET body=? WHERE kind=? AND id=?", (json.dumps(body), r["kind"], r["id"]))

        def seen(uid):
            u = self.c.execute("SELECT * FROM member WHERE id=?", (uid,)).fetchone()
            with patch("shop.conn") as door, patch("shop.current", return_value=u):
                door.return_value.__enter__.return_value = self.c
                return shop.data(None)

        plan = lambda d: next(p for p in d["products"] if p.get("kind") == "plan" and p["id"] == "p")
        d = seen(self.ann)
        self.assertNotIn("closed", plan(d))
        self.assertIn("p", next(s for s in d["services"] if s["title"] == "x")["renewals"])
        self.assertFalse(d["policy"]["afresh"])
        self.on(stack=False)
        for t in (1, 2):
            self.desk(f"nt:{ref(t)}:sells:0")
        d = seen(self.ann)
        self.assertTrue(plan(d)["closed"] and d["policy"]["afresh"])
        self.assertIn("p", next(s for s in d["services"] if s["title"] == "x")["renewals"])
        self.desk(f"nt:{ref(1)}:renews:0")
        self.assertEqual(next(s for s in seen(self.ann)["services"] if s["title"] == "x")["renewals"], [])
        # The owner's data is as before, and the logo is not among the products.
        self.c.execute("INSERT INTO resource VALUES('logo','main','{}',1)")
        d = seen(self.admin)
        self.assertNotIn("closed", plan(d))
        self.assertNotIn("logo", {p.get("kind") for p in d["products"]})

    def test_site_logo(self):
        import access
        from fastapi.testclient import TestClient

        web, png = TestClient(access.app, base_url=ORIGIN), b"\x89PNG\r\n\x1a\n" + b"x" * 20
        with patch("access.conn") as door, patch("bots.client") as client, patch("bots.get"):
            door.return_value.__enter__.return_value = self.c
            first = web.get("/design/brand.webp")
            client.return_value.download.return_value = png
            ev = lambda **e: adminbot.owner(self.c, self.admin, dict({"told": "#weblogo", "text": "", "said": "", "id": 9}, **e), ORIGIN, [])
            self.assertIn("عوض شد", ev(photo="f")[0])
            r = web.get("/design/brand.webp")
            self.assertEqual(r.status_code, 200, (r.text[:200], first.status_code))
            self.assertEqual((r.content, r.headers["content-type"]), (png, "image/png"))
            self.assertIn("filter:none", web.get("/design/patch.css").text)
            client.return_value.download.return_value = b"<svg onload=1>"
            self.assertIn("⚠️", ev(photo="f")[0])
            ev(text="-", said="-")
            self.assertEqual(web.get("/design/brand.webp").content, first.content)
            self.assertNotIn(".orbit img{filter:none!important}", web.get("/design/patch.css").text)

    def test_whom(self):
        self.c.execute("UPDATE member SET peer='778899',bot='77' WHERE id=?", (self.ann,))
        text, rows = self.desk(text="778899", told="#whom")
        self.assertIn("#say_" + short(self.ann), str((text, rows)))
        self.assertIn("پیدا نشد", self.desk(text="هیچ‌کس", told="#whom")[0])

    def test_tester(self):
        self.on(trial_plan="p", trial=True)
        self.c.execute("UPDATE member SET trial=5 WHERE id=?", (self.ann,))
        self.assertFalse(growth.may_try(self.c, self.g(), self.ann))
        self.desk("un:" + short(self.ann))
        self.assertTrue(growth.may_try(self.c, self.g(), self.ann))

    def test_first_within_days(self):
        self.on(first=True, first_percent=20, first_days=3)
        plan = dict(self.body("plan", "p"), id="p")
        self.c.execute("UPDATE member SET registered=? WHERE id=?", (shop.now() - DAY, self.ann))
        self.assertEqual(growth.deal(self.c, self.ann, plan), (20, "first"))
        self.c.execute("UPDATE member SET registered=? WHERE id=?", (shop.now() - 4 * DAY, self.ann))
        self.assertEqual(growth.deal(self.c, self.ann, plan), (0, ""))

    def test_devices(self):
        ref = short("linux")
        before = len(self.tap(self.ann, "z")[1])
        self.desk(text="WireGuard\nhttps://www.wireguard.com/install/", told="#napp_" + ref)
        self.assertEqual(len(self.tap(self.ann, "z")[1]), before + 1)
        self.assertIn("⚠️", self.desk(text="x\njavascript:1", told="#napp_" + ref)[0])
        self.desk(text="آموزش من\nقدم", told="#lesson")
        self.assertIn("dv", self.actions(self.tap(self.ann, "z")))
        self.assertIn("https://www.wireguard.com/install/", self.actions(self.tap(self.ann, "dv")))
        self.desk(f"nz:{ref}:{short('https://www.wireguard.com/install/')}")
        self.assertEqual(care.apps(self.g(), "linux"), [])

    def test_outside_app(self):
        rows = lambda x: salesbot.outside_app(("t", [[("a", x)]]))[1][0][0][1]
        self.assertEqual(rows("app:https://s.test/app?page=orders"), "https://s.test/#orders")
        self.assertEqual(rows("app:https://s.test/app?selection=ab"), "https://s.test/?selection=ab")
        self.assertEqual(rows("app:https://s.test/app"), "https://s.test")
        self.assertEqual(rows("copy:x"), "copy:x")

    def test_tops_apart(self):
        self.pay(self.ann, 10**7)
        self.buy(self.ann)
        ids = lambda what: [r[0] for r in club.tops(self.c, what)]
        self.assertEqual((ids("cust"), ids("deal")), ([self.ann], []))
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.ann,))
        self.assertEqual((ids("cust"), ids("deal")), ([], [self.ann]))

    def test_qr_background(self):
        import io
        from PIL import Image

        pic = io.BytesIO()
        Image.new("RGB", (900, 900), "blue").save(pic, "PNG")
        salesbot.LOGOS.clear()
        with patch("bots.client") as client:
            client.return_value.download.return_value = pic.getvalue()
            out = Image.open(io.BytesIO(salesbot.picture({}, "https://p.test/sub/abc", "", "back-1")))
        self.assertEqual((out.size, out.getpixel((5, 5)), out.getpixel((200, 200))), ((900, 900), (0, 0, 255), (255, 255, 255)))

    def test_online(self):
        import nodebot

        client = Mock()
        client.request.side_effect = lambda *_, params, **k: {"total": 201, "items": [{"onlineNow": 1}, {"onlineNow": 0}] if params["page"] == 1 else [{"onlineNow": 2}]}
        self.assertEqual(nodebot.online(client), 2)
        client.request.side_effect = lambda *_, **k: {"total": 10**6, "items": []}
        self.assertIsNone(nodebot.online(client))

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
