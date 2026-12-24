"""What the owner has said about each server behind the plans: whether it sells, to whom, how many
it holds, and what a customer sees it called. A server nobody has touched is open to everybody, so
a shop that uses none of this pays for one small query. The owner's screens are in nodebot.py."""
import json
from shop import check, key, now

WHO = {"": "همه", "agents": "فقط همکاران", "buyers": "فقط مشتری‌ها"}


def every(c):
    """{(panel, tunnel): row} of the servers we have seen."""
    return c.once("node", "every", lambda: {(r["panel"], r["tunnel"]): dict(r) for r in c.execute("SELECT * FROM node ORDER BY panel,tunnel")})


def called(c, panel, tunnel, title=""):
    n = every(c).get((panel, tunnel))
    return n and (n["name"] or n["title"]) or title or f"سرور {tunnel}"


def tunnels_of(row):
    """The servers in a row of wui_plan, or in the plan a sale has kept."""
    if "wui_tunnel" in row:
        return row.get("wui_tunnels") or [row["wui_tunnel"]]
    return json.loads(row["tunnels"]) if row["tunnels"] else [row["tunnel"]]


# ---- how full they are

def holds(c):
    """{(panel, tunnel): the services that still run there}."""
    return c.once("sale", "nodes", lambda: count(c))


def under(c):
    """{plan: [the ids of its servers]}, for a discount of a server."""
    return c.once("wui_plan", "under", lambda: {r["plan"]: [every(c)[r["panel"], t]["id"] for t in tunnels_of(r) if (r["panel"], t) in every(c)]
                                                for r in c.execute("SELECT plan,panel,tunnel,tunnels FROM wui_plan")})


def sites(c, ended=False):
    """{service: [(panel, tunnel)]} of what runs on our servers; with `ended`, of what has ended too."""
    out = {}
    for r in c.execute("""SELECT s.id,s.place,sale.snapshot FROM sale JOIN service s ON s.id=sale.service_id
            WHERE s.archived=0 AND (s.ends=0 OR s.ends>? OR ?=1) AND sale.state='approved' AND sale.request_hash<>'extra'
            AND sale.requested IS NULL AND sale.snapshot LIKE '%"wui_tunnel"%'""", (now(), int(ended))):
        plan = json.loads(r["snapshot"])["plan"]
        out[r["id"]] = [(plan["wui_panel"], t) for t in ([r["place"]] if r["place"] else tunnels_of(plan))]
    return out


def count(c):
    out = {}
    for at in sites(c).values():
        for x in at:
            out[x] = out.get(x, 0) + 1
    return out


# ---- what is for sale

def limited(c):
    return any(not n["sells"] or n["who"] or n["cap"] for n in every(c).values())


def open_to(c, agent, panel, tunnels):
    """Those of these servers this buyer may have something new on."""
    if not limited(c):
        return list(tunnels)
    out, shut = [], "buyers" if agent else "agents"
    for t in tunnels:
        n = every(c).get((panel, t))
        if not n or n["sells"] and n["who"] != shut and (not n["cap"] or holds(c).get((panel, t), 0) < n["cap"]):
            out.append(t)
    return out


def shut(c, agent):
    """The plans that have no server left for this buyer."""
    if not limited(c):
        return set()
    return {r["plan"] for r in c.execute("SELECT plan,panel,tunnel,tunnels FROM wui_plan") if not open_to(c, agent, r["panel"], tunnels_of(r))}


# ---- what may be done with a service that is there already

def home(c, sid):
    """(panel, [servers]) of a service. A renewal leaves it where it was made."""
    r = c.execute("""SELECT s.place,sale.snapshot FROM service s JOIN sale ON sale.service_id=s.id
        WHERE s.id=? AND sale.requested IS NULL AND sale.state='approved' LIMIT 1""", (sid,)).fetchone()
    plan = json.loads(r["snapshot"])["plan"] if r else {}
    if "wui_tunnel" not in plan:
        return "", []
    return plan["wui_panel"], [r["place"]] if r["place"] else tunnels_of(plan)


def allows(c, what, sid):
    """Whether any server of this service lets it be renewed ("renews") or added to ("extends")."""
    if all(n[what] for n in every(c).values()):
        return True
    panel, tunnels = home(c, sid)
    known = [every(c).get((panel, t)) for t in tunnels]
    return not known or any(not n or n[what] for n in known)


# ---- what the panels tell us

def saw(c, panel, found):
    """Writes down the servers a panel has now. One that is gone stays only while a plan needs it."""
    known, bound = {t: n for (p, t), n in every(c).items() if p == panel}, set()
    for r in c.execute("SELECT tunnel,tunnels FROM wui_plan WHERE panel=?", (panel,)):
        bound |= set(tunnels_of(r))
    here = {t["id"]: str(t["name"])[:80] for t in found}
    for t, title in here.items():
        n = known.get(t)
        if not n:
            c.execute("INSERT INTO node(id,panel,tunnel,title) VALUES(?,?,?,?) ON CONFLICT DO NOTHING", (key(), panel, t, title))
        elif (n["title"], n["live"]) != (title, 1):
            c.execute("UPDATE node SET title=?,live=1 WHERE id=?", (title, n["id"]))
    for t in set(known) - set(here):
        if t in bound:
            c.execute("UPDATE node SET live=0 WHERE id=?", (known[t]["id"],))
        else:
            c.execute("DELETE FROM node WHERE id=?", (known[t]["id"],))


def busy(c, panel):
    """Why this panel cannot be let go of, or ""."""
    n = c.execute("SELECT count(*) FROM provider_service p JOIN service s ON s.id=p.service_id WHERE s.archived=0 AND p.provider=?", ("wui:" + panel,)).fetchone()[0]
    if n:
        return f"{n} سرویس مشتری روی این پنل است؛ تا وقتی هستند، حذف نمی‌شود."
    if c.execute("SELECT 1 FROM sale WHERE snapshot LIKE ? AND (state IN ('quoted','pending_review') OR state='approved' AND delivery<>'delivered')",
                 (f'%"wui_panel": "{panel}"%',)).fetchone():
        return "سفارشی از این پنل هنوز باز است؛ اول آن را تمام کنید."
    return ""


def forget(c, panel):
    why = busy(c, panel)
    check(not why, why)
    for table in ("wui_plan", "node"):
        c.execute(f"DELETE FROM {table} WHERE panel=?", (panel,))
    c.execute("DELETE FROM wui_panel WHERE id=?", (panel,))
