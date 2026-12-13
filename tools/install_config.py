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


def configure(update=False):
    domain = os.environ.get("PHOENIX_DOMAIN")
    if domain is None and sys.stdin.isatty():
        domain = input("Panel domain (leave empty for local access): ")
    domain = (domain or "").strip().lower()
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if domain and (len(domain) > 253 or not re.fullmatch(rf"(?:{label}\.)+[a-z]{{2,63}}", domain)):
        raise SystemExit("Enter a DNS hostname without a scheme, port or path.")
    if update and not domain:
        raise SystemExit("Enter a domain to configure HTTPS.")
    root = Path.cwd()
    reserved = set()
    if update:
        env = Path(".env").read_text().splitlines()
        values = dict(line.split("=", 1) for line in env if "=" in line)
        app_port = int(values["PV_PORT"])
        reserved.add(app_port)
    else:
        app_port = choose(8000, 8001, reserved)
    origin = f"http://127.0.0.1:{app_port}"
    override = {"services": {}, "volumes": {}}
    if update:
        override = json.loads(Path("compose.override.yaml").read_text())
    for name in (() if update else ("database", "backups")):
        path = root / "state" / name
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        override["volumes"][name] = {"driver": "local", "driver_opts": {
            "type": "none", "o": "bind", "device": str(path)}}
    if domain:
        origin = f"https://{domain}"
        gateway = override["services"].get("gateway")
        if gateway or available(443):
            http = int(gateway["ports"][0].split(":")[0]) if gateway else choose(80, 8080, reserved)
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
    if update:
        new_env = [f"PV_ORIGIN={origin}" if line.startswith("PV_ORIGIN=") else line for line in env]
        Path(".env").write_text("\n".join(new_env) + "\n")
        return
    with Path(".env").open("a") as env:
        env.write(f"\nCOMPOSE_PROJECT_NAME=phoenix_{project}\nPV_PORT={app_port}\nPV_ORIGIN={origin}\n")


if __name__ == "__main__":
    configure(update=sys.argv[1:] == ["--https"])
