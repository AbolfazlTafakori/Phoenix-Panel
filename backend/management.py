import csv, io, os, re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import Request, Response, Query, UploadFile, File, Form
from pydantic import Field
from database import conn
from shop import router, actor, Input, check, now, key, audit


class Contact(Input):
    phone: str = Field(max_length=24)
    handle: str = Field(max_length=33)
    alerts: bool


@router.post("/profile")
def profile(d: Contact, request: Request):
    phone = d.phone.translate(
        str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    )
    check(
        (phone or d.handle)
        and (not phone or re.fullmatch(r"[+]?[0-9]{7,15}", phone))
        and (not d.handle or re.fullmatch(r"@[a-zA-Z][a-zA-Z0-9_]{4,31}", d.handle)),
        "اطلاعات تماس نامعتبر است.",
    )
    with conn(True) as c:
        uid = actor(c, request, write=True)
        c.execute(
            "UPDATE member SET phone=?,handle=?,alerts=? WHERE id=?",
            (phone, d.handle, int(d.alerts), uid),
        )
        audit(c, uid, "contact", uid)
        return {"ok": True}


@router.post("/read")
def read(request: Request):
    with conn(True) as c:
        uid = actor(c, request, write=True)
        c.execute("UPDATE notice SET seen=1 WHERE uid=?", (uid,))
        return {"ok": True}


def export(rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    for row in rows:
        writer.writerow(
            [
                "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
                for v in row
            ]
        )
    return Response(
        stream.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=report.csv"},
    )


def report(c, days, at):
    zone = ZoneInfo("Asia/Tehran")
    end = datetime.fromtimestamp(at, zone).replace(
        hour=0, minute=0, second=0, microsecond=0
    ) + timedelta(days=1)
    start = end - timedelta(days=days * 2)
    result = {
        str((start + timedelta(days=i)).date()): dict(
            day=int((start + timedelta(days=i)).timestamp()),
            amount=0,
            count=0,
            revoked=0,
        )
        for i in range(days * 2)
    }
    for row in c.execute(
        "SELECT paid,state,amount FROM sale WHERE paid>=? AND paid<?",
        (int(start.timestamp()), int(end.timestamp())),
    ):
        bucket = result[str(datetime.fromtimestamp(row["paid"], zone).date())]
        if row["state"] == "approved":
            bucket["amount"] += row["amount"]
            bucket["count"] += 1
        elif row["state"] == "revoked":
            bucket["revoked"] += row["amount"]
    values = list(result.values())
    return {"current": values[days:], "previous": values[:days]}


@router.get("/admin/report")
def stats(request: Request, days: int = 7, download: bool = False):
    check(days in (7, 30, 90))
    with conn() as c:
        actor(c, request, True)
        result = report(c, days, now())
        if download:
            return export(
                [["تاریخ", "مبلغ", "تعداد", "لغوشده"]]
                + [
                    [
                        datetime.fromtimestamp(
                            r["day"], ZoneInfo("Asia/Tehran")
                        ).date(),
                        r["amount"],
                        r["count"],
                        r["revoked"],
                    ]
                    for r in result["current"]
                ]
            )
        result["members"] = {
            r[0]: r[1]
            for r in c.execute(
                "SELECT status,count(*) FROM member WHERE role='user' GROUP BY status"
            )
        }
        result["services"] = dict(
            c.execute(
                """SELECT count(*) AS active,count(distinct uid) AS owners,
            count(CASE WHEN ends>0 AND ends<=? THEN 1 END) AS soon FROM service WHERE archived=0 AND paused=0 AND (ends=0 OR ends>?) AND (capacity=0 OR capacity>used)""",
                (now() + 432000, now()),
            ).fetchone()
        )
        return result


def normalize(value):
    return value.lower().translate(str.maketrans("يك", "یک")).strip()


@router.get("/admin/people")
def people(
    request: Request,
    q: str = "",
    status: str = "",
    page: int = Query(default=1, ge=1),
    download: bool = False,
    sort: Literal["new", "pending", "name", "wallet", "count"] = "new",
):
    with conn() as c:
        actor(c, request, True)
        query = """SELECT id,username,fullName,status,registered,balance,phone,handle,peer AS telegram, (SELECT count(*) FROM service WHERE uid=member.id AND archived=0 AND paused=0 AND (ends=0 OR ends>?) AND (capacity=0 OR capacity>used)) AS active_services FROM member WHERE role='user'"""
        values = [now()]
        if status in ("hasService", "noService"):
            op = "EXISTS" if status == "hasService" else "NOT EXISTS"
            query += f" AND {op} (SELECT 1 FROM service WHERE uid=member.id AND archived=0 AND paused=0 AND (ends=0 OR ends>?) AND (capacity=0 OR capacity>used))"
            values.append(now())
        elif status:
            query += " AND status=?"
            values.append(status)
        if q.strip():
            query += " AND replace(replace(lower(username || ' ' || fullName || ' ' || id || ' ' || phone || ' ' || handle || ' ' || coalesce(peer,'')),'ي','ی'),'ك','ک') LIKE ? ESCAPE '!'"
            values.append(
                "%"
                + normalize(q).replace("!", "!!").replace("%", "!%").replace("_", "!_")
                + "%"
            )
        total = c.execute(
            "SELECT count(*) FROM (" + query + ") AS filtered", values
        ).fetchone()[0]
        ordering = {"new":"registered DESC","pending":"CASE WHEN status='pending' THEN 0 ELSE 1 END,registered DESC","name":"LOWER(fullName)","wallet":"balance DESC","count":"active_services DESC"}
        query += " ORDER BY " + ordering[sort] + ",id"
        if download:
            return export(
                [
                    [
                        "شناسه",
                        "حساب",
                        "نام",
                        "وضعیت",
                        "زمان",
                        "موجودی",
                        "تلفن",
                        "نام تلگرام",
                        "شناسه تلگرام",
                    ]
                ]
                + [[v for k,v in r.items() if k != "active_services"] for r in c.execute(query, values)]
            )
        page = min(page, max(1, (total + 24) // 25))
        return dict(
            total=total,
            page=page,
            rows=list(
                c.execute(query + " LIMIT 25 OFFSET ?", values + [(page - 1) * 25])
            ),
        )


class Batch(Input):
    ids: list[str] = Field(min_length=1, max_length=500)
    status: Literal["approved", "rejected"]


@router.post("/admin/batch")
def batch(d: Batch, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        for id in sorted(set(d.ids)):
            check(
                c.execute(
                    "UPDATE member SET status=? WHERE id=? AND role='user' AND status='pending'",
                    (d.status, id),
                ).rowcount
            )
            c.execute("DELETE FROM session WHERE uid=?", (id,))
            audit(c, uid, d.status, id)
        return {"count": len(set(d.ids))}


@router.get("/admin/operations")
def operations(request: Request):
    from scheduler import schedule, preview

    with conn() as c:
        actor(c, request, True)
        plan = schedule(c)
        return {
            "jobs": list(
                c.execute(
                    "SELECT kind,state,result,due,attempts FROM jobs ORDER BY due DESC LIMIT 50"
                )
            ),
            "backup": bool(os.getenv("PV_BACKUP_KEY")),
            "schedule": plan.model_dump(),
            "slots": preview(plan, now()),
        }


@router.post("/admin/backup")
def backup(request: Request):
    from worker import enqueue

    with conn(True) as c:
        uid = actor(c, request, True, True)
        check(os.getenv("PV_BACKUP_KEY"), "کلید پشتیبان تنظیم نشده است.")
        id = "manual/" + key()
        import bots

        enqueue(
            c,
            id,
            "backup",
            {"target": (bots.get(c, "backup") or {}).get("version")},
            now(),
        )
        audit(c, uid, "backup", id)
        return {"id": id}


@router.get("/admin/backup/download")
def backup_download(request: Request):
    import archive

    with conn() as c:
        actor(c, request, True)
        check(os.getenv("PV_BACKUP_KEY"), "کلید پشتیبان تنظیم نشده است.")
    blob = archive.dump()
    return Response(blob, media_type="application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="phoenix-backup-{int(now())}.pv"'})


@router.get("/admin/backup/migration")
def backup_migration(request: Request):
    import archive

    with conn() as c:
        actor(c, request, True)
        check(os.getenv("PV_BACKUP_KEY"), "کلید پشتیبان تنظیم نشده است.")
    data = archive.bundle_bytes()
    return Response(data, media_type="application/gzip", headers={
        "Content-Disposition": f'attachment; filename="phoenix-migration-{int(now())}.tgz"'})


def install(check_password):
    """Owner-confirmed restore from an uploaded backup or migration bundle."""
    import io
    import tarfile
    from cryptography.fernet import InvalidToken

    @router.post("/admin/backup/restore")
    async def backup_restore(request: Request, password: str = Form(),
                             file: UploadFile = File()):
        import archive

        check_password(request, password)
        with conn() as c:
            actor(c, request, True)
            check(os.getenv("PV_BACKUP_KEY"), "کلید پشتیبان تنظیم نشده است.")
        raw = await file.read()
        check(0 < len(raw) <= 256 * 1024**2, "اندازهٔ فایل نامعتبر است.")
        if raw[:2] == b"\x1f\x8b":
            try:
                with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
                    member = tar.extractfile("backup.pv")
                    blob = member.read() if member else b""
            except (tarfile.TarError, KeyError):
                blob = b""
            check(blob, "بستهٔ مهاجرت نامعتبر است.")
        else:
            blob = raw
        try:
            counts = archive.restore_replace(blob)
        except InvalidToken:
            check(False, "این فایل با کلیدِ پشتیبانِ این سرور رمزگشایی نشد.")
        except ValueError as error:
            check(False, "بازگردانی ناموفق بود: " + str(error))
        return {"ok": True, "counts": counts}
