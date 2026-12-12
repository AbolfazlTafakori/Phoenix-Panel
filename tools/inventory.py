"""Trace original definitions without claiming complete workflow coverage."""
import csv
from pathlib import Path
path=Path(__file__).resolve().parents[1]/"docs/ui-inventory.csv"
with path.open(encoding="utf-8-sig") as file:
    rows=list(csv.DictReader(file))
assert len(rows)==154

def mapping(row):
    area,name=row["area"],row["entry"]
    if area=="telegram-simulator" or name in {"reset","encryptPanel","unlockPanel","tgChatGo","tgExport"}:
        return "reference/"+row["source"],"check_baseline.py","dev-only"
    if name in {"deleteType","editType","undo","rollback","delSnap","clean","tgRevert","tgGuide","pick","addFAQ","removeFAQ","findAny","tgPersonal","openList","deleteUser","primaryCard","snapshot","quick","import","byPerson","allPeople","resetList","deleteRes","deletePlan","queue","finTab","catalogTab","drawer","faqToggle","notifications","lessonDelete","testSync","sync"}:
        return "docs/online-status.md","—","pending"
    if area=="presentation" or area=="navigation":
        return ("frontend/reports.js" if name=="plotStyle" else "frontend/receipt.js" if name=="removeImage" else "backend/public.html" if name in {"authTab","help","terms"} else "backend/private.html"),"browser.cjs (U01)","ui-only"
    if area=="api-client":
        return "frontend/api.js","browser.cjs","replaced"
    if area in ("auth","membership"):
        return "backend/access.py","test_gate.py","replaced"
    if area in ("payments","fulfillment","checkout","orders-services","orders","renew","plans","customer","hub","landing"):
        return "backend/shop.py + frontend/member.js","test_shop.py + browser.cjs","replaced" if area in ("payments","fulfillment","landing","orders") else "partial"
    if area in ("reports","admin"):
        return "backend/management.py + frontend/reports.js","test_extra.py + browser.cjs","partial"
    if area in ("members","readonly-preview","users","lists","lists-exports"):
        return "backend/access.py + management.py + stock.py","test_extra.py + test_gate.py","partial"
    if area=="backup":
        return "backend/archive.py + worker.py","test_ops.py","partial"
    if area=="notifications-bot":
        return "backend/access.py + worker.py + frontend/member.js","test_gate.py + test_ops.py","partial"
    if area=="telegram":
        return "backend/bots.py + frontend/bots.js","test_gate.py + test_ops.py","partial"
    if area=="crisis":
        return "backend/compensate.py + shop.py","test_shop.py","partial"
    if area=="profile":
        return "backend/management.py + frontend/member.js","A03 (ناقص)","partial"
    if area in ("tutorials","lessons"):
        return "backend/shop.py + frontend/member.js + owner.js","test_extra.py (پیش‌نویس)","partial"
    if area=="automation":
        return "backend/stock.py + scheduler.py","test_shop.py + test_ops.py","partial"
    return "backend/shop.py + frontend/owner.js","test_shop.py (مرتبط)","partial"

for row in rows:
    row["implementation"],row["test"],row["status"]=mapping(row)
with path.open("w",encoding="utf8",newline="") as file:
    writer=csv.DictWriter(file,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
