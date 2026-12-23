import json
from cryptography.fernet import InvalidToken
from fastapi import Request
from pydantic import Field
from database import conn
from shop import Input, actor, bought, check, cipher, now, renewal_block, resource, service, settings, router


class Selection(Input):
    token: str = Field(min_length=30, max_length=1500)


def linked_account(c, uid):
    return c.execute(
        "SELECT id,peer,bot,linkedAt FROM member WHERE id=? AND role='user' AND status='approved' AND peer IS NOT NULL",
        (uid,),
    ).fetchone()


def choose(c, uid, plan_id, sid):
    check(settings(c).get("sales", True), "فروش موقتاً متوقف است.")
    plan = resource(c, "plan", plan_id)
    if sid:
        s = service(c, uid, sid)
        check(
            s["kind"] == plan["category"] and not s["paused"] and not s["archived"],
            "پلن و سرویس سازگار نیستند.",
        )
        sells = c.execute("SELECT panel FROM wui_plan WHERE plan=?", (plan_id,)).fetchone()
        mapping = c.execute(
            "SELECT provider,external_id FROM provider_service WHERE service_id=?", (sid,)
        ).fetchone()
        blocked = renewal_block(s, bought(c, sid), mapping, sells["panel"] if sells else None, plan)
        check(not blocked, blocked)
    return {"plan": plan_id, "service": sid}


def handoff(c, uid, plan_id, sid):
    selection = choose(c, uid, plan_id, sid)
    payload = json.dumps({"selection": selection, "link": linked_account(c, uid)})
    return cipher().encrypt_at_time(payload.encode(), now()).decode()


@router.post("/bot-selection")
def resolve(d: Selection, request: Request):
    try:
        raw = cipher().decrypt_at_time(d.token.encode(), ttl=86400, current_time=now())
        payload = json.loads(raw)
    except (InvalidToken, ValueError):
        check(False, "مهلت انتخاب پایان یافته است.")
    with conn() as c:
        uid = actor(c, request)
        link = linked_account(c, uid)
        check(
            link and link == payload["link"],
            "این انتخاب برای حساب شما در دسترس نیست.",
            403,
        )
        from bots import sales

        check(link["bot"] == sales(c)[0], "اتصال ربات تغییر کرده است.")
        choice = payload["selection"]
        return choose(c, uid, choice["plan"], choice["service"])


def command(c, uid, text, origin):
    parts = text.split(maxsplit=2)
    if not parts:
        return None
    if parts[0] in ("/buy", "/renew"):
        if (parts[0] == "/buy" and len(parts) != 2) or (
            parts[0] == "/renew" and len(parts) != 3
        ):
            return "خرید با /buy PLAN و تمدید با /renew SERVICE PLAN انجام می‌شود."
        sid, plan_id = (None, parts[1]) if parts[0] == "/buy" else (parts[1], parts[2])
        token = handoff(c, uid, plan_id, sid)
        return (
            "انتخاب شما تا 24 ساعت معتبر است. برای تأیید نهایی وارد حساب خود شوید.\n"
            + origin
            + "/?selection="
            + token
        )
    if parts[0] in ("/label", "/mute", "/unmute") and len(parts) >= 2:
        s = service(c, uid, parts[1])
        if parts[0] == "/label":
            check(len(parts) == 3 and 0 < len(parts[2]) <= 80, "نام شخصی معتبر نیست.")
            c.execute(
                "UPDATE service SET label=? WHERE id=? AND uid=?",
                (parts[2], s["id"], uid),
            )
        else:
            c.execute(
                "UPDATE service SET mute=? WHERE id=? AND uid=?",
                (int(parts[0] == "/mute"), s["id"], uid),
            )
        return "تنظیم سرویس ذخیره شد."
