import json
from fastapi import Request
from pydantic import Field
from shop import router, actor, Input, check, now, key, audit, lock, notify
from database import conn


class Adjustment(Input):
    days: int = Field(default=0, ge=0, le=365)
    gb: int = Field(default=0, ge=0, le=10000)
    reason: str = Field(min_length=1, max_length=300)


@router.post("/admin/preview")
def preview(d: Adjustment, request: Request):
    check(d.days or d.gb)
    with conn(True) as c:
        uid = actor(c, request, True, True)
        rows = list(
            c.execute(
                """SELECT s.id,s.uid FROM service s JOIN member m ON m.id=s.uid
            WHERE s.paused=0 AND m.status='approved' AND (s.ends=0 OR s.ends>?) AND s.capacity>s.used ORDER BY s.id""",
                (now(),),
            )
        )
        id = key()
        payload = json.dumps(dict(rows=rows, **d.model_dump()))
        c.execute(
            "INSERT INTO compensation(id,actor,payload,expires) VALUES(?,?,?,?)",
            (id, uid, payload, now() + 300),
        )
        return {"id": id, "count": len(rows)}


@router.post("/admin/compensate/{id}")
def apply(id: str, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        item = c.execute(
            "SELECT * FROM compensation WHERE id=? AND actor=?" + lock, (id, uid)
        ).fetchone()
        check(item)
        if item["result"]:
            return json.loads(item["result"])
        check(item["expires"] > now())
        payload = json.loads(item["payload"])
        result = {}
        for s in payload["rows"]:
            changed = c.execute(
                """UPDATE service SET ends=CASE WHEN ends=0 THEN 0 ELSE ends+? END,capacity=capacity+?*bytes_per_gb WHERE id=? AND uid=? AND paused=0
                AND (ends=0 OR ends>?) AND capacity>used AND uid IN (SELECT id FROM member WHERE status='approved')""",
                (
                    payload["days"] * 86400,
                    payload["gb"],
                    s["id"],
                    s["uid"],
                    now(),
                ),
            ).rowcount
            result[s["id"]] = bool(changed)
            if changed:
                notify(c, s["uid"], "جبران سرویس ثبت شد. " + payload["reason"])
        c.execute(
            "UPDATE compensation SET result=? WHERE id=?", (json.dumps(result), id)
        )
        audit(c, uid, "compensate", id)
        return result


class Transfer(Input):
    previous: str
    uid: str
    credential: str = Field(min_length=1, max_length=1200)


@router.post("/admin/transfer/{id}")
def transfer(id: str, d: Transfer, request: Request):
    from shop import cipher

    with conn(True) as c:
        uid = actor(c, request, True, True)
        check(d.previous != d.uid and d.credential.strip())
        check(
            c.execute(
                "SELECT id FROM member WHERE id=? AND role='user' AND status='approved'"
                + lock,
                (d.uid,),
            ).fetchone()
        )
        s = c.execute(
            "SELECT * FROM service WHERE id=? AND uid=?" + lock, (id, d.previous)
        ).fetchone()
        check(
            s and not s["archived"] and s["paused"],
            "ابتدا سرویس را تعلیق و دسترسی قبلی را در تأمین‌کننده قطع کنید.",
        )
        box = cipher()
        check(
            box.decrypt(s["credential"].encode()) != d.credential.encode(),
            "اطلاعات اتصال تازه لازم است.",
        )
        c.execute(
            "UPDATE service SET uid=?,label='',mute=0,credential=? WHERE id=?",
            (d.uid, box.encrypt(d.credential.encode()).decode(), id),
        )
        audit(c, uid, "transfer", id)
        return {"ok": True}
