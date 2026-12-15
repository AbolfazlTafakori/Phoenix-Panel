"""W-UI operator API for customer provisioning. Network calls require an explicit panel."""
import json
from resellers import Resellers
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx
from fastapi import Request
from pydantic import Field, SecretStr

from database import conn
from shop import Input, actor, audit, check, cipher, key, resource, router


class Connection(Input):
    title: str = Field(min_length=1, max_length=100)
    url: str = Field(max_length=500)
    token: SecretStr


class Binding(Input):
    panel: str
    plan: str
    tunnels: list[int] = Field(min_length=1, max_length=50)


class WUI:
    def __init__(self, base, token, transport=None):
        self.base = base.rstrip("/") + "/api/"
        self.token = token
        self.transport = transport
        self.external = None

    def request(self, method, path, **kwargs):
        try:
            with httpx.Client(timeout=15, follow_redirects=False, trust_env=False,
                              transport=self.transport) as client:
                response = client.request(method, self.base + path, headers={
                    "Authorization": "Bearer " + self.token}, **kwargs)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            raise TimeoutError("مهلت پاسخ پنل تمام شد.") from None
        except (httpx.HTTPError, ValueError):
            raise ValueError("درخواست از پنل W-UI موفق نبود. آدرس و مجوز اپراتور را بررسی کنید.") from None

    def tunnels(self):
        rows = self.request("GET", "operator/servers")
        if not isinstance(rows, list):
            raise ValueError("پاسخ سرورهای اپراتور معتبر نیست.")
        return [{"id": int(r["id"]), "name": r["name"], "status": r["status"]} for r in rows]

    def result(self, order, customer):
        cid = int(customer["id"])
        link = self.request("GET", f"clients/{cid}/subscription")
        if not link.get("enabled") or urlsplit(link["link"]).scheme != "https":
            raise ValueError("لینک اشتراک HTTPS فعال نیست.")
        return dict(confirmed=True, order_id=order, external_id=str(cid), credential=link["link"])

    def provision(self, order, plan):
        from naming import account_name
        expiry = datetime.now(timezone.utc) + timedelta(days=plan["days"])
        name = account_name(plan.get("username_template"), order,
                            plan.get("buyer_name", ""), "pv-" + order)
        # quotaBytes 0 means unlimited volume on W-UI.
        quota = 0 if plan.get("unlimited_traffic") else plan["gb"] * 10**9
        customer = self.request("POST", "clients", json={
            "name": name, "note": "phoenix:" + order,
            "interfaceIds": plan.get("wui_tunnels") or [plan["wui_tunnel"]], "quotaBytes": quota,
            "expiresAt": expiry.isoformat(), "deviceLimit": plan.get("device_limit", 1)})
        return self.result(order, customer)

    def renew(self, order, external, plan):
        path = f"clients/{int(external)}"
        customer = self.request("GET", path)
        if plan["category"] == "panel":
            self.request("PATCH", path, json={"note": "phoenix:" + order, "status": "active",
                         "quotaBytes": int(customer["quotaBytes"]) + plan["gb"] * 10**9})
            return self.reconcile(order)
        end = datetime.fromisoformat(customer["expiresAt"].replace("Z", "+00:00"))
        expiry = max(datetime.now(timezone.utc), end) + timedelta(days=plan["days"])
        # status "active" revives a client W-UI auto-disabled on expiry or quota.
        body = {"note": "phoenix:" + order, "status": "active", "expiresAt": expiry.isoformat()}
        # Unlimited config keeps quota at 0; a volume config tops its quota up.
        if not plan.get("unlimited_traffic"):
            body["quotaBytes"] = int(customer["quotaBytes"]) + plan["gb"] * 10**9
        self.request("PATCH", path, json=body)
        return self.reconcile(order)

    def status(self, external):
        row = self.request("GET", f"clients/{int(external)}")
        end = row.get("expiresAt")
        ends = (int(datetime.fromisoformat(end.replace("Z", "+00:00")).timestamp())
                if end else 0)
        return {"used": int(row.get("usedBytes", 0)),
                "capacity": int(row.get("quotaBytes", 0)),
                "ends": ends, "state": row.get("status", "active")}

    def suspend(self, external):
        self.request("PATCH", f"clients/{int(external)}", json={"status": "disabled"})

    def resume(self, external):
        self.request("PATCH", f"clients/{int(external)}", json={"status": "active"})

    def adjust(self, external, add_bytes=0, add_days=0, paused=None):
        """Owner tweak of one config client. Deltas; unlimited quota (0) and a
        clientless expiry are left alone. Returns the new status()."""
        path = f"clients/{int(external)}"
        row = self.request("GET", path)
        body = {}
        if paused is not None:
            body["status"] = "disabled" if paused else "active"
        if add_bytes:
            current = int(row.get("quotaBytes", 0))
            if current > 0:  # keep unlimited (0) unlimited
                body["quotaBytes"] = max(0, current + add_bytes)
        if add_days and row.get("expiresAt"):  # only shift a finite expiry
            end = datetime.fromisoformat(row["expiresAt"].replace("Z", "+00:00"))
            body["expiresAt"] = (end + timedelta(days=add_days)).isoformat()
        if body:
            self.request("PATCH", path, json=body)
        return self.status(external)

    def reconcile(self, order):
        if self.external:
            rows = [self.request("GET", f"clients/{int(self.external)}")]
        else:
            rows = self.request("GET", "clients", params={"search": "phoenix:" + order})["items"]
        # note "phoenix:<order>" is our unique marker; the client name is the
        # operator's template and is not relied on for matching.
        matches = [r for r in rows if r.get("note") == "phoenix:" + order]
        return self.result(order, matches[0]) if len(matches) == 1 else {}


def client_for(c, id):
    row = c.execute("SELECT * FROM wui_panel WHERE id=?", (id,)).fetchone()
    check(row, "پنل پیدا نشد.", 404)
    raw = cipher().decrypt(row["token"].encode()).decode()
    auth = json.loads(raw) if raw.startswith("{") else {"token": raw}
    client = WUI(row["base_url"], auth["token"])
    client.admin = auth.get("admin")
    return client


class AdminLogin(Input):
    username: str = Field(min_length=1, max_length=100)
    password: SecretStr


@router.post("/admin/panels/{id}/reseller-access")
def reseller_access(id: str, d: AdminLogin, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        client = client_for(c, id)
    auth = dict(username=d.username, password=d.password.get_secret_value())
    try:
        Resellers(client.base.removesuffix("/api/"), auth, {}, transport=client.transport).validate()
    except (httpx.HTTPError, ValueError, KeyError):
        check(False, "ورود ادمین یا دسترسی به بخش نمایندگان تأیید نشد.", 422)
    with conn(True) as c:
        actor(c, request, True, True)
        blob = cipher().encrypt(json.dumps(dict(token=client.token, admin=auth)).encode()).decode()
        c.execute("UPDATE wui_panel SET token=? WHERE id=?", (blob, id))
        audit(c, uid, "wui-reseller-access", id)
    return {"ok": True}


def discover(client):
    try:
        return client.tunnels()
    except (ValueError, KeyError, TypeError, TimeoutError):
        check(False, "فهرست سرورهای اپراتور قابل دریافت نیست. آدرس پنل ادمین، توکن و اجازهٔ Customers را بررسی کنید.", 422)


@router.get("/admin/panels")
def panels(request: Request):
    with conn() as c:
        actor(c, request, True)
        return {"panels": list(c.execute("SELECT id,title FROM wui_panel ORDER BY title,id")),
                "bindings": list(c.execute("SELECT * FROM wui_plan ORDER BY plan"))}


@router.post("/admin/panels")
def add_panel(d: Connection, request: Request):
    with conn() as c:
        actor(c, request, True)
    url = urlsplit(d.url.strip())
    check(url.scheme == "https" and url.hostname and not url.username and not url.password
          and not url.query and not url.fragment, "آدرس کامل HTTPS پنل ادمین را وارد کنید.")
    token = d.token.get_secret_value().strip()
    check(token.startswith("wuo_"), "توکن اپراتور W-UI با پیشوند wuo_ لازم است.")
    base = url.geturl().rstrip("/")
    tunnels = discover(WUI(base, token))
    with conn(True) as c:
        uid = actor(c, request, True, True)
        id = key()
        c.execute("INSERT INTO wui_panel VALUES(?,?,?,?)",
                  (id, d.title, base, cipher().encrypt(token.encode()).decode()))
        audit(c, uid, "wui-connect", id)
        return {"id": id, "tunnels": tunnels}


@router.get("/admin/panels/{id}/servers")
def servers(id: str, request: Request):
    with conn() as c:
        actor(c, request, True)
        client = client_for(c, id)
    return discover(client)


@router.post("/admin/panel-binding")
def bind_plan(d: Binding, request: Request):
    with conn() as c:
        actor(c, request, True)
        client = client_for(c, d.panel)
    tunnels = sorted(set(d.tunnels))
    available = {r["id"] for r in discover(client)}
    check(all(t > 0 and t in available for t in tunnels),
          "همهٔ سرورهای انتخابی باید در دسترسی اپراتور باشند.")
    with conn(True) as c:
        uid = actor(c, request, True, True)
        plan = resource(c, "plan", d.plan)
        if plan["category"] == "panel":
            check(client.admin, "ابتدا دسترسی نمایندگان را تنظیم کنید.")
            try:
                reseller = Resellers(client.base.removesuffix("/api/"), client.admin, plan,
                                     transport=client.transport)
                for t in tunnels:
                    reseller.validate(plan.get("user_limit", 0), t)
            except (ValueError, httpx.HTTPError):
                check(False, "دسترسی نمایندگان، سرورهای انتخابی یا سقف کاربر ادمین سازگار نیست.")
        c.execute("""INSERT INTO wui_plan VALUES(?,?,?,?) ON CONFLICT(plan) DO UPDATE SET
                  panel=excluded.panel,tunnel=excluded.tunnel,tunnels=excluded.tunnels""",
                  (d.plan, d.panel, tunnels[0], json.dumps(tunnels)))
        audit(c, uid, "wui-bind", d.plan)
    return {"ok": True}


class Unbind(Input):
    panel: str
    plan: str


@router.post("/admin/panel-unbind")
def unbind_plan(d: Unbind, request: Request):
    with conn(True) as c:
        uid = actor(c, request, True, True)
        c.execute("DELETE FROM wui_plan WHERE plan=? AND panel=?", (d.plan, d.panel))
        audit(c, uid, "wui-unbind", d.plan)
    return {"ok": True}


class BulkBinding(Input):
    panel: str
    bindings: dict[str, list[int]]


@router.post("/admin/panel-bindings")
def bind_plans(d: BulkBinding, request: Request):
    with conn() as c:
        actor(c, request, True)
        client = client_for(c, d.panel)
    available = {r["id"] for r in discover(client)}
    desired = {}
    for plan_id, tunnels in d.bindings.items():
        ts = sorted({int(t) for t in tunnels})
        check(all(t > 0 and t in available for t in ts),
              "همهٔ سرورهای انتخابی باید در دسترسی اپراتور باشند.")
        desired[plan_id] = ts
    with conn(True) as c:
        uid = actor(c, request, True, True)
        requirements = []
        for plan_id, ts in desired.items():
            if ts and resource(c, "plan", plan_id)["category"] == "panel":
                requirements.append((resource(c, "plan", plan_id).get("user_limit", 0), ts))
        if requirements:
            check(client.admin, "ابتدا دسترسی نمایندگان را تنظیم کنید.")
            try:
                Resellers.validate_all(client.base.removesuffix("/api/"), client.admin,
                                       client.transport, requirements)
            except (ValueError, httpx.HTTPError):
                check(False, "دسترسی نمایندگان، سرورهای انتخابی یا سقف کاربر ادمین سازگار نیست.")
        for plan_id, ts in desired.items():
            if ts:
                c.execute("""INSERT INTO wui_plan VALUES(?,?,?,?) ON CONFLICT(plan) DO UPDATE SET
                          panel=excluded.panel,tunnel=excluded.tunnel,tunnels=excluded.tunnels""",
                          (plan_id, d.panel, ts[0], json.dumps(ts)))
            else:
                c.execute("DELETE FROM wui_plan WHERE plan=? AND panel=?", (plan_id, d.panel))
        audit(c, uid, "wui-bind-bulk", d.panel)
    return {"ok": True}
