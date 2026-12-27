# The loan agents, live, for invited guests (ADR-040).   uvicorn --factory hosted_demo.app:create_app
#
# In front of the service of precheck/api.py, which is unchanged: a guest signs in with one key and acts as the officer, the authority or the releaser. Each guest
# has a service of their own (database and pages in a folder of their own), so nobody sees or resets another's loans.
#
#   GET  /demo, /demo/app.js, /demo/signin.js      the start page; what is added to the service's three pages (sign-in, the guide on top, the agent's steps)
#   GET  /demo/papers/{name}.pdf                   the sample papers (open: they are in the public repository)
#   GET  /demo/state, /demo/steps?after=           the guest's loans with what to do next (hosted_demo/guide.py), the limits, the agents' steps
#   POST /demo/reset                               the guest's loans as they were at the start
#   everything else                                only what OPEN and ROUTES let through
#
# A key is sent as <key>.<role>. The service behind never sees it: the front puts its own key for that person in its place.
#
#   DEMO_GUESTS (secret, hosted_demo/keys.py)   ANTHROPIC_API_KEY (secret; without it, or with DEMO_AGENTS=off, the agents are off)
#   DEMO_DATA (folder; none = in memory)        DEMO_SAMPLES (folder made by hosted_demo/samples.py)       DEMO_..._USD (hosted_demo/spend.py)
import collections, contextlib, datetime, json, os, pathlib, re, shutil, threading

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from appraisal import agent as A, case_manager as CM, closing_agent as CA, document_agent as DA, memo_agent as MA
from appraisal.service import UI
from hosted_demo import guide as G, keys as K, samples as S, spend
from precheck import agent_loop as L, application as AP, auth, killswitch
from precheck.api import Images, create_app as service
from precheck.officer_ui import CSP_PAGE, HEADERS

WEB = pathlib.Path(__file__).resolve().parent / "web"
PAGES = {"/case/ui": "case", "/appraisal/ui": "authority", "/closing/ui": "closing"}
_ID = r"[A-Za-z0-9-]{1,20}"
ROUTES = [(m, re.compile(p)) for m, p in (
    ("GET", r"/me|/cases|/cases/stats|/case/ui/options|/appraisals|/appraisals/stats|/closings"),
    ("GET", rf"/cases/{_ID}|/cases/{_ID}/documents/{_ID}/page|/appraisals/{_ID}|/closings/{_ID}|/closings/{_ID}/(kfs|letter)"),
    ("POST", rf"/cases|/closings|/cases/{_ID}/(files|facts|heads|checks|suggestions|bureau|loans|letter-sent|go-on|try-agent|reopen)|/cases/{_ID}/documents/{_ID}/(confirm|kind|read-again)"),
    ("POST", rf"/appraisals/{_ID}/(reveal|decision|review)|/closings/{_ID}/(kfs|kfs-accepted|letter|letter-accepted|met|open-again|stock|deed|paper|agent|cancel|condition|handover)"),
    ("DELETE", rf"/cases/{_ID}/documents/{_ID}"))]
AGENTS = {DA.SYSTEM: "Document agent", L.SYSTEM: "Completeness agent", A.SYSTEM: "Appraisal copilot", MA.SYSTEM: "Credit memo assistant", CA.SYSTEM: "Closing agent"}

class Guest:
    """One guest's own service, made when it is first needed."""
    def __init__(self, name: str, samples: S.Samples, folder: pathlib.Path | None, client):
        self.name, self.samples, self.folder, self._client = name, samples, folder, client
        self.lock, self.busy, self.app = threading.Lock(), 0, None
        self.steps, self.n, self._steps = collections.deque(maxlen=200), 0, threading.Lock()

    def told(self, system, block) -> None:
        """A tool that an agent asked for, with the reason it gave: shown to this guest while the agent works."""
        with self._steps:
            self.n += 1
            self.steps.append({"n": self.n, "agent": AGENTS.get(system, "Agent"), "tool": block.name, "reason": str((block.input or {}).get("reason") or "")[:300]})

    def _open(self) -> None:
        if self.folder is None:
            self.store, self.images = AP.Store(), Images()
            new = True
        else:
            new = not (self.folder / "ready").exists()
            if new and self.folder.exists():           # a start that broke off half way
                shutil.rmtree(self.folder)
            self.folder.mkdir(parents=True, exist_ok=True)
            self.store, self.images = AP.Store(str(self.folder / "loans.sqlite")), Images(self.folder / "pages")
        if new:
            for (case, sha), data in self.samples.pages.items():
                self.images.put(case, sha, data)
            for c in self.samples.cases:
                self.store.case_put(c)
            if self.folder is not None:
                (self.folder / "ready").touch()
        users, self.keys = {}, {}
        for person, role in K.ROLES.items():
            self.keys[person], u = auth.new_key(f"{self.name}-{person}", role)
            users |= u
        self.app = service(self.store, images=self.images, users=users, case_client=self._client, papers=frozenset(S._sha(p) for p in self.samples.papers.values()),
                           **self.samples.readers())
        killswitch.use(None)                           # only the operator's switches count here: a guest cannot reach the service's own

    @contextlib.contextmanager
    def use(self):
        with self.lock:
            if self.app is None:
                self._open()
            self.busy += 1
        try:
            yield self.app
        finally:
            with self.lock:
                self.busy -= 1

    def reset(self) -> None:
        with self.lock:
            if self.busy:
                raise HTTPException(409, "something is still running on your loans, perhaps an agent: wait until it has ended")
            if self.app is not None:
                self.store.close()
                self.app = None
            if self.folder is not None and self.folder.exists():
                shutil.rmtree(self.folder)
            with self._steps:
                self.steps.clear()
            self._open()

def _header(scope, name: bytes) -> str:
    return next((v.decode("latin-1") for k, v in scope["headers"] if k == name), "")

class Demo:
    def __init__(self, guests: dict, samples: S.Samples, data: pathlib.Path | None = None, client=None, ledger: spend.Ledger | None = None, today=K.today):
        self.list, self.samples, self.ledger, self.today, self.live = guests, samples, ledger or spend.Ledger(), today, client is not None
        self.failed = auth.Window(20, 60)
        here = data / "guests" if data else None
        if here and here.exists():                     # whoever is no longer a guest: their loans go
            for f in here.iterdir():
                if f.name not in guests or self.ended(f.name):
                    shutil.rmtree(f)
        self.guests = {}
        for n in guests:
            self.guests[n] = g = Guest(n, samples, here / n if here else None, None)
            g._client = spend.Metered(client, self.ledger, n, g.told) if self.live else None
        self.front = self._front()

    def ended(self, name: str) -> bool:
        return self.today() > datetime.date.fromisoformat(self.list[name]["until"])

    def who(self, scope) -> tuple[Guest, str]:
        """The guest and the person they act as. The same answer for a wrong key, a wrong person and an old key."""
        key, _, person = _header(scope, b"x-api-key").rpartition(".")
        h = auth.key_hash(key) if key else None
        name = next((n for n, g in self.list.items() if g["key"] == h), None)
        if name is None or person not in K.ROLES or self.ended(name):
            client = _header(scope, b"fly-client-ip") or (scope.get("client") or ("?",))[0]
            if wait := self.failed.take(client):
                raise HTTPException(429, "too many wrong keys; wait a minute", headers={"Retry-After": str(int(wait))})
            raise HTTPException(401, "this key is not valid, or its time is over")
        return self.guests[name], person

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or path in ("/", "/health", "/favicon.ico", "/robots.txt") or path.startswith("/demo") or path.removesuffix("/app.js") in PAGES:
            return await self.front(scope, receive, send)
        try:
            guest, person = self.who(scope)
            if not any(scope["method"] == m and p.fullmatch(path) for m, p in ROUTES):
                raise HTTPException(403, "this is not part of the demo")
        except HTTPException as e:
            return await JSONResponse({"detail": e.detail}, e.status_code, e.headers)(scope, receive, send)
        from starlette.concurrency import run_in_threadpool
        used = guest.use()
        app = await run_in_threadpool(used.__enter__)
        try:
            own = [(k, v) for k, v in scope["headers"] if k not in (b"x-api-key", b"authorization")] + [(b"x-api-key", guest.keys[person].encode())]
            await app({**scope, "headers": own, "app": app}, receive, send)
        finally:
            used.__exit__(None, None, None)

    def _front(self) -> FastAPI:
        api = FastAPI(title="Loan agents demo", docs_url=None, redoc_url=None, openapi_url=None)
        page = {**HEADERS, "Content-Security-Policy": CSP_PAGE}

        @api.get("/")
        def home():
            return RedirectResponse("/demo")

        @api.get("/health")
        def health():
            return {"ok": True}

        @api.get("/favicon.ico")
        def icon():
            return Response(status_code=204)

        @api.get("/robots.txt")
        def robots():
            return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")

        @api.get("/demo")
        def start():
            return HTMLResponse((WEB / "demo.html").read_text(encoding="utf-8"), headers=page)

        @api.get("/demo/{name}.js")
        def script(name: str):
            if name not in ("app", "signin"):
                raise HTTPException(404)
            return Response((WEB / f"{name}.js").read_text(encoding="utf-8"), media_type="text/javascript", headers=page)

        def of_the_service(path: str, name: str):
            def ui():
                html = (UI / f"{name}.html").read_text(encoding="utf-8")
                tag = f'<script src="{path}/app.js"></script>'
                return HTMLResponse(html.replace(tag, '<script src="/demo/signin.js"></script>\n' + tag), headers=page)
            def js():
                return Response((UI / f"{name}.js").read_text(encoding="utf-8"), media_type="text/javascript", headers=page)
            api.get(path)(ui)
            api.get(path + "/app.js")(js)
        for path, name in PAGES.items():
            of_the_service(path, name)

        @api.get("/demo/papers/{name}.pdf")
        def paper(name: str):
            if name not in self.samples.papers:
                raise HTTPException(404, "no such paper")
            return Response(self.samples.papers[name], media_type="application/pdf", headers={**HEADERS, "Content-Disposition": f'attachment; filename="{name}.pdf"'})

        @api.get("/demo/state")
        def state(request: Request):
            guest, _ = self.who(request.scope)
            with guest.use():
                now = {c["id"]: c["status"] for c in guest.store.case_all()}
                runs = [r for c in guest.store.case_all() for r in c["runs"]] + [r for c in guest.store.closing_all() for r in c["runs"]]
                live = self.live and not killswitch.global_off()
                guide = G.view(self.samples, guest.store, guest.images, live)
            return {"guest": guest.name, "until": self.list[guest.name]["until"], "live": live, "spend": self.ledger.view(guest.name), "runs": len(runs), "guide": guide,
                    "loans": {k: now.get(v) for k, v in (("shop", S.SHOP), ("home", S.HOME), ("differs", S.DIFFERS), ("odd", S.ODD))},
                    "ids": {"shop": S.SHOP, "home": S.HOME, "differs": S.DIFFERS, "odd": S.ODD}, "papers": {k: v[0] for k, v in S.PAPERS.items()}}

        @api.get("/demo/steps")
        def steps(request: Request, after: int = 0):
            guest, _ = self.who(request.scope)
            with guest._steps:
                return {"last": guest.n, "steps": [s for s in guest.steps if s["n"] > after]}

        @api.post("/demo/reset")
        def reset(request: Request):
            guest, _ = self.who(request.scope)
            guest.reset()
            return {"ok": True}
        return api

def create_app(env=os.environ) -> Demo:
    guests = K.from_env(env)                           # refuses to start without
    folder = lambda k: pathlib.Path(env[k]) if env.get(k) else None
    data, client = folder("DEMO_DATA"), None
    if data:
        data.mkdir(parents=True, exist_ok=True)
    if env.get("ANTHROPIC_API_KEY") and env.get("DEMO_AGENTS", "on") == "on":
        import anthropic
        client = anthropic.Anthropic(api_key=env["ANTHROPIC_API_KEY"], timeout=120, max_retries=0)       # the retries are Metered's, each within the limits
    return Demo(guests, S.load(folder("DEMO_SAMPLES")), data, client, spend.Ledger(str(data / "spend.sqlite") if data else ":memory:", env))
