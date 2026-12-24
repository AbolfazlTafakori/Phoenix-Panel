"""Backups as the owner uses them. With PV_TEST_URL (a superuser on an empty PostgreSQL
database) the site runs under the limited role that migrate.py sets up, as in production."""
import io, json, os, secrets, tarfile, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
root = os.getenv("PV_TEST_URL")
os.environ.update(
    DATABASE_URL=root or "sqlite:///" + Path(tmp.name).as_posix() + "/db",
    PV_ORIGIN="https://testserver",
    PV_KEY=Fernet.generate_key().decode(),
    PV_BACKUP_KEY=Fernet.generate_key().decode(),
    PV_BACKUPS=str(Path(tmp.name) / "points"),
)
if root:
    import database, sqlalchemy
    from migrate import migrate

    os.environ["PV_RUNTIME_PASSWORD"] = secrets.token_hex(16)
    migrate()
    migrate()  # Every update runs it again.
    database.engine.dispose()
    database.engine = sqlalchemy.create_engine(
        sqlalchemy.engine.make_url(root).set(username="phoenix_runtime", password=os.environ["PV_RUNTIME_PASSWORD"]),
        hide_parameters=True)
    import archive

    archive.engine = database.engine
else:
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
import access as a
import archive, shop, worker

password = secrets.token_urlsafe(24)


def browser():
    return TestClient(a.app, base_url=a.ORIGIN, headers={"origin": a.ORIGIN, "x-pv": "1"})


class Backup(unittest.TestCase):
    def signed_in(self):
        owner = browser()
        with a.conn(True) as c:
            c.execute("DELETE FROM rate")  # Many sign-ins in seconds; not what is tested here.
        got = owner.post("/account/login", json=dict(username="owner", password=password))
        self.assertEqual(got.status_code, 200, got.text)
        return owner

    def post(self, path, want=200, **body):
        got = self.owner.post("/api/v1/admin/" + path, json=body)
        self.assertEqual(got.status_code, want, got.text)
        return got.json()

    def points(self):
        return self.owner.get("/api/v1/admin/backups").json()

    def restore(self, want=200, file=None, **data):
        got = self.owner.post("/api/v1/admin/backup/restore", data=data,
                              files={"file": ("b", file)} if file else {"none": ("", b"")})
        self.assertEqual(got.status_code, want, got.text)
        return got.json()

    def facts(self):
        with a.conn() as c:
            return dict(
                credential=shop.cipher().decrypt(c.execute("SELECT credential FROM service WHERE id='s'").fetchone()[0].encode()),
                token=shop.cipher().decrypt(c.execute("SELECT token FROM wui_panel WHERE id='w'").fetchone()[0].encode()),
                balance=c.execute("SELECT balance FROM member WHERE id='m'").fetchone()[0],
                title=c.execute("SELECT title FROM service WHERE id='s'").fetchone()[0],
                peer=c.execute("SELECT peer FROM member WHERE id='m'").fetchone()[0],
                gate=shop.cipher().decrypt(json.loads(c.execute("SELECT body FROM resource WHERE kind='gateway'").fetchone()[0])["keys"].encode()),
                bot=c.execute("SELECT username FROM bots WHERE kind='sales'").fetchone()[0],
                members=c.execute("SELECT count(*) FROM member").fetchone()[0])

    def test_backups(self):
        seal = lambda x: shop.cipher().encrypt(x).decode()
        with a.conn(True) as c:
            a.create(c, a.Signup(username="owner", fullName="Site owner", password=password), "",
                     a.hasher.hash(password), True)
        # The sign-in of a brand new install: nothing sold yet, sample plans present.
        self.assertGreater(len(archive.read(archive.dump())["resource"]), 0)
        archive.restore_live(archive.dump())
        with a.conn(True) as c:
            c.execute("""INSERT INTO member(id,username,fullName,phone,handle,salt,password,role,status,registered,balance)
                VALUES('m','member','user','','','','','user','approved',0,500)""")
            c.execute("INSERT INTO ledger(ref,uid,delta,actor,reason,created) VALUES('l','m',500,'m','x',0)")
            c.execute("INSERT INTO service(id,uid,kind,title,credential,ends,capacity,used) VALUES('s','m','config','first',?,99,1,0)",
                      (seal(b"secret-config"),))
            c.execute("INSERT INTO wui_panel(id,title,base_url,token) VALUES('w','panel','https://example.test',?)", (seal(b"token"),))
            c.execute("INSERT INTO stock(id,plan,credential,fingerprint,created) VALUES('k','p',?,'old',0)", (seal(b"spare"),))
            c.execute("INSERT INTO resource(kind,id,body,enabled) VALUES('gateway','zarinpal',?,1)",
                      (json.dumps(dict(id="zarinpal", enabled=True, keys=seal(b'{"merchant": "m-1"}'))),))
            c.execute("UPDATE member SET peer='77',bot='B',linkedAt=5,alerts=1 WHERE id='m'")
            c.execute("INSERT INTO bots(kind,identity,username,owner_id,version) VALUES('sales','B','shopbot','9','1')")
        with self.assertRaises(ValueError):
            archive.restore_live(archive.dump())
        self.owner = self.signed_in()
        self.post("reauth", password=password)
        original = self.facts()

        # The page tells when the server's folder is not reachable from the website.
        self.assertFalse(self.points()["shared"])
        archive.announce()
        made = self.post("backup")["id"]
        self.assertEqual(self.post("backup")["id"], made)
        self.assertTrue(self.points()["working"])
        with patch("archive.save", side_effect=OSError(28, "No space left on device")):
            worker.run(worker.claim())
        seen = self.points()
        self.assertEqual(seen["last"], {"state": "ready", "result": "No space left on device"})
        self.assertEqual((seen["points"], seen["working"]), ([], False))
        # Asking again does not wait for the next automatic try.
        self.assertEqual(self.post("backup")["id"], made)
        worker.run(worker.claim())
        seen = self.points()
        self.assertEqual((seen["working"], seen["last"]["state"]), (False, "done"))
        self.assertEqual([p["kind"] for p in seen["points"]], ["manual"])
        name = seen["points"][0]["name"]
        file = self.owner.get("/api/v1/admin/backups/" + name)
        self.assertEqual(len(file.content), seen["points"][0]["size"])
        archive.read(file.content)
        self.assertEqual(browser().get("/api/v1/admin/backups/" + name).status_code, 403)
        for wrong in ("..%2Fdb.pv", ".worker", "missing.pv"):
            self.assertEqual(self.owner.get("/api/v1/admin/backups/" + wrong).status_code, 404)

        # Scheduled copies are trimmed; the ones made by hand stay.
        for _ in range(4):
            archive.save("auto", 2)
        kinds = [p["kind"] for p in archive.points()]
        self.assertEqual((kinds.count("auto"), kinds.count("manual")), (2, 1))

        # Bad files are refused before anything changes.
        self.assertIn("بستهٔ انتقال", self.restore(422, b"nothing", commit="false")["detail"])
        self.restore(422, b"\x1f\x8bbroken", commit="false")
        self.restore(401, name=name, password="wrong-password")
        self.restore(404, name="missing.pv", commit="false")
        self.assertEqual(self.facts(), original)

        # Roll back to the stored point.
        with a.conn(True) as c:
            c.execute("UPDATE service SET title='changed' WHERE id='s'")
            c.execute("INSERT INTO ledger(ref,uid,delta,actor,reason,created) VALUES('l2','m',100,'m','x',0)")
            c.execute("UPDATE member SET balance=600 WHERE id='m'")
        about = self.restore(name=name, commit="false")
        self.assertEqual((about["members"], about["services"]), (1, 1))
        self.assertEqual(self.facts()["title"], "changed")
        done = self.restore(name=name, password=password)
        self.assertEqual(self.facts(), original)
        self.assertEqual(self.owner.get("/api/v1/admin/backups").status_code, 403)
        # The state from just before is a point too, and undoes the restore.
        self.owner = self.signed_in()
        self.post("reauth", password=password)
        self.assertIn(done["undo"], [p["name"] for p in self.points()["points"]])
        self.restore(name=done["undo"], password=password)
        self.assertEqual((self.facts()["title"], self.facts()["balance"]), ("changed", 600))

        # A bundle from a server with other keys works without touching this server's keys.
        self.owner = self.signed_in()
        self.post("reauth", password=password)
        self.assertEqual(self.owner.get("/api/v1/admin/backup/migration").status_code, 405)
        bundle = self.owner.post("/api/v1/admin/backup/migration", json={})
        self.assertEqual(bundle.status_code, 200)
        with tarfile.open(fileobj=io.BytesIO(bundle.content)) as tar:
            alone = tar.extractfile("backup.pv").read()
        moved = self.facts()
        with patch.dict(os.environ, PV_KEY=Fernet.generate_key().decode(), PV_BACKUP_KEY=Fernet.generate_key().decode()):
            self.assertIn("بستهٔ انتقال", self.restore(422, alone, commit="false")["detail"])
            self.restore(file=bundle.content, password=password)
            self.assertEqual(self.facts(), moved)
            with a.conn() as c:
                stock = c.execute("SELECT credential,fingerprint FROM stock").fetchone()
            self.assertEqual(shop.cipher().decrypt(stock[0].encode()), b"spare")
            self.assertNotEqual(stock[1], "old")
            self.owner = self.signed_in()
            self.post("reauth", password=password)
            point = self.points()["points"][0]["name"]
            self.post("backups/" + point + "/delete")
            self.assertEqual(self.owner.get("/api/v1/admin/backups/" + point).status_code, 404)
            self.post("backups/" + point + "/delete", 404)

        # The site still may not rewrite its books by any other way.
        if root:
            for query in ("DELETE FROM ledger", "UPDATE ledger SET delta=1", "TRUNCATE audit"):
                with self.assertRaises(Exception) as refused, archive.engine.begin() as c:
                    c.exec_driver_sql(query)
                self.assertIn("permission denied", str(refused.exception))


if __name__ == "__main__":
    unittest.main()
