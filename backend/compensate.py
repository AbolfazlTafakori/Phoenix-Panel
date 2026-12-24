import json
from datetime import datetime, timedelta, timezone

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
    with conn(True) as c:
        return prepare(c, actor(c, request, True, True), d)


def prepare(c, uid, d, node=None, ended=False):
    """Who would get it, kept until it is confirmed: only what is on this (panel, server), if one is
    given; with `ended`, also what has run out of the very thing that is given and the panel can bring
    back. A free trial is over for good."""
    check(d.days or d.gb)
    rows = list(
        c.execute(
            """SELECT s.id,s.uid FROM service s JOIN member m ON m.id=s.uid
        WHERE s.paused=0 AND s.archived=0 AND m.status='approved' AND (s.ends=0 OR s.ends>? OR ?=1)
        AND (s.capacity=0 OR s.capacity>s.used OR ?=1 AND s.bytes_per_gb<>1)
        AND ((s.ends=0 OR s.ends>?) AND (s.capacity=0 OR s.capacity>s.used)
        OR EXISTS(SELECT 1 FROM provider_service p WHERE p.service_id=s.id AND p.provider LIKE 'wui:%')
        AND NOT EXISTS(SELECT 1 FROM sale WHERE sale.service_id=s.id AND (sale.request_hash='trial' OR sale.snapshot LIKE '%"drip": true%'))) ORDER BY s.id""",
            (now(), int(ended and d.days > 0), int(ended and d.gb > 0), now()),
        )
    )
    if node:
        import nodes

        at = nodes.sites(c, ended)
        rows = [r for r in rows if node in at.get(r["id"], ())]
    id = key()
    payload = json.dumps(dict(rows=rows, ended=ended, **d.model_dump()))
    c.execute(
        "INSERT INTO compensation(id,actor,payload,expires) VALUES(?,?,?,?)",
        (id, uid, payload, now() + 300),
    )
    return {"id": id, "count": len(rows)}


@router.post("/admin/compensate/{id}")
def apply(id: str, request: Request):
    with conn(True) as c:
        return grant(c, actor(c, request, True, True), id)


def grant(c, uid, id, say="جبران سرویس ثبت شد. "):
    item = c.execute(
        "SELECT * FROM compensation WHERE id=? AND actor=?" + lock, (id, uid)
    ).fetchone()
    check(item)
    if item["result"]:
        return json.loads(item["result"])
    check(item["expires"] > now())
    payload = json.loads(item["payload"])
    result, ended = {}, payload.get("ended")
    for s in payload["rows"]:
        # 0 is "no end" and "no quota"; a panel sold by users has no traffic to add.
        changed = c.execute(
            """UPDATE service SET ends=CASE WHEN ends=0 THEN 0 WHEN ends>? THEN ends+? ELSE ?+? END,
            capacity=CASE WHEN capacity=0 OR bytes_per_gb=1 THEN capacity ELSE capacity+?*bytes_per_gb END
            WHERE id=? AND uid=? AND paused=0 AND archived=0
            AND (ends=0 OR ends>? OR ?=1) AND (capacity=0 OR capacity>used OR ?=1 AND bytes_per_gb<>1) AND uid IN (SELECT id FROM member WHERE status='approved')""",
            (
                now(),
                payload["days"] * 86400,
                now(),
                payload["days"] * 86400,
                payload["gb"],
                s["id"],
                s["uid"],
                now(),
                int(bool(ended and payload["days"])),
                int(bool(ended and payload["gb"])),
            ),
        ).rowcount
        result[s["id"]] = bool(changed)
        if changed:
            if c.execute("SELECT 1 FROM provider_service WHERE service_id=? AND provider LIKE 'wui:%'",
                         (s["id"],)).fetchone():
                # W-UI is what cuts a service off, so it has to learn of this too.
                c.execute("INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?)",
                          ("compensate/" + id + "/" + s["id"], "compensate",
                           json.dumps(dict(service=s["id"], days=payload["days"], gb=payload["gb"])), now()))
            notify(c, s["uid"], say + payload["reason"])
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


def raised(row, days, size):
    """The W-UI fields that give this account more; what has no limit stays so."""
    import live

    body = {}
    if size and row.get("quotaBytes"):
        body["quotaBytes"] = int(row["quotaBytes"]) + size
    if days and row.get("expiresAt"):
        end = datetime.fromisoformat(row["expiresAt"].replace("Z", "+00:00"))
        body["expiresAt"] = (max(datetime.now(timezone.utc), end) + timedelta(days=days)).isoformat()
    elif days and row.get("startOnFirstUse"):
        body.update(startOnFirstUse=True, durationDays=int(row.get("durationDays") or 0) + days)
    if body and row.get("status") in ("expired", "exhausted"):
        body["status"] = "active"
    if body and row.get("enabled") is False and "status" not in row and not live.reseller_state(row)["off"]:
        body["enabled"] = True  # W-UI closes a reseller whose term is over; one closed by hand stays so.
    return body


def carry(job):
    """Put one service's compensation on W-UI. The figures to reach are kept with the
    job before they are sent, so a second attempt cannot add them twice."""
    from resellers import Resellers
    from wui import client_for

    d = json.loads(job["body"])
    with conn() as c:
        row = c.execute("""SELECT p.provider,p.external_id,s.bytes_per_gb FROM service s
            JOIN provider_service p ON p.service_id=s.id WHERE s.id=? AND s.archived=0""",
            (d["service"],)).fetchone()
        if not row:
            return "cancelled"
        client = client_for(c, row["provider"].removeprefix("wui:"))
    external = row["external_id"]

    def send(ask):
        if "target" not in d:
            size = 0 if row["bytes_per_gb"] == 1 else d["gb"] * row["bytes_per_gb"]
            d["target"] = raised(ask("GET"), d["days"], size)
            with conn(True) as c:
                if not c.execute("UPDATE jobs SET body=? WHERE id=? AND lease=?",
                                 (json.dumps(d), job["id"], job["lease"])).rowcount:
                    return "review"
        if d["target"]:
            ask("PATCH", json=d["target"])
        return "done"

    if external.startswith("reseller:"):
        remote = Resellers(client.base.removesuffix("/api/"), client.admin, {}, external, client.transport)
        with remote.session() as (http, _):
            return send(lambda method, **kw: http.request(method, remote.path(), **kw).raise_for_status().json())
    return send(lambda method, **kw: client.request(method, "clients/" + str(int(external)), **kw))
