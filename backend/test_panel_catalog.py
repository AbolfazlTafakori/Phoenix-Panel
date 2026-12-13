"""Exercise the installed catalog upgrade against a disposable database."""
import json
import os
import tempfile
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text


def check():
    with tempfile.TemporaryDirectory() as folder:
        url = "sqlite:///" + Path(folder, "catalog.db").as_posix()
        os.environ["DATABASE_URL"] = url
        db = create_engine(url)
        cfg = Config(str(Path(__file__).with_name("alembic.ini")))
        cfg.attributes["isolated"] = db
        command.upgrade(cfg, "012")
        with db.begin() as c:
            bodies = c.execute(text("SELECT body FROM resource WHERE kind='type'")).scalars().all()
            edited = next(p for p in map(json.loads, bodies) if p["category"] == "config")
            edited.update(title="عنوان سفارشی", version=2)
            c.execute(text("UPDATE resource SET body=:body WHERE kind='type' AND id=:id"),
                      dict(body=json.dumps(edited), id=edited["id"]))
        command.upgrade(cfg, "head")
        command.upgrade(cfg, "head")
        with db.connect() as c:
            rows = list(map(json.loads, c.execute(text("SELECT body FROM resource")).scalars()))
            panels = [p for p in rows if p["category"] == "panel" and p["kind"] == "type"]
            assert len(panels) == 3 and edited in rows
            for parent in panels:
                plans = [p for p in rows if p.get("type_id") == parent["id"]]
                assert len(plans) == 3 and len({p["gb"] for p in plans}) == 3
                for p in plans:
                    assert not p["enabled"] and p["days"] == 0 and p["user_limit"] == 0
                    assert all(p[k] for k in ("body", "faq", "rules", "price", "section", "tag"))
        db.dispose()
    print("PASS catalog upgrade, repeat upgrade and 3 x 3 editable configurations")


if __name__ == "__main__":
    check()
