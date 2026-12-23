import csv, io, os, re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import Request, Response, Query, UploadFile, File, Form
from fastapi.responses import FileResponse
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


# A wallet top-up counts as a sale when it is spent, not twice.
TOPUP = '%"category": "wallet"%'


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
        "SELECT paid,state,amount FROM sale WHERE paid>=? AND paid<? AND snapshot NOT LIKE ?",
        (int(start.timestamp()), int(end.timestamp()), TOPUP),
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


def find_people(q="", status=""):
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
    return query, values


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
        query, values = find_people(q, status)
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


def judge(c, admin, uid, status, previous):
    """Approve, refuse or block a member; the Telegram link never outlives the change."""
    audit(c, admin, status, uid)
    check(
        status != previous
        and c.execute(
            """UPDATE member SET status=?,peer=NULL,bot=NULL,linkedAt=NULL
              WHERE id=? AND role='user' AND status=?""",
            (status, uid, previous),
        ).rowcount,
        "وضعیت درخواست تغییر کرده است. صفحه را تازه کنید.",
    )
    c.execute("DELETE FROM session WHERE uid=?", (uid,))
    c.execute("DELETE FROM pairing WHERE uid=?", (uid,))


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


def ready():
    check(os.getenv("PV_BACKUP_KEY"), "کلید پشتیبان تنظیم نشده است.")


@router.get("/admin/backups")
def backups(request: Request):
    import archive
    import bots
    from scheduler import schedule, preview

    with conn() as c:
        actor(c, request, True)
        plan = schedule(c)
        target = bots.get(c, "backup") or {}
        ran = list(c.execute(
            "SELECT state,result,due,attempts FROM jobs WHERE kind='backup' AND attempts>0 AND state NOT IN ('running','cancelled') ORDER BY due DESC LIMIT 50"
        ))
        waiting = c.execute(
            "SELECT 1 FROM jobs WHERE kind='backup' AND (state='running' OR (state='ready' AND due<=?)) LIMIT 1",
            (now(),),
        ).fetchone()
    # worker.finish() moves `due` ahead by the wait before the next try.
    last = max(ran, key=lambda j: j["due"] - 60 * 2 ** j["attempts"], default=None)
    shared = archive.shared()
    return {
        "key": bool(os.getenv("PV_BACKUP_KEY")),
        "shared": shared,
        "points": archive.points() if shared else [],
        "working": bool(waiting),
        "last": last and {k: last[k] for k in ("state", "result")},
        "telegram": target.get("username") or "",
        "schedule": plan.model_dump(),
        "slots": preview(plan, now()),
    }


@router.post("/admin/backup")
def backup(request: Request):
    with conn(True) as c:
        return request_backup(c, actor(c, request, True, True))


def request_backup(c, uid):
    from worker import enqueue

    ready()
    waiting = c.execute(
        "SELECT id FROM jobs WHERE id LIKE 'manual/%' AND kind='backup' AND state IN ('ready','running')"
    ).fetchone()
    if waiting:
        # One that failed and waits for its next try goes now.
        c.execute("UPDATE jobs SET due=?,attempts=0 WHERE id=? AND state='ready'", (now(), waiting[0]))
        return {"id": waiting[0]}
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
    ready()
    return Response(archive.dump(), media_type="application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="phoenix-backup-{int(now())}.pv"'})


@router.post("/admin/backup/migration")
def backup_migration(request: Request):
    """A POST, so the owner has just confirmed who they are: the bundle holds the keys."""
    import archive

    with conn(True) as c:
        uid = actor(c, request, True, True)
        ready()
        audit(c, uid, "migration-export", "keys")
    return Response(archive.bundle_bytes(), media_type="application/gzip", headers={
        "Content-Disposition": f'attachment; filename="phoenix-migration-{int(now())}.tgz"'})


def stored(name):
    import archive

    try:
        return archive.point(name)
    except ValueError as error:
        check(False, str(error), 404)


@router.get("/admin/backups/{name}")
def backup_file(name: str, request: Request):
    with conn() as c:
        actor(c, request, True)
    return FileResponse(stored(name), media_type="application/octet-stream", filename=name)


@router.post("/admin/backups/{name}/delete")
def backup_delete(name: str, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        stored(name).unlink(missing_ok=True)
        audit(c, uid, "backup-delete", name)
    return {"ok": True}


def install(check_password):
    """Owner-confirmed restore from a stored point, an uploaded backup or a migration bundle."""

    @router.post("/admin/backup/restore")
    def backup_restore(request: Request, password: str = Form(""), commit: bool = Form(True),
                       name: str = Form(""), file: UploadFile | None = File(None)):
        import archive
        from sqlalchemy.exc import SQLAlchemyError

        if commit:
            check_password(request, password)
        with conn() as c:
            uid = actor(c, request, True)
        ready()
        check(name or file, "یک فایل انتخاب کنید.")
        raw = stored(name).read_bytes() if name else file.file.read(archive.LIMIT + 1)
        check(0 < len(raw) <= archive.LIMIT, "اندازهٔ فایل نامعتبر است.")
        try:
            rows, at = archive.prepare(raw)
            # Tried on a throwaway copy first; the site's own data is not touched yet.
            archive.rehearse(rows)
        except ValueError as error:
            check(False, str(error), 422)
        except SQLAlchemyError:
            check(False, "این فایل با نسخهٔ فعلی سایت سازگار نیست؛ شاید با نسخهٔ تازه‌تری ساخته شده است.", 422)
        about = dict(at=at, members=sum(m["role"] == "user" for m in rows["member"]),
                     services=sum(not s["archived"] for s in rows["service"]), orders=len(rows["sale"]))
        if not commit:
            return dict(about, shared=archive.shared())
        check(any(m["role"] == "admin" for m in rows["member"]), "در این فایل حساب مالک نیست.", 422)
        undo = ""
        if archive.shared():
            try:
                undo = archive.save("before-restore").name
            except OSError:
                check(False, "نسخهٔ احتیاطی از دادهٔ فعلی ذخیره نشد (فضای دیسک را بررسی کنید)؛ چیزی عوض نشد.", 422)
        try:
            archive.restore_replace(rows)
        except SQLAlchemyError:
            check(False, "بازگردانی انجام نشد و دادهٔ فعلی دست‌نخورده ماند. چند لحظهٔ دیگر دوباره امتحان کنید.", 422)
        with conn(True) as c:
            same = c.execute("SELECT id FROM member WHERE id=?", (uid,)).fetchone()
            audit(c, uid if same else None, "restore", undo or name or "file")
        return dict(about, ok=True, undo=undo)
