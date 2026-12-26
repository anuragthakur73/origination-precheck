# Week 19 S1 (ADR-020): the file-completeness agent's named user and role. Least privilege (RBI MRM guidance, final 3 Dec
# 2026, para 54(ii)): an agent key reaches only AGENT_ROUTES; until S2 adds its tools that is /me. Every other route is
# refused with 403 before it runs, and nothing changes.
import json, pathlib
import pytest
from fastapi.testclient import TestClient
from precheck import application as A, auth
from precheck.api import create_app

ROOT = pathlib.Path(__file__).parent.parent
KEY_G, USERS_G = auth.new_key("agent-completeness-v1", "agent")
KEY_O, USERS_O = auth.new_key("priya")
KEY_A, USERS_A = auth.new_key("anurag", "admin")
USERS = {**USERS_G, **USERS_O, **USERS_A}

@pytest.fixture
def store():
    s = A.Store()
    yield s
    s.close()

def _h(key):
    return {"X-API-Key": key}

def test_agent_users_must_be_named_as_agents_and_only_they():
    assert auth.load_users({"LOANPRECHECK_USERS": json.dumps(USERS_G)}) == USERS_G
    for user, role in (("completeness-bot", "agent"), ("agent-x", "officer"), ("agent-x", "admin")):
        with pytest.raises(auth.ConfigError, match="agent"):
            auth.load_users({"LOANPRECHECK_USERS": json.dumps(auth.new_key(user, role)[1])})
    with pytest.raises(auth.ConfigError, match="1-32 letters"):    # the plan's agent:completeness-v1 is not a valid id
        auth.load_users({"LOANPRECHECK_USERS": json.dumps(auth.new_key("agent:completeness-v1", "agent")[1])})

def test_agent_sees_who_it_is(store):
    c = TestClient(create_app(store, users=USERS))
    assert c.get("/me", headers=_h(KEY_G)).json() == {"user": "agent-completeness-v1", "role": "agent", "auth": "on"}

def test_agent_allowlist_is_its_tools_and_me():
    assert {p for _, p in auth.AGENT_ROUTES} - {"/me"} == {p for _, p in auth.AGENT_ROUTES if p.startswith("/agent/")}
    assert len(auth.AGENT_ROUTES) == 12        # /me, the eight tools of S2, and S3: a run starts, ask_policy, finish

def test_every_other_route_refuses_the_agent_and_nothing_changes(store, monkeypatch):
    monkeypatch.setenv("LOANPRECHECK_COSTLY_PER_MIN", "100")               # this test calls every costly route in one minute
    c = TestClient(create_app(store, users=USERS))
    gid = json.loads((ROOT / "golden" / "F01.json").read_text(encoding="utf-8"))["file"]
    made = c.post("/applications", json={"product": "home_loan", "as_on": "2027-01-15"}, headers=_h(KEY_O)).json()
    aid, before = made["application_id"], store.get(made["application_id"])
    checked = []
    for route in c.app.routes:
        path = getattr(route, "path", "")
        if path in auth.PUBLIC or not getattr(route, "methods", None):
            continue
        url = (path.replace("{aid}", aid).replace("{doc}", "D1").replace("{applicant}", "0").replace("{gid}", "F01")
               .replace("{name}", "KILL_SWITCH_BUREAU").replace("{sid}", "S1"))
        for m in route.methods - {"HEAD", "OPTIONS"}:
            if (m, path) in auth.AGENT_ROUTES:
                continue
            body = {"version": 1, "to": "ready_for_precheck", "loan_file": gid, "on": True, "reason": "planted test",
                    "outcome": "withdrawn", "fields": {}, "decisions": []}
            r = c.request(m, url, headers=_h(KEY_G), json=body)
            assert r.status_code == 403, (m, path, r.status_code)
            assert "agent" in r.json()["detail"]
            checked.append((m, path))
    assert len(checked) >= 25
    assert {("POST", "/governance/switches/{name}"), ("PUT", "/applications/{aid}/file"),
            ("POST", "/applications/{aid}/state"), ("POST", "/applications/{aid}/documents/{doc}/confirm"),
            ("GET", "/applications/{aid}"), ("GET", "/applications/{aid}/documents/{doc}/image")} <= set(checked)
    assert store.get(aid) == before                                # not one event added
    assert store.switch_log() == [] and len(store.list()) == 1

def test_an_officer_key_is_not_narrowed(store):
    c = TestClient(create_app(store, users=USERS))
    made = c.post("/applications", json={"product": "home_loan", "as_on": "2027-01-15"}, headers=_h(KEY_O))
    assert made.status_code == 201
    assert c.get(f"/applications/{made.json()['application_id']}", headers=_h(KEY_O)).status_code == 200
