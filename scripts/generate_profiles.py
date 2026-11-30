import json
import random
from pathlib import Path

rng = random.Random(7)

FIRST = ["Ahmed", "Mohamed", "Mahmoud", "Omar", "Youssef", "Karim", "Hassan", "Mostafa",
         "Ali", "Khaled", "Sara", "Mariam", "Nour", "Hana", "Salma", "Dina", "Yasmin",
         "Rana", "Heba", "Nada", "Tamer", "Amr", "Mona", "Aya"]
LAST = ["Hassan", "Ibrahim", "Mansour", "El-Sayed", "Fawzy", "Abdelrahman", "Gamal",
        "Soliman", "Farouk", "Naguib", "Zaki", "Shehata", "Mostafa", "Kamel", "Samir",
        "Abdallah", "Fahmy", "Lotfy", "Hegazy", "Radwan"]

BIG4 = ["Deloitte Egypt", "PwC Middle East", "EY Egypt", "KPMG Hazem Hassan"]
FMCG = ["Juhayna Food Industries", "Edita Food Industries", "Unilever Mashreq", "Nestle Egypt"]
BANKS = ["Commercial International Bank (CIB)", "Banque Misr", "National Bank of Egypt", "QNB Egypt"]
OTHER = ["Orascom Construction", "Telecom Egypt", "Elsewedy Electric", "a local trading company"]
CLIENT = "Delta Foods"  # fictional client, used to test exclusions

ACC_DEGREES = ["B.Com in Accounting, Cairo University", "B.Com in Accounting, Ain Shams University",
               "B.Com in Accounting, AUC", "B.Com in Accounting, Helwan University"]
OTHER_DEGREES = ["B.Sc. Mechanical Engineering, Cairo University",
                 "B.A. Marketing, MSA University", "B.Sc. Information Systems, Ain Shams University"]

SKILLS = ["IFRS", "Financial Reporting", "Month-end Close", "Account Reconciliation",
          "Accounts Payable", "Budgeting", "Egyptian Tax Law", "Excel", "Internal Audit",
          "Cost Accounting", "Payroll"]
ERPS = ["SAP", "Oracle ERP", "Microsoft Dynamics"]

DETAILS = [
    "Led the migration of month-end close from Excel to SAP, cutting close time from 8 to 5 days",
    "Worked on the statutory audit of a listed FMCG group",
    "Volunteers as a finance mentor for fresh graduates",
    "Recently completed the CMA Part 2 exam",
    "Automated bank reconciliations using Power Query",
    "Took part in an IFRS 16 implementation project",
    "Posted about preparing for the CPA exam while working full time",
    "Supported a VAT compliance review across three entities",
    "Trained a team of four junior accountants",
    "Built a cash-flow forecasting model for the treasury team",
]


def pick_name(used):
    while True:
        n = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        if n not in used:
            used.add(n)
            return n


def make(tier, used):
    name = pick_name(used)
    loc = "Cairo, Egypt"
    edu = rng.choice(ACC_DEGREES)
    certs, erp = [], []
    if tier == "strong":
        yrs = rng.randint(4, 6)
        title, comp = rng.choice([
            ("Senior Auditor", rng.choice(BIG4)),
            ("Senior Associate, Audit", rng.choice(BIG4)),
            ("Senior Accountant", rng.choice(FMCG)),
            ("Financial Accountant", rng.choice(BANKS)),
        ])
        certs = [rng.choice(["CPA", "CMA", "CPA", "ACCA (in progress)"])]
        erp = [rng.choice(ERPS)]
    elif tier == "medium":
        yrs = rng.choice([4, 5, 5, 6])
        title, comp = rng.choice([
            ("Accountant", rng.choice(OTHER)),
            ("Senior Accountant", rng.choice(OTHER)),
            ("Financial Accountant", rng.choice(FMCG + BANKS)),
        ])
        certs = rng.choice([[], [], ["CMA (in progress)"]])
        erp = rng.choice([[], [rng.choice(ERPS)]])
    elif tier == "junior":
        yrs = rng.randint(1, 2)
        title, comp = "Junior Accountant", rng.choice(OTHER + FMCG)
        erp = rng.choice([[], ["Excel-based"]])
    elif tier == "wrong_field":
        yrs = rng.randint(4, 6)
        title, comp = rng.choice([("Project Coordinator", rng.choice(OTHER)),
                                  ("Marketing Specialist", rng.choice(FMCG))])
        edu = rng.choice(OTHER_DEGREES)
    elif tier == "wrong_city":
        yrs = rng.randint(4, 6)
        title, comp = "Senior Accountant", rng.choice(FMCG + BANKS)
        loc = rng.choice(["Alexandria, Egypt", "Mansoura, Egypt"])
        certs = [rng.choice(["CPA", "CMA"])]
        erp = [rng.choice(ERPS)]
    elif tier == "client":
        yrs = rng.randint(4, 6)
        title, comp = "Senior Accountant", CLIENT
        certs = ["CMA"]
        erp = ["SAP"]
    else:
        raise ValueError(tier)

    skills = rng.sample(SKILLS, 4) + erp
    headline = f"{title} at {comp}" + (f" | {certs[0]}" if certs else "")
    return {
        "id": "", "name": name, "headline": headline, "current_title": title,
        "current_company": comp, "years_experience": yrs, "location": loc,
        "education": edu, "skills": skills, "certifications": certs,
        "notable_detail": rng.choice(DETAILS),
    }


# 34 profiles: 12 strong, 10 medium, 4 junior, 3 wrong field, 3 wrong city, 2 client
PLAN = (["strong"] * 12 + ["medium"] * 10 + ["junior"] * 4 +
        ["wrong_field"] * 3 + ["wrong_city"] * 3 + ["client"] * 2)

used = set()
profiles = [make(t, used) for t in PLAN]
rng.shuffle(profiles)
for i, p in enumerate(profiles, 1):
    p["id"] = f"p{i:03d}"

Path("samples").mkdir(exist_ok=True)
Path("samples/profiles.json").write_text(
    json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved {len(profiles)} synthetic profiles to samples/profiles.json")