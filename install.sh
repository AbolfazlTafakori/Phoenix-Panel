#!/usr/bin/env bash
# Install Phoenix Verify from its own source checkout.
set -euo pipefail
umask 077
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
menu="$root/scripts/phoenix-verify"
if [[ ${1:-} == --help ]]; then
  printf '%s\n' 'Usage: bash install.sh [--no-menu]' 'Run from a complete Phoenix Verify checkout. Requires Docker Compose v2 and Python 3.' 'Set PHOENIX_DOMAIN for automatic HTTPS when port 443 is available. Existing data and keys are retained.'
  exit 0
fi
[[ $# == 0 || ( $# == 1 && $1 == --no-menu ) ]] || fail 'Unknown option. Use --help.'
[[ $(uname -s) == Linux ]] || fail 'A Linux host is required.'
[[ -f "$root/compose.yaml" && -f "$root/backend/access.py" && -f "$menu" ]] || fail 'The complete project must be extracted alongside install.sh.'
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  [[ $EUID == 0 ]] || fail 'Run as root to install missing Docker packages.'
  source /etc/os-release
  case "${ID:-}" in
    debian|ubuntu) ;;
    *) fail 'Install Docker Engine and Compose on this distribution first.' ;;
  esac
  (
    umask 022
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get --no-remove install -y ca-certificates curl python3
    has_candidate() {
      LC_ALL=C apt-cache policy "$1" | awk '$1 == "Candidate:" && $2 != "(none)" {found=1} END {exit !found}'
    }
    if ! command -v docker >/dev/null; then
      if [[ $ID == ubuntu ]] && has_candidate docker.io && has_candidate docker-compose-v2 && has_candidate docker-buildx; then
        apt-get --no-remove install -y docker.io docker-compose-v2 docker-buildx
        exit 0
      fi
      if ! has_candidate docker-ce; then
        install -d -m 0755 /etc/apt/keyrings
        key=/etc/apt/keyrings/phoenix-docker.asc
        curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o "$key.tmp"
        mv "$key.tmp" "$key"
        printf 'deb [arch=%s signed-by=%s] https://download.docker.com/linux/%s %s stable\n' "$(dpkg --print-architecture)" "$key" "$ID" "${VERSION_CODENAME:?}" > /etc/apt/sources.list.d/phoenix-docker.list
        apt-get update
      fi
      apt-get --no-remove install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    elif has_candidate docker-compose-plugin; then
      apt-get --no-remove install -y docker-compose-plugin
    else
      apt-get --no-remove install -y docker-compose-v2
    fi
  )
fi
if ! docker info >/dev/null 2>&1 && [[ $EUID == 0 && -d /run/systemd/system ]]; then
  systemctl start docker
fi
docker info >/dev/null 2>&1 || fail 'Start Docker and grant this user access to its socket.'
compose_help=$(docker compose up --help) || fail 'Docker Compose is required.'
[[ "$compose_help" == *--wait-timeout* ]] || fail 'Upgrade the Docker Compose plugin to a version supporting --wait-timeout.'
cd "$root"
if [[ $EUID == 0 ]]; then bin=/usr/local/bin; else bin="$HOME/.local/bin"; fi
launcher="$bin/phoenix-verify"
mkdir -p -- "$bin"
if [[ -e "$launcher" || -L "$launcher" ]]; then
  [[ -L "$launcher" && $(readlink -f -- "$launcher") == "$menu" ]] || fail "An unrelated command already exists at $launcher."
fi
if [[ ! -e .env ]]; then
  command -v python3 >/dev/null || fail 'Install Python 3 to generate the initial secrets.'
  python3 tools/local_env.py
  if ! python3 tools/install_config.py; then rm -f -- .env; fail 'Initial configuration failed.'; fi
  printf 'Created private configuration. Keep a secure copy of .env.\n'
fi
[[ -f .env && ! -L .env ]] || fail 'Expected a regular .env file.'
chmod 600 .env
printf 'Checking configuration and starting Phoenix Verify...\n'
docker compose config --quiet
docker compose up --build --detach --wait --wait-timeout 180
chmod +x "$menu"
[[ -L "$launcher" ]] || ln -s -- "$menu" "$launcher"
origin=$(sed -n 's/^PV_ORIGIN=//p' .env)
printf 'Application started. Configured address: %s\nInstallation directory: %s\nManagement command: %s\n' "${origin:-http://127.0.0.1:8000}" "$root" "$launcher"
if [[ -t 0 && -t 1 ]]; then
  "$launcher" owner
  if [[ $# == 0 ]]; then exec "$launcher"; fi
else
  printf 'Run phoenix-verify owner in a terminal to obtain owner credentials.\n'
fi
