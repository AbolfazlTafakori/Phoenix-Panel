"""Receipt retention for finalized orders, with an exact owner-confirmed preview."""

import hashlib
import hmac
import os
from fastapi import Request
from pydantic import Field, SecretStr
from database import conn
from shop import Input, actor, audit, check, now, router


class Retention(Input):
    days: int = Field(ge=30, le=3650)


class Confirm(Retention):
    cutoff: int = Field(gt=0)
    ticket: str = Field(pattern=r"^[a-f0-9]{64}$")
    password: SecretStr = Field(min_length=12, max_length=128)


def candidates(c, cutoff):
    return [
        row["sale_id"]
        for row in c.execute(
            """SELECT p.sale_id FROM proof p JOIN sale s ON s.id=p.sale_id
        WHERE p.image IS NOT NULL AND s.created<?
        AND (s.state IN ('rejected','revoked') OR (s.state='approved' AND s.delivery='delivered'))
        ORDER BY p.sale_id""",
            (cutoff,),
        )
    ]


def ticket(uid, session, days, cutoff, ids):
    key = os.environ.get("PV_KEY")
    check(key, "کلید سرویس تنظیم نشده است.", 503)
    value = "|".join([uid, session, str(days), str(cutoff), *ids])
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()


def install(session_id, check_password):
    @router.post("/admin/receipts/preview")
    def preview(d: Retention, request: Request):
        with conn() as c:
            uid = actor(c, request, True)
            cutoff = now() - d.days * 86400
            ids = candidates(c, cutoff)
            return {
                "count": len(ids),
                "cutoff": cutoff,
                "ticket": ticket(uid, session_id(request), d.days, cutoff, ids),
            }

    @router.post("/admin/receipts/cleanup")
    def cleanup(d: Confirm, request: Request):
        check_password(request, d.password.get_secret_value())
        with conn(True) as c:
            uid = actor(c, request, True, True)
            check(
                0 <= now() - d.days * 86400 - d.cutoff <= 300, "پیش‌نمایش منقضی شده است."
            )
            ids = candidates(c, d.cutoff)
            check(
                hmac.compare_digest(
                    d.ticket, ticket(uid, session_id(request), d.days, d.cutoff, ids)
                ),
                "فهرست تغییر کرده است.",
            )
            for id in ids:
                c.execute("UPDATE proof SET image=NULL WHERE sale_id=?", (id,))
            audit(c, uid, "receipt-cleanup", str(len(ids)))
            return {"count": len(ids)}
