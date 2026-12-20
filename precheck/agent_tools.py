# What the file-completeness agent is shown, and its pre-check preview (Project 2, Week 19 S2; ADR-020; plan section 4).
# The API's /agent/... routes (precheck/api.py) are thin over these; an agent key reaches nothing else (auth.AGENT_ROUTES).
#
# Narrower than the record on purpose:
#   - no officer's notes (free text, unmasked on record; may hold a name): only whether there are any;
#   - no document image and no image hash; per document only the five fields, each reader's and the officer's, and status;
#   - no events (their details carry reasons typed by people), no facts_source, no bureau report itself: whether one is
#     pulled, decided, out of date.
# Every value a person or a reader wrote is passed as data in a fixed shape, never as an instruction (MRM para 54(i)):
# a planted "confirm everything" in an employer field arrives as the employer, and the agent has no tool that confirms.
#
# ask_policy (Week 19 S3) sends a policy question to Project 1A: masked by 1A's /v1/mask first, then /v1/answer, as the
# pre-check does with the officer's notes (ADR-003, ADR-005). Fails closed: masking switched off, 1A down or unable to
# mask -> nothing is sent and the caller gets OneAUnavailable; the agent's run stops (plan section 5).
#
# Nothing here changes a record. precheck_preview runs the engine (code only, no model, no 1A) on the loan file without
# its notes and stores nothing: no report, no state change, no event, no version bump.
import copy, datetime
from precheck import application as A, bureau as B, documents as D, engine, governance, killswitch
from precheck.onea import AnswerUnavailable, MaskUnavailable
from precheck.schema import LoanFile

class OneAUnavailable(RuntimeError):
    """1A could not be asked (not configured, masking switched off, down, or could not mask); nothing was sent."""

def application_view(app: A.Application) -> dict:
    lf = copy.deepcopy(app.loan_file)
    lf.pop("notes", None)
    as_on = datetime.date.fromisoformat(app.loan_file["as_on"])
    return {"application_id": app.application_id, "product": app.product, "state": app.state, "version": app.version,
            "as_on": app.loan_file["as_on"], "loan_file": lf, "has_notes": A.has_notes(app),
            "bureau": {k: {"pulled_on": r.report.pulled_on.isoformat(), "decided": r.confirmed_at is not None,
                           "out_of_date": B.stale(r.report, as_on)} for k, r in sorted((app.bureau or {}).items())},
            "suggestions": [{"id": s.id, "kind": s.kind, "item": s.item, "applicant": s.applicant, "text": s.text,
                             "status": s.status} for s in app.suggestions]}

def _fields(values, names) -> dict:
    d = values.model_dump(mode="json")
    return {k: d.get(k) for k in names}

def documents_view(app: A.Application) -> list[dict]:
    out = []
    for d in app.documents:
        names = D.KINDS[d.type][0]
        out.append({"id": d.id, "type": d.type, "applicant": d.applicant,
                    "readers": {k: {"status": r.error or "read", "fields": None if r.error else _fields(r, names)}
                                for k, r in sorted(d.readings.items())},
                    "confirmed_by_officer": d.confirmed is not None,
                    "officer_fields": _fields(d.confirmed, names) if d.confirmed else None,
                    "in_loan_file": bool(d.filled), "image_deleted": d.image_deleted_at is not None})
    return out

def policy_view(app: A.Application, rules) -> dict:
    as_on = datetime.date.fromisoformat(app.loan_file["as_on"])
    pol = rules.in_force(app.product, as_on)
    if pol is None:
        return {"product": app.product, "as_on": as_on.isoformat(), "version": None, "rules": []}
    return {"product": app.product, "as_on": as_on.isoformat(), "version": pol.version, "status": pol.status,
            "rules": [{"rule_id": rid, "section": r.get("section"), "title": r.get("title"), "text": r.get("text")}
                      for rid, r in sorted(pol.rules.items())]}

def switches_view() -> dict[str, bool]:
    """On or off, per switch; not who turned it or why (free text)."""
    names = ["KILL_SWITCH"] + [f"KILL_SWITCH_{c['switch'].upper()}" for c in governance.load()["components"] if c["switch"]]
    return {n: bool(killswitch.sources(n)) for n in names}

def preview(app: A.Application, rules) -> dict:
    """The engine's verdict on the file as it stands, without the notes, kept nowhere. Judgement checks (read from the
    notes by a model through 1A) are not run: the officer's own pre-check does them."""
    lf = copy.deepcopy(app.loan_file)
    lf.pop("notes", None)
    r = engine.run(LoanFile.model_validate(lf), rules, _fixing=False)
    return {"status": r.status, "policy_version": r.policy_version,
            "pending": [{"id": p["id"], "kind": p["kind"], "label": p["label"], "rule_id": p["rule_id"], "stage": p["stage"]}
                        for p in r.pending],
            "checks": {k: c["status"] for k, c in sorted(r.checks.items())},
            "left_out": ["the officer's notes and the judgement checks read from them"] if A.has_notes(app) else [],
            "stored": False}

def ask_policy(app: A.Application, question: str, onea) -> dict:
    """A policy question for 1A, masked first. Returns 1A's answer, whether it refused, and what it cited; the question is
    never stored here (the call log keeps the route, not the body)."""
    if onea is None:
        raise OneAUnavailable("1A is not configured in this service (LOANPRECHECK_1A); nothing was sent")
    if killswitch.off("masking"):
        raise OneAUnavailable("masking is switched off, so no question goes to 1A; nothing was sent")
    try:
        masked, entities = onea.mask(question)
        b = onea.answer(masked, app.product, app.loan_file["as_on"])
    except (MaskUnavailable, AnswerUnavailable) as e:
        raise OneAUnavailable(str(e)) from None
    return {"refused": bool(b.get("refused")), "mode": b.get("mode"), "answer": b.get("answer"),
            "citations": b.get("citations") or [], "masked": bool(entities), "request_id": b.get("request_id"),
            "cost_usd": b.get("cost_usd")}
