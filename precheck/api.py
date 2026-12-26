# The application service (Project 2, Week 14 S3; ADR-008). FastAPI over precheck/application.py.
#
# run:  uvicorn --factory precheck.api:create_app --port 8100      (applications in logs/applications.sqlite)
#
#   POST /applications                      {product, as_on?}                  -> 201, the new draft
#   GET  /applications?state=...            a short line per application
#   GET  /applications/{id}                 the whole record, events included
#   PUT  /applications/{id}/file            {version, loan_file}               -> the record; facts recorded as typed
#   POST /applications/{id}/state           {version, to, reason?}             -> the record
#   POST /applications/{id}/precheck        {version}                          -> report, or the officer's questions
#   POST /applications/{id}/precheck/answers {version, run, answers}           -> report, or more questions
#   POST   /applications/{id}/documents?version=&applicant=&kind=   the image as the body (PNG or JPEG) -> the record;
#          kind salary_slip (default) or itr (Week 15 S5: a self-employed applicant's return)
#   POST   /applications/{id}/documents/pdf?version=&applicant=&assume=&person=   a PDF as the body, its password (if any) in
#          X-PDF-Password -> {application, read}: each salary slip and return in it becomes a document (ADR-029)
#   POST   /pdf/read?assume=                                   the same reading, kept nowhere: for a look, and for bank statements
#   POST   /pdf/read-together {files: [{data, password?}], assume?}   several PDFs of one borrower (base64), read and compared as one:
#          accounts, computation, returns, GST and Udyam certificates (ADR-031); kept nowhere
#   GET    /applications/{id}/documents/{doc}/image?page=     the image, for the officer to read against (a PDF's page as PNG)
#   POST   /applications/{id}/documents/{doc}/confirm {version, fields}  -> the record; the officer's five values
#   POST   /applications/{id}/documents/{doc}/count {version, reason}    -> the record; count a month well above the rest
#   DELETE /applications/{id}/documents/{doc}?version=        -> the record; facts it had filled leave the file too
#   GET    /applications/{id}/income/{applicant}              what the confirmed slips would fill, and what stops them
#   POST   /applications/{id}/income/{applicant}/fill {version} -> the record; facts sourced to the slips
#   POST   /applications/{id}/bureau/{applicant} {version, case?}  -> the record; pulls a report from the MOCK bureau (S4)
#   GET    /applications/{id}/bureau/{applicant}              the report, the open loans to decide, what to look at
#   POST   /applications/{id}/bureau/{applicant}/confirm {version, decisions, also?} -> the record; facts sourced to the bureau
#   DELETE /applications/{id}/bureau/{applicant}?version=     -> the record; facts it had filled leave the file too
#
# Errors: 404 no such application; 409 the state or version doesn't allow it (Refused: reload, or move the
# application first); 422 the data is invalid (malformed file, identity field). A refused change changes nothing.
# Every write names the version it was read at, so two officers editing at once can't overwrite each other.
#   POST   /applications/{id}/suggestions/{sid} {version, decision, note?, case?}  -> the record; the officer accepts or
#          ignores one of the agent's suggestions (accepting a bureau pull pulls the report, as the officer)
# The file-completeness agent's tools (Week 19 S2, ADR-020; only an agent key, and an agent key only these):
#   GET  /agent/applications/{id}               the record without notes, events or images (precheck/agent_tools.py)
#   GET  /agent/applications/{id}/documents     per document: the readers' and the officer's five fields, and status
#   GET  /agent/applications/{id}/policy        the rules in force for the file's product and date
#   GET  /agent/switches                        each kill switch on or off
#   POST /agent/applications/{id}/documents/{doc}/read {version}   run the configured reader(s) on a document not yet read
#   POST /agent/applications/{id}/preview       the engine's verdict on the file as it stands; stores nothing
#   POST /agent/applications/{id}/suggestions {version, text, reason, item?}         add_pending_item
#   POST /agent/applications/{id}/bureau/{applicant}/request {version, reason}      request_bureau_pull (officer approves)
#   The writes above answer with the agent's own view of the record (as GET /agent/applications/{id}), never the record.
# Week 19 S3 (the loop, precheck/agent_loop.py):
#   POST /agent/applications/{id}/runs {version?, model?}  a run starts; 503 and a switched_off event if the agent is off
#   POST /agent/applications/{id}/policy/ask {question}    ask_policy: 1A /v1/mask then /v1/answer; 503 if 1A can't
#   POST /agent/runs/{run}/finish {stop, steps, summary, cost_usd?}   the run's end: an agent_run event on the record
#   Every call by an agent key is kept in the store's agent_calls (at, run, step, route, status, the model's stated
#   reason), sent as X-Agent-Run, X-Agent-Step, X-Agent-Reason (percent-encoded). With X-Agent-Version the call is
#   refused (409, X-Agent-Stop: edited) if the record has changed since; with the agent's kill switch on (or KILL_SWITCH)
#   every tool is refused (503, X-Agent-Stop: switched_off) and the officer works the file as before. finish is never
#   refused for either: a run's end is always recorded.
#   GET /ui  the officer page: sign in with your key, pre-check a file, read the report (Week 18 S1, ADR-019)
# Auth (Week 17, ADR-017): one API key per named user (precheck/auth.py); every change is recorded as by that user.
# Without users (local runs, tests) auth is off and changes are by "officer": bind it to 127.0.0.1 only. GET /health is
# open (the host's check); GET /me says who you are. LOANPRECHECK_RETENTION_DAILY=1 runs the retention job (ADR-016) at
# start and every 24 hours inside the service.
#
# Pre-check (S4): the LangGraph workflow of 1B, unchanged (precheck/graph.py). A missing fact pauses it; the run is
# kept in logs/precheck_runs.sqlite and the application remembers it (paused_run) until the officer answers (a value,
# or null = not available yet). Answered facts are written into the loan file as typed by the officer; the report is
# stored and the application moves to checked. Notes are masked by 1A first (LOANPRECHECK_1A=http://127.0.0.1:8000);
# without 1A a file with notes is refused with 503 and nothing is processed (fail closed, as the CLI).
#
# Documents (Week 15 S1, ADR-009): images are kept in logs/documents/, outside the record, and deleted when discarded.
# A document works with no reader at all: the officer types the five fields from the image. Synthetic slips only.
# LOANPRECHECK_READER=model (S2, ADR-010) has Claude read each slip on upload - THE IMAGE LEAVES THIS PC. =ocr (S3, ADR-011)
# reads it here with Tesseract; =model,ocr does both. LOANPRECHECK_ITR_READER=model reads ITRs (S5, ADR-013; no OCR for ITRs).
# Off by default.
import asyncio, base64, binascii, contextlib, copy, datetime, hashlib, json, logging, os, pathlib, sqlite3, urllib.parse
from typing import Any, Literal
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from precheck import agent_tools as T, application as A, audit, auth, bureau as B, consistency as C, documents as D, governance, graph as G, incidents, killswitch, officer_ui, pdf_read, pdfs, readers as R
from precheck.flow import Rejected, _set
from precheck.onea import HttpOneA, MaskUnavailable
from precheck.rules import SnapshotRules
from precheck.schema import Product

LOGS = pathlib.Path(__file__).resolve().parent.parent / "logs"
DB, RUNS, IMAGES = LOGS / "applications.sqlite", LOGS / "precheck_runs.sqlite", LOGS / "documents"
MAX_IMAGE = 5 * 1024 * 1024
MAGIC = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg"}      # decided by content, not by what the caller says

class Images:
    """Document images, one file each; in memory when no folder is given (tests)."""
    def __init__(self, folder: pathlib.Path | None = None):
        self.folder, self._mem = folder, {}

    def _path(self, aid: str, sha: str) -> pathlib.Path:
        return self.folder / aid / sha                 # both are checked patterns, never caller text

    def put(self, aid: str, sha: str, data: bytes):
        if self.folder is None:
            self._mem[aid, sha] = data
        else:
            self._path(aid, sha).parent.mkdir(parents=True, exist_ok=True)
            self._path(aid, sha).write_bytes(data)

    def get(self, aid: str, sha: str) -> bytes | None:
        if self.folder is None:
            return self._mem.get((aid, sha))
        p = self._path(aid, sha)
        return p.read_bytes() if p.exists() else None

    def drop(self, aid: str, sha: str):
        if self.folder is None:
            self._mem.pop((aid, sha), None)
        else:
            self._path(aid, sha).unlink(missing_ok=True)

class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")

class NewApplication(_In):
    product: Product
    as_on: datetime.date | None = Field(None, description="Date the file is checked on; default today")

class FileUpdate(_In):
    version: int = Field(ge=1)
    loan_file: dict

class StateChange(_In):
    version: int = Field(ge=1)
    to: A.State
    reason: str | None = Field(None, max_length=200, description="Why it goes back; no names or identifiers")

class Close(_In):
    version: int = Field(ge=1)
    outcome: A.Outcome
    reason: str | None = Field(None, max_length=200, description="Needed for declined or withdrawn; no names or identifiers")

class PrecheckRun(_In):
    version: int = Field(ge=1)

class Answers(_In):
    version: int = Field(ge=1)
    run: str = Field(max_length=40)
    answers: dict[str, Any] = Field(description="question id -> value, or null if not available yet")

class Confirm(_In):
    version: int = Field(ge=1)
    fields: dict = Field(description="The five fields of a salary slip or a return, as the document's kind needs")

class Count(_In):
    version: int = Field(ge=1)
    reason: str | None = Field(description="Why this month is regular pay; null leaves it out again. No names")

class Pull(_In):
    version: int = Field(ge=1)
    case: str | None = Field(None, max_length=40, description="A case in precheck/mock_bureau.json; else one picked by id")

class Decide(_In):
    version: int = Field(ge=1)
    decisions: list[B.Decision] = Field(max_length=40, description="One for every open loan on the report")
    also: list[B.ExistingLoan] = Field([], max_length=10, description="Loans the report doesn't show")

class ClearCheck(_In):
    version: int = Field(ge=1)
    item: str = Field(pattern=r"^check:", max_length=80, description="The finding's item, from GET .../checks")
    reason: str = Field(min_length=5, max_length=300, description="Why the figures are right as they stand")

class Decision(_In):
    version: int = Field(ge=1)
    decision: Literal["accepted", "ignored"]
    note: str | None = Field(None, max_length=200, description="Why, if you like; no names or identifiers")
    case: str | None = Field(None, max_length=40, description="Bureau pull: a mock bureau case, as for a pull")

class Suggest(_In):
    version: int = Field(ge=1)
    text: str = Field(min_length=5, max_length=200)
    reason: str = Field(min_length=5, max_length=300)
    item: str | None = Field(None, max_length=80)

class BureauRequest(_In):
    version: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=300)

class RunStart(_In):
    version: int | None = Field(None, ge=1, description="If given, the run starts only at this version")
    model: str | None = Field(None, max_length=60)

class Ask(_In):
    question: str = Field(min_length=5, max_length=300, description="A policy question; no names or identifiers")

class Finish(_In):
    stop: str = Field(max_length=30)
    steps: int = Field(ge=0, le=100)
    summary: str = Field("", max_length=600)
    cost_usd: float | None = Field(None, ge=0, le=100)

class PrecheckOut(BaseModel):
    application: A.Application
    report: dict | None = None                         # when the pre-check finished
    questions: list[dict] | None = None                # when it is waiting for the officer
    run: str | None = None
    error: str | None = None                           # the last answers would have made an invalid file

class Line(BaseModel):
    application_id: str
    product: str
    state: str
    version: int
    updated_at: datetime.datetime
    last_status: str | None

def _plain(x):
    return json.loads(json.dumps(x, default=str))      # dates -> ISO strings, as the CLI's --json prints them

LOG = logging.getLogger("precheck")

async def _retention_daily(store, images, every: float = 86400, sleep=asyncio.sleep):
    """ADR-016's job, inside the service (one always-on machine, Week 17): at start, then every 24 hours. `sleep` is
    replaced in tests, so they count runs instead of racing the clock (20 Dec 2026: the 0.1 s version failed now and then)."""
    from precheck import retention
    while True:
        try:
            done = await asyncio.to_thread(retention.run, store, images, datetime.date.today())
            LOG.warning("retention: %d application(s) done on %s", len(done), datetime.date.today())
        except Exception as e:                         # a failed run is logged and tried again tomorrow, never fatal
            LOG.exception("retention run failed")
            try:                                       # and is an incident (ADR-021): images may be kept past their date
                await asyncio.to_thread(incidents.record_failure, store, "retention_failed", "the retention job failed",
                                        {"error": type(e).__name__, "day": datetime.date.today().isoformat()})
            except Exception:
                LOG.exception("could not record the retention failure as an incident")
        await sleep(every)

async def _incidents_hourly(store, every: float = 3600, sleep=asyncio.sleep):
    """ADR-021's detection and escalation: at start, then every hour. A failed check is logged, never fatal."""
    while True:
        try:
            r = await asyncio.to_thread(incidents.check, store)
            if r["opened"] or r["escalated"]:
                LOG.warning("incidents: %d opened, %d escalated", len(r["opened"]), len(r["escalated"]))
        except Exception:
            LOG.exception("incident check failed")
        await sleep(every)

def create_app(store: A.Store | None = None, rules=None, onea=None, checkpointer=None,
               images: Images | None = None, readers: dict | None = None, bureau=None,
               itr_readers: dict | None = None, users: dict | None = None, statement_readers: dict | None = None,
               business_readers: dict | None = None, report_readers: dict | None = None, case_client=None, papers: frozenset | None = None) -> FastAPI:
    gate = auth.Gate(auth.load_users() if users is None else users)     # refuses to start if required and none are set
    if store is None:
        LOGS.mkdir(exist_ok=True)
        images = images or Images(pathlib.Path(os.environ.get("LOANPRECHECK_IMAGES", str(IMAGES))))
        store = A.Store(os.environ.get("LOANPRECHECK_DB", str(DB)))
        if checkpointer is None:
            from langgraph.checkpoint.sqlite import SqliteSaver
            conn = sqlite3.connect(os.environ.get("LOANPRECHECK_RUNS", str(RUNS)), check_same_thread=False)
            checkpointer = SqliteSaver(conn)
    if checkpointer is None:
        from langgraph.checkpoint.memory import InMemorySaver
        checkpointer = InMemorySaver()
    if os.environ.get("LOANPRECHECK_AUTH") == "required" and os.environ.get("LOANPRECHECK_1A") \
            and not os.environ.get("LOANPRECHECK_1A_TOKEN"):        # hosted: 1A refuses calls without it (ADR-017)
        raise auth.ConfigError("LOANPRECHECK_1A is set but LOANPRECHECK_1A_TOKEN is not; refusing to start")
    if onea is None and os.environ.get("LOANPRECHECK_1A"):
        onea = HttpOneA(os.environ["LOANPRECHECK_1A"])
    images = images or Images()
    readers = R.from_env() if readers is None else readers
    itr_readers = R.itr_from_env() if itr_readers is None else itr_readers
    if statement_readers is None:
        from appraisal.readers import statement_from_env
        statement_readers = statement_from_env()
    if business_readers is None:                       # the accounts and the two certificates (ADR-031)
        from appraisal.readers import certificates_from_env, financials_from_env
        business_readers = financials_from_env() | certificates_from_env()
    # image readers for a PDF's pages: OCR is not among them (its rules want a photo of one slip), the PDF has text rules instead
    pdf_readers = {"salary_slip": {k: r for k, r in readers.items() if k != "ocr"}, "itr": itr_readers, "bank_statement": statement_readers} \
        | {k: {"model": r} for k, r in business_readers.items()}
    if report_readers is None:                         # the valuer's and the advocate's reports, in a case's PDFs (ADR-034)
        from appraisal.readers import legal_from_env, valuation_from_env
        report_readers = {"valuation_report": valuation_from_env(), "legal_report": legal_from_env()}
    pdf_readers |= report_readers
    if case_client is None and (wanted := os.environ.get("LOANPRECHECK_CASE_AGENTS", "").strip()):      # off unless asked for: they cost money
        if wanted != "on":
            raise SystemExit(f"LOANPRECHECK_CASE_AGENTS: {wanted!r} is not known (known: on)")
        from appraisal.agent import live_client
        case_client = live_client()
    bureau = bureau or B.MockBureau()
    rules = rules or SnapshotRules()
    graph = G.build(rules, checkpointer, onea)
    @contextlib.asynccontextmanager
    async def lifespan(_):
        tasks = []
        if os.environ.get("LOANPRECHECK_RETENTION_DAILY") == "1":
            tasks.append(asyncio.create_task(_retention_daily(store, images)))
        if os.environ.get("LOANPRECHECK_INCIDENTS_HOURLY") == "1":
            tasks.append(asyncio.create_task(_incidents_hourly(store)))
        yield
        for task in tasks:
            task.cancel()

    api = FastAPI(title="origination-precheck applications", version="0.3 (Project 2, Week 17)", lifespan=lifespan,
                  dependencies=[Depends(gate)],
                  description="Demo Bank (fictional), synthetic files only. Never predicts the credit decision.")
    api.state.gate = gate

    @api.middleware("http")
    async def agent_calls(request: Request, call_next):
        """Every call an agent key makes, allowed or refused, kept with its run, step and stated reason (ADR-020, S3)."""
        response = await call_next(request)
        if getattr(request.state, "role", None) == "agent":
            h = request.headers
            step = h.get("x-agent-step")
            reason = urllib.parse.unquote(h.get("x-agent-reason") or "")[:300] or None
            run = h.get("x-agent-run") or getattr(request.state, "agent_run", None)   # a run's start: the run it made
            await run_in_threadpool(store.call_log, request.state.user, run,
                                    int(step) if step and step.isdigit() else (0 if run and not h.get("x-agent-run") else None),
                                    request.method, request.url.path, response.status_code, reason)
        return response
    killswitch.use(store.switches_on)                    # switches turned on through the service count (ADR-018)

    @api.get("/health")
    def health():
        """For the host's health check: open, says nothing about any application."""
        return {"ok": True, "auth": "on" if gate.on else "off"}

    @api.get("/me")
    def me(request: Request):
        return {"user": auth.by(), "role": getattr(request.state, "role", None), "auth": "on" if gate.on else "off"}
    api.state.store, api.state.images = store, images

    def _get(aid: str) -> A.Application:
        app = store.get(aid)
        if app is None:
            raise HTTPException(404, f"no application {aid}")
        return app

    def _save(change, current: A.Application, version: int) -> A.Application:
        return _allowed(lambda: store.save(change(), current.version), current, version)

    def _allowed(change, current: A.Application, version: int) -> A.Application:
        if version != current.version:
            raise HTTPException(409, f"{current.application_id} is at version {current.version}, not {version}; "
                                     "reload and retry")
        try:
            return change()
        except A.Refused as e:
            raise HTTPException(409, str(e)) from None
        except A.ApplicationError as e:
            raise HTTPException(422, str(e)) from None

    def agent_on(request: Request):
        """On every agent tool but finish: the agent's own kill switch (and KILL_SWITCH), the run it names, and the version
        it last saw (ADR-020, S3). Fails closed: a refused call changes nothing."""
        if killswitch.off("completeness_agent"):
            raise HTTPException(503, "the completeness agent is switched off; the officer works the file as before",
                                headers={"X-Agent-Stop": "switched_off"})
        aid = request.path_params.get("aid")
        run = request.headers.get("x-agent-run")
        if run is not None:
            r = store.run_get(run)
            if r is None or r["by"] != auth.by() or r["ended"] is not None or (aid is not None and r["aid"] != aid):
                raise HTTPException(409, f"run {run} is not an open run of {auth.by()} on this application")
        seen = request.headers.get("x-agent-version")
        if seen is not None and aid is not None:
            cur = store.get(aid)
            if cur is not None and str(cur.version) != seen:
                raise HTTPException(409, f"{aid} changed during the run (version {cur.version}, the run saw {seen}); "
                                         "the run stops and the officer takes over", headers={"X-Agent-Stop": "edited"})

    def _not_agent():
        """Second line behind the allowlist (ADR-020) for routes that read what the agent must never see."""
        if A.is_agent(auth.by()):
            raise HTTPException(403, f"{auth.by()} is an agent: this route is not one of its tools")

    @api.post("/applications", status_code=201, response_model=A.Application)
    def create(body: NewApplication):
        try:
            return store.save(A.create(body.product, body.as_on, by=auth.by()), 0)
        except A.ApplicationError as e:
            raise HTTPException(422, str(e)) from None

    @api.get("/applications", response_model=list[Line])
    def list_(state: A.State | None = Query(None)):
        _not_agent()
        return [Line(application_id=a.application_id, product=a.product, state=a.state, version=a.version,
                     updated_at=a.events[-1].at, last_status=a.precheck.status if a.precheck else None)
                for a in store.list(state)]

    @api.get("/applications/{aid}", response_model=A.Application)
    def read(aid: str):
        _not_agent()
        return _get(aid)

    @api.put("/applications/{aid}/file", response_model=A.Application)
    def update_file(aid: str, body: FileUpdate):
        cur = _get(aid)
        return _save(lambda: A.update_file(cur, body.loan_file, by=auth.by()), cur, body.version)

    @api.post("/applications/{aid}/state", response_model=A.Application)
    def change_state(aid: str, body: StateChange):
        cur = _get(aid)
        return _save(lambda: A.move(cur, body.to, reason=body.reason, by=auth.by()), cur, body.version)

    @api.post("/applications/{aid}/close", response_model=A.Application)
    def close(aid: str, body: Close):
        """Submitted, declined (the officer did not submit it; never a credit decision) or withdrawn. Starts the retention
        clock: the document images are deleted 30 days later (Week 16 S3, ADR-016)."""
        cur = _get(aid)
        return _save(lambda: A.close(cur, body.outcome, body.reason, by=auth.by()), cur, body.version)

    @api.get("/applications/{aid}/checks")
    def checks(aid: str):
        """Consistency checks (ADR-022): open findings, each to correct or clear before the pre-check, and those the
        officer cleared."""
        cur = _get(aid)
        return {"open": A.open_checks(cur), "cleared": [c.model_dump(mode="json") for c in cur.cleared_checks],
                "ratio": C.RATIO}

    @api.post("/applications/{aid}/checks/clear", response_model=A.Application)
    def clear_check(aid: str, body: ClearCheck):
        """The officer checked a finding and the figures are right: kept, with the reason, for these values only."""
        cur = _get(aid)
        return _save(lambda: A.clear_check(cur, body.item, body.reason, by=auth.by()), cur, body.version)

    @api.get("/applications/{aid}/audit")
    def audit_view(aid: str):
        """Where every fact came from, readers vs officer, switches, pre-check, retention, events (Week 16 S3)."""
        _not_agent()
        return audit.view(_get(aid), runs=store.runs_for(aid), calls=store.calls)

    # -------------------------------------------------------------- documents (Week 15 S1)
    def _document(cur: A.Application, doc: str) -> D.Document:
        found = next((d for d in cur.documents if d.id == doc), None)
        if found is None:
            raise HTTPException(404, f"no document {doc} on {cur.application_id}")
        return found

    def _applicant(cur: A.Application, i: int):
        if not 0 <= i < len(cur.loan_file["applicants"]):
            raise HTTPException(404, f"no applicant {i} on {cur.application_id}")

    @api.post("/applications/{aid}/documents", status_code=201, response_model=A.Application)
    async def add_document(aid: str, request: Request, version: int = Query(ge=1), applicant: int = Query(0, ge=0),
                           kind: Literal["salary_slip", "itr"] = Query("salary_slip")):
        cur = _get(aid)
        _applicant(cur, applicant)
        data = b""
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_IMAGE:
                raise HTTPException(413, f"the image is over {MAX_IMAGE // 1024 // 1024} MB")
        kind_of_image = next((k for m, k in MAGIC.items() if data.startswith(m)), None)
        if kind_of_image is None:
            raise HTTPException(415, "send a PNG or JPEG image")
        sha = hashlib.sha256(data).hexdigest()
        media, use = kind_of_image, (readers if kind == "salary_slip" else itr_readers)
        add = lambda readings=None: A.add_document(cur, applicant, sha, media, len(data), readings, kind=kind, by=auth.by())
        if use:                                        # refuse first: an upload that can't be kept is never sent to a model
            _allowed(add, cur, version)
        readings = {name: await run_in_threadpool(r.read, data, media) for name, r in use.items()}
        new = _save(lambda: add(readings), cur, version)
        images.put(aid, sha, data)                     # after the save: a refused upload leaves no image behind
        return new

    Kind = Literal[pdf_read.KINDS]

    async def _pdf_body(request: Request) -> bytes:
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > pdfs.MAX_BYTES:
                raise HTTPException(413, pdfs.WHY["too_big"])
        return bytes(data)

    def _password(request: Request) -> str | None:
        """Percent-encoded in a header, so it is in no URL and no access log; used for this one request."""
        return urllib.parse.unquote(request.headers.get("x-pdf-password") or "") or None

    def _refusing(work, *args) -> pdf_read.Result:
        try:
            return work(*args)
        except pdfs.Refused as e:
            raise HTTPException({"too_big": 413, "not_pdf": 415}.get(e.code, 422), str(e), headers={"X-PDF-Refused": e.code}) from None

    def _read_pdf(data: bytes, password: str | None, assume: str | None) -> pdf_read.Result:
        return _refusing(pdf_read.read, data, password, pdf_readers, assume)

    @api.post("/pdf/read")
    async def read_pdf(request: Request, assume: Kind | None = Query(None, description="The kind, for pages the rules can't tell")):
        """What is in this PDF, read and checked. Nothing is kept: not the file, not its password, not the values."""
        _not_agent()
        data = await _pdf_body(request)
        return (await run_in_threadpool(_read_pdf, data, _password(request), assume)).view()

    class PdfFile(_In):
        data: str = Field(max_length=pdfs.MAX_BYTES * 4 // 3 + 4, repr=False)
        password: str | None = Field(None, max_length=200, repr=False)

    class PdfFiles(_In):
        files: list[PdfFile] = Field(min_length=1, max_length=pdf_read.MAX_FILES)
        assume: Kind | None = None

    @api.post("/pdf/read-together")
    async def read_pdfs(request: Request):
        """Several files of one borrower, read and compared as one (ADR-031). Nothing is kept. The body is read by hand: a body the
        framework refuses is repeated in its answer, and this one can hold passwords."""
        _not_agent()
        raw = bytearray()
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > pdfs.MAX_BYTES * 4 // 3 + 10_000:        # 20 MB in all, as base64
                raise HTTPException(413, "the files are over 20 MB together")
        try:
            body = PdfFiles.model_validate_json(bytes(raw))
            files = [(base64.b64decode(f.data, validate=True), f.password or None) for f in body.files]
        except (ValidationError, binascii.Error):
            raise HTTPException(422, f"send 1 to {pdf_read.MAX_FILES} files, each with its data in base64") from None
        return (await run_in_threadpool(_refusing, pdf_read.read_together, files, pdf_readers, body.assume)).view()

    def _reading(kind: str, r: pdf_read.Read, pages: list[int]):
        """A PDF reading in the record's shape; a place is given by the page of the kept copy."""
        cost = {k: getattr(r, k) for k in ("ms", "tokens_in", "tokens_out", "cost_usd")}
        if r.error:
            return D.failed(r.error, kind, by=r.by, **cost)
        names = D.KINDS[kind][0]
        return D.KINDS[kind][1](at=D._now(), by=r.by, **{f: r.values[f] for f in names}, **cost,
                                where={f: (pages.index(w[0]) + 1, *w[1:]) for f, w in r.where.items() if f in names})

    @api.post("/applications/{aid}/documents/pdf", status_code=201)
    async def add_pdf(aid: str, request: Request, version: int = Query(ge=1), applicant: int = Query(0, ge=0),
                      assume: Kind | None = Query(None), person: int | None = Query(None, ge=1, description="Whose documents to add, "
                      "when the file holds several people's; numbered as /pdf/read numbers them")):
        """Each salary slip and return in the PDF becomes a document of this applicant, all of them or none. A bank statement
        is read and checked in the answer but not kept: the application has no place for one yet."""
        _not_agent()
        cur = _get(aid)
        _applicant(cur, applicant)
        _allowed(lambda: A._editable(cur), cur, version)     # refuse first: a file that can't be kept is never sent to a model
        data, pw = await _pdf_body(request), _password(request)
        got = await run_in_threadpool(_read_pdf, data, pw, assume)
        people = {d.person for d in got.documents if d.person}
        if len(people) > 1 and person is None:
            raise HTTPException(409, f"this file holds documents of {len(people)} people; say whose to add with person=")
        docs = [d for d in got.documents if d.kind in D.KINDS and (person is None or d.person == person)]
        if not docs:
            raise HTTPException(422, "no salary slip or return was found in this PDF; if it holds one, say so with assume=")
        whole = len(got.documents) == 1 and len(docs[0].pages) == len(got.pages) and not got.locked
        files = [data] if whole else await run_in_threadpool(pdfs.split, pdfs.Pdf(data, [], got.locked, got.signature, pw), [d.pages for d in docs])
        sha = hashlib.sha256(data).hexdigest()
        def add():
            new = cur
            for d, b in zip(docs, files):
                src = D.FromPdf(sha256=sha, pages=d.pages, locked=got.locked, signature=got.signature, notes=d.notes, agree=d.agree)
                new = A.add_document(new, applicant, hashlib.sha256(b).hexdigest(), "application/pdf", len(b),
                                     {k: _reading(d.kind, r, d.pages) for k, r in d.reads.items()}, kind=d.kind, by=auth.by(), pdf=src)
            return new
        new = _save(add, cur, version)
        for b in files:                                # after the save: a refused upload leaves no file behind
            images.put(aid, hashlib.sha256(b).hexdigest(), b)
        return {"application": new.model_dump(mode="json"), "read": got.view()}

    @api.get("/applications/{aid}/documents/{doc}/image")
    def image(aid: str, doc: str, page: int = Query(1, ge=1)):
        _not_agent()
        d = _document(_get(aid), doc)
        if d.image_deleted_at:                         # retention (ADR-016): gone on purpose, not lost
            raise HTTPException(410, f"the image of {doc} was deleted on {d.image_deleted_at.date()} under the retention "
                                     "rule; its figures and SHA-256 are on record")
        data = images.get(aid, d.sha256)
        if data is None:
            raise HTTPException(404, f"the image of {doc} is no longer stored")
        media = d.media_type
        if d.pdf:
            if page > len(d.pdf.pages):
                raise HTTPException(404, f"{doc} has {len(d.pdf.pages)} page(s)")
            data, media = pdfs.picture_of(data, page), "image/png"
        return Response(data, media_type=media, headers={"X-Content-Type-Options": "nosniff",
                                                                "Cache-Control": "no-store"})

    @api.post("/applications/{aid}/documents/{doc}/confirm", response_model=A.Application)
    def confirm(aid: str, doc: str, body: Confirm):
        cur = _get(aid)
        _document(cur, doc)
        return _save(lambda: A.confirm_document(cur, doc, body.fields, by=auth.by()), cur, body.version)

    @api.post("/applications/{aid}/documents/{doc}/count", response_model=A.Application)
    def count(aid: str, doc: str, body: Count):
        cur = _get(aid)
        _document(cur, doc)
        return _save(lambda: A.count_month(cur, doc, body.reason, by=auth.by()), cur, body.version)

    @api.delete("/applications/{aid}/documents/{doc}", response_model=A.Application)
    def discard(aid: str, doc: str, version: int = Query(ge=1)):
        cur = _get(aid)
        d = _document(cur, doc)
        new = _save(lambda: A.discard_document(cur, doc, by=auth.by()), cur, version)
        images.drop(aid, d.sha256)
        return new

    @api.get("/applications/{aid}/income/{applicant}", response_model=D.Summary)
    def income(aid: str, applicant: int):
        cur = _get(aid)
        _applicant(cur, applicant)
        return A.income(cur, applicant)

    @api.post("/applications/{aid}/income/{applicant}/fill", response_model=A.Application)
    def fill(aid: str, applicant: int, body: PrecheckRun):
        cur = _get(aid)
        _applicant(cur, applicant)
        return _save(lambda: A.fill_income(cur, applicant, by=auth.by()), cur, body.version)

    # -------------------------------------------------------------- credit bureau, mock (Week 15 S4)
    def _reported(cur: A.Application, i: int):
        _applicant(cur, i)
        if str(i) not in (cur.bureau or {}):
            raise HTTPException(404, f"no bureau report for applicant {i} on {cur.application_id}")

    @api.post("/applications/{aid}/bureau/{applicant}", status_code=201, response_model=A.Application)
    def pull(aid: str, applicant: int, body: Pull):
        cur = _get(aid)
        _applicant(cur, applicant)
        def go():
            on = datetime.date.fromisoformat(cur.loan_file["as_on"])       # the mock's reports are dated as the file
            return A.add_bureau(cur, applicant, bureau.pull(aid, applicant, on, body.case), by=auth.by())
        try:
            return _save(go, cur, body.version)
        except B.Unavailable as e:                     # switched off: the refusal is an event (ADR-015), then 503
            _save(lambda: A.record_switched_off(cur, "bureau", f"bureau pull for applicant {applicant}", by=auth.by()), cur, body.version)
            raise HTTPException(503, f"{e} (recorded; reload: the application is now at version {body.version + 1})") from None
        except KeyError as e:
            raise HTTPException(422, f"the mock bureau has no case {e}; it has: {', '.join(sorted(bureau.cases))}") from None

    @api.get("/applications/{aid}/bureau/{applicant}", response_model=B.Summary)
    def bureau_report(aid: str, applicant: int):
        cur = _get(aid)
        _reported(cur, applicant)
        return A.bureau_summary(cur, applicant)

    @api.post("/applications/{aid}/bureau/{applicant}/confirm", response_model=A.Application)
    def decide(aid: str, applicant: int, body: Decide):
        cur = _get(aid)
        _reported(cur, applicant)
        return _save(lambda: A.confirm_bureau(cur, applicant, [d.model_dump() for d in body.decisions],
                                              [x.model_dump() for x in body.also], by=auth.by()), cur, body.version)

    @api.delete("/applications/{aid}/bureau/{applicant}", response_model=A.Application)
    def drop_report(aid: str, applicant: int, version: int = Query(ge=1)):
        cur = _get(aid)
        _reported(cur, applicant)
        return _save(lambda: A.discard_bureau(cur, applicant, by=auth.by()), cur, version)

    def _finish(cur: A.Application, run: str, out: dict) -> PrecheckOut:
        """The graph stopped: either it asks the officer again, or the report is ready."""
        q = G.paused(graph, run)
        if q:
            new = store.save(A.record_pause(cur, run, [x["id"] for x in q["questions"]], by=auth.by()), cur.version)
            return PrecheckOut(application=new, questions=q["questions"], run=run, error=q.get("error"))
        nxt = cur
        given = [a for a in out.get("answers", []) if a["value"] is not None]
        if given:                                      # the officer's answers become facts on record, typed
            lf = copy.deepcopy(cur.loan_file)
            for a in given:
                _set(lf, a["id"], a["value"])
            nxt = A.update_file(nxt, lf, by=auth.by())
        report = _plain(out["report"])
        off = (["masking"] if out.get("notes_withheld") else []) + \
              (["judgement_checks"] if any(j.get("not_read") == "switched off" for j in out.get("judgements") or []) else [])
        new = store.save(A.record_precheck(nxt, report, switched_off=off, by=auth.by()), cur.version)
        return PrecheckOut(application=new, report=report)

    def _guard(fn):
        try:
            return fn()
        except A.Refused as e:
            raise HTTPException(409, str(e)) from None
        except (A.ApplicationError, Rejected) as e:
            raise HTTPException(422, str(e)) from None
        except MaskUnavailable as e:
            raise HTTPException(503, str(e)) from None

    def _at(cur: A.Application, version: int):
        if version != cur.version:
            raise HTTPException(409, f"{cur.application_id} is at version {cur.version}, not {version}; "
                                     "reload and retry")
        if cur.state not in A.CHECKABLE:
            raise HTTPException(409, f"a pre-check runs only in {sorted(A.CHECKABLE)}, not {cur.state!r}")
        if wrong := A.bureau_open(cur) + A.checks_open(cur):
            raise HTTPException(409, "; ".join(wrong))

    @api.post("/applications/{aid}/precheck", response_model=PrecheckOut)
    def precheck(aid: str, body: PrecheckRun):
        cur = _get(aid)
        _at(cur, body.version)
        def go():
            state = G.intake(cur.loan_file, onea)      # masks the notes before anything is kept
            run = G.new_thread(aid)
            return _finish(cur, run, G.start(graph, state, run))
        return _guard(go)

    @api.post("/applications/{aid}/precheck/answers", response_model=PrecheckOut)
    def answer(aid: str, body: Answers):
        cur = _get(aid)
        _at(cur, body.version)
        if cur.paused_run is None or body.run != cur.paused_run or not G.paused(graph, body.run):
            raise HTTPException(409, f"no pre-check of {aid} is waiting for run {body.run!r}; start one")
        return _guard(lambda: _finish(cur, body.run, G.resume(graph, body.run, body.answers)))

    @api.get("/governance/readers")
    def reader_counts():
        """Each reader across every application: fields proposed, kept or changed by the officer (MRM para 57)."""
        return {"readers": audit.reader_counts(store.list()), "note": audit.AUTOMATION_BIAS}

    def _switch_names() -> dict[str, dict | None]:
        """KILL_SWITCH (everything) and one per inventoried component that has a switch."""
        return {"KILL_SWITCH": None} | {f"KILL_SWITCH_{c['switch'].upper()}": c
                                        for c in governance.load()["components"] if c["switch"]}

    @api.get("/governance/switches")
    def switches():
        """Every inventoried component with a kill switch, whether it is off now, which of the three ways holds it on
        (environment, file, service), and the last change made through the service: who, when, why (ADR-015, ADR-018)."""
        last = store.switch_latest()
        names = _switch_names()
        return {"all_off": killswitch.global_off(),
                "all": {"switch": "KILL_SWITCH", "sources": killswitch.sources("KILL_SWITCH"),
                        "last_change_in_service": last.get("KILL_SWITCH")},
                "components": [{"id": c["id"], "name": c["name"], "switch": n,
                                "own_switch_on": killswitch.own_off(c["switch"]), "off": killswitch.off(c["switch"]),
                                "sources": killswitch.sources(n), "last_change_in_service": last.get(n),
                                "fallback": c["fallback"]}
                               for n, c in names.items() if c],
                "rule": "anyone signed in can turn a switch on; only an admin can turn it back off; a switch set by "
                        "environment or file is undone there, not here"}

    class SwitchBody(BaseModel):
        on: bool
        reason: str = Field(min_length=5, max_length=200, description="Why; stored with the change. No PAN or Aadhaar.")

    @api.post("/governance/switches/{name}")
    def flip(name: str, body: SwitchBody, request: Request):
        """Turn a kill switch on or off through the service (Week 17 S2, ADR-018). Takes effect on the next call that
        reads it; no restart. Every change is kept with who, role, when and why."""
        if name not in _switch_names():
            raise HTTPException(404, f"no kill switch {name!r}; see GET /governance/switches")
        reason = body.reason.strip()
        if len(reason) < 5:
            raise HTTPException(422, "give the reason in 5 to 200 characters")
        if D._IDENTITY.search(reason):
            raise HTTPException(422, "the reason looks like it holds a PAN or Aadhaar number")
        role = getattr(request.state, "role", None)
        if not body.on and gate.on and role != "admin":
            raise HTTPException(403, "only an admin can turn a kill switch back off (anyone signed in can turn one on)")
        try:
            row = store.switch_set(name, body.on, auth.by(), role, reason)
        except A.Refused as e:
            outside = [s for s in killswitch.sources(name) if s != "service"]
            raise HTTPException(409, str(e) + (f"; it is also on by {' and '.join(outside)}, which only the operator "
                                               "can undo" if outside else "")) from None
        LOG.warning("kill switch %s turned %s by %s (%s): %s", name, "on" if body.on else "off", row["by"], role, reason)
        if body.on:                                    # a switch turned on is an incident at once (ADR-021)
            incidents.open_new(store, [f for f in incidents.detect_switches(store) if f["detail"]["change"] == row["n"]])
        return {"change": row, "sources": killswitch.sources(name), "on_now": bool(killswitch.sources(name))}

    @api.get("/governance/switches/log")
    def switch_log(limit: int = Query(200, ge=1, le=1000)):
        """Every change made through the service, newest first."""
        return {"changes": store.switch_log(limit)}

    # -------------------------------------------------------------- incidents (21 Dec 2026, ADR-021)
    def _admin(request: Request, what: str):
        if gate.on and getattr(request.state, "role", None) != "admin":
            raise HTTPException(403, f"only an admin can {what}")

    @api.get("/governance/incidents")
    def incident_list(status: str | None = Query(None, pattern="^(open|acknowledged|closed)$"),
                      limit: int = Query(200, ge=1, le=1000)):
        """Incidents, newest first: what was seen, how bad, who acknowledged it, and for a closed one its root cause."""
        return {"incidents": store.incidents(status, limit), "rules": incidents.rules()}

    @api.get("/governance/incidents/{iid}")
    def incident_get(iid: str):
        row = store.incident(iid)
        if row is None:
            raise HTTPException(404, f"no incident {iid}")
        return {**row, "log": store.incident_log(iid)}

    @api.post("/governance/incidents/check")
    def incident_check(request: Request):
        """Run the detection rules and the escalation now (the hourly job's step). Admin."""
        _admin(request, "run the incident check by hand")
        r = incidents.check(store)
        return {"opened": r["opened"], "escalated": r["escalated"]}

    class AckBody(BaseModel):
        note: str = Field(min_length=5, max_length=300, description="Who is looking at it and what first. No PAN or Aadhaar.")

    class CloseBody(BaseModel):
        cause: str = Field(description="model, data, code, configuration, operator, external or false_alarm")
        root_cause: str = Field(min_length=20, max_length=1000)
        action: str = Field(min_length=10, max_length=1000, description="What was done so it does not happen again")

    def _inc_step(fn):
        try:
            return fn()
        except A.Refused as e:
            raise HTTPException(409, str(e)) from None
        except A.ApplicationError as e:
            raise HTTPException(404 if str(e).startswith("no incident") else 422, str(e)) from None

    @api.post("/governance/incidents/{iid}/acknowledge")
    def incident_ack(iid: str, body: AckBody):
        """Anyone signed in: I have seen it and am looking. Stops the escalation clock."""
        if D._IDENTITY.search(body.note):
            raise HTTPException(422, "the note looks like it holds a PAN or Aadhaar number")
        return _inc_step(lambda: incidents.acknowledge(store, iid, auth.by(), body.note.strip()))

    @api.post("/governance/incidents/{iid}/close")
    def incident_close(iid: str, body: CloseBody, request: Request):
        """Admin: close with the root cause and the action taken. A closed incident stays closed."""
        _admin(request, "close an incident")
        return _inc_step(lambda: incidents.close(store, iid, auth.by(), body.cause, body.root_cause, body.action))

    # -------------------------------------------------------------- suggestions and the agent's tools (Week 19 S2, ADR-020)
    @api.post("/applications/{aid}/suggestions/{sid}", response_model=A.Application)
    def decide_suggestion(aid: str, sid: str, body: Decision):
        """The officer's call on a suggestion, logged either way. Accepting a bureau pull pulls the report as the officer."""
        cur = _get(aid)
        x = next((s for s in cur.suggestions if s.id == sid), None)
        if x is None:
            raise HTTPException(404, f"no suggestion {sid} on {aid}")
        def go():
            rep = None
            if x.kind == "bureau_pull" and body.decision == "accepted" and x.status == "open":
                rep = bureau.pull(aid, x.applicant, datetime.date.fromisoformat(cur.loan_file["as_on"]), body.case)
            return A.decide_suggestion(cur, sid, body.decision, by=auth.by(), note=body.note, report=rep)
        try:
            return _save(go, cur, body.version)
        except B.Unavailable as e:
            _save(lambda: A.record_switched_off(cur, "bureau", f"bureau pull for applicant {x.applicant} ({sid})",
                                                by=auth.by()), cur, body.version)
            raise HTTPException(503, f"{e} (recorded; reload: the application is now at version {body.version + 1})") from None
        except KeyError as e:
            raise HTTPException(422, f"the mock bureau has no case {e}; it has: {', '.join(sorted(bureau.cases))}") from None

    @api.get("/agent/applications/{aid}", dependencies=[Depends(agent_on)])
    def agent_application(aid: str):
        return T.application_view(_get(aid))

    @api.get("/agent/applications/{aid}/documents", dependencies=[Depends(agent_on)])
    def agent_documents(aid: str):
        return {"documents": T.documents_view(_get(aid))}

    @api.get("/agent/applications/{aid}/policy", dependencies=[Depends(agent_on)])
    def agent_policy(aid: str):
        return T.policy_view(_get(aid), rules)

    @api.get("/agent/switches", dependencies=[Depends(agent_on)])
    def agent_switches():
        return {"switches": T.switches_view()}

    @api.post("/agent/applications/{aid}/preview", dependencies=[Depends(agent_on)])
    def agent_preview(aid: str):
        cur = _get(aid)
        if cur.state == "closed":
            raise HTTPException(409, f"{aid} is closed")
        return T.preview(cur, rules)

    READER_COMPONENT = {("salary_slip", "model"): "model_reader", ("salary_slip", "ocr"): "ocr_reader",
                        ("itr", "model"): "itr_reader", ("salary_slip", "text"): "pdf_text_reader", ("itr", "text"): "pdf_text_reader"}

    def _again(d: D.Document, data: bytes) -> dict:
        """A kept PDF, read again as the document it is."""
        got = _read_pdf(data, None, d.type)
        same = [x for x in got.documents if x.kind == d.type]
        if len(same) != 1 or len(same[0].pages) != len(d.pdf.pages):
            return {"text": D.failed("the pages do not read as one document", d.type)}
        return {k: _reading(d.type, r, same[0].pages) for k, r in same[0].reads.items()}

    @api.post("/agent/applications/{aid}/documents/{doc}/read", dependencies=[Depends(agent_on)])
    def agent_read(aid: str, doc: str, body: PrecheckRun):
        """Run the reader(s) this service has for the document's kind on a document no reader has read. Proposals only."""
        cur = _get(aid)
        d = _document(cur, doc)
        use = readers if d.type == "salary_slip" else itr_readers
        _allowed(lambda: A.readable(cur, doc), cur, body.version)
        if not use and not d.pdf:
            raise HTTPException(409, f"no {d.type.replace('_', ' ')} reader is on in this service; the officer types the fields")
        data = images.get(aid, d.sha256)
        if data is None:
            raise HTTPException(409, f"the image of {doc} is no longer stored")
        readings = _again(d, data) if d.pdf else {name: r.read(data, d.media_type) for name, r in use.items()}
        if all(r.error == "switched off" for r in readings.values()):     # ADR-015: the refusal is an event, then 503
            comps = ", ".join(READER_COMPONENT.get((d.type, n), n) for n in sorted(readings))
            _save(lambda: A.record_switched_off(cur, comps, f"read {doc}", by=auth.by()), cur, body.version)
            raise HTTPException(503, f"{comps} switched off; the officer types the fields (recorded; reload: the "
                                     f"application is now at version {body.version + 1})")
        return T.application_view(_save(lambda: A.add_readings(cur, doc, readings, by=auth.by()), cur, body.version))

    @api.post("/agent/applications/{aid}/suggestions", dependencies=[Depends(agent_on)])
    def agent_suggest(aid: str, body: Suggest):
        cur = _get(aid)
        return T.application_view(_save(lambda: A.suggest(cur, "pending_item", body.text, body.reason, by=auth.by(),
                                                           item=body.item), cur, body.version))

    @api.post("/agent/applications/{aid}/bureau/{applicant}/request", dependencies=[Depends(agent_on)])
    def agent_bureau_request(aid: str, applicant: int, body: BureauRequest):
        """Ask the officer to pull the bureau report (gated: in a bank this needs consent and costs money)."""
        cur = _get(aid)
        _applicant(cur, applicant)
        if killswitch.off("bureau"):
            _save(lambda: A.record_switched_off(cur, "bureau", f"bureau pull request for applicant {applicant}", by=auth.by()),
                  cur, body.version)
            raise HTTPException(503, f"the bureau step is switched off; the officer types the score and EMIs (recorded; "
                                     f"reload: the application is now at version {body.version + 1})")
        return T.application_view(_save(lambda: A.suggest(
            cur, "bureau_pull", f"Pull the credit bureau report for applicant {applicant}", body.reason, by=auth.by(),
            applicant=applicant), cur, body.version))

    # ---------------------------------------------------------------- the loop's own routes (Week 19 S3, ADR-020)
    @api.post("/agent/applications/{aid}/runs", status_code=201)
    def agent_run_start(aid: str, body: RunStart, request: Request):
        """A run starts on one application. The agent switched off: recorded as an event, 503, nothing else (ADR-015)."""
        cur = _get(aid)
        if not A.is_agent(auth.by()):
            raise HTTPException(403, "only an agent starts a run")
        if killswitch.off("completeness_agent"):
            store.save(A.record_switched_off(cur, "completeness_agent", "agent run", by=auth.by()), cur.version)
            raise HTTPException(503, "the completeness agent is switched off; the officer works the file as before "
                                     f"(recorded; the application is now at version {cur.version + 1})",
                                headers={"X-Agent-Stop": "switched_off"})
        if body.version is not None and body.version != cur.version:
            raise HTTPException(409, f"{aid} is at version {cur.version}, not {body.version}; reload and retry")
        if cur.state == "closed":
            raise HTTPException(409, f"{aid} is closed")
        r = store.run_start(aid, auth.by(), body.model, cur.version)
        request.state.agent_run = r["run"]               # so the call log files this call under the run, as step 0
        return {"run": r["run"], "version": cur.version, "policy_questions": onea is not None}

    @api.post("/agent/applications/{aid}/policy/ask", dependencies=[Depends(agent_on)])
    def agent_ask(aid: str, body: Ask):
        """ask_policy: masked by 1A, then answered by 1A. Fails closed (503) if 1A can't be asked."""
        cur = _get(aid)
        if D._IDENTITY.search(body.question):
            raise HTTPException(422, "the question looks like it holds a PAN or Aadhaar number")
        try:
            return T.ask_policy(cur, body.question, onea)
        except T.OneAUnavailable as e:
            raise HTTPException(503, str(e), headers={"X-Agent-Stop": "one_a_refused"}) from None

    @api.post("/agent/runs/{run}/finish")
    def agent_finish(run: str, body: Finish):
        """The run's end, on the record as an agent_run event. Never refused for the kill switch or a changed record: a
        stopped run is recorded too. A run ends once."""
        r = store.run_get(run)
        if r is None or r["by"] != auth.by():
            raise HTTPException(404, f"no run {run} of {auth.by()}")
        if r["ended"] is not None:
            raise HTTPException(409, f"run {run} has already ended")
        cur = _get(r["aid"])
        try:
            new = store.save(A.record_run(cur, run, body.stop, body.steps, body.summary, by=auth.by()), cur.version)
        except A.Refused as e:
            raise HTTPException(409, str(e)) from None
        except A.ApplicationError as e:
            raise HTTPException(422, str(e)) from None
        end = store.run_end(run, body.stop, body.steps, body.cost_usd)
        return {"run": end, "version": new.version}

    officer_ui.add(api, rules=rules, get_application=_get)     # the officer page (Week 18 S1, ADR-019)
    from appraisal import service as appraisal_service
    appraisal_service.add(api, gate=gate, db=store)   # the sanctioning authority's routes and page (Project 2C S10-12)
    from appraisal import case_service
    case_service.add(api, gate=gate, db=store, images=images, readers=pdf_readers, bureau=bureau, rules=rules, client=case_client, papers=papers)     # ADR-034; papers: ADR-040
    from appraisal import closing_service
    closing_service.add(api, gate=gate, db=store, rules=rules, client=case_client)     # ADR-036
    return api
