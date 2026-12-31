# The sanctioning authority's routes and page (Project 2C session 10, ADR-024 decision 23; plan v0.1 section 7).
#
# A person sanctions every loan. The authority sees the facts, calculations and conflicts first and the recommendation
# only when they ask for it (RBI para 57, automation bias); one case in ten is decided blind, its recommendation shown
# only after the decision. Sanction, modify or decline: any decision that is not the recommendation needs a reason code
# and a line of text, no amount may exceed what the calculator allows (and none is sanctioned when it gave no amount),
# and every decline waits for a second person's review before the customer hears. Every step is kept with who and when,
# a decline that the second person sent back included. Synthetic cases only.
#
#   POST /appraisals                       an appraisal from a synthetic set, with or without the agent's run record
#                                          (officer, admin); the run is replayed and must give the same outcome
#   GET  /appraisals                       the list: id, set, status, blind
#   GET  /appraisals/stats                 decisions, agreement with the recommendation (blind and seen), overrides
#   GET  /appraisals/{id}                  the facts, calculations and conflicts; no recommendation
#   POST /appraisals/{id}/reveal           the recommendation and the note (authority, admin); refused before a blind
#                                          case is decided
#   POST /appraisals/{id}/decision         sanction | modify | decline (authority, admin)
#   POST /appraisals/{id}/review           a second person confirms a decline (authority, admin)
#   GET  /appraisal/ui, /appraisal/ui/app.js   the page (open: it holds no data, as the officer page)
#
# Appraisals are kept in the applications database (precheck/application.py, table appraisals; session 12), one JSON
# document each with every decision, review and event. The agent's key reaches none of these routes: they are not
# among its tools (precheck/auth.py, AGENT_ROUTES).
import copy, datetime, hashlib
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from precheck import auth
from precheck.documents import _IDENTITY
from precheck.engine import _rupees
from precheck.officer_ui import CSP_PAGE, HEADERS, UI as _UI
from appraisal import closing as CL, closing_business as CB, note as N

UI = _UI.parent.parent / "appraisal" / "ui"
DECIDERS = {"authority", "admin"}
MAKERS = {"officer", "admin"}
SANCTION = {"sanction", "sanction_with_deviation"}
OVERRIDE_REASONS = {
    "INCOME_VERIFIED_OTHERWISE": "income verified another way (employer letter, Form 16, bank's own records)",
    "PROPERTY_OR_TITLE_CONCERN": "a concern about the property, its value or its title the rules do not capture",
    "REPAYMENT_RISK_JUDGEMENT": "the authority's judgement of repayment risk",
    "DOCUMENT_ISSUE": "a document is doubtful, incomplete or inconsistent",
    "AMOUNT_REDUCED": "a smaller loan, tenure or different terms",
    "DEVIATION_DECIDED": "a deviation approved or refused by the named approver",
    "OWN_APPRAISAL_OF_A_REFER": "the case was referred and the authority appraised it by hand",
    "OTHER": "another reason, given in the text"}
BLIND_ONE_IN = 10

class NewAppraisal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    set: str = Field(min_length=2, max_length=12)
    run: dict | None = None                  # an agent run record's "run" (python -m appraisal.agent writes it)

class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["sanction", "modify", "decline"]
    amount: int | None = Field(default=None, ge=0)
    cash_credit: int | None = Field(default=None, ge=0)          # a business loan with both parts and another amount: how much of it is the limit
    reason_code: str | None = None
    text: str | None = Field(default=None, max_length=300)
    deviation_approved_by: str | None = Field(default=None, max_length=60)

class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agree: bool
    text: str = Field(min_length=5, max_length=300)

def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def blind(aid: str) -> bool:
    return int(hashlib.sha256(aid.encode()).hexdigest(), 16) % BLIND_ONE_IN == 0

def build(set_id: str, run: dict | None, rules=None):
    """The appraisal's case rebuilt from the synthetic set: with an agent run, its confirmed values, resolutions,
    clearances and questions; without one, the officer's own confirmed values (no agent). `rules`: another version of
    the policy than today's, for a run made under it."""
    from appraisal.agent import synthetic_case
    from appraisal.rulebook import recommend
    case = synthetic_case(set_id, readers={})
    case.rules = rules or case.rules
    if run:
        a = run.get("audit") or {}
        case.confirmed = copy.deepcopy(a.get("confirmed") or {})
        case.resolved, case.cleared = dict(a.get("resolved") or {}), dict(a.get("cleared") or {})
        case.questions = list(a.get("questions") or [])
    else:
        case.confirmed = {d.doc_id: copy.deepcopy(case.officer.truth[d.kind]) for d in case.docs.values()}
    facts, cc = case.facts()
    return case, recommend(case.file, facts, case.rules), cc

def add(api: FastAPI, *, gate, db) -> None:
    api.state.appraisals = db

    def role(request: Request, allowed: set[str], what: str):
        r = getattr(request.state, "role", None)
        if gate.on and r not in allowed:
            raise HTTPException(403, f"{what}: only {' or '.join(sorted(allowed))}; you are {r}")

    def get(aid: str) -> dict:
        ap = db.appraisal_get(aid)
        if ap is None:
            raise HTTPException(404, f"no appraisal {aid}")
        return ap

    def event(ap: dict, what: str, **kw):
        ap["events"].append({"at": _now(), "by": auth.by(), "what": what, **kw})

    @api.post("/appraisals", status_code=201)
    def create(body: NewAppraisal, request: Request):
        role(request, MAKERS, "starting an appraisal")
        from eval.appraisal_reads import expected
        if body.set not in expected()["sets"]:
            raise HTTPException(404, f"no synthetic set {body.set}")
        run = body.run
        if run is not None and run.get("stop") != "submitted":
            raise HTTPException(422, f"the agent run did not submit (stop {run.get('stop')!r}): the case is referred; "
                                     "start it without the run to appraise by hand")
        case, r, cc = build(body.set, run)
        if run is not None and (r.outcome, r.amount) != (run.get("outcome"), run.get("amount")):
            raise HTTPException(409, f"replaying the run gives {r.outcome} {r.amount}, the run says {run.get('outcome')} "
                                     f"{run.get('amount')}: not taken")
        narrative = (run.get("audit") or {}).get("narrative") if run else None
        note = N.render(r, case.file, cc.conflicts, narrative, case.questions)
        stray = N.stray_numbers(note, r, case.file, cc.conflicts, case.questions)
        if stray:
            raise HTTPException(409, f"the note holds numbers no code output gives: {', '.join(stray)}")
        source = f"agent run ({run.get('version')}, {run.get('model')})" if run else "officer, no agent"
        def make(aid):
            ap = {"id": aid, "set": body.set, "case": case.case_id, "status": "awaiting_sanction",
                  "blind": blind(aid), "source": source,
                  "facts": N.facts_section(r, case.file, cc.conflicts, case.questions),
                  "recommendation": {"outcome": r.outcome, "amount": r.amount, "eligible":
                                     r.eligibility.eligible if r.eligibility else None,
                                     "deviations": r.deviations, "approver": r.approver,
                                     "conditions": r.conditions,
                                     "lines": N.recommendation_section(r)},
                  "terms": CL.terms(case.file, r, case.rules), "note": note, "events": [], "decision": None, "review": None}
            event(ap, "created", source=source)
            return ap
        ap = db.appraisal_new(make)
        return {"id": ap["id"], "status": "awaiting_sanction", "blind": ap["blind"]}

    @api.get("/appraisals")
    def listing():
        return {"appraisals": [{k: ap[k] for k in ("id", "set", "status", "blind", "source")} | {"product": ap.get("product", "home_loan")} for ap in db.appraisal_all()]}

    @api.get("/appraisals/stats")
    def stats():
        every = db.appraisal_all()
        done = [ap for ap in every if ap["decision"]]
        def rate(xs):
            return round(100 * sum(x["decision"]["agrees"] for x in xs) / len(xs), 1) if xs else None
        codes: dict[str, int] = {}
        for ap in done:
            if not ap["decision"]["agrees"]:
                codes[ap["decision"]["reason_code"]] = codes.get(ap["decision"]["reason_code"], 0) + 1
        return {"appraisals": len(every), "decided": len(done),
                "agreement_pct_seen": rate([x for x in done if not x["blind"]]),
                "agreement_pct_blind": rate([x for x in done if x["blind"]]),
                "overrides": sum(not x["decision"]["agrees"] for x in done), "override_reasons": codes,
                "declines_awaiting_review": sum(x["status"] == "decline_awaiting_review" for x in every)}

    @api.get("/appraisals/{aid}")
    def one(aid: str):
        ap = get(aid)
        shown = bool(ap["decision"]) or (not ap["blind"] and any(e["what"] == "revealed" for e in ap["events"]))
        hide = () if shown else ("recommendation", "agrees")       # a blind case sent back: an earlier decline must not give the recommendation away
        earlier = [{"decision": {k: v for k, v in x["decision"].items() if k not in hide}, "review": x["review"]} for x in ap.get("earlier", [])]
        return {k: ap[k] for k in ("id", "set", "case", "status", "blind", "source", "facts", "decision", "review",
                                   "events")} | {"earlier": earlier, "product": ap.get("product", "home_loan"), "recommendation_shown": shown, "two_parts": bool((ap.get("terms") or {}).get("term_loan") and (ap.get("terms") or {}).get("cash_credit")),
                                                 "reasons": {k: v for k, v in OVERRIDE_REASONS.items()}}

    @api.post("/appraisals/{aid}/reveal")
    def reveal(aid: str, request: Request):
        role(request, DECIDERS, "the recommendation")
        ap = get(aid)
        if ap["blind"] and not ap["decision"]:
            raise HTTPException(409, "this case is in the blind sample: decide it first, then see the recommendation")
        event(ap, "revealed")
        db.appraisal_put(ap)
        return {"recommendation": ap["recommendation"], "note": ap["note"]}

    @api.post("/appraisals/{aid}/decision")
    def decide(aid: str, body: Decision, request: Request):
        role(request, DECIDERS, "a sanction decision")
        ap = get(aid)
        if ap["decision"]:
            raise HTTPException(409, "already decided")
        if not ap["blind"] and not any(e["what"] == "revealed" for e in ap["events"]):
            raise HTTPException(409, "read the facts, then ask for the recommendation (reveal) before you decide")
        if ap["status"] != "awaiting_sanction":
            raise HTTPException(409, f"this appraisal is {ap['status'].replace('_', ' ')}")
        if gate.on and auth.by() in ap.get("makers", ()):
            raise HTTPException(409, "whoever worked on a case does not decide it: another person signs it off")
        rec = ap["recommendation"]
        cap = rec["eligible"]
        amount = body.amount
        if body.decision == "decline":
            amount = None
        elif body.decision == "sanction":
            amount = amount if amount is not None else (rec["amount"] if rec["outcome"] in SANCTION else None)
            if amount is None:
                raise HTTPException(422, "give the amount to sanction")
        else:
            if amount is None or not 0 < amount:
                raise HTTPException(422, "modify needs the amount")
        if amount is not None and cap is None:
            raise HTTPException(422, "the calculator gave no amount for this case, so no amount can be sanctioned: send it back to the officer "
                                     "to settle what is missing, or decline it")
        if amount is not None and amount > cap:
            raise HTTPException(422, f"{_rupees(amount)} is more than {'was asked for' if ap.get('product') == 'business_loan' else 'the calculator allows'} ({_rupees(cap)})")
        cash_credit = None
        if ap.get("product") == "business_loan" and (t := ap.get("terms")) and amount:
            try:
                cash_credit = CB.split(t, {"amount": amount, "cash_credit": body.cash_credit})[1]
            except ValueError as e:
                raise HTTPException(422, str(e)) from None
        elif body.cash_credit is not None:
            raise HTTPException(422, "only the sanction of a business loan has a cash credit part")
        agrees = ((body.decision == "sanction" and rec["outcome"] in SANCTION and amount == rec["amount"])
                  or (body.decision == "decline" and rec["outcome"] == "decline"))
        text = (body.text or "").strip()
        if not agrees:
            if body.reason_code not in OVERRIDE_REASONS:
                raise HTTPException(422, "a decision that is not the recommendation needs a reason code: "
                                         + ", ".join(OVERRIDE_REASONS))
            if len(text) < 10:
                raise HTTPException(422, "and a line of text, 10 to 300 characters")
        if text and _IDENTITY.search(text):
            raise HTTPException(422, "the text looks like it holds a PAN or Aadhaar number")
        if body.decision != "decline" and rec["deviations"] and not (body.deviation_approved_by or "").strip():
            raise HTTPException(422, f"this case has deviations ({', '.join(rec['deviations'])}): name who approved "
                                     f"them ({rec['approver']})")
        ap["decision"] = {"decision": body.decision, "amount": amount, "agrees": agrees,
                          "reason_code": None if agrees else body.reason_code, "text": text or None,
                          "deviation_approved_by": body.deviation_approved_by, "by": auth.by(), "at": _now(),
                          "recommendation": rec["outcome"], "blind": ap["blind"]} | ({} if cash_credit is None else {"cash_credit": cash_credit})
        ap["status"] = "decline_awaiting_review" if body.decision == "decline" else (
            "sanctioned" if body.decision == "sanction" else "sanctioned_modified")
        event(ap, "decided", decision=body.decision, amount=amount, agrees=agrees)
        db.appraisal_put(ap)
        return {"status": ap["status"], "agrees": agrees,
                "recommendation": rec if ap["blind"] else None}

    @api.post("/appraisals/{aid}/review")
    def review(aid: str, body: Review, request: Request):
        role(request, DECIDERS, "reviewing a decline")
        ap = get(aid)
        if ap["status"] != "decline_awaiting_review":
            raise HTTPException(409, "only a decline awaiting review can be reviewed")
        if gate.on and auth.by() == ap["decision"]["by"]:
            raise HTTPException(409, "a second person reviews a decline, not the one who declined it")
        ap["review"] = {"agree": body.agree, "text": body.text.strip(), "by": auth.by(), "at": _now()}
        ap["status"] = "declined" if body.agree else "awaiting_sanction"
        if not body.agree:                       # back to the authority, with the decline, its reason and the review on record
            ap.setdefault("earlier", []).append({"decision": ap["decision"], "review": ap["review"]})
            ap["decision"] = None
        event(ap, "decline reviewed", agree=body.agree)
        db.appraisal_put(ap)
        return {"status": ap["status"]}

    @api.get("/appraisal/ui", include_in_schema=False)
    def page():
        return HTMLResponse((UI / "authority.html").read_text(encoding="utf-8"),
                            headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})

    @api.get("/appraisal/ui/app.js", include_in_schema=False)
    def script():
        return Response((UI / "authority.js").read_text(encoding="utf-8"), media_type="text/javascript",
                        headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})
