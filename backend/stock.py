from fastapi import Request
from pydantic import Field
import hmac, os
from database import conn, pg
import shop
import words
from shop import (
    router,
    actor,
    Input,
    check,
    now,
    key,
    audit,
    cipher,
    resource,
    lock,
    notify,
)


class Stock(Input):
    plan: str
    credential: str = Field(min_length=1, max_length=1600)


@router.post("/admin/stock")
def add(d: Stock, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        resource(c, "plan", d.plan)
        id = put(c, uid, d.plan, d.credential)
        check(id, "این مشخصات قبلاً ثبت شده است.")
        return {"id": id}


def put(c, admin, plan, credential):
    """One ready-made config for this plan; None when it is there already."""
    check(credential.strip() and len(credential.encode()) <= 1800)
    value, id = credential.encode(), key()
    fingerprint = hmac.digest(os.environ["PV_KEY"].encode(), value, "sha256").hex()
    if c.execute("SELECT 1 FROM stock WHERE fingerprint=?", (fingerprint,)).fetchone():
        return None
    c.execute(
        "INSERT INTO stock(id,plan,credential,fingerprint,created) VALUES(?,?,?,?,?)",
        (id, plan, cipher().encrypt(value).decode(), fingerprint, now()),
    )
    audit(c, admin, "stock", id)
    return id


def allocate(c, id):
    r = c.execute(
        "SELECT * FROM sale WHERE id=? AND state='approved' AND delivery='pending'"
        + lock,
        (id,),
    ).fetchone()
    from integrations import automatic, queue

    if r and shop.json.loads(r["snapshot"])["plan"]["category"] == "wallet":
        shop.wallet(c, r["uid"], r["amount"], "topup/" + id, None, "شارژ کیف پول")
        c.execute("UPDATE sale SET delivery='delivered' WHERE id=?", (id,))
        audit(c, None, "topup", id)
        notify(c, r["uid"], words.say(c, "filled", amount=f"{r['amount']:,}"))
        import partner
        import perks

        then = shop.json.loads(r["snapshot"]).get("then")
        if then:
            perks.finish(c, r, then)
        partner.repay(c, r["uid"])
        return True
    if not r or not automatic(c, r):
        return False

    if r["requested"]:
        return queue(c, "provider", id)
    if not c.execute(
        "SELECT id FROM member WHERE id=? AND status='approved'" + lock, (r["uid"],)
    ).fetchone():
        return False
    plan = shop.json.loads(r["snapshot"])["plan"]
    if plan.get("wui_panel"):
        return queue(c, "provider", id)
    item = c.execute(
        "SELECT * FROM stock WHERE plan=? AND allocated IS NULL ORDER BY created,id LIMIT 1"
        + (" FOR UPDATE SKIP LOCKED" if pg else ""),
        (plan["id"],),
    ).fetchone()
    if not item:
        return queue(c, "provider", id)
    check(cipher().decrypt(item["credential"].encode()).strip())
    sid = key()
    c.execute("UPDATE stock SET allocated=? WHERE id=?", (id, item["id"]))
    c.execute(
        "INSERT INTO service(id,uid,kind,title,credential,ends,capacity) VALUES(?,?,?,?,?,?,?)",
        (
            sid,
            r["uid"],
            plan["category"],
            plan["title"],
            item["credential"],
            now() + 86400 * plan["days"] if plan["days"] else 0,
            0 if plan.get("unlimited_traffic") else plan["gb"] * 10**9,
        ),
    )
    c.execute("UPDATE sale SET service_id=?,delivery='delivered' WHERE id=?", (sid, id))
    shop.record_grant(c, id, sid, None)
    audit(c, None, "allocate", id)
    if "/mint/" not in r["idem"]:  # The owner takes those all together.
        notify(c, r["uid"], words.ready(c, plan))
    return True


class MemberUpdate(Input):
    fullName: str = Field(min_length=3, max_length=80)
    internal_note: str = Field(max_length=1000)


@router.post("/admin/person/{id}")
def edit(id: str, d: MemberUpdate, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        check(
            d.fullName.strip()
            and c.execute(
                "UPDATE member SET fullName=?,internal_note=? WHERE role='user' AND id=?",
                (d.fullName, d.internal_note, id),
            ).rowcount
        )
        audit(c, uid, "edit-user", id)
        return {"ok": True}


@router.get("/admin/person/{id}")
def view(id: str, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        row = c.execute(
            """SELECT id,username,fullName,phone,handle,peer,linkedAt,internal_note,registered,status,balance
            FROM member WHERE id=? AND role='user'""",
            (id,),
        ).fetchone()
        check(row)
        row["ledger"] = list(
            c.execute(
                "SELECT delta,reason,created FROM ledger WHERE uid=? ORDER BY created DESC LIMIT 100",
                (id,),
            )
        )
        audit(c, uid, "readonly", id)
        return row


@router.post("/admin/archive/{id}")
def archive(id: str, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        check(
            c.execute(
                "UPDATE service SET archived=1 WHERE id=? AND paused=1 AND archived=0",
                (id,),
            ).rowcount,
            "ابتدا سرویس را تعلیق کنید.",
        )
        audit(c, uid, "archive", id)
        return {"ok": True}
