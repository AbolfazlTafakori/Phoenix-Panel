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


FLOOD, gate.hurried = gate.hurried, lambda sender: False


class TestGate(unittest.TestCase):
    def setUp(self):
        with gate.conn(True) as c:
            for t in [
                "ticket_line",
                "ticket",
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
            patch("bots.Bot.call", side_effect=lambda method, **f: {"entities": []} if method == "sendMessage" else [] if method == "getCustomEmojiStickers" else True) as calls,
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
            calls.assert_any_call("setWebhook", url="https://testserver/bot/sales", secret_token=hook, allowed_updates='["message","callback_query","pre_checkout_query"]')
            self.assertEqual([x.args[0] for x in calls.call_args_list], ["setWebhook", "setMyCommands", "setMyCommands", "setChatMenuButton", "setChatMenuButton", "getCustomEmojiStickers", "sendMessage"])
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
        import botemoji
        import bots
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
            self.assertIn("فروش: <b>", self.send(self.update("/admin", peer=901)).json()["text"])
            version = lambda: self.admin.get("/api/v1/admin/bots").json()["sales"]["version"]

            # The saved token is enough to try again, now with Premium on the owner's side.
            def premium(bot, method, **fields):
                sent.append((method, fields))
                if method == "getCustomEmojiStickers":
                    return [{"custom_emoji_id": botemoji.BUTTON["🌐"]}, {"custom_emoji_id": botemoji.TEXT["👑"]}]
                return {"entities": [{"type": "custom_emoji"}]} if method == "sendMessage" else True

            with patch("bots.Bot.call", premium):
                again = post(token="", version=version()).json()
            self.assertEqual((again["reached"], again["premium"]), (True, True))
            self.assertTrue(self.admin.get("/api/v1/admin/bots").json()["sales"]["premium"])
            self.secret = {"x-telegram-bot-api-secret-token": [f for m, f in sent if m == "setWebhook"][-1]["secret_token"]}
            page = self.send(self.update("/admin", peer=901)).json()
            site = next(b for r in page["reply_markup"]["inline_keyboard"] for b in r if "web_app" in b)
            self.assertEqual((site["icon_custom_emoji_id"], site["text"]), (botemoji.BUTTON["🌐"], "پنل وب"))
            self.assertIn(f'<tg-emoji emoji-id="{botemoji.TEXT["👑"]}">👑</tg-emoji>', page["text"])
            # One Telegram did not name is left plain.
            self.assertNotIn("icon_custom_emoji_id", page["reply_markup"]["inline_keyboard"][-1][0])

            # An update with other emoji: plain until the worker has checked them, once.
            sent.clear()
            with patch("botemoji.VERSION", 99), patch("bots.checked", 0), patch("bots.Bot.call", premium):
                self.assertNotIn("tg-emoji", self.send(self.update("/admin", peer=901)).json()["text"])
                old = self.secret
                bots.refresh_emoji()
                # Telegram was asked for the new kinds of update too, with a secret of its own.
                self.assertEqual(self.client_with(old).status_code, 403)
                self.secret = {"x-telegram-bot-api-secret-token": [f for m, f in sent if m == "setWebhook"][-1]["secret_token"]}
                self.assertIn("tg-emoji", self.send(self.update("/admin", peer=901)).json()["text"])
                bots.checked = 0
                bots.refresh_emoji()
                self.assertEqual([m for m, _ in sent].count("sendMessage"), 1)
            self.assertEqual(post(token="", version=version(), disconnect=True).status_code, 200)
            self.assertEqual(sent[-1][0], "deleteWebhook")
            self.assertEqual(self.send(self.update("/admin", peer=901)).status_code, 403)

    def test_bot_menu_and_messages(self):
        import io
        import json
        import botemoji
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
                    ("type", "t2", json.dumps(dict(title="حرفه‌ای", category="config")), 1),
                    ("plan", "a2", plan(title="صد", type_id="t2", price=900000), 1),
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
                out["text"] = gate.salesbot.unaired(out["text"])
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
                self.assertIn("2</b> از 3", menu["text"])
                mine = tap(menu, "سرویس‌های من")
                self.assertEqual((mine["method"], mine["message_id"]), ("editMessageText", 5))
                client.return_value.call.assert_called_with("answerCallbackQuery", callback_query_id="1")
                self.assertNotIn("بایگانی", str(mine))
                self.assertIn("کانفیگ: <b>2</b> فعال از 3", mine["text"])
                self.assertIn("پنل نمایندگی: ندارید", mine["text"])
                mine = tap(mine, "کانفیگ")
                one = tap(mine, "گوشی")
                self.assertIn("🟢 فعال", flat(one))
                for part in ("12.5 گیگابایت", "▰▰▱", "25%", "5 روز مانده"):
                    self.assertIn(part, one["text"])
                self.assertNotIn("secret-link", str(one))
                self.assertIn("خاموش", str(tap(one, "هشدار")))

                # Renewal offers its own type only, and paying twice is one order.
                choices = tap(one, "تمدید")
                self.assertEqual([x for x in flat(choices) if "تومان" in x], ["⭐ پلن فعلی · پنجاه · 120,000 تومان"])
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
                self.assertEqual(flat(kinds), ["⚡ برای خودم می‌خواهم", "🖥 برای فروش می‌خواهم", "🏠 منوی اصلی"])
                self.assertIn("1 ترابایت", tap(kinds, "برای فروش")["text"])
                kinds = tap(kinds, "برای خودم")
                self.assertEqual(flat(kinds), ["💎 اکونومی", "💎 حرفه‌ای", "🔙 بازگشت"])
                page = tap(tap(kinds, "اکونومی"), "پنجاه")
                self.assertNotIn("موجودی", str(flat(page)))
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
                    self.assertIn("همین حالا تغییر کرد", tap(page, "آنلاین")["text"])
                    self.assertEqual((count(), pay.call_count), (before, 1))

                # The wallet: a sum from the buttons by gateway, one typed by card.
                paid_link = {"id": "W", "url": "https://pay.test/W", "total_amount_rial": 2000000}
                with patch("resid.configured", return_value=True), patch("resid.create_payment", return_value=paid_link), patch(
                        "resid.verify_webhook", return_value=True):
                    bill = tap(tap(tap(menu, "شارژ"), "200,000"), "آنلاین")
                    self.assertEqual(bill["reply_markup"]["inline_keyboard"][0][0]["url"], "https://pay.test/W")
                    order_ref = gate_count("SELECT id FROM sale WHERE snapshot LIKE '%topup%'")
                    for delivery in ("1", "2"):
                        self.assertEqual(self.user.post("/pay/resid", headers={"x-resid-delivery-id": delivery}, json={
                            "event": "payment_link.paid", "data": {"order_ref": order_ref, "payment_link_id": "W", "total_rial": 2000000}}).status_code, 200)
                balance = lambda: gate_count("SELECT balance FROM member WHERE role='user'")
                self.assertEqual(balance(), 210000)
                self.assertIn("انجام شد", tap(bill, "بررسی")["text"])
                bill = tap(say("۱۵۰٬۰۰۰ تومان"), "کارت به کارت")
                picture = io.BytesIO()
                Image.new("RGB", (9, 9), "blue").save(picture, "PNG")
                client.return_value.download.return_value = picture.getvalue()
                body["update_id"] += 1000
                self.assertIn("رسید دریافت شد", see(self.send(body))["text"])
                with gate.conn() as c:
                    top = c.execute("SELECT * FROM sale WHERE state='pending_review' AND snapshot LIKE '%topup%'").fetchone()
                self.assertFalse(top["review_required"])
                decide = lambda **x: self.admin.post("/api/v1/admin/orders/" + top["id"], json=x).status_code
                self.assertEqual(decide(action="approve"), 200)
                self.assertEqual(decide(action="approve"), 409)
                self.assertEqual(balance(), 210000 + top["amount"])
                self.assertEqual(decide(action="revoke", reason="x", refund=True), 409)
                self.assertEqual(decide(action="revoke", reason="برگشت خورد"), 200)
                self.assertEqual(balance(), 210000)
                self.assertIn("باید بین", say("500")["text"] + say("5000")["text"])
                me = tap(menu, "حساب کاربری")
                for part in ("Example Test", "member1", "210,000 تومان", "عضویت: <b>14"):
                    self.assertIn(part, me["text"])
                self.assertIn("شارژ کیف پول", tap(me, "گردش")["text"])
                self.assertIn("گردش", str(flat(say("/wallet"))))
                self.assertIn("در دسترس نیست", see(press("t:00000000"))["text"])
                for odd in ("c:x", "l:panel", "e:abc", "e:1", "f:1:g:-:1", "f:abc:z:-:1"):
                    self.assertIn("⚠️", see(press(odd))["text"], odd)

                history = tap(me, "سفارش")
                self.assertIn("✅ پنجاه · 3 روز پیش", flat(history))
                self.assertIn("❌ خاموش", flat(me))
                self.assertIn("✅ روشن", flat(tap(me, "اعلان تلگرام")))
                tap(me, "اطلاعیه")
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
                self.assertFalse(re.sub(r"</?(b|i|s|code|blockquote)>", "", out["text"]).count("<"), out["text"])
                for tag in ("b", "i", "s", "code", "blockquote"):
                    self.assertEqual(out["text"].count(f"<{tag}>"), out["text"].count(f"</{tag}>"))
                for row in out["reply_markup"]["inline_keyboard"]:
                    for b in row:
                        self.assertLessEqual(len(b.get("callback_data", "").encode()), 64)
                        self.assertIn(b.get("style", "primary"), ("primary", "success", "danger"))

            with gate.conn(True) as c:
                c.execute("UPDATE member SET alerts=1 WHERE id=?", (self.key,))
                c.execute("UPDATE bots SET emoji=? WHERE kind='sales'", (json.dumps({"v": botemoji.VERSION, "t": {"🔔": "9"}}),))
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
            self.assertEqual(sorted(sent), [(123, "🔔\u00a0\u00a0 پرداخت تأیید شد."), (901, "🔔\u00a0\u00a0 رسید تازه")])
            self.assertNotIn("9\"", gate_count("SELECT emoji FROM bots WHERE kind='sales'"))

    def opened(self, peer=123, age=0, token="1:" + "t" * 30, **more):
        """What Telegram hands the mini app window, signed as Telegram signs it."""
        import hashlib, hmac, json
        from urllib.parse import urlencode

        fields = dict(auth_date=str(gate.now() - age), query_id="q", user=json.dumps({"id": peer, "first_name": "سارا"}), signature="s", **more)
        lines = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        return urlencode(dict(fields, hash=hmac.new(secret, lines.encode(), hashlib.sha256).hexdigest()))

    def client_with(self, secret):
        now_is, self.secret = self.secret, secret
        try:
            return self.send(self.update("/admin", peer=901))
        finally:
            self.secret = now_is

    def test_flood(self):
        gate.presses.clear()
        with patch("access.time.monotonic", side_effect=[i * 0.1 for i in range(40)] + [100]):
            answers = [FLOOD("5") for _ in range(41)]
        self.assertEqual(answers.count(True), 10)
        self.assertFalse(answers[-1])
        self.assertFalse(FLOOD("6"))

    def test_owner_shops(self):
        """The owner starts as any customer, crosses to the owner's menu and back, and the site
        opened from each menu is that menu's: the panel is never opened by Telegram alone."""
        from types import SimpleNamespace

        def go(text=None, press=None):
            body = self.update(text or "x", peer=901)
            if press:
                msg = body.pop("message")
                body["callback_query"] = {"id": "1", "from": msg["from"], "data": press, "message": {"message_id": 5, "chat": msg["chat"]}}
            return self.send(body).json()

        keys = lambda out: [b.get("callback_data") or b.get("web_app", {}).get("url") for r in out["reply_markup"]["inline_keyboard"] for b in r]

        def clean():
            with gate.conn(True) as c:
                c.execute("DELETE FROM bots")
                c.execute("DELETE FROM session WHERE uid IN (SELECT id FROM member WHERE peer='901')")
                c.execute("DELETE FROM member WHERE peer='901'")

        self.addCleanup(clean)
        with gate.conn(True) as c:
            c.execute("INSERT INTO bots(kind,identity,owner_id,version,token) VALUES('sales',?,'901','1','x')", (os.environ["PV_BOT_NAME"],))
        with patch("bots.valid_hook", return_value=True), patch("bots.client", return_value=SimpleNamespace(token="1:" + "t" * 30, call=lambda *a, **k: {})):
            shop = go("/start")
            self.assertIn("~b", keys(shop))
            self.assertEqual(keys(shop)[-1], "h")
            self.assertIn("https://testserver/app", keys(shop))
            self.assertIn("متوجه نشدم", go("zzzz")["text"])
            desk = go(press="h")
            self.assertIn("مدیریت", desk["text"])
            self.assertIn("https://testserver/app?desk=1", keys(desk))
            self.assertEqual(keys(desk)[-1], "~h")
            self.assertNotIn("متوجه نشدم", go("zzzz")["text"])
            self.assertIn("~b", keys(go(press="~h")))
            self.assertIn("مدیریت", go("/admin")["text"])
            self.assertIn("~b", keys(go("/start")))
            with gate.conn() as c:
                mine = list(c.execute("SELECT id,username,password,role FROM member WHERE peer='901'"))
            self.assertEqual(len(mine), 1)
            self.assertEqual((mine[0]["role"], mine[0]["password"]), ("user", "!"))

            phone = browser()
            opens = lambda desk: phone.post("/account/telegram", json={"data": self.opened(peer=901), "desk": desk}).json()
            who = lambda: phone.get("/members/me").json().get("role")
            # Signed in as a customer, then the owner's button: out of the customer's page, to the password.
            self.assertEqual(opens(False), {"signed": True, "owner": True})
            self.assertEqual(who(), "user")
            self.assertEqual(opens(True), {"signed": False, "owner": True})
            self.assertIsNone(who())
            # With the password given once, each button goes to its own side and back.
            with gate.conn(True) as c:
                admin = c.execute("SELECT id FROM member WHERE role='admin'").fetchone()["id"]
                c.execute("INSERT INTO session VALUES(?,?,?)", (gate.digest("k" * 43), admin, gate.now() + 3600))
            phone.cookies.set(gate.COOKIE, "k" * 43, domain="testserver.local", path="/")
            for _ in range(2):
                self.assertEqual(who(), "admin")
                self.assertTrue(opens(False)["signed"])
                self.assertEqual(who(), "user")
                self.assertTrue(opens(True)["signed"])
            self.assertEqual(who(), "admin")
            # Signing out ends both.
            opens(False)
            phone.post("/account/logout", json={})
            self.assertEqual(opens(True)["signed"], False)
            self.assertIsNone(who())
            # Anyone else asking for the panel gets their own page.
            self.assertEqual(phone.post("/account/telegram", json={"data": self.opened(peer=555), "desk": True}).json(), {"signed": False, "owner": False})

    def test_mini_app(self):
        from types import SimpleNamespace

        page = self.user.get("/app")
        self.assertIn("frame-ancestors https://web.telegram.org", page.headers["content-security-policy"])
        self.assertNotIn("x-frame-options", page.headers)
        self.assertEqual(self.user.get("/health").headers["x-frame-options"], "DENY")
        self.assertNotIn("%%NONCE%%", page.text)
        self.enter()
        with gate.conn(True) as c:
            c.execute("INSERT INTO bots(kind,identity,owner_id,version,token) VALUES('sales',?,'901','1','x')", (os.environ["PV_BOT_NAME"],))
        sign = lambda who, data, framed=False: who.post("/account/telegram", json={"data": data, "framed": framed})
        with patch("bots.client", return_value=SimpleNamespace(token="1:" + "t" * 30)):
            phone = browser()
            # Known to Telegram, not to us: the site's own sign-in stays.
            self.assertEqual(sign(phone, self.opened()).json(), {"signed": False, "owner": False})
            self.assertEqual(phone.get("/members/me").status_code, 403)
            self.assertEqual(phone.post("/pair/telegram", json={"data": self.opened()}).status_code, 403)
            # Signed in with the password, the member links the Telegram that opened it.
            self.assertEqual(self.user.post("/pair/telegram", json={"data": self.opened(token="2:" + "t" * 30)}).status_code, 403)
            self.assertEqual(self.user.post("/pair/telegram", json={"data": self.opened(peer=901)}).status_code, 409)
            self.assertEqual(self.user.post("/pair/telegram", json={"data": self.opened()}).status_code, 200)
            self.assertEqual(self.user.post("/pair/telegram", json={"data": self.opened(peer=124)}).status_code, 409)
            good = self.opened()
            for bad in (self.opened(token="2:" + "t" * 30), self.opened(age=4000), self.opened(age=-600), good.replace("q", "z", 1),
                        good.replace("123", "124"), "", "hash=", "hash=%D8%A7", self.opened(peer="123")):
                self.assertEqual(sign(phone, bad).status_code, 403, bad)
            answer = sign(phone, good)
            self.assertEqual(answer.json(), {"signed": True, "owner": False})
            self.assertIn("samesite=strict", answer.headers["set-cookie"].lower())
            self.assertEqual(phone.get("/members/me").status_code, 200)
            # Telegram's web client shows the site in a frame, with a cookie of its own there.
            answer = sign(browser(), good, True)
            for cookie in answer.headers.get_list("set-cookie"):
                self.assertIn("samesite=none; secure; partitioned", cookie.lower())
            self.assertEqual(len(answer.headers.get_list("set-cookie")), 2)
            # Telegram alone never opens the management panel.
            boss = browser()
            self.assertEqual(sign(boss, self.opened(peer=901)).json(), {"signed": True, "owner": True})
            self.assertEqual(boss.get("/members/me").json()["role"], "user")
            self.assertEqual(boss.get("/api/v1/admin/report").status_code, 403)
            self.decide("approved", "rejected")
            self.assertEqual(sign(phone, good).json(), {"signed": False, "owner": False})
            self.assertEqual(phone.get("/members/me").status_code, 403)

    def test_owner_menu(self):
        import json, re
        from cryptography.fernet import Fernet

        def clean():
            with gate.conn(True) as c:
                for table in ("entitlement", "proof", "ledger", "sale", "service", "resource", "jobs", "bots"):
                    c.execute("DELETE FROM " + table)

        self.addCleanup(clean)
        self.request_access()
        got, pages = [], []

        def see(answer):
            pages.append(answer.json())
            pages[-1]["text"] = gate.salesbot.unaired(pages[-1]["text"])
            return pages[-1]

        def raw(action, told="", peer=901):
            body = self.update(peer=peer)
            msg = body.pop("message")
            body["callback_query"] = {"id": "1", "from": msg["from"], "data": action,
                                      "message": {"message_id": 5, "chat": msg["chat"], "text": told}}
            return self.send(body)

        def tap(out, label):
            found = [b for row in out["reply_markup"]["inline_keyboard"] for b in row if label in b["text"]]
            self.assertTrue(found, (label, out))
            return see(raw(found[0]["callback_data"], re.sub("<[^>]+>", "", out["text"])))

        def say(text, to=None, peer=901):
            body = self.update(text, peer=peer)
            if to:
                body["message"]["reply_to_message"] = {"text": re.sub("<[^>]+>", "", to["text"])}
            return see(self.send(body))

        def one(query, *values):
            with gate.conn() as c:
                return c.execute(query, values).fetchone()[0]

        plan = dict(id="a", title="پنجاه <گیگ>", category="config", days=30, gb=50, price=120000, rules="1", version=3)
        with patch.dict(os.environ, PV_KEY=Fernet.generate_key().decode(), PV_BACKUP_KEY=Fernet.generate_key().decode()), patch(
                "bots.valid_hook", return_value=True), patch("bots.client") as client:
            with gate.conn(True) as c:
                c.execute("DELETE FROM resource")
                c.execute("INSERT INTO bots(kind,identity,owner_id,version) VALUES('sales',?,'901','1')", (os.environ["PV_BOT_NAME"],))
                c.execute("INSERT INTO resource VALUES('plan','a',?,1)", (json.dumps(plan),))
                c.execute("INSERT INTO resource VALUES('lesson','l',?,1)", (json.dumps(dict(id="l", title="اتصال", steps="نصب\nورود", video="https://v.test/1")),))
            home = say("/admin")
            member = tap(tap(home, "عضویت"), "Example")
            self.assertIn("در انتظار تأیید", member["text"])
            member = tap(member, "تأیید عضویت")
            self.assertEqual(one("SELECT status FROM member WHERE id=?", self.key), "approved")
            self.assertIn("⚠️", tap(pages[-2], "تأیید عضویت")["text"])
            with gate.conn(True) as c:
                c.execute("UPDATE member SET peer='123',bot=?,linkedAt=1,alerts=1 WHERE id=?", (os.environ["PV_BOT_NAME"], self.key))

            # The balance: asked by typing, confirmed once.
            ask = tap(member, "تغییر موجودی")
            self.assertEqual((ask["method"], ask["reply_markup"]["force_reply"]), ("sendMessage", True))
            self.assertIn("با عدد", say("زیاد", ask)["text"])
            self.assertIn("کمتر", say("-5", ask)["text"])
            sure = say("۵۰۰٬۰۰۰ تومان", ask)
            self.assertEqual(one("SELECT balance FROM member WHERE id=?", self.key), 0)
            tap(sure, "بله")
            tap(sure, "بله")
            self.assertEqual(one("SELECT balance FROM member WHERE id=?", self.key), 500000)

            # A receipt: seen, approved with a warning, delivered by hand; another refused.
            with gate.conn(True) as c:
                for id, late in (("s1", 1), ("s2", 0)):
                    c.execute("INSERT INTO sale(id,uid,method,amount,snapshot,state,created,expires,idem,request_hash,review_required) VALUES(?,?,'card',?,?,'pending_review',?,0,?,'h',?)",
                              (id, self.key, 120000 + late, json.dumps({"plan": plan}), gate.now(), id, late))
                    c.execute("INSERT INTO proof VALUES(?,?,'1234',?,?)", (id, "telegram/" + id, b"jpeg", id))
            queue = tap(say("/admin"), "رسیدها")
            self.assertEqual(sum("پنجاه" in b["text"] for r in queue["reply_markup"]["inline_keyboard"] for b in r), 2)
            ref = gate.salesbot.short
            order = see(raw("i:" + ref("s1")))
            self.assertEqual(raw("z:" + ref("s1")).content, b"")
            self.assertEqual(client.return_value.call.call_args_list[-1].args[0], "sendPhoto")
            sure = tap(order, "تأیید")
            self.assertIn("دیرهنگام", sure["text"])
            order = tap(sure, "بله")
            self.assertIn("آماده‌سازی", order["text"])
            self.assertIn("تحویل شد", say("vless://x", tap(order, "تحویل دستی"))["text"])
            self.assertEqual(one("SELECT count(*) FROM service WHERE uid=?", self.key), 1)
            no = tap(see(raw("i:" + ref("s2"))), "❌ رد")
            self.assertIn("رسید <تار>".replace("<", "&lt;").replace(">", "&gt;"), say("رسید <تار>", tap(no, "علت دیگر"))["text"])
            self.assertEqual(one("SELECT state FROM sale WHERE id='s2'"), "rejected")

            # A service: the change runs after the reply, and once.
            item = tap(tap(see(raw("m:" + ref(self.key))), "سرویس‌ها"), "پنجاه")
            ends = one("SELECT ends FROM service")
            sure = tap(item, "7 روز")
            with patch("bots.deliver") as deliver:
                tap(sure, "بله")
                self.assertIn("انجام شد", deliver.call_args.args[2][0])
                self.assertIn("⚠️", tap(sure, "بله")["text"])
                self.assertEqual(one("SELECT ends FROM service"), ends + 7 * 86400)
                tap(tap(item, "تعلیق"), "بله")
            self.assertEqual(one("SELECT paused FROM service"), 1)

            # Plans and switches.
            page = tap(tap(home, "پلن"), "پنجاه")
            tap(say("150000", tap(page, "قیمت")), "بله")
            self.assertEqual(json.loads(one("SELECT body FROM resource WHERE kind='plan'"))["price"], 150000)
            self.assertIn("⚠️", tap(page, "خاموش")["text"])
            tap(tap(tap(home, "پلن"), "پنجاه"), "خاموش")
            self.assertEqual(one("SELECT enabled FROM resource WHERE kind='plan'"), 0)
            tap(tap(tap(tap(home, "تنظیمات ربات"), "وضعیت دکمه"), "فروش"), "بله")
            self.assertFalse(json.loads(one("SELECT body FROM resource WHERE kind='settings'"))["sales"])
            self.assertIn("فروش متوقف", say("/admin")["text"])

            # A message to everyone is shown first, and sent once.
            text = "خبر <تازه>\nخط دوم"
            sure = say(text, tap(tap(home, "بخش پیام"), "همهٔ"))
            tell = {**sure, "text": sure["text"].replace("&lt;", "‹").replace("&gt;", "›")}
            tap(tell, "بفرست")
            tap(tell, "بفرست")
            self.assertEqual(one("SELECT count(*) FROM notice WHERE body LIKE 'خبر%خط دوم'"), 1)

            # The member writes to support and reads the answer.
            menu = say("/start", peer=123)
            self.assertEqual([b["web_app"]["url"] for r in menu["reply_markup"]["inline_keyboard"] for b in r if "web_app" in b], ["https://testserver/app"])
            self.assertIn("نصب", see(raw(next(b["callback_data"] for r in menu["reply_markup"]["inline_keyboard"] for b in r if "آموزش" in b["text"]), peer=123))["text"] + see(raw("j:" + ref("l"), peer=123))["text"])
            question = see(raw("+k", peer=123))
            self.assertIn("رسید", say("سلام " * 60, question, peer=123)["text"])
            job = json.loads(one("SELECT body FROM jobs WHERE kind='owner' ORDER BY due DESC,id LIMIT 1") if one("SELECT count(*) FROM jobs WHERE kind='owner'") == 1
                             else one("SELECT body FROM jobs WHERE kind='owner' AND body LIKE '%f:reply%'"))
            screen = gate.bots.owner_screen(job["body"], job["buttons"])
            answer = see(raw(screen[1][0][0][1]))
            self.assertIn("فرستاده شد", say("پاسخ", answer)["text"])
            self.assertEqual(one("SELECT count(*) FROM notice WHERE body='💬 پاسخ پشتیبانی' || char(10) || char(10) || 'پاسخ'"), 1)
            for _ in range(10):
                last = say("باز", question, peer=123)
            self.assertIn("⚠️", last["text"])
            self.assertEqual(self.send(self.update("ا" * 200, peer=123)).content, b"")

            for action in ("h", "r", "d", "j", "u:0", "o:0", "o:1", "g:1", "g:7", "g:30", "e", "p", "l", "a", "b", "N", "S:" + ref(self.key)):
                self.assertNotIn("⚠️ ", see(raw(action))["text"].split("\n")[0], action)
            for odd in ("i:00000000", "K:x:1", "g:5", "X:" + ref("s2") + ":0", "f:x", "W:1:2:3", "A:x:1", "L:x:0"):
                self.assertIn("⚠️", see(raw(odd))["text"], odd)
            self.assertIn("Example Test", say("member1")["text"])
            self.assertIn("پیدا نشد", say("کسی نیست")["text"])
            # Blocking also ends the Telegram link; nobody else reaches this menu.
            tap(tap(see(raw("m:" + ref(self.key))), "مسدود"), "بله")
            self.assertEqual(self.send(self.update("/start", peer=123)).content, b"")
            self.assertEqual(raw("r", peer=567).content, b"")
        for out in pages:
            self.assertLessEqual(len(out["text"]), 4096)
            self.assertFalse(re.sub(r"</?(b|i|s|code|blockquote)>", "", out["text"]).count("<"), out["text"])
            for row in out["reply_markup"].get("inline_keyboard", []):
                for b in row:
                    self.assertLessEqual(len(b.get("callback_data", "").encode()), 64)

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
        self.assertEqual(self.send(self.update("/admin", peer=901)).json()["chat_id"], 901)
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
