# API keys and rate limits for the hosted service (Week 17, ADR-017; decision B, 18 Dec 2026: one API key per named user).
#
# Users come from LOANPRECHECK_USERS (JSON, a Fly secret) or the file named by LOANPRECHECK_USERS_FILE:
#     {"<sha256 of the key, hex>": {"user": "anurag", "role": "admin"}, ...}
# Only the SHA-256 of each key is stored; the key itself is shown once, to the person it is for:
#     python -m precheck.auth new <user> [--role officer|admin]      prints the key and the line to add
# The user id is a handle the admin chooses (e.g. "anurag", "officer2"), recorded as `by` on every event. Never customer data.
#
# The file-completeness agent (Week 19 S1, ADR-020) is a user like any other, with role "agent" and an id that starts
# "agent-" (agent-completeness-v1), so every event it causes names it. Least privilege (RBI MRM guidance, final 3 Dec
# 2026, para 54(ii)): an agent key may call only the routes in AGENT_ROUTES, its tools (S2); everything else is refused
# with 403 before the route runs, and the /agent/ routes refuse every other role. Make its key with:
#     python -m precheck.auth new agent-completeness-v1 --role agent
#
# LOANPRECHECK_AUTH=required (set in the Dockerfile): the service refuses to start without users. Unset (local runs, tests):
# with no users, auth is off and every change is by "officer", as before Week 17 - bind to 127.0.0.1 only.
#
# Limits, per user, in memory (one machine; a restart resets them):
#   every request          LOANPRECHECK_RATE_PER_MIN          default 120 a minute
#   costly requests        LOANPRECHECK_COSTLY_PER_MIN        default 10 a minute  (may call a model: upload, pre-check,
#                          LOANPRECHECK_COSTLY_PER_DAY        default 200 a day     answers; bureau pull for symmetry)
#   failed keys, per client address: 20 a minute, then 429 (slows guessing; keys are 256-bit random anyway)
import collections, contextvars, hashlib, json, os, secrets, sys, threading, time
from fastapi import HTTPException, Request

ACTOR: contextvars.ContextVar[str] = contextvars.ContextVar("actor", default="officer")
PUBLIC = {"/health", "/docs", "/openapi.json", "/docs/oauth2-redirect", "/redoc",
          "/ui", "/ui/app.js",               # the officer page and its script hold no data (ADR-019)
          "/appraisal/ui", "/appraisal/ui/app.js",   # the sanctioning authority's page, the same (Project 2C S10)
          "/case/ui", "/case/ui/app.js",             # and the case page (ADR-034)
          "/closing/ui", "/closing/ui/app.js"}       # and the closing page (ADR-036)
# authority: the sanctioning authority (Project 2C S10, ADR-024 decision 23): decides appraisals; only it and admin may
ROLES = {"officer", "admin", "agent", "authority"}
AGENT_PREFIX = "agent-"                 # agent ids start with it, and only agent ids do
# (method, route as FastAPI declares it) an agent key may call: its tools (Week 19 S2). Deny by default. A raw route is
# never added (GET /applications/{aid}, for one, carries the officer's unmasked notes).
AGENT_ROUTES: frozenset[tuple[str, str]] = frozenset({
    ("GET", "/me"),
    ("GET", "/agent/applications/{aid}"),                               # get_application
    ("GET", "/agent/applications/{aid}/documents"),                     # list_documents
    ("GET", "/agent/applications/{aid}/policy"),                        # get_policy_rules
    ("GET", "/agent/switches"),                                         # get_kill_switches
    ("POST", "/agent/applications/{aid}/documents/{doc}/read"),         # run_reader
    ("POST", "/agent/applications/{aid}/preview"),                      # precheck_preview
    ("POST", "/agent/applications/{aid}/suggestions"),                  # add_pending_item
    ("POST", "/agent/applications/{aid}/bureau/{applicant}/request"),   # request_bureau_pull
    ("POST", "/agent/applications/{aid}/runs"),                         # a run starts (Week 19 S3)
    ("POST", "/agent/applications/{aid}/policy/ask"),                   # ask_policy (1A, masked)
    ("POST", "/agent/runs/{run}/finish"),                               # finish: the run's end, on record
})

def by() -> str:
    """Who is acting on this request: the user id, or "officer" when auth is off."""
    return ACTOR.get()

def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()

class ConfigError(RuntimeError):
    """The users list is missing or malformed: the service does not start."""

def load_users(env=os.environ) -> dict[str, dict]:
    raw = env.get("LOANPRECHECK_USERS")
    if raw is None and env.get("LOANPRECHECK_USERS_FILE"):
        with open(env["LOANPRECHECK_USERS_FILE"], encoding="utf-8") as f:
            raw = f.read()
    if not raw:
        if env.get("LOANPRECHECK_AUTH") == "required":
            raise ConfigError("LOANPRECHECK_AUTH=required but no users are set (LOANPRECHECK_USERS); refusing to start")
        return {}
    try:
        users = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ConfigError(f"LOANPRECHECK_USERS is not JSON: {e.msg}") from None
    if not isinstance(users, dict):
        raise ConfigError("LOANPRECHECK_USERS must map key hashes to {user, role}")
    seen = set()
    for h, u in users.items():
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            raise ConfigError(f"{h[:12]}...: not a SHA-256 in lower-case hex (store the hash, never the key)")
        if not isinstance(u, dict) or set(u) != {"user", "role"}:
            raise ConfigError(f"{h[:12]}...: give exactly user and role")
        name, role = u["user"], u["role"]
        if not (isinstance(name, str) and 1 <= len(name) <= 32 and name.replace("-", "").replace("_", "").isalnum()
                and name.isascii()) or name in {"officer", "system"}:
            raise ConfigError(f"user {name!r}: 1-32 letters, digits, - or _; not 'officer' or 'system' (reserved)")
        if role not in ROLES:
            raise ConfigError(f"user {name!r}: role must be one of {sorted(ROLES)}")
        if (role == "agent") != name.startswith(AGENT_PREFIX):
            raise ConfigError(f"user {name!r}: an agent's id starts with {AGENT_PREFIX!r}, and only an agent's does")
        if name in seen:
            raise ConfigError(f"user {name!r} appears twice: one key per user")
        seen.add(name)
    return users

class Window:
    """Counts per key over a sliding window; thread-safe (sync routes run in a thread pool)."""
    def __init__(self, limit: int, seconds: float, clock=time.monotonic):
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self.hits: dict[str, collections.deque] = collections.defaultdict(collections.deque)
        self.lock = threading.Lock()

    def take(self, key: str) -> float | None:
        """Count one; None if allowed, else the seconds to wait."""
        now = self.clock()
        with self.lock:
            q = self.hits[key]
            while q and q[0] <= now - self.seconds:
                q.popleft()
            if len(q) >= self.limit:
                return max(1.0, q[0] + self.seconds - now)
            q.append(now)
            return None

def costly(request: Request) -> bool:
    """Requests that may call a model (or the bureau): uploads, pre-checks, answers, bureau pulls."""
    p, m = request.url.path, request.method
    return m == "POST" and (p.endswith("/documents") or p.endswith("/documents/pdf") or p == "/pdf/read" or p.startswith("/cases/") and p.rsplit("/", 1)[1] in ("files", "kind", "read-again", "try-agent", "bureau") or p.startswith("/closings/") and p.endswith("/agent") or p == "/rc/check" or p.endswith("/precheck") or p.endswith("/precheck/answers")
                            or p.startswith("/agent/") and (p.endswith("/read") or p.endswith("/preview") or p.endswith("/policy/ask"))
                            or "/bureau/" in p and p.count("/") == 4)

class Gate:
    def __init__(self, users: dict[str, dict], env=os.environ, clock=time.monotonic):
        self.users = users
        n = lambda k, d: int(env.get(k, d))
        self.all = Window(n("LOANPRECHECK_RATE_PER_MIN", 120), 60, clock)
        self.costly_min = Window(n("LOANPRECHECK_COSTLY_PER_MIN", 10), 60, clock)
        self.costly_day = Window(n("LOANPRECHECK_COSTLY_PER_DAY", 200), 86400, clock)
        self.failed = Window(20, 60, clock)

    @property
    def on(self) -> bool:
        return bool(self.users)

    async def __call__(self, request: Request):
        """FastAPI dependency on every route. Async on purpose: the actor it sets is copied into the thread that runs a
        sync route; a sync dependency would set it in a thread of its own and the route would never see it."""
        if not self.on:
            ACTOR.set("officer")
            return
        if request.url.path in PUBLIC:
            return
        client = request.headers.get("fly-client-ip") or (request.client.host if request.client else "?")
        key = request.headers.get("x-api-key")
        auth = request.headers.get("authorization", "")
        if key is None and auth.lower().startswith("bearer "):
            key = auth[7:].strip()
        user = self.users.get(key_hash(key)) if key else None
        if user is None:
            wait = self.failed.take(client)
            if wait:
                raise HTTPException(429, "too many failed keys; wait", headers={"Retry-After": str(int(wait))})
            raise HTTPException(401, "send your API key as X-API-Key or Authorization: Bearer",
                                headers={"WWW-Authenticate": "Bearer"})
        name = user["user"]
        for window, what in ((self.all, "requests a minute"),) + (
                ((self.costly_min, "costly requests a minute"), (self.costly_day, "costly requests a day"))
                if costly(request) else ()):
            wait = window.take(name)
            if wait:
                raise HTTPException(429, f"{name}: over {window.limit} {what}", headers={"Retry-After": str(int(wait))})
        request.state.user, request.state.role = name, user["role"]   # before the checks: a refused agent call is logged
        route = getattr(request.scope.get("route"), "path", None)
        if user["role"] == "agent" and (request.method, route) not in AGENT_ROUTES:
            raise HTTPException(403, f"{name} is an agent: it may call only its own tools (ADR-020); nothing was done")
        if user["role"] != "agent" and request.url.path.startswith("/agent/"):
            raise HTTPException(403, "the /agent/ routes are the completeness agent's tools; use its key (ADR-020)")
        ACTOR.set(name)

def new_key(user: str, role: str = "officer") -> tuple[str, dict]:
    key = secrets.token_urlsafe(32)
    return key, {key_hash(key): {"user": user, "role": role}}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Make an API key for a user (ADR-017).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new")
    n.add_argument("user")
    n.add_argument("--role", default="officer", choices=sorted(ROLES))
    a = ap.parse_args()
    key, line = new_key(a.user, a.role)
    load_users({"LOANPRECHECK_USERS": json.dumps(line)})         # same checks as the service
    print(f"API key for {a.user} (give it to them once; it is not stored anywhere):\n  {key}\n"
          f"Add this entry to LOANPRECHECK_USERS:\n  {json.dumps(line)[1:-1]}", file=sys.stdout)
