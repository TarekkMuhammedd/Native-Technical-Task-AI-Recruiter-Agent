import json
from pathlib import Path

HOOKS = {
    "Led the migration of month-end close from Excel to SAP, cutting close time from 8 to 5 days":
        "your Excel-to-SAP month-end close migration",
    "Worked on the statutory audit of a listed FMCG group":
        "your statutory audit work on a listed FMCG group",
    "Volunteers as a finance mentor for fresh graduates":
        "that you mentor fresh graduates in finance",
    "Recently completed the CMA Part 2 exam": "that you recently completed CMA Part 2",
    "Automated bank reconciliations using Power Query":
        "your bank reconciliation automation with Power Query",
    "Took part in an IFRS 16 implementation project": "your work on an IFRS 16 implementation",
    "Posted about preparing for the CPA exam while working full time":
        "your post about preparing for the CPA exam",
    "Posted about her experience preparing for the CPA exam":
        "your post about preparing for the CPA exam",
    "Supported a VAT compliance review across three entities":
        "your VAT compliance review across three entities",
    "Trained a team of four junior accountants": "that you trained four junior accountants",
    "Built a cash-flow forecasting model for the treasury team":
        "your cash-flow forecasting model for treasury",
}

path = Path("samples/profiles.json")
profiles = json.loads(path.read_text(encoding="utf-8"))
hit = 0
for p in profiles:
    p["detail_hook"] = HOOKS.get(p["notable_detail"], "")
    hit += bool(p["detail_hook"])
path.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Added detail hooks to {hit} of {len(profiles)} profiles")