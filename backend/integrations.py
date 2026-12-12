"""Workers for deployment-supplied providers, loaded through Python package entry points."""

import json, os
from decimal import Decimal
from importlib.metadata import entry_points
from database import conn
from providers import Transfer, matches
from shop import audit, check, compatible, deliver, lock, notify, now, settings


def configured(kind):
    return os.getenv("PV_" + kind.upper(), "")


def adapter(kind, name):
    entries = list(entry_points(group="phoenix_verify." + kind, name=name))
    if len(entries) != 1:
        raise RuntimeError("اتصال تنظیم نشده است.")
    return entries[0].load()()


def queue(c, kind, id):
    name = configured(kind)
    if not name:
        return False
    if kind == "observer" and not settings(c).get("observe"):
        return False
    if kind == "provider":
        requested = c.execute(
            "SELECT requested FROM sale WHERE id=?", (id,)
        ).fetchone()[0]
        if (
            requested
            and not c.execute(
                "SELECT service_id FROM provider_service WHERE service_id=? AND provider=?",
                (requested, name),
            ).fetchone()
        ):
            return False
    c.execute(
        "INSERT INTO jobs(id,kind,body,due) VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
        (kind + "/" + id, kind, json.dumps({"id": id, "adapter": name}), now()),
    )
    return True


def payment(job):
    payload = json.loads(job["body"])
    id, name = payload["id"], payload["adapter"]
    with conn() as c:
        if name != configured("observer") or not settings(c).get("observe"):
            return "cancelled"
        r = c.execute(
            """SELECT sale.*,tracking FROM sale JOIN proof ON sale_id=sale.id WHERE sale.id=? AND method='crypto' AND state='pending_review'""",
            (id,),
        ).fetchone()
        if not r or r["review_required"]:
            return "review"
        snap = json.loads(r["snapshot"])
        dst = snap["destination"]
        if not dst.get("asset"):
            return "review"
        expected = Transfer(
            r["tracking"],
            dst["network"],
            dst["asset"],
            dst["destination"],
            Decimal(snap["units"]),
            dst["confirmations"],
            True,
        )
    result = adapter("observer", name).lookup(expected.network, expected.txid)
    if not matches(result, expected):
        return "review"
    with conn(True) as c:
        r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (id,)).fetchone()
        if (
            r["state"] != "pending_review"
            or r["review_required"]
            or not settings(c).get("observe")
            or configured("observer") != name
        ):
            return "cancelled"
        if not c.execute(
            "SELECT id FROM member WHERE id=? AND status='approved'" + lock, (r["uid"],)
        ).fetchone():
            return "review"
        c.execute("UPDATE sale SET state='approved',paid=? WHERE id=?", (now(), id))
        audit(c, None, "approve", id)
        notify(c, r["uid"], "پرداخت پس از تطبیق تراکنش تأیید شد.")
        from stock import allocate

        allocate(c, id)
    return "done"


def fulfill(job):
    payload = json.loads(job["body"])
    id, name = payload["id"], payload["adapter"]
    with conn(True) as c:
        r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (id,)).fetchone()
        if (
            not r
            or r["state"] != "approved"
            or r["delivery"] not in ("pending", "processing", "needs_review")
        ):
            return "cancelled"
        if name != configured("provider") or not settings(c).get("auto"):
            return "review"
        plan = json.loads(r["snapshot"])["plan"]
        uid = r["uid"]
        if not c.execute(
            "SELECT id FROM member WHERE id=? AND status='approved'" + lock, (uid,)
        ).fetchone():
            return "review"
        external = None
        if r["requested"]:
            compatible(c, uid, r["requested"], plan)
            mapped = c.execute(
                "SELECT external_id FROM provider_service WHERE service_id=? AND provider=?",
                (r["requested"], name),
            ).fetchone()
            if not mapped:
                return "review"
            external = mapped[0]
        recovery = r["delivery"] != "pending"
        c.execute("UPDATE sale SET delivery='processing' WHERE id=?", (id,))
    try:
        client = adapter("provider", name)
        if recovery:
            result = client.reconcile(id)
        else:
            try:
                result = (
                    client.renew(id, external, plan)
                    if external
                    else client.provision(id, plan)
                )
            except TimeoutError:
                result = client.reconcile(id)
        check(
            isinstance(result, dict)
            and result.get("confirmed") is True
            and result.get("order_id") == id
        )
        remote = result.get("external_id")
        check(
            isinstance(remote, str)
            and 0 < len(remote) <= 256
            and (external is None or remote == external)
        )
        with conn(True) as c:
            r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (id,)).fetchone()
            # A stalled worker may return after its lease was taken by another worker.
            lease = c.execute(
                "SELECT lease FROM jobs WHERE id=? AND state='running'" + lock,
                (job["id"],),
            ).fetchone()
            if (
                not lease
                or lease[0] != job["lease"]
                or r["state"] != "approved"
                or r["delivery"] != "processing"
            ):
                return "review"
            check(configured("provider") == name and settings(c).get("auto"))
            sid = deliver(c, r, result.get("credential", ""))
            if not external:
                c.execute(
                    "INSERT INTO provider_service VALUES(?,?,?)", (sid, name, remote)
                )
            notify(c, uid, "سرویس پس از تأیید تأمین‌کننده تحویل شد.")
            audit(c, None, "deliver", id)
        return "done"
    except Exception:
        with conn(True) as c:
            c.execute(
                "UPDATE sale SET delivery='needs_review' WHERE id=? AND delivery='processing' AND EXISTS (SELECT id FROM jobs WHERE id=? AND lease=?)",
                (id, job["id"], job["lease"]),
            )
        return "review"
