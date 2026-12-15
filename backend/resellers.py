"""W-UI reseller accounts use an admin login on the operator panel."""
import hashlib
import hmac
import os
import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import httpx


class Resellers:
    def __init__(self, base, credentials, plan, external=None, transport=None):
        self.base = base.rstrip("/") + "/"
        self.credentials = credentials
        self.plan = plan
        self.external = external
        self.transport = transport

    @contextmanager
    def session(self):
        with httpx.Client(base_url=self.base + "api/", timeout=15, trust_env=False,
                          follow_redirects=False, transport=self.transport) as client:
            response = client.post("auth/login", json=self.credentials)
            response.raise_for_status()
            login = response.json()
            admin = login.get("admin") or {}
            if not (admin.get("role") == "admin" and admin.get("managesResellers")
                    and login.get("token")):
                raise ValueError("ورود ادمین W-UI با دسترسی نمایندگان لازم است.")
            client.headers["Authorization"] = "Bearer " + login["token"]
            yield client, admin

    def validate(self, limit=None, tunnel=None):
        with self.session() as (client, admin):
            client.get("admins").raise_for_status()
            if tunnel is not None:
                rows = client.get("operator/servers").raise_for_status().json()
                if not any(row["id"] == tunnel for row in rows):
                    raise ValueError("این سرور در دسترسی ادمین نمایندگان نیست.")
            if limit == 0 and admin.get("users"):
                raise ValueError("ادمین بالادست برای تعداد کاربر سقف دارد.")

    @classmethod
    def validate_all(cls, base, credentials, transport, requirements):
        """Validate many (user_limit, tunnels) pairs in a single admin session."""
        with cls(base, credentials, {}, transport=transport).session() as (client, admin):
            client.get("admins").raise_for_status()
            valid = {row["id"] for row in client.get("operator/servers").raise_for_status().json()}
            ceiling = bool(admin.get("users"))
            for limit, tunnels in requirements:
                if not set(tunnels) <= valid:
                    raise ValueError("این سرور در دسترسی ادمین نمایندگان نیست.")
                if limit == 0 and ceiling:
                    raise ValueError("ادمین بالادست برای تعداد کاربر سقف دارد.")

    def account(self, order):
        from naming import account_name
        # The order suffix separates multiple purchases by the same member.
        prefix = re.sub("[^a-z0-9]", "", self.plan.get("buyer_name", "").lower())[:12] or "member"
        fallback = f"pv-{prefix}-{order[:12]}"
        return account_name(self.plan.get("username_template"), order,
                            self.plan.get("buyer_name", ""), fallback)

    def password(self, order):
        return hmac.new(os.environ["PV_KEY"].encode(), ("wui-password/" + order).encode(),
                        hashlib.sha256).hexdigest()[:32]

    def result(self, row, order):
        if row.get("role") != "reseller" or row.get("note") != "phoenix:" + order:
            return {}
        remote = "reseller:" + str(int(row["id"]))
        if self.external and remote != self.external:
            return {}
        credential = ""
        if not self.external:
            name = self.account(order)
            if row.get("username") != name or row.get("groupName") != "reseller:" + name:
                return {}
            credential = self.base + "login\n" + name + "\n" + self.password(order)
        end = row.get("expiresAt")
        # "users" (consumable) and "time" (monthly seats) meter by client count;
        # "traffic" meters by bytes.
        counted = self.plan.get("reseller_meter") in ("users", "time")
        return dict(confirmed=True, order_id=order, external_id=remote, credential=credential,
                    capacity=int(row["clientLimit"]) if counted else int(row["quotaBytes"]),
                    used=0 if counted else int(row["usedBytes"]),
                    ends=int(datetime.fromisoformat(end.replace("Z", "+00:00")).timestamp()) if end else 0)

    def provision(self, order, plan):
        name = self.account(order)
        days = plan["days"]
        expiry = datetime.now(timezone.utc) + timedelta(days=days) if days else None
        traffic = plan.get("reseller_meter", "traffic") == "traffic"
        payload = dict(role="reseller", username=name, password=self.password(order),
                       groupName="reseller:" + name, note="phoenix:" + order, enabled=True,
                       quotaBytes=plan["gb"] * 1024**3 if traffic else 0,
                       clientLimit=plan.get("user_limit", 0),
                       userMode=plan.get("user_mode", "open"),
                       saleMaxDays=plan.get("sale_max_days", 0),
                       interfaceIds=plan.get("wui_tunnels") or [plan["wui_tunnel"]],
                       expiresAt=expiry.isoformat() if expiry else None)
        with self.session() as (client, admin):
            if payload["clientLimit"] == 0 and admin.get("users"):
                raise ValueError("ادمین بالادست برای تعداد کاربر سقف دارد.")
            response = client.post("admins", json=payload)
            response.raise_for_status()
            row = response.json()
            if (int(row.get("clientLimit", -1)) != payload["clientLimit"]
                    or int(row.get("quotaBytes", -1)) != payload["quotaBytes"]
                    or set(row.get("interfaceIds") or []) != set(payload["interfaceIds"])
                    or bool(row.get("expiresAt")) != bool(expiry)):
                raise ValueError("سقف‌های نماینده تطبیق ندارند.")
            return self.result(row, order)

    def path(self):
        prefix, _, value = (self.external or "").partition(":")
        if prefix != "reseller" or not value.isdigit():
            raise ValueError("شناسه نماینده معتبر نیست.")
        return "admins/" + value

    def renew(self, order, external, plan):
        self.external = external
        meter = plan.get("reseller_meter", "traffic")
        with self.session() as (client, _):
            path = self.path()
            row = client.get(path).raise_for_status().json()
            if row.get("role") != "reseller":
                raise ValueError("نماینده معتبر لازم است.")
            if meter == "traffic" and not row.get("quotaBytes"):
                raise ValueError("نماینده با سهمیه حجمی لازم است.")
            if row.get("note") == "phoenix:" + order:
                return self.result(row, order)
            if meter == "time":
                # A time-metered (monthly seats) renewal extends the term and
                # reactivates a reseller the panel disabled when it lapsed.
                end = row.get("expiresAt")
                base = max(datetime.now(timezone.utc),
                           datetime.fromisoformat(end.replace("Z", "+00:00"))) if end \
                    else datetime.now(timezone.utc)
                expiry = (base + timedelta(days=plan["days"])).isoformat()
                row = client.patch(path, json={"expiresAt": expiry, "enabled": True,
                                   "note": "phoenix:" + order}).raise_for_status().json()
                if not row.get("expiresAt"):
                    raise ValueError("تمدید زمان تأیید نشد.")
            else:
                if meter == "users":
                    # A consumable user renewal raises the client ceiling.
                    target = int(row.get("clientLimit", 0)) + plan.get("user_limit", 0)
                    field = "clientLimit"
                else:
                    # A traffic renewal tops up the traffic quota.
                    target = int(row["quotaBytes"]) + plan["gb"] * 1024**3
                    field = "quotaBytes"
                row = client.patch(path, json={field: target, "note": "phoenix:" + order}
                                   ).raise_for_status().json()
                if int(row.get(field, -1)) != target:
                    raise ValueError("سقف جدید تأیید نشد.")
            return self.result(row, order)

    def adjust(self, external, counted, add_bytes=0, add_users=0, add_days=0, paused=None):
        """Owner tweak of one reseller. Deltas; unlimited quota (0) is left
        alone. Returns {capacity, used, ends} for the local service, where a
        counted (users/time) panel reports its client ceiling as capacity."""
        self.external = external
        with self.session() as (client, _):
            path = self.path()
            row = client.get(path).raise_for_status().json()
            body = {}
            if paused is not None:
                body["enabled"] = not paused
            if add_bytes and int(row.get("quotaBytes", 0)) > 0:
                body["quotaBytes"] = max(0, int(row["quotaBytes"]) + add_bytes)
            if add_users:
                body["clientLimit"] = max(0, int(row.get("clientLimit", 0)) + add_users)
            if add_days and row.get("expiresAt"):
                end = datetime.fromisoformat(row["expiresAt"].replace("Z", "+00:00"))
                body["expiresAt"] = (end + timedelta(days=add_days)).isoformat()
            if body:
                row = client.patch(path, json=body).raise_for_status().json()
            end = row.get("expiresAt")
            return dict(
                capacity=int(row["clientLimit"]) if counted else int(row["quotaBytes"]),
                used=0 if counted else int(row["usedBytes"]),
                ends=int(datetime.fromisoformat(end.replace("Z", "+00:00")).timestamp()) if end else 0,
            )

    def reconcile(self, order):
        with self.session() as (client, _):
            if self.external:
                row = client.get(self.path()).raise_for_status().json()
                return self.result(row, order)
            rows = client.get("admins").raise_for_status().json()["items"]
            found = [r for r in rows if r.get("username") == self.account(order)]
            return self.result(found[0], order) if len(found) == 1 else {}
