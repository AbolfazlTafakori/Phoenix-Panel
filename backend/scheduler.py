import os
from typing import Literal
from fastapi import Request
from pydantic import Field
from shop import router, Input, actor, now, key, audit, check
from database import conn


class Schedule(Input):
    mode: Literal["", "1", "3", "6", "12", "daily", "weekly"] = ""
    hour: int = Field(default=0, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)
    weekday: int = Field(default=6, ge=0, le=6)
    zone: Literal["UTC", "Asia/Tehran"] = "Asia/Tehran"
    # Scheduled copies kept on the server; the ones made by hand are never dropped.
    keep: int = Field(default=14, ge=1, le=500)
    version: str = ""


def schedule(c):
    row = c.execute(
        "SELECT body FROM resource WHERE kind='schedule' AND id='main'"
    ).fetchone()
    if row:
        return Schedule.model_validate_json(row[0])
    return Schedule(
        mode=os.getenv("PV_SCHEDULE", ""),
        hour=int(os.getenv("PV_HOUR", 0)),
        minute=int(os.getenv("PV_MINUTE", 0)),
        weekday=int(os.getenv("PV_WEEKDAY", 6)),
        zone=os.getenv("PV_ZONE", "Asia/Tehran"),
    )


def preview(s, at):
    from worker import slots

    return slots(at, s.mode, s.hour, s.minute, s.weekday, s.zone) if s.mode else []


@router.post("/admin/schedule")
def save(d: Schedule, request: Request, commit: bool = False):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        check(d.version == schedule(c).version)
        if commit:
            d.version = key()
            c.execute(
                """INSERT INTO resource VALUES('schedule','main',?,1) ON CONFLICT(kind,id)
              DO UPDATE SET body=excluded.body""",
                (d.model_dump_json(),),
            )
            c.execute(
                "UPDATE jobs SET state='cancelled' WHERE kind='backup' AND id LIKE 'backup/%' AND state='ready' AND due>?",
                (now(),),
            )
            audit(c, uid, "schedule", d.version)
        return {"slots": preview(d, now()), "schedule": d.model_dump()}
