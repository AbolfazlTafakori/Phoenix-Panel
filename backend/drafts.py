import json, re
from pathlib import Path
from database import conn
from shop import Resource


def load(folder):
    def read(name):
        return json.loads((folder / (name + ".draft.json")).read_text("utf8"))

    def clean(lines):
        return "\n".join(
            line
            for line in lines
            if not re.search("شبیه|آزمایش|دمو|نمایشی|آفلاین", line)
        )

    items = []
    for group in read("catalog"):
        items.append(
            Resource(
                kind="type",
                id=group["id"],
                category=group["kind"],
                title=group["title"],
                tag=group.get("badge", ""),
                body=clean([group["description"]]),
                enabled=False,
            )
        )
        for p in group["plans"]:
            items.append(
                Resource(
                    kind="plan",
                    id=p["id"],
                    type_id=group["id"],
                    category=group["kind"],
                    title=group["title"] + " · " + p["name"],
                    days=p["days"],
                    gb=p["totalGb"],
                    price=p["price"],
                    rules=clean(group["rules"]) or "1",
                    body=clean([group["description"]] + group["features"]),
                    enabled=False,
                )
            )
    for lesson in read("lessons"):
        body = clean(lesson["steps"])
        if "تلگرام" in lesson["name"]:
            body = "از حساب تأییدشده لینک یک‌بارمصرف بگیرید. پس از Start، در همان نشست سایت شناسه عددی خود را تأیید کنید."
        items.append(
            Resource(
                kind="lesson",
                id=lesson["id"],
                title=lesson["name"],
                steps=body,
                section=lesson["category"],
                enabled=False,
            )
        )
    with conn(True) as c:
        return sum(
            c.execute(
                "INSERT INTO resource VALUES(?,?,?,0) ON CONFLICT DO NOTHING",
                (p.kind, p.id, p.model_dump_json()),
            ).rowcount
            for p in items
        )


if __name__ == "__main__":
    print(load(Path(__file__).resolve().parents[1] / "reference"))
