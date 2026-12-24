"""Usage as W-UI has it right now, for the member's pages, the owner's and the worker.

Everybody watching shares one answer for a few seconds, so a full site costs W-UI
no more than one person does. Nothing here changes anything on W-UI."""
import hashlib
import json
import math
import threading
import time

import httpx
from fastapi import Request

import shop
from database import conn
from resellers import AccessError, Resellers
from shop import now, router
from wui import client_for, epoch

FRESH = 3  # seconds one answer is shared for
PAGE = 200  # the most clients W-UI lists at once
REST = {False: 15, True: 300}  # after a failure; a refused sign-in is not hammered

_seen = {}  # (provider, external) -> (monotonic, epoch, state); a state of None is gone
_down = {}  # part of a panel -> monotonic time to leave it alone until
_locks = {}
_guard = threading.Lock()


def client_state(row):
    speed = row.get("speed") or {}
    return dict(
        used=int(row.get("usedBytes") or 0), capacity=int(row.get("quotaBytes") or 0),
        ends=epoch(row.get("expiresAt")),
        # A term that starts on the first connection has no date yet.
        waiting=int(row.get("durationDays") or 0) if row.get("startOnFirstUse") and not row.get("expiresAt") else 0,
        off=row.get("status") == "disabled" or bool(row.get("ownerPaused")),
        online=int(row.get("onlineNow") or 0),
        up=int(speed.get("up") or 0), down=int(speed.get("down") or 0),
    )


def reseller_state(row):
    seats = row.get("capacity") or {}
    ends = epoch(row.get("expiresAt"))
    used, capacity = int(row.get("usedBytes") or 0), int(row.get("quotaBytes") or 0)
    return dict(
        used=used, capacity=capacity, ends=ends,
        waiting=int(row.get("durationDays") or 0) if not ends else 0,
        # W-UI also closes a panel whose term or quota ran out; that is not a suspension.
        off=not row.get("enabled", True) and not (0 < ends <= now()) and not (capacity and used >= capacity),
        users=int(seats.get("usersUsed") or 0) if seats.get("userMode") else int(row.get("users") or 0),
        users_limit=int(row.get("clientLimit") or 0),
    )


def ask_clients(client, wanted, found):
    """One request per client, or whole pages when that is fewer requests."""
    left = set(wanted)
    if len(left) > 4:
        number = 1
        while left:
            page = client.request("GET", "clients", params={"perPage": PAGE, "page": number})
            for row in page["items"]:
                if str(row["id"]) in left:
                    left.discard(str(row["id"]))
                    found[str(row["id"])] = client_state(row)
            number += 1
            pages = math.ceil(page["total"] / PAGE)
            if number > pages or pages - number + 1 > len(left):
                break
    for external in left:
        try:
            found[external] = client_state(client.request("GET", f"clients/{int(external)}"))
        except ValueError as error:
            if getattr(error, "status", None) != 404:
                raise
            found[external] = None


def ask_resellers(client, wanted, found):
    if not client.admin:
        raise AccessError("دسترسی نمایندگان تنظیم نشده است.")
    rows = {"reseller:" + str(row["id"]): row for row in Resellers(
        client.base.removesuffix("/api/"), client.admin, {}, transport=client.transport).watch()}
    found.update({x: reseller_state(rows[x]) if x in rows else None for x in wanted})


def part_of(provider, client, panels):
    access = json.dumps([client.base, client.token, client.admin], sort_keys=True)
    return provider, panels, hashlib.sha256(access.encode()).hexdigest()


def pull(rows, fresh=FRESH):
    """{(provider, external): (epoch, state)} for mappings, asking W-UI where the last
    answer has aged. What W-UI did not answer keeps its last figures and their time."""
    groups = {}
    for row in rows:
        name = row["provider"], row["external_id"].startswith("reseller:")
        groups.setdefault(name, set()).add(row["external_id"])
    out, news = {}, {}
    for (provider, panels), wanted in groups.items():
        with _guard:
            gate = _locks.setdefault((provider, panels), threading.Lock())
        # Whoever is already asking will bring the answer for this caller too.
        if gate.acquire(timeout=5):
            try:
                aged = {x for x in wanted if time.monotonic() - _seen.get((provider, x), (-1e9,))[0] >= fresh}
                if aged:
                    news.update(ask(provider, panels, aged))
            finally:
                gate.release()
        for x in wanted:
            if (provider, x) in _seen:
                out[provider, x] = _seen[provider, x][1:]
    return out, news


def ask(provider, panels, wanted):
    try:
        with conn() as c:
            client = client_for(c, provider.removeprefix("wui:"))
    except Exception:
        return {}
    part = part_of(provider, client, panels)
    if _down.get(part, 0) > time.monotonic():
        return {}
    client.timeout = 6
    found = {}
    try:
        (ask_resellers if panels else ask_clients)(client, wanted, found)
        _down.pop(part, None)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError) as error:
        # What did arrive before it stopped answering still counts.
        _down[part] = time.monotonic() + REST[isinstance(error, AccessError)]
    stamp = time.monotonic(), now()
    news = {(provider, x): state for x, state in found.items()}
    _seen.update({name: (*stamp, state) for name, state in news.items()})
    return news


def forget(provider, external):
    """After the owner changes an account, the next look must be a new one."""
    _seen.pop((provider, external), None)


def figures(service, state):
    """What the service row keeps. A panel sold by users keeps its user ceiling there
    and no usage: a full one still works, so it must never read as used up."""
    if service["bytes_per_gb"] == 1:
        return 0, state["users_limit"], state["ends"]
    return state["used"], state["capacity"], state["ends"]


def store(rows, news):
    changed = []
    for row in rows:
        state = news.get((row["provider"], row["external_id"]))
        waits = state["waiting"] if state and "online" in state else 0
        if state and (*figures(row, state), waits) != (row["used"], row["capacity"], row["ends"], row["waits"]):
            changed.append((*figures(row, state), waits, row["id"]))
    if changed:
        with conn(True) as c:
            for values in changed:
                # A renewal being applied writes its own figures.
                c.execute("""UPDATE service SET used=?,capacity=?,ends=?,waits=? WHERE id=? AND archived=0
                          AND NOT EXISTS (SELECT 1 FROM sale WHERE requested=service.id
                          AND state='approved' AND delivery='processing')""", values)


MAPPED = """SELECT s.id,s.uid,s.used,s.capacity,s.ends,s.waits,s.bytes_per_gb,p.provider,p.external_id
    FROM service s JOIN provider_service p ON p.service_id=s.id
    WHERE s.archived=0 AND p.provider LIKE 'wui:%'"""


def sync():
    """The worker's round: every service, so alerts and lists hold without a visitor."""
    with conn() as c:
        rows = list(c.execute(MAPPED))
    store(rows, pull(rows, 0)[1])


@router.get("/live")
def live(request: Request, service: str = ""):
    with conn() as c:
        user = shop.current(c, request)
        query, args = MAPPED, []
        if user["role"] != "admin":
            query += " AND s.uid=?"
            args.append(user["id"])
        if service:
            query += " AND s.id=?"
            args.append(service)
        rows = list(c.execute(query, args))
    seen, news = pull(rows)
    store(rows, news)
    out = []
    for row in rows:
        at, state = seen.get((row["provider"], row["external_id"]), (0, None))
        item = dict(id=row["id"], at=at, fresh=bool(at) and now() - at <= 30, gone=bool(at) and state is None)
        if state:
            used, capacity, ends = figures(row, state)
            item.update(state, used=used, capacity=capacity, ends=ends, traffic=state["used"])
        out.append(item)
    return {"now": now(), "services": out}
