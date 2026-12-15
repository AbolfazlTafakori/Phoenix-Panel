import os, secrets, tempfile, unittest, sqlite3
from pathlib import Path
from datetime import datetime
import httpx
from cryptography.fernet import Fernet, InvalidToken
from alembic import command
from alembic.config import Config

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + tmp.name + "/db",
    PV_BACKUP_KEY=Fernet.generate_key().decode(),
    PV_SCHEDULE="",
)
command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import archive, worker
from telegram import Bot, Unavailable
from database import conn


class Ops(unittest.TestCase):
    def test_chain_match(self):
        from dataclasses import replace
        from decimal import Decimal
        from providers import Transfer, matches

        expected = Transfer(
            "test", "TRON", "USDT", "destination", Decimal("6.500000"), 12, True
        )
        self.assertTrue(matches(replace(expected, confirmations=15), expected))
        for change in (
            {"units": Decimal("6.499999")},
            {"asset": "TRX"},
            {"network": "BSC"},
            {"txid": "other"},
            {"success": False},
            {"confirmations": 11},
            {"destination": "elsewhere"},
        ):
            self.assertFalse(matches(replace(expected, **change), expected))
        self.assertFalse(matches(None, expected))

    def test_webhook(self):
        import hashlib, hmac, webhooks
        from unittest.mock import patch, Mock

        params = {
            "PV_WEBHOOK_URL": "https://events.example.test/receive",
            "PV_WEBHOOK_HOST": "events.example.test",
            "PV_WEBHOOK_SECRET": secrets.token_urlsafe(34),
        }
        with patch.dict(os.environ, params):
            capture = Mock(return_value=200)
            webhooks.send("test-id", {"action": "deliver"}, capture)
            host, path, body, headers = capture.call_args.args
            self.assertEqual((host, path), ("events.example.test", "/receive"))
            signed = headers["X-Phoenix-Time"].encode() + b"." + body
            self.assertEqual(
                headers["X-Phoenix-Signature"],
                hmac.new(
                    params["PV_WEBHOOK_SECRET"].encode(), signed, hashlib.sha256
                ).hexdigest(),
            )
            with (
                patch(
                    "socket.getaddrinfo",
                    return_value=[(2, 1, 6, "", ("127.0.0.1", 443))],
                ),
                patch("socket.create_connection") as connect,
            ):
                with self.assertRaises(ValueError):
                    webhooks.send("other", {})
                connect.assert_not_called()
            with patch.dict(os.environ, PV_WEBHOOK_URL="https://other.invalid"):
                self.assertIsNone(webhooks.identity())

    def test_calendar(self):
        for zone in ("UTC", "Asia/Tehran"):
            at = int(
                datetime(2026, 12, 12, 0, tzinfo=worker.ZoneInfo(zone)).timestamp()
            )
            for mode, h in zip(
                ("1", "3", "6", "12", "daily", "weekly"), (1, 3, 6, 12, 24, 168)
            ):
                self.assertEqual(
                    worker.slots(at, mode, zone=zone),
                    [at, at + 3600 * h, at + 7200 * h],
                )
                self.assertEqual(
                    worker.slots(at + 1, mode, zone=zone)[0], at + 3600 * h
                )

    def test_restore(self):
        with conn(True) as c:
            c.execute("""INSERT INTO member(id,username,fullName,phone,handle,salt,password,role,status,registered)
                VALUES('m','member','user','','','','','user','approved',0)""")
            c.execute(
                "INSERT INTO service(id,uid,kind,title,credential,ends,capacity,used) VALUES('s','m','config','test','encrypted',?,100,80)",
                (worker.now() + 86400,),
            )
            c.execute("INSERT INTO session VALUES('ignored','m',999999999)")
            c.execute("INSERT INTO media(id,mime,bytes,created) VALUES('v','video/mp4',?,0)",
                      (b"\x00\x01\x02\x03",))
        worker.scan()
        worker.scan()
        blob = archive.dump()
        with self.assertRaises(InvalidToken):
            archive.read(blob[:-5])
        with self.assertRaises(InvalidToken):
            archive.read(blob[:30] + b"!!" + blob[32:])
        from unittest.mock import patch

        with (
            patch.dict(os.environ, PV_BACKUP_KEY=Fernet.generate_key().decode()),
            self.assertRaises(InvalidToken),
        ):
            archive.read(blob)
        path = archive.verify(blob, tmp.name)
        db = sqlite3.connect(path)
        self.assertEqual(db.execute("SELECT count(*) FROM notice").fetchone()[0], 2)
        self.assertEqual(db.execute("SELECT count(*) FROM session").fetchone()[0], 0)
        # Uploaded media now travels with the backup, bytes intact.
        self.assertEqual(db.execute("SELECT bytes FROM media WHERE id='v'").fetchone()[0],
                         b"\x00\x01\x02\x03")
        db.close()
        # Live restore refuses to overwrite a database that already holds data.
        with self.assertRaises(ValueError):
            archive.restore_live(blob)
        # Migration bundle = the encrypted backup plus the crypto keys, and
        # nothing server-specific (no database password).
        import tarfile
        with patch.dict(os.environ, PV_BACKUPS=tmp.name, PV_KEY=Fernet.generate_key().decode()):
            bundle = archive.export_bundle()
        with tarfile.open(bundle) as tar:
            self.assertEqual(set(tar.getnames()), {"backup.pv", "keys.env"})
            self.assertEqual(set(archive.read(tar.extractfile("backup.pv").read())),
                             set(archive.tables))
            keys = tar.extractfile("keys.env").read().decode()
        self.assertIn("PV_KEY=", keys)
        self.assertNotIn("POSTGRES_PASSWORD", keys)
        self.assertNotIn("PV_PORT", keys)
        # Replace-restore wipes the live data and reloads the backup atomically.
        with conn(True) as c:
            c.execute("INSERT INTO media(id,mime,bytes,created) VALUES('stray','x',?,0)",
                      (b"\xff",))
        counts = archive.restore_replace(blob)
        self.assertEqual(counts["media"], 1)
        with conn() as c:
            rows = list(c.execute("SELECT id,bytes FROM media"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "v")
        self.assertEqual(bytes(rows[0][1]), b"\x00\x01\x02\x03")

    def test_bot(self):
        calls = []

        def mock(req):
            method = req.url.path.split("/")[-1]
            calls.append(method)
            result = {
                "getMe": {"id": int(req.url.path[4]), "is_bot": True},
                "getChat": {"id": -10, "type": "supergroup"},
                "getChatMember": {"status": "administrator"},
                "sendDocument": {"message_id": 1},
            }[method]
            return httpx.Response(200, json={"ok": True, "result": result})

        sales, backup = [
            Bot(str(i) + ":" + secrets.token_urlsafe(24), httpx.MockTransport(mock))
            for i in (1, 2)
        ]
        blob = archive.dump()
        with self.assertRaises(Unavailable):
            backup.backup(backup, -10, None, blob)
        with self.assertRaises(Unavailable):
            backup.backup(sales, 10, None, blob)
        backup.backup(sales, -10, None, blob)
        self.assertEqual(calls.count("sendDocument"), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
