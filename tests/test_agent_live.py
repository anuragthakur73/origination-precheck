# The agent on a running service (21 Dec 2026): the loop over HTTP with the agent's own key. CI has no sockets, so the
# requests go through a fake opener into the real app in this process: every byte the loop sends is a real HTTP request
# (method, path, headers, JSON body), and every answer is the service's own, refusals included.
import email.message, io, json, urllib.error, urllib.parse
import pytest
from fastapi.testclient import TestClient
from agent import build
from precheck import agent_loop as L, application as A, auth, killswitch
from precheck.api import Images, create_app
from tests.test_agent_eval import Script

KEY, USERS = auth.new_key("agent-completeness-v1", "agent")
OKEY, OUSERS = auth.new_key("priya")

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_COMPLETENESS_AGENT", "LOANPRECHECK_AGENT_KEY"):
        monkeypatch.delenv(k, raising=False)
    yield
    killswitch.use(None)

@pytest.fixture
def svc():
    store = A.Store()
    app = build.application("C08", build.SETS["C08"])
    store.save(app, 0)
    tc = TestClient(create_app(store, images=Images(), users={**USERS, **OUSERS}, readers={}, itr_readers={}, onea=None))
    yield store, tc, app.application_id
    store.close()

def opener_for(tc, seen=None):
    def open_(req, timeout=None):
        u = urllib.parse.urlsplit(req.full_url)
        assert u.scheme == "https" and u.netloc == "precheck.example"
        h = dict(req.header_items())
        if seen is not None:
            seen.append((req.get_method(), u.path, h))
        r = tc.request(req.get_method(), u.path, content=req.data, headers=h)
        msg = email.message.Message()
        for k, v in r.headers.items():
            msg[k] = v
        if r.status_code >= 400:
            raise urllib.error.HTTPError(req.full_url, r.status_code, "", msg, io.BytesIO(r.content))
        class Resp(io.BytesIO):
            status, headers = r.status_code, msg
        return Resp(r.content)
    return open_

LOOK = [("get_application", {}), ("list_documents", {}), ("precheck_preview", {}),
        ("add_pending_item", {"item": "income:0:not_confirmed", "text": "Confirm the three slips."}),
        ("finish", {"summary": "The slips are read but not confirmed."})]

def test_a_run_over_http_reaches_the_record_and_the_call_log(svc):
    store, tc, aid = svc
    seen = []
    r = L.live("https://precheck.example", aid, key=KEY, client=Script(LOOK), opener=opener_for(tc, seen))
    assert r.stop == "finished" and r.run and len(r.steps) == 4
    app = store.get(aid)
    assert [s.item for s in app.suggestions] == ["income:0:not_confirmed"] and app.suggestions[0].by == "agent-completeness-v1"
    calls = store.calls(r.run)
    assert [c["status"] for c in calls] == [201, 200, 200, 200, 200, 200]      # start, 4 tools, finish
    assert all(c["path"].startswith("/agent/") for c in calls)
    assert all(h.get("X-api-key") == KEY for _, _, h in seen)                # the agent's own key on every request
    assert app.loan_file == build.application("C08", build.SETS["C08"]).loan_file   # nothing typed into the file

def test_the_service_refuses_what_the_key_may_not_do_over_http_too(svc):
    store, tc, aid = svc
    h = L.HTTP("https://precheck.example", KEY, opener=opener_for(tc))
    st, data, _ = h.call("POST", f"/applications/{aid}/state", {"version": 0, "to": "ready_for_precheck"}, {})
    assert st == 403 and "agent" in data["detail"]
    st, _, _ = L.HTTP("https://precheck.example", OKEY, opener=opener_for(tc)).call(
        "GET", f"/agent/applications/{aid}", None, {})
    assert st == 403                                                          # an officer's key can't act as the agent

def test_switched_off_no_run_and_the_command_says_so(svc, monkeypatch, capsys):
    store, tc, aid = svc
    monkeypatch.setenv("KILL_SWITCH_COMPLETENESS_AGENT", "1")
    r = L.live("https://precheck.example", aid, key=KEY, client=Script(LOOK), opener=opener_for(tc))
    assert r.run is None and r.stop == "switched_off"
    assert store.get(aid).events[-1].kind == "switched_off"
    monkeypatch.setenv("LOANPRECHECK_AGENT_KEY", KEY)
    monkeypatch.setattr(L, "live", lambda url, app: L.run(app, L.HTTP(url, KEY, opener=opener_for(tc)), client=Script(LOOK)))
    assert L.main(["--url", "https://precheck.example", "--application", aid]) == 1
    assert "no run: switched_off" in capsys.readouterr().err

@pytest.mark.parametrize("url, key, why", [("http://precheck.example", KEY, "https"), ("ftp://x", KEY, "not a service"),
                                           ("https://precheck.example", "", "no agent key")])
def test_refused_before_any_request(url, key, why):
    with pytest.raises(L.ServiceError, match=why):
        L.HTTP(url, key, opener=lambda *a, **k: pytest.fail("no request may be sent"))

def test_http_on_this_machine_is_allowed():
    assert L.HTTP("http://127.0.0.1:8000", KEY).base == "http://127.0.0.1:8000"

def test_an_unreachable_service_is_reported_not_raised(monkeypatch, capsys):
    def down(req, timeout=None):
        raise urllib.error.URLError("connection refused")
    monkeypatch.setenv("LOANPRECHECK_AGENT_KEY", KEY)
    monkeypatch.setattr(L, "live", lambda url, app: L.run(app, L.HTTP(url, KEY, opener=down), client=Script(LOOK)))
    assert L.main(["--url", "https://precheck.example", "--application", "A-1234abcd"]) == 2
    assert "could not be reached" in capsys.readouterr().err

def test_the_key_is_never_an_argument():
    with pytest.raises(SystemExit):
        L.main(["--url", "https://x.example", "--application", "A-1234abcd", "--key", KEY])
    with pytest.raises(SystemExit):
        L.main(["C08", "--url", "https://x.example", "--application", "A-1234abcd"])   # one or the other
