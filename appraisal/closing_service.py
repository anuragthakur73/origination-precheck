# The closing's routes and page (ADR-036): an officer takes a sanctioned home or business loan to the point where nothing is open; another person releases it. The work is
# closing.py's; here are the roles, one change at a time, and the views. Synthetic cases only: nothing is sent and no money moves.
#
#   POST /closings                         {appraisal}     officer, admin
#   GET  /closings, /closings/{id}         the list, with the sanctioned loans that have none yet; one, with what blocks its handover worked out afresh
#   GET  /closings/{id}/kfs, /letter       the texts for the borrower
#   POST /closings/{id}/kfs|kfs-accepted|letter|letter-accepted|met|open-again|deed|paper|agent|cancel      officer, admin
#   POST /closings/{id}/stock              a business borrower's stock statement: code works out the drawing power (ADR-043); officer, admin
#   POST /closings/{id}/condition          the authority's own condition, before the letter
#   POST /closings/{id}/handover           authority, admin: refused with every reason while anything is open
#   POST /rc/check                         a car's registration certificate against its loan (DB-VL-015); read, compared, not kept
import base64, binascii, copy, datetime, threading
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from appraisal import closing as C, closing_agent as CA, closing_business as CB, kfs as K
from appraisal.service import DECIDERS, MAKERS, UI
from precheck import application as AP, auth, pdfs as P, rc as RC
from precheck.officer_ui import CSP_PAGE, HEADERS

class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Start(_In):
    appraisal: str = Field(max_length=20)

class _V(_In):
    version: int = Field(ge=1)

class Given(_In):
    amount: int = Field(ge=0)
    basis: Literal["actual", "upper_limit"] = "actual"

class Kfs(_V):
    benchmark: float = Field(gt=0, lt=30, description="RBI's repo rate in force, % a year")
    language: str = Field(max_length=40)
    charges: dict[Literal[K.TYPED], Given]

class Accepted(_V):
    explained: bool
    understood: bool
    accepted: bool

class Met(_V):
    condition: str = Field(max_length=5)
    evidence: str = Field(max_length=300)

class Again(_V):
    condition: str = Field(max_length=5)
    reason: str = Field(max_length=300)

class Words(_V):
    text: str = Field(max_length=300)

class Stock(_V):
    as_at: datetime.date
    stock: int = Field(ge=0, le=10**11)
    trade_creditors: int = Field(ge=0, le=10**11)
    debtors_within_90_days: int = Field(ge=0, le=10**11)

class Deed(_V):
    on: datetime.date

class Certificate(_In):
    data: str = Field(max_length=P.MAX_BYTES * 4 // 3 + 4, repr=False)
    password: str | None = Field(None, max_length=200, repr=False)
    chassis: str = Field(max_length=30)
    engine: str = Field(max_length=30)
    disbursed_on: datetime.date

BANK = "Demo Bank"

def add(api: FastAPI, *, gate, db, rules, client=None) -> None:
    guard = threading.RLock()                          # one change at a time: a closing changes a few times a day

    def role(request: Request, allowed: set[str], what: str):
        r = getattr(request.state, "role", None)
        if gate.on and r not in allowed:
            raise HTTPException(403, f"{what}: only {' or '.join(sorted(allowed))}; you are {r}")

    def get(cid: str) -> dict:
        c = db.closing_get(cid)
        if c is None:
            raise HTTPException(404, "no such closing")
        return c

    def view(c: dict) -> dict:
        here = c["status"] == "open"
        return c | {"blocks": C.blocks(c, db.appraisal_get(c["appraisal"]), rules) if here else [], "draft": C.draft(c) if here else None, "pay_by": C.pay_by(c, rules) if here else None,
                    "after": C.after_handover(c, rules), "today": C.today(c).isoformat(), "charge_names": {k: K.NAMES[k] for k in CB.TYPED} if C.business(c) else K.NAMES,
                    "agent_on": client is not None and not C.business(c), "draft_policy": C.business(c) and CB.policy(c["terms"]["policy_version"]).status != "approved"}

    def change(cid: str, version: int, do) -> dict:
        with guard:
            c = copy.deepcopy(get(cid))
            if c["version"] != version:
                raise HTTPException(409, "the closing was changed by someone else meanwhile; load it again")
            try:
                do(c)
                return view(db.closing_put(c))
            except (C.Refused, AP.Refused) as e:
                raise HTTPException(409, str(e)) from None
            except (C.ClosingError, K.KfsError) as e:
                raise HTTPException(422, str(e)) from None

    @api.post("/closings", status_code=201)
    def create(body: Start, request: Request):
        role(request, MAKERS, "starting a closing")
        ap = db.appraisal_get(body.appraisal)
        if ap is None:
            raise HTTPException(404, f"no appraisal {body.appraisal}")
        try:
            return view(db.closing_put(C.start(ap, auth.by(), rules)))
        except (C.Refused, AP.Refused) as e:
            raise HTTPException(409, str(e)) from None

    @api.get("/closings")
    def listing(request: Request):
        role(request, MAKERS | DECIDERS, "the closings")
        every = db.closing_all()
        have = {c["appraisal"] for c in every}
        return {"closings": [{k: c[k] for k in ("id", "appraisal", "status", "version")} | {"product": c.get("product", "home_loan"), "amount": c["terms"]["amount"], "open_conditions": len(C.outstanding(c)),
                                                                                         "overdue": any(x["overdue"] for x in C.after_handover(c, rules))} for c in every],
                "ready": [{"appraisal": a["id"], "product": a.get("product", "home_loan"), "amount": a["decision"]["amount"]} for a in db.appraisal_all()
                          if a["status"] in C.SANCTIONED and a.get("terms") and a["id"] not in have]}

    @api.get("/closings/{cid}")
    def one(cid: str, request: Request):
        role(request, MAKERS | DECIDERS, "a closing")
        return view(get(cid))

    @api.get("/closings/{cid}/{what}")
    def text(cid: str, what: Literal["kfs", "letter"], request: Request, number: str | None = None):
        role(request, MAKERS | DECIDERS, "a closing")
        c = get(cid)
        try:
            return PlainTextResponse(C.kfs_text(c, rules, number) if what == "kfs" else C.letter_text(c, rules), headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})
        except C.ClosingError as e:
            raise HTTPException(404, str(e)) from None

    def step(path: str, model, do, allowed=MAKERS):
        """A route that changes a closing: a role check, the body, one function of closing.py."""
        def route(cid: str, body: model, request: Request):
            role(request, allowed, "changing a closing")
            return change(cid, body.version, lambda c: do(c, body, auth.by()))
        api.post("/closings/{cid}/" + path, name="closing " + path)(route)

    step("kfs", Kfs, lambda c, b, by: C.issue_kfs(c, {k: g.model_dump() for k, g in b.charges.items()}, b.benchmark, b.language, by, rules))
    step("kfs-accepted", Accepted, lambda c, b, by: C.accept_kfs(c, b.explained, b.understood, b.accepted, by))
    step("letter", _V, lambda c, b, by: C.issue_letter(c, by))
    step("letter-accepted", _V, lambda c, b, by: C.accept_letter(c, by))
    step("met", Met, lambda c, b, by: C.meet(c, b.condition, b.evidence, by))
    step("open-again", Again, lambda c, b, by: C.unmeet(c, b.condition, b.reason, by))
    step("stock", Stock, lambda c, b, by: C.set_stock(c, b.as_at, b.stock, b.trade_creditors, b.debtors_within_90_days, by, rules))
    step("deed", Deed, lambda c, b, by: C.set_deed(c, b.on, by))
    step("paper", Words, lambda c, b, by: C.add_paper(c, b.text, by))
    step("cancel", Words, lambda c, b, by: C.cancel(c, b.text, by))
    step("condition", Words, lambda c, b, by: C.add_condition(c, b.text, by), allowed=DECIDERS)
    step("handover", _V, lambda c, b, by: C.hand_over(c, db.appraisal_get(c["appraisal"]), by, rules, separate=gate.on), allowed=DECIDERS)

    def ask(c, b, by):
        if client is None:
            raise C.Refused("the assistant is not switched on here: match the papers yourself; the draft uses the conditions' own words")
        if C.business(c):                              # its instructions and its test are about home loans (ADR-037)
            raise C.Refused("the assistant has been tested on home loans only: match the papers yourself")
        if len(c["runs"]) >= 4:
            raise C.Refused("the assistant has run four times on this loan")
        CA.run(c, client)
    step("agent", _V, ask)

    @api.post("/rc/check")
    async def certificate(request: Request):
        """The body is read by hand, as in case_service: it can hold a password, and a refused body is otherwise repeated in the answer."""
        role(request, MAKERS, "checking a registration certificate")
        raw = bytearray()
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > P.MAX_BYTES * 4 // 3 + 10_000:
                raise HTTPException(413, "the file is over 20 MB")
        try:
            b = Certificate.model_validate_json(bytes(raw))
            data = base64.b64decode(b.data, validate=True)
        except (ValidationError, binascii.Error):
            raise HTTPException(422, "send the PDF in base64, the chassis and engine numbers from the invoice, and the date of disbursement") from None
        now = max(datetime.datetime.now(C.IST).date(), b.disbursed_on)      # synthetic loans can be dated ahead, as in closing.today
        pol = rules.in_force("vehicle_loan", b.disbursed_on)
        if pol is None:
            raise HTTPException(422, f"no car-loan policy was in force on {b.disbursed_on}")
        try:
            got = await run_in_threadpool(RC.read, data, b.password)
            found = RC.check(got["values"], {"chassis": b.chassis, "engine": b.engine, "disbursed_on": b.disbursed_on, "bank": BANK}, pol.params("DB-VL-015"), now)
        except P.Refused as e:
            raise HTTPException({"too_big": 413, "not_pdf": 415}.get(e.code, 422), str(e)) from None
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        return got | {"findings": found, "note": "Read by fixed rules. Compare every value with the certificate; nothing was kept."}

    @api.get("/closing/ui", include_in_schema=False)
    def ui():
        return HTMLResponse((UI / "closing.html").read_text(encoding="utf-8"), headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})

    @api.get("/closing/ui/app.js", include_in_schema=False)
    def script():
        return Response((UI / "closing.js").read_text(encoding="utf-8"), media_type="text/javascript", headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})
