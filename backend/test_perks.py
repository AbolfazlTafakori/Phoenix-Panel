"""Credit, limits, section discounts, phone numbers, presents, paying the rest, other servers,
packs, ready-made configs and answers, and the bot's words in a file."""
import json
from unittest.mock import Mock, patch
import test_club as base
from test_club import DAY, ORIGIN, OWNER, bossbot, growth, partner, perkbot, perks, salesbot, shop, short, unittest


class Perks(base.Care):
    def ledger(self, uid):
        return self.one("SELECT coalesce(sum(delta),0) FROM ledger WHERE uid=?", uid)

    def member_row(self, uid):
        return self.c.execute("SELECT * FROM member WHERE id=?", (uid,)).fetchone()

    def fund(self, uid, amount):
        """Money that goes through the ledger, unlike pay()."""
        shop.wallet(self.c, uid, amount, "test/" + shop.key(), None, "x")

    # ---- credit

    def test_credit(self):
        buy = lambda: self.buy(self.ann)
        with self.assertRaises(shop.HTTPException):
            buy()
        self.c.execute("UPDATE member SET line=250000 WHERE id=?", (self.ann,))
        with self.assertRaises(shop.HTTPException):  # Written, but the switch is off.
            buy()
        self.on(lend=True)
        self.fund(self.ann, 30_000)
        buy()
        m = self.member_row(self.ann)
        self.assertEqual((m["balance"], m["debt"]), (0, 70_000))
        buy()
        with self.assertRaises(shop.HTTPException):  # 80,000 are left of the line.
            buy()
        m = self.member_row(self.ann)
        self.assertEqual((m["balance"], m["debt"]), (0, 170_000))
        self.assertEqual(self.ledger(self.ann), m["balance"])
        # What comes in pays it back, in parts too, and the ledger still adds up.
        self.fund(self.ann, 50_000)
        partner.repay(self.c, self.ann)
        self.assertEqual(self.member_row(self.ann)["debt"], 120_000)
        self.fund(self.ann, 150_000)
        partner.repay(self.c, self.ann)
        m = self.member_row(self.ann)
        self.assertEqual((m["balance"], m["debt"], m["owes"]), (30_000, 0, 0))
        self.assertEqual(self.ledger(self.ann), 30_000)

    def test_the_credit_page_says_so(self):
        self.on(lend=True)
        self.c.execute("UPDATE member SET line=250000,agent=10 WHERE id=?", (self.ann,))
        text, rows = self.tap(self.ann, f"p:{short('p')}:-")
        self.assertIn("خرید اعتباری", str(rows))
        sure = self.tap(self.ann, next(b[1] for r in rows for b in r if b[1].startswith("q:")))
        self.assertIn("به بدهی شما اضافه می‌شود: <b>90,000", sure[0])
        self.tap(self.ann, next(a for a in self.actions(sure) if a.startswith("y:")))
        self.assertEqual(self.member_row(self.ann)["debt"], 90_000)
        self.assertIn("بدهی: <b>90,000", self.tap(self.ann, "ag")[0])

    def test_late_debt(self):
        self.on(lend=True, lend_days=7, lend_warn=24, lend_stop=True)
        self.c.execute("UPDATE member SET line=250000 WHERE id=?", (self.ann,))
        self.buy(self.ann)
        self.c.execute("DELETE FROM jobs")
        self.round()
        self.assertNotIn("یادآوری بدهی", self.notices(self.ann))
        self.c.execute("UPDATE member SET owes=? WHERE id=?", (shop.now() - 6 * DAY - 3600, self.ann))
        self.round()
        self.assertEqual(self.notices(self.ann).count("یادآوری بدهی"), 1)
        self.c.execute("UPDATE member SET owes=? WHERE id=?", (shop.now() - 8 * DAY, self.ann))
        self.round()
        self.assertEqual(self.notices(self.ann).count("مهلت پرداخت بدهی گذشت"), 1)
        self.assertEqual(self.jobs("power")[0]["on"], False)
        self.assertEqual(partner.able(self.c, self.ann), 0)
        # Paid: what the debt stopped starts again, and nothing else does.
        first = self.one("SELECT id FROM service")
        self.c.execute("UPDATE service SET paused=1,halted=2")
        self.c.execute("DELETE FROM jobs WHERE kind='power'")
        self.fund(self.ann, 100_000)
        partner.repay(self.c, self.ann)
        self.assertEqual([(j["id"], j["on"]) for j in self.jobs("power")], [(first, True)])

    def test_reseller_share(self):
        self.on(lend=True, lend_share=50)
        self.fund(self.ann, 200_000)
        self.buy(self.ann)
        self.assertEqual(partner.able(self.c, self.ann), 100_000)
        self.c.execute("UPDATE member SET agent=1 WHERE id=?", (self.ann,))
        self.assertEqual(partner.able(self.c, self.ann), 150_000)

    # ---- limits

    def test_daily_limit(self):
        self.pay(self.ann, 900_000)
        self.desk(text="2", told="#daymax_" + short(self.ann))
        self.buy(self.ann)
        s = self.one("SELECT id FROM service")
        self.buy(self.ann)
        self.buy(self.ann, service=s)  # A renewal does not count.
        with self.assertRaises(shop.HTTPException):
            self.buy(self.ann)

    def test_card(self):
        self.desk("uc:" + short(self.ann))
        with self.assertRaises(shop.HTTPException):
            self.buy(self.ann, "card", deliver=False)
        self.assertNotIn("💳 کارت", str(self.tap(self.ann, f"p:{short('p')}:-")[1]))
        self.desk("uc:" + short(self.ann))
        self.on(card_buyers=True)
        self.assertTrue(partner.no_card(self.c, self.ann))
        self.pay(self.ann, 100_000)
        self.c.execute("UPDATE sale SET method='gateway' WHERE id=?", (self.buy(self.ann),))
        self.assertEqual(partner.no_card(self.c, self.ann), "")

    def test_card_amounts(self):
        self.res("settings", "main", title="s", auto=True, unique_price=True)
        self.on(card_from=5000, card_to=5049)
        seen = set()
        for _ in range(50):
            seen.add(self.one("SELECT amount FROM sale WHERE id=?", self.buy(self.ann, "card", deliver=False)))
        self.assertEqual(seen, set(range(105_000, 105_050)))
        with self.assertRaises(shop.HTTPException):
            self.buy(self.ann, "card", deliver=False)
        with self.assertRaises(shop.HTTPException):
            self.on(card_from=5000, card_to=5010)

    def test_power(self):
        s = self.one_service()
        with patch("shop.change") as change, patch("database.conn") as again:
            again.return_value.__enter__.return_value = self.c
            self.desk("uq:" + short(self.ann) + ":abcdef01")
            job = self.c.execute("SELECT * FROM jobs WHERE kind='power'").fetchone()
            self.assertEqual(partner.carry(job), "done")
            self.assertTrue(change.call_args.args[1].paused)
            self.c.execute("UPDATE service SET paused=1 WHERE id=?", (s,))
            self.assertEqual(partner.carry(job), "cancelled")
            # The customer cannot undo what the owner did.
            self.on(halt=True)
            self.assertNotIn("ha:", str(self.tap(self.ann, "v:" + short(s))[1]))
            self.c.execute("DELETE FROM jobs")
            self.desk("uO:" + short(self.ann))
            self.assertEqual(partner.carry(self.c.execute("SELECT * FROM jobs WHERE kind='power'").fetchone()), "done")
        self.assertEqual(self.one("SELECT halted FROM service WHERE id=?", s), 0)

    # ---- discounts

    def test_section_discounts(self):
        price = lambda uid: growth.deal(self.c, uid, shop.resource(self.c, "plan", "p"))
        self.desk(text="20 3", told="#offer_" + short("t"))
        self.assertEqual(price(self.ann), (20, "sale"))
        self.assertIn("80,000", self.tap(self.ann, f"p:{short('p')}:-")[0])
        self.c.execute("UPDATE member SET agent=10 WHERE id=?", (self.ann,))
        self.assertEqual(price(self.ann), (20, "sale"))
        self.assertIn("35%", self.desk(text="2 35", told="#percents_" + short(self.ann))[0])
        self.assertEqual(price(self.ann), (35, "agent"))
        self.on(offers=[dict(type="t", percent=20, until=shop.now() - 1)])
        self.assertEqual(price(self.bob), (0, ""))
        self.desk(text="-", told="#percents_" + short(self.ann))
        self.assertEqual(price(self.ann), (10, "agent"))

    def test_public_codes(self):
        self.assertNotIn("dc", self.actions(self.tap(self.ann, "h")))
        self.res("coupon", "ALL", title="ALL", percent=15, limit=5, public=True)
        self.res("coupon", "SECRET", title="SECRET", percent=15, limit=5)
        self.assertIn("dc", self.actions(self.tap(self.ann, "h")))
        text, _ = self.tap(self.ann, "dc")
        self.assertIn("ALL", text)
        self.assertNotIn("SECRET", text)

    # ---- joining

    def test_phone(self):
        contact = lambda number, user="11": {"phone_number": number, "user_id": int(user)}
        self.on(phone=True)
        self.assertTrue(perks.unverified(self.c, self.ann))
        for number, user in (("+989120000000", "12"), ("+14150000000", "11"), ("abc", "11")):
            self.assertIn("⚠️", perkbot.phoned(self.c, self.ann, contact(number, user), "11")[0])
        self.assertEqual(perkbot.phoned(self.c, self.ann, contact("989120000000"), "11")[1], {"remove_keyboard": True})
        self.assertFalse(perks.unverified(self.c, self.ann))
        self.assertIn("حساب دیگری", perkbot.phoned(self.c, self.bob, contact("+98 912 000 0000", "12"), "12")[0])
        self.on(phone_iran=False)
        self.assertEqual(perkbot.phoned(self.c, self.bob, contact("+14150000000", "12"), "12")[1], {"remove_keyboard": True})
        out = salesbot.message(1, perkbot.phone_ask(self.c))
        self.assertTrue(out["reply_markup"]["keyboard"][0][0]["request_contact"])

    def test_welcome_present(self):
        self.on(gift=True, gift_amount=7000)
        self.c.execute("UPDATE member SET registered=registered+5")
        self.round()
        self.assertEqual(self.balance(self.ann), 0)  # Not linked yet.
        self.link(self.ann, "11")
        self.round(3)
        self.assertEqual((self.balance(self.ann), self.balance(self.bob)), (7000, 0))
        # Whoever was here before the switch gets none.
        self.c.execute("UPDATE member SET registered=1 WHERE id=?", (self.bob,))
        self.link(self.bob, "12")
        self.round()
        self.assertEqual(self.balance(self.bob), 0)

    def test_trials(self):
        self.on(trial=True, trial_plan="small", trial_max=2)
        for _ in range(2):
            growth.trial(self.c, self.ann)
        with self.assertRaises(shop.HTTPException):
            growth.trial(self.c, self.ann)
        self.on(trial_agents=True)
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.ann,))
        growth.trial(self.c, self.ann)
        self.assertEqual(self.one("SELECT count(*) FROM sale WHERE request_hash='trial'"), 3)

    # ---- the rest

    def rest(self, price_after=None, cashback=False):
        self.on(mix=True, cashback=cashback, cashback_percent=10)
        self.fund(self.ann, 30_000)
        page = self.tap(self.ann, f"p:{short('p')}:-")
        ask = self.tap(self.ann, next(a for a in self.actions(page) if a.startswith("mx:")))
        self.assertIn("پرداخت شما: <b>70,000", ask[0])
        way = next(a for a in self.actions(ask) if a.startswith("my:"))
        for _ in range(2):  # Pressed twice, it is one order.
            self.tap(self.ann, way)
        r = self.c.execute("SELECT * FROM sale").fetchone()
        self.assertEqual((r["request_hash"], self.one("SELECT count(*) FROM sale")), ("topup", 1))
        if price_after:
            self.res("plan", "p", title="پلن p", category="config", days=30, gb=50, price=price_after, type_id="t", rules="r")
        base.base.a.stock.allocate(self.c, self.settle(r)["id"])
        return r

    def settle(self, r):
        self.c.execute("UPDATE sale SET state='approved',paid=? WHERE id=?", (shop.now(), r["id"]))
        return self.c.execute("SELECT * FROM sale WHERE id=?", (r["id"],)).fetchone()

    def test_paying_the_rest(self):
        r = self.rest(cashback=True)
        bought = self.c.execute("SELECT * FROM sale WHERE idem=?", ("rest/" + r["id"],)).fetchone()
        self.assertEqual((bought["state"], bought["amount"], self.balance(self.ann)), ("approved", 100_000, 0))
        self.round()
        self.assertEqual(self.one("SELECT count(*) FROM ledger WHERE uid=? AND ref LIKE 'cashback/%'", self.ann), 0)

    def test_the_rest_when_the_price_rose(self):
        self.rest(price_after=150_000)
        self.assertEqual((self.balance(self.ann), self.one("SELECT count(*) FROM sale")), (100_000, 1))
        self.assertIn("پول شما در کیف پول است", self.notices(self.ann))

    # ---- another server

    def test_move(self):
        s = self.one_service()
        ref = short(s)
        self.assertNotIn("lc:" + ref, self.actions(self.tap(self.ann, "v:" + ref)))
        self.on(move=True, move_minutes=60)
        self.assertNotIn("lc:" + ref, self.actions(self.tap(self.ann, "v:" + ref)))  # Not on W-UI.
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        self.c.execute("INSERT INTO wui_plan(plan,panel,tunnel) VALUES('p','p1',1)")
        self.c.execute("INSERT INTO wui_plan(plan,panel,tunnel) VALUES('small','p1',2)")
        self.c.execute("INSERT INTO provider_service VALUES(?,'wui:p1','7')", (s,))
        self.assertIn("lc:" + ref, self.actions(self.tap(self.ann, "v:" + ref)))
        self.link(self.ann, "11")
        client, later = Mock(), []
        client.request.return_value = {"accounts": [{"interfaceId": 1}]}
        client.tunnels.return_value = [{"id": i, "name": n, "status": "up"} for i, n in ((1, "آلمان"), (2, "هلند"), (3, "پنهان"))]
        with patch("wui.client_for", return_value=client), patch("bots.deliver") as told, patch("database.conn") as again, patch("carebot.conn") as too:
            again.return_value.__enter__.return_value = too.return_value.__enter__.return_value = self.c
            self.press(self.ann, "lc:" + ref, later)
            later.pop()()
            text, rows = told.call_args.args[2]
            self.assertIn("هلند", str(rows))
            self.assertNotIn("پنهان", str(rows))
            go = rows[0][0][1]
            self.press(self.ann, go.replace(":2:", ":3:"), later)
            later.pop()()
            self.assertIn("⚠️", told.call_args.args[2][0])
            self.assertEqual(self.one("SELECT moved FROM service WHERE id=?", s), 0)  # A failure costs no turn.
            self.press(self.ann, go[:-8] + "abcdef99", later)
            later.pop()()
            client.request.assert_called_with("PATCH", "clients/7", json={"interfaceIds": [2]})
            self.assertIn("سرور عوض شد", told.call_args.args[2][0])
            self.assertIn("دقیقه دیگر", self.press(self.ann, "lc:" + ref, later)[0])
            self.assertIn("⚠️", self.press(self.ann, go[:-8] + "abcdef98", later)[0])
            self.assertEqual(later, [])

    def test_another_member_cannot_move_it(self):
        ref = short(self.one_service())
        self.on(move=True)
        self.assertIn("⚠️", self.press(self.bob, "lc:" + ref)[0])

    # ---- through the webhook

    def come(self, peer, later=None, **message):
        self.count = getattr(self, "count", 0) + 1
        who = {"id": peer, "is_bot": False}
        return base.base.a.sales_update(self.c, {"update_id": self.count, "message": dict({"message_id": self.count, "from": who, "chat": {"id": peer, "type": "private"}}, **message)},
                                        [] if later is None else later)

    def test_phone_gate(self):
        base.base.a.presses.clear()
        self.link(self.ann, "11")
        self.on(phone=True)
        self.assertIn("تأیید شماره", self.come(11, text="/start")["text"])
        # A number typed, or somebody else's contact, opens nothing.
        self.assertIn("تأیید شماره", self.come(11, text="+989120000000")["text"])
        self.assertIsNone(self.come(11, contact={"phone_number": "+989120000000", "user_id": 12}))
        later = []
        out = self.come(11, later, contact={"phone_number": "+989120000000", "user_id": 11})
        self.assertEqual(out["reply_markup"], {"remove_keyboard": True})
        with patch("bots.deliver") as told:
            later[0]()
        self.assertIn("s", str(told.call_args.args[2][1]))
        self.assertNotIn("تأیید شماره", self.come(11, text="/start")["text"])
        self.assertIsNone(self.come(999, contact={"phone_number": "+989120000000", "user_id": 999}))

    def test_a_flood_is_answered_once(self):
        gate = base.base.a
        gate.presses.clear(), gate.slowed.clear()
        self.link(self.ann, "11")
        out = [self.come(11, text="/start") for _ in range(40)]
        self.assertEqual(sum("خیلی تند" in x["text"] for x in out if x), 1)
        self.assertEqual(sum(x is None for x in out), 9)
        self.assertEqual({x for x in (self.come(999, text="/start") for _ in range(40))}, {None})  # Strangers still hear nothing.
        gate.presses.clear(), gate.slowed.clear()

    def test_a_file_of_configs(self):
        file = {"document": {"file_id": "F"}, "reply_to_message": {"text": "#stock_" + short("p")}}
        with patch("bots.client") as client:
            client.return_value.download.return_value = "\ufeffvless://a\nvless://b".encode()
            self.assertIn("2 کانفیگ", self.come(int(OWNER), **file)["text"])
            client.return_value.download.return_value = b"\xff\xfe\x00"
            self.assertIn("خوانده نشد", self.come(int(OWNER), **file)["text"])
            # Nobody else's file is even fetched.
            client.reset_mock()
            self.link(self.ann, "11")
            self.assertIsNone(self.come(11, **file))
            client.return_value.download.assert_not_called()

    # ---- the rest of the owner's

    def test_packs(self):
        s = self.c.execute("SELECT * FROM service WHERE id=?", (self.one_service(),)).fetchone()
        self.on(extra=True, gb_price=1000)
        self.desk(text="۱۰ ۴۵۰۰۰\n20 80,000", told="#packs")
        self.assertEqual([x for x in growth.extras(growth.load(self.c), s)], [("g10", "10 گیگابایت", 45_000), ("g20", "20 گیگابایت", 80_000)])
        self.assertIn("⚠️", self.desk(text="ده تا", told="#packs")[0])
        self.desk(text="-", told="#packs")
        self.assertEqual(growth.extras(growth.load(self.c), s)[0], ("g5", "5 گیگابایت", 5000))

    def test_ready_configs(self):
        ref = short("p")
        self.assertIn("2 کانفیگ", self.desk(text="vless://a\nvless://b\nvless://a", told="#stock_" + ref)[0])
        self.assertIn("1 مورد تکراری", self.desk(text="vless://a\nvless://c", told="#stock_" + ref)[0])
        self.desk(text="خط یک\nخط دو\n\nخط سه\nخط چهار", told="#stock_" + ref)
        self.assertEqual(self.one("SELECT count(*) FROM stock"), 5)
        self.desk(self.actions(self.desk("sD:" + ref))[0])
        self.assertEqual(self.one("SELECT count(*) FROM stock"), 0)

    def test_ready_answers(self):
        self.desk(text="سلام\nدرود <b>بر شما", told="#answer")
        base.club.write(self.c, self.ann, "کمک", "tech", None)
        ref = short(self.one("SELECT id FROM ticket"))
        self.assertIn("aR:" + ref, self.actions(self.desk("tv:" + ref)))
        self.desk(self.actions(self.desk("aR:" + ref))[0])
        self.assertIn("درود <b>بر شما", self.notices(self.ann))

    def test_words_in_a_file(self):
        later = []
        with patch("bots.document") as document:
            self.desk("xw", later=later)
            later[0]()
        data = json.loads(document.call_args.args[3])
        self.assertEqual(set(data["words"]), set(base.words.WORDS))
        self.desk(text=json.dumps(data), told="#wordsin")
        self.assertEqual((growth.load(self.c).words, growth.load(self.c).labels), ({}, {}))
        data["labels"]["b"], data["words"]["linked"] = "🛒 بخر", data["words"]["linked"] + "\n\nزود"
        self.desk(text=json.dumps(data), told="#wordsin")
        self.assertEqual(growth.load(self.c).labels, {"b": "🛒 بخر"})
        self.assertEqual(set(growth.load(self.c).words), {"linked"})
        for bad in ("x", "[]", '{"join": true}', '{"labels": {"zz": "x"}}', '{"words": {"zz": "x"}}', '{"labels": {"b": 5}}', '{"words": 5}'):
            self.assertIn("⚠️", self.desk(text=bad, told="#wordsin")[0], bad)

    def test_dollars(self):
        g = self.on(dollar=True, dollar_price=80_000) and None or growth.load(self.c)
        self.assertEqual(perks.dollars(self.c, g, 100_000), "1.25 دلار")
        self.on(dollar_price=0)
        self.assertEqual(perks.dollars(self.c, growth.load(self.c), 100_000), "")
        self.c.execute("INSERT INTO crypto_rate(symbol,price,at) VALUES('USDT',50000,?)", (shop.now(),))
        self.assertEqual(perks.dollars(self.c, growth.load(self.c), 100_000), "2.00 دلار")

    def test_income(self):
        self.on(income=True, income_hours=2)
        self.pay(self.ann, 200_000)
        self.buy(self.ann)
        self.c.execute("DELETE FROM jobs")
        self.round()
        self.assertEqual(self.own_jobs(), [])
        with patch("perks.now", lambda: shop.now() + 7300):
            self.round()
        self.assertEqual(len([j for j in self.own_jobs() if "گزارش 2 ساعت" in str(j)]), 1)

    def test_watch(self):
        self.on(watch=True)
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        client, state, at = Mock(), {"s": "up"}, [shop.now()]
        client.tunnels.side_effect = lambda: [{"id": 1, "name": "آلمان", "status": state["s"]}]
        told = lambda: len([1 for j in self.own_jobs() if "سرور" in str(j)])
        perks._was.clear()
        perks._next = 0

        def look(n=1):
            for _ in range(n):
                at[0] += 400
                perks.watch()
        with patch("wui.client_for", return_value=client), patch("database.conn") as again, patch("perks.now", lambda: at[0]):
            again.return_value.__enter__.return_value = self.c
            look(2)
            state["s"] = "down"
            look()
            self.assertEqual(told(), 0)  # Once may be chance.
            look(3)
            self.assertEqual(told(), 1)
            state["s"] = "up"
            look(3)
            self.assertEqual(told(), 2)

    def test_purge(self):
        s = self.one_service(ends=shop.now() - 40 * DAY)
        self.c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('p1','P','https://p.test','t')")
        self.c.execute("INSERT INTO provider_service VALUES(?,'wui:p1','7')", (s,))
        self.round()
        self.assertEqual(self.jobs("power"), [])
        self.assertIn("⚠️", self.desk(f"FT:purge:lp:{growth.load(self.c).version}")[0])  # Only from its own page.
        self.on(purge=True, purge_days=30)
        self.round()
        job = self.c.execute("SELECT * FROM jobs WHERE kind='power'").fetchone()
        client = Mock()
        ends = "2999-01-01T00:00:00Z"
        client.request.side_effect = lambda method, path: {"expiresAt": ends, "quotaBytes": 1} if method == "GET" else {}
        with patch("wui.client_for", return_value=client), patch("database.conn") as again:
            again.return_value.__enter__.return_value = self.c
            self.assertEqual(partner.carry(job), "cancelled")  # Renewed on the panel itself.
            self.assertEqual(client.request.call_count, 1)
            ends = "2020-01-01T00:00:00Z"
            self.assertEqual(partner.carry(job), "done")
            client.request.assert_called_with("DELETE", "clients/7")
        self.assertEqual(self.one("SELECT archived FROM service WHERE id=?", s), 1)

    def test_first_connection(self):
        s = self.one_service(ends=0, waits=30)
        self.assertIn("30 روز</b> از اولین اتصال", self.tap(self.ann, "v:" + short(s))[0])
        self.assertIn("on_first", self.one("SELECT body FROM resource WHERE id='p' AND kind='plan'"))
        page = self.desk("pq:" + short("p"))
        self.desk(next(a for a in self.actions(page) if a.startswith("pf:")))
        self.assertTrue(shop.resource(self.c, "plan", "p")["on_first"])

    def test_prefix(self):
        import naming
        self.c.execute("UPDATE member SET agent=5 WHERE id=?", (self.ann,))
        ask = self.tap(self.ann, "ap")[0]
        salesbot.member(self.c, self.ann, {"text": "alishop", "told": base.as_read(ask)}, ORIGIN, None)
        self.assertEqual(self.member_row(self.ann)["prefix"], "alishop")
        self.assertTrue(naming.account_name("", "abc", "annie", "pv-abc", "alishop").startswith("alishop-"))

    def test_seek_is_ones_own(self):
        self.pay(self.bob, 100_000)
        self.buy(self.bob)
        self.c.execute("UPDATE service SET label='mahi'")
        for text in ("mahi", "vless://test"):
            self.assertIn("چیزی پیدا نشد", perkbot.sought(self.c, self.ann, ORIGIN, text)[0])
        self.assertIn("پیدا شد: <b>1", perkbot.sought(self.c, self.bob, ORIGIN, "MAHI")[0])


for name in [n for n in dir(base.Care) if n.startswith("test_")]:
    if name not in vars(Perks):
        setattr(Perks, name, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Perks)


if __name__ == "__main__":
    unittest.main()
