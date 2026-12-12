"""Send allowlisted HTTPS events over a pinned, certificate-verified connection."""

import hashlib, hmac, http.client, ipaddress, json, os, re, socket, ssl, time
from urllib.parse import urlsplit


def configuration():
    return (
        os.getenv("PV_WEBHOOK_URL", ""),
        os.getenv("PV_WEBHOOK_HOST", ""),
        os.getenv("PV_WEBHOOK_SECRET", ""),
    )


def destination():
    url, allowed, secret = configuration()
    parsed = urlsplit(url)
    if not (
        len(secret) >= 32
        and parsed.scheme == "https"
        and parsed.hostname == allowed
        and re.fullmatch(r"[a-z0-9.-]+", allowed)
        and parsed.port in (None, 443)
        and parsed.username is None
        and parsed.password is None
        and not parsed.fragment
        and not parsed.query
    ):
        raise ValueError("مقصد تأییدشده تنظیم نشده است.")
    return parsed.hostname, parsed.path or "/", secret


def identity():
    try:
        destination()
    except ValueError:
        return None
    return hashlib.sha256(configuration()[0].encode()).hexdigest()


def transmit(host, path, body, headers):
    ips = [
        ipaddress.ip_address(i[4][0])
        for i in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ]
    if not ips or any(
        not ip.is_global or ip.is_multicast or getattr(ip, "ipv4_mapped", None)
        for ip in ips
    ):
        raise ValueError("نشانی مقصد مجاز نیست.")
    # Connect to the checked numeric address. SNI and certificate checking still use the allowlisted host.
    with socket.create_connection((str(ips[0]), 443), timeout=5) as raw:
        with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as tls:
            connection = http.client.HTTPConnection(host, timeout=5)
            connection.sock = tls
            try:
                connection.request("POST", path, body=body, headers=headers)
                return connection.getresponse().status
            finally:
                connection.close()


def send(event_id, event, transport=None):
    host, path, secret = destination()
    body = json.dumps(event, separators=(",", ":"), sort_keys=True).encode()
    timestamp = str(int(time.time()))
    signature = hmac.new(
        secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    status = (transport or transmit)(
        host,
        path,
        body,
        {
            "Content-Type": "application/json",
            "X-Phoenix-Event": event_id,
            "X-Phoenix-Time": timestamp,
            "X-Phoenix-Signature": signature,
        },
    )
    if not 200 <= status < 300:
        raise ValueError("مقصد رویداد را تأیید نکرد.")
