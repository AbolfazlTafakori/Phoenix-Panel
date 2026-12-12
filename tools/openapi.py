import json, os, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
os.environ["DATABASE_URL"] = "sqlite://"
import access

spec = access.app.openapi()
(root / "docs/online-api.json").write_text(
    json.dumps(spec, indent=2, ensure_ascii=False), "utf8"
)
print(len(spec["paths"]))
