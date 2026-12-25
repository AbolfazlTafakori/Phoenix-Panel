import io, json, os, tempfile, secrets, unittest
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
        mig = admin.post("/api/v1/admin/backup/migration", json={})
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
            self.assertEqual(user.get("/api/v1/services/"+fulfilled["service_id"]+"/secret?part=0").json()["value"],"test-delivered")
            self.assertEqual(user.get("/api/v1/services/"+fulfilled["service_id"]+"/secret?part=1").status_code,404)
            self.assertEqual(user.get("/api/v1/services/"+fulfilled["service_id"]+"/secret?qr=true&part=0").headers["content-type"],"image/png")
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
            if route == "operator/tokens":
                return httpx.Response(200, json={"items":[{"prefix":"wuo_local_te","expiresAt":None}]})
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
                        {"note","quotaBytes","clientLimit","expiresAt","enabled","password"})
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
            elif path == "clients/55":
                return httpx.Response(404, json={"error": "not found"})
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
            # W-UI 3.x tells a ceiling as userCapacity and refuses "no rule of sale"
            # from an admin who is held to one, so an unset rule is left out.
            from resellers import AccessError
            def answering(login, status=200):
                sent=[]
                def reply(req):
                    if req.url.path.endswith("/auth/login"):
                        return httpx.Response(status, json=login)
                    if req.method == "POST":
                        sent.append(json.loads(req.content))
                        return httpx.Response(201, json=dict(sent[-1], id=40, usedBytes=0))
                    return httpx.Response(200, json={"items":[]})
                return Resellers(url, {}, {"buyer_name":"sara"}, transport=httpx.MockTransport(reply)), sent
            scoped=dict(role="admin", managesResellers=True, users=0)
            limited,_=answering(dict(token="t", admin=dict(scoped, userCapacity=dict(free=4))))
            with self.assertRaises(ValueError):
                limited.validate(0)
            limited.validate(3)
            maker,sent=answering(dict(token="t", admin=scoped))
            self.assertTrue(maker.provision("a"*32, dict(days=30, gb=5, user_limit=0, wui_tunnel=7))["confirmed"])
            self.assertNotIn("saleMaxDays", sent[0])
            for login,status in ((dict(needCode=True),200),({},401),({},403),
                                 (dict(token="t",admin=dict(role="owner",managesResellers=True)),200)):
                with self.assertRaises(AccessError):
                    answering(login,status)[0].validate()
            # A customer without an end date, or waiting for the first use, renews too.
            for row,expect in ((dict(quotaBytes=0,expiresAt=None),{}),
                               (dict(quotaBytes=0,expiresAt=None,startOnFirstUse=True,durationDays=30),
                                dict(startOnFirstUse=True,durationDays=60))):
                with patch.object(cls,"request",return_value=row) as called, patch.object(cls,"reconcile",return_value={}):
                    cls(url,"wuo_x").renew("o","5",dict(category="config",days=30,gb=1,unlimited_traffic=True))
                self.assertEqual(called.call_args.kwargs["json"],dict(note="phoenix:o",status="active",**expect))
            # Accounts that were on W-UI before this site move to a member.
            where_accounts=endpoint+"/"+panel["id"]+"/accounts"
            move=endpoint+"/"+panel["id"]+"/link"
            old_client=dict(id=55,name="old-ali",note="cash",usedBytes=10**9,quotaBytes=5*10**9,
                            expiresAt="2035-01-01T00:00:00Z",status="active")
            old_link=dict(enabled=True,link="https://example.invalid/sub/55")
            def remote_request(self_, method, path, **kwargs):
                if path=="clients": return dict(items=[old_client],total=1)
                if path=="clients/55": return dict(old_client)
                if path=="clients/55/subscription": return old_link
                if path=="operator/servers": return [dict(id=8,name="a",status="up")]
                raise ValueError(path)
            with patch.object(cls,"request",remote_request):
                self.assertEqual(user.get(where_accounts).status_code,403)
                listed=admin.get(where_accounts).json()
                self.assertEqual((listed["total"],listed["rows"][0]["owner"]),(1,None))
                post(user,move,403,uid=uid,accounts=["55"])
                post(admin,move,409,uid="PV-NOBODY",accounts=["55"])
                old_link["enabled"]=False
                post(admin,move,422,uid=uid,accounts=["55"])
                old_link.update(enabled=True,link="http://elsewhere.invalid/sub/55")
                post(admin,move,422,uid=uid,accounts=["55"])
                # On the panel's own TLS port W-UI still writes http.
                old_link["link"]="http://example.invalid/sub/55"
                self.assertEqual(post(admin,move,uid=uid,accounts=["55","55"])["linked"],1)
                post(admin,move,409,uid=uid,accounts=["55"])
                self.assertTrue(admin.get(where_accounts).json()["rows"][0]["owner"])
                moved=next(s for s in user.get("/api/v1/data").json()["services"] if s["title"]=="old-ali")
                self.assertEqual((moved["used"],moved["capacity"]),(10**9,5*10**9))
                self.assertEqual(user.get("/api/v1/services/"+moved["id"]+"/secret").json()["value"],"https://example.invalid/sub/55")
                old_client["usedBytes"]=2*10**9
                worker.enforce()
                self.assertEqual(next(s for s in user.get("/api/v1/data").json()["services"]
                                      if s["id"]==moved["id"])["used"],2*10**9)
                checks=admin.get(endpoint+"/"+panel["id"]+"/access").json()["checks"]
                self.assertTrue(checks[0]["ok"])
                self.assertTrue(checks[1]["ok"])
                self.assertFalse(checks[2]["ok"])  # server 7 is bound but no longer theirs
                self.assertTrue(any(x["ok"] and "ریسلر" in x["text"] for x in checks))
            with a.conn(True) as c:
                c.execute("DELETE FROM provider_service WHERE external_id='reseller:31'")
            self.assertEqual(admin.get(where_accounts,params=dict(kind="panel")).json()["rows"][0]["external"],"reseller:31")
            # A panel the owner typed in is tied to its reseller, and is then read from W-UI.
            typed=lambda name,where=url+"login": post(admin,"/api/v1/admin/assign",uid=uid,kind="panel",title="typed",days=0,gb=2508.8,
                credential=where+"\n"+name+"\nword\nnote",idem=secrets.token_hex(16))["service_id"]
            join=lambda id,code=200,who=admin: post(who,"/api/v1/admin/services/"+id+"/join",*[code]*(code!=200))
            stranger,known=typed("nobody-here"),typed(reseller["username"].upper())
            join(known,403,user)
            self.assertIn("test-admin",admin.post("/api/v1/admin/services/"+stranger+"/join",json={}).json()["detail"])
            join(typed(reseller["username"],"https://other.invalid/x/login"),409)
            before=dict(reseller)
            reseller.update(quotaBytes=3*1024**4,usedBytes=1024**4,clientLimit=0,enabled=True)
            join(known)
            shown=lambda: next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==known)
            self.assertEqual((shown()["used"],shown()["capacity"],shown()["bytes_per_gb"],shown()["linked"]),(1024**4,3*1024**4,1024**3,1))
            self.assertIn("word",user.get("/api/v1/services/"+known+"/secret").json()["value"])
            join(known,409)
            join(typed(reseller["username"]),409)
            reseller["usedBytes"]=2*1024**4
            __import__("live").sync()
            self.assertEqual(shown()["used"],2*1024**4)
            # It is taken off the member's account, and off W-UI only when asked.
            drop=lambda id,off,code=200,who=admin: post(who,"/api/v1/admin/services/"+id+"/remove",*[code]*(code!=200),off=off)
            there=lambda id: any(s["id"]==id for s in user.get("/api/v1/data").json()["services"])
            drop(known,False,403,user)
            drop(known,False); self.assertFalse(there(known)); self.assertTrue(reseller["enabled"])
            drop(known,False,404)
            join(stranger,422)
            again_=typed(reseller["username"]); join(again_)
            live_=__import__("live")
            with patch.object(live_,"ask",return_value={}):
                drop(again_,True,502)
            self.assertTrue(there(again_))
            drop(again_,True); self.assertFalse(there(again_)); self.assertFalse(reseller["enabled"])
            lost=typed(reseller["username"]); join(lost)
            with a.conn(True) as c:
                c.execute("UPDATE provider_service SET external_id='reseller:99' WHERE service_id=?",(lost,))
                c.execute("UPDATE service SET paused=0 WHERE id=?",(lost,))
            drop(lost,True); self.assertFalse(there(lost))
            reseller.clear(); reseller.update(before)
            with a.conn(True) as c:
                c.execute("DELETE FROM provider_service WHERE external_id='reseller:31'")
                c.execute("UPDATE service SET archived=1 WHERE title='typed'")
            post(admin,move,409,uid=uid,accounts=["reseller:31","56"])
            post(admin,move,uid=uid,accounts=["reseller:31"],password="chosen-by-owner",reset=True)
            self.assertEqual(reseller["password"],"chosen-by-owner")
            moved=next(s for s in user.get("/api/v1/data").json()["services"] if s["title"]==reseller["username"]
                       and s["id"]!=first["id"])
            self.assertEqual(user.get("/api/v1/services/"+moved["id"]+"/secret").json()["value"].splitlines(),
                             [url+"login",reseller["username"],"chosen-by-owner"])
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
            # Live figures come from W-UI itself, for the service's own member only.
            import live, resellers
            def look(client=user, id=sid):
                live._seen.clear(); live._down.clear()
                return next((s for s in client.get("/api/v1/live").json()["services"] if s["id"]==id), None)
            remote.update(usedBytes=123456789,onlineNow=2,speed=dict(up=1000,down=5000000))
            seen=look()
            self.assertEqual((seen["used"],seen["capacity"],seen["online"],seen["down"],seen["fresh"],seen["off"]),
                             (123456789,2*quota,2,5000000,True,False))
            stored=lambda id=sid: next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==id)
            self.assertEqual(stored()["used"],123456789)
            self.assertEqual(TestClient(a.app,base_url=str(user.base_url)).get("/api/v1/live").status_code,403)
            self.assertEqual(look(admin)["used"],123456789)
            remote["status"]="disabled"
            self.assertTrue(look()["off"])
            self.assertEqual(stored()["paused"],0)
            remote["status"]="active"
            # Everyone shares one answer for a moment.
            look(); before=len(requests)
            user.get("/api/v1/live"); admin.get("/api/v1/live")
            self.assertEqual(len(requests),before)
            # Silence keeps the last figures and says they are old; a deleted account says so.
            with patch.object(cls,"request",side_effect=TimeoutError()):
                live._seen.update({k:(-1e9,v[1]-60,v[2]) for k,v in live._seen.items()}); live._down.clear()
                quiet=next(s for s in user.get("/api/v1/live").json()["services"] if s["id"]==sid)
                self.assertEqual((quiet["used"],quiet["fresh"]),(123456789,False))
            missing=wui.PanelError("x"); missing.status=404
            with patch.object(cls,"request",side_effect=missing):
                self.assertTrue(look()["gone"])
            self.assertEqual(stored()["used"],123456789)
            # Reseller panels are live too, on one kept sign-in.
            resellers.kept_sessions.clear()
            sign_in=resellers.Resellers.sign_in; logins=[]
            with patch.object(resellers.Resellers,"sign_in",lambda self_,http:(logins.append(1),sign_in(self_,http))[1]):
                for used in (5,6):
                    reseller.update(usedBytes=used*1024**3,users=4,clients=3)
                    panel_now=look(id=moved["id"])
                    self.assertEqual((panel_now["used"],panel_now["users"]),(used*1024**3,4))
                self.assertEqual(len(logins),1)
                key_=next(iter(resellers.kept_sessions)); real=resellers.Resellers.allowed
                def lapsed(http, first=[1]):
                    if first: first.pop(); raise httpx.HTTPStatusError("",request=None,response=httpx.Response(401))
                    return real(http)
                with patch.object(resellers.Resellers,"allowed",staticmethod(lapsed)):
                    self.assertEqual(look(id=moved["id"])["used"],6*1024**3)
                self.assertEqual(len(logins),2)
            self.assertEqual(stored(moved["id"])["used"],6*1024**3)
            # Sold by users: the row holds the ceiling, a full panel is not "used up".
            state=live.reseller_state(dict(clientLimit=10,users=3,usedBytes=9,capacity=dict(userMode="consumable",usersUsed=10)))
            self.assertEqual((live.figures(dict(bytes_per_gb=1),state),state["users"]),((0,10,0),10))
            # A member renews within the type they bought, wherever they ask from.
            post(admin,"/api/v1/admin/resources",kind="type",id="kin",title="Kin")
            post(admin,"/api/v1/admin/resources",kind="type",id="other",title="Other")
            for name,kin in (("kin1","kin"),("kin2","kin"),("other1","other")):
                post(admin,"/api/v1/admin/resources",kind="plan",id=name,title=name,price=0,type_id=kin)
                post(admin,bind_url,panel=panel["id"],plan=name,tunnels=[7,9])
            import bot_selection
            fresh_ids=stored()["renewals"]
            self.assertIn("wg",fresh_ids); self.assertNotIn("kin1",fresh_ids); self.assertNotIn("volume",fresh_ids)
            with a.conn(True) as c:
                body=json.loads(c.execute("SELECT body FROM resource WHERE id='wg'").fetchone()[0])
                c.execute("UPDATE resource SET body=? WHERE id='wg'",(json.dumps(dict(body,type_id="kin")),))
            self.assertEqual(set(stored()["renewals"]),{"wg","kin1","kin2"})
            post(user,"/api/v1/quotes",409,**dict(free,plan="other1",service=sid,idem=secrets.token_hex(16)))
            with a.conn() as c:
                self.assertEqual(bot_selection.choose(c,uid,"kin2",sid)["plan"],"kin2")
                with self.assertRaises(shop.HTTPException): bot_selection.choose(c,uid,"other1",sid)
                service_row=c.execute("SELECT * FROM service WHERE id=?",(sid,)).fetchone()
                mapped=c.execute("SELECT * FROM provider_service WHERE service_id=?",(sid,)).fetchone()
                last=shop.bought(c,sid)
            other=dict(category="config",type_id="other")
            self.assertTrue(shop.renewal_block(service_row,last,mapped,panel["id"],other))
            self.assertFalse(shop.renewal_block(service_row,last,mapped,panel["id"],other,manual=True))
            seats=dict(type="",kind="panel",bytes_per_gb=1,ends=0); by_users=dict(category="panel",reseller_meter="users")
            on=dict(provider="wui:p",external_id="reseller:1")
            self.assertFalse(shop.renewal_block(seats,None,on,"p",by_users))
            self.assertTrue(shop.renewal_block(seats,None,on,"p",dict(category="panel",reseller_meter="time")))
            self.assertTrue(shop.renewal_block(dict(seats,bytes_per_gb=1024**3),None,on,"p",by_users))
            with a.conn(True) as c:
                c.execute("UPDATE resource SET body=? WHERE id='wg'",(json.dumps(body),))
            # Compensation reaches W-UI, once, even when the first answer is lost.
            look()
            given=post(admin,"/api/v1/admin/preview",days=2,gb=1,reason="outage")
            self.assertTrue(post(admin,"/api/v1/admin/compensate/"+given["id"])[sid])
            with a.conn(True) as c:
                c.execute("UPDATE jobs SET state='done' WHERE kind='compensate' AND id NOT LIKE ?",("%"+sid,))
            had,ended=remote["quotaBytes"],remote["expiresAt"]
            job=worker.claim(); self.assertEqual(job["kind"],"compensate")
            worker.run(job)
            self.assertEqual(remote["quotaBytes"],had+10**9)
            self.assertGreater(remote["expiresAt"],ended)
            with a.conn(True) as c:
                c.execute("UPDATE jobs SET state='ready',due=0 WHERE id=?",(job["id"],))
            worker.run(worker.claim())
            self.assertEqual(remote["quotaBytes"],had+10**9)
            self.assertEqual(look()["capacity"],had+10**9)
            remote.update(quotaBytes=2*quota,usedBytes=0)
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
            # The owner's grant is built even with automatic delivery off, and a
            # failed attempt can be run again without creating a second client.
            def settle(auto):
                post(admin,"/api/v1/admin/resources",kind="settings",id="main",title="settings",auto=auto)
            def drain():
                while (job := worker.claim()):
                    worker.run(job)
            def delivery(id):
                return next(o["delivery"] for o in user.get("/api/v1/data").json()["orders"] if o["id"]==id)
            drain()
            settle(False)
            granted=post(admin,"/api/v1/admin/provision",uid=uid,plan="wg",idem=secrets.token_hex(16))
            self.assertTrue(granted["queued"])
            retry="/api/v1/admin/orders/"+granted["id"]+"/retry"
            post(admin,retry,409)
            with patch.object(cls,"provision",side_effect=ValueError("down")):
                drain()
            self.assertEqual(delivery(granted["id"]),"needs_review")
            post(user,retry,403)
            built=dict(confirmed=True,order_id=granted["id"],external_id="18",credential="https://example.invalid/18")
            with patch.object(cls,"reconcile",return_value={}), patch.object(cls,"provision",return_value=built):
                post(admin,retry)
                drain()
            self.assertEqual(delivery(granted["id"]),"delivered")
            post(admin,retry,409)
            # When the panel stays down the owner can hand the service over by hand.
            stuck=post(admin,"/api/v1/admin/provision",uid=uid,plan="wg",idem=secrets.token_hex(16))
            with patch.object(cls,"provision",side_effect=ValueError("down")):
                drain()
            decide="/api/v1/admin/orders/"+stuck["id"]
            post(admin,decide,409,action="deliver",credential="vless://by-hand")
            post(admin,decide,action="deliver",credential="vless://by-hand",reconciled=True)
            self.assertEqual(delivery(stuck["id"]),"delivered")
            settle(True)
            # A ready-made service or panel goes to a member with no plan at all.
            gift=dict(uid=uid,kind="panel",title="My panel",days=0,gb=0,
                      credential="https://panel.invalid/login\nname\nword",idem=secrets.token_hex(16))
            post(user,"/api/v1/admin/assign",403,**gift)
            given=post(admin,"/api/v1/admin/assign",**gift)
            self.assertEqual(post(admin,"/api/v1/admin/assign",**gift)["id"],given["id"])
            # It is in the section the owner says, and is renewed with the plans of that one only.
            for kind in ("panel","config"):
                post(admin,"/api/v1/admin/resources",kind="type",id="in-"+kind,title="In "+kind,category=kind)
            section="/api/v1/admin/services/"+given["service_id"]+"/type"
            # A volume need not be whole: 2.45 TB of a panel, then half a gigabyte more, then less.
            part=post(admin,"/api/v1/admin/assign",**dict(gift,gb=2508.8,idem=secrets.token_hex(16)))
            size=lambda: next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==part["service_id"])["capacity"]
            self.assertEqual(size(),round(2508.8*1024**3))
            for more in (.5,-.25):
                post(admin,"/api/v1/admin/services/"+part["service_id"],paused=False,days=0,gb=more)
            self.assertEqual(size(),round(2508.8*1024**3)+1024**3//4)
            mine=lambda: next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==given["service_id"])
            self.assertEqual(mine()["type"],"")
            post(user,section,403,type="in-panel")
            post(admin,section,409,type="in-config")
            post(admin,section,409,type="nowhere")
            post(admin,"/api/v1/admin/assign",409,**dict(gift,type="in-config",idem=secrets.token_hex(16)))
            post(admin,section,type="in-panel")
            self.assertEqual(mine()["type"],"in-panel")
            local=post(admin,"/api/v1/admin/assign",**dict(gift,kind="config",type="in-config",days=30,gb=20,idem=secrets.token_hex(16)))
            for id,where_ in (("sec-in","in-config"),("sec-out","")):
                post(admin,"/api/v1/admin/resources",kind="plan",id=id,title=id,category="config",type_id=where_,price=1000,days=30,gb=10)
            may=lambda: next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==local["service_id"])["renewals"]
            self.assertTrue("sec-in" in may() and "sec-out" not in may())
            post(admin,"/api/v1/admin/services/"+local["service_id"]+"/type",type="")
            self.assertTrue("sec-in" in may() and "sec-out" in may())
            item=next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==given["service_id"])
            self.assertEqual((item["kind"],item["title"],item["ends"],item["capacity"]),("panel","My panel",0,0))
            where="/api/v1/services/"+item["id"]+"/secret"
            self.assertEqual(user.get(where).json()["value"],gift["credential"])
            limited=post(admin,"/api/v1/admin/assign",**dict(gift,kind="config",days=30,gb=20,idem=secrets.token_hex(16)))
            item2=next(s for s in user.get("/api/v1/data").json()["services"] if s["id"]==limited["service_id"])
            self.assertEqual(item2["capacity"],20*10**9)
            self.assertGreater(item2["ends"],0)
            post(admin,"/api/v1/admin/assign",409,**dict(gift,uid="PV-NOBODY",idem=secrets.token_hex(16)))
            post(admin,"/api/v1/admin/services/"+item["id"]+"/credential",credential="https://panel.invalid/new")
            self.assertEqual(user.get(where).json()["value"],"https://panel.invalid/new")
            self.assertTrue(all("Ø" not in (n["body"] or "") for n in user.get("/api/v1/data").json()["notices"]))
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
        self.assertAlmostEqual(service["ends"] - shop.now(), 40 * 86400, delta=60)


if __name__ == "__main__":
    unittest.main(verbosity=2)
