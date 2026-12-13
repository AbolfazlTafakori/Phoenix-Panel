"""Three panel families, each with three editable configurations."""
import json
from uuid import uuid4

from alembic import op
from sqlalchemy import text

revision = "013"
down_revision = "012"

# Family description, volumes (GB) and illustrative prices (toman).
FAMILIES = (
    ("پنل شخصی", "برای مصرف شخصی و مدیریت حجم یک اشتراک.", "#38BDF8",
     (15, 40, 80), (75000, 175000, 320000)),
    ("پنل تیمی", "برای تیم‌هایی که ظرفیت بیشتری برای مصرف مشترک می‌خواهند.", "#A78BFA",
     (60, 150, 300), (240000, 540000, 990000)),
    ("پنل نمایندگی", "برای مدیریت حجم سفارش‌های نمایندگی در دوره‌های طولانی‌تر.", "#FB7185",
     (200, 500, 1000), (700000, 1600000, 2900000)),
)
TIERS = (("پایه", 30), ("استاندارد", 60), ("حرفه‌ای", 90))


def upgrade():
    if op.get_context().config.attributes.get("restoring_backup"):
        return
    db = op.get_bind()
    rows = [json.loads(body) for body in db.execute(text(
        "SELECT body FROM resource WHERE kind IN ('type','plan')"
    )).scalars()]
    # Reuse the untouched preview family and keep its resource IDs and links.
    reusable = None
    children = []
    for item in rows:
        if (item.get("kind"), item.get("category"), item.get("title"),
            item.get("enabled"), item.get("version"), item.get("body")) != (
                "type", "panel", "پنل حجمی", False, 1, ""):
            continue
        candidates = sorted((p for p in rows if p.get("type_id") == item["id"]),
                            key=lambda p: p.get("position", 0))
        if ([p["title"] for p in candidates] == [t for t, _ in TIERS]
                and all(p.get("version") == 1 and not p["enabled"] and not p.get("body")
                        for p in candidates)):
            reusable, children = item, candidates
            break

    def store(kind, values, previous=None):
        data = dict(previous or {}, kind=kind, id=previous["id"] if previous else uuid4().hex,
                    category="panel", enabled=False, version=2 if previous else 1, **values)
        db.execute(text("INSERT INTO resource(kind,id,body,enabled) VALUES(:kind,:id,:body,0) "
                        "ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body"),
                   dict(kind=kind, id=data["id"], body=json.dumps(data, ensure_ascii=False)))
        return data["id"]

    for i, (name, description, color, volumes, prices) in enumerate(FAMILIES):
        parent = store("type", dict(title=name, body=description, color=color,
                                    tag=name, position=i+1), reusable if i == 0 else None)
        for j, (tier, days) in enumerate(TIERS):
            gb = volumes[j]
            store("plan", dict(type_id=parent, title=f"کانفیگ {tier}", tag=tier, section=name,
                               days=days, gb=gb, price=prices[j], old_price=0, position=j+1,
                               body=f"{name} با {gb} گیگابایت ظرفیت برای {days} روز. {description}",
                               rules=f"سقف مصرف این دوره {gb} گیگابایت و مدت اعتبار آن {days} روز است.",
                               faq=f"این بسته چه ظرفیتی دارد؟ {gb} گیگابایت برای کل دوره {days} روزه."),
                  children[j] if i == 0 and reusable else None)
