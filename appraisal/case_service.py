# The case manager's routes and page (ADR-034): an officer takes a case from its files to the sanctioning authority. Every change runs the
# automatic steps (case_manager.advance), and the answer says what is left for a person. The decision itself is on the authority's page
# (appraisal/service.py), which serves both kinds of loan. Synthetic cases only.
#
#   POST   /cases                                      {product, as_on}
#   GET    /cases, /cases/stats, /cases/{id}           the list; the counts; one case, without what was recommended or written for the authority
#   POST   /cases/{id}/files                           up to ten PDFs as base64, each with its password if it has one (used once, never kept)
#   GET    /cases/{id}/documents/{doc}/page?page=      a picture of a kept page
#   POST   /cases/{id}/documents/{doc}/confirm|kind|read-again     an officer's values; what an unsorted document is; one more reading
#   DELETE /cases/{id}/documents/{doc}
#   POST   /cases/{id}/facts|heads|checks|suggestions|bureau|loans|letter-sent|go-on|try-agent|reopen
#
# Makers are officers and admins. The authority may look at a case and send it back; an agent's key reaches none of these routes.
import base64, binascii, copy, datetime, hashlib, threading
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from appraisal import accept as K, case_manager as CM, completeness_agent as CO, memo_agent as MA
from appraisal.service import DECIDERS, MAKERS, UI
from precheck import application as AP, auth, bureau as BU, pdf_read as R, pdfs as P
from precheck.officer_ui import CSP_PAGE, HEADERS

class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")

class NewCase(_In):
    product: Literal[CM.PRODUCTS]
    as_on: datetime.date | None = None

class _V(_In):
    version: int = Field(ge=1)

class File(_In):
    data: str = Field(max_length=P.MAX_BYTES * 4 // 3 + 4, repr=False)
    password: str | None = Field(None, max_length=200, repr=False)

class Files(_V):
    files: list[File] = Field(min_length=1, max_length=R.MAX_FILES)
    assume: Literal[R.KINDS] | None = None

class Values(_V):
    fields: dict[str, Any] = Field(max_length=20)

class KindIs(_V):
    kind: Literal[R.KINDS]

class Typed(_V):
    typed: dict[str, Any] = Field(max_length=20)

class Head(_V):
    line: str = Field(max_length=260)
    head: str | None = Field(None, max_length=40)

class Clear(_V):
    code: str = Field(max_length=500)
    reason: str = Field(max_length=300)

class Keep(_V):
    id: str = Field(max_length=10)
    reason: str = Field(max_length=300)

class Pull(_V):
    report: str | None = Field(None, max_length=40, description="A mock report by name; else one picked by the case's id")

class Loans(_V):
    decisions: list[dict] = Field(max_length=40)

class Reason(_V):
    reason: str = Field(max_length=300)
    without_agent: bool = False

BALANCES = ("opening_balance", "closing_balance")           # of a bank statement: kept in paise, shown and typed in rupees

def in_paise(fields: dict) -> dict:
    """What an officer sent, with a statement's balances as the case keeps them. Anything that is not an amount goes on, to be refused there."""
    return {f: round(v * 100) if f in BALANCES and isinstance(v, (int, float)) and not isinstance(v, bool) else v for f, v in fields.items()}

def view(case: dict, w: dict) -> dict:
    """A case for a person. What the rules or an agent made of it is left out: the authority asks for that, after the facts (ADR-024)."""
    docs = []
    for d in case["docs"]:
        v = {f: x for f, x in d["values"].items() if f != "figures"}
        for f in BALANCES:
            if v.get(f) is not None:
                v[f] = v[f] / 100
        said = {f: x / 100 if f in BALANCES and x is not None else x for f, x in d["confirmed"].items()}
        docs.append({"id": d["id"], "kind": d["kind"], "name": CM.NAME.get(d["kind"]), "pages": len(d["pages"]), "told": d["told"], "locked": d["locked"],
                     "signature": d["signature"], "notes": d["notes"], "values": v, "figures": d["values"].get("figures"), "confirmed": said, "by": d["by"],
                     "why": {f: x for f, x in w["routes"].get(d["id"], {}).items() if x}, "deleted": d.get("deleted"),
                     "readers": [{"by": r["by"], "error": r["error"], "values": {f: x for f, x in r["values"].items() if d["agree"].get(f) == "differ"}} for r in d["reads"].values()]})
    runs = [{k: r[k] for k in ("agent", "purpose", "at", "version", "stop", "steps", "cost_usd")} for r in case["runs"]]
    return {k: case[k] for k in ("id", "product", "as_on", "status", "version", "sample", "typed", "facts", "heads", "cleared", "requests", "go_on", "without_agent",
                                 "appraisal", "events")} | {"documents": docs, "todo": w["todo"], "mismatches": w["mismatches"], "runs": runs, "tally": CM.tally(case),
                                                            "letter": CM.letter(case, w) if case["status"] == "open" else None}

def add(api: FastAPI, *, gate, db, images, readers, bureau, rules, client=None, papers=None) -> None:
    """papers: the SHA-256 of every file that may be added; None = any (ADR-040: the hosted demo takes its own papers only)."""
    locks: dict[str, threading.RLock] = {}
    guard = threading.Lock()

    def role(request: Request, allowed: set[str], what: str):
        r = getattr(request.state, "role", None)
        if gate.on and r not in allowed:
            raise HTTPException(403, f"{what}: only {' or '.join(sorted(allowed))}; you are {r}")

    def get(cid: str) -> dict:
        case = db.case_get(cid)
        if case is None:
            raise HTTPException(404, "no such case")
        return case

    def look(case: dict) -> dict:
        return CM.work(case, images, rules) if case["status"] == "open" else {"routes": {}, "todo": [], "mismatches": []}

    def change(cid: str, version: int, do, go: bool = True) -> dict:
        """One change to one case, then every step that needs nobody. All of it is saved, or nothing is."""
        with guard:
            lock = locks.setdefault(cid, threading.RLock())
        with lock:
            case = get(cid)
            if case["version"] != version:
                raise HTTPException(409, "the case was changed by someone else meanwhile; load it again")
            case = copy.deepcopy(case)
            try:
                do(case)
                w = CM.advance(case, images, readers=readers, bureau=bureau, client=client, db=db, rules=rules) if go else look(case)
                return view(db.case_put(case), w)
            except P.Refused as e:
                raise HTTPException({"too_big": 413, "not_pdf": 415}.get(e.code, 422), str(e), headers={"X-PDF-Refused": e.code}) from None
            except (CM.Refused, AP.Refused) as e:
                raise HTTPException(409, str(e)) from None
            except CM.CaseError as e:
                raise HTTPException(422, str(e)) from None

    @api.post("/cases", status_code=201)
    def create(body: NewCase, request: Request):
        role(request, MAKERS, "starting a case")
        try:
            case = db.case_put(CM.new(body.product, auth.by(), body.as_on, rules))
        except CM.CaseError as e:
            raise HTTPException(422, str(e)) from None
        return view(case, look(case))

    @api.get("/cases")
    def listing(request: Request):
        role(request, MAKERS | DECIDERS, "the cases")
        return {"cases": [{k: c[k] for k in ("id", "product", "status", "version", "appraisal")} | {"documents": len(c["docs"]), "at": c["events"][-1]["at"]} for c in db.case_all()]}

    @api.get("/cases/stats")
    def stats(request: Request):
        """What ADR-034 is judged by: how much of the confirming the checks took over, by document kind."""
        role(request, MAKERS | DECIDERS, "the counts")
        every, kinds = db.case_all(), {}
        for c in every:
            for d in c["docs"]:
                k = kinds.setdefault(d["kind"] or "not known", {"documents": 0, "by_checks": 0, "by_officer": 0, "corrected": 0})
                k["documents"] += 1
                k["by_checks"] += sum(x == CM.CHECKS for x in d["by"].values())
                k["by_officer"] += sum(x != CM.CHECKS for x in d["by"].values())
        for c in every:
            by = {d["id"]: d["kind"] for d in c["docs"]}
            for e in c["events"]:
                if e["what"] == "document confirmed" and (k := by.get(e["document"])):
                    kinds[k]["corrected"] += len(e["corrected"])
        return {"cases": len(every), "with_authority": sum(c["status"] == "with_authority" for c in every), "in_sample": sum(c["sample"] for c in every), "kinds": kinds,
                "agent_cost_usd": round(sum(r["cost_usd"] or 0 for c in every for r in c["runs"]), 4),
                "agent_stops": sum(r["stop"] != "submitted" for c in every for r in c["runs"])}

    @api.get("/cases/{cid}")
    def one(cid: str, request: Request):
        role(request, MAKERS | DECIDERS, "a case")
        case = get(cid)
        return view(case, look(case))

    @api.post("/cases/{cid}/files")
    async def files(cid: str, request: Request):
        """The body is read by hand: a body the framework refuses is repeated in its answer, and this one can hold passwords."""
        role(request, MAKERS, "adding files")
        raw = bytearray()
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > P.MAX_BYTES * 4 // 3 + 10_000:
                raise HTTPException(413, "the files are over 20 MB together")
        try:
            body = Files.model_validate_json(bytes(raw))
            data = [(base64.b64decode(f.data, validate=True), f.password or None) for f in body.files]
        except (ValidationError, binascii.Error):
            raise HTTPException(422, f"send the case's version and 1 to {R.MAX_FILES} files, each with its data in base64") from None
        if papers is not None and any(hashlib.sha256(d).hexdigest() not in papers for d, _ in data):        # before the file is opened
            raise HTTPException(403, "only the demo's own sample papers can be added here; nothing was read or kept")
        who = auth.by()
        return await run_in_threadpool(change, cid, body.version, lambda c: CM.add_files(c, data, images, readers, who, body.assume))

    @api.get("/cases/{cid}/documents/{did}/page")
    def page(cid: str, did: str, request: Request, page: int = 1):
        role(request, MAKERS | DECIDERS, "a document")
        case = get(cid)
        d = next((d for d in case["docs"] if d["id"] == did), None)
        if d is None or not 1 <= page <= len(d["pages"]):
            raise HTTPException(404, "no such page")
        data = images.get(cid, d["sha"])
        if data is None:
            raise HTTPException(410 if d.get("deleted") else 404, "the page is no longer kept")
        return Response(P.picture_of(data, page), media_type="image/png", headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})

    def maker(path: str, model, do, go: bool = True, allowed=MAKERS):
        """A route that changes a case: a role check, the body, one function of the case manager."""
        def route(cid: str, body: model, request: Request, did: str | None = None):
            role(request, allowed, "changing a case")
            return change(cid, body.version, lambda c: do(c, body, did, auth.by()), go)
        api.post(path, name=path.rsplit("/", 1)[-1])(route)

    maker("/cases/{cid}/documents/{did}/confirm", Values, lambda c, b, did, by: CM.confirm(c, did, in_paise(b.fields), by))
    maker("/cases/{cid}/documents/{did}/kind", KindIs, lambda c, b, did, by: CM.reread(c, did, images, readers, by, b.kind))
    maker("/cases/{cid}/documents/{did}/read-again", _V, lambda c, b, did, by: CM.reread(c, did, images, readers, by))
    maker("/cases/{cid}/facts", Typed, lambda c, b, did, by: CM.type_facts(c, b.typed, by))
    maker("/cases/{cid}/heads", Head, lambda c, b, did, by: CM.put_head(c, b.line, b.head, by))
    maker("/cases/{cid}/checks", Clear, lambda c, b, did, by: CM.clear(c, b.code, b.reason, by, images))
    maker("/cases/{cid}/suggestions", Keep, lambda c, b, did, by: CO.keep(c, b.id, b.reason, by))
    maker("/cases/{cid}/loans", Loans, lambda c, b, did, by: CM.decide_loans(c, b.decisions, by))
    maker("/cases/{cid}/letter-sent", _V, lambda c, b, did, by: CM.letter_sent(c, by))
    maker("/cases/{cid}/go-on", Reason, lambda c, b, did, by: CM.go_on(c, b.reason, by, b.without_agent))
    maker("/cases/{cid}/try-agent", _V, lambda c, b, did, by: CM.try_agent_again(c, by))
    maker("/cases/{cid}/reopen", Reason, lambda c, b, did, by: CM.reopen(c, b.reason, by, db), go=False, allowed=MAKERS | DECIDERS)

    @api.post("/cases/{cid}/bureau")
    def pull(cid: str, body: Pull, request: Request):
        role(request, MAKERS, "a bureau check")
        def do(c):
            try:
                CM.pull_bureau(c, bureau, auth.by(), body.report)
            except KeyError:
                raise CM.CaseError("no such mock report") from None
            except BU.Unavailable as e:
                raise CM.Refused(str(e)) from None
        return change(cid, body.version, do)

    @api.delete("/cases/{cid}/documents/{did}")
    def drop(cid: str, did: str, version: int, request: Request):
        role(request, MAKERS, "changing a case")
        return change(cid, version, lambda c: CM.discard(c, did, images, auth.by()))

    @api.get("/case/ui", include_in_schema=False)
    def ui():
        return HTMLResponse((UI / "case.html").read_text(encoding="utf-8"), headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})

    @api.get("/case/ui/app.js", include_in_schema=False)
    def script():
        return Response((UI / "case.js").read_text(encoding="utf-8"), media_type="text/javascript", headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})

    @api.get("/case/ui/options")
    def options():
        """The lists the page offers. No case data."""
        from precheck import schema as S
        lit = lambda model, f: next((list(a.__args__) for a in getattr(model.model_fields[f].annotation, "__args__", ()) if hasattr(a, "__args__")),
                                    [x for x in getattr(model.model_fields[f].annotation, "__args__", ()) if isinstance(x, str)])
        return {"kinds": {k: CM.NAME[k] for k in R.KINDS}, "facts": MA.FACTS, "leave_out": BU.REASONS, "reports": sorted(bureau.named) if hasattr(bureau, "named") else [],
                "purpose": lit(S.Loan, "purpose"), "type": lit(S.Applicant, "type"), "constitution": lit(S.Applicant, "constitution"),
                "property_type": lit(S.Property, "type"), "documents": list(S.Doc.__args__), "checks": K.VERSION}
