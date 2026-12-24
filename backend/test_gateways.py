"""Every online gateway against a pretended bank that keeps its vendor's documented manners:
paid, unpaid, a changed amount, another's order, the same visitor twice, and the pages between."""
import json
from unittest.mock import patch
from urllib.parse import parse_qsl
import httpx
import test_club as base
from test_club import ORIGIN, salesbot, shop, short, unittest
import gateways

gate = base.base.a


class Bank:
    """One pretended bank for them all. `paid` is whether the visitor has paid; `lie` changes what it reports."""

    def __init__(self):
        self.paid, self.asked, self.lie, self.down, self.once = False, [], {}, False, False

    def __call__(self, request):
        if self.down:
            raise httpx.ConnectError("down")
        u = request.url
        raw = request.content.decode("utf-8", "replace")
        self.last = request
        q = dict(u.params) | (json.loads(raw) if raw.startswith("{") else {} if raw.startswith("--") else dict(parse_qsl(raw)))
        self.asked.append((u.host, u.path, q, request.headers))
        out = getattr(self, u.host.split(".")[-2])(u.path, q)
        return httpx.Response(200, text=out) if isinstance(out, str) else httpx.Response(200, json=out)

    def zarinpal(self, path, q):
        if path.endswith("request.json"):
            self.order = q
            return {"data": {"code": 100, "authority": "A1"}, "errors": []}
        ok = self.paid and q["authority"] == "A1" and q["amount"] == self.order["amount"]
        first, self.once = not self.once, True
        return {"data": {"code": 100 if first else 101, "ref_id": 77}, "errors": []} if ok else {"data": [], "errors": {"code": -51}}

    def nextpay(self, path, q):
        if path.endswith("token"):
            self.order = q
            return {"code": -1, "trans_id": "T1"}
        return dict({"code": 0, "amount": int(self.order["amount"]), "order_id": self.order["order_id"], "Shaparak_Ref_Id": "R"}, **self.lie) if self.paid else {"code": -2}

    def aqayepardakht(self, path, q):
        if path.endswith("create"):
            self.order = q
            return {"status": "success", "transid": "T2"}
        if not self.paid or q["amount"] != self.order["amount"]:
            return {"status": "error", "code": "0"}
        first, self.once = not self.once, True
        return {"status": "success", "code": "1"} if first else {"status": "error", "code": "2"}

    def paystar(self, path, q):
        if path.endswith("create"):
            self.order = q
            return {"status": 1, "data": {"token": "P", "ref_num": "RN", "payment_amount": q["amount"]}}
        if path.endswith("inquiry"):
            return {"status": 1, "data": dict({"status": ("SUCCEED" if self.once else "VERIFY_PENDING") if self.paid else "FAILED",
                                               "order_id": self.order["order_id"], "payment_amount": self.order["amount"], "card_number": "6037**1", "tracking_code": "9"}, **self.lie)}
        good = gateways.paystar_sign({"sign": "s-key"}, self.order["amount"], "RN", "6037**1", "9")
        self.once = q["sign"] == good
        return {"status": 1 if self.once else -98}

    def vandar(self, path, q):
        if path.endswith("send"):
            self.order = q
            return {"status": 1, "token": "V"}
        told = dict(factorNumber=self.order["factorNumber"], amount=f"{self.order['amount']}.00", transId=5, **{})
        told.update(self.lie)
        if path.endswith("transaction"):
            return dict(told, status=1, code=(2 if self.once else 1) if self.paid else 4)
        first, self.once = not self.once, True
        return dict(told, status=1) if first else {"status": 0}

    def bitpay(self, path, q):
        if path.endswith("send"):
            self.order = q
            return "4321"
        ok = self.paid and q["trans_id"] == "88" and q["id_get"] == "4321"
        return dict({"status": 1, "amount": int(self.order["amount"]), "factorId": self.order["factorId"]}, **self.lie) if ok else {"status": -4}

    def sizpay(self, path, q):
        if path.endswith("GetTokenSimple"):
            self.order = q
            return {"ResCod": "00", "Token": "S"}
        return dict({"ResCod": 0, "Amount": self.order["Amount"], "OrderID": self.order["OrderID"], "RefNo": "R"}, **self.lie) if self.paid else {"ResCod": 11}

    def vandacenter(self, path, q):
        if path.startswith("/purchase"):
            self.order = q
            return {"url": "https://api.vandacenter.ir/purchase/start/1/", "vanda_tracking_code": 123456789012345678}
        return {"transaction": dict({"transaction_state": "success" if self.paid else "failed", "amount": q["amount"], "order_number": self.order["order_number"],
                                     "vanda_tracking_code": 123456789012345678}, **self.lie)}

    def noapay(self, path, q):
        if path.endswith("/me"):
            return {"success": True, "data": {"is_active": True}}
        if path == "/api/v2":
            return {"success": True, "data": {"enabled": False}}
        if path.endswith("receipt"):
            return {"success": False, "error_code": "INVOICE_EXPIRED"} if self.once else {"success": True, "data": {"receipt": "submitted"}}
        if path == "/api/v2/invoices":
            self.order = q
            return {"success": True, "data": {"invoice": {"id": 91, "hosted_url": "https://noapay.org/h/91", "amount": {"total_toman": q["amount_toman"] + 7}, "card": {"number": "6037991234567893", "holder": "رضایی", "bank": "ملی"}}}}
        if path == "/api/v2/invoices/91":
            return {"success": True, "data": {"invoice": dict({"id": 91, "status": "paid" if self.paid else "under_review", "external_ref": self.order["external_ref"], "amount": {"total_toman": self.order["amount_toman"] + 7}}, **self.lie)}}
        if path.endswith("create"):
            self.order = q
            return {"success": True, "data": {"invoice_token": "N", "payment_url": "https://noapay.org/p/N", "total_toman": q["amount"] + 5}}
        return {"data": dict({"status": "confirmed" if self.paid else "paid", "total_toman": f"{self.order['amount'] + 5}.00", "metadata": self.order["metadata"]}, **self.lie)}

    def tetra98(self, path, q):
        if path.endswith("payments"):
            self.order = q
            return {"token": "TT", "payment_url": "https://tetra98.com/p/TT"}
        return dict({"status": "paid" if self.paid else "pending", "order_id": self.order["order_id"], "amount": self.order["amount"]}, **self.lie)

    def plisio(self, path, q):
        if path.endswith("new"):
            self.order = q
            return {"status": "success", "data": {"txn_id": "txn0001", "invoice_url": "https://plisio.net/invoice/1"}}
        if "balances" in path:
            return {"status": "error", "data": {"message": "bad key"}}
        if path.endswith("txn0001"):
            return {"data": {"status": "cancelled duplicate" if self.paid else "new"}}
        return {"data": {"status": "completed" if self.paid else "pending", "params": dict({"order_number": self.order["order_number"], "source_amount": self.order["source_amount"], "source_currency": "USD"}, **self.lie)}}

    def nowpayments(self, path, q):
        if path.endswith("invoice"):
            self.order = q
            return {"id": "55", "invoice_url": "https://nowpayments.io/payment/?iid=55"}
        return dict({"payment_status": "finished" if self.paid else "partially_paid", "order_id": self.order["order_id"], "invoice_id": 55,
                     "price_amount": self.order["price_amount"], "price_currency": "usd"}, **self.lie)


# What each brings back with the visitor, its keys, the lie about the amount, and the lie about whose order it is.
CASES = {
    "zarinpal": ({"Authority": "A1", "Status": "OK"}, "m-1", None, None),
    "nextpay": ({"trans_id": "T1"}, "k-1", {"amount": 5}, {"order_id": "x"}),
    "aqaye": ({"status": "1", "tracking_number": "7"}, "p-1", None, None),
    "paystar": ({"card_number": "6037**1", "tracking_code": "9"}, "g-1\ns-key", {"payment_amount": 5}, {"order_id": "x"}),
    "vandar": ({"payment_status": "OK"}, "k-1", {"amount": "5.00"}, {"factorNumber": "x"}),
    "bitpay": ({"trans_id": "88", "id_get": "4321"}, "k-1", {"amount": 5}, {"factorId": "1"}),
    "sizpay": ({"ResCod": "00"}, "m-1\nt-1\nk-1\ni-1", {"Amount": 5}, {"OrderID": "x"}),
    "vanda": ({"tracking_code": "1"}, "p-1", {"amount": 5}, {"order_number": "x"}),
    "noapay": ({"event": "invoice.confirmed"}, "k-1", {"total_toman": "5"}, {"metadata": "x"}),
    "tetra": ({"token": "TT"}, "k-1", {"amount": "5"}, {"order_id": "x"}),
    "plisio": ({"txn_id": "txn0002"}, "k-1", {"source_amount": "0.01"}, {"order_number": "x"}),
    "nowpay": ({"payment_id": 9}, "k-1", {"price_amount": 0.01}, {"order_id": "x"}),
}


class Gates(base.Care):
    def setUp(self):
        super().setUp()
        self.bank = Bank()
        for p in (patch("gateways.transport", httpx.MockTransport(self.bank)), patch("gateways.time.sleep"), patch("database.conn"), patch("carebot.conn")):
            made = p.start()
            self.addCleanup(p.stop)
            if hasattr(made, "return_value") and hasattr(made.return_value, "__enter__"):
                made.return_value.__enter__.return_value = self.c
        self.on(dollar_price=100_000)

    def set_up(self, id, on=True):
        self.desk(text=CASES[id][1], told="#gkey_" + short(id))
        g = gateways.one(self.c, id)
        self.assertTrue(g.keys and "k-1" not in g.model_dump_json() and "p-1" not in g.model_dump_json(), id)
        if on:
            self.desk(f"yt:{short(id)}:enabled:{g.version}")
        return gateways.one(self.c, id)

    def quote(self, id):
        out = shop.place(self.c, self.ann, shop.Quote(plan="p", method="gateway", destination=id, rules="r", idem="gate/" + shop.key()))
        return out["id"]

    def state(self, id):
        return self.one("SELECT state FROM sale WHERE id=?", id)

    def test_each(self):
        self.assertEqual(set(CASES), set(gateways.KINDS))
        for id, (got, keys, short_paid, other) in CASES.items():
            with self.subTest(id):
                self.bank.__init__()
                self.set_up(id)
                order = self.quote(id)
                r = self.c.execute("SELECT * FROM sale WHERE id=?", (order,)).fetchone()
                for key in keys.split("\n"):
                    if id != "sizpay":  # Its form carries the two that are no secret.
                        self.assertNotIn(f'"{key}"', r["snapshot"])
                self.assertNotIn('"i-1"', r["snapshot"])
                self.assertFalse(gateways.settle(order, got))
                self.assertEqual(self.state(order), "quoted")
                self.bank.paid = True
                for lie in (short_paid, other):
                    if lie:
                        self.bank.lie, self.bank.once = lie, False
                        self.assertFalse(gateways.settle(order, got), lie)
                        self.assertEqual(self.state(order), "quoted")
                self.bank.lie, self.bank.once = {}, False
                self.assertFalse(gateways.settle(order, got, "resid"))
                self.assertTrue(gateways.settle(order, got, id))
                self.assertEqual(self.state(order), "approved")
                # Again, by reload or by a repeated webhook: nothing more happens, nor is the bank asked.
                asked = len(self.bank.asked)
                self.assertTrue(gateways.settle(order, got, id))
                self.assertEqual(len(self.bank.asked), asked)
                self.assertEqual(self.one("SELECT count(*) FROM audit WHERE action='approve' AND subject=?", order), 1)

    def test_answer_lost_on_the_way(self):
        """The bank said yes but we never heard: asking again still finds it, where the vendor lets us."""
        for id in ("zarinpal", "aqaye", "vandar", "paystar"):
            with self.subTest(id):
                self.bank.__init__()
                self.set_up(id)
                order = self.quote(id)
                self.bank.paid = self.bank.once = True
                self.assertTrue(gateways.settle(order, CASES[id][0]))
        self.bank.__init__()
        self.set_up("nextpay")
        order = self.quote("nextpay")
        self.bank.paid, self.bank.lie = True, {"code": -49}
        self.c.execute("DELETE FROM jobs")
        for _ in range(2):
            self.assertFalse(gateways.settle(order))
        self.assertEqual(len([j for j in self.own_jobs() if "باید خودتان ببینید" in str(j)]), 1)

    def test_filling_the_wallet(self):
        self.set_up("zarinpal")
        self.on(cashback=True, cashback_percent=10, cashback_min=0)
        order = lambda: shop.topup(self.c, self.ann, 50_000, "gateway", "zarinpal", "gate/" + shop.key())
        first = order()
        id = first["id"] if isinstance(first, dict) else first
        self.bank.paid = True
        for _ in range(3):
            self.assertTrue(gateways.settle(id))
        self.assertEqual(self.balance(self.ann), 50_000)
        self.round()
        self.assertEqual(self.balance(self.ann), 55_000)
        # A percent of its own stands in place of the common one.
        self.desk(text="20 40000", told="#gcash_" + short("zarinpal"))
        second = order()
        self.bank.once = False
        self.assertTrue(gateways.settle(second["id"] if isinstance(second, dict) else second))
        self.round()
        self.assertEqual(self.balance(self.ann), 115_000)

    def test_where_it_is_offered(self):
        g = self.set_up("zarinpal", on=False)
        ways = lambda fill=False: str(salesbot.methods(self.c, "{}", self.ann, fill))
        mark = "g:" + short("zarinpal")
        self.assertNotIn(mark, ways())
        with self.assertRaises(shop.HTTPException):
            self.quote("zarinpal")
        self.desk(f"yt:{short('zarinpal')}:enabled:{g.version}")
        self.assertIn("⚠️", self.desk(f"yt:{short('zarinpal')}:enabled:{g.version}")[0])  # The old button.
        self.assertTrue(mark in ways() and mark in ways(True))
        self.desk(f"yt:{short('zarinpal')}:buy:{gateways.one(self.c, 'zarinpal').version}")
        self.assertTrue(mark not in ways() and mark in ways(True))
        with self.assertRaises(shop.HTTPException):
            self.quote("zarinpal")
        self.set_up("paystar")
        self.desk(f"yu:{short('paystar')}:{gateways.one(self.c, 'paystar').version}")
        self.assertIn("paystar", [x.id for x in gateways.every(self.c)][:4])
        self.desk(self.actions(self.desk("yd:" + short("paystar")))[0])
        p = gateways.one(self.c, "paystar")
        self.assertEqual((p.keys, p.enabled), ("", False))
        with self.assertRaises(shop.HTTPException):
            gateways.store(self.c, self.admin, p, enabled=True)

    def test_when_it_does_not_answer(self):
        self.set_up("zarinpal")
        order = self.quote("zarinpal")
        self.bank.down = True
        self.assertFalse(gateways.settle(order))
        with self.assertRaises(shop.HTTPException):
            self.quote("zarinpal")
        self.assertEqual(self.state(order), "quoted")

    def test_sweep_and_late(self):
        """Whoever closed the page after paying is found by the clock, even past the deadline."""
        self.set_up("zarinpal")
        order = self.quote("zarinpal")
        self.bank.paid = True
        gateways._next = 0
        gateways.sweep()
        self.assertEqual(self.state(order), "quoted")  # Still on the bank's page.
        self.c.execute("UPDATE sale SET created=created-1000,expires=1 WHERE id=?", (order,))
        shop.expire(self.c)
        gateways._next = 0
        gateways.sweep()
        self.assertEqual(self.state(order), "approved")

    def test_a_member_who_left(self):
        self.set_up("zarinpal")
        order = self.quote("zarinpal")
        self.bank.paid = True
        self.c.execute("UPDATE member SET status='rejected' WHERE id=?", (self.ann,))
        self.assertFalse(gateways.settle(order))
        self.assertEqual(self.state(order), "quoted")
        self.assertIn("باید خودتان ببینید", str(self.own_jobs()))

    def test_pages_between(self):
        self.set_up("vandar")
        self.set_up("sizpay")
        a, b = self.quote("vandar"), self.quote("sizpay")
        self.assertEqual(json.loads(self.one("SELECT snapshot FROM sale WHERE id=?", a))["gateway"]["url"], f"{ORIGIN}/pay/go/{a}")
        self.assertIn("url=https://ipg.vandar.io/v4/V", gateways.leave(self.c, a))
        self.assertIn('<form method="post" action="https://rt.sizpay.ir/Route/Payment"', gateways.leave(self.c, b))
        self.assertNotIn("i-1", gateways.leave(self.c, b))
        self.assertIn("دیگر باز نیست", gateways.leave(self.c, "0" * 32))
        text, rows = self.tap(self.ann, "i:" + short(a))
        self.assertIn("gk:" + short(a), str(rows))

    def test_the_door(self):
        """Through the web: a bank's visitor and webhook get in, and nothing else is loosened."""
        web = base.base.TestClient(gate.app, base_url=ORIGIN)
        with patch("gateways.settle", return_value=True) as settle, patch("access.conn") as again:
            again.return_value.__enter__.return_value = self.c
            id = "a" * 32
            r = web.get(f"/pay/back/zarinpal/{id}?Authority=A1&Status=OK")
            self.assertEqual((r.status_code, "تأیید شد" in r.text), (200, True))
            self.assertEqual(settle.call_args.args, (id, {"Authority": "A1", "Status": "OK"}, "zarinpal"))
            self.assertEqual(web.post(f"/pay/back/sizpay/{id}", data={"ResCod": "00"}).status_code, 200)
            self.assertEqual(settle.call_args.args[1], {"ResCod": "00"})
            self.assertEqual(web.post(f"/pay/back/plisio/{id}?json=true", json={"txn_id": "x", "deep": {"a": 1}}).status_code, 200)
            self.assertEqual(settle.call_args.args[1], {"json": "true", "txn_id": "x"})
            self.assertEqual(web.post("/pay/resid", data={"a": "b"}).status_code, 415)
            self.assertEqual(web.post("/login", json={}).status_code, 403)
            self.assertEqual(web.post(f"/pay/back/sizpay/{id}", content=b"x" * 70_000, headers={"content-type": "application/json"}).status_code, 413)
            self.assertEqual(web.get("/pay/go/" + id).headers["referrer-policy"], "origin")
            self.assertEqual(r.headers["referrer-policy"], "no-referrer")

    def test_noapay_in_the_bot(self):
        ref = short("noapay")
        g = self.set_up("noapay")
        self.assertIn("Webhook Secret", self.desk(f"yt:{ref}:inside:{g.version}")[0])
        self.desk(text="k-1\nwh-1", told="#gkey_" + ref)
        for what in ("inside", "payer", "payer"):
            self.desk(f"yt:{ref}:{what}:{gateways.one(self.c, 'noapay').version}")
        self.c.execute("UPDATE member SET peer='778899' WHERE id=?", (self.ann,))
        order = self.quote("noapay")
        self.assertEqual((self.bank.order["split_fee"], self.bank.order["user_telegram_id"]), (True, 778899))
        self.assertNotIn("fee_on_user", self.bank.order)
        # Signed as NoaPay's documentation lays down.
        import hashlib
        import hmac

        def signed(raw):
            h = self.bank.last.headers
            text = "\n".join((h["X-Starbot-Timestamp"], h["X-Starbot-Nonce"], self.bank.last.method, self.bank.last.url.path, hashlib.sha256(raw).hexdigest()))
            return h["X-Starbot-Request-Signature"] == "v1=" + hmac.new(b"wh-1", text.encode(), hashlib.sha256).hexdigest()

        self.assertTrue(signed(self.bank.last.content))
        self.assertNotIn("wh-1", self.one("SELECT snapshot FROM sale WHERE id=?", order))
        text, rows = self.tap(self.ann, "i:" + short(order))
        self.assertIn("6037991234567893", text)
        self.assertIn(f"copy:{self.bank.order['amount_toman'] + 7}", str(rows))
        send = lambda: salesbot.member(self.c, self.ann, {"photo": "p", "text": "", "told": ""}, ORIGIN, lambda _: b"jpeg", [])
        self.assertIn("رسید به درگاه رسید", send()[0])
        self.assertTrue(signed(b"") and b"jpeg" in self.bank.last.content)
        self.bank.once = True
        self.assertIn("نپذیرفت", send()[0])
        self.assertFalse(gateways.settle(order))
        self.bank.paid = True
        for lie in ({"external_ref": "x"}, {"amount": {"total_toman": 5}}, {"status": "partial_payment"}):
            self.bank.lie = lie
            self.assertFalse(gateways.settle(order), lie)
        self.bank.lie = {}
        self.assertTrue(gateways.settle(order))
        self.assertEqual(self.state(order), "approved")
        # Without a Telegram account, its own page as before; and without the secret, off.
        self.c.execute("UPDATE member SET peer=NULL WHERE id=?", (self.ann,))
        self.quote("noapay")
        self.assertEqual(self.bank.asked[-1][1], "/api/v1/invoice/create")
        self.desk(text="k-1", told="#gkey_" + ref)
        self.assertFalse(gateways.one(self.c, "noapay").inside)

    def test_keys_are_tried(self):
        for id, said in (("noapay", "فعال"), ("plisio", "bad key")):
            self.set_up(id)
            later = []
            with patch("bots.deliver") as told, patch("bots.get"):
                self.desk("yk:" + short(id), later=later)
                later[0]()
            self.assertIn(said, told.call_args.args[2][0])

    def test_first_coin(self):
        self.set_up("plisio")
        ref = short("plisio")
        self.desk(f"ym:{ref}:USDT_TRX:{gateways.one(self.c, 'plisio').version}")
        self.quote("plisio")
        self.assertEqual(self.bank.order["currency"], "USDT_TRX")
        self.desk(f"ym:{ref}:-:{gateways.one(self.c, 'plisio').version}")
        self.quote("plisio")
        self.assertNotIn("currency", self.bank.order)

    def test_dollar_price_at_the_gateway(self):
        self.set_up("plisio")
        self.desk(text="2.5", told="#pusd_" + short("p"))
        self.quote("plisio")
        self.assertEqual(self.bank.order["source_amount"], "2.50")

    def test_keys_stay_here(self):
        self.set_up("zarinpal")
        row = self.c.execute("SELECT * FROM resource WHERE kind='gateway'").fetchone()
        self.desk(text="0123456789abcdef", told="#gkey_" + short("zarinpal"))
        shown = self.desk("ye:" + short("zarinpal"))[0]
        self.assertIn("…cdef", shown)
        self.assertNotIn("bcdef", shown)
        self.assertEqual(gateways.opened(gateways.Gate(**json.loads(row["body"]))), {"merchant": "m-1"})


for name in [n for n in dir(base.Care) if n.startswith("test_")]:
    if name not in vars(Gates):
        setattr(Gates, name, None)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Gates)


if __name__ == "__main__":
    unittest.main()
