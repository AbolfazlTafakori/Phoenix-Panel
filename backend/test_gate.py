"""Integration checks with a temporary local database, no network or Telegram account."""

import os
import secrets
import tempfile
import unittest
from fastapi.testclient import TestClient
from pathlib import Path
from unittest.mock import patch

dbdir = tempfile.TemporaryDirectory()
os.environ.update(
    PV_DB=str(Path(dbdir.name) / "test.sqlite"),
    PV_ORIGIN="https://testserver",
    PV_OWNER_ID="901",
    PV_BOT_NAME="DemoSalesBot",
    PV_HOOK_SECRET=secrets.token_urlsafe(34),
)
os.environ.pop("DATABASE_URL", None)
os.environ.pop("PV_TOTP", None)
from alembic import command
from alembic.config import Config

command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import access as gate


def browser():
    return TestClient(
        gate.app, base_url=gate.ORIGIN, headers={"origin": gate.ORIGIN, "x-pv": "1"}
    )


class TestGate(unittest.TestCase):
    def setUp(self):
        with gate.conn(True) as c:
            for t in [
                "notice",
                "jobs",
                "bots",
                "audit",
                "session",
                "member",
                "rate",
                "updates",
            ]:
                c.execute(f"DELETE FROM {t}")
            self.owner = {"username": "owner", "password": secrets.token_urlsafe(24)}
            d = gate.Signup(**self.owner, fullName="Site owner")
            salt = secrets.token_hex(16)
            gate.create(c, d, salt, gate.derive(d.password, salt), True)
        self.admin = browser()
        self.user = browser()
        self.count = 0
        self.secret = {"x-telegram-bot-api-secret-token": gate.HOOK}
        self.creds = {"username": "member1", "password": secrets.token_urlsafe(24)}
        self.data = dict(self.creds, fullName="Example Test", handle="@TestAccount")

    def request_access(self):
        self.assertEqual(
            self.user.post("/account/register", json=self.data).status_code, 200
        )
        self.assertEqual(
            self.admin.post("/account/login", json=self.owner).status_code, 200
        )
        self.assertIn("ownerPanel", self.admin.get("/").text)
        self.key = self.admin.get("/admin/requests").json()[0]["id"]

    def decide(self, previous="pending", status="approved"):
        return self.admin.post(
            "/admin/decision",
            json={"uid": self.key, "previous": previous, "status": status},
        )

    def enter(self):
        self.request_access()
        self.assertEqual(self.decide().status_code, 200)
        self.assertEqual(self.user.get("/members/me").status_code, 403)
        self.assertEqual(
            self.user.post("/account/login", json=self.creds).status_code, 200
        )

    def update(
        self, cmd="/start", peer=123, kind="private", chat_id=None, from_bot=False
    ):
        self.count += 1
        return {
            "update_id": self.count,
            "message": {
                "chat": {"type": kind, "id": chat_id or peer},
                "from": {"id": peer, "is_bot": from_bot},
                "text": cmd,
            },
        }

    def send(self, body):
        return self.user.post("/bot/sales", json=body, headers=self.secret)

    def silent(self, *a, **kw):
        r = self.send(self.update(*a, **kw))
        self.assertEqual((r.status_code, r.content), (200, b""))

    def test_assets_and_private_routes(self):
        for browser in (self.user, self.admin):
            for path in (
                "/ui/member.js",
                "/ui/owner.js",
                "/ui/api.js",
                "/api/v1/admin/report",
                "/api/v1/data",
                "/api/v1/proof/1",
            ):
                self.assertEqual(browser.get(path).status_code, 403)
        self.enter()
        for browser in (self.admin, self.user):
            html = browser.get("/").text
            for sample in (
                "cp-32",
                "pp-33",
                "ali_vip",
                "View-9136",
                "Desk-6274",
                "ApiAdapter",
                "PaymentAdapter",
                "db.types = [",
                "makeService",
                "localStorage",
            ):
                self.assertNotIn(sample, html)
            self.assertNotIn("%%ICONS%%", html)
        self.assertEqual(self.user.get("/ui/owner.js").status_code, 403)
        self.assertEqual(self.admin.get("/ui/owner.js").status_code, 200)
        self.assertEqual(
            self.user.post(
                "/api/v1/quotes", json={}, headers={"origin": "https://other.invalid"}
            ).status_code,
            403,
        )

    def test_bot_config(self):
        from cryptography.fernet import Fernet

        self.enter()
        raw = "1:" + secrets.token_urlsafe(24)
        hook = secrets.token_urlsafe(32)
        data = dict(kind="sales", owner_id="901", token=raw, hook=hook)
        with (
            patch.dict(
                os.environ,
                PV_BOT_KEY=Fernet.generate_key().decode(),
                PV_VERIFY_BOTS="yes",
            ),
            patch("bots.Bot.call", return_value=True) as calls,
            patch(
                "bots.Bot.identify", return_value={"id": 123, "username": "ExampleBot"}
            ),
        ):
            self.assertEqual(
                self.user.post("/api/v1/admin/bots", json=data).status_code, 403
            )
            self.assertEqual(
                self.admin.post("/api/v1/admin/bots", json=data).status_code, 200
            )
            calls.assert_called_once_with("setWebhook", url="https://testserver/bot/sales", secret_token=hook, allowed_updates='["message"]')
            result = self.admin.get("/api/v1/admin/bots")
            self.assertNotIn(raw, result.text)
            self.assertNotIn(hook, result.text)
            self.assertEqual(self.send(self.update()).status_code, 403)
            self.secret = {"x-telegram-bot-api-secret-token": hook}
            self.silent()
            self.assertEqual(
                self.send(self.update("/admin", peer=901)).json()["chat_id"], 901
            )
            data.update(kind="backup", group_id="-1234", hook=secrets.token_urlsafe(32))
            with patch("bots.Bot.destination"):
                self.assertEqual(
                    self.admin.post("/api/v1/admin/bots", json=data).status_code, 409
                )

    def test_alert_recheck(self):
        import worker

        self.enter()
        with gate.conn(True) as c:
            c.execute(
                "INSERT INTO bots(kind,identity,owner_id,version) VALUES('sales','BOT','901','1')"
            )
            c.execute(
                "UPDATE member SET peer='111',bot='BOT',linkedAt=1,alerts=1 WHERE id=?",
                (self.key,),
            )
            gate.shop.notify(c, self.key, "notice")
        job = worker.claim()
        self.assertIsNotNone(job)
        self.assertIsNone(worker.claim())
        self.assertEqual(self.decide("approved", "rejected").status_code, 200)
        with (
            patch.dict(os.environ, PV_ALLOW_SEND="yes"),
            patch("bots.client") as client,
        ):
            worker.run(job)
            client.assert_not_called()
        with gate.conn() as c:
            self.assertEqual(
                c.execute("SELECT state FROM jobs WHERE id=?", (job["id"],)).fetchone()[
                    0
                ],
                "cancelled",
            )

    def test_owner_reauthentication(self):
        self.request_access()
        with gate.conn(True) as c:
            c.execute("UPDATE owner_check SET verified=0")
        self.assertEqual(self.decide().status_code, 428)
        self.assertEqual(
            self.admin.post(
                "/api/v1/admin/reauth", json={"password": "incorrect-pass"}
            ).status_code,
            401,
        )
        self.assertEqual(self.decide().status_code, 428)
        self.assertEqual(
            self.admin.post(
                "/api/v1/admin/reauth", json={"password": self.owner["password"]}
            ).status_code,
            200,
        )
        self.assertEqual(self.decide().status_code, 200)

    def test_guest_and_pending_privacy(self):
        for status in ("guest", "pending"):
            if status == "pending":
                self.request_access()
            page = self.user.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertIn("no-store", page.headers["Cache-Control"])
            self.assertTrue(
                all(
                    x not in page.text
                    for x in (
                        "ali_vip",
                        "آموزش‌ها",
                        "initialCatalog",
                        "Views.hub",
                        "CFG-4412",
                        "ownerPanel",
                        "PV_ACCOUNT_VALUE",
                        "%%NONCE%%",
                    )
                )
            )
            for url in (
                "/private.html",
                "/owner.html",
                "/access.py",
                "/members.sqlite3",
                "/docs",
                "/openapi.json",
                "/admin",
                "/lessons",
            ):
                self.assertEqual(self.user.get(url).status_code, 404)
            for url in ("/members/me", "/admin/requests", "/pair/check"):
                self.assertEqual(self.user.get(url).status_code, 403)
            self.assertEqual(self.user.post("/pair/begin", json={}).status_code, 403)
            for cmd in (
                "/start",
                "/help",
                "/admin",
                "/status",
                "/start " + secrets.token_urlsafe(32),
            ):
                self.silent(cmd)
        self.assertEqual(self.decide().status_code, 200)
        self.assertEqual(self.decide().status_code, 409)

    def test_approved_private_and_revoke(self):
        self.enter()
        page = self.user.get("/").text
        self.assertIn("Views.hub", page)
        for word in (
            "ownerPanel",
            "admin/requests",
            "ali_vip",
            self.creds["password"],
            "%%ACCOUNT%%",
            "self.owner",
        ):
            self.assertNotIn(word, page)
        self.assertEqual(self.user.get("/admin/requests").status_code, 403)
        self.assertEqual(
            self.user.post(
                "/admin/decision",
                json={"uid": self.key, "previous": "approved", "status": "rejected"},
            ).status_code,
            403,
        )
        self.silent()
        start = (
            "/start "
            + self.user.post("/pair/begin", json={}).json()["url"].split("=")[-1]
        )
        reply = self.send(self.update(start)).json()
        self.assertEqual(reply["method"], "sendMessage")
        self.assertIn("دریافت", reply["text"])
        self.silent(start, peer=567)
        self.assertEqual(self.user.get("/pair/check").json()["peer"], "123")
        self.silent("/status")
        self.assertEqual(
            self.user.post("/pair/confirm", json={"peer": "567"}).status_code, 409
        )
        self.assertEqual(
            self.user.post("/pair/confirm", json={"peer": "123"}).status_code, 200
        )
        self.assertEqual(
            self.user.post("/pair/confirm", json={"peer": "123"}).status_code, 409
        )
        from cryptography.fernet import Fernet

        with patch.dict(os.environ, PV_KEY=Fernet.generate_key().decode()):
            self.assertEqual(
                self.admin.post(
                    "/api/v1/admin/resources",
                    json={"kind": "plan", "id": "sel", "title": "تست"},
                ).status_code,
                200,
            )
            result = self.send(self.update("/buy sel")).json()
            token = result["text"].split("?selection=")[1]
            body = {"token": token}
            path = "/api/v1/bot-selection"
            self.assertEqual(browser().post(path, json=body).status_code, 403)
            self.assertEqual(
                self.user.post(path, json=body).json(), {"plan": "sel", "service": None}
            )
            with patch("bot_selection.now", return_value=gate.now() + 601):
                self.assertEqual(self.user.post(path, json=body).status_code, 409)
        obj = self.update()
        self.assertEqual(self.send(obj).json()["chat_id"], 123)
        self.assertFalse(self.send(obj).content)
        self.silent("/status", peer=567)
        self.silent("/status", peer=123, kind="group")
        self.silent("/start", peer=123, chat_id=567)
        self.silent("/start", from_bot=True)
        self.silent("/admin")
        self.assertEqual(self.decide("approved", "rejected").status_code, 200)
        self.silent()
        self.assertEqual(self.user.get("/members/me").status_code, 403)
        self.assertNotIn("Views.hub", self.user.get("/").text)
        self.assertEqual(self.decide("rejected", "approved").status_code, 200)
        self.silent()
        self.assertEqual(self.user.get("/members/me").status_code, 403)

    def test_telegram_boundaries(self):
        self.assertEqual(
            self.user.post("/bot/sales", json=self.update()).status_code, 403
        )
        self.assertEqual(
            self.send(
                {"update_id": 88, "callback_query": {"from": {"id": 123}}}
            ).content,
            b"",
        )
        self.silent("/admin", peer=901, kind="group")
        self.assertEqual(self.send(self.update("/start", peer=901)).json()["chat_id"], 901)
        self.assertEqual(
            self.send(self.update("/admin", peer=901)).json()["chat_id"], 901
        )
        self.enter()
        token = self.user.post("/pair/begin", json={}).json()["url"].split("=")[-1]
        with patch.object(gate, "now", return_value=gate.now() + 305):
            self.silent("/start " + token)
            self.assertFalse(self.user.get("/pair/check").json()["active"])
        self.assertEqual(self.user.post("/account/logout", json={}).status_code, 200)
        self.assertEqual(self.user.get("/members/me").status_code, 403)

    def test_reject_automatic_access_and_wrong_origin(self):
        for k, v in [("role", "admin"), ("status", "approved"), ("invite", "example")]:
            r = self.user.post("/account/register", json={**self.data, k: v})
            self.assertEqual(r.status_code, 422)
            self.assertNotIn(self.data["password"], r.text)
        self.assertEqual(
            self.user.post(
                "/account/register",
                json=self.data,
                headers={"origin": "https://test.invalid"},
            ).status_code,
            403,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
