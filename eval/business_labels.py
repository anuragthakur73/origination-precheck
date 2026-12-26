# run: python -m eval.business_labels            the business rulebook against 30 labelled cases, offline
#      python -m eval.business_labels --write    ... and rewrite business/labels_v1/RESULTS.md
#
# Phase 3 (ADR-032). An outside practitioner's review (1 year in MSME lending, as stated by Anurag), made with the rulebook in view, so weaker
# evidence than banker/appraisal_v1, whose labels came before any rule was run. The reviewer's result and the one after Anurag changed three
# decisions are always shown apart. Not a CI gate.
import argparse, json, pathlib, sys

from appraisal import business_rulebook as B
from appraisal.business_docs import Finding

DIR = pathlib.Path(__file__).resolve().parent.parent / "business" / "labels_v1"
RESULTS = DIR / "RESULTS.md"

def facts(c: dict) -> B.Facts:
    loan = B.NewLoan(c["term_loan_asked"], *(c["first_year"] or (None, None))) if c["term_loan_asked"] else None
    findings = tuple(Finding(code, ok, text, rule) for code, rule, ok, text in c["findings"])
    return B.Facts("officer", c["borrower"], c["figures"], loan, c["cash_credit_asked"], findings, c["cleared"], c["npa"], c["wilful_defaulter"],
                   c["owner_score"], c["no_credit_history"], enterprise_size=c["enterprise_size"])

def score() -> tuple[list[dict], dict]:
    labels, policy = json.loads((DIR / "labels.json").read_text(encoding="utf-8")), B.policy()
    rows = []
    for c in json.loads((DIR / "cases.json").read_text(encoding="utf-8"))["cases"]:
        r, l = B.recommend(facts(c), policy), labels["labels"][c["case"]]
        rows.append({"case": c["case"], "business": c["business"], "entered": l["as_entered"], "adopted": l["adopted"], "rulebook": r.outcome,
                     "why": "; ".join(f"{z.rule_id}: {z.text}" for z in r.reasons) or "none"})
    return rows, labels

def render(rows, labels) -> str:
    n, first, s = len(rows), labels["first_result"], labels["source"]
    out = ["# Business loans: an outside practitioner's review of 30 cases", "",
           "Written by `python -m eval.business_labels --write`, offline. Made-up cases ([cases.json](cases.json)), draft policy.", "",
           f"- **The reviewer and the rulebook agree on {sum(r['entered'] == r['rulebook'] for r in rows)} of {n}** (first result: "
           f"{first['agree']} of {first['of']}, {first['rulebook']}).",
           f"- After Anurag's changes: {sum(r['adopted'] == r['rulebook'] for r in rows)} of {n}. Changed: {s['changed_by_anurag']}. This "
           "figure is not evidence that the rules are right.", "",
           f"Reviewer: {s['reviewer']}. **The review was made with the rulebook in view**, so it mostly shows that the rules are applied as "
           f"written; it is weaker evidence than labels made without it. Adopted by {s['adopted_by']}.", "",
           "| Case | Business | Reviewer | After Anurag's changes | Rulebook | Rulebook's reasons |", "|---|---|---|---|---|---|"]
    out += [f"| {r['case']} | {r['business']} | {r['entered']} | {r['adopted']} | {r['rulebook']} | {r['why']} |" for r in rows]
    return "\n".join(out) + "\n"

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    text = render(*score())
    if ap.parse_args(argv).write:
        RESULTS.write_text(text, encoding="utf-8", newline="\n")
    sys.stdout.write(text)
    return 0

if __name__ == "__main__":
    sys.exit(main())
