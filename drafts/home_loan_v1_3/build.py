# run: python -m drafts.home_loan_v1_3.build     Writes files/T*.json and README.md: 15 test files for the DRAFT home loan policy v1.3 (31 Dec 2026).
# Reviewed by Anurag on 31 Dec 2026 (reviews.csv); the policy itself is still a draft. Nothing in the service or the evals reads this folder. When v1.3 is approved, stage 3 of the build plan moves them to golden/.
#
# file        the loan file, valid under today's schema          new_facts   what v1.3 needs and the schema cannot hold yet
# expected    written BY HAND from the draft policy text         numbers     worked out here from the policy text, not by the engine, so a reviewer can check them
# today       what the present engine says on the same file under v1.2 (test_drafts_v1_3.py runs it again)
import csv, json, math, pathlib
from decimal import Decimal as D, ROUND_HALF_UP
from golden.build import HL_BASE, HL_DOCS, merge

HERE = pathlib.Path(__file__).parent
AS_ON = "2027-05-15"
BCM, RCH, HOCC = "Branch Credit Manager", "Regional Credit Head", "Head Office Credit Committee"
SANCTION, DEVIATION, REFER, DECLINE = "sanction", "sanction with deviation", "refer", "decline"
LTV = ((3000000, 90), (7500000, 80), (None, 75))                                # DB-HL-009
FOIR = ((50000, 50), (100000, 55), (200000, 60), (None, 65))                    # DB-HL-011

def band(bands, x):
    return next(v for top, v in bands if top is None or x <= top)

def exact_emi(p, rate, n):
    r = D(str(rate)) / 1200
    return D(p) * r * (1 + r) ** n / ((1 + r) ** n - 1)

emi = lambda p, rate, n: math.ceil(exact_emi(p, rate, n))                       # DB-HL-047: up to the next rupee
pct = lambda a, b: str((D(100) * D(a) / D(b)).quantize(D("0.01"), ROUND_HALF_UP))
down = lambda x: int(x) // 1000 * 1000

def highest(nmi, other, value, rate, n, extra=0):
    """The highest amount from income and from LTV, each rounded down to Rs 1,000 (DB-HL-047). extra: the FOIR points a deviation allows."""
    room = D(nmi) * (band(FOIR, nmi) + extra) / 100 - other
    income = down(room / exact_emi(1, rate, n))
    ltv = max(down(min(D(top or 10**12), D(value) * c / 100)) for top, c in LTV)
    return {"from_income": income, "from_ltv": ltv, "highest_amount": min(income, ltv, 100000000)}

def numbers(f, nmi, deviations=()):
    l, p = f["loan"], f["property"]
    values = [v for v in (p.get("cost"), p.get("market_value")) if v]
    other = sum((a.get("existing_emis") or 0) + D(a.get("card_outstanding") or 0) * 5 / 100 for a in f["applicants"])
    out = {}
    e = emi(l["amount"], l["rate_pa"], l["tenure_months"]); out["emi"] = e
    if nmi:
        out |= {"nmi": nmi, "foir_pct": pct(e + other, nmi), "foir_limit_pct": band(FOIR, nmi)}
    if p.get("market_value"):
        v = min(values); out |= {"property_value": v, "ltv_pct": pct(l["amount"], v), "ltv_limit_pct": band(LTV, l["amount"])}
        if nmi:
            out |= highest(nmi, other, v, l["rate_pa"], l["tenure_months"])
            if "DB-HL-011" in deviations:                                       # 5 points more (DB-HL-030)
                out["highest_with_foir_deviation"] = highest(nmi, other, v, l["rate_pa"], l["tenure_months"], 5)["highest_amount"]
    if nmi:
        out["rate_rise"] = [{"points": k, "emi": (x := emi(l["amount"], l["rate_pa"] + k, l["tenure_months"])), "foir_pct": pct(x + other, nmi)} for k in (1, 2)]
    return out

SAL = {**HL_BASE["applicants"][0], "net_monthly_income": 60000, "existing_emis": 0}
SE = {"role": "primary", "type": "self_employed_non_professional", "constitution": "individual", "age": 40, "annual_income_itr": 1500000,
      "previous_itr_income": 1200000, "business_vintage_years": 8, "itr_years": 2, "credit_score": 760, "existing_emis": 0, "card_outstanding": 0}
SE_DOCS = [d for d in HL_DOCS if d not in ("salary_slips_3m", "form16_or_itr_2y")] + ["itr_2y", "financials_2y_ca", "business_proof"]
FLAT = {"cost": 4000000, "stamp_duty_registration": 280000, "market_value": 4100000}
BASE = merge(HL_BASE, {"as_on": AS_ON, "loan": {"amount": 2800000, "tenure_months": 240, "rate_pa": 7.85}, "applicants": [SAL], "property": FLAT})
SIXTY = {"cost": 6000000, "stamp_duty_registration": 420000, "market_value": 6100000}
KYC = {"pan_or_form_60": True, "identity_document": "passport", "shows_date_of_birth": True, "shows_current_address": True}
OLD = lambda months: {**KYC, "shows_current_address": False, "address_proof": {"type": "utility_bill", "age_months": months}}

def want(result, recommendation, *, needs=(), notes=(), deviations=(), authority=None, reasons=(), why):
    return {"file_result": result, "recommendation": recommendation, "needed": [dict(zip(("paper", "rule", "who_must_act"), n)) for n in needs],
            "observations": list(notes), "deviations": list(deviations), "authority": authority, "decline_reasons": list(reasons), "why": why}

NONE = "none: the file is not complete"
C = [   # id, title, changes, new facts, NMI (None = not settled), expected
    ("T01", "Self-employed, income up from Rs 12 lakh to Rs 16 lakh, two tax returns",
     {"loan": {"amount": 4000000, "rate_pa": 7.95}, "property": SIXTY, "applicants": [merge(SE, {"annual_income_itr": 1600000})], "documents": SE_DOCS},
     {}, None, want("incomplete", NONE, needs=[("Tax return of the third year", "DB-HL-024", "customer")],
                    why="Income rose 33.33%, more than 30%, so the average of three returns is needed (DB-HL-041).")),
    ("T02", "Self-employed, income up from Rs 12 lakh to Rs 15 lakh, two tax returns",
     {"loan": {"amount": 4000000, "rate_pa": 7.95}, "property": SIXTY, "applicants": [SE], "documents": SE_DOCS},
     {}, 125000, want("complete", SANCTION, authority=RCH, why="Income rose 25%, within 30%: the latest return divided by 12 is used and no third return is asked for.")),
    ("T03", "Passport shows an old address; electricity bill is 1 month old", {}, {"kyc": [OLD(1)]}, 60000,
     want("complete with observations", SANCTION, authority=BCM,
          notes=["An identity document with the current address is due within 3 months (DB-HL-042)"],
          why="A utility bill less than 2 months old is accepted for now. The officer clears the observation first.")),
    ("T04", "Passport shows an old address; electricity bill is 3 months old", {}, {"kyc": [OLD(3)]}, 60000,
     want("incomplete", NONE, needs=[("Newer address proof", "DB-HL-042", "customer")], why="The bill is not less than 2 months old.")),
    ("T05", "Takeover from another lender; its list of original property documents is missing",
     {"loan": {"amount": 3500000, "purpose": "takeover"}, "applicants": [merge(SAL, {"net_monthly_income": 120000, "existing_emis": 28000})],
      "property": {**SIXTY, "cost": None, "stamp_duty_registration": None}, "documents": HL_DOCS + ["takeover_loan_statement"]},
     {"documents": ["takeover_sanction_letter"], "months_since_first_disbursement": 40}, 120000,
     want("incomplete", NONE, needs=[("Existing lender's list of the original documents it holds", "DB-HL-043", "customer")],
          why="There is no agreement value on a takeover, so LTV uses the valuer's market value (DB-HL-009).")),
    ("T06", "Customer's papers complete; valuation report missing", {"property": {**FLAT, "market_value": None, "valuation_report": False}}, {}, 60000,
     want("incomplete", NONE, needs=[("Valuation report", "DB-HL-044", "bank")], why="The bank orders this report. The customer is not asked for anything.")),
    ("T07", "No PAN and no Form 60", {}, {"kyc": [{**KYC, "pan_or_form_60": False}]}, 60000,
     want("incomplete", NONE, needs=[("PAN, or Form 60 where there is no PAN", "DB-HL-042", "customer")], why="Every other paper is in.")),
    ("T08", "Renovation of a house Demo Bank has not financed; no certified cost estimate",
     {"loan": {"amount": 1000000, "tenure_months": 120, "purpose": "repair_renovation"}, "property": {**FLAT, "cost": None, "stamp_duty_registration": None}},
     {"financed_by_demo_bank_before": False}, 60000,
     want("incomplete", NONE, needs=[("Cost estimate certified by an engineer or architect", "DB-HL-024", "customer")],
          why="v1.3 asks for the estimate on every such loan, not only where Demo Bank financed the house.")),
    ("T09", "Rs 28 lakh, everything in order", {}, {}, 60000, want("complete", SANCTION, authority=BCM, why="Up to Rs 30 lakh with no deviation (DB-HL-045).")),
    ("T10", "Rs 28 lakh with a FOIR deviation", {"applicants": [merge(SAL, {"net_monthly_income": 50000, "existing_emis": 3500})]}, {}, 50000,
     want("complete", DEVIATION, deviations=["DB-HL-011"], authority=RCH,
          why="FOIR is above 50% but within the 5 points allowed. Strength: LTV is 20 points below its limit. Any deviation goes to the Regional Credit Head or above.")),
    ("T11", "Rs 1.8 crore with one deviation",
     {"loan": {"amount": 18000000}, "applicants": [merge(SAL, {"net_monthly_income": 300000, "existing_emis": 50000})],
      "property": {"cost": 28000000, "stamp_duty_registration": 1960000, "market_value": 28500000}}, {}, 300000,
     want("complete", DEVIATION, deviations=["DB-HL-011"], authority=HOCC,
          why="Above Rs 1.5 crore, so the committee decides the deviation and the sanction together. Strength: LTV is more than 10 points below its limit.")),
    ("T12", "Father 57 with a pension and an earning son 29, 25 years",
     {"loan": {"amount": 4000000, "tenure_months": 300, "rate_pa": 8.5}, "property": SIXTY, "documents": HL_DOCS + ["pension_proof"],
      "applicants": [merge(SAL, {"age": 57, "pension_earning": True, "net_monthly_income": 90000, "total_experience_years": 33, "current_employer_months": 300}),
                     {**SAL, "role": "co_applicant", "relationship": "son", "co_owner": False, "income_counted": True, "age": 29, "net_monthly_income": 60000,
                      "total_experience_years": 6, "current_employer_months": 30, "credit_score": 750}]}, {}, 150000,
     want("complete", SANCTION, authority=RCH, why="The son's age counts in both the check and the calculator: 300 months, he is 54 at the end. Today the calculator cuts it to 156 months.")),
    ("T13", "An EMI that is rounded down today", {"loan": {"amount": 2600000}}, {}, 60000,
     want("complete", SANCTION, authority=BCM, why="The exact EMI is not a whole rupee and today's calculator rounds it down. It must equal the Key Facts Statement, which rounds up.")),
    ("T14", "March salary slip and bank credit differ, and nobody has settled it", {},
     {"salary": [{"month": "2027-02", "slip": 60000, "credit": 60000}, {"month": "2027-03", "slip": 60000, "credit": 57000}, {"month": "2027-04", "slip": 60000, "credit": 60000}]}, None,
     want("complete with observations", REFER, notes=["March: slip Rs 60,000, bank credit Rs 57,000 (DB-HL-040)"],
          why="No income figure, so no calculated amount. No amount can be sanctioned; it goes back to the officer to settle the difference.")),
    ("T15", "Rs 70 lakh on Rs 80 lakh, and a loan settled 20 months ago",
     {"loan": {"amount": 7000000}, "applicants": [merge(SAL, {"net_monthly_income": 150000})],
      "property": {"cost": 8000000, "stamp_duty_registration": 560000, "market_value": 8200000}}, {"bureau": [{"settled_months_ago": 20}]}, 150000,
     want("complete", DECLINE, authority=RCH, reasons=[
         {"rule": "DB-HL-009", "text": "The loan asked for is 87.50% of the property value. The limit for this amount is 80%.", "can_correct": True, "how": "Ask for Rs 64,00,000 or less."},
         {"rule": "DB-HL-038", "text": "A loan was settled within the last 36 months.", "can_correct": False, "how": "This clears with time: 36 months after the settlement."}],
          why="A second person reviews the decline before the letter goes out. Sanctioning it anyway would need the committee.")),
]

def files():
    from precheck.engine import run
    from precheck.rules import SnapshotRules
    from precheck.schema import LoanFile
    reviews = {r["test_id"]: r for r in csv.DictReader((HERE / "reviews.csv").open(encoding="utf-8"))} if (HERE / "reviews.csv").exists() else {}
    for tid, title, over, new, nmi, exp in C:
        f = merge(BASE, over); f["file_id"] = tid
        r = run(LoanFile.model_validate(f), SnapshotRules())
        rv = reviews.get(tid) or {}
        yield {"test_id": tid, "title": title, "policy": "home_loan 1.3.0 (draft)", "written_by": "Claude, 31 Dec 2026", "reviewed_by": rv.get("reviewed_by") or None,
               "review_comment": rv.get("comment") or None, "file": f, "new_facts": new, "numbers": numbers(f, nmi, exp["deviations"]), "expected": exp,
               "today": {"policy_version": "1.2.0", "status": r.status, "pending": [p["label"] for p in r.pending], "deviations": list(r.deviations)}}

def readme(ts):
    o = ["# Draft test files for home loan policy v1.3", "", "**Reviewed by Anurag on 31 Dec 2026; the policy itself is still a draft.** Nothing reads this folder yet. The policy is `policy/drafts/home_loan_v1_3.yaml` in bank-policy-qa.",
         "Expected results were written by Claude from the draft policy text, before any code for v1.3 exists. All facts are made up.", "",
         "His answers are in [reviews.csv](reviews.csv). After a change there, run `python -m drafts.home_loan_v1_3.build`.", "",
         "\"Today\" is the pre-check alone; the appraisal step also catches T14 and the settled loan in T15.", "", "| File | Case | Expected under v1.3 | Authority | Today (v1.2) |", "|---|---|---|---|---|"]
    for t in ts:
        e = t["expected"]
        res = "; ".join(f"ask the {n['who_must_act']}: {n['paper']} ({n['rule']})" for n in e["needed"]) or e["recommendation"].capitalize()
        td = t["today"]; now = td["status"] + (": " + "; ".join(td["pending"]) if td["pending"] else "")
        o.append(f"| [{t['test_id']}](files/{t['test_id']}.json) | {t['title']} | {res} | {e['authority'] or '–'} | {now} |")
    return "\n".join(o) + "\n"

def main():
    ts = list(files())
    if not (HERE / "reviews.csv").exists():
        (HERE / "reviews.csv").write_text("test_id,title,reviewed_by,reviewed_on,comment\n" + "".join(f'{t["test_id"]},"{t["title"]}",,,\n' for t in ts), encoding="utf-8")
    for t in ts:
        (HERE / "files" / f"{t['test_id']}.json").write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (HERE / "README.md").write_text(readme(ts), encoding="utf-8")

if __name__ == "__main__":
    main()
