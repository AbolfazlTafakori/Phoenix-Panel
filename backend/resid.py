"""Resid payment-gateway client. Panel creates a payment link, the customer pays
on Resid's page, and Resid confirms with a signed webhook (the source of truth).

All amounts are in RIAL (Toman x 10). Secrets live in the environment:
  RESID_API_BASE, RESID_API_ID, RESID_API_SECRET  (merchant HMAC, panel -> Resid)
  RESID_WEBHOOK_SECRET                             (verifies Resid -> panel webhooks)
"""

import hashlib
import hmac
import json
import os
import time
import uuid

import httpx


def base():
    return os.environ.get("RESID_API_BASE", "").rstrip("/")


def configured():
    return bool(base() and os.environ.get("RESID_API_ID") and os.environ.get("RESID_API_SECRET"))


def _headers(raw):
    # Merchant HMAC: hex(HMAC_SHA256(secret, rawBody + timestamp)); rawBody is "" for GET.
    ts = str(int(time.time()))
    signature = hmac.new(os.environ["RESID_API_SECRET"].encode(), raw + ts.encode(),
                         hashlib.sha256).hexdigest()
    return {"X-Api-Id": os.environ["RESID_API_ID"], "X-Timestamp": ts,
            "X-Signature": signature, "X-Nonce": str(uuid.uuid4()),
            "Content-Type": "application/json"}


def _request(method, path, body=None, transport=None, idempotency=None):
    raw = json.dumps(body, separators=(",", ":")).encode() if body is not None else b""
    headers = _headers(raw)
    if idempotency:
        headers["X-Idempotency-Key"] = idempotency
    with httpx.Client(timeout=20, trust_env=False, transport=transport) as client:
        response = client.request(method, base() + path, content=raw, headers=headers)
        response.raise_for_status()
        return response.json() if response.content else {}


def create_payment(base_amount_rial, order_ref, callback_url, customer_ref="",
                   ttl_seconds=900, transport=None):
    body = {"base_amount_rial": int(base_amount_rial), "order_ref": order_ref,
            "callback_url": callback_url, "ttl_seconds": ttl_seconds}
    if customer_ref:
        body["customer_ref"] = customer_ref
    return _request("POST", "/v1/payment-links", body, transport, idempotency=order_ref)


def status(payment_id, transport=None):
    return _request("GET", "/v1/payment-links/" + payment_id + "/status", None, transport)


def verify_webhook(timestamp, raw, signature_header, secret):
    # Webhook HMAC: HMAC_SHA256(endpoint_secret, timestamp + "." + rawBody), hex after "sha256=".
    if not (secret and signature_header and timestamp):
        return False
    provided = signature_header.split("=", 1)[-1].strip()
    expected = hmac.new(secret.encode(), timestamp.encode() + b"." + raw,
                        hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided, expected)
