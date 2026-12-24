import json, os, threading, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from database import Bell, conn, pg
from shop import now, key, expire, notify, settings
from telegram import Unavailable
import archive, bots, chains, club, gateways, growth, integrations, perks, salesbot, scheduler, words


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
        own = growth.load(c)
        # Trials are short and small, so the owner may have them warned by hours and megabytes instead.
        tried = {r[0] for r in c.execute(
            "SELECT s.id FROM service s JOIN sale ON sale.service_id=s.id WHERE s.archived=0 AND s.paused=0 AND sale.request_hash='trial' AND sale.requested IS NULL "
            "AND NOT EXISTS(SELECT 1 FROM sale more WHERE more.uid=s.uid AND more.requested=s.id AND more.state='approved')")} if own.trial_hours or own.trial_mb else set()
        for s in list(c.execute(
            """SELECT s.*,m.peer,m.bot,m.alerts,m.linkedAt FROM service s JOIN member m ON m.id=s.uid
            WHERE m.status='approved' AND paused=0 AND ((ends>0 AND ends<=?) OR used>=capacity*? OR capacity>0 AND capacity-used<=?)""",
            (at + warn * 86400, usage / 100, own.trial_mb * 10**6 if tried else -1),
        )):
            if s["id"] in tried:
                trying(c, s, own, at)
                continue
            name = s["label"] or s["title"]
            days_left = max(0, (s["ends"] - at + 86399) // 86400) if s["ends"] else 0
            expired = 0 < s["ends"] <= at
            depleted = s["capacity"] and s["used"] >= s["capacity"]
            for event, condition, body in [
                (
                    "expiry",
                    0 < s["ends"] <= at + warn * 86400,
                    words.say(c, "ended", service=name)
                    if expired
                    else words.say(c, "ending", service=name, days=days_left),
                ),
                (
                    "usage",
                    s["capacity"] and s["used"] >= s["capacity"] * usage / 100,
                    words.say(c, "empty", service=name)
                    if depleted
                    else words.say(c, "low", service=name, used=usage),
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


def trying(c, s, g, at):
    """The one word a trial gets before its end; what follows it is a campaign's (see growth)."""
    if s["archived"] or 0 < s["ends"] <= at or s["capacity"] and s["used"] >= s["capacity"]:
        return
    hours, left = (s["ends"] - at + 3599) // 3600 if s["ends"] else None, s["capacity"] - s["used"]
    if g.trial_hours and hours is not None and hours <= g.trial_hours:
        say = f"{hours} ساعت"
    elif g.trial_mb and s["capacity"] and left <= g.trial_mb * 10**6:
        say = f"{max(1, left // 10**6)} مگابایت"
    else:
        return
    notify(c, s["uid"], words.say(c, "tryend", service=s["label"] or s["title"], left=say), f"tryend/{s['id']}")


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
            ORDER BY CASE WHEN kind='backup' OR body LIKE '%"cast": "%' THEN 1 ELSE 0 END,due LIMIT 1"""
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


def show(bot, config, d, screen):
    """What shop.push() was given: words, a copy of the owner's own message, a picture first."""
    chat = int(d["peer"])
    if d.get("unpin"):
        return bot.call("unpinAllChatMessages", chat_id=chat)
    if d.get("copy"):
        source, message, forward = d["copy"]
        return bot.call("forwardMessage" if forward else "copyMessage", chat_id=chat, from_chat_id=int(source), message_id=int(message))
    if d.get("photo"):
        try:
            bot.call("sendPhoto", chat_id=chat, photo=d["photo"])
        except Unavailable:
            pass  # The words are worth more than the picture.
    return bots.deliver(config, d["peer"], screen)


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
        elif job["kind"] == "power":
            import partner

            state = partner.carry(job)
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
            with conn() as c:
                valid = allowed(c, d)
            if (
                not valid
                or config["identity"] != d["bot"]
                or valid["version"] != config["version"]
            ):
                return finish(job, "cancelled", "")
            screen = salesbot.alert(d.get("body") or "اعلان تازه‌ای در حساب شما ثبت شد.",
                                    d.get("id"), os.getenv("PV_ORIGIN", ""))
            if d["peer"] == config["owner_id"]:
                screen = salesbot.for_owner(screen)
            sent = show(bot, config, d, screen)
            if d.get("hand"):
                try:
                    perks.hand(config, d)
                except Exception:
                    pass  # The news has arrived, and the link is on the page of the service.
            if d.get("pin"):
                try:
                    bot.call("pinChatMessage", chat_id=int(d["peer"]), message_id=sent["message_id"], disable_notification=True)
                except Exception:
                    pass  # It has arrived; the pin is an extra.
        elif job["kind"] == "owner":
            d = json.loads(job["body"])
            with conn() as c:
                config = bots.get(c, "sales")
            if not config or config["identity"] != d["bot"]:
                return finish(job, "cancelled", "")
            to = d.get("to") or config["owner_id"]
            if d.get("to"):
                with conn() as c:
                    if not club.listens(c, to):
                        return finish(job, "cancelled", "")
            if to.startswith(("@", "-")):
                bots.post(config, to, (salesbot.esc(d["body"]), []))
            else:
                bots.deliver(config, to, bots.owner_screen(d["body"], d.get("buttons")))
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


EVERY = 30  # seconds between two rounds of housekeeping


def tidy():
    """What is due by the clock: alerts, usage, rates, campaigns."""
    try:
        archive.announce()
    except OSError as error:
        print("backup folder:", error, flush=True)
    scan()
    enforce()
    bots.refresh_emoji()
    try:
        gateways.sweep()
    except Exception as error:
        print("gateways:", type(error).__name__, flush=True)
    try:
        perks.watch()
    except Exception as error:
        print("watch:", type(error).__name__, flush=True)
    try:
        chains.refresh()
    except Exception:
        pass  # Prices grow old and the coin is not offered until they return.
    steps = [("resume", lambda c: integrations.resume(c)), ("updates", forget)]
    steps += [(step.__name__, lambda c, step=step: step(c, growth.load(c))) for step in growth.STEPS]
    for name, step in steps:
        try:
            with conn(True) as c:
                step(c)
        except Exception as error:
            print(name + ":", type(error).__name__, flush=True)


def forget(c):
    """Telegram repeats an update for a day at most."""
    c.execute("DELETE FROM updates WHERE at<? AND id NOT LIKE 'empty/%'", (now() - 172800,))


def clock():
    """Housekeeping, on a line of its own: a slow panel or rate must not hold up what customers wait for."""
    while True:
        begun = time.monotonic()
        try:
            tidy()
        except Exception as error:
            print("round:", type(error).__name__, flush=True)
        time.sleep(max(1, EVERY - (time.monotonic() - begun)))


def rest():
    """How long nothing falls due. Those put off for later ring no bell."""
    with conn() as c:
        due = c.execute("SELECT MIN(due) FROM jobs WHERE state IN ('ready','running') AND attempts<5").fetchone()[0]
    return EVERY if due is None else min(EVERY, max(1, due - now()))


def main():
    threading.Thread(target=clock, daemon=True).start()
    bell = Bell()
    while True:
        job = claim()
        if job:
            run(job)
        else:
            bell.wait(rest())


if __name__ == "__main__":
    main()
