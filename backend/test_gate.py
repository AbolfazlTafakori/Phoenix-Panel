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
            patch("bots.Bot.call", side_effect=lambda method, **f: {"entities": []} if method == "sendMessage" else {"stickers": []} if method == "getStickerSet" else True) as calls,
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
            calls.assert_any_call("setWebhook", url="https://testserver/bot/sales", secret_token=hook, allowed_updates='["message","callback_query"]')
            self.assertEqual([x.args[0] for x in calls.call_args_list], ["setWebhook", "setMyCommands", "getStickerSet", "getStickerSet", "sendMessage"])
            self.assertEqual(calls.call_args.kwargs["chat_id"], 901)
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

    def test_bot_setup_without_hook(self):
        """The owner gives a token and a number; the rest is made here."""
        from cryptography.fernet import Fernet
        from telegram import Unavailable

        def clean():
            with gate.conn(True) as c:
                c.execute("DELETE FROM bots")

        self.addCleanup(clean)
        self.enter()
        sent = []

        def call(bot, method, **fields):
            sent.append((method, fields))
            if method == "sendMessage":
                raise Unavailable()
            return True

        data = dict(kind="sales", owner_id="901", token="1:" + secrets.token_urlsafe(24))
        with (
            patch.dict(os.environ, PV_BOT_KEY=Fernet.generate_key().decode(), PV_VERIFY_BOTS="yes"),
            patch("bots.Bot.call", call),
            patch("bots.Bot.identify", return_value={"id": 123, "username": "ExampleBot"}),
        ):
            post = lambda **x: self.admin.post("/api/v1/admin/bots", json=dict(data, **x))
            self.assertEqual(post(owner_id="123").status_code, 409)
            saved = post()
            self.assertEqual(saved.json(), {"ok": True, "username": "ExampleBot", "reached": False, "premium": False})
            made = next(f["secret_token"] for m, f in sent if m == "setWebhook")
            self.assertGreaterEqual(len(made), 32)
            self.secret = {"x-telegram-bot-api-secret-token": made}
            self.assertIn("رسید", self.send(self.update("/start", peer=901)).json()["text"])
            version = lambda: self.admin.get("/api/v1/admin/bots").json()["sales"]["version"]

            # The saved token is enough to try again, now with Premium on the owner's side.
            def premium(bot, method, **fields):
                sent.append((method, fields))
                if method == "getStickerSet":
                    return {"stickers": [{"emoji": "🌐", "custom_emoji_id": "77"}, {"emoji": "✅", "custom_emoji_id": "78"}]}
                return {"entities": [{"type": "custom_emoji"}]} if method == "sendMessage" else True

            with patch("bots.Bot.call", premium):
                again = post(token="", version=version(), pack="https://t.me/addemoji/Mine").json()
            self.assertEqual((again["reached"], again["premium"]), (True, True))
            self.assertIn("Mine", [f.get("name") for m, f in sent if m == "getStickerSet"])
            self.secret = {"x-telegram-bot-api-secret-token": [f for m, f in sent if m == "setWebhook"][-1]["secret_token"]}
            site = self.send(self.update("/start", peer=901)).json()["reply_markup"]["inline_keyboard"][0][1]
            self.assertEqual((site["icon_custom_emoji_id"], site["text"]), ("77", "پنل مدیریت"))
            self.assertEqual(post(token="", version=version(), disconnect=True).status_code, 200)
            self.assertEqual(sent[-1][0], "deleteWebhook")
            self.assertEqual(self.send(self.update("/start", peer=901)).status_code, 403)

    def test_bot_menu_and_messages(self):
        import io
        import json
        import worker
        from PIL import Image
        from cryptography.fernet import Fernet
        from telegram import Refused

        def clean():
            with gate.conn(True) as c:
                for table in ("provider_service", "proof", "ledger", "sale", "service", "resource", "jobs", "bots"):
                    c.execute("DELETE FROM " + table)

        self.addCleanup(clean)
        self.enter()
        plan = lambda **x: json.dumps(dict(dict(category="config", days=30, gb=50, price=120000, type_id="t", rules="قوانین <تست>"), **x))
        with patch.dict(os.environ, PV_KEY=Fernet.generate_key().decode()):
            with gate.conn(True) as c:
                c.execute("DELETE FROM resource")
                c.execute("DELETE FROM jobs")
                c.execute("INSERT INTO bots(kind,identity,owner_id,version) VALUES('sales',?,'901','1') ON CONFLICT(kind) DO UPDATE SET identity=excluded.identity,owner_id='901'",
                          (os.environ["PV_BOT_NAME"],))
                c.execute("UPDATE member SET peer='123',bot=?,linkedAt=1,alerts=0 WHERE id=?", (os.environ["PV_BOT_NAME"], self.key))
                for kind, id, body, on in [
                    ("type", "t", json.dumps(dict(title="اکونومی", category="config")), 1),
                    ("type", "off", json.dumps(dict(title="خاموش", category="config")), 0),
                    ("plan", "a", plan(title="پنجاه"), 1), ("plan", "b", plan(title="پنهان", type_id="off"), 1),
                    ("plan", "z", plan(title="بسته"), 0),
                    ("plan", "p", plan(title="یک ترا", category="panel", type_id="", gb=1024), 1)]:
                    c.execute("INSERT INTO resource VALUES(?,?,?,?)", (kind, id, json.dumps(dict(json.loads(body), id=id)), on))
                add = "INSERT INTO service(id,uid,kind,title,credential,ends,capacity,used,archived) VALUES(?,?,'config',?,'secret-link',?,?,?,?)"
                now = gate.now()
                c.execute(add, ("s1", self.key, "گوشی", now + 5 * 86400, 50 * 10**9, 125 * 10**8, 0))
                c.execute(add, ("s2", self.key, "نامحدود", 0, 0, 3 * 10**9, 0))
                c.execute(add, ("s3", self.key, "قدیمی", now - 5, 10**9, 0, 0))
                c.execute(add, ("s4", self.key, "بایگانی", 0, 0, 0, 1))
                c.execute("INSERT INTO sale(id,uid,service_id,method,amount,snapshot,state,delivery,created,expires,idem,request_hash) VALUES('o',?,'s1','wallet',120000,?,'approved','delivered',?,0,'i','h')",
                          (self.key, json.dumps({"plan": dict(json.loads(plan(title="پنجاه")), id="a")}), now - 3 * 86400))
                c.execute("UPDATE member SET balance=130000 WHERE id=?", (self.key,))
                for kind, id, body in [("card", "k", dict(title="ملت", destination="6104330000000000")),
                                       ("crypto", "u", dict(title="تتر", destination="Taddress", network="TRC20", price=60000, precision=2))]:
                    c.execute("INSERT INTO resource VALUES(?,?,?,1)", (kind, id, json.dumps(dict(body, id=id))))
            pages = []

            def see(answer):
                out = answer.json()
                pages.append(out)
                return out

            def press(action, peer=123):
                body = self.update(peer=peer)
                msg = body.pop("message")
                body["callback_query"] = {"id": "1", "from": msg["from"], "data": action,
                                          "message": {"message_id": 5, "chat": msg["chat"]}}
                return self.send(body)

            def tap(out, label):
                found = [b for row in out["reply_markup"]["inline_keyboard"] for b in row if label in b["text"]]
                self.assertTrue(found, (label, out))
                return see(press(found[0]["callback_data"]))

            flat = lambda out: [b["text"] for row in out["reply_markup"]["inline_keyboard"] for b in row]
            say = lambda text: see(self.send(self.update(text)))
            count = lambda: gate_count("SELECT count(*) FROM sale")

            def gate_count(query):
                with gate.conn() as c:
                    return c.execute(query).fetchone()[0]

            with patch("bots.valid_hook", return_value=True), patch("bots.client") as client:
                menu = say("/start")
                self.assertEqual(menu["method"], "sendMessage")
                self.assertIn("۲</b> از ۳", menu["text"])
                mine = tap(menu, "سرویس‌های من")
                self.assertEqual((mine["method"], mine["message_id"]), ("editMessageText", 5))
                client.return_value.call.assert_called_with("answerCallbackQuery", callback_query_id="1")
                self.assertNotIn("بایگانی", str(mine))
                one = tap(mine, "گوشی")
                for part in ("🟢 فعال", "۱۲٫۵ گیگابایت", "▰▰▱", "۲۵٪", "۵ روز مانده"):
                    self.assertIn(part, one["text"])
                self.assertNotIn("secret-link", str(one))
                self.assertIn("خاموش", str(tap(one, "هشدار")))

                # Renewal offers its own type only, and paying twice is one order.
                choices = tap(one, "تمدید")
                self.assertEqual([x for x in flat(choices) if "تومان" in x], ["⭐ پلن فعلی · پنجاه · ۱۲۰٬۰۰۰ تومان"])
                page = tap(choices, "پنجاه")
                sure = tap(page, "کیف پول")
                self.assertEqual(count(), 1)
                paid = tap(sure, "بله")
                self.assertIn("پرداخت شد", paid["text"])
                tap(sure, "بله")
                self.assertEqual(count(), 2)
                self.assertEqual(gate_count("SELECT balance FROM member WHERE role='user'"), 10000)
                self.assertEqual(gate_count("SELECT requested FROM sale WHERE method='wallet' AND idem<>'i'"), "s1")

                # A new purchase by card, its receipt sent as a photo.
                kinds = tap(menu, "خرید")
                self.assertEqual(flat(kinds), ["💎 اکونومی", "💎 پنل نمایندگی", "🏠 منوی اصلی"])
                self.assertIn("۱ ترابایت", tap(kinds, "پنل")["text"])
                page = tap(tap(kinds, "اکونومی"), "پنجاه")
                self.assertNotIn("کیف پول", str(flat(page)))
                self.assertNotIn("آنلاین", str(flat(page)))
                bill = tap(page, "کارت به کارت")
                self.assertIn("<code>6104330000000000</code>", bill["text"])
                self.assertEqual(bill["reply_markup"]["inline_keyboard"][0][0]["copy_text"], {"text": "6104330000000000"})
                picture = io.BytesIO()
                Image.new("RGB", (8, 8), "red").save(picture, "PNG")
                client.return_value.download.return_value = picture.getvalue()
                body = self.update("")
                body["message"].pop("text")
                body["message"].update(photo=[{"file_id": "small"}, {"file_id": "big"}], caption="کارت ۱۲۳۴", forward_origin={})
                self.assertIn("رسید دریافت شد", see(self.send(body))["text"])
                client.return_value.download.assert_called_with("big")
                self.assertEqual(gate_count("SELECT last4 FROM proof"), "1234")
                self.assertEqual(gate_count("SELECT count(*) FROM sale WHERE state='pending_review'"), 1)
                body["update_id"] += 1000
                self.assertIn("در انتظار رسید ندارید", see(self.send(body))["text"])

                # Crypto by transaction id; a cancelled order takes nothing more.
                bill = tap(tap(tap(kinds, "اکونومی"), "پنجاه"), "تتر")
                self.assertIn("<b>2.00</b>", bill["text"])
                self.assertIn("لغو شد", tap(bill, "لغو")["text"])
                self.assertIn("در انتظار رسید ندارید", say("a" * 64)["text"])
                tap(tap(tap(kinds, "اکونومی"), "پنجاه"), "تتر")
                self.assertIn("تراکنش ثبت شد", say("a" * 64)["text"])

                # The gateway gives a link; a price changed meanwhile is shown first.
                with patch("resid.configured", return_value=True), patch(
                        "resid.create_payment", return_value={"id": "L", "url": "https://pay.test/L", "total_amount_rial": 1200000}) as pay:
                    page = tap(tap(kinds, "اکونومی"), "پنجاه")
                    link = tap(page, "آنلاین")
                    self.assertEqual(link["reply_markup"]["inline_keyboard"][0][0]["url"], "https://pay.test/L")
                    self.assertNotIn("لغو", str(flat(link)))
                    page = tap(tap(kinds, "اکونومی"), "پنجاه")
                    with gate.conn(True) as c:
                        c.execute("UPDATE resource SET body=? WHERE kind='plan' AND id='a'", (plan(title="پنجاه", price=150000, id="a"),))
                    before = count()
                    self.assertIn("تغییر کرده", tap(page, "آنلاین")["text"])
                    self.assertEqual((count(), pay.call_count), (before, 1))

                history = tap(menu, "سفارش")
                self.assertIn("✅ پنجاه · ۳ روز پیش", flat(history))
                self.assertIn("🔔 اعلان: روشن", flat(tap(menu, "اعلان: خاموش")))
                tap(menu, "اطلاعیه")
                self.assertIn("متوجه نشدم", say("سلام")["text"])
                self.assertEqual(press("+h").json()["method"], "sendMessage")
                self.assertIn("در دسترس نیست", see(press("v:00000000"))["text"])
                see(press("zz:1:2"))
                self.silent("/admin")
                self.assertEqual(press("h", peer=567).content, b"")
                self.assertEqual(press("x" * 65).content, b"")

            # Telegram refuses a whole message for one bad tag or an overlong button.
            import re

            for out in pages:
                self.assertEqual(out["parse_mode"], "HTML")
                self.assertLessEqual(len(out["text"]), 4096)
                self.assertFalse(re.sub(r"</?(b|i|s|code)>", "", out["text"]).count("<"))
                for tag in ("b", "i", "s", "code"):
                    self.assertEqual(out["text"].count(f"<{tag}>"), out["text"].count(f"</{tag}>"))
                for row in out["reply_markup"]["inline_keyboard"]:
                    for b in row:
                        self.assertLessEqual(len(b.get("callback_data", "").encode()), 64)
                        self.assertIn(b.get("style", "primary"), ("primary", "success", "danger"))

            with gate.conn(True) as c:
                c.execute("UPDATE member SET alerts=1 WHERE id=?", (self.key,))
                c.execute("UPDATE bots SET emoji=? WHERE kind='sales'", (json.dumps({"🔔": "9"}),))
                c.execute("DELETE FROM jobs")
            # What happens on the site reaches both sides in Telegram.
            with gate.conn(True) as c:
                gate.shop.notify(c, self.key, "پرداخت تأیید شد.")
                gate.shop.tell_owner(c, "رسید تازه")
            sent = []

            class Fake:
                def identify(self):
                    return {"id": os.environ["PV_BOT_NAME"]}

                def call(self, method, **fields):
                    if "tg-emoji" in fields["text"]:
                        raise Refused()  # The owner's Premium has ended.
                    sent.append((fields["chat_id"], fields["text"]))

            with patch("bots.client", return_value=Fake()):
                while job := worker.claim():
                    worker.run(job)
            self.assertEqual(sorted(sent), [(123, "🔔 پرداخت تأیید شد."), (901, "رسید تازه")])
            self.assertIsNone(gate_count("SELECT emoji FROM bots WHERE kind='sales'"))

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
            with patch("bot_selection.now", return_value=gate.now() + 86401):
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
