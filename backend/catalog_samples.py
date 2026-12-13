"""Editable starter plans for each catalog service type."""
from uuid import uuid4


def starter_plans(type_id, category):
    for index, (title, days, gb, price) in enumerate((
        ("پایه", 30, 20, 90000),
        ("استاندارد", 60, 60, 220000),
        ("حرفه‌ای", 90, 120, 390000),
    ), start=1):
        yield dict(kind="plan", id=uuid4().hex, title=title, category=category,
                   type_id=type_id, enabled=False, version=1, days=days, gb=gb,
                   price=price, position=index, rules="1", old_price=0, tag="",
                   body="", section="", faq="")
