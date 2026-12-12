"""Configure networking and private storage for a fresh Linux installation."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sys


def available(port):
    try:
        with socket.socket() as sock:
            sock.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False


def choose(first, alternate, reserved):
    for port in (first, *range(alternate, alternate + 100)):
        if port not in reserved and available(port):
            reserved.add(port)
            return port
    raise SystemExit("No available port in the fallback range.")


def configure():
    domain = os.environ.get("PHOENIX_DOMAIN")
    if domain is None and sys.stdin.isatty():
        domain = input("Panel domain (leave empty for local access): ")
    domain = (domain or "").strip().lower()
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if domain and (len(domain) > 253 or not re.fullmatch(rf"(?:{label}\.)+[a-z]{{2,63}}", domain)):
        raise SystemExit("Enter a DNS hostname without a scheme, port or path.")
    root = Path.cwd()
    reserved = set()
    app_port = choose(8000, 8001, reserved)
    origin = f"http://127.0.0.1:{app_port}"
    override = {"services": {}, "volumes": {}}
    for name in ("database", "backups"):
        path = root / "state" / name
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        override["volumes"][name] = {"driver": "local", "driver_opts": {
            "type": "none", "o": "bind", "device": str(path)}}
    if domain:
        origin = f"https://{domain}"
        if available(443):
            http = choose(80, 8080, reserved)
            for name in ("data", "config"):
                (root / "state" / "caddy" / name).mkdir(parents=True, exist_ok=True)
            (root / "Caddyfile").write_text(f"{domain} {{\n    reverse_proxy web:8000\n}}\n")
            override["services"]["gateway"] = {
                "image": "caddy:2-alpine", "restart": "unless-stopped",
                "ports": [f"{http}:80", "443:443"],
                "volumes": ["./Caddyfile:/etc/caddy/Caddyfile:ro",
                            "./state/caddy/data:/data", "./state/caddy/config:/config"]}
            print(f"Automatic HTTPS configured for {domain}. HTTP port: {http}.")
        else:
            print(f"Port 443 is occupied. Configure your existing HTTPS proxy for {domain} "
                  f"with upstream http://127.0.0.1:{app_port} and preserve the Host header. "
                  "Certificate management belongs to that proxy.")
    project = hashlib.sha256(str(root).encode()).hexdigest()[:12]
    Path("compose.override.yaml").write_text(json.dumps(override, indent=2))
    with Path(".env").open("a") as env:
        env.write(f"\nCOMPOSE_PROJECT_NAME=phoenix_{project}\nPV_PORT={app_port}\nPV_ORIGIN={origin}\n")


if __name__ == "__main__":
    configure()
