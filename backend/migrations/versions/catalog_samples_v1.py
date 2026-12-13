import json
from uuid import uuid4

from alembic import op
from sqlalchemy import text
from catalog_samples import starter_plans

revision = "012"
down_revision = "011"


def upgrade():
    if op.get_context().config.attributes.get("restoring_backup"):
        return
    db = op.get_bind()
    types = [json.loads(row[0]) for row in db.execute(text("SELECT body FROM resource WHERE kind='type'"))]
    insert = text("INSERT INTO resource(kind,id,body,enabled) VALUES (:kind,:id,:body,0)")

    def store(item):
        db.execute(insert, dict(kind=item["kind"], id=item["id"], body=json.dumps(item)))

    for category, title in (("config", "کانفیگ حجمی"), ("panel", "پنل حجمی")):
        if not any(t["category"] == category for t in types):
            item = dict(kind="type", id=uuid4().hex, category=category, title=title,
                        enabled=False, version=1, position=0, tag="", body="", color="#FF0000")
            store(item)
            types.append(item)
    for t in types:
        for plan in starter_plans(t["id"], t["category"]):
            store(plan)

