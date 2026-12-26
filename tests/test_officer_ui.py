# The officer page (Week 18 S1, ADR-019): /ui and its script are open and hold no data; everything they show comes from
# routes that need a key; the report the page shows is the CLI's report; the page never stores the key or writes the
# service's text as HTML.
import json, pathlib, re
import pytest
from fastapi.testclient import TestClient
from precheck import application as A, auth, officer_ui
from precheck.api import create_app
from precheck.report import view, to_html
from precheck.rules import SnapshotRules
from eval.recorded import RecordedOneA

ROOT = pathlib.Path(__file__).parent.parent
UI = ROOT / "precheck" / "ui"
KEY, OTHER = "k-officer-ui-test-1", "k-officer-ui-test-2"
USERS = {auth.key_hash(KEY): {"user": "officer1", "role": "officer"},
         auth.key_hash(OTHER): {"user": "admin1", "role": "admin"}}
H = {"X-API-Key": KEY}
RULES = SnapshotRules()

@pytest.fixture
def c():
    store = A.Store()
    yield TestClient(create_app(store, RULES, RecordedOneA(), users=USERS))
    store.close()

def test_page_and_script_are_open_and_locked_down(c):
    for path, kind in (("/ui", "text/html"), ("/ui/app.js", "text/javascript")):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["content-type"].startswith(kind)
        csp = r.headers["content-security-policy"]
        assert "default-src 'self'" in csp and "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
        assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"

def test_page_loads_nothing_from_elsewhere():
    page = (UI / "officer.html").read_text(encoding="utf-8")
    js = (UI / "officer.js").read_text(encoding="utf-8")
    assert not re.search(r"""(src|href)\s*=\s*["']https?://""", page)          # no CDN, no fonts, no trackers
    assert re.findall(r"<script[^>]*>", page) == ['<script src="/ui/app.js">']   # one script, from this service
    assert not re.search(r"fetch\(\s*[\"'`]https?://", js)

def test_page_never_stores_the_key_or_writes_service_text_as_html():
    js = (UI / "officer.js").read_text(encoding="utf-8")
    for bad in ("localStorage", "sessionStorage", "document.cookie", "indexedDB", "innerHTML", "outerHTML",
                "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert bad not in js, bad
    assert '"X-API-Key": KEY' in js                                            # the key travels only in the header
    assert not re.search(r"[?&](key|api_key)=", js)                             # never in a URL
    page = (UI / "officer.html").read_text(encoding="utf-8")
    frame = re.search(r'<iframe id="report"[^>]*>', page).group(0)
    assert 'sandbox="allow-popups allow-popups-to-escape-sandbox"' in frame      # the report frame runs no scripts
    assert 'type="password"' in page and 'autocomplete="off"' in page

def test_examples_need_a_key(c):
    for path in ("/ui/examples", "/ui/examples/F01", "/applications/A-00000000/report.html"):
        assert c.get(path).status_code == 401, path

def test_examples_list_every_golden_file(c):
    got = c.get("/ui/examples", headers=H).json()["examples"]
    want = sorted(p.stem for p in (ROOT / "golden").glob("F*.json"))
    assert sorted(x["id"] for x in got) == want
    assert {x["product"] for x in got} == {"home_loan", "vehicle_loan", "lap"}
    f17 = next(x for x in got if x["id"] == "F17")
    assert f17["notes"] is True

@pytest.mark.parametrize("bad", ["F99", "..%2Fpytest", "F01.json", "x", "F1"])
def test_unknown_or_odd_example_ids_404(c, bad):
    assert c.get(f"/ui/examples/{bad}", headers=H).status_code == 404

def test_an_example_is_the_golden_file_as_reviewed(c):
    g = json.loads((ROOT / "golden" / "F11.json").read_text(encoding="utf-8"))
    ex = c.get("/ui/examples/F11", headers=H).json()
    assert ex["file"] == g["file"] and ex["as_on"] == g["file"]["as_on"] and ex["title"] == g["title"]

def test_only_golden_files_are_served(c, tmp_path, monkeypatch):
    (tmp_path / "secret.json").write_text('{"golden_id": "secret", "title": "x", "file": {}}', encoding="utf-8")
    (tmp_path / "F01.json").write_text((ROOT / "golden" / "F01.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(officer_ui, "GOLDEN", tmp_path)
    assert c.get("/ui/examples/secret", headers=H).status_code == 404       # a .json that exists, but not a golden file
    assert c.get("/ui/examples/F01", headers=H).status_code == 200

def _checked(c, gid: str) -> dict:
    """What the page does: create, documents pending, put the example, ready, pre-check, 'not yet' to any question."""
    ex = c.get(f"/ui/examples/{gid}", headers=H).json()
    a = c.post("/applications", json={"product": ex["product"], "as_on": ex["as_on"]}, headers=H).json()
    aid = a["application_id"]
    assert c.get(f"/applications/{aid}/report.html", headers=H).status_code == 404       # nothing to show yet
    a = c.post(f"/applications/{aid}/state", json={"version": a["version"], "to": "documents_pending"}, headers=H).json()
    a = c.put(f"/applications/{aid}/file", json={"version": a["version"], "loan_file": {**ex["file"], "file_id": aid}},
              headers=H).json()
    a = c.post(f"/applications/{aid}/state", json={"version": a["version"], "to": "ready_for_precheck"}, headers=H).json()
    r = c.post(f"/applications/{aid}/precheck", json={"version": a["version"]}, headers=H).json()
    while r.get("questions"):
        r = c.post(f"/applications/{aid}/precheck/answers", headers=H,
                   json={"version": r["application"]["version"], "run": r["run"],
                         "answers": {q["id"]: None for q in r["questions"]}}).json()
    return r["application"]

@pytest.mark.parametrize("gid", ["F01", "F07", "F17", "F36", "F39", "F08"])
def test_report_html_is_the_cli_report_of_what_is_on_record(c, gid):
    app = _checked(c, gid)
    r = c.get(f"/applications/{app['application_id']}/report.html", headers=H)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "default-src 'none'" in r.headers["content-security-policy"]
    rep = app["precheck"]["report"]
    import datetime
    pol = RULES.in_force(rep["product"], datetime.date.fromisoformat(rep["as_on"])) if rep.get("policy_version") else None
    assert r.text == to_html(view(rep, pol, (), app["loan_file"]))
    assert app["events"][-1]["by"] == "officer1"                               # the page's changes name the user
    assert "<script" not in r.text.lower()                                     # nothing to run in the frame

def test_report_html_of_another_application_404(c):
    assert c.get("/applications/A-0000beef/report.html", headers=H).status_code == 404

def test_the_page_is_not_in_the_api_schema_but_the_report_is(c):
    paths = c.get("/openapi.json").json()["paths"]
    assert "/ui" not in paths and "/ui/app.js" not in paths
    assert "/applications/{aid}/report.html" in paths and "/ui/examples" in paths

def test_only_the_page_and_its_script_were_opened():
    assert auth.PUBLIC - {"/health", "/docs", "/openapi.json", "/docs/oauth2-redirect", "/redoc"} == {"/ui", "/ui/app.js", "/appraisal/ui",
                                                                                         "/appraisal/ui/app.js",   # Project 2C S10
                                                                                         "/case/ui", "/case/ui/app.js",   # ADR-034
                                                                                         "/closing/ui", "/closing/ui/app.js"}   # ADR-036

def test_the_script_knows_every_state_and_product():
    js = (UI / "officer.js").read_text(encoding="utf-8")
    for s in A.STATES if hasattr(A, "STATES") else ("draft", "documents_pending", "ready_for_precheck", "checked",
                                                    "ready_to_submit", "closed"):
        assert f"{s}:" in js, s
    for p in ("home_loan", "vehicle_loan", "lap"):
        assert f"{p}:" in js or f'"{p}"' in js, p
    assert officer_ui.GID.match("F02b") and not officer_ui.GID.match("../F01")

def test_page_never_shows_one_applications_report_on_another():
    # found 20 Dec: after a failed pre-check on F17 the page still showed F01's report (ADR-019)
    js = (UI / "officer.js").read_text(encoding="utf-8")
    body = js[js.index("function setApp(a) {"):js.index("function drawFile(")]
    assert 'APP.application_id !== a.application_id' in body and '$("#report").srcdoc = ""' in body
    assert '$("#report-wrap").classList.add("hidden")' in body.split("APP = a;")[0]

def test_a_failed_pre_check_reloads_the_application_and_explains_1a():
    js = (UI / "officer.js").read_text(encoding="utf-8")
    run = js[js.index("async function runPrecheck()"):js.index("async function reload()")]
    assert "await reload();" in run and "throw explain(e);" in run
    ans = js[js.index("async function answer()"):js.index("async function showReport()")]
    assert "await reload();" in ans and "throw explain(e);" in ans
    expl = js[js.index("function explain(e)"):js.index("async function afterRun(")]
    assert "e.status === 503" in expl and "No report was made" in expl and "fly status -a bank-policy-qa" in expl

def test_page_clears_the_report_when_the_application_has_no_pre_check():
    # sent back to edit, the service clears the pre-check; the page must not keep the old report (ADR-019)
    js = (UI / "officer.js").read_text(encoding="utf-8")
    body = js[js.index("function setApp(a) {"):js.index("function drawFile(")].split("APP = a;")[0]
    cond = next(l for l in body.splitlines() if l.strip().startswith("if ("))
    assert "|| !a.precheck)" in cond

def test_the_agents_suggestions_are_apart_from_the_file_with_their_reasons_and_a_warning():
    # Week 19 S4 (ADR-020; plan: automation bias): a panel of its own, not inside the file the officer edits and confirms;
    # each suggestion with the agent's reason; the officer accepts or ignores one at a time, and that is logged.
    page = (UI / "officer.html").read_text(encoding="utf-8")
    panel = re.search(r'<div id="agent" class="hidden">(.*?)\n      </div>', page, re.S).group(1)
    edit = re.search(r'<div id="edit">(.*?)\n      </div>', page, re.S).group(1)
    assert 'id="agent"' not in edit and "<th>Why the agent says so</th>" in panel
    for words in ("can be wrong", "check each one", "logged", "never decides on credit"):
        assert words in " ".join(panel.split()), words
    js = (UI / "officer.js").read_text(encoding="utf-8")
    assert "why.textContent = x.reason" in js and "what.textContent = x.text" in js
    assert re.search(r'api\("POST", `/applications/\$\{APP.application_id\}/suggestions/', js)
    assert '[[yes, "accepted"], [no, "ignored"]]' in js and "drawAgent(a);" in js
    assert "accept all" not in js.lower()                                        # one at a time, never in bulk

def test_consistency_findings_have_their_own_panel_kept_only_with_a_reason():
    # ADR-022: fixed checks, shown apart from the agent's suggestions; the officer keeps a finding only with a reason,
    # and the text is set as text, never as markup.
    page = (UI / "officer.html").read_text(encoding="utf-8")
    panel = re.search(r'<div id="checks" class="hidden">(.*?)\n      </div>', page, re.S).group(1)
    for words in ("no model", "pre-check waits", "say why", "logged", "checks them again"):
        assert words in " ".join(panel.split()), words
    js = (UI / "officer.js").read_text(encoding="utf-8")
    body = js[js.index("async function drawChecks("):js.index("async function decide(")]
    assert "what.textContent = f.text" in body and "innerHTML" not in body
    assert re.search(r'api\("GET", `/applications/\$\{a.application_id\}/checks`\)', body)
    assert "/checks/clear`" in body and "reason: (reason || \"\").trim()" in body
    assert "drawChecks(a)" in js
