# run: python -m eval.appraisal_banker            Appraisal copilot banker-set score, offline (snapshot rules)
#      python -m eval.appraisal_banker --write    ... and rewrite banker/appraisal_v1/RESULTS.md
#
# Project 2C session 4 (ADR-024 decision 15). 30 synthetic home-loan cases (BS01-BS30, sanction date 15 Apr 2027,
# policy v1.2) that Anurag labelled BEFORE ANY RULEBOOK RUN (banker/appraisal_v1/labels.json). The rulebook's
# recommendation is scored against his labels as written; a later decision is named from explained.json, never
# folded into the labels. NOT a CI gate and never used for tuning: exit 0 unless the script itself breaks.
import argparse, datetime, json, pathlib, sys

from precheck.schema import LoanFile
from appraisal.eligibility import SlipMonth
from appraisal.rulebook import Account, Facts, LegalReport, recommend

DIR = pathlib.Path(__file__).resolve().parent.parent / "banker" / "appraisal_v1"
RESULTS = DIR / "RESULTS.md"
NAMES = {"sanction": "Sanction", "sanction_with_deviation": "Sanction with deviation", "refer": "Refer",
         "decline": "Decline"}
D = datetime.date.fromisoformat

def load_cases(path=DIR / "cases.json"):
    """[(case id, LoanFile, Facts)] from the stored facts; the officer is 'officer' (synthetic set)."""
    out = []
    for c in json.loads(path.read_text(encoding="utf-8"))["cases"]:
        x = c["facts"]
        accounts = tuple(tuple(Account(a["name"], tuple((D(m), n) for m, n in a["dpd"]),
                                       D(a["written_off_or_settled_on"]) if a["written_off_or_settled_on"] else None)
                               for a in per) for per in x["accounts"])
        slips = tuple(tuple(SlipMonth(s["month"], s["slip_net"], s["credit"], s["resolved_by"]) for s in per)
                      for per in x["slips"])
        legal = LegalReport(x["legal"]["opinion"], x["legal"]["years_searched"], tuple(x["legal"]["conditions"]))
        facts = Facts("officer", legal, D(x["valuation_date"]), D(x["bureau_date"]), accounts, slips,
                      tuple(tuple(i) for i in x["itrs"]), tuple(tuple(s) for s in x["statement_only_emis"]))
        out.append((c["case"], LoanFile.model_validate(c["file"]), facts))
    return out

def _why(r):
    w = [f"{x.rule_id}: {x.observed}" for x in r.reasons if x.code not in ("ITR_AVERAGE_BASIS", "EMI_NOT_IN_BUREAU")]
    w += [f"{p['rule_id']} {p['status']}" for p in r.precheck]
    w += [c for c in r.conditions if c.startswith("Title (DB-HL-035)")]
    return "; ".join(w) or "none"

def score():
    labels = json.loads((DIR / "labels.json").read_text(encoding="utf-8"))["labels"]
    explained = json.loads((DIR / "explained.json").read_text(encoding="utf-8"))
    rows = []
    for case, f, x in load_cases():
        r, l = recommend(f, x), labels[case]
        rows.append({"case": case, "banker": l["decision"], "banker_amount": l["amount"], "rulebook": r.outcome,
                     "rulebook_amount": r.amount, "agree": l["decision"] == r.outcome,
                     "amount_agree": l["decision"] != r.outcome or l["amount"] == r.amount,
                     "why": _why(r), "explained": explained["cases"].get(case)})
    return rows, explained

def _rs(n):
    return "" if n is None else f"{n:,}"

def render(rows, explained) -> str:
    agree = sum(r["agree"] for r in rows)
    both = [r for r in rows if r["agree"] and r["banker"].startswith("sanction")]
    amt = sum(r["amount_agree"] for r in both)
    unexplained = [r["case"] for r in rows if not r["agree"] and not r["explained"]]
    fr = explained["first_result"]
    out = ["# Appraisal copilot banker set v1: results", "",
           "Written by `python -m eval.appraisal_banker --write` (offline, snapshot rules). Labels: Anurag's, written "
           "before any run ([labels.json](labels.json)). Synthetic cases ([cases.json](cases.json)). Not a CI gate.", "",
           f"**Decision agreement: {agree} of {len(rows)}.** Amount agreement where both sanction: {amt} of {len(both)}. "
           f"First result, before Anurag's 24 Dec decisions: {fr['decision_agreement']} ({fr['rulebook']}).",
           f"Disagreements without a named reason: {', '.join(unexplained) or 'none'}.", "",
           "| Case | Anurag | Amount | Rulebook | Amount | Agree | Rulebook's findings | Named reason |",
           "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['case']} | {NAMES[r['banker']]} | {_rs(r['banker_amount'])} | {NAMES[r['rulebook']]} | "
                   f"{_rs(r['rulebook_amount'])} | {'yes' if r['agree'] else '**no**'} | {r['why']} | "
                   f"{r['explained'] or ''} |")
    return "\n".join(out) + "\n"

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    text = render(*score())
    if a.write:
        RESULTS.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0

if __name__ == "__main__":
    sys.exit(main())
