"""Online payment gateways, each written from its vendor's own documentation.

What a customer's browser or a webhook brings here is never believed: it only makes us ask
the gateway itself, with the token kept when the order was made. verify() gives the gateway's
receipt for a payment that is surely ours and complete, "" for one that is not (yet) made, and
raises Doubt where only a person can tell. Keys are sealed with PV_KEY in resource 'gateway/*';
the snapshot of an order never holds one. The owner's screens are in gatebot.py."""
import hashlib
import hmac
import html
import json
import math
import os
import re
import secrets
import time
from decimal import Decimal, InvalidOperation
import httpx
from pydantic import Field
from shop import Input, audit, check, cipher, lock, notify, now, tell_owner

HOUR = 3600
transport = None  # Tests put a pretended network here.


class Refused(ValueError):
    """The gateway answered, and the answer is no."""


class Doubt(ValueError):
    """Money may have moved, but the gateway no longer says so plainly."""


def call(method, url, body=None, headers=None, form=False):
    kind = {"data" if form else "json": body} if body is not None else {}
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False, transport=transport) as client:
        answer = client.request(method, url, headers={"Accept": "application/json", **(headers or {})}, **kind)
    if answer.status_code >= 500:
        raise httpx.HTTPStatusError("gateway", request=answer.request, response=answer)
    return answer


def talk(*args, **kwargs):
    try:
        value = call(*args, **kwargs).json()
    except ValueError:
        raise Refused("پاسخ درگاه خوانده نشد.") from None
    if not isinstance(value, dict):
        raise Refused("پاسخ درگاه خوانده نشد.")
    return value


def part(value, name):
    """A part of an answer that may be missing or, on errors, an empty list."""
    found = value.get(name)
    return found if isinstance(found, dict) else {}


def need(condition, why=""):
    if not condition:
        raise Refused(str(why)[:200] or "درگاه این درخواست را نپذیرفت.")


def same(told, ours):
    """Whether two amounts are one, however the gateway writes them ("1000.00", 1000)."""
    try:
        return Decimal(str(told)) == Decimal(str(ours))
    except InvalidOperation:
        return False


def enough(told, ours):
    try:
        return Decimal(str(told)) >= Decimal(str(ours))
    except InvalidOperation:
        return False


def receipt(value):
    return str(value or "-")[:80]


# ---- one pair of functions for each: open(k, o) gives {"token", "to", …} and verify(k, o, got)
# the receipt. `k` are the owner's keys. `o` is the order: id, rial, toman, usd, back, title,
# peer, and on verify also what open() gave. `got` is what the visitor or webhook brought.

def zarinpal_open(k, o):
    # In rials both times: in which unit an invoice made in tomans is verified, is not written.
    a = talk("POST", "https://payment.zarinpal.com/pg/v4/payment/request.json", dict(
        merchant_id=k["merchant"], amount=o["rial"], currency="IRR", description=o["title"], callback_url=o["back"], metadata={"order_id": o["id"]}))
    d = part(a, "data")
    need(d.get("code") == 100 and d.get("authority"), part(a, "errors").get("message"))
    return dict(token=d["authority"], to="https://payment.zarinpal.com/pg/StartPay/" + d["authority"])


def zarinpal_verify(k, o, got):
    a = talk("POST", "https://payment.zarinpal.com/pg/v4/payment/verify.json",
             dict(merchant_id=k["merchant"], amount=o["rial"], authority=o["token"]))
    d = part(a, "data")
    return receipt(d.get("ref_id")) if d.get("code") in (100, 101) else ""


def nextpay_open(k, o):
    a = talk("POST", "https://nextpay.org/nx/gateway/token", dict(
        api_key=k["key"], order_id=o["id"], amount=o["toman"], currency="IRT", callback_uri=o["back"]), form=True)
    need(a.get("code") == -1 and a.get("trans_id"), f"کد {a.get('code')}")
    return dict(token=a["trans_id"], to="https://nextpay.org/nx/gateway/payment/" + a["trans_id"])


def nextpay_verify(k, o, got):
    a = talk("POST", "https://nextpay.org/nx/gateway/verify", dict(
        api_key=k["key"], trans_id=o["token"], amount=o["toman"], currency="IRT"), form=True)
    if a.get("code") in (-25, -49):
        raise Doubt("نکست‌پی می‌گوید این تراکنش پیش‌تر بررسی شده است.")
    return receipt(a.get("Shaparak_Ref_Id")) if a.get("code") == 0 and same(a.get("amount"), o["toman"]) and str(a.get("order_id")) == o["id"] else ""


def aqaye_open(k, o):
    a = talk("POST", "https://panel.aqayepardakht.ir/api/v2/create", dict(
        pin=k["pin"], amount=o["toman"], callback=o["back"], callback_method="GET", invoice_id=o["id"], description=o["title"]))
    need(a.get("status") == "success" and a.get("transid"), f"کد {a.get('code')}")
    return dict(token=a["transid"], to="https://panel.aqayepardakht.ir/startpay/" + ("sandbox/" if k["pin"] == "sandbox" else "") + a["transid"])


def aqaye_verify(k, o, got):
    a = talk("POST", "https://panel.aqayepardakht.ir/api/v2/verify", dict(pin=k["pin"], amount=o["toman"], transid=o["token"]))
    # 2 is "verified and paid before", though it comes as an error.
    return receipt(got.get("tracking_number")) if a.get("status") == "success" and str(a.get("code")) == "1" or str(a.get("code")) == "2" else ""


def paystar_sign(k, *parts):
    return hmac.new(k["sign"].encode(), "#".join(map(str, parts)).encode(), hashlib.sha512).hexdigest()


def paystar_open(k, o):
    a = talk("POST", "https://core.paystar.ir/api/pardakht/create", dict(
        amount=o["rial"], order_id=o["id"], callback=o["back"], callback_method=1, description=o["title"],
        sign=paystar_sign(k, o["rial"], o["id"], o["back"])), {"Authorization": "Bearer " + k["gateway"]})
    d = part(a, "data")
    need(a.get("status") == 1 and d.get("token") and d.get("ref_num"), a.get("message"))
    return dict(token=d["ref_num"], to="https://core.paystar.ir/api/pardakht/payment?token=" + d["token"])


def paystar_verify(k, o, got):
    auth = {"Authorization": "Bearer " + k["gateway"]}
    d = part(talk("POST", "https://core.paystar.ir/api/pardakht/inquiry", dict(ref_num=o["token"]), auth), "data")
    if str(d.get("order_id")) != o["id"] or d.get("status") not in ("SUCCEED", "VERIFY_PENDING") or not enough(d.get("payment_amount"), o["rial"]):
        return ""
    if d["status"] == "VERIFY_PENDING":
        # Signed with the two exactly as the visitor brought them, else as the gateway tells them.
        card, code = got.get("card_number") or d.get("card_number"), got.get("tracking_code") or d.get("tracking_code")
        a = talk("POST", "https://core.paystar.ir/api/pardakht/verify", dict(
            ref_num=o["token"], amount=o["rial"], sign=paystar_sign(k, o["rial"], o["token"], card, code)), auth)
        if a.get("status") not in (1, -6):
            return ""
    return receipt(d.get("tracking_code"))


def vandar_open(k, o):
    a = talk("POST", "https://ipg.vandar.io/api/v4/send", dict(
        api_key=k["key"], amount=o["rial"], callback_url=o["back"], factorNumber=o["id"], description=o["title"]))
    need(a.get("status") == 1 and a.get("token"), " ".join(map(str, a.get("errors") or [])))
    return dict(token=a["token"], to="https://ipg.vandar.io/v4/" + a["token"])


def vandar_verify(k, o, got):
    body = dict(api_key=k["key"], token=o["token"])
    seen = talk("POST", "https://ipg.vandar.io/api/v4/transaction", body)
    if seen.get("code") == 1:
        seen = talk("POST", "https://ipg.vandar.io/api/v4/verify", body)
        if seen.get("status") != 1:
            return ""
    elif seen.get("code") != 2:
        return ""
    # It never asks for the amount, so ours is compared here.
    if str(seen.get("factorNumber")) != o["id"] or not enough(seen.get("amount"), o["rial"]):
        raise Doubt("مبلغ یا شمارهٔ سفارش در وندار با سفارش یکی نیست.")
    return receipt(seen.get("transId"))


def bitpay_number(o):
    return int(o["id"][:7], 16)


def bitpay_open(k, o):
    answer = call("POST", "https://bitpay.ir/payment/gateway-send", dict(
        api=k["key"], amount=o["rial"], redirect=o["back"], factorId=bitpay_number(o), description=o["title"]), form=True).text.strip()
    need(re.fullmatch(r"[1-9][0-9]{0,18}", answer), "کد " + answer[:20])
    return dict(token=answer, to=f"https://bitpay.ir/payment/gateway-{answer}-get")


def bitpay_verify(k, o, got):
    # Only the visitor brings trans_id; without it there is nothing to ask.
    if not re.fullmatch(r"[0-9A-Za-z-]{1,40}", got.get("trans_id", "")):
        return ""
    a = talk("POST", "https://bitpay.ir/payment/gateway-result-second", dict(
        api=k["key"], trans_id=got["trans_id"], id_get=o["token"], json=1), form=True)
    paid = str(a.get("status")) in ("1", "11") and same(a.get("amount"), o["rial"]) and str(a.get("factorId")) == str(bitpay_number(o))
    return receipt(got["trans_id"]) if paid else ""


def sizpay_keys(k):
    return dict(UserName=k["key"], Password=k["iv"], MerchantID=k["merchant"], TerminalID=k["terminal"])


def sizpay_open(k, o):
    from salesbot import jalali

    a = talk("POST", "https://rt.sizpay.ir/api/PaymentSimple/GetTokenSimple", dict(
        sizpay_keys(k), Amount=o["rial"], DocDate=jalali(now()), OrderID=o["id"], ReturnURL=o["back"], ExtraInf="", InvoiceNo=str(int(o["id"], 16)),
        AppExtraInf=dict(PayerNm="", PayerMobile="", PayerEmail="", Descr=o["title"], PayerIP="", PayTitle=""), SignData=""))
    need(str(a.get("ResCod")) in ("0", "00") and a.get("Token"), a.get("Message"))
    return dict(token=a["Token"], to="https://rt.sizpay.ir/Route/Payment",
                form=dict(MerchantID=k["merchant"], TerminalID=k["terminal"], Token=a["Token"]))


def sizpay_verify(k, o, got):
    # Confirming one that nobody has paid would spend the token.
    if str(got.get("ResCod") or got.get("ResCode")) not in ("0", "00"):
        return ""
    a = talk("POST", "https://rt.sizpay.ir/api/PaymentSimple/ConfirmSimple", dict(sizpay_keys(k), Token=o["token"], SignData=""))
    if str(a.get("ResCod")) not in ("0", "00"):
        raise Doubt("سیزپی پرداخت را موفق اعلام کرد ولی تأیید نهایی را نپذیرفت.")
    if not same(a.get("Amount"), o["rial"]) or str(a.get("OrderID")) != o["id"]:
        raise Doubt("مبلغ یا شمارهٔ سفارش در سیزپی با سفارش یکی نیست.")
    return receipt(a.get("RefNo"))


def vanda_open(k, o):
    a = talk("POST", "https://api.vandacenter.ir/purchase/", dict(
        pin=k["pin"], amount=o["rial"], callback=o["back"], order_number=o["id"], payer_description=o["title"]))
    need(a.get("url") and a.get("vanda_tracking_code"), a.get("detail") or "")
    return dict(token=str(a["vanda_tracking_code"]), to=a["url"])


def vanda_verify(k, o, got):
    a = part(talk("POST", "https://api.vandacenter.ir/verify/", dict(
        pin=k["pin"], amount=o["rial"], order_number=o["id"], vanda_tracking_code=int(o["token"]))), "transaction")
    paid = a.get("transaction_state") == "success" and same(a.get("amount"), o["rial"]) and (
        str(a.get("order_number")) == o["id"] and str(a.get("vanda_tracking_code")) == o["token"])
    return receipt(a.get("reference_number")) if paid else ""


def noapay_signed(k, method, path, body=None, file=None):
    """One request to the second version of NoaPay's API, which wants each signed with the webhook secret."""
    raw = json.dumps(body).encode() if body is not None else b""
    stamp, nonce = str(now()), secrets.token_hex(16)
    text = "\n".join((stamp, nonce, method, "/api/v2" + path, hashlib.sha256(raw).hexdigest()))  # A file is not part of it.
    headers = {"X-API-Key": k["key"], "X-Starbot-Timestamp": stamp, "X-Starbot-Nonce": nonce, "Accept": "application/json",
               "X-Starbot-Request-Signature": "v1=" + hmac.new(k["secret"].encode(), text.encode(), hashlib.sha256).hexdigest()}
    sent = {"files": {"receipt": ("receipt.jpg", file, "image/jpeg")}} if file else {"content": raw} if raw else {}
    if raw:
        headers["Content-Type"] = "application/json"
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False, transport=transport) as client:
        answer = client.request(method, "https://noapay.org/api/v2" + path, headers=headers, **sent)
    if answer.status_code >= 500:
        raise httpx.HTTPStatusError("gateway", request=answer.request, response=answer)
    try:
        a = answer.json()
    except ValueError:
        raise Refused("پاسخ درگاه خوانده نشد.") from None
    need(isinstance(a, dict) and a.get("success") is True, isinstance(a, dict) and (a.get("error_code") or a.get("error")))
    return part(a, "data")


def noapay_fee(o):
    """Who bears its fee; left out, it is as the key says."""
    return {"buyer": {"fee_on_user": True}, "split": {"split_fee": True}}.get(o.get("payer"), {})


def noapay_inside(k, o):
    """An invoice whose card is shown in the bot and whose receipt is sent there."""
    d = part(noapay_signed(k, "POST", "/invoices", dict(
        noapay_fee(o), user_telegram_id=int(o["peer"]), amount_toman=o["toman"], external_ref=o["id"], callback_url=o["back"],
        on_open_invoice="cancel_previous")), "invoice")
    card, sum = part(d, "card"), part(d, "amount")
    need(d.get("id") and card.get("number") and d.get("hosted_url") and enough(sum.get("total_toman"), o["toman"]), "کارت مقصد نیامد.")
    return dict(token=str(d["id"]), to=d["hosted_url"], total=str(sum["total_toman"]),
                card=dict(number=str(card["number"]), holder=str(card.get("holder") or ""), bank=str(card.get("bank") or "")))


def noapay_receipt(gate, o, data):
    """Passes a customer's receipt on to NoaPay, which looks at it itself."""
    try:
        noapay_signed(opened(gate), "POST", f"/invoices/{o['token']}/receipt", file=data)
    except Refused as error:
        print("gateway noapay receipt refused:", str(error)[:200], flush=True)
        check(False, "درگاه این رسید را نپذیرفت؛ شاید مهلت پرداخت تمام شده باشد. با «پرداخت در صفحهٔ درگاه» ادامه بدهید.", 502)
    except httpx.HTTPError:
        check(False, "رسید به درگاه نرسید؛ دوباره بفرستید.", 502)


def noapay_open(k, o):
    if o.get("inside") and k.get("secret") and o["peer"]:
        return noapay_inside(k, o)
    who = dict(payment_channel="bot", user_telegram_id=int(o["peer"])) if o["peer"] else dict(payment_channel="web")
    a = talk("POST", "https://noapay.org/api/v1/invoice/create", dict(
        who, **noapay_fee(o), amount=o["toman"], callback_url=o["back"], metadata=o["id"], reuse=False), {"X-API-Key": k["key"]})
    d = part(a, "data")
    need(a.get("success") is True and d.get("invoice_token") and d.get("payment_url"), a.get("message") or a.get("error"))
    return dict(token=d["invoice_token"], to=d["payment_url"], total=str(d.get("total_toman") or o["toman"]))


def noapay_verify(k, o, got):
    if o.get("card"):
        d = part(noapay_signed(k, "GET", "/invoices/" + o["token"]), "invoice")
        # Here "paid" does mean paid.
        return receipt(d.get("id")) if d.get("status") == "paid" and d.get("external_ref") == o["id"] and enough(part(d, "amount").get("total_toman"), o["total"]) else ""
    d = part(talk("GET", "https://noapay.org/api/v1/invoice/" + o["token"], headers={"X-API-Key": k["key"]}), "data")
    # Its "paid" only means a receipt was sent in.
    paid = d.get("status") in ("confirmed", "completed") and enough(d.get("total_toman"), o["total"]) and str(d.get("metadata")) == o["id"]
    return receipt(d.get("order_code")) if paid else ""


def noapay_probe(k):
    a = talk("GET", "https://noapay.org/api/v1/me", headers={"X-API-Key": k["key"]})
    need(a.get("success") is not False and not a.get("error_code"), a.get("error_code") or a.get("error"))
    d = part(a, "data") or a
    out = [f"✅ کلید: <b>{'فعال' if d.get('is_active') else 'غیرفعال'}</b>"]
    if k.get("secret"):
        v = noapay_signed(k, "GET", "")
        out.append(f"🤖 پرداخت داخل ربات: <b>{'باز' if v.get('enabled') else 'نواپی هنوز بازش نکرده'}</b>")
    return out


def plisio_probe(k):
    a = talk("GET", str(httpx.URL("https://api.plisio.net/api/v1/balances/BTC", params={"api_key": k["key"]})))
    need(a.get("status") == "success", part(a, "data").get("message"))
    return ["✅ کلید: <b>درست</b>"]


def nowpay_probe(k):
    a = talk("GET", "https://api.nowpayments.io/v1/merchant/coins", headers={"x-api-key": k["key"]})
    need(a.get("status") is not False and not a.get("code"), a.get("message"))
    return ["✅ کلید: <b>درست</b>"]


def tetra_open(k, o):
    a = talk("POST", "https://api.tetra98.com/api/v1/payments", dict(
        amount=str(o["rial"]), order_id=o["id"], callback_url=o["back"], description=o["title"], allow_partial=False),
        {"Authorization": "Bearer " + k["key"]})
    need(a.get("token") and a.get("payment_url"), part(a, "error").get("message"))
    return dict(token=a["token"], to=a["payment_url"])


def tetra_verify(k, o, got):
    a = talk("POST", f"https://api.tetra98.com/api/v1/payments/{o['token']}/verify", headers={"Authorization": "Bearer " + k["key"]})
    return receipt(o["token"]) if a.get("status") == "paid" and str(a.get("order_id")) == o["id"] and same(a.get("amount"), o["rial"]) and not a.get("partial") else ""


def plisio_open(k, o):
    a = talk("GET", str(httpx.URL("https://api.plisio.net/api/v1/invoices/new", params=dict(
        api_key=k["key"], order_name="Order", order_number=o["id"], source_currency="USD", source_amount=o["usd"],
        callback_url=o["back"] + "?json=true", success_invoice_url=o["back"], expire_min=60, **({"currency": o["coin"]} if o.get("coin") else {})))))
    d = part(a, "data")
    need(a.get("status") == "success" and d.get("txn_id") and d.get("invoice_url"), d.get("message"))
    return dict(token=d["txn_id"], to=d["invoice_url"])


def plisio_verify(k, o, got):
    # Another coin chosen on its page makes a new invoice, which only the webhook names.
    for id in dict.fromkeys((str(got.get("txn_id") or o["token"]), o["token"])):
        if not re.fullmatch(r"[0-9A-Za-z_-]{6,64}", id):
            continue
        d = part(talk("GET", str(httpx.URL(f"https://api.plisio.net/api/v1/operations/{id}", params={"api_key": k["key"]}))), "data")
        p = part(d, "params")
        if d.get("status") in ("completed", "mismatch") and str(p.get("order_number")) == o["id"] and (
                enough(p.get("source_amount"), o["usd"]) and p.get("source_currency") == "USD"):
            return receipt(id)
    return ""


def nowpay_open(k, o):
    a = talk("POST", "https://api.nowpayments.io/v1/invoice", dict(
        price_amount=float(o["usd"]), price_currency="usd", order_id=o["id"], ipn_callback_url=o["back"], success_url=o["back"]), {"x-api-key": k["key"]})
    need(a.get("id") and a.get("invoice_url"), a.get("message"))
    return dict(token=str(a["id"]), to=a["invoice_url"])


def nowpay_verify(k, o, got):
    id = str(got.get("payment_id") or got.get("NP_id") or "")
    if not re.fullmatch(r"[0-9]{1,20}", id):
        return ""
    a = talk("GET", "https://api.nowpayments.io/v1/payment/" + id, headers={"x-api-key": k["key"]})
    if a.get("payment_status") != "finished" or str(a.get("order_id")) != o["id"] or str(a.get("invoice_id")) != o["token"]:
        return ""
    if a.get("parent_payment_id"):
        raise Doubt("مشتری دوباره به آدرس یک پرداخت قبلی واریز کرده است.")
    return receipt(id) if same(a.get("price_amount"), o["usd"]) and str(a.get("price_currency")).lower() == "usd" else ""


class Kind:
    """What we know of a gateway: its name, the keys it asks for, where to get them, and limits in tomans.
    `hop`: the visitor must come from a page of ours; `crypto`: paid slowly, and priced in dollars;
    `extra`: keys that may be left out; `probe(k)`: lines about the keys, asked without making a payment."""

    def __init__(self, title, keys, site, open, verify, low=1000, high=0, hop=False, crypto=False, slow=False, extra=None, probe=None):
        self.extra, self.probe = extra or {}, probe
        self.title, self.keys, self.site, self.open, self.verify = title, keys, site, open, verify
        self.low, self.high, self.hop, self.crypto, self.slow = low, high, hop, crypto, slow or crypto


KINDS = {
    "zarinpal": Kind("زرین‌پال", {"merchant": "مرچنت کد"}, "zarinpal.com", zarinpal_open, zarinpal_verify),
    "nextpay": Kind("نکست‌پی", {"key": "کلید API"}, "nextpay.org", nextpay_open, nextpay_verify),
    "aqaye": Kind("آقای پرداخت", {"pin": "پین درگاه"}, "aqayepardakht.ir", aqaye_open, aqaye_verify, 1000, 400_000_000, hop=True),
    "paystar": Kind("پی‌استار", {"gateway": "شناسهٔ درگاه", "sign": "کلید امضا"}, "paystar.ir", paystar_open, paystar_verify, 10_000, 50_000_000),
    "vandar": Kind("وندار", {"key": "کلید API"}, "vandar.io", vandar_open, vandar_verify, hop=True),
    "bitpay": Kind("بیت‌پی", {"key": "کلید API"}, "bitpay.ir", bitpay_open, bitpay_verify),
    "sizpay": Kind("سیزپی", {"merchant": "MerchantID", "terminal": "TerminalID", "key": "کلید اول", "iv": "کلید دوم"}, "sizpay.ir", sizpay_open, sizpay_verify, hop=True),
    "vanda": Kind("وندا پرداخت", {"pin": "پین درگاه"}, "vandapardakht.ir", vanda_open, vanda_verify),
    "noapay": Kind("نواپی", {"key": "کلید API"}, "noapay.org", noapay_open, noapay_verify, slow=True, extra={"secret": "Webhook Secret"}, probe=noapay_probe),
    "tetra": Kind("تتراپی", {"key": "کلید API"}, "tetra98.com", tetra_open, tetra_verify),
    "plisio": Kind("پلیسیو · رمزارز", {"key": "Secret Key"}, "plisio.net", plisio_open, plisio_verify, crypto=True, probe=plisio_probe),
    "nowpay": Kind("نوپیمنتز · رمزارز", {"key": "API Key"}, "nowpayments.io", nowpay_open, nowpay_verify, crypto=True, probe=nowpay_probe),
}
# The coin Plisio's page opens on, by its own name for it; the visitor may still choose another.
COINS = {"USDT_TRX": "تتر TRC20", "USDT_BSC": "تتر BEP20", "USDT_TON": "تتر TON", "TRX": "ترون", "TON": "تون", "BNB": "بی‌ان‌بی",
         "BTC": "بیت‌کوین", "ETH": "اتریوم", "LTC": "لایت‌کوین", "DOGE": "دوج‌کوین", "SOL": "سولانا"}
PAYERS = {"": "طبق تنظیم خود نواپی", "buyer": "با مشتری", "split": "نصف با مشتری، نصف با شما"}


# ---- what the owner has set

class Gate(Input):
    id: str
    title: str = Field(default="", max_length=40)
    enabled: bool = False
    buy: bool = True
    fill: bool = True  # the wallet
    cashback: int = Field(default=0, ge=0, le=50)
    cashback_min: int = Field(default=0, ge=0, le=10**9)
    since: int = 0  # when the cashback was set, so older top-ups bring none
    payer: str = Field(default="", pattern="^(|buyer|split)$")  # of NoaPay's fee
    inside: bool = False  # NoaPay's card and receipt within the bot
    coin: str = Field(default="", pattern="^[A-Z_]{0,12}$")  # Plisio's first
    position: int = 0
    keys: str = ""
    version: int = 0

    @property
    def name(self):
        return self.title or ("رسید" if self.id == "resid" else KINDS[self.id].title)


def ready(g):
    import resid

    return resid.configured() if g.id == "resid" else bool(g.keys)


def every(c):
    """Every gateway in the owner's order; one never touched stands with its first settings."""
    return c.once("resource", "gateways", lambda: read(c))


def read(c):
    kept = {r["id"]: json.loads(r["body"]) for r in c.execute("SELECT id,body FROM resource WHERE kind='gateway'")}
    # Resid is set up on the server and was on before it had a page here.
    rows = [Gate(**kept[id]) if id in kept else Gate(id=id, position=i, enabled=id == "resid") for i, id in enumerate(("resid", *KINDS))]
    return sorted(rows, key=lambda g: g.position)


def one(c, id):
    g = next((g for g in every(c) if g.id == id), None)
    check(g, "این درگاه دیگر در دسترس نیست.")
    return g


def store(c, admin, g, **fields):
    g = Gate(**{**g.model_dump(), **fields, "version": g.version + 1})
    check(not g.enabled or g.id == "resid" or ready(g), "اول کلیدهای این درگاه را وارد کنید.")
    c.execute("INSERT INTO resource(kind,id,body,enabled) VALUES('gateway',?,?,?) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body,enabled=excluded.enabled",
              (g.id, g.model_dump_json(), int(g.enabled)))
    audit(c, admin, "gateway", g.id)
    return g


def seal(keys):
    return cipher().encrypt(json.dumps(keys).encode()).decode()


def opened(g):
    return json.loads(cipher().decrypt(g.keys.encode()))


def offered(c, fill=False):
    return [g for g in every(c) if g.enabled and ready(g) and (g.fill if fill else g.buy)]


def dollars(c, toman):
    import growth
    import perks

    rate = perks.dollar_rate(c, growth.load(c))
    check(rate, "نرخ دلار الان در دسترس نیست؛ روش دیگری انتخاب کنید.")
    return f"{math.ceil(Decimal(toman) / Decimal(rate) * 100) / 100:.2f}"


# ---- an order

def begin(c, uid, id, toman, gate, plan):
    """Opens a payment; what goes into the order's snapshot."""
    import perks

    kind, origin = KINDS[gate.id], os.environ.get("PV_ORIGIN", "")
    check(kind.low <= toman and (not kind.high or toman <= kind.high),
          f"این درگاه مبلغ {kind.low:,}" + (f" تا {kind.high:,}" if kind.high else " به بالا") + " تومان را می‌پذیرد؛ روش دیگری انتخاب کنید.")
    o = dict(id=id, toman=toman, rial=toman * 10, title=plan["title"][:100], back=f"{origin}/pay/back/{gate.id}/{id}",
             **{x: v for x in ("payer", "inside", "coin") if (v := getattr(gate, x))})
    if kind.crypto:
        own = perks.own_dollars(plan, toman)
        o["usd"] = f"{math.ceil(own * 100 - 1e-6) / 100:.2f}" if own else dollars(c, toman)
    peer = c.execute("SELECT peer FROM member WHERE id=?", (uid,)).fetchone()[0]
    try:
        out = kind.open(opened(gate), dict(o, peer=peer))
        check(isinstance(out["to"], str) and out["to"].startswith("https://"), "پاسخ درگاه خوانده نشد.", 502)
    except Refused as error:
        print("gateway", gate.id, "refused:", str(error)[:200], flush=True)
        check(False, "این درگاه الان پرداخت تازه نمی‌پذیرد؛ روش دیگری انتخاب کنید.", 502)
    except (httpx.HTTPError, KeyError, TypeError):
        check(False, "اتصال به درگاه پرداخت ناموفق بود؛ دوباره بزنید یا روش دیگری انتخاب کنید.", 502)
    return dict(o, **out, provider=gate.id, name=gate.name, total_rial=o["rial"],
                url=f"{origin}/pay/go/{id}" if kind.hop else out["to"])


def settle(id, got=None, provider=None):
    """Asks the gateway about an order, outside any transaction, and hands it over if it is paid.
    True when the order is paid, now or before. May be called any number of times."""
    from database import conn
    import integrations

    if not re.fullmatch(r"[0-9a-f]{32}", id):
        return False
    with conn() as c:
        r = c.execute("SELECT * FROM sale WHERE id=? AND method='gateway'", (id,)).fetchone()
        o = json.loads(r["snapshot"]).get("gateway") or {} if r else {}
        if o.get("provider") not in KINDS or provider and provider != o["provider"]:
            return False
        if r["state"] not in ("quoted", "expired"):
            return r["state"] == "approved"
        gate = one(c, o["provider"])
    if not gate.keys:
        return False
    ref, doubt = "", ""
    try:
        ref = KINDS[gate.id].verify(opened(gate), o, got or {})
    except Doubt as error:
        doubt = str(error)
    except (Refused, httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        print("gateway", gate.id, type(error).__name__, flush=True)
    if not ref and not doubt:
        return False
    if doubt:
        # Another request may have had the plain answer a moment ago, and be writing it down.
        time.sleep(3)
    with conn(True) as c:
        r = c.execute("SELECT * FROM sale WHERE id=?" + lock, (id,)).fetchone()
        if r["state"] not in ("quoted", "expired"):
            return r["state"] == "approved"
        if not doubt and not c.execute("SELECT 1 FROM member WHERE id=? AND status='approved'", (r["uid"],)).fetchone():
            doubt = "این مشتری دیگر عضو تأییدشده نیست."
        if doubt:
            if c.execute("INSERT INTO updates VALUES(?,?) ON CONFLICT DO NOTHING", ("doubt/" + id, now())).rowcount:
                tell_owner(c, f"⚠️ پرداختی که باید خودتان ببینید\n\n💳 درگاه: {gate.name}\n📋 علت: {doubt}\n\nدر پنل درگاه بررسی و سفارش را دستی رسیدگی کنید.",
                           ("🧾 دیدن سفارش", "i", id))
            return False
        audit(c, None, "gateway", f"{id} {ref}")
        integrations.paid(c, r)
    return True


_next = 0


def sweep():
    """From the worker's clock: whoever paid but never came back is found here."""
    global _next
    from database import conn

    if now() < _next:
        return
    _next = now() + 120
    with conn() as c:
        rows = [(r["id"], r["created"], json.loads(r["snapshot"]).get("gateway") or {}) for r in c.execute(
            "SELECT id,created,snapshot FROM sale WHERE method='gateway' AND state IN ('quoted','expired') AND created BETWEEN ? AND ? ORDER BY created DESC LIMIT 60",
            (now() - 3 * HOUR, now() - 90))]
    begun = time.monotonic()
    for id, created, o in rows:
        kind = KINDS.get(o.get("provider"))
        # A bank page lives a quarter of an hour; longer than that, only the slow ones are asked.
        if kind and (kind.slow or created > now() - 1500) and time.monotonic() - begun < 40:
            settle(id)


# ---- the pages a visitor passes through

PAGE = """<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title>{head}
<body style="font:16px/2 Tahoma,sans-serif;background:#101418;color:#eef;display:grid;place-items:center;min-height:90vh;text-align:center;margin:0">
<main style="padding:24px"><h1 style="font-size:20px">{title}</h1><p>{text}</p>{more}</main></html>"""
BUTTON = 'style="display:inline-block;border:0;border-radius:12px;padding:10px 28px;background:#2f7cf6;color:#fff;font:inherit;text-decoration:none"'


def leave(c, id):
    """Our own page before the gateway's: some let in only who comes from the shop's site, and one takes a form."""
    r = c.execute("SELECT snapshot FROM sale WHERE id=? AND method='gateway' AND state='quoted' AND expires>?", (id, now())).fetchone()
    o = json.loads(r["snapshot"]).get("gateway") or {} if r else {}
    if o.get("provider") not in KINDS:
        return PAGE.format(title="این پرداخت دیگر باز نیست", text="به ربات یا سایت برگردید و سفارش تازه بسازید.", head="", more="")
    to = html.escape(o["to"])
    if o.get("form"):
        fields = "".join(f'<input type="hidden" name="{html.escape(k)}" value="{html.escape(str(v))}">' for k, v in o["form"].items())
        return PAGE.format(title="پرداخت امن", text="برای رفتن به صفحهٔ بانک دکمه را بزنید.", head="",
                           more=f'<form method="post" action="{to}">{fields}<button {BUTTON}>ادامهٔ پرداخت</button></form>')
    return PAGE.format(title="رفتن به صفحهٔ پرداخت", text="اگر خودکار باز نشد، دکمه را بزنید.",
                       head=f'<meta http-equiv="refresh" content="0;url={to}">', more=f'<a href="{to}" {BUTTON}>ادامهٔ پرداخت</a>')


def arrived(paid, bot):
    back = f'<a href="https://t.me/{html.escape(bot)}" {BUTTON}>بازگشت به ربات</a>' if bot else ""
    return PAGE.format(title="✅ پرداخت شما تأیید شد" if paid else "پرداخت هنوز تأیید نشده است", head="", more=back,
                       text="نتیجهٔ سفارش در ربات و سایت آمده است." if paid else
                       "اگر مبلغی از حسابتان کم شده، نگران نباشید: یا به‌زودی تأیید می‌شود یا بانک آن را برمی‌گرداند.")
