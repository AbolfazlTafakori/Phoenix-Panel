import os, secrets, subprocess, base64, sys
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
env = {
    **os.environ,
    "POSTGRES_PASSWORD": secrets.token_hex(32),
    "PV_RUNTIME_PASSWORD": secrets.token_hex(32),
    "PV_TOTP": "",
    "PV_SCHEDULE": "",
}
for name in ("PV_KEY", "PV_BACKUP_KEY", "PV_BOT_KEY"):
    env[name] = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
with TemporaryDirectory() as folder:
    override = Path(folder) / "test.yaml"
    override.write_text("services:\n  web:\n    ports: !reset []\n", "utf8")
    cmd = [
        "docker",
        "compose",
        "-p",
        "pvtest" + secrets.token_hex(6),
        "-f",
        str(root / "compose.yaml"),
        "-f",
        str(override),
    ]

    def run(*args, source=None):
        subprocess.run(
            [*cmd, *args], cwd=root, env=env, input=source, text=True, check=True
        )

    try:
        run("up", "--build", "--wait", "--wait-timeout", "120")
        run(
            "exec",
            "-T",
            "web",
            "python",
            "-",
            source="""from database import conn
from sqlalchemy.exc import ProgrammingError
with conn() as c:
    assert c.execute("SELECT current_user").fetchone()[0]=="phoenix_runtime"
    assert not c.execute("SELECT has_table_privilege(current_user,'ledger','UPDATE')").fetchone()[0]
    assert not c.execute("SELECT has_schema_privilege(current_user,'public','CREATE')").fetchone()[0]
with conn(True) as c:
    c.execute("INSERT INTO audit VALUES('restart-test',NULL,'test','test',1)")
""",
        )
        run("restart", "web", "worker")
        run("up", "--wait", "--wait-timeout", "120")
        run(
            "exec",
            "-T",
            "web",
            "python",
            "-",
            source="""from database import conn
import json,urllib.request
with conn() as c:
    assert c.execute("SELECT action FROM audit WHERE id='restart-test'").fetchone()[0]=="test"
assert json.load(urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=10))["ok"]
print("PASS runtime permissions, migration, web readiness, worker restart and persistent audit")
""",
        )
    finally:
        run("down", "--volumes")
