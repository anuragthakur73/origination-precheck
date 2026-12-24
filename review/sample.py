# A made-up book of 300 sanctioned home loans at the fictional Demo Bank, with planted exceptions (ADR-027).
# The key (what each loan should show) is written here from the policy TEXT with this file's own arithmetic; it never
# calls the engine, so a test can set the two against each other. Same author as the review, so it is a check of the
# code, not evidence that real books look like this. The number and place of the exceptions are invented.
import datetime, json, pathlib, random
from precheck.schema import LoanFile
from review.book import to_row, write

HERE = pathlib.Path(__file__).resolve().parent / "data"
V11, V12 = datetime.date(2027, 1, 1), datetime.date(2027, 4, 1)
START, END = datetime.date(2026, 12, 1), datetime.date(2027, 6, 30)
BRANCHES = ["Andheri", "Baner", "Dwarka", "Gomti Nagar", "Indiranagar", "Jayanagar", "Kothrud", "Lajpat Nagar",
            "Navrangpura", "Salt Lake", "T Nagar", "Vashi"]
LATE = ("Kothrud", "Dwarka", "Salt Lake")              # planted: these went on using the policy that had ended
RCH = "regional_credit_head"
DOCS = ["application_photo", "kyc", "bank_statement_6m", "existing_loan_statements", "title_chain", "sanctioned_plan",
        "encumbrance_certificate", "sale_agreement", "payment_receipts", "occupancy_certificate"]
SAL_DOCS, SE_DOCS = ["salary_slips_3m", "form16_or_itr_2y"], ["itr_2y", "financials_2y_ca", "business_proof"]
# kind of plant -> how many
PLAN = {"late_value": 9, "late_income": 3, "ltv_high": 3, "foir_far": 3, "foir_unrecorded": 5, "score_unrecorded": 3,
        "wrong_approver": 3, "document_missing": 6, "not_needed": 2, "deviation_right": 14}

def emi(p, rate, n):
    r = rate / 1200
    return p * r / (1 - (1 + r) ** -n)

def foir_cap(income):                                   # DB-HL-011
    return 50 if income <= 50_000 else 55 if income <= 100_000 else 60 if income <= 200_000 else 65

def ltv_cap(amount):                                    # DB-HL-009
    return 90 if amount <= 3_000_000 else 80 if amount <= 7_500_000 else 75

def _day(rnd, a, b):
    return a + datetime.timedelta(days=rnd.randrange((b - a).days + 1))

def _income_for(rnd, amount, rate, n, other, lo, hi):
    """A monthly income that puts FOIR lo..hi points from the cap (negative = inside), away from an income band edge."""
    e = emi(amount, rate, n) + other
    for _ in range(4000):
        inc = rnd.randrange(30_000, 700_000, 500)
        gap = 100 * e / inc - foir_cap(inc)
        if lo <= gap <= hi:
            return inc
    return None

def _loan(rnd, i, kind):
    while True:                                         # some amounts have no income that fits (a gap at a band edge)
        got = _try(rnd, i, kind)
        if got:
            return got

def _try(rnd, i, kind):
    late = kind.startswith("late")
    branch = rnd.choice(LATE if late else BRANCHES)
    when = (_day(rnd, V11, V11 + datetime.timedelta(days=75)) if kind == "late_value" else
            _day(rnd, V12, V12 + datetime.timedelta(days=60)) if kind == "late_income" else _day(rnd, START, END))
    amount, n = rnd.randrange(1_500_000, 9_500_000, 50_000), rnd.choice([180, 216, 240])
    rate, other = rnd.choice([8.25, 8.4, 8.5, 8.75]), rnd.choice([0, 0, 6_000, 9_500, 14_000])
    cap = ltv_cap(amount)
    # value: the lower of cost and valuer's value from v1.1; the cost alone before it (DB-HL-009)
    base = -(-amount * 100 // rnd.randrange(cap - 22, cap - 3)) // 1000 * 1000
    if base <= 1_000_000:
        base = 1_100_000
    cost, value = base, round(base * rnd.uniform(1.0, 1.08) / 1000) * 1000
    if kind == "late_value":                            # fine on the cost, over the cap on the valuer's lower value
        cost = -(-amount * 100 // (cap - 1)) // 1000 * 1000 + 1000
        value = int(cost * rnd.uniform(0.86, 0.94)) // 1000 * 1000
    if kind == "ltv_high":
        cost = amount * 100 // (cap + rnd.randrange(3, 7)); value = int(cost * 1.02)
    gap = {"foir_far": (6.5, 14), "foir_unrecorded": (1, 4), "wrong_approver": (1, 4), "deviation_right": (1, 4)}
    dev_by_score = kind == "score_unrecorded" or (kind == "deviation_right" and rnd.random() < .4)
    lo, hi = (-18, -4) if dev_by_score else gap.get(kind, (-18, -4))
    income = _income_for(rnd, amount, rate, n, other, lo, hi)
    if income is None:
        return None
    score = rnd.randrange(681, 699) if dev_by_score else rnd.randrange(712, 830)
    a = {"role": "primary", "constitution": "individual", "age": rnd.randrange(27, 43), "pension_earning": False,
         "credit_score": score, "existing_emis": other, "card_outstanding": 0}
    self_emp = kind == "late_income" or (kind in ("clean", "document_missing") and rnd.random() < .3)
    if self_emp:
        annual = max(income * 12, 420_000)
        prev = int(annual * rnd.uniform(.84, .97))
        a |= {"type": "self_employed_non_professional", "annual_income_itr": annual, "business_vintage_years": rnd.randrange(4, 18),
              "itr_years": 3, "previous_itr_income": prev, "pension_earning": None}
        if kind == "late_income":
            # DB-HL-041 (from v1.2): the latest year is over 30% above the year before -> the average of three years counts
            prev, third = int(annual * .52), int(annual * .48)
            a |= {"previous_itr_income": prev, "third_itr_income": third}
            avg = (annual + prev + third) / 36
            g = 100 * (emi(amount, rate, n) + other) / avg - foir_cap(avg)
            assert g > 5.5, "must be beyond the 5-point deviation"
    else:
        a |= {"type": "salaried", "net_monthly_income": income, "total_experience_years": rnd.randrange(4, 18),
              "current_employer_months": rnd.randrange(10, 120)}
    docs = DOCS + (SE_DOCS if self_emp else SAL_DOCS)
    key, recorded, by = {"outcome": "in_order", "rules": []}, [], "sanctioning_authority"
    dev = "DB-HL-007" if dev_by_score else "DB-HL-011"
    if kind == "late_value":
        key = {"outcome": "outside_policy", "rules": ["DB-HL-009"], "earlier": "1.0.0"}
    elif kind == "late_income":
        key = {"outcome": "outside_policy", "rules": ["DB-HL-011"], "earlier": "1.1.0"}
    elif kind in ("ltv_high", "foir_far"):
        key = {"outcome": "outside_policy", "rules": ["DB-HL-009" if kind == "ltv_high" else "DB-HL-011"]}
    elif kind.endswith("_unrecorded"):
        key = {"outcome": "deviation_not_recorded", "rules": [dev]}
    elif kind == "wrong_approver":
        key, recorded, by = {"outcome": "wrong_approver", "rules": ["DB-HL-030"]}, [dev], "branch_head"
    elif kind == "deviation_right":
        recorded, by = [dev], RCH
    elif kind == "not_needed":
        key, recorded, by = {"outcome": "record_mismatch", "rules": ["DB-HL-011"]}, ["DB-HL-011"], RCH
    elif kind == "document_missing":
        gone = rnd.choice(["encumbrance_certificate", "title_chain", "bank_statement_6m"])
        docs = [d for d in docs if d != gone]
        key = {"outcome": "cannot_verify", "rules": ["DB-HL-024"]}
    f = LoanFile.model_validate({
        "file_id": f"HL{i:04d}", "product": "home_loan", "as_on": when,
        "loan": {"amount": amount, "tenure_months": n, "rate_pa": rate, "purpose": "purchase_resale"}, "applicants": [a],
        "property": {"type": "residential_flat", "cost": cost, "stamp_duty_registration": round(cost * .06),
                     "building_age_years": rnd.randrange(1, 18), "residual_life_years": rnd.randrange(38, 56), "market_value": value,
                     "valuation_report": True, "legal_report": True, "approved_plan_oc": True, "under_construction": False,
                     "colony_authorised": True},
        "documents": docs})
    return to_row(f, branch, recorded, by), {"planted": kind, **key}

def build(seed: int = 27, total: int = 300) -> tuple[str, dict]:
    rnd = random.Random(seed)
    kinds = [k for k, c in PLAN.items() for _ in range(c)]
    kinds += ["clean"] * (total - len(kinds))
    rnd.shuffle(kinds)
    rows, key = [], {}
    for i, k in enumerate(kinds, 1):
        row, answer = _loan(rnd, i, k)
        rows.append(row)
        key[row["loan_ref"]] = answer
    return write(rows), key

def main():
    HERE.mkdir(exist_ok=True)
    text, key = build()
    (HERE / "sample_book.csv").write_text(text, encoding="utf-8", newline="\n")
    (HERE / "sample_key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")

if __name__ == "__main__":
    main()
