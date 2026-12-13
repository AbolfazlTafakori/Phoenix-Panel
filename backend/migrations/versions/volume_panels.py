import json
from migrations.versions.panel_families import FAMILIES, TIERS

from alembic import op
from sqlalchemy import text

revision = "014"
down_revision = "013"


def upgrade():
    op.execute("ALTER TABLE service ADD COLUMN bytes_per_gb BIGINT NOT NULL DEFAULT 1000000000")
    if op.get_context().config.attributes.get("restoring_backup"):
        return
    db = op.get_bind()
    rows = db.execute(text("SELECT body FROM resource WHERE kind='plan' AND enabled=0")).scalars().all()
    for raw in rows:
        p = json.loads(raw)
        section, tier = p.get("section"), p.get("tag")
        if (p.get("category") != "panel" or section not in ("پنل شخصی", "پنل تیمی", "پنل نمایندگی")
                or tier not in ("پایه", "استاندارد", "حرفه‌ای") or p.get("title") != "کانفیگ " + tier
                or p.get("version") not in ((1, 2) if section == "پنل شخصی" else (1,))
                or p.get("rules") != f"سقف مصرف این دوره {p['gb']} گیگابایت و مدت اعتبار آن {p['days']} روز است."):
            continue
        # A reused preview family can have version 2. Compare the original
        # sample content before upgrading so operator edits are retained.
        family = next(f for f in FAMILIES if f[0] == section)
        index = [t for t, _ in TIERS].index(tier)
        days, gb = TIERS[index][1], family[3][index]
        if (p["days"] != days or p["gb"] != gb or p["price"] != family[4][index]
                or p.get("body") != f"{section} با {gb} گیگابایت ظرفیت برای {days} روز. {family[1]}"
                or p.get("faq") != f"این بسته چه ظرفیتی دارد؟ {gb} گیگابایت برای کل دوره {days} روزه."
                or p.get("position") != index + 1 or p.get("old_price")):
            continue
        if section == "پنل نمایندگی" and tier == "حرفه‌ای":
            gb = 2048
        p.update(days=0, user_limit=0, gb=gb, version=p["version"] + 1,
                 body=f"{section} با {gb} گیگابایت سهمیه، اعتبار زمانی و تعداد کاربر نامحدود.",
                 rules="تمدید فقط سهمیه حجم را افزایش می‌دهد.",
                 faq=f"با تمدید چه تغییری می‌کند؟ {gb} گیگابایت به سقف همین نماینده اضافه می‌شود.")
        db.execute(text("UPDATE resource SET body=:body WHERE kind='plan' AND id=:id"),
                   dict(body=json.dumps(p, ensure_ascii=False), id=p["id"]))
