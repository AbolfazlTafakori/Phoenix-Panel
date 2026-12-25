"""W-UI operator API for customer provisioning. Network calls require an explicit panel."""
import json
from resellers import AccessError, Resellers, user_ceiling
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import Query, Request
from pydantic import Field, SecretStr

from database import conn
from shop import Input, actor, audit, check, cipher, key, lock, notify, resource, router, section


class Connection(Input):
    title: str = Field(min_length=1, max_length=100)
    url: str = Field(max_length=500)
    token: SecretStr


class Binding(Input):
    panel: str
    plan: str
    tunnels: list[int] = Field(min_length=1, max_length=50)


class PanelError(ValueError):
    """A request W-UI did not answer, with its status when it gave one."""
    status = None


class LinkError(ValueError):
    """W-UI has the customer but no link that can be handed out."""


def epoch(value):
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()) if value else 0


class WUI:
    def __init__(self, base, token, transport=None):
        self.base = base.rstrip("/") + "/api/"
        self.token = token
        self.transport = transport
        self.external = None
        self.timeout = 15

    def request(self, method, path, **kwargs):
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False, trust_env=False,
                              transport=self.transport) as client:
                response = client.request(method, self.base + path, headers={
                    "Authorization": "Bearer " + self.token}, **kwargs)
                response.raise_for_status()
                return response.json() if response.content else {}
        except httpx.TimeoutException:
            raise TimeoutError("مهلت پاسخ پنل تمام شد.") from None
        except (httpx.HTTPError, ValueError) as error:
            failed = PanelError("درخواست از پنل W-UI موفق نبود. آدرس و مجوز اپراتور را بررسی کنید.")
            if isinstance(error, httpx.HTTPStatusError):
                failed.status = error.response.status_code
            raise failed from None

    def tunnels(self):
        rows = self.request("GET", "operator/servers")
        if not isinstance(rows, list):
            raise ValueError("پاسخ سرورهای اپراتور معتبر نیست.")
        return [{"id": int(r["id"]), "name": r["name"], "status": r["status"]} for r in rows]

    def subscription(self, cid):
        answer = self.request("GET", f"clients/{int(cid)}/subscription")
        if not answer.get("enabled"):
            raise LinkError("سرویس اشتراک (Subscription) در W-UI خاموش است.")
        link = urlsplit(answer["link"])
        # Served on the panel's own port, W-UI writes the link as http even when
        # that port speaks TLS, which is how we have just reached it.
        if link.scheme == "http" and link.netloc == urlsplit(self.base).netloc:
            link = link._replace(scheme="https")
        if link.scheme != "https":
            raise LinkError("لینک اشتراک در W-UI با HTTPS نیست. در تنظیمات اشتراک، آدرس را با https ثبت کنید.")
        return link.geturl()

    def result(self, order, customer):
        cid = int(customer["id"])
        return dict(confirmed=True, order_id=order, external_id=str(cid), credential=self.subscription(cid))

    def provision(self, order, plan):
        from naming import account_name
        expiry = datetime.now(timezone.utc) + timedelta(days=plan["days"])
        name = account_name(plan.get("username_template"), order,
                            plan.get("buyer_name", ""), "pv-" + order, plan.get("prefix", ""), plan.get("suffix", ""))
        # quotaBytes 0 means unlimited volume on W-UI.
        quota = 0 if plan.get("unlimited_traffic") else plan["gb"] * 10**9
        customer = self.request("POST", "clients", json={
            "name": name, "note": "phoenix:" + order,
            "interfaceIds": plan.get("wui_tunnels") or [plan["wui_tunnel"]], "quotaBytes": quota,
            **({"startOnFirstUse": True, "durationDays": plan["days"]} if plan.get("on_first") else {"expiresAt": expiry.isoformat()}),
            "deviceLimit": plan.get("device_limit", 1)})
        return self.result(order, customer)

    def renew(self, order, external, plan):
        path = f"clients/{int(external)}"
        customer = self.request("GET", path)
        if plan["category"] == "panel":
            self.request("PATCH", path, json={"note": "phoenix:" + order, "status": "active",
                         "quotaBytes": int(customer["quotaBytes"]) + plan["gb"] * 10**9})
            return self.reconcile(order)
        # status "active" revives a client W-UI auto-disabled on expiry or quota.
        body, fresh = {"note": "phoenix:" + order, "status": "active"}, plan.get("fresh")
        if customer.get("expiresAt"):
            end = datetime.fromisoformat(customer["expiresAt"].replace("Z", "+00:00"))
            body["expiresAt"] = ((datetime.now(timezone.utc) if fresh else max(datetime.now(timezone.utc), end))
                                 + timedelta(days=plan["days"])).isoformat()
        elif customer.get("startOnFirstUse"):
            # A term waiting for the first connection grows; one without an end stays so.
            body.update(startOnFirstUse=True,
                        durationDays=int(customer.get("durationDays", 0)) * (not fresh) + plan["days"])
        # Unlimited config keeps quota at 0; a volume config tops its quota up.
        if not plan.get("unlimited_traffic"):
            body["quotaBytes"] = int(customer.get("usedBytes", 0) if fresh else customer["quotaBytes"]) + plan["gb"] * 10**9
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

    def rotate(self, external):
        """New keys for every file of this client and a new link; the old ones stop at once."""
        self.request("POST", f"clients/{int(external)}/rotate-keys", json={"subToken": True})
        return self.subscription(external)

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
        if len(matches) > 1:
            raise ValueError("چند کاربر برای یک سفارش روی پنل هست.")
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
    except AccessError as error:
        check(False, str(error), 422)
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


def inspect(client, bound):
    """What the saved access can do on W-UI, one line per ability. Reads only."""
    out = []

    def say(ok, text):
        out.append({"ok": ok, "text": text})

    try:
        servers = {row["id"] for row in client.tunnels()}
        page = client.request("GET", "clients", params={"perPage": 1})
        total = page["total"]
        say(bool(servers), f"ساخت یوزر: مجاز است؛ {len(servers)} سرور و {total} یوزر در دسترس این ادمین است."
            if servers else "ساخت یوزر: هیچ سروری در W-UI به این ادمین داده نشده است.")
        if page["items"]:
            try:
                client.subscription(page["items"][0]["id"])
                say(True, "لینک سابسکریپشن: فعال و HTTPS است.")
            except LinkError as error:
                say(False, "لینک سابسکریپشن: " + str(error) + " تا درست نشود، یوزر ساخته می‌شود ولی تحویل نمی‌شود.")
        else:
            say(None, "لینک سابسکریپشن: این ادمین هنوز یوزری ندارد؛ پس از ساخت اولین یوزر دوباره بررسی کنید.")
        missing = bound - servers
        if missing:
            say(False, f"{len(missing)} سرور متصل به پلن‌ها دیگر در دسترس این ادمین نیست. اتصال پلن‌ها را به‌روز کنید.")
    except (PanelError, TimeoutError, KeyError, TypeError) as error:
        say(False, "ساخت یوزر: " + {
            401: "توکن پذیرفته نشد؛ منقضی یا لغو شده است. یک توکن تازه بسازید.",
            403: "بخش «مشتریان» برای این ادمین در W-UI باز نیست.",
        }.get(getattr(error, "status", None), "پنل W-UI پاسخ درستی نداد."))
    if not client.admin:
        say(False, "ساخت پنل ریسلر: ورود ادمین ثبت نشده است. از «دسترسی نمایندگان» نام کاربری و رمز همان ادمین را وارد کنید.")
        return out
    try:
        with Resellers(client.base.removesuffix("/api/"), client.admin, {},
                       transport=client.transport).session() as (http, admin):
            rows = Resellers.allowed(http)
            say(True, f"ساخت پنل ریسلر: مجاز است؛ {len(rows)} ریسلر زیر این ادمین است.")
            free = user_ceiling(admin)
            if free is not None:
                say(free > 0 or None, f"این ادمین سقف کاربر دارد و {free} کاربر آزاد مانده است؛ پنل با کاربر نامحدود نمی‌تواند بسازد.")
            if admin.get("quotaBytes"):
                left = max(0, int(admin["quotaBytes"]) - int(admin.get("usedBytes", 0))) // 1024**3
                say(left > 0 or None, f"این ادمین سقف حجم دارد و {left} گیگابایت آزاد مانده است.")
            if admin.get("saleMaxDays"):
                say(None, f"این ادمین در هر فروش حداکثر {admin['saleMaxDays']} روز می‌تواند بدهد؛ پلن طولانی‌تر ساخته نمی‌شود.")
            tokens = http.get("operator/tokens")
            if tokens.status_code == 200:
                mine = [t for t in tokens.json()["items"] if t.get("prefix") == client.token[:12]
                        and t.get("adminId") == admin.get("id")]
                if not mine:
                    say(None, "توکن ثبت‌شده مال این ادمین نیست؛ یوزرها و ریسلرها زیر دو حساب جدا ساخته می‌شوند.")
                elif mine[0].get("expiresAt"):
                    days = (epoch(mine[0]["expiresAt"]) - int(datetime.now(timezone.utc).timestamp())) // 86400
                    say(None if days < 14 else True, f"توکن {max(0, days)} روز دیگر منقضی می‌شود. برای توکن بدون انقضا، مدت آن را در W-UI صفر بگذارید.")
    except AccessError as error:
        say(False, "ساخت پنل ریسلر: " + str(error))
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        say(False, "ساخت پنل ریسلر: پنل W-UI پاسخ درستی نداد.")
    return out


@router.get("/admin/panels/{id}/access")
def access(id: str, request: Request):
    with conn() as c:
        actor(c, request, True)
        client = client_for(c, id)
        bound = {t for r in c.execute("SELECT tunnel,tunnels FROM wui_plan WHERE panel=?", (id,))
                 for t in (json.loads(r["tunnels"]) if r["tunnels"] else [r["tunnel"]])}
    return {"checks": inspect(client, bound)}


# Services and reseller panels that existed on W-UI before this site.


def client_account(row):
    return dict(external=str(int(row["id"])), title=row["name"], note=row.get("note", ""),
                used=int(row.get("usedBytes", 0)), capacity=int(row.get("quotaBytes", 0)),
                ends=epoch(row.get("expiresAt")), unit=10**9,
                paused=row.get("status") == "disabled")


def reseller_account(row):
    # A seat-metered reseller has a user ceiling and no traffic quota.
    counted = not row.get("quotaBytes") and bool(row.get("clientLimit"))
    return dict(external="reseller:" + str(int(row["id"])), title=row["username"], note=row.get("note", ""),
                used=0 if counted else int(row.get("usedBytes", 0)),
                capacity=int(row["clientLimit"]) if counted else int(row.get("quotaBytes", 0)),
                ends=epoch(row.get("expiresAt")), unit=1 if counted else 1024**3,
                paused=not row.get("enabled", True))


def reseller_client(client, external=None):
    check(client.admin, "ابتدا از «دسترسی نمایندگان» ورود ادمین W-UI را ثبت کنید.")
    return Resellers(client.base.removesuffix("/api/"), client.admin, {}, external, client.transport)


@router.get("/admin/panels/{id}/accounts")
def accounts(id: str, request: Request, kind: Literal["config", "panel"] = "config",
             q: str = Query("", max_length=100)):
    with conn() as c:
        actor(c, request, True)
        client = client_for(c, id)
    try:
        if kind == "panel":
            found = [reseller_account(r) for r in reseller_client(client).accounts()]
            word = q.strip().lower()
            found = [r for r in found if word in (r["title"] + " " + r["note"]).lower()]
            total = len(found)
        else:
            page = client.request("GET", "clients", params={"search": q.strip(), "perPage": 50})
            found, total = [client_account(r) for r in page["items"]], page["total"]
    except AccessError as error:
        check(False, str(error), 422)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
        check(False, "فهرست حساب‌ها از W-UI دریافت نشد. «بررسی دسترسی» را در پنل‌های تأمین‌کننده بزنید.", 422)
    with conn() as c:
        for r in found[:50]:
            r["owner"] = (c.execute(
                """SELECT m.fullName FROM provider_service p JOIN service s ON s.id=p.service_id
                JOIN member m ON m.id=s.uid WHERE p.provider=? AND p.external_id=? AND s.archived=0""",
                ("wui:" + id, r["external"])).fetchone() or [None])[0]
    return {"rows": found[:50], "total": total}


class Link(Input):
    uid: str
    accounts: list[str] = Field(min_length=1, max_length=50)
    type: str = Field(default="", max_length=60)
    password: SecretStr = SecretStr("")
    reset: bool = False


@router.post("/admin/panels/{id}/link")
def link(id: str, d: Link, request: Request):
    """Put accounts that already exist on W-UI into a member's own account."""
    wanted = list(dict.fromkeys(d.accounts))
    panels = [x for x in wanted if x.startswith("reseller:")]
    check(all(x.removeprefix("reseller:").isdigit() for x in wanted))
    # A reseller's password belongs to that one panel.
    check(not panels or len(wanted) == 1, "پنل‌های ریسلر را یکی‌یکی منتقل کنید.")
    password = d.password.get_secret_value()
    check("\n" not in password and len(password) <= 200)
    check(not d.reset or (panels and len(password) >= 8), "رمز تازه باید حداقل 8 نویسه باشد.")
    provider = "wui:" + id

    def free(c):
        check(c.execute("SELECT 1 FROM member WHERE id=? AND status='approved' AND role='user'" + lock,
                        (d.uid,)).fetchone(), "کاربر تأییدشده یافت نشد.")
        for x in wanted:
            old = c.execute("""SELECT s.archived,s.title FROM provider_service p JOIN service s ON s.id=p.service_id
                            WHERE p.provider=? AND p.external_id=?""", (provider, x)).fetchone()
            check(not old or old["archived"], "«" + (old["title"] if old else "") + "» قبلاً به یک کاربر وصل شده است.")

    with conn(True) as c:
        actor(c, request, True, True)
        free(c)
        section(c, d.type, "panel" if panels else "config")
        client = client_for(c, id)
    ready = []
    try:
        for x in wanted:
            if panels:
                remote = reseller_client(client, x)
                row = reseller_account(remote.account_row())
                if d.reset:
                    remote.set_password(password)
                row["credential"] = "\n".join(filter(None, [client.base.removesuffix("api/") + "login",
                                                             row["title"], password]))
            else:
                raw = client.request("GET", "clients/" + x)
                row = dict(client_account(raw), credential=client.result("", raw)["credential"])
            ready.append(row)
    except (AccessError, LinkError) as error:
        check(False, str(error), 422)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
        check(False, "اطلاعات این حساب از W-UI دریافت نشد؛ چیزی منتقل نشد. «بررسی دسترسی» را در پنل‌های تأمین‌کننده بزنید.", 422)
    with conn(True) as c:
        admin = actor(c, request, True, True)
        free(c)
        for row in ready:
            sid = key()
            c.execute("DELETE FROM provider_service WHERE provider=? AND external_id=?", (provider, row["external"]))
            c.execute("""INSERT INTO service(id,uid,kind,title,credential,ends,capacity,used,paused,bytes_per_gb,type)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                      (sid, d.uid, "panel" if panels else "config", row["title"],
                       cipher().encrypt(row["credential"].encode()).decode(), row["ends"], row["capacity"],
                       row["used"], int(row["paused"]), row["unit"], d.type))
            c.execute("INSERT INTO provider_service VALUES(?,?,?)", (sid, provider, row["external"]))
            audit(c, admin, "link", sid)
        notify(c, d.uid, ("🎉 پنل به حساب شما اضافه شد\n\n🖥 پنل: " if panels else "🎉 سرویس به حساب شما اضافه شد\n\n📦 سرویس: ") + ready[0]["title"]
               if len(ready) == 1 else f"🎉 {len(ready)} سرویس به حساب شما اضافه شد\n\nاز «سرویس‌های من» آن‌ها را ببینید.")
    return {"linked": len(ready)}


@router.post("/admin/services/{id}/join")
def join(id: str, request: Request):
    """Tie a panel the owner typed in to its reseller on W-UI, found by the address and the
    username it was given with, so usage, volume and end are W-UI's own from then on."""
    def at(url):
        x = urlsplit(url)
        return x.netloc.lower(), x.path.strip("/").removesuffix("api").removesuffix("login").strip("/")

    def mine(c):
        s = c.execute("SELECT * FROM service WHERE id=? AND kind='panel' AND archived=0" + lock, (id,)).fetchone()
        check(s, "سرویس یافت نشد.", 404)
        check(not c.execute("SELECT 1 FROM provider_service WHERE service_id=?", (id,)).fetchone(),
              "این پنل از قبل به W-UI وصل است.")
        return s

    with conn(True) as c:
        actor(c, request, True, True)
        given = [x.strip() for x in cipher().decrypt(mine(c)["credential"].encode()).decode().split("\n") if x.strip()]
        check(len(given) > 1, "آدرس و نام کاربری این پنل ثبت نشده است.")
        panels = {r["id"]: client_for(c, r["id"]) for r in c.execute("SELECT id FROM wui_panel")}
    panel, client = next(((k, x) for k, x in panels.items() if at(x.base) == at(given[0])), (None, None))
    check(client, "آدرس این پنل با هیچ‌کدام از پنل‌های W-UI وصل به سایت یکی نیست.")
    try:
        row = next((r for r in reseller_client(client).accounts() if r["username"].lower() == given[1].lower()), None)
    except AccessError as error:
        check(False, str(error), 422)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
        check(False, "W-UI پاسخ نداد؛ کمی بعد دوباره بزنید.", 422)
    check(row, f"این ریسلر در W-UI زیر ادمین «{client.admin['username']}» نیست و سایت مصرفش را نمی‌بیند. "
               "با حساب مالک وارد W-UI شوید، ریسلر را به همین ادمین انتقال دهید و دوباره بزنید.", 422)
    row, provider = reseller_account(row), "wui:" + panel
    with conn(True) as c:
        admin = actor(c, request, True, True)
        mine(c)
        old = c.execute("""SELECT s.archived FROM provider_service p JOIN service s ON s.id=p.service_id
                        WHERE p.provider=? AND p.external_id=?""", (provider, row["external"])).fetchone()
        check(not old or old["archived"], "این ریسلر قبلاً به سرویس دیگری وصل شده است.")
        c.execute("DELETE FROM provider_service WHERE provider=? AND external_id=?", (provider, row["external"]))
        c.execute("INSERT INTO provider_service VALUES(?,?,?)", (id, provider, row["external"]))
        c.execute("UPDATE service SET ends=?,capacity=?,used=?,paused=?,bytes_per_gb=? WHERE id=?",
                  (row["ends"], row["capacity"], row["used"], int(row["paused"]), row["unit"], id))
        audit(c, admin, "link", id)
    return {"ok": True}
