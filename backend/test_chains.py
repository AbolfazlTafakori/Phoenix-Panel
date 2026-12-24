import base64, json, os, secrets, tempfile, unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

tmp = tempfile.TemporaryDirectory()
url = os.getenv("PV_TEST_URL")
if url:
    schema = "test_" + secrets.token_hex(8)
    with create_engine(url).begin() as c:
        c.exec_driver_sql("CREATE SCHEMA " + schema)
    url += "?options=-csearch_path%3D" + schema
os.environ.update(DATABASE_URL=url or "sqlite:///" + tmp.name + "/db", PV_ORIGIN="https://testserver",
                  PV_KEY=Fernet.generate_key().decode())
command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import access as a, chains, integrations, salesbot, shop, worker

TRON, BSC = chains.USDT_TRON, "0x" + "ab" * 20
TON = "UQAxuz3Uvlk32WnQz-DIXMZbrhkPUb-0CGC0g0IpAMbklYbE"
RAW = "0:31BB3DD4BE5937D969D0CFE0C85CC65BAE190F51BFB40860B483422900C6E495"
TX = "ab" * 32
HUGE = {"USDT": 291025, "TRX": 82400, "BNB": 130625530, "GRAM": 211000}


def replies(**by_path):
    """chains.ask answered from {part of the address or rpc method: reply}."""
    def ask(url, body=None, params=None):
        name = (body or {}).get("method") or url.rsplit("/", 1)[-1]
        reply = by_path[name]
        if isinstance(reply, Exception):
            raise reply
        return {"result": reply} if (body or {}).get("method") else reply
    return patch.multiple(chains, ask=ask), patch("chains.time.sleep")


class Reading(unittest.TestCase):
    def check(self, coin, address, units, at, **by_path):
        one, two = replies(**by_path)
        with one, two:
            return chains.confirm(coin, address, chains.reference(coin, TX), units, at - 60, at + 60)

    def test_address(self):
        self.assertEqual(chains.account("tron", TRON), "a614f803b6fd780986a42c78ec9c7f77e6ded13c")
        self.assertEqual(chains.account("ton", TON), RAW)
        for chain, bad in [("tron", TRON[:-1] + "u"), ("tron", BSC), ("bsc", TRON), ("bsc", "0x12"), ("bsc", "0x" + "0" * 40),
                           ("ton", TON[:-1] + "F"), ("ton", TRON), ("ton", ""), ("tron", ""), ("tron", "خ" * 34)]:
            with self.assertRaises(ValueError, msg=bad):
                chains.account(chain, bad)

    def test_reference(self):
        b64 = base64.b64encode(bytes.fromhex("fb" * 32)).decode()
        for coin, text, out in [
            ("trx", "https://tronscan.org/#/transaction/" + TX.upper(), TX), ("bnb", TX, "0x" + TX),
            ("usdt-bsc", "https://bscscan.com/tx/0x" + TX + "#eventlog", "0x" + TX),
            ("gram", b64, "fb" * 32), ("gram", "https://tonviewer.com/transaction/" + b64.replace("+", "-").replace("/", "_"), "fb" * 32),
            ("trx", b64, None), ("trx", TX + "0", None), ("bnb", BSC, None), ("gram", "سلام", None)]:
            self.assertEqual(chains.reference(coin, text), out, text)

    def test_tron(self):
        word = lambda n: f"{n:064x}"
        def info(contract="a614f803b6fd780986a42c78ec9c7f77e6ded13c", to=chains.tron_hex(TRON), result="SUCCESS"):
            return dict(id=TX, blockTimeStamp=5_000_000, receipt={"result": result}, log=[
                dict(address=contract, topics=[chains.TRANSFER, word(1), to.rjust(64, "0")], data=word(6500123))])
        self.assertEqual(self.check("usdt-tron", TRON, "6.500123", 5000, gettransactioninfobyid=info()), TX)
        for bad in (info("11" * 20), info(to="22" * 20), info(result="OUT_OF_ENERGY")):
            with self.assertRaises(chains.Mismatch):
                self.check("usdt-tron", TRON, "6.500123", 5000, gettransactioninfobyid=bad)
        with self.assertRaises(chains.Mismatch):
            self.check("usdt-tron", TRON, "6.5", 5000, gettransactioninfobyid=info())
        with self.assertRaises(chains.Mismatch):
            self.check("usdt-tron", TRON, "6.500123", 9000, gettransactioninfobyid=info())
        with self.assertRaises(chains.Waiting):
            self.check("usdt-tron", TRON, "6.500123", 5000, gettransactioninfobyid={})
        tx = lambda ret: dict(txID=TX, ret=[{"contractRet": ret}], raw_data={"contract": [{"type": "TransferContract", "parameter": {
            "value": {"to_address": "41" + chains.tron_hex(TRON), "amount": 2_000_001}}}]})
        self.assertEqual(self.check("trx", TRON, "2.000001", 5000, gettransactioninfobyid=info(), gettransactionbyid=tx("SUCCESS")), TX)
        with self.assertRaises(chains.Mismatch):
            self.check("trx", TRON, "2.000001", 5000, gettransactioninfobyid=info(), gettransactionbyid=tx("REVERT"))

    def test_bsc(self):
        def nodes(status="0x1", contract=chains.USDT_BSC, final=100, value=0, to=BSC):
            receipt = dict(status=status, blockNumber=hex(90), blockHash="h", logs=[dict(
                address=contract, topics=["0x" + chains.TRANSFER, "0x" + "0" * 64, "0x" + BSC[2:].rjust(64, "0")], data=hex(1234 * 10**15))])
            # One reply serves both the final block and the transaction's own.
            return dict(eth_getTransactionReceipt=receipt, eth_getBlockByNumber=dict(number=hex(final), hash="h", timestamp=hex(5000)),
                        eth_getTransactionByHash=dict(to=to, value=hex(value)))
        self.assertEqual(self.check("usdt-bsc", BSC, "1.234", 5000, **nodes()), "0x" + TX)
        self.assertEqual(self.check("bnb", BSC, "0.012345", 5000, **nodes(value=12345 * 10**12)), "0x" + TX)
        for bad in (nodes(status="0x0"), nodes(contract="0x" + "11" * 20)):
            with self.assertRaises(chains.Mismatch):
                self.check("usdt-bsc", BSC, "1.234", 5000, **bad)
        with self.assertRaises(chains.Mismatch):
            self.check("bnb", BSC, "0.012345", 5000, **nodes(value=12345 * 10**12, to="0x" + "11" * 20))
        with self.assertRaises(chains.Waiting):
            self.check("usdt-bsc", BSC, "1.234", 5000, **nodes(final=80))

    def test_ton(self):
        own = base64.b64encode(bytes([7] * 32)).decode()
        def tx(**change):
            msg = dict(source="0:1", value="1500000000", bounced=False)
            return dict(dict(account=RAW, hash=own, now=5000, in_msg=msg, description={"aborted": False}), **change)
        trace = lambda *t: {"traces": [dict(trace_id="T", is_incomplete=False, start_utime=4999, end_utime=5001,
                                            transactions={str(i): x for i, x in enumerate(t)})]}
        self.assertEqual(self.check("gram", TON, "1.5", 5000, traces=trace(tx())), "07" * 32)
        for bad in (tx(account="0:2"), tx(description={"aborted": True}), tx(in_msg=dict(source=None, value=None))):
            with self.assertRaises(chains.Mismatch):
                self.check("gram", TON, "1.5", 5000, traces=trace(bad))
        row = dict(trace_id="T", transaction_aborted=False, jetton_master=chains.USDT_TON, amount="3001000", transaction_now=5000, transaction_hash=own)
        self.assertEqual(self.check("usdt-ton", TON, "3.001", 5000, traces=trace(), transfers={"jetton_transfers": [row]}), "07" * 32)
        for change in (dict(trace_id="U"), dict(jetton_master="0:FF"), dict(transaction_aborted=True)):
            with self.assertRaises(chains.Mismatch):
                self.check("usdt-ton", TON, "3.001", 5000, traces=trace(), transfers={"jetton_transfers": [dict(row, **change)]})
        with self.assertRaises(chains.Waiting):
            self.check("gram", TON, "1.5", 5000, traces={"traces": []})
        # One transfer among several is known by its own id.
        two = tx(hash=base64.b64encode(bytes([8] * 32)).decode(), in_msg=dict(source="0:1", value="1600000000", bounced=False))
        self.assertEqual(self.check("gram", TON, "1.6", 5000, traces=trace(tx(), two)), "08" * 32)

    def test_prices(self):
        one, two = {"USDT": Decimal(100000), "TRX": Decimal(80000)}, {"USDT": Decimal(99000), "TRX": Decimal(40000)}
        with patch("chains.nobitex", return_value=one), patch("chains.wallex", return_value=two):
            self.assertEqual(chains.prices(), {"USDT": 99000})
        with patch("chains.nobitex", side_effect=chains.Waiting()), patch("chains.wallex", return_value=one):
            self.assertEqual(chains.prices(), {"USDT": 100000, "TRX": 80000})


class Paying(unittest.TestCase):
    def test_order(self):
        make = lambda: TestClient(a.app, base_url=a.ORIGIN, headers={"origin": a.ORIGIN, "x-pv": "1"})
        admin, user = make(), make()
        password = secrets.token_urlsafe(24)
        with a.conn(True) as c:
            a.create(c, a.Signup(username="owner", fullName="Site owner", password=password), "", a.hasher.hash(password), True)
            uid = a.create(c, a.Signup(username="buyer", fullName="Site buyer", password=password), "", a.hasher.hash(password))
            c.execute("UPDATE member SET status='approved'")
            uid = c.execute("SELECT id FROM member WHERE username='buyer'").fetchone()[0]
        for client, name in ((admin, "owner"), (user, "buyer")):
            self.assertEqual(client.post("/account/login", json=dict(username=name, password=password)).status_code, 200)

        def post(client, path, code=200, **body):
            r = client.post(path, json=body)
            self.assertEqual(r.status_code, code, r.text)
            return r.json()

        save = lambda code=200, **body: post(admin, "/api/v1/admin/resources", code, **body)
        save(kind="plan", id="p", title="پلن", category="config", price=400000, days=30, gb=10, version=0)
        wallet = dict(kind="crypto", id="w", title="x", coin="usdt-tron", destination=TRON, live=True, verify=True, markup=2, version=0)
        with patch("chains.prices", return_value={}):
            save(409, **wallet)
        with patch("chains.prices", return_value=HUGE):
            self.assertIn("TRC20", save(409, **dict(wallet, destination=BSC))["detail"])
            save(409, **dict(wallet, coin="doge"))
            save(**wallet)
            save(**dict(wallet, id="g", coin="gram", destination=TON, verify=False, markup=0))
        shown = {p["id"]: p for p in user.get("/api/v1/data").json()["products"] if p["kind"] == "crypto"}
        self.assertEqual((shown["w"]["rate"], shown["w"]["title"], shown["w"]["asset"], shown["w"]["symbol"]), (285204, "تتر", TRON, "USDT"))
        with a.conn() as c:
            rows = salesbot.methods(c, "{}")
        self.assertEqual([[b[0] for b in r] for r in rows][-1], ["💵 USDT · TRC20", "💠 GRAM · TON"])

        def buy(code=200, dest="w"):
            return post(user, "/api/v1/quotes", code, plan="p", rules="1", method="crypto", destination=dest, idem=secrets.token_hex(16))

        def send(o, tracking, code=200):
            r = user.post("/api/v1/proof", files={"id": (None, o["id"]), "tracking": (None, tracking)})
            self.assertEqual(r.status_code, code, r.text)
            return r.json()

        def state(o):
            with a.conn() as c:
                return c.execute("SELECT * FROM sale WHERE id=?", (o["id"],)).fetchone()

        first = buy()
        units = Decimal(first["invoice"]["units"])
        base = Decimal("1.403")  # 400,000 / 285,204, rounded up
        self.assertTrue(base < units <= base + Decimal("0.099"), units)
        self.assertEqual(units.as_tuple().exponent, -3)
        # Every ending but one is in use: the next order gets exactly that one.
        with a.conn(True) as c:
            snap = json.loads(state(first)["snapshot"])
            c.execute("DELETE FROM sale WHERE id=?", (first["id"],))
            free = base + Decimal("0.042")
            for i in range(1, 100):
                if i != 42:
                    snap["units"] = str(base + Decimal(i) / 1000)
                    c.execute("INSERT INTO sale(id,uid,method,amount,snapshot,state,delivery,created,expires,idem,request_hash) VALUES(?,?,'crypto',1,?,'expired','pending',?,0,?,'h')",
                              (f"old{i}", uid, json.dumps(snap), a.now(), f"i{i}"))
        one = buy()
        self.assertEqual(Decimal(one["invoice"]["units"]), free)
        with a.conn(True) as c:
            c.execute("DELETE FROM sale WHERE id LIKE ?", ("old%",))
            c.execute("UPDATE crypto_rate SET price=price*2")
        self.assertEqual(json.loads(state(one)["snapshot"])["units"], one["invoice"]["units"])
        send(one, "not a transaction", 409)
        # Late in telling, but the chain says it was paid in time.
        with a.conn(True) as c:
            c.execute("UPDATE sale SET expires=?,state='expired' WHERE id=?", (a.now() - 10, one["id"]))
            c.execute("DELETE FROM jobs")
        self.assertTrue(send(one, "https://tronscan.org/#/transaction/" + TX)["checking"])
        with patch("chains.confirm", side_effect=chains.Waiting("نه هنوز")):
            for _ in range(6):  # Waiting is no failure, however often.
                job = worker.claim()
                self.assertEqual(job["kind"], "observer")
                worker.run(job)
                with a.conn(True) as c:
                    row = c.execute("SELECT state,attempts FROM jobs WHERE id=?", (job["id"],)).fetchone()
                    self.assertEqual((row["state"], row["attempts"]), ("ready", 0))
                    c.execute("UPDATE jobs SET due=0")
            self.assertEqual(state(one)["state"], "pending_review")
        with patch("chains.confirm", return_value=TX) as confirm:
            worker.run(worker.claim())
        self.assertEqual(confirm.call_args.args[:4], ("usdt-tron", TRON, TX, one["invoice"]["units"]))
        self.assertEqual((state(one)["state"], state(one)["review_required"]), ("approved", 0))

        def settle_with(effect, tracking):
            o = buy()
            send(o, tracking)
            with a.conn(True) as c:
                c.execute("UPDATE jobs SET state='done' WHERE id<>?", ("observer/" + o["id"],))
            with patch("chains.confirm", **effect):
                worker.run(worker.claim())
            return o, state(o)

        two = buy()
        send(two, TX, 409)  # The same transaction, for a second order.
        with a.conn(True) as c:
            c.execute("UPDATE sale SET state='expired' WHERE id=?", (two["id"],))
        o, row = settle_with(dict(side_effect=chains.Mismatch("کم است")), "cd" * 32)
        self.assertEqual((row["state"], row["review_required"], row["reason"]), ("pending_review", 1, "کم است"))
        post(admin, "/api/v1/admin/orders/" + o["id"], 409, action="approve")
        post(admin, "/api/v1/admin/orders/" + o["id"], action="approve", reconciled=True)
        o, row = settle_with(dict(return_value=TX), "ce" * 32)  # Another name of a used transaction.
        self.assertEqual((row["state"], row["review_required"]), ("pending_review", 1))
        o = buy()
        send(o, "cf" * 32)
        with a.conn(True) as c:
            c.execute("UPDATE jobs SET state='done' WHERE id<>?", ("observer/" + o["id"],))
            c.execute("UPDATE jobs SET body=? WHERE id=?", (json.dumps(dict(id=o["id"], adapter="chain", at=a.now() - 7200)), "observer/" + o["id"]))
        with patch("chains.confirm", side_effect=RuntimeError()):
            worker.run(worker.claim())
        self.assertEqual((state(o)["state"], state(o)["review_required"]), ("pending_review", 1))
        # A restored backup has the order but not its job.
        lost = buy()
        send(lost, "da" * 32)
        with a.conn(True) as c:
            c.execute("DELETE FROM jobs")
            integrations.resume(c)
            integrations.resume(c)
            self.assertEqual([r["id"] for r in c.execute("SELECT id FROM jobs")], ["observer/" + lost["id"]])
        # An old price sells nothing.
        with a.conn(True) as c:
            c.execute("UPDATE crypto_rate SET at=at-1000")
            self.assertEqual(salesbot.methods(c, "{}"), [])
        self.assertEqual([p for p in user.get("/api/v1/data").json()["products"] if p["kind"] == "crypto"], [])
        buy(409)
        buy(409, "g")
        with patch("chains.prices", return_value=HUGE):
            chains.asked = 0
            chains.refresh()
        buy()


if __name__ == "__main__":
    unittest.main()
