import json, os, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from database import conn, pg
from shop import now, key, expire, settings
from telegram import Unavailable
import archive, bots, chains, integrations, salesbot, scheduler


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
                    else f"مصرف سرویس «{name}» به {usage}% رسید. در صورت نیاز حجم بیشتری تهیه کنید.",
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
    """Mirror W-UI's own figures into local services.

    W-UI enforces expiry and quota itself (a client turns 'expired' or
    'exhausted' and stops serving), so this never writes back to the panel.
    """
    import live

    try:
        live.sync()
    except Exception:
        # The next round tries again; jobs and alerts must not wait for W-UI.
        pass


def claim():
    with conn(True) as c:
        at = now()
        c.execute(
            "UPDATE jobs SET state='review' WHERE state='running' AND due<=? AND kind IN ('alert','owner','webhook','backup')",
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
            state = (
                integrations.fulfill(job)
                if job["kind"] == "provider"
                else integrations.payment(job)
            )
        elif job["kind"] == "backup":
            by_hand = job["id"].startswith("manual/")
            with conn() as c:
                keep = scheduler.schedule(c).keep
            file = archive.save("manual" if by_hand else "auto", None if by_hand else keep)
            result = file.name
            with conn() as c:
                target = bots.get(c, "backup")
                primary = bots.get(c, "sales")
            if target and target["identity"]:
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
        elif job["kind"] == "compensate":
            import compensate

            state = compensate.carry(job)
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
            if not config:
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
            screen = salesbot.alert(d.get("body") or "اعلان تازه‌ای در حساب شما ثبت شد.",
                                    d.get("id"), os.getenv("PV_ORIGIN", ""))
            bots.deliver(config, d["peer"], screen)
        elif job["kind"] == "owner":
            d = json.loads(job["body"])
            with conn() as c:
                config = bots.get(c, "sales")
            if not config or config["identity"] != d["bot"]:
                return finish(job, "cancelled", "")
            bots.deliver(config, config["owner_id"], bots.owner_screen(d["body"], d.get("buttons")))
        else:
            state = "failed"
    except Exception as error:
        if job["kind"] == "backup":
            # Shown to the owner: a full disk or a missing key is theirs to fix.
            result = (getattr(error, "strerror", None) or str(error) or type(error).__name__)[:200]
        state = (
            "review"
            if job["kind"] in ("alert", "owner", "webhook")
            else "failed"
            if job["attempts"] >= 4
            else "ready"
        )
    if state == "wait":
        with conn(True) as c:
            c.execute("UPDATE jobs SET state='ready',attempts=0,due=?,lease=NULL WHERE id=? AND lease=?",
                      (now() + 20, job["id"], job["lease"]))
        return
    finish(job, state, result)


def finish(job, state, result):
    with conn(True) as c:
        c.execute(
            "UPDATE jobs SET state=?,result=?,due=?,lease=NULL WHERE id=? AND lease=?",
            (state, result, now() + 60 * 2 ** job["attempts"], job["id"], job["lease"]),
        )


if __name__ == "__main__":
    while True:
        try:
            archive.announce()
        except OSError as error:
            print("backup folder:", error, flush=True)
        scan()
        enforce()
        bots.refresh_emoji()
        try:
            chains.refresh()
        except Exception:
            pass  # Prices grow old and the coin is not offered until they return.
        try:
            with conn(True) as c:
                integrations.resume(c)
        except Exception as error:
            print("resume:", type(error).__name__, flush=True)
        # A slow network must not keep prices, alerts and usage waiting behind it.
        until = time.monotonic() + 60
        while busy := time.monotonic() < until:
            job = claim()
            if not job:
                break
            run(job)
        if not busy:
            continue
        time.sleep(30)
