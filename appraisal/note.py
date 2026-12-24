# The appraisal note for the sanctioning authority (Project 2C session 10, ADR-024 decision 23; plan v0.1 sections 6, 9).
#
# Code writes every fact, number, reason and condition; the agent writes only the plain-words explanation, with no
# digit in it: where it needs a figure it names a placeholder ({amount}, {foir_pct}, ...) and code fills it from the
# rulebook's own output. Order follows the plan's guard against automation bias (RBI para 57): facts and calculations
# first, then the recommendation. Two checks, both in code:
#   problems(narrative)          before the note is accepted: digits, figures in words, unknown placeholders,
#                                approval words, length
#   stray_numbers(note, sources) after it is written: every number in the whole note must come from the code's output
# The page shows the note only when the authority asks for the recommendation (appraisal/service.py).
import re

from precheck.engine import _rupees

OUTCOME_WORDS = {"sanction": "Sanction recommended", "sanction_with_deviation": "Sanction recommended, with deviation",
                 "refer": "Refer: the authority appraises by hand", "decline": "Decline recommended"}
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
APPROVAL = re.compile(r"\b(approved?|approval granted|sanctioned|guarantee[ds]?|will be (?:paid|disbursed))\b", re.I)
MAX_NARRATIVE = 1500
NUMBER_WORDS = re.compile(r"\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
                          r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|"
                          r"ninety|hundred|thousand|lakhs?|crores?|million|percent|per\s+cent|half|double|twice)\b", re.I)

def values(r, file) -> dict[str, str]:
    """Placeholder -> text, every one from the rulebook's output or the loan file."""
    el, L = r.eligibility, file.loan
    st = {s.name: s.value for s in (el.steps if el else [])}
    rs = lambda k: _rupees(st[k]) if k in st and st[k] is not None else "not computed"
    return {"outcome": OUTCOME_WORDS[r.outcome], "amount": _rupees(r.amount) if r.amount else "none",
            "requested": _rupees(L.amount), "tenure_months": str(st.get("tenure_months", L.tenure_months)),
            "rate_pa": f"{L.rate_pa:g}%", "emi": _rupees(el.emi) if el and el.emi else "not computed",
            "foir_pct": f"{el.foir_pct:g}%" if el and el.foir_pct is not None else "not computed",
            "nmi": rs("nmi"), "obligations": rs("obligations"), "eligible": _rupees(el.eligible) if el and el.eligible
            else "not computed", "binding": (el.binding or "not computed") if el else "not computed",
            "property_value": rs("value"), "by_value": rs("by_value"), "by_income": rs("by_income"),
            "approver": r.approver or "none", "deviations": ", ".join(r.deviations) or "none",
            "policy_version": r.report.policy_version if r.report else "not known"}

def problems(narrative: str, allowed=None) -> list[str]:
    """Why the agent's explanation cannot go in the note; [] if it can."""
    out, n = [], narrative or ""
    if not 40 <= len(n) <= MAX_NARRATIVE:
        out.append(f"the explanation must be 40 to {MAX_NARRATIVE} characters")
    bare = PLACEHOLDER.sub("", n)
    if re.search(r"\d", bare):
        out.append("no digits: name a figure by its placeholder, e.g. {amount}; code fills it")
    unknown = sorted({p for p in PLACEHOLDER.findall(n)} - set(allowed or PLACEHOLDERS))
    if unknown:
        out.append(f"unknown placeholders: {', '.join(unknown)}; use only {', '.join(PLACEHOLDERS)}")
    if "{" in bare or "}" in bare:
        out.append("a brace that is not a placeholder")
    if NUMBER_WORDS.search(bare):
        out.append("no figures in words either (one, lakh, per cent ...): use a placeholder")
    if APPROVAL.search(bare):
        out.append("never say a loan is approved or sanctioned: the authority decides")
    return out

PLACEHOLDERS = ("outcome", "amount", "requested", "tenure_months", "rate_pa", "emi", "foir_pct", "nmi", "obligations",
                "eligible", "binding", "property_value", "by_value", "by_income", "approver", "deviations",
                "policy_version")

def facts_section(r, file, conflicts, questions=(), cleared=None, resolved=None) -> list[str]:
    el, L, pr = r.eligibility, file.loan, file.property
    out = ["## Facts and calculations (code)",
           f"- Loan asked: {_rupees(L.amount)} for {L.tenure_months} months at {L.rate_pa:g}%; property cost "
           f"{_rupees(pr.cost)}, valuer's market value {_rupees(pr.market_value)}"]
    out += [f"- {s.name}: {s.working}" + (f" = {s.value:g}%" if s.name == "foir" else "")
            + (f" ({s.rule_id})" if s.rule_id else "") for s in (el.steps if el else [])]
    out.append("## Conflicts between the documents (code)")
    out += [f"- {c.rule or 'no rule'}: {c.note}. Effect: {c.effect}"
            + (f"; cleared by {c.cleared_by}" if getattr(c, "cleared_by", None) else "") for c in conflicts] or ["- none"]
    if questions:
        out.append("## The officer's answers")
        out += [f"- Asked: {q['question']} Answer: {q['answer']}" + (" (cleared)" if q.get("cleared") else "")
                for q in questions]
    return out

def recommendation_section(r) -> list[str]:
    out = ["## Recommendation (rulebook, policy " + (r.report.policy_version if r.report else "?") + ")",
           f"- {OUTCOME_WORDS[r.outcome]}" + (f": {_rupees(r.amount)}" if r.amount else "")]
    out += [f"- {x.rule_id}: {x.observed} (limit: {x.limit}; source {x.source_document}, confirmed by {x.confirmed_by})"
            for x in r.reasons]
    out += [f"- Refer: {x}" for x in r.refer]
    out += [f"- Pre-check {p['rule_id']} {p['status']}: {p['note']}" for p in r.precheck]
    if r.deviations:
        out.append(f"- Deviations: {', '.join(r.deviations)}; approver: {r.approver}")
    out += [f"- Condition before disbursement: {c}" for c in r.conditions]
    out += [f"- For information (not counted): {x}" for x in r.listed]
    return out

def render(r, file, conflicts, narrative: str | None, questions=()) -> str:
    """The whole note: facts first, then the recommendation, then the agent's explanation with code's figures."""
    out = ["# Appraisal note (synthetic case; the sanctioning authority decides)", ""]
    out += facts_section(r, file, conflicts, questions) + [""] + recommendation_section(r)
    if narrative:
        v = values(r, file)
        out += ["", "## Explanation (written by the agent; every figure filled by code)",
                PLACEHOLDER.sub(lambda m: v[m.group(1)], narrative)]
    return "\n".join(out) + "\n"

def _nums(text: str) -> set[str]:
    return {m.group(0).replace(",", "").rstrip(".") for m in NUMBER.finditer(text)}

def code_numbers(r, file, conflicts, questions=()) -> set[str]:
    """Every number the code's own output holds: the only numbers a note may carry."""
    text = "\n".join(facts_section(r, file, conflicts, questions) + recommendation_section(r))
    text += " " + " ".join(values(r, file).values()) + " " + file.model_dump_json()
    return _nums(text)

def stray_numbers(note: str, r, file, conflicts, questions=()) -> list[str]:
    """Numbers in the note that no code output holds ([] = every number matches the code)."""
    return sorted(_nums(note) - code_numbers(r, file, conflicts, questions))
