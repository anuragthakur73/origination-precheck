# The completeness agent in the upload-to-decision flow (ADR-041). The agent is the one of precheck/agent_loop.py, unchanged: same prompt, tools, model,
# stops and version (agent-v5), so its evaluations are of what runs here. This module is what it talks to: a home loan case instead of an application.
#
# When: once, after the fixed checks have nothing left for the officer and before the Appraisal copilot writes its note. The fixed list finds what is
# missing at no cost (ADR-020 decisions 31 and 34); what the agent adds is facts that can't both be right. So it gets the last look, not the first.
# What it can do: leave a point on the officer's list. The officer corrects a figure, or keeps the file as it is with a reason. It confirms, changes and
# decides nothing. If it stops early or is switched off, the case goes on without it, and the authority's note says so.
#
# It works on a copy of the case in the shape it knows, made for one run and thrown away; only its suggestions and the run come back. It sees the loan
# file and the slips' or returns' fields. It does not see a page, a name of the applicant, a PAN, the bank statement or the valuer's and advocate's words.
# Home loans only: it was never given the rules or papers of a business loan.
import datetime, re, uuid

from appraisal import case_manager as CM
from precheck import agent_loop as L, agent_tools as T, application as AP, bureau as BU, documents as D, killswitch
from precheck.rules import SnapshotRules

NAME = "completeness_agent"
USER = "agent-completeness-v1"
SWITCHED_OFF = {"X-Agent-Stop": "switched_off"}

def application(case: dict, images, rules=None) -> AP.Application:
    """The case as the agent's tools show a file. A figure accepted by checks is a confirmed one here."""
    ac, extra = CM.home_case(case, images, rules=rules)
    aid = "A-" + (case["id"][2:] if re.fullmatch(r"C-[0-9a-f]{8}", case["id"]) else CM._hash(case["id"])[:8])
    lf = ac.file.model_dump(mode="json", exclude_none=True) | {"file_id": aid}
    at, inc = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0), extra["income"]
    kind = "itr" if any(d["kind"] == "itr" for d in case["docs"]) else "salary_slip"
    filled = [f"applicants[0].{k}" for k in inc.facts] if inc and inc.ready else []
    docs = []
    for d in case["docs"]:
        if d["kind"] != kind:
            continue
        try:
            ok = CM._MODEL[kind].model_validate(CM.settled(d))
        except ValueError:
            ok = None
        docs.append(D.Document(id=d["id"], type=kind, applicant=0, added_at=at, sha256=d["sha"], media_type="application/pdf", size=1,
                               pdf=D.FromPdf(sha256=d["file"], pages=d["pages"]), confirmed=ok, confirmed_by=CM.CHECKS if ok else None, confirmed_at=at if ok else None,
                               filled=filled if ok else []))
    return AP.Application(application_id=aid, created_at=at, product="home_loan", loan_file=lf, documents=docs, version=1,
                          bureau={"0": BU.Record.model_validate(case["bureau"])} if case["bureau"] else None)

class OnCase:
    """Answers the calls of agent_loop.run for one case, by the same functions as the service's /agent/ routes. Nothing else can be called, and
    nothing here reaches the case: `app` is the copy."""
    def __init__(self, app: AP.Application, rules):
        self.app, self.rules = app, rules

    def call(self, method: str, path: str, body: dict | None, headers: dict) -> tuple[int, dict, dict]:
        base = f"/agent/applications/{self.app.application_id}"
        if method == "POST" and re.fullmatch(r"/agent/runs/[^/]+/finish", path):         # never refused: a stopped run ends on record too
            return 200, {"ok": True}, {}
        if killswitch.off("completeness_agent"):
            return 503, {"detail": "the completeness agent is switched off; the officer works the file as before"}, SWITCHED_OFF
        try:
            return self._do(method, path.removeprefix(base) if path.startswith(base) else path, body or {})
        except AP.Refused as e:
            return 409, {"detail": str(e)}, {}
        except AP.ApplicationError as e:
            return 422, {"detail": str(e)}, {}

    def _do(self, method, what, body):
        view = lambda: T.application_view(self.app)
        if (method, what) == ("POST", "/runs"):
            return 201, {"run": uuid.uuid4().hex[:12], "version": self.app.version, "policy_questions": False}, {}
        if (method, what) == ("GET", ""):
            return 200, view(), {}
        if (method, what) == ("GET", "/documents"):
            return 200, {"documents": T.documents_view(self.app)}, {}
        if (method, what) == ("GET", "/policy"):
            return 200, T.policy_view(self.app, self.rules), {}
        if (method, what) == ("GET", "/agent/switches"):
            return 200, {"switches": T.switches_view()}, {}
        if (method, what) == ("POST", "/preview"):
            return 200, T.preview(self.app, self.rules), {}
        if method == "POST" and re.fullmatch(r"/documents/D\d+/read", what):
            return 409, {"detail": "every document here was read and its fields are confirmed; there is nothing to read"}, {}
        if method == "POST" and what == "/suggestions":
            self._save(AP.suggest(self.app, "pending_item", str(body.get("text") or ""), str(body.get("reason") or ""), by=USER, item=body.get("item")))
            return 200, view(), {}
        if method == "POST" and (m := re.fullmatch(r"/bureau/(\d)/request", what)):
            self._save(AP.suggest(self.app, "bureau_pull", f"Pull the credit bureau report for applicant {m[1]}", str(body.get("reason") or ""), by=USER, applicant=int(m[1])))
            return 200, view(), {}
        return 403, {"detail": "this is not one of the agent's tools"}, {}

    def _save(self, new: AP.Application) -> None:
        self.app = new.model_copy(update={"version": self.app.version + 1})

def due(case: dict) -> bool:
    """One look at one set of facts. Nothing for a business loan, nor for a case an officer sent on."""
    past = [r for r in case["runs"] if r["agent"] == NAME]
    return case["product"] == "home_loan" and not case["go_on"] and len(past) < CM.MAX_RUNS and not any(r["on"] == CM.fingerprint(case) for r in past)

def run(case: dict, images, client, rules=None) -> None:
    rules, on = rules or SnapshotRules(), CM.fingerprint(case)
    desk = OnCase(application(case, images, rules), rules)
    r = L.run(desk.app.application_id, desk, client)
    summary = "" if D._IDENTITY.search(r.summary) else r.summary
    case["runs"].append({"agent": NAME, "purpose": "look", "on": on, "at": CM._now(), "version": L.VERSION, "model": r.model, "stop": "submitted" if r.stop == "finished" else r.stop,
                         "detail": r.detail[:300], "steps": len(r.steps), "cost_usd": r.cost_usd, "outcome": None, "summary": summary, "narrative": None})
    mine = case.setdefault("suggestions", [])
    for s in desk.app.suggestions:
        mine.append({"id": f"S{len(mine) + 1}", "on": on, "item": s.item or s.kind, "text": s.text, "why": s.reason, "answer": None})
    CM.event(case, NAME, "agent run", purpose="look", stop=case["runs"][-1]["stop"], steps=len(r.steps), cost_usd=r.cost_usd, points=len(desk.app.suggestions))

def open_points(case: dict) -> list[dict]:
    """What it asked about the facts as they stand and nobody has answered. When a fact changes, the point is gone and the agent looks again."""
    mine = [s for s in case.get("suggestions", []) if s["answer"] is None]
    if not mine:
        return []
    on = CM.fingerprint(case)
    return [s for s in mine if s["on"] == on]

def before(case: dict, s: dict) -> str | None:
    """What an officer answered on the same place earlier, about other facts: shown beside the point, never applied."""
    return next((f"{x['answer']['by']}: {x['answer']['reason']}" for x in reversed(case["suggestions"]) if x["answer"] and x["item"] == s["item"]), None)

def keep(case: dict, sid: str, reason: str, by: str) -> None:
    """The officer looked, and the file is right as it stands."""
    CM._open(case)
    reason = (reason or "").strip()
    if not 10 <= len(reason) <= 300 or D._IDENTITY.search(reason):
        raise CM.CaseError("give the reason in 10 to 300 characters, without a PAN or Aadhaar number")
    s = next((s for s in open_points(case) if s["id"] == sid), None)
    if s is None:
        raise CM.Refused("this point is not open: it was answered, or the facts have changed since")
    s["answer"] = {"by": by, "reason": reason, "at": CM._now()}
    CM.event(case, by, "agent's point answered", point=sid, item=s["item"])

def trail(case: dict) -> list[str]:
    """For the authority: whether the agent looked at these facts, and what became of its points. Its own words are not repeated."""
    on = CM.fingerprint(case)
    r = next((r for r in reversed(case["runs"]) if r["agent"] == NAME and r["on"] == on), None)
    if r is None:
        return []
    mine = [s for s in case.get("suggestions", []) if s["on"] == on]
    out = [f"- Completeness agent ({r['version']}): " + (f"looked at the file, {len(mine)} point(s) for the officer" if r["stop"] == "submitted" else
                                                        f"stopped before it finished ({r['stop'].replace('_', ' ')}), {len(mine)} point(s) for the officer")]
    return out + [f"  - {s['item']}: " + (f"kept as it is by {s['answer']['by']}: {s['answer']['reason']}" if s["answer"] else "not answered") for s in mine]

def forget(case: dict) -> None:
    """Retention: its words and the officer's go; the places and who answered stay."""
    for s in case.get("suggestions", []):
        s["text"] = s["why"] = ""
        if s["answer"]:
            s["answer"]["reason"] = "(cleared by the retention rule)"
