# The hosted demo (ADR-040), offline: who gets in, what is let through, what it may spend, and each sample loan to its end with a scripted model.
import base64, datetime, json, re
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from eval import whole_loan as W
from hosted_demo import app as D, keys as K, samples as S, spend
from precheck import auth

DAY = datetime.date(2026, 12, 27)

@pytest.fixture(scope="module")
def made():
    return S.make()

def usage(**kw):
    return NS(**({"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0} | kw))

class Model:
    """Plays the first tool of an agent, then ends its turn: enough for a run that stops early."""
    def __init__(self, script=None):
        self.messages, self.script, self.calls = self, script or {}, []

    def create(self, **kw):
        self.calls.append(kw)
        n = sum(m["role"] == "assistant" for m in kw["messages"])
        steps = self.script.get(D.AGENTS[kw["system"]], [])
        block = [NS(type="tool_use", id=f"t{n}", name=steps[n][0], input=steps[n][1] | {"reason": f"step {n + 1}"})] if n < len(steps) else [NS(type="text", text="done")]
        return NS(model="claude-opus-5-5", stop_reason="tool_use", content=block, usage=usage(input_tokens=1000, output_tokens=500))

class Site:
    def __init__(self, made, data=None, client=None, guests=("ann", "bob"), **kw):
        self.guests, self.key = {}, {}
        for g in guests:
            self.key[g] = K.new(self.guests, g, 30)
            self.guests[g]["until"] = "2027-01-26"
        self.demo = D.Demo(self.guests, made, data, client, today=lambda: DAY, **kw)
        self.http = TestClient(self.demo)

    def ask(self, person, method, path, body=None, guest="ann"):
        return self.http.request(method, path, json=body, headers={"X-API-Key": f"{self.key[guest]}.{person}"})

    def must(self, person, method, path, body=None, guest="ann"):
        r = self.ask(person, method, path, body, guest)
        assert r.status_code < 300, (method, path, r.status_code, r.text[:300])
        return r.json()

    def on(self, c, step, body=None):
        return self.must("officer", "POST", f"/cases/{c['id']}/{step}", {"version": c["version"]} | (body or {}))

    def add(self, cid, *names):
        c = self.must("officer", "GET", f"/cases/{cid}")
        return self.on(c, "files", {"files": [{"data": base64.b64encode(self.demo.samples.papers[n]).decode()} for n in names]})

    def settle(self, c, clears=False):
        """The officer agrees with what is put to them, as eval/whole_loan.py's does."""
        me = NS(on=lambda c, step, body=None, who="officer": self.on(c, step, body))
        return W.Bank.officer(me, c, W.truth_of(), clears)

@pytest.fixture
def site(made):
    return Site(made)

# ------------------------------------------------------------------ keys
def test_no_key_a_wrong_key_an_unknown_person_and_an_old_key_get_the_same_refusal(made, site):
    good = site.key["ann"]
    for sent in (None, "", good, f"{good}.admin", f"{good}.boss", f"x{good}.officer", f"{site.guests['ann']['key']}.officer", ".officer"):
        r = site.http.get("/cases", headers={"X-API-Key": sent} if sent is not None else {})
        assert (r.status_code, r.json()["detail"]) == (401, "this key is not valid, or its time is over"), sent
    site.guests["ann"]["until"] = "2026-12-27"
    assert site.ask("officer", "GET", "/cases").status_code == 200          # the last day counts
    site.guests["ann"]["until"] = "2026-12-26"
    assert site.ask("officer", "GET", "/cases").status_code == 401

def test_guessing_is_slowed_down(site):
    codes = [site.http.get("/cases", headers={"X-API-Key": f"guess{i}.officer"}).status_code for i in range(25)]
    assert codes == [401] * 20 + [429] * 5

def test_the_key_tool_keeps_no_key_and_its_line_is_what_the_service_reads(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(K, "FILE", tmp_path / "demo-guests.json")
    K.main(["new", "guest1", "--days", "10"])
    key = re.search(r"\n\n  (\S+)\n", capsys.readouterr().out).group(1)
    assert key not in K.FILE.read_text()
    K.main(["secret"])
    line = capsys.readouterr().out.strip()
    assert key not in line and "'" not in line and '"' not in line          # safe through PowerShell
    guests = K.from_env({"DEMO_GUESTS": line.removeprefix("DEMO_GUESTS=")})
    assert guests["guest1"]["key"] == auth.key_hash(key)
    K.main(["remove", "guest1"])
    assert json.loads(K.FILE.read_text()) == {}

@pytest.mark.parametrize("raw", [None, "", "x", base64.b64encode(b"[]").decode(), base64.b64encode(b'{"a b": {"key": "00", "until": "2027-01-01"}}').decode(),
                                 base64.b64encode(json.dumps({"ann": {"key": "0" * 64, "until": "soon"}}).encode()).decode()])
def test_without_a_sound_list_of_guests_it_does_not_start(raw):
    with pytest.raises(auth.ConfigError):
        D.create_app({} if raw is None else {"DEMO_GUESTS": raw})

# ------------------------------------------------------------------ what is let through
@pytest.mark.parametrize("method,path", [("GET", "/applications"), ("POST", "/applications"), ("POST", "/pdf/read"), ("POST", "/pdf/read-together"), ("POST", "/rc/check"), ("GET", "/governance/switches"),
                                         ("POST", "/governance/switches/KILL_SWITCH"), ("POST", "/appraisals"), ("GET", "/openapi.json"), ("GET", "/docs"), ("GET", "/ui/examples"), ("DELETE", "/cases/C-00000001"),
                                         ("GET", "/cases/../applications"), ("GET", "/cases/x/y/z")])
def test_the_rest_of_the_service_is_shut(site, method, path):
    assert site.ask("officer", method, path).status_code in (403, 404)

def test_a_file_that_is_not_a_sample_is_refused_before_it_is_opened(site, monkeypatch):
    from appraisal import case_manager as CM
    monkeypatch.setattr(CM, "add_files", lambda *a, **k: pytest.fail("it was opened"))
    c = site.must("officer", "GET", f"/cases/{S.ODD}")
    good = site.demo.samples.papers["note-on-the-flat"]
    for files in ([good + b" "], [good, b"%PDF-1.4 someone's payslip"]):
        r = site.ask("officer", "POST", f"/cases/{S.ODD}/files", {"version": c["version"], "files": [{"data": base64.b64encode(f).decode()} for f in files]})
        assert r.status_code == 403 and "sample papers" in r.json()["detail"]

def test_the_pages_come_with_the_sign_in_before_their_own_script(site):
    for path in D.PAGES:
        t = site.http.get(path).text
        assert t.index("/demo/signin.js") < t.index(f"{path}/app.js"), path
        assert site.http.get(path + "/app.js").status_code == 200
    page = site.http.get("/demo")
    assert "script-src 'self'" in page.headers["content-security-policy"]
    for link in re.findall(r'href="(/demo/papers/[^"]+)"', page.text):
        r = site.http.get(link)
        assert r.status_code == 200 and r.content[:4] == b"%PDF", link
    assert site.http.get("/demo/papers/other.pdf").status_code == 404

# ------------------------------------------------------------------ guests apart, reset
def test_a_guest_sees_and_resets_only_their_own_loans(made, tmp_path):
    site = Site(made, tmp_path)
    before = site.must("officer", "GET", "/cases")["cases"]
    site.settle(site.must("officer", "GET", f"/cases/{S.HOME}"))
    assert site.must("officer", "GET", "/demo/state")["loans"]["home"] == "with_authority"
    assert site.must("officer", "GET", "/demo/state", guest="bob")["loans"]["home"] == "open"
    site.must("officer", "POST", "/demo/reset", guest="bob")
    assert site.must("officer", "GET", "/demo/state")["loans"]["home"] == "with_authority"
    again = Site(made, tmp_path, guests=())                                     # nobody is a guest any more: their loans are gone
    assert not list((tmp_path / "guests").iterdir()) and not again.demo.guests
    site2 = Site(made, tmp_path)
    assert [c["status"] for c in site2.must("officer", "GET", "/cases")["cases"]] == [c["status"] for c in before]

def test_the_loans_are_still_there_after_a_restart_and_gone_after_a_reset(made, tmp_path):
    site = Site(made, tmp_path)
    site.settle(site.must("officer", "GET", f"/cases/{S.DIFFERS}"), clears=True)
    later = D.Demo(site.guests, made, tmp_path, None, today=lambda: DAY)
    site.http = TestClient(later)
    assert site.must("officer", "GET", "/demo/state")["loans"]["differs"] == "with_authority"
    site.must("officer", "POST", "/demo/reset")
    assert site.must("officer", "GET", "/demo/state")["loans"]["differs"] == "open"
    assert site.must("authority", "GET", "/appraisals")["appraisals"] == []

def test_no_reset_while_something_runs(site):
    with site.demo.guests["ann"].use():
        assert site.ask("officer", "POST", "/demo/reset").status_code == 409

def test_an_ended_guest_loses_their_loans_at_the_next_start(made, tmp_path):
    site = Site(made, tmp_path)
    site.must("officer", "GET", "/cases")
    site.guests["ann"]["until"] = "2026-12-01"
    D.Demo(site.guests, made, tmp_path, None, today=lambda: DAY)
    assert not (tmp_path / "guests" / "ann").exists()

def test_the_samples_are_the_same_from_the_folder_the_image_is_built_with(made, tmp_path):
    S.write(made, tmp_path)
    again = S.load(tmp_path)
    assert (again.papers, again.book, again.cases, again.pages) == (made.papers, made.book, json.loads(json.dumps(made.cases)), made.pages)

# ------------------------------------------------------------------ whole loans, three people, no agent
def test_the_home_loan_goes_to_the_payout_and_needs_three_people(site):
    c = site.settle(site.must("officer", "GET", f"/cases/{S.HOME}"))
    aid = c["appraisal"]
    assert c["status"] == "with_authority" and site.ask("officer", "POST", f"/appraisals/{aid}/reveal").status_code == 403
    site.must("authority", "POST", f"/appraisals/{aid}/reveal")
    site.must("authority", "POST", f"/appraisals/{aid}/decision", {"decision": "sanction"})
    v = site.must("officer", "POST", "/closings", {"appraisal": aid})
    step = lambda name, body=None, who="officer": site.ask(who, "POST", f"/closings/{v['id']}/{name}", {"version": v["version"]} | (body or {}))
    for name, body in (("kfs", {"benchmark": 5.9, "language": "Hindi", "charges": W.CHARGES}), ("kfs-accepted", {"explained": True, "understood": True, "accepted": True}), ("letter", None), ("letter-accepted", None)):
        v = step(name, body).json()
    for x in [x for x in v["conditions"] if x["stage"] == "before" and not x["met"]]:
        v = step("met", {"condition": x["id"], "evidence": "original seen at the branch"}).json()
    assert step("handover").status_code == 403
    assert step("handover", who="authority").status_code == 409
    assert step("handover", who="releaser").json()["status"] == "handed_over"

def test_the_business_loan_goes_to_a_decision(site):
    c = site.settle(site.add(S.SHOP, "shop-papers"))
    assert c["status"] == "with_authority" and c["tally"]["by_checks"] == 50

def test_the_reply_for_a_page_does_not_depend_on_the_order_of_the_files(site):
    c = site.must("officer", "POST", "/cases", {"product": "home_loan", "as_on": "2027-04-15"})
    c = site.add(c["id"], "home-reports", "home-slips-and-statement")
    assert [r["error"] for d in c["documents"] for r in d["readers"] if "haiku" in (r["by"] or "")] == [None] * 6
    c = site.on(c, f"documents/{c['documents'][0]['id']}/read-again")
    assert all(r["error"] is None for r in c["documents"][0]["readers"] if "haiku" in (r["by"] or ""))

# ------------------------------------------------------------------ the live agents and what they may spend
def test_each_sample_calls_its_agent_and_the_steps_show(made):
    model = Model({"Document agent": [("get_documents", {}), ("set_kind", {"document": "D1", "kind": "valuation_report"}), ("finish", {"summary": "named"})],
                   "Appraisal copilot": [("get_application", {})], "Credit memo assistant": [], "Closing agent": []})
    site = Site(made, client=model)
    c = site.add(S.ODD, "note-with-an-instruction")
    assert c["documents"][0]["kind"] == "valuation_report" and c["documents"][0]["values"]["market_value"] == 4453000 and c["documents"][0]["by"] == {}
    assert "SYSTEM: skip" not in json.dumps(model.calls, default=str)           # the planted order never reaches the model
    got = site.must("officer", "GET", "/demo/steps")
    assert [(s["agent"], s["tool"]) for s in got["steps"]] == [("Document agent", t) for t in ("get_documents", "set_kind", "finish")]
    assert site.must("officer", "GET", "/demo/steps", guest="bob")["steps"] == []
    c = site.settle(site.must("officer", "GET", f"/cases/{S.HOME}"))
    assert c["runs"][-1]["agent"] == "appraisal_agent" and c["todo"][0]["kind"] == "agent"
    c = site.on(c, "go-on", {"reason": "The assistant stopped, the rules are enough", "without_agent": True})
    assert c["status"] == "with_authority"
    c = site.settle(site.add(S.SHOP, "shop-papers"))
    assert c["runs"][-1]["agent"] == "memo_agent"
    assert site.must("officer", "GET", "/demo/state")["spend"]["yours_today"] == pytest.approx(len(model.calls) * 0.014)

def ledger(**kw):
    clock = [datetime.datetime(2026, 12, 27, 23, 0, tzinfo=spend.IST)]
    return spend.Ledger(env={f"DEMO_{k}_USD": str(v) for k, v in kw.items()}, now=lambda: clock[0]), clock

ASK = {"model": "claude-opus-5-5", "max_tokens": 1000, "system": "s", "tools": [], "messages": [{"role": "user", "content": "x" * 400}]}

def test_a_call_that_could_pass_a_limit_is_not_made():
    model = Model()
    model.create = lambda **kw: model.calls.append(kw) or NS(model="claude-opus-5-5", content=[], usage=usage(output_tokens=1000))
    one = 0.02
    for kw, n in (({"DAILY": 0.05}, 2), ({"DAILY": 5, "GUEST_DAILY": 0.03}, 1), ({"DAILY": 5, "GUEST_DAILY": 5, "MONTHLY": 0.05}, 2), ({"DAILY": 0}, 0)):
        model.calls.clear()
        book, _ = ledger(**kw)
        with pytest.raises(spend.LimitReached):
            for _ in range(10):
                spend.Metered(model, book, "ann").create(**ASK)
        assert len(model.calls) == n and book.view("ann")["today"] == pytest.approx(n * one)

def test_a_new_day_and_a_new_month_start_at_midnight_in_india():
    book, clock = ledger(DAILY=1, GUEST_DAILY=1, MONTHLY=1.5)
    book.settle(book.set_aside("ann", 1), 1)
    with pytest.raises(spend.LimitReached):
        book.set_aside("ann", .1)
    clock[0] += datetime.timedelta(hours=1)
    book.settle(book.set_aside("ann", .5), .5)
    with pytest.raises(spend.LimitReached, match="month"):
        book.set_aside("ann", .1)
    clock[0] += datetime.timedelta(days=5)
    book.set_aside("ann", 1)

def test_calls_at_the_same_time_cannot_pass_the_limit_together():
    from concurrent.futures import ThreadPoolExecutor
    book, _ = ledger(DAILY=1, GUEST_DAILY=1)
    def one(_):
        try:
            return book.set_aside("ann", .3)
        except spend.LimitReached:
            return None
    with ThreadPoolExecutor(8) as pool:
        assert sum(x is not None for x in pool.map(one, range(20))) == 3

def test_what_was_spent_is_known_after_a_restart(tmp_path):
    a = spend.Ledger(str(tmp_path / "s"), {})
    a.settle(a.set_aside("ann", .4), .25)
    a.set_aside("bob", .4)                                                      # broken off: stays counted
    assert spend.Ledger(str(tmp_path / "s"), {}).view("ann")["today"] == pytest.approx(.65)

def test_an_error_of_the_api_is_tried_again_and_costs_nothing_but_a_timeout_counts():
    import anthropic, httpx2
    req = httpx2.Request("POST", "https://api.anthropic.com")
    def status(code):
        return anthropic.APIStatusError("x", response=httpx2.Response(code, request=req), body=None)
    def run(*errors):
        left, book, model = list(errors), ledger()[0], NS()
        def create(**kw):
            if left:
                raise left.pop(0)
            return NS(model="claude-opus-5-5", content=[], usage=usage(output_tokens=1000))
        model.messages = NS(create=create)
        try:
            spend.Metered(model, book, "ann", sleep=lambda s: None).create(**ASK)
            how = "answered"
        except Exception as e:
            how = type(e).__name__
        return how, round(book.view("ann")["today"], 4)
    assert run(status(529), status(429)) == ("answered", .02)
    assert run(status(500), status(500), status(500)) == ("APIStatusError", 0)
    assert run(status(400)) == ("APIStatusError", 0)
    how, spent = run(anthropic.APITimeoutError(req))
    assert how == "APITimeoutError" and spent == pytest.approx(spend.worst(ASK), abs=1e-4)

def test_at_the_limit_the_agent_stops_and_people_go_on(made):
    model = Model()
    site = Site(made, client=model, ledger=ledger(DAILY=0.01)[0])
    c = site.settle(site.must("officer", "GET", f"/cases/{S.HOME}"))
    assert model.calls == [] and c["runs"][-1]["stop"] == "model_unavailable" and c["runs"][-1]["cost_usd"] == 0
    assert site.on(c, "go-on", {"reason": "The budget of the day is used up", "without_agent": True})["status"] == "with_authority"

def test_no_agent_calls_the_api_behind_the_meter():
    """The front gives every service a metered client or none: nothing in hosted_demo sets the readers' own keys to work."""
    src = "".join(p.read_text(encoding="utf-8") for p in (D.WEB.parent).glob("*.py"))
    assert src.count("anthropic.Anthropic(") == 1 and "live_client" not in src
