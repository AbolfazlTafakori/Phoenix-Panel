import os, tempfile
from cryptography.fernet import Fernet

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + tmp.name + "/browser.sqlite",
    PV_KEY=Fernet.generate_key().decode(),
    PV_ORIGIN="http://127.0.0.1:8000",
    PV_BOT_NAME="",
    PV_OWNER_ID="",
    PV_HOOK_SECRET="",
)
from alembic import command
from alembic.config import Config

command.upgrade(Config("alembic.ini"), "head")
import access as a
import uvicorn

with a.conn(True) as c:
    for name in ("owner", "member"):
        password = os.environ["TEST_PASS"]
        id = a.create(
            c,
            a.Signup(username=name, password=password, fullName="عضو آزمایشی"),
            "",
            a.hasher.hash(password),
            name == "owner",
        )
        c.execute("UPDATE member SET status='approved' WHERE id=?", (id,))
    for kind in ("plan", "card"):
        item = a.shop.Resource(
            kind=kind,
            id=kind,
            title="آزمایش",
            destination="invalid",
            price=390000,
            gb=90,
        )
        c.execute(
            "INSERT INTO resource VALUES(?,?,?,1)", (kind, kind, item.model_dump_json())
        )
uvicorn.run(a.app, host="127.0.0.1", port=8000, access_log=False)
