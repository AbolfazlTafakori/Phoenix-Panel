import json, os, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from database import conn, pg
from shop import now, key, expire, settings
from telegram import Unavailable
import archive, bots, scheduler


def slots(at, mode, hour=0, minute=0, weekday=6, zone="Asia/Tehran"):
    if (
        zone not in ("UTC", "Asia/Tehran")
        or mode not in ("1", "3", "6", "12", "daily", "weekly")
        or not 0 <= weekday <= 6
    ):
        raise ValueError()
    local = datetime.fromtimestamp(at, ZoneInfo(zone))
    point = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if mode == "weekly":
        point += timedelta(days=((weekday - 1) % 7 - point.weekday()) % 7)
        step = timedelta(days=7)
    elif mode == "daily":
        step = timedelta(days=1)
    else:
        step = timedelta(hours=int(mode))
        point -= timedelta(days=1)
    while point.timestamp() < at:
        point += step
    return [int((point + i * step).timestamp()) for i in range(3)]


def enqueue(c, id, kind, body, due):
    c.execute(
        "INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
        (id, kind, json.dumps(body), due),
    )


def scan():
    at = now()
    with conn(True) as c:
        expire(c)
        plan = scheduler.schedule(c)
        if plan.mode and os.getenv("PV_BACKUP_KEY"):
            due = scheduler.preview(plan, at)[0]
            enqueue(
                c,
                "backup/" + plan.version + "/" + str(due),
                "backup",
                {"target": (bots.get(c, "backup") or {}).get("version")},
                due,
            )
        preferences = settings(c)
        warn = preferences.get("warn", 5)
        usage = preferences.get("usage", 80)
        for s in c.execute(
            """SELECT s.*,m.peer,m.bot,m.alerts,m.linkedAt FROM service s JOIN member m ON m.id=s.uid
            WHERE m.status='approved' AND paused=0 AND ((ends>0 AND ends<=?) OR used>=capacity*?)""",
            (at + warn * 86400, usage / 100),
        ):
            name = s["label"] or s["title"]
            days_left = max(0, (s["ends"] - at + 86399) // 86400) if s["ends"] else 0
            expired = 0 < s["ends"] <= at
            depleted = s["capacity"] and s["used"] >= s["capacity"]
            for event, condition, body in [
                (
                    "expiry",
                    0 < s["ends"] <= at + warn * 86400,
                    f"سرویس «{name}» منقضی شد. برای فعال‌سازی دوباره آن را تمدید کنید یا به پشتیبانی پیام دهید."
                    if expired
                    else f"اعتبار سرویس «{name}» رو به پایان است ({days_left} روز مانده). برای ادامه تمدید کنید.",
                ),
                (
                    "usage",
                    s["capacity"] and s["used"] >= s["capacity"] * usage / 100,
                    f"حجم سرویس «{name}» به پایان رسید. برای ادامه، حجم یا پلن جدید تهیه کنید."
                    if depleted
                    else f"مصرف سرویس «{name}» به {usage}٪ رسید. در صورت نیاز حجم بیشتری تهیه کنید.",
                ),
            ]:
                if not condition:
                    continue
                id = "/".join(
                    map(str, (event, s["uid"], s["id"], s["ends"], s["capacity"]))
                )
                new = c.execute(
                    "INSERT INTO notice(id,uid,body,created) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
                    (id, s["uid"], body, at),
                )
                if new.rowcount and s["alerts"] and s["peer"] and not s["mute"]:
                    enqueue(
                        c,
                        id,
                        "alert",
                        dict(
                            {k: s[k] for k in ("uid", "peer", "bot", "id", "ends", "linkedAt")},
                            body=body,
                        ),
                        at,
                    )


def enforce():
    """Sync remote W-UI usage and quota into local services.

    W-UI enforces expiry and quota itself (a client turns 'expired' or
    'exhausted' and stops serving), so this only mirrors the remote numbers
    into the local record; it never writes back to the panel.
    """
    with conn() as c:
        rows = list(
            c.execute(
                """SELECT ps.provider,ps.external_id FROM provider_service ps
                JOIN service s ON s.id=ps.service_id
                WHERE s.archived=0 AND ps.provider LIKE 'wui:%'
                AND ps.external_id NOT LIKE 'reseller:%'"""
            )
        )
    from wui import client_for

    for row in rows:
        panel = row["provider"].split("wui:", 1)[1]
        external = row["external_id"]
        try:
            with conn() as c:
                client = client_for(c, panel)
            state = client.status(external)
        except Exception:
            continue
        with conn(True) as c:
            c.execute(
                "UPDATE service SET used=?,capacity=?,ends=? WHERE id=(SELECT service_id FROM provider_service WHERE provider=? AND external_id=?) AND archived=0",
                (state["used"], state["capacity"], state["ends"], row["provider"], external),
            )


def claim():
    with conn(True) as c:
        at = now()
        c.execute(
            "UPDATE jobs SET state='review' WHERE state='running' AND due<=? AND kind IN ('alert','webhook','backup')",
            (at,),
        )
        c.execute(
            "UPDATE jobs SET state='failed' WHERE attempts>=5 AND state='running' AND due<=?",
            (at,),
        )
        job = c.execute(
            """SELECT * FROM jobs WHERE state IN ('ready','running') AND due<=? AND attempts<5
            ORDER BY due LIMIT 1"""
            + (" FOR UPDATE SKIP LOCKED" if pg else ""),
            (at,),
        ).fetchone()
        if job:
            job["lease"] = key()
            c.execute(
                "UPDATE jobs SET state='running',lease=?,attempts=attempts+1,due=? WHERE id=?",
                (job["lease"], at + 300, job["id"]),
            )
        return job


def allowed(c, d):
    config = bots.get(c, "sales")
    if (
        not config
        or config["identity"] != d["bot"]
        or d["peer"] == config["owner_id"]
        or settings(c).get("maintenance")
    ):
        return None
    if not c.execute(
        """SELECT id FROM member WHERE id=? AND status='approved' AND role='user'
                        AND peer=? AND bot=? AND linkedAt=? AND alerts=1""",
        (d["uid"], d["peer"], d["bot"], d.get("linkedAt")),
    ).fetchone():
        return None
    if (
        "id" in d
        and not c.execute(
            """SELECT id FROM service WHERE id=? AND uid=? AND ends=?
          AND paused=0 AND mute=0""",
            (d["id"], d["uid"], d["ends"]),
        ).fetchone()
    ):
        return None
    return config


def run(job):
    state, result = "done", ""
    try:
        if job["kind"] in ("provider", "observer"):
            import integrations

            state = (
                integrations.fulfill(job)
                if job["kind"] == "provider"
                else integrations.payment(job)
            )
        elif job["kind"] == "backup":
            file = archive.save()
            result = file.name
            with conn() as c:
                target = bots.get(c, "backup")
                primary = bots.get(c, "sales")
            if os.getenv("PV_ALLOW_SEND") == "yes" and target and target["identity"]:
                try:
                    planned = json.loads(job["body"]).get("target")
                    if planned != target["version"]:
                        raise Unavailable()
                    bots.client(target).backup(
                        bots.client(primary),
                        int(target["group_id"]),
                        target["topic"],
                        file.read_bytes(),
                    )
                except Exception:
                    state = "review"
        elif job["kind"] == "webhook":
            import webhooks

            d = json.loads(job["body"])
            with conn() as c:
                enabled = settings(c).get("webhook")
            if not enabled or d["target"] != webhooks.identity():
                return finish(job, "cancelled", "")
            webhooks.send(job["id"], d["event"])
        elif job["kind"] == "alert":
            d = json.loads(job["body"])
            with conn() as c:
                config = allowed(c, d)
            if not config or os.getenv("PV_ALLOW_SEND") != "yes":
                return finish(job, "cancelled", "")
            bot = bots.client(config)
            info = bot.identify()
            with conn() as c:
                valid = allowed(c, d)
            if (
                not valid
                or str(info["id"]) != d["bot"]
                or valid["version"] != config["version"]
            ):
                return finish(job, "cancelled", "")
            origin = os.getenv("PV_ORIGIN", "")
            fields = {"chat_id": int(d["peer"]),
                      "text": d.get("body") or "اعلان تازه‌ای در حساب شما ثبت شد."}
            if origin.startswith("https://"):
                # Telegram wants reply_markup as a JSON string over form data.
                fields["reply_markup"] = json.dumps(
                    {"inline_keyboard": [[{"text": "ورود به پنل کاربری", "url": origin}]]}
                )
            bot.call("sendMessage", **fields)
        else:
            state = "failed"
    except Exception:
        state = (
            "review"
            if job["kind"] in ("alert", "webhook")
            else "failed"
            if job["attempts"] >= 4
            else "ready"
        )
    finish(job, state, result)


def finish(job, state, result):
    with conn(True) as c:
        c.execute(
            "UPDATE jobs SET state=?,result=?,due=?,lease=NULL WHERE id=? AND lease=?",
            (state, result, now() + 60 * 2 ** job["attempts"], job["id"], job["lease"]),
        )


if __name__ == "__main__":
    while True:
        scan()
        enforce()
        while job := claim():
            run(job)
        time.sleep(30)
