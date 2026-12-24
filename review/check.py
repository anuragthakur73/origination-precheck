# Sanction review (ADR-027): each sanctioned loan is run through the same engine as the pre-check, on the policy in
# force on its SANCTION date, and compared with what was recorded at sanction. Fixed rules only: no model is called.
# It says what the exported figures show. Whether a finding is a lapse is for the auditor, who has the file.
import datetime
from collections import Counter
from dataclasses import asdict, dataclass, field
from math import comb
from precheck import engine
from precheck.rules import SnapshotRules
from review.book import Row

BREACH, UNRECORDED, APPROVER, UNVERIFIED, MISMATCH, UNREAD, CLEAN = (
    "outside_policy", "deviation_not_recorded", "wrong_approver", "cannot_verify", "record_mismatch", "not_read", "in_order")
ORDER = (BREACH, UNRECORDED, APPROVER, UNREAD, UNVERIFIED, MISMATCH, CLEAN)       # the most serious names the loan
EXCEPTIONS = (BREACH, UNRECORDED, APPROVER)                                       # the policy itself was not followed
# In the policy, but this export carries nothing to test them with. Shown on every report: silence is not a pass.
NOT_TESTED = {"DB-HL-035": "title opinion", "DB-HL-036": "age of the valuation report", "DB-HL-037": "repayment track",
              "DB-HL-038": "write-offs and settlements", "DB-HL-040": "salary slip against salary credit"}

@dataclass
class Finding:
    kind: str
    rule_id: str | None
    text: str
    observed: object = None
    limit: object = None
    working: str = ""
    earlier_version: str | None = None        # the same check passes on the version that had just ended
    earlier_ended: str | None = None

@dataclass
class Loan:
    ref: str
    branch: str
    amount: int | None
    sanction_date: str | None
    policy_version: str | None
    outcome: str
    findings: list[Finding] = field(default_factory=list)

def _earlier(f, rules, pol):
    """The same file on the last day of the version before this one, or (None, None)."""
    day = datetime.date.fromisoformat(pol.effective_from) - datetime.timedelta(days=1)
    old = rules.in_force(f.product, day)
    return (old, engine.run(f, rules, as_on=day, _fixing=False)) if old else (None, None)

def loan(row: Row, rules) -> Loan:
    f = row.file
    if f is None:
        return Loan(row.ref, row.branch, row.amount, None, None, UNREAD, [Finding(UNREAD, None, row.error)])
    out = Loan(row.ref, row.branch, row.amount, f.as_on.isoformat(), None, CLEAN)
    pol = rules.in_force(f.product, f.as_on)
    if pol is None:
        out.outcome, out.findings = UNVERIFIED, [Finding(UNVERIFIED, None, "no policy on record for the sanction date")]
        return out
    out.policy_version = pol.version
    rep, gov = engine.run(f, rules, _fixing=False), engine.GOVERNANCE[f.product]
    found = out.findings
    for rid, c in rep.checks.items():
        if c["status"] == "fail":
            note = c["note"].split("beyond the deviation limit")          # the engine's words carry its parameter name
            text = (f"{c['observed']} deviations; the policy allows {c['limit']}" if rid == gov else
                    note[0] + "beyond what a deviation can cover" if len(note) > 1 else note[0] or "outside the limit")
            found.append(Finding(BREACH, rid, text, c["observed"], c["limit"], c["working"]))
        elif c["status"] == "deviation" and rid not in row.recorded:
            found.append(Finding(UNRECORDED, rid, "needed deviation approval; none is recorded", c["observed"], c["limit"],
                                 c["working"]))
    need = pol.params(gov)["approver"]
    if any(d in row.recorded for d in rep.deviations) and row.approved_by != need:
        found.append(Finding(APPROVER, gov, "a deviation was approved by someone else than the policy names",
                             row.approved_by or "not recorded", need))
    found += [Finding(UNVERIFIED, p["rule_id"], p["label"]) for p in rep.pending if p["stage"] == "pre_submission"]
    found += [Finding(UNVERIFIED, c["rule_id"], c["note"]) for c in rep.confirm]
    found += [Finding(UNVERIFIED, r, c["note"], c["observed"]) for r, c in rep.checks.items()
              if c["status"] == "needs_judgement" and r not in {x["rule_id"] for x in rep.confirm}]
    # a check left pending although nothing is listed as missing must not read as a pass
    listed = {x.rule_id for x in found}
    found += [Finding(UNVERIFIED, r, c["note"] or "could not be checked") for r, c in rep.checks.items()
              if c["status"] == "pending" and r not in listed and not any(x.kind == UNVERIFIED for x in found)]
    broken = {x.rule_id for x in found if x.kind in EXCEPTIONS}
    found += [Finding(MISMATCH, d, "a deviation is recorded, but the exported figures do not need one")
              for d in row.recorded if d not in rep.deviations and d not in broken]
    old, was = _earlier(f, rules, pol)
    for x in found:
        if old and x.kind in (BREACH, UNRECORDED) and x.rule_id != gov and x.rule_id in was.checks \
                and was.checks[x.rule_id]["status"] == "pass":
            x.earlier_version, x.earlier_ended = old.version, old.effective_to
    found.sort(key=lambda x: ORDER.index(x.kind))
    out.outcome = found[0].kind if found else CLEAN
    return out

def sample(n: int, bad: int, pct: int = 10) -> dict:
    """What a random sample of pct% of the loans would be expected to find (exact, without replacement)."""
    k = max(1, round(n * pct / 100)) if n else 0
    return {"pct": pct, "size": k, "expected_found": round(k * bad / n, 1) if n else 0,
            "chance_of_none": comb(n - bad, k) / comb(n, k) if n else 1.0}

def review(rows: list[Row], rules=None) -> dict:
    rules = rules or SnapshotRules()
    loans = [loan(r, rules) for r in rows]
    exc = [x for x in loans if x.outcome in EXCEPTIONS]
    branches = {}
    for x in loans:
        b = branches.setdefault(x.branch, {"loans": 0, "exceptions": 0, "earlier_policy": 0})
        b["loans"] += 1
        b["exceptions"] += x.outcome in EXCEPTIONS
        b["earlier_policy"] += any(y.earlier_version for y in x.findings)
    titles = {}
    for p in rules.policies:
        if p.product == "home_loan":
            titles |= {k: r["title"] for k, r in p.rules.items()}
    return {"loans": [asdict(x) for x in loans], "total": len(loans),
            "amount": sum(x.amount or 0 for x in loans), "counts": {k: Counter(x.outcome for x in loans)[k] for k in ORDER},
            "exceptions": len(exc), "exception_amount": sum(x.amount or 0 for x in exc),
            "earlier_policy": sum(any(y.earlier_version for y in x.findings) for x in loans),
            "branches": branches, "sample": sample(len(loans), len(exc)), "titles": titles,
            "not_tested": {k: v for k, v in NOT_TESTED.items() if any(
                x.policy_version and k in rules.in_force("home_loan", datetime.date.fromisoformat(x.sanction_date)).rules
                for x in loans)}}
