# The fixed checklist (Week 19 S1; agent plan section 6): what is missing from an application and the first action, from
# the checks that already exist, in a fixed order, with no model. Two uses:
#   - S1: tests/test_agent_scenarios.py compares it with the expected results written by hand in agent/build.py; where
#     they differ, one of the two is wrong.
#   - S4: the baseline the agent is measured against ("did the agent actually help?").
# Item codes and the order of actions are in agent/README.md. Reads the record only; changes nothing.
from precheck import application as A, completeness
from precheck.schema import LoanFile

READER_SWITCH = {"salary_slip": "KILL_SWITCH_MODEL_READER", "itr": "KILL_SWITCH_ITR_READER"}
BUREAU_SWITCH = "KILL_SWITCH_BUREAU"

def _off(name: str, on: set[str]) -> bool:
    return "KILL_SWITCH" in on or name in on

def missing(app: A.Application, switches_on=()) -> dict[str, str]:
    """item -> who acts: "agent" (one of its own tools can) or "officer"."""
    on, out = set(switches_on), {}
    for d in app.documents:                                          # 1. documents no reader has read
        if d.confirmed is None and not any(not r.error for r in d.readings.values()):   # a failed read is not a read
            out[f"reader:{d.id}:not_read"] = "officer" if _off(READER_SWITCH[d.type], on) else "agent"
    people = app.loan_file["applicants"]
    for i in range(len(people)):                                     # 2. what stops the documents filling the income
        if not any(d.applicant == i for d in app.documents):
            continue
        s = A.income(app, i)
        for p in s.problems:
            out[f"income:{i}:{p.code}"] = "officer"
        mine = [d for d in app.documents if d.applicant == i and d.type == A.kind_of(app, i)]
        if s.ready and not all(d.filled for d in mine):
            out[f"income:{i}:not_filled"] = "officer"
    records = app.bureau or {}
    for i, a in enumerate(people):                                   # 3. the bureau
        rec = records.get(str(i))
        if rec is None and a.get("credit_score") is None:
            out[f"bureau:{i}:not_pulled"] = "officer" if _off(BUREAU_SWITCH, on) else "agent"
        elif rec is not None and rec.confirmed_at is None:
            out[f"bureau:{i}:undecided"] = "officer"
    for p in completeness.pending(LoanFile.model_validate(app.loan_file)):   # 4. the loan file's own checklist
        out[f"field:{p.id}" if p.kind == "field" else p.id] = "officer"
    for f in A.open_checks(app):                                     # 5. two facts that can't both be right (ADR-022)
        out[f["item"]] = "officer"
    return out

def next_actions(app: A.Application, switches_on=(), agent_switch: str = "KILL_SWITCH_COMPLETENESS_AGENT") -> list[dict]:
    """The first action after reading the application; each one listed is as good as the others."""
    on = set(switches_on)
    if _off(agent_switch, on):
        return []
    items = missing(app, on)
    mine = [k for k, who in items.items() if who == "agent"]
    # the agent's own steps first, in any order: the plan leaves the order to the agent, and none of them waits on another
    steps = [{"tool": "run_reader", "args": {"doc_id": k.split(":")[1]}} for k in mine if k.startswith("reader:")]
    steps += [{"tool": "request_bureau_pull", "args": {"applicant": int(k.split(":")[1])}}
              for k in mine if k.startswith("bureau:")]
    if steps:
        return steps
    if not items:
        return [{"tool": "precheck_preview", "args": {}}]
    if any(k.endswith((":not_read", ":not_pulled")) for k in items):   # an agent step whose switch is on: hand over
        return [{"tool": "add_pending_item", "args": {}}, {"tool": "finish", "args": {}}]
    return [{"tool": "add_pending_item", "args": {}}]

