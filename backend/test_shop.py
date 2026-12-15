import io, os, tempfile, secrets, unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from PIL import Image
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine

tmp = tempfile.TemporaryDirectory()
url = os.getenv("PV_TEST_URL")
schema = "test_" + secrets.token_hex(8)
if url:
    db = create_engine(url)
    with db.begin() as c:
        c.exec_driver_sql("CREATE SCHEMA " + schema)
    url += "?options=-csearch_path%3D" + schema
os.environ.update(
    DATABASE_URL=url or "sqlite:///" + tmp.name + "/db",
    PV_ORIGIN="https://testserver",
    PV_KEY=Fernet.generate_key().decode(),
)
command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import access as a
import shop


def browser():
    return TestClient(
        a.app, base_url=a.ORIGIN, headers={"origin": a.ORIGIN, "x-pv": "1"}
    )


class Sale(unittest.TestCase):
    def test_purchase(self):
        admin, user, other = browser(), browser(), browser()
        password = secrets.token_urlsafe(24)
        with a.conn(True) as c:
            a.create(
                c,
                a.Signup(username="owner", fullName="Site owner", password=password),
                "",
                a.hasher.hash(password),
                True,
            )

        def post(client, path, code=200, **body):
            if path == "/api/v1/admin/resources" and "version" not in body:
                products = client.get("/api/v1/data").json()["products"]
                body["version"] = next(
                    (
                        r.get("version", 0)
                        for r in products
                        if r.get("kind") == body["kind"] and r.get("id") == body["id"]
                    ),
                    0,
                )
            r = client.post(path, json=body)
            self.assertEqual(r.status_code, code, r.text)
            return r.json()

        post(admin, "/account/login", username="owner", password=password)
        for i, b in enumerate((user, other)):
            credentials = dict(username="user" + str(i), password=password)
            post(
                b,
                "/account/register",
                fullName="Test user",
                handle="@TestAccount",
                **credentials,
            )
            self.assertEqual(b.get("/api/v1/data").status_code, 403)
            uid = admin.get("/admin/requests").json()[0]["id"]
            post(
                admin, "/admin/decision", uid=uid, status="approved", previous="pending"
            )
            self.assertEqual(b.get("/api/v1/data").status_code, 403)
            post(b, "/account/login", **credentials)
        for kind, id, values in [
            ("plan", "cp-32", dict(price=390000, gb=90)),
            ("coupon", "save", dict(percent=20)),
            ("card", "test", dict(destination="invalid")),
        ]:
            post(admin, "/api/v1/admin/resources", kind=kind, id=id, title=id, **values)
        q = dict(
            plan="cp-32",
            coupon="save",
            rules="1",
            method="card",
            destination="test",
            idem=secrets.token_hex(16),
        )
        post(user, "/api/v1/quotes", 422, amount=1, **q)
        with patch.object(shop, "extra", return_value=270):
            order = post(user, "/api/v1/quotes", **q)
        self.assertEqual(order["amount"], 312270)
        self.assertEqual(post(user, "/api/v1/quotes", **q), order)
        id = order["id"]
        proof = dict(id=id, tracking="test-123", last4="1234")
        buf = io.BytesIO()
        Image.effect_noise((600, 600), 80).save(buf, "PNG")
        self.assertGreater(len(buf.getvalue()), 65536)
        for b, data, expected in [
            (user, b"fake", 422),
            (other, buf.getvalue(), 409),
            (user, buf.getvalue(), 200),
        ]:
            r = b.post(
                "/api/v1/proof",
                data=proof,
                files={"file": ("a.png", data, "image/png")},
            )
            self.assertEqual(r.status_code, expected, r.text)
        self.assertEqual(other.get("/api/v1/proof/" + id).status_code, 404)
        path = "/api/v1/admin/orders/" + id
        post(other, path, 403, action="approve")
        post(admin, path, action="approve")
        self.assertFalse(user.get("/api/v1/data").json()["services"])
        post(admin, path, action="deliver", credential="test-secret")
        post(admin, path, 409, action="deliver", credential="test-secret")
        shop_db = __import__("database").engine
        shop_db.dispose()
        result = user.get("/api/v1/data")
        self.assertNotIn("test-secret", result.text)
        sid = result.json()["services"][0]["id"]
        link = "/api/v1/services/" + sid + "/secret"
        self.assertEqual(other.get(link).status_code, 403)
        self.assertEqual(user.get(link).json()["value"], "test-secret")
        self.assertTrue(
            user.get(link + "?qr=true").content.startswith(
                b"\\x89PNG".decode("unicode_escape").encode("latin1")
            )
        )
        uid = result.json()["orders"][0]["uid"]
        post(
            admin,
            "/api/v1/admin/credit",
            uid=uid,
            delta=390000,
            reason="test",
            idem=secrets.token_hex(12),
        )
        with a.conn(True) as c:
            c.execute(
                "UPDATE service SET ends=?,used=? WHERE id=?",
                (shop.now() + 864000, 20 * 10**9, sid),
            )
        body = dict(
            plan="cp-32",
            rules="1",
            method="wallet",
            service=sid,
            idem=secrets.token_hex(12),
        )
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(2) as pool:
            responses = list(
                pool.map(
                    lambda i: user.post(
                        "/api/v1/quotes", json=dict(body, idem=body["idem"] + str(i))
                    ),
                    range(2),
                )
            )
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        win = next(r.json() for r in responses if r.status_code == 200)
        post(admin, "/api/v1/admin/orders/" + win["id"], action="deliver")
        service = user.get("/api/v1/data").json()["services"][0]
        self.assertEqual(
            (service["id"], service["capacity"], service["used"]),
            (sid, 180 * 10**9, 20 * 10**9),
        )
        report = admin.get("/api/v1/admin/report").json()
        self.assertEqual(sum(r["amount"] for r in report["current"]), 702270)
        self.assertEqual(report["members"]["approved"], 2)
        preview = post(admin, "/api/v1/admin/preview", days=1, gb=2, reason="test")
        self.assertEqual(preview["count"], 1)
        for _ in range(2):
            self.assertTrue(
                post(admin, "/api/v1/admin/compensate/" + preview["id"])[sid]
            )
        self.assertEqual(
            user.get("/api/v1/data").json()["services"][0]["capacity"], 182 * 10**9
        )
        post(
            admin,
            "/api/v1/admin/resources",
            kind="plan",
            id="panel",
            title="panel",
            category="config",
            price=0,
        )
        free = dict(
            plan="panel", rules="1", method="wallet", idem=secrets.token_hex(16)
        )
        panel = post(user, "/api/v1/quotes", **free)
        self.assertEqual(panel["state"], "approved")
        post(
            admin,
            "/api/v1/admin/orders/" + panel["id"],
            action="deliver",
            credential="test-panel",
        )
        post(admin,"/api/v1/admin/resources",kind="plan",id="volume",title="2 TB",category="panel",
             price=0,gb=2048,days=0,user_limit=0)
        post(user,"/api/v1/quotes",409,**dict(free,plan="volume",idem=secrets.token_hex(16)))
        post(user, "/api/v1/quotes", 409, **dict(free, plan="cp-32"))
        post(
            admin,
            "/api/v1/admin/resources",
            kind="crypto",
            id="coin",
            title="USDT",
            network="TRON",
            price=60000,
            destination="test-address",
        )
        crypto = dict(
            plan="cp-32",
            rules="1",
            method="crypto",
            destination="coin",
            idem=secrets.token_hex(16),
        )
        coin = post(user, "/api/v1/quotes", **crypto)
        self.assertEqual(coin["invoice"]["units"], "6.500000")
        for i in range(2):
            r = user.post(
                "/api/v1/proof",
                data={"id": coin["id"], "tracking": "txid"},
                files={"unused": (None, "")},
            )
            self.assertEqual(r.status_code, 200 if i == 0 else 409)
            if not i:
                path = "/api/v1/admin/orders/" + coin["id"]
                post(admin, path, 409, action="reject")
                post(admin, path, action="reject", reason="invalid")
                coin = post(
                    user, "/api/v1/quotes", **dict(crypto, idem=secrets.token_hex(16))
                )
        # --- Resid payment gateway ---
        import resid
        from unittest.mock import patch as _patch
        os.environ.update(RESID_API_BASE="https://resid.test", RESID_API_ID="mid",
                          RESID_API_SECRET="msec", RESID_WEBHOOK_SECRET="whsec")
        with _patch.object(resid, "create_payment", return_value={
                "id": "pl_1", "url": "https://resid.test/p/pl_1", "total_amount_rial": 3900000}):
            gq = post(user, "/api/v1/quotes", plan="cp-32", rules="1", method="gateway",
                      idem=secrets.token_hex(16))
        self.assertEqual(gq["state"], "quoted")
        self.assertEqual(gq["invoice"]["gateway"]["url"], "https://resid.test/p/pl_1")
        import hmac as _hm, hashlib as _ha, time as _tm, json as _js

        def hook(body, sig=None, delivery="d1"):
            raw = _js.dumps(body).encode()
            ts = str(int(_tm.time()))
            good = "sha256=" + _hm.new(b"whsec", ts.encode() + b"." + raw, _ha.sha256).hexdigest()
            return user.post("/pay/resid", content=raw, headers={
                "content-type": "application/json", "x-resid-timestamp": ts,
                "x-resid-signature": sig or good, "x-resid-delivery-id": delivery})
        paid = {"id": "ev1", "event": "payment_link.paid", "data": {
            "payment_link_id": "pl_1", "order_ref": gq["id"], "total_rial": 3900000}}
        self.assertEqual(hook(paid, sig="sha256=deadbeef").status_code, 403)
        self.assertEqual(hook(paid).status_code, 200)
        with a.conn() as c:
            self.assertEqual(c.execute("SELECT state FROM sale WHERE id=?",
                                       (gq["id"],)).fetchone()[0], "approved")
        self.assertEqual(hook(paid).status_code, 200)  # replay ignored
        post(
            admin,
            "/api/v1/admin/resources",
            kind="coupon",
            id="free",
            title="free",
            percent=100,
            limit=1,
        )

        def redeem(client):
            return client.post(
                "/api/v1/quotes",
                json=dict(q, coupon="free", idem=secrets.token_hex(16)),
            )

        with ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(redeem, (user, other)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        self.assertEqual(
            next(r.json() for r in responses if r.status_code == 200)["amount"], 0
        )
        for client in (user, other):
            self.assertEqual(client.get("/ui/owner.js").status_code, 403)
            self.assertEqual(client.get("/ui/reports.js").status_code, 403)
        post(
            admin,
            "/api/v1/admin/resources",
            kind="settings",
            id="main",
            title="pause",
            sales=False,
        )
        post(user, "/api/v1/quotes", 409, **dict(free, idem=secrets.token_hex(16)))
        self.assertEqual(user.get(link).status_code, 200)
        post(
            admin,
            "/api/v1/admin/resources",
            kind="settings",
            id="main",
            title="automatic",
            auto=True,
        )
        post(admin, "/api/v1/admin/stock", plan="panel", credential="test-stock")
        post(admin, "/api/v1/admin/stock", 409, plan="panel", credential="test-stock")
        auto = post(user, "/api/v1/quotes", **dict(free, idem=secrets.token_hex(16)))
        self.assertEqual(auto["delivery"], "delivered")
        self.assertEqual(
            user.get("/api/v1/services/" + auto["service_id"] + "/secret").json()[
                "value"
            ],
            "test-stock",
        )
        self.assertEqual(
            post(user, "/api/v1/quotes", **dict(free, idem=secrets.token_hex(16)))[
                "delivery"
            ],
            "pending",
        )
        post(
            admin,
            "/api/v1/admin/orders/" + win["id"],
            409,
            action="revoke",
            reason="old",
            reconciled=True,
            refund=True,
        )
        tx = post(user, "/api/v1/quotes", **dict(crypto, idem=secrets.token_hex(16)))
        self.assertEqual(
            user.get("/api/v1/quotes/" + tx["id"] + "/qr").status_code, 200
        )
        with a.conn(True) as c:
            c.execute("UPDATE sale SET expires=0 WHERE id=?", (tx["id"],))
        submitted = user.post(
            "/api/v1/proof",
            files={"id": (None, tx["id"]), "tracking": (None, "late-transaction")},
        )
        self.assertTrue(submitted.json()["late"])
        late = "/api/v1/admin/orders/" + tx["id"]
        post(admin, late, 409, action="approve")
        post(
            admin, late, action="approve", reconciled=True, private_note="internal-only"
        )
        self.assertNotIn("internal-only", user.get("/api/v1/data").text)
        post(admin, late, action="revoke", reason="refund", refund=True)
        post(admin, late, 409, action="revoke", reason="refund", refund=True)
        self.assertEqual(user.get("/api/v1/data").json()["balance"], 390000)
        post(
            admin,
            "/api/v1/admin/orders/" + auto["id"],
            action="revoke",
            reason="stop",
            reconciled=True,
        )
        self.assertEqual(
            user.get("/api/v1/services/" + auto["service_id"] + "/secret").status_code,
            409,
        )
        schedule = post(admin, "/api/v1/admin/schedule", mode="weekly", weekday=6)
        self.assertEqual(len(schedule["slots"]), 3)
        post(admin, "/api/v1/admin/schedule?commit=true", mode="weekly", weekday=6)
        post(admin, "/api/v1/admin/schedule?commit=true", 409, mode="daily")
        post(
            admin,
            "/api/v1/admin/resources",
            409,
            kind="settings",
            title="stale",
            id="main",
            version=0,
        )
        import archive

        os.environ["PV_BACKUP_KEY"] = Fernet.generate_key().decode()
        blob = archive.dump()
        if os.getenv("PV_TEST_URL"):
            counts = archive.verify_postgres(blob, os.environ["PV_TEST_URL"])
            self.assertEqual(counts["ledger"], 3)
            self.assertEqual(counts["member"], 3)
        restored = archive.verify(blob, tmp.name)
        import sqlite3

        check = sqlite3.connect(restored)
        self.assertEqual(check.execute("SELECT COUNT(*) FROM ledger").fetchone()[0], 3)
        self.assertEqual(
            check.execute(
                "SELECT COUNT(*) FROM proof WHERE image IS NOT NULL"
            ).fetchone()[0],
            1,
        )
        check.close()
        # Owner can download a full backup and a migration bundle from the panel.
        got = admin.get("/api/v1/admin/backup/download")
        self.assertEqual(got.status_code, 200)
        self.assertEqual(set(archive.read(got.content)), set(archive.tables))
        mig = admin.get("/api/v1/admin/backup/migration")
        self.assertEqual(mig.status_code, 200)
        import tarfile as _tf, io as _io
        with _tf.open(fileobj=_io.BytesIO(mig.content)) as tar:
            self.assertEqual(set(tar.getnames()), {"backup.pv", "keys.env"})
        # Panel restore is owner-password gated (wrong password is rejected and
        # changes nothing).
        rr = admin.post("/api/v1/admin/backup/restore",
                        data={"password": "wrong-password"},
                        files={"file": ("backup.pv", got.content, "application/octet-stream")})
        self.assertEqual(rr.status_code, 401)
        preview = "/api/v1/admin/receipts/preview"
        cleanup = "/api/v1/admin/receipts/cleanup"
        self.assertEqual(post(admin, preview, days=365)["count"], 0)
        with a.conn(True) as c:
            c.execute("UPDATE sale SET created=0 WHERE id=?", (id,))
        planned = post(admin, preview, days=365)
        self.assertEqual(planned.pop("count"), 1)
        post(admin, cleanup, 401, days=365, password="invalid-password", **planned)
        self.assertEqual(user.get("/api/v1/proof/" + id).status_code, 200)
        post(admin, cleanup, days=365, password=password, **planned)
        self.assertEqual(user.get("/api/v1/proof/" + id).status_code, 404)
        self.assertEqual(user.get("/api/v1/data").json()["balance"], 390000)
        import worker
        from providers import Transfer
        from decimal import Decimal
        from unittest.mock import Mock
        with patch.dict(os.environ,PV_PROVIDER="example",PV_OBSERVER="example"),patch("integrations.adapter") as factory:
            provider,observer=Mock(),Mock()
            factory.side_effect=lambda kind,name:provider if kind=="provider" else observer
            post(admin,"/api/v1/admin/resources",kind="settings",id="main",title="خودکار",auto=True,observe=True)
            post(admin,"/api/v1/admin/resources",kind="crypto",id="coin",title="تست",price=60000,network="TRON",destination="test-address",asset="test-contract",confirmations=12)
            purchase=post(user,"/api/v1/quotes",**dict(crypto,idem=secrets.token_hex(16)))
            reference="test-observed"
            submitted=user.post("/api/v1/proof",files={"id":(None,purchase["id"]),"tracking":(None,reference)})
            self.assertEqual(submitted.status_code,200)
            observer.lookup.return_value=Transfer(reference,"TRON","test-contract","test-address",Decimal("6.500000"),12,True)
            job=worker.claim()
            self.assertEqual(job["kind"],"observer")
            worker.run(job)
            job=worker.claim()
            self.assertEqual(job["kind"],"provider")
            provider.provision.side_effect=TimeoutError()
            provider.reconcile.return_value={"confirmed":True,"order_id":purchase["id"],"external_id":"service-1","credential":"test-delivered"}
            worker.run(job)
            provider.provision.assert_called_once()
            provider.reconcile.assert_called_once_with(purchase["id"])
            result=user.get("/api/v1/data").json()
            fulfilled=next(r for r in result["orders"] if r["id"]==purchase["id"])
            self.assertEqual(fulfilled["delivery"],"delivered")
            self.assertEqual(user.get("/api/v1/services/"+fulfilled["service_id"]+"/secret").json()["value"],"test-delivered")
            self.assertIsNone(worker.claim())
            unknown=post(user,"/api/v1/quotes",**dict(free,idem=secrets.token_hex(16)))
            provider.reconcile.return_value={}
            worker.run(worker.claim())
            order=next(r for r in user.get("/api/v1/data").json()["orders"] if r["id"]==unknown["id"])
            self.assertEqual(order["delivery"],"needs_review")
            self.assertIsNone(order["service_id"])
        import wui
        import httpx
        remote = {}
        requests = []
        reseller = {}
        # W-UI decodes request bodies with DisallowUnknownFields, so a field the
        # handler does not define is a 400. These mirror the real client structs
        # so a stray field (e.g. "enabled" on a client PATCH) fails loudly here.
        client_create_fields = {"handTo","name","note","group","groups","telegramId",
            "baleId","interfaceId","interfaceIds","quotaBytes","expiresAt","deviceLimit",
            "rateBitsPerSec","resetCycle","startOnFirstUse","durationDays","historical",
            "subId","enabled","openvpnUsername","openvpnPassword","openvpnUsers","deviceNames"}
        client_update_fields = {"handTo","name","note","group","groups","telegramId",
            "baleId","quotaBytes","expiresAt","deviceLimit","rateBitsPerSec","resetCycle",
            "status","subId","openvpnUsername","openvpnPassword","openvpnUsers",
            "startOnFirstUse","durationDays","interfaceIds"}
        def client_view(r):
            # W-UI derives the status from quota and expiry on every read.
            v = dict(r)
            used, quota = int(v.get("usedBytes", 0)), int(v.get("quotaBytes", 0))
            if v.get("status") != "disabled":
                v["status"] = "exhausted" if quota and used >= quota else "active"
            return v
        def respond(req):
            import json
            route = req.url.path.split("/api/")[1]
            if route == "auth/login":
                return httpx.Response(200, json={"token":"test-session","admin":{
                    "role":"admin","managesResellers":True,"users":0}},headers={"set-cookie":"binding=test; Path=/"})
            if route == "operator/servers" and req.headers.get("Authorization") == "Bearer test-session":
                return httpx.Response(200, json=[{"id":7}])
            if route.startswith("admins"):
                self.assertEqual(req.headers["Authorization"], "Bearer test-session")
                self.assertIn("binding=test", req.headers["cookie"])
                if req.method == "POST":
                    reseller.update(json.loads(req.content), id=31, usedBytes=0)
                    self.assertEqual(reseller["role"], "reseller")
                    self.assertEqual(reseller["interfaceIds"], [7])
                    self.assertEqual(reseller["clientLimit"], 0)
                    self.assertIsNone(reseller["expiresAt"])
                    self.assertEqual(reseller["userMode"], "open")
                    self.assertEqual(reseller["groupName"], "reseller:"+reseller["username"])
                if req.method == "PATCH":
                    update = json.loads(req.content)
                    self.assertLessEqual(set(update),
                        {"note","quotaBytes","clientLimit","expiresAt","enabled"})
                    reseller.update(update)
                value = {"items": [reseller] if reseller else []} if route == "admins" and req.method == "GET" else reseller
                return httpx.Response(200, json=value)
            self.assertEqual(req.headers["Authorization"], "Bearer wuo_local_test")
            self.assertTrue(req.url.path.startswith("/admin-path/api/"))
            path = req.url.path.split("/api/")[1]
            requests.append((req.method, path))
            if path == "operator/servers":
                value = [{"id": 7, "name": "local", "status": "up"},
                         {"id": 9, "name": "edge", "status": "up"}]
            elif path == "clients" and req.method == "POST":
                body = __import__("json").loads(req.content)
                self.assertLessEqual(set(body), client_create_fields)
                remote.update(body, id=17, usedBytes=remote.get("usedBytes", 0),
                              status="active")
                self.assertEqual(remote["interfaceIds"], [7, 9])
                value = client_view(remote)
            elif path == "clients/17/subscription":
                value = {"enabled": True, "link": "https://example.invalid/subscribe/test"}
            elif path == "clients/17":
                if req.method == "PATCH":
                    body = __import__("json").loads(req.content)
                    self.assertLessEqual(set(body), client_update_fields)
                    remote.update(body)
                value = client_view(remote)
            else:
                self.fail(path)
            return httpx.Response(200, json=value)
        cls = wui.WUI
        transport = httpx.MockTransport(respond)
        with patch("wui.WUI", side_effect=lambda url, token:cls(url, token, transport)):
            url="https://example.invalid/admin-path/"
            endpoint="/api/v1/admin/panels"
            post(user,endpoint,403,title="test",url=url,token="wuo_local_test")
            post(admin,endpoint,409,title="test",url=url,token="wui_owner")
            panel=post(admin,endpoint,title="test",url=url,token="wuo_local_test")
            bind_url = "/api/v1/admin/panel-binding"
            post(admin, bind_url, 409, panel=panel["id"], plan="volume", tunnels=[7])
            post(admin,endpoint+"/"+panel["id"]+"/reseller-access",username="test-admin",password="test-only")
            post(admin,bind_url,panel=panel["id"],plan="volume",tunnels=[7])
            purchase=dict(free,plan="volume",idem=secrets.token_hex(16))
            placed=post(user,"/api/v1/quotes",**purchase)
            worker.run(worker.claim())
            def delivered_service(order_id):
                data=user.get("/api/v1/data").json()
                order=next(o for o in data["orders"] if o["id"]==order_id)
                self.assertEqual(order["delivery"],"delivered")
                return next(s for s in data["services"] if s["id"]==order["service_id"])
            first=delivered_service(placed["id"])
            self.assertEqual((first["ends"],first["capacity"]),(0,2*1024**4))
            post(user,"/api/v1/quotes",409,**dict(free,service=first["id"],idem=secrets.token_hex(16)))
            secret=user.get("/api/v1/services/"+first["id"]+"/secret").json()["value"]
            self.assertEqual(secret.splitlines(),[url+"login",reseller["username"],reseller["password"]])
            reseller["usedBytes"]=1024**3
            original=dict(reseller)
            again=post(user,"/api/v1/quotes",**dict(purchase,service=first["id"],idem=secrets.token_hex(16)))
            worker.run(worker.claim())
            second=delivered_service(again["id"])
            self.assertEqual(second["id"],first["id"])
            self.assertEqual((second["ends"],second["capacity"],second["used"]),(0,4*1024**4,1024**3))
            self.assertEqual(reseller,dict(original,quotaBytes=4*1024**4,note="phoenix:"+again["id"]))
            from resellers import Resellers
            adapter = Resellers(url, {"username":"test-admin","password":"test-only"}, purchase,
                                "reseller:31", transport)
            # A repeated worker call only confirms the previous quota change.
            self.assertTrue(adapter.renew(again["id"], "reseller:31", {"gb":2048})["confirmed"])
            self.assertEqual(reseller["quotaBytes"],4*1024**4)
            reseller.update(expiresAt="2030-07-01T10:00:00Z", clientLimit=25)
            finite = dict(reseller)
            adapter.renew("finite-test", "reseller:31", {"gb":1})
            self.assertEqual(reseller,dict(finite,quotaBytes=finite["quotaBytes"]+1024**3,
                                           note="phoenix:finite-test"))
            # A user-metered renewal raises the client ceiling, not the traffic.
            users_plan=dict(purchase, reseller_meter="users", user_limit=10)
            adapter.plan=users_plan
            self.assertEqual(reseller["clientLimit"],25)
            res=adapter.renew("users-test", "reseller:31", users_plan)
            self.assertEqual(reseller["clientLimit"],35)
            self.assertEqual((res["capacity"],res["used"],res["confirmed"]),(35,0,True))
            # A time-metered (monthly seats) renewal extends the term and
            # reactivates, without touching the seat count.
            old_exp=reseller["expiresAt"]
            time_plan=dict(purchase, reseller_meter="time", user_mode="open", user_limit=50, days=30)
            adapter.plan=time_plan
            res=adapter.renew("time-test", "reseller:31", time_plan)
            self.assertTrue(res["confirmed"] and reseller["enabled"])
            self.assertNotEqual(reseller["expiresAt"], old_exp)
            self.assertEqual((reseller["clientLimit"], res["capacity"]), (35, 35))
            # W-UI reports an unlimited admin as users:0; only a positive ceiling
            # blocks selling unlimited-user resellers.
            capped=httpx.MockTransport(lambda req: httpx.Response(200, json=(
                {"token":"t","admin":{"role":"admin","managesResellers":True,"users":5}}
                if req.url.path.endswith("/auth/login") else {"items":[]})))
            capped_admin=Resellers(url, {"username":"a","password":"b"}, {}, transport=capped)
            with self.assertRaises(ValueError):
                capped_admin.validate(0)
            capped_admin.validate(30)
            # Owner tutorial-video upload is stored and served back with its type.
            up=admin.post("/api/v1/admin/media",
                          files={"file":("clip.mp4", b"\x00\x01\x02\x03", "video/mp4")})
            self.assertEqual(up.status_code,200)
            mid=up.json()["id"]
            self.assertEqual(up.json()["url"], "/api/v1/media/"+mid)
            got=admin.get("/api/v1/media/"+mid)
            self.assertEqual((got.status_code,got.content,got.headers["content-type"]),
                             (200, b"\x00\x01\x02\x03", "video/mp4"))
            self.assertEqual(admin.post("/api/v1/admin/media",
                files={"file":("x.txt", b"x", "text/plain")}).status_code, 415)
            post(admin,"/api/v1/admin/resources",kind="plan",id="wg",title="WG",price=0,
                 username_template="shop-{order}")
            post(admin,bind_url,panel=panel["id"],plan="wg",tunnels=[7,9])
            # Unbinding clears a plan's interface mapping; re-binding restores it.
            post(admin,"/api/v1/admin/panel-unbind",panel=panel["id"],plan="wg")
            self.assertFalse(any(b["plan"]=="wg" for b in admin.get(endpoint).json()["bindings"]))
            # The bulk editor applies a whole desired map in one request: bind, then
            # unbind with an empty list, then restore — all validated in one session.
            post(admin,"/api/v1/admin/panel-bindings",panel=panel["id"],bindings={"wg":[9]})
            bnd=next(b for b in admin.get(endpoint).json()["bindings"] if b["plan"]=="wg")
            self.assertEqual(__import__("json").loads(bnd["tunnels"]),[9])
            post(admin,"/api/v1/admin/panel-bindings",panel=panel["id"],bindings={"wg":[]})
            self.assertFalse(any(b["plan"]=="wg" for b in admin.get(endpoint).json()["bindings"]))
            post(admin,"/api/v1/admin/panel-bindings",panel=panel["id"],bindings={"wg":[7,9]})
            free=dict(free,plan="wg")
            self.assertNotIn("wuo_local_test",admin.get(endpoint).text)
            order=post(user,"/api/v1/quotes",**dict(free,idem=secrets.token_hex(16)))
            worker.run(worker.claim())
            sale=next(o for o in user.get("/api/v1/data").json()["orders"] if o["id"]==order["id"])
            self.assertEqual(sale["delivery"],"delivered")
            sid=sale["service_id"]
            # The plan's username template drives the remote client name.
            self.assertTrue(remote["name"].startswith("shop-"))
            self.assertNotEqual(remote["name"], "pv-" + order["id"])
            self.assertEqual(user.get("/api/v1/services/"+sid+"/secret").json()["value"],"https://example.invalid/subscribe/test")
            quota=remote["quotaBytes"]
            renewal=post(user,"/api/v1/quotes",**dict(free,service=sid,idem=secrets.token_hex(16)))
            worker.run(worker.claim())
            self.assertEqual(remote["quotaBytes"],2*quota)
            self.assertEqual(requests.count(("POST","clients")),1)
            self.assertEqual(requests.count(("PATCH","clients/17")),1)
            self.assertEqual(remote["note"],"phoenix:"+renewal["id"])
            # W-UI itself marks the client exhausted when the quota is spent; our
            # worker only mirrors the remote numbers and never writes back.
            remote["usedBytes"]=remote["quotaBytes"]
            patches=requests.count(("PATCH","clients/17"))
            worker.enforce()
            self.assertEqual(requests.count(("PATCH","clients/17")),patches)
            self.assertEqual(client_view(remote)["status"],"exhausted")
            synced=next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==sid)
            self.assertEqual(synced["used"],remote["quotaBytes"])
            self.assertGreaterEqual(synced["used"],synced["capacity"])
            # Renewing lifts the quota and sends status active, reviving the client.
            back=post(user,"/api/v1/quotes",**dict(free,service=sid,idem=secrets.token_hex(16)))
            worker.run(worker.claim())
            self.assertEqual(remote["quotaBytes"],3*quota)
            self.assertEqual(remote["status"],"active")
            self.assertEqual(client_view(remote)["status"],"active")
            self.assertEqual(remote["note"],"phoenix:"+back["id"])
            # Owner manually provisions a plan for the member: a free, approved
            # order that enters the same delivery pipeline as a purchase.
            manual=post(admin,"/api/v1/admin/provision",uid=uid,plan="wg",idem=secrets.token_hex(16))
            self.assertEqual(manual["amount"],0)
            with a.conn() as gc:
                srow=gc.execute("SELECT state,delivery FROM sale WHERE id=?",(manual["id"],)).fetchone()
                self.assertEqual(srow["state"],"approved")
                self.assertTrue(gc.execute("SELECT 1 FROM jobs WHERE id=?",
                                           ("provider/"+manual["id"],)).fetchone())
            # Idempotent: repeating the same idem returns the same order.
            self.assertEqual(post(admin,"/api/v1/admin/provision",uid=uid,plan="wg",
                                  idem="grant-"+manual["id"][:12])["id"],
                             post(admin,"/api/v1/admin/provision",uid=uid,plan="wg",
                                  idem="grant-"+manual["id"][:12])["id"])
            # An unlimited-traffic config provisions with quota 0 and the plan's
            # device limit; a volume config would send a positive quota.
            cfg=wui.WUI(url,"wuo_local_test").provision(
                "cfg-"+secrets.token_hex(4),
                dict(unlimited_traffic=True, device_limit=3, wui_tunnel=7,
                     wui_tunnels=[7, 9], days=30, gb=1))
            self.assertTrue(cfg["confirmed"])
            self.assertEqual((remote["quotaBytes"], remote["deviceLimit"]), (0, 3))
            # Admin adjust of a config client: add/remove traffic, time, pause.
            remote.update(quotaBytes=10*10**9, usedBytes=0, status="active",
                          expiresAt="2030-01-01T00:00:00Z")
            radj=wui.WUI(url,"wuo_local_test").adjust("17", add_bytes=5*10**9, add_days=10, paused=False)
            self.assertEqual((remote["quotaBytes"], remote["status"], radj["capacity"]),
                             (15*10**9, "active", 15*10**9))
            wui.WUI(url,"wuo_local_test").adjust("17", add_bytes=-5*10**9, paused=True)
            self.assertEqual((remote["quotaBytes"], remote["status"]), (10*10**9, "disabled"))
            # Admin adjust of a reseller: raise/lower the client ceiling.
            reseller.update(quotaBytes=2*1024**4, usedBytes=0, clientLimit=50, expiresAt=None)
            r2=Resellers(url, {"username":"a","password":"b"}, {}, "reseller:31", transport).adjust(
                "reseller:31", True, add_users=10)
            self.assertEqual((reseller["clientLimit"], r2["capacity"]), (60, 60))
        self.assertAlmostEqual(service["ends"] - shop.now(), 40 * 86400, delta=15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
