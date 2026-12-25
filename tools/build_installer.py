"""Build the standalone Linux installer from an explicit runtime allowlist."""
import base64
import hashlib
import io
import tarfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = [root / n for n in ("install.sh", "compose.yaml", "Dockerfile", ".dockerignore", "requirements.lock", "scripts/phoenix-verify", "tools/local_env.py", "tools/install_config.py", "backend/alembic.ini")]
files += [p for p in (root / "backend").glob("*.py") if not p.name.startswith("test_") and p.name != "devbrowser.py"]
files += list((root / "backend").glob("*.html"))
files += list((root / "backend/migrations").rglob("*.py"))
files += [p for p in (root / "frontend").iterdir() if p.suffix in (".js", ".css", ".png", ".webp")]
data = io.BytesIO()
with tarfile.open(fileobj=data, mode="w:gz") as archive:
    for file in sorted(files):
        archive.add(file, arcname=file.relative_to(root).as_posix(), recursive=False)
payload = data.getvalue()
digest = hashlib.sha256(payload).hexdigest()
header = """#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ ${1:-} == --help ]]; then echo 'Usage: bash phoenix-verify.run.sh [--no-menu]'; exit 0; fi
if [[ ${1:-} != --no-menu && $# -ne 0 || $# -gt 1 ]]; then echo 'Unknown option' >&2; exit 2; fi
[[ $(uname -s) == Linux ]] || { echo 'Linux is required.' >&2; exit 1; }
if (( EUID == 0 )); then dest=/opt/phoenix-verify; else dest="$HOME/.local/share/phoenix-verify"; fi
dest=${PHOENIX_INSTALL_DIR:-$dest}
mkdir -p -- "$(dirname -- "$dest")"
stage=$(mktemp -d -- "$(dirname -- "$dest")/.phoenix-install.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
base64 -d > "$stage/package.tar.gz" <<'PHOENIX_PACKAGE'
"""
tail = """
PHOENIX_PACKAGE
printf '%s  %s\\n' 'DIGEST' "$stage/package.tar.gz" | sha256sum --check --status || { echo 'Incomplete installer.' >&2; exit 1; }
if [[ ! -e "$dest" && ! -L "$dest" ]]; then
  mkdir "$stage/project"
  tar -xzf "$stage/package.tar.gz" -C "$stage/project"
  echo 'DIGEST' > "$stage/project/.phoenix-package"
  mv -Tn -- "$stage/project" "$dest"
fi
if [[ -f "$dest/.phoenix-package" && ( $(cat "$dest/.phoenix-package") =~ ^(292d46a20c8887dd5a5ebfc6809bcb371ce922dbf11c6befca0976e4558cb76f|093309173181dbf98874114e63a53a862d814ed7961d8c9cf187e64554aa7429|b9c556321aebd12fa5ca1e3d3a3f00d0aaad8df1e8687a17d13e6047a8b9ec6c|fc33ff2c950faac8b326a4843ca310964c181e5dccbc6baf5b3624f0aa6c65ab|650b0d95dae1ecdb924e8fe4078dec2c07c3ce2cc54a7a2f80ac1ea327dcb15b|60a2353a04d37ca8530bbfea314150c66abdf729e971da68c522628809258805|86986342cd5af41c23601abc076c8638bd88a5cf255dd4eb3ee4008755668462|bb39096ce380d22217e4c67279713d621558f015fa96e52bf7c41a36ff3f072b|c16fe1b6a93f5668ba9b72cd96f1e20066d5ccc26d717c55b52cb3293aa44130|7159f84bb1a8c422f3510cca9c505620e24a3b9e93264220a6061f206cdef493|d53f7d4c54f6efcb38374812a56f434dd826b2d4d52c7931fd6f9146d4a38dad|9eeece04195ce36bf08a855ef03506b7291e3aa8b43730818b0f1f6a561e3a1f|fae195b75a3d35e9d03a3a3ca1cc4c0d97babba1d2dadb735ec070a973958715|1ea6797a7e3ca07a8f816671659ed30d6017776a5217732371435d1c67a37eac|110589ae41548c6cbb22a4f3d53edd7e3336d0c053e306960d8cf0a9caa43f75|70bff23356987ebd543b3b9dad1365129965c6599ed4db7e54ec99dce531bf66|01908f30841c8b13cd55c2ed3dd12b133f8632a3b9f9308ac58c713fa339f77a|8afbe85a1e9ff376890f648a66667c2c59a7b901a11a5ab9c6aa93eb25e974d1|76eb86b4c8d96f085d0b6ecd8f5816036a0c6974c1abf9ccac362c72a31e87fa|3596b8f2a70a78d6beec5e9ba6dc68b041e61b245e8d3afe548646b74dc779c5|81160e6f1400302771f7c30e4b06d554438c8358096673164f0b6b8334faef99|7562522d924d9852e4b4152b1901143bff3895419993fea87a279c2882154109|203f544d0870ee0b4890047d088a04f524e089edae16629190a4116b36baa393|5f7d2265e7862879ec28ffdf224edd2a2e27e49c77f85a440c6a3109eeeb6e5b|0956cf32ea9b83ec2cf9d897fa5ea864ac3b3e0921f9ca4a1df553c37f8af8a1|161b4f4a5bb4a20042ffc53563e48f48955a82b08fc317033542ab19e887055f|38b2aa1a7b9bd58fac5083b75c3380ba9dfea697f49a61e8e6849c3b83a38d45|692220e141a7e35a633e8e19e936781741df19bb84a49abec3f7ef5cb50f7245|7eb7b8dc6b66059aa56a3d2d483ef009545e25fd19613746ee352e7760c7bd38|bb8887e533128c991079a304404c696fd1ea802fc5b89e239289d85c15e6aef5|970d80b7705b03da767c405b75ad04ccc9c1dc986d42b61e5febdb2820cc3cb6|555cbd7a524c2da85a73f6004ee54200675457458682dc8b0f101338dd913b3b|a128ace7ce9483585beb35a415812aa5d7be9ed8b022c26727a8970574cf47f1|fa89fdc2a98226b50d4b3413bbf42dc3494b83fea15da5ebf2131065281619ae|f06dc97efbf559e5bf692ef41ac0c4003552ae76c7b2ac504a746743ac072152|6c448fb0e1ddd65a2c42649b8c67e4ed9c527ee8daff0421f8e147bee0cf46f8|7e0c62e892bb327c5b1177040a4bb705ef1aa54ca4c0a3e624535940ab230324|42fd2214f9718f1be700587b2297fa126da713e802a80acd7f0594bf8732b067|73c5db623172e0582e9cfd14d1bb0bd217f2c53a8a2dc1aa9e4f47ef706d3fe9|9cd5797bfadf3a1e3d5cafaa45cc0cbc988dfe5766e40849a925b9578ed57447|e961bbc92b85fcb21e046fd84e8bf76b0d0982c34e5306bde69797f467537578|e572729251026da4f849e6ee646b6a8eea90e89f512a1c0b08792681ed00f373|ba3313d73310678977995d2afa73e5151cb0f52ac33a85c244610a7fd6dea9c6|0e8197fbf9f66be96d4a82a7809efa58ebe0c9e1597d4882eaf1c7e552534d63|e63b660834482559e61c0a71ee2aa79ec95363906098f34b0bae71e62b3f0f41|e63bf3f6af3da46cc5e215900ae8160d0e74f003fae39997c04ea96884059df2|064e5d072cb98935f2d1319918ef0e48f6fb0b1ca115c96d29c96f6fbb9d24f9|9036dd7ccc605aea4cd6b1b4113f1fa7d9bbd9d1af877fb5f013a89b79231d68|d08aff7540e134328c872d9281e1e2d35c808269a481b0140630bd0dc000ad6f|c3a739cafd003619f69167d3769a36c3b2b02d8b7a75c7e8664b6871612d2887|aa19efdedb666a4fef970478f009aac620baf371cad368e4018babb6c61906c2|010c7e5d4528ed1f4ca3068d5cc2238c52c1d5aa4ff2ce469ca1d14b36ecde72|1832600bd89f5af19cd882afecd771a322a2f9b301fa788dfba10dcd721c51c7|6a4862b1a43c756f77b49c09015611ef04c49e0849eb96d109ea2501592aa185|9734ce40c6876e6997a612e84c9096ce1e929b6cefeaba270ad77d166c718d2f|d8ef012fb1a71a1198366897aebf1bf84794e9390b3f5608e6439d4ab752c04b|e2ad70429a06c0b2b76e5a83e93eacfe039b2139539863a938665548453d2645)$ || ( ! -e "$dest/.env" && $(cat "$dest/.phoenix-package") =~ ^(5e20e03af138033f300aff4db2070f6451306688ec0b77aeeba43f60c98b9085|c5c75009bde44f84ee005820deb484a333f249d0b4bf7be4f4d512091cea7947)$ ) ) ]]; then
  # Preserve site-specific Compose changes while making verification configurable.
  sed -i 's/^    PV_VERIFY_BOTS: "no"$/    PV_VERIFY_BOTS: ${PV_VERIFY_BOTS:-yes}/' "$dest/compose.yaml"
  # The owner's page lists, downloads and restores the saved backups, so web needs their folder.
  if ! sed -n '/^  web:$/,/^  [a-z]*:$/{/^  worker:$/q;p}' "$dest/compose.yaml" | grep -q '^    volumes:'; then
    sed -i '/^  web:$/{n;s/^    <<: \\*app$/&\\n    volumes:\\n      - backups:\\/srv\\/backups/}' "$dest/compose.yaml"
  fi
  for item in scripts/phoenix-verify backend/bossbot.py backend/gatebot.py backend/nodes.py backend/nodebot.py backend/migrations/versions/node.py backend/migrations/versions/section.py backend/waybot.py backend/gateways.py backend/partner.py backend/perkbot.py backend/perks.py backend/migrations/versions/terms.py backend/migrations/versions/suffix.py tools/install_config.py backend/management.py backend/owner.html frontend/owner.js frontend/reports.js frontend/bots.js frontend/member.js frontend/api.js frontend/receipt.js backend/private.html backend/public.html frontend/brand.webp backend/bots.py backend/archive.py backend/shop.py backend/integrations.py backend/stock.py backend/wui.py backend/naming.py backend/migrations/versions/wui.py backend/migrations/versions/media.py backend/migrations/versions/plan_tunnels.py backend/migrations/versions/resid_events.py backend/resid.py backend/catalog_samples.py backend/migrations/versions/catalog_samples_v1.py backend/migrations/versions/panel_families.py backend/migrations/versions/volume_panels.py backend/resellers.py backend/worker.py backend/salesbot.py backend/adminbot.py backend/chains.py backend/growth.py backend/selling.py backend/migrations/versions/growth.py backend/club.py backend/clubbot.py backend/deskbot.py backend/officebot.py backend/database.py backend/storebot.py backend/carebot.py backend/care.py backend/words.py backend/migrations/versions/office.py backend/migrations/versions/wake.py backend/migrations/versions/care.py backend/migrations/versions/club.py backend/migrations/versions/crypto_rate.py backend/miniapp.html frontend/miniapp.js backend/botemoji.py backend/telegram.py backend/migrations/versions/bot_emoji.py backend/scheduler.py backend/migrate.py backend/live.py backend/bot_selection.py backend/compensate.py frontend/patch.css; do
    tar -xOzf "$stage/package.tar.gz" "$item" > "$stage/update"
    mv -fT -- "$stage/update" "$dest/$item"
  done
  tar -xOzf "$stage/package.tar.gz" backend/access.py > "$stage/access.py"
  mv -fT -- "$stage/access.py" "$dest/backend/access.py"
  tar -xOzf "$stage/package.tar.gz" Dockerfile > "$stage/Dockerfile"
  mv -fT -- "$stage/Dockerfile" "$dest/Dockerfile"
  tar -xOzf "$stage/package.tar.gz" install.sh > "$stage/install.sh"
  mv -fT -- "$stage/install.sh" "$dest/install.sh"
  echo 'DIGEST' > "$dest/.phoenix-package"
fi
if [[ ! -f "$dest/.phoenix-package" || $(cat "$dest/.phoenix-package") != 'DIGEST' ]]; then
  echo 'The destination contains another installation. Choose an empty PHOENIX_INSTALL_DIR or update the existing checkout.' >&2
  exit 1
fi
if [[ -t 1 && -r /dev/tty ]] && ( : </dev/tty ) 2>/dev/null; then
  bash "$dest/install.sh" "$@" </dev/tty
else
  bash "$dest/install.sh" --no-menu
fi
"""
# Unchanged since the first installer; one that changes has to move to the update list.
SAME = {f"backend/{n}.py" for n in "drafts legacy providers recovery retention webhooks".split()} | {
    f"backend/migrations/versions/{n}.py" for n in "bots crisis finance initial otp provider reauth shop stock worker".split()}
# An update copies the files named above one by one, so a new one that is not named would be left out.
named = set(tail.split("for item in ")[1].split("; do")[0].split()) | {"backend/access.py"}
left = {f.relative_to(root).as_posix() for f in files if "backend/migrations/versions" in f.as_posix() or f.parent == root / "backend"} - named - SAME - {"backend/alembic.ini"}
if left:
    raise SystemExit("Name these in the update list: " + " ".join(sorted(left)))
out = root / "dist/phoenix-verify.run.sh"
out.parent.mkdir(exist_ok=True)
out.write_bytes(header.encode() + base64.encodebytes(payload) + tail.lstrip("\n").replace("DIGEST", digest).encode())
print(out)
