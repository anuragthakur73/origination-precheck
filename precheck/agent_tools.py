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
# Nothing here changes a record. precheck_preview runs the engine (code only, no model, no 1A) on the loan file without
# its notes and stores nothing: no report, no state change, no event, no version bump.
import copy, datetime
from precheck import application as A, bureau as B, documents as D, engine, governance, killswitch
from precheck.schema import LoanFile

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
