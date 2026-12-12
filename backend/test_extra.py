import tempfile, unittest, os, sqlite3, secrets
from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from unittest.mock import patch

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + tmp.name + "/db",
    PV_ORIGIN="https://testserver",
    PV_TOTP="",
    PV_BOT_NAME="",
    PV_OWNER_ID="",
    PV_HOOK_SECRET="",
)
command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import legacy, drafts, access as a, recovery


class Extra(unittest.TestCase):
    def test_import(self):
        path = Path(tmp.name) / "old"
        c = sqlite3.connect(path)
        salt = secrets.token_hex(16)
        pw = secrets.token_urlsafe(24)
        c.execute(
            "CREATE TABLE member(id,username,fullName,phone,handle,salt,password,role,status,registered,peer)"
        )
        for i in range(2):
            c.execute(
                "INSERT INTO member VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(i),
                    "name" + str(i),
                    "كيان",
                    "",
                    "",
                    salt,
                    a.derive(pw, salt),
                    "user" if i else "admin",
                    "approved",
                    1700000000,
                    "123",
                ),
            )
        c.commit()
        c.close()
        self.assertEqual(legacy.migrate(path), 2)
        self.assertEqual(legacy.migrate(path, True), 2)
        self.assertEqual(legacy.migrate(path, True), 0)
        client = TestClient(
            a.app, base_url=a.ORIGIN, headers={"origin": a.ORIGIN, "x-pv": "1"}
        )
        data = dict(username="name0", password=pw)
        self.assertEqual(client.post("/account/login", json=data).status_code, 200)
        with a.conn() as c:
            r = c.execute("SELECT * FROM member WHERE id='0'").fetchone()
            self.assertTrue(r["password"].startswith("$argon2id$"))
            self.assertIsNone(r["peer"])
        self.assertEqual(
            client.get("/api/v1/admin/people", params={"q": "کیان"}).json()["total"], 1
        )
        for days in (7, 30, 90):
            response = client.get("/api/v1/admin/report", params={"days": days}).json()
            self.assertEqual(len(response["current"]), days)
            self.assertEqual(response["members"], {"approved": 1})
        self.assertTrue(
            client.get("/api/v1/admin/people?download=true").content.startswith(
                bytes.fromhex("efbbbf")
            )
        )
        with a.conn(True) as c:
            for i in range(510):
                c.execute(
                    """INSERT INTO member(id,username,fullName,phone,handle,salt,password,role,status,registered)
                VALUES(?,?,?,'','','','','user','pending',?)""",
                    (f"m{i}", f"test{i}", "=1+1", 1700000000 + i),
                )
        query = "/api/v1/admin/people?status=pending&page=999"
        result = client.get(query).json()
        self.assertEqual((result["page"], len(result["rows"])), (21, 10))
        self.assertIn("'=1+1", client.get("/api/v1/admin/people?download=true").text)
        ids = [r["id"] for r in result["rows"]]
        batch = client.post(
            "/api/v1/admin/batch", json={"ids": ids, "status": "approved"}
        )
        self.assertEqual(batch.json()["count"], 10)
        self.assertEqual(client.get(query).json()["page"], 20)
        recovery.reset("name0", secrets.token_urlsafe(24))
        self.assertEqual(client.get("/api/v1/data").status_code, 403)
        self.assertEqual(client.post("/account/login", json=data).status_code, 401)

    def test_drafts(self):
        path = Path(__file__).resolve().parents[1] / "reference"
        self.assertEqual(drafts.load(path), 31)
        self.assertEqual(drafts.load(path), 0)
        with a.conn() as c:
            self.assertEqual(
                c.execute("SELECT count(*) FROM resource WHERE enabled=1").fetchone()[
                    0
                ],
                0,
            )

    def test_otp(self):
        with patch.object(a, "now", return_value=59):
            self.assertEqual(
                a.otp_step("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", "287082"), 1
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
