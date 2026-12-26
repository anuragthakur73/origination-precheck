# The credit memo for a business loan (phase 3 of the multi-agent plan, ADR-033). Two parts, both code:
#   sorted_figures   the accounts' figures once the officer has confirmed which head an unusual line belongs under
#   render           the memo: facts, ratios and mismatches first, then the recommendation, then the agent's explanation
# The agent writes only the explanation, in words, with a placeholder where a figure goes (appraisal/note.py holds those checks).
import copy
import re

from precheck.engine import _rupees as _rs
from appraisal import business_rulebook as B, financials as FN, note as N

# Heads a line may be put under -> the wording appraisal/financials.py knows, or None where this module does the sum itself
HEADS = {
    "income": {"sales": "Sales", "closing_stock": "Closing stock", "one_off_income": None, "regular_other_income": None},
    "expenses": {"cash_credit_interest": "Interest on cash credit", "term_loan_interest": "Interest on term loan", "other_interest": None},
    "liabilities": {"capital": "Capital account", "long_term_loans": "Term loan", "term_loan_due_12_months": "Term loan due within 12 months",
                    "cash_credit": "Cash credit", "trade_creditors": "Trade creditors", "other_current_liabilities": None, "other_borrowings": None},
    "assets": {"fixed_assets": "Fixed assets", "intangible_assets": "Goodwill", "deposits": "Deposits", "stock": "Stock", "debtors": "Trade debtors",
               "cash": "Cash", "other_current_assets": None, "other_assets": None}}
NAMES = {"income": FN.INCOME, "expenses": FN.EXPENSES, "liabilities": FN.LIABILITIES, "assets": FN.ASSETS}

def lines_to_sort(pl: dict, bs: dict) -> list[dict]:
    """Lines code has no head for. `needed`: a total stays blank until it is sorted; the others (other income) may matter to EBITDA."""
    out = []
    for section, rows in (("income", pl["income"]), ("expenses", pl["expenses"]), ("liabilities", bs["liabilities"]), ("assets", bs["assets"])):
        for r in rows:
            if FN.name_of(r["label"], NAMES[section]):
                continue
            if section == "expenses" and not re.search(r"\b(interest|finance cost)\b", r["label"], re.I):
                continue                                   # any other expense changes no ratio
            out.append({"line": f"{section}: {r['label']}", "section": section, "label": r["label"], "amount": r["amount"],
                        "previous": r["previous"], "needed": section != "income"})
    return out

def sorted_figures(pl: dict, bs: dict, heads: dict) -> list[FN.Year]:
    """appraisal/financials.figures, with each line in `heads` ("section: label" -> head) under the head the officer confirmed."""
    pl, bs, extra = copy.deepcopy(pl), copy.deepcopy(bs), {}
    for doc, section in ((pl, "income"), (pl, "expenses"), (bs, "liabilities"), (bs, "assets")):
        keep = []
        for r in doc[section]:
            h = heads.get(f"{section}: {r['label']}")
            if h is None or FN.name_of(r["label"], NAMES[section]):
                keep.append(r)
            elif HEADS[section][h]:
                keep.append(r | {"label": HEADS[section][h]})
            else:
                for cell in ("amount", "previous"):
                    extra[h, cell] = extra.get((h, cell), 0) + r[cell]
        doc[section] = keep
    years = FN.figures(pl, bs)
    for y, cell in zip(years, ("amount", "previous")):
        if y.unnamed:
            continue
        f, x = y.figures, lambda h: extra.get((h, cell), 0)
        f["ebitda"] += x("other_interest") - x("one_off_income")
        f["current_assets"] += x("other_current_assets")
        f["current_liabilities"] += x("other_current_liabilities")
        f["other_borrowings"], f["other_interest"], f["one_off_income"] = x("other_borrowings"), x("other_interest"), x("one_off_income")
        f["unsorted_income"] = sum(r[cell] for r in pl["income"] if not FN.name_of(r["label"], FN.INCOME))
    return years

def ledger(pl: dict, bs: dict, heads: dict) -> dict:
    years = sorted_figures(pl, bs, heads)
    out = B.from_accounts(years)
    if not years[0].unnamed:
        out |= {k: years[0].figures[k] for k in ("other_borrowings", "other_interest", "one_off_income", "unsorted_income")}
    return out

RATIO_KEYS = {"DB-BL-005": "current_ratio", "DB-BL-006": "dscr", "DB-BL-007": "interest_coverage", "DB-BL-008": "tol_tnw", "DB-BL-009": "term_debt_tnw",
              "DB-BL-010": "debt_ebitda", "DB-BL-011": "debtor_days", "DB-BL-012": "sales_change"}
MONEY = ("sales", "previous_sales", "net_profit", "ebitda", "tangible_net_worth", "drawings")
PLACEHOLDERS = ("outcome", "term_loan", "cash_credit_asked", "amount", "credit_score", "suggested_limit", "policy_version", *MONEY, *RATIO_KEYS.values())
OUTCOME_WORDS = {"sanction": "Sanction recommended", "refer": "Refer: the credit officer appraises by hand", "decline": "Decline recommended"}

def values(r: B.Recommendation, x: B.Facts) -> dict[str, str]:
    """Placeholder -> text, all from the rulebook's output or the confirmed facts."""
    rs = lambda v: "not known" if v is None else _rs(v)
    return {"outcome": OUTCOME_WORDS[r.outcome], "term_loan": rs(x.new_term_loan.amount) if x.new_term_loan else "none",
            "cash_credit_asked": rs(x.cash_credit_asked) if x.cash_credit_asked else "none", "amount": rs(r.amount) if r.amount else "none",
            "credit_score": str(x.owner_score) if x.owner_score is not None else "none on record", "suggested_limit": rs(r.working_capital["suggested_limit"]),
            "policy_version": r.policy_version, **{k: rs(x.figures.get(k)) for k in MONEY},
            **{k: B.shown(r.ratios[rid]) for rid, k in RATIO_KEYS.items()}}

def _limit(p: dict) -> str:
    word = "at least" if p["op"] == ">=" else "at most"
    end = f"; {p['on_fail']} beyond {p['refer']}" if p["refer"] is not None else ""
    return f"meets: {word} {p['meets']}{end}"

def facts_section(r, x, findings, heads, policy, questions=(), causes=()) -> list[str]:
    f = x.figures
    rs = lambda k: _rs(f[k]) if f.get(k) is not None else "not known"
    out = ["## Request", f"- Term loan: {_rs(x.new_term_loan.amount) if x.new_term_loan else 'none'}; cash credit limit: "
           f"{_rs(x.cash_credit_asked) if x.cash_credit_asked else 'none'}", f"- Borrower: {x.borrower.replace('_', ' ')}; owner's credit score: "
           + (str(x.owner_score) if x.owner_score is not None else "no credit history" if x.no_credit_history else "not recorded"),
           "## Figures (from the confirmed accounts)"]
    out += [f"- {'EBITDA' if k == 'ebitda' else k.replace('_', ' ').capitalize()}: {rs(k)}" for k in B.FIGURES if k in f]
    if causes:
        out += ["## Why some figures are not known (code)"] + [f"- {c['cause']}" + (": " + "; ".join(c["lines"]) if c["lines"] else "") for c in causes]
    if heads:
        out += ["## Lines the officer put under a head"] + [f"- {line} -> {h.replace('_', ' ')}" for line, h in heads.items()]
    out.append("## Ratios (code)")
    for rid, v in r.ratios.items():
        out.append(f"- {v.name} ({rid}): {B.shown(v)}" + (f", from {v.working}" if v.working else "") + f"; {_limit(policy.params(rid))}; band: {v.band.replace('_', ' ')}")
    w = r.working_capital
    out.append("- Working capital, a suggestion only (DB-BL-013): " + (_rs(w["suggested_limit"]) if w["suggested_limit"] is not None else w["note"]))
    out.append("## Differences between the documents (code)")
    out += [f"- {n.rule or 'no rule'}: {n.text}" for n in findings if n.ok is False or n.ok is None] or ["- none"]
    if questions:
        out += ["## The officer's answers"] + [f"- Asked: {q['question']} Answer: {q['answer']}" + (" (cleared)" if q["cleared"] else "") for q in questions]
    return out

def recommendation_section(r) -> list[str]:
    out = [f"## Recommendation (rulebook, policy {r.policy_version}{', a DRAFT policy' if r.draft else ''})", f"- {OUTCOME_WORDS[r.outcome]}"
           + (f": {_rs(r.amount)}" if r.amount else "")]
    out += [f"- {z.rule_id}, {z.effect.replace('_', ' ')}: {z.text}" for z in r.reasons]
    return out + [f"- Note: {n}" for n in r.notes]

def _code(r, x, findings, heads, policy, questions, causes=()) -> str:
    return "\n".join(facts_section(r, x, findings, heads, policy, questions, causes) + [""] + recommendation_section(r))

def rule_ids(*code) -> tuple[str, ...]:
    return tuple(sorted(set(N.RULE_ID.findall(_code(*code)))))

def problems(narrative: str, *code) -> list[str]:
    return N.problems(narrative, PLACEHOLDERS, rule_ids(*code))

def render(narrative: str | None, *code) -> str:
    """The whole memo. *code: recommendation, facts, findings, heads, policy, questions, why figures are blank."""
    out = "# Credit memo (synthetic case; a credit officer decides)\n\n" + _code(*code)
    if narrative:
        v = values(code[0], code[1])
        out += "\n\n## Explanation (written by the agent; every figure filled by code)\n" + N.WHOSE + "\n\n" + N.PLACEHOLDER.sub(lambda m: v[m.group(1)], narrative)
    return out + "\n"

def stray_numbers(memo: str, *code) -> list[str]:
    """Numbers in the memo that code did not give; [] when every one is code's."""
    return sorted(N._nums(memo) - N._nums(_code(*code) + " " + " ".join(values(code[0], code[1]).values())))
