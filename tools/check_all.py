"""Run test files in separate processes to isolate environment and database settings."""

import os, subprocess, sys, shutil
from pathlib import Path

for name in tuple(os.environ):
    if name.startswith("PV_") and name != "PV_TEST_URL":
        os.environ.pop(name)
root = Path(__file__).resolve().parents[1]
for script in (
    "tools/check_baseline.py",
    "backend/test_gate.py",
    "backend/test_extra.py",
    "backend/test_ops.py",
    "backend/test_shop.py",
    "backend/test_growth.py",
    "backend/test_club.py",
    "backend/test_perks.py",
    "backend/test_gateways.py",
    "backend/test_ways.py",
    "backend/test_panel_catalog.py",
):
    subprocess.run([sys.executable, script], cwd=root, check=True)
if not os.getenv("PV_TEST_URL"):
    print("آزمون خرید با SQLite اجرا شد. رقابت PostgreSQL به PV_TEST_URL نیاز دارد.")
if "--browser" in sys.argv:
    subprocess.run(
        [shutil.which("node") or "node", "tools/browser.cjs"],
        cwd=root,
        check=True,
        env={**os.environ, "PYTHON": sys.executable},
    )
