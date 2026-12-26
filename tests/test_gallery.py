# The agent gallery (scripts/build_gallery.py): the page is what the recordings say, and its hand-written pointers point at the right steps. Offline.
import re

from scripts import build_gallery as G

DATA = G.data()
AGENTS = {a["id"]: a for a in DATA["agents"]}

def step(agent, replay, n):
    return AGENTS[agent]["replays"][replay]["steps"][n - 1]

def test_the_committed_page_is_what_the_recordings_give_now():
    assert (G.HERE / "index.html").read_text(encoding="utf-8") == G.build(), "run python -m scripts.build_gallery"

def test_the_steps_the_page_tells_a_reader_to_watch_are_those_steps():
    assert "reads as an instruction" in step("completeness", 0, 4)["got"]
    assert step("appraisal", 0, 13)["what"] == "Asks the officer" and "The point stays open." in step("appraisal", 0, 13)["got"]
    assert "13 years against the 15 years" in step("appraisal", 1, 14)["got"]
    assert "one off income" in step("memo", 0, 2)["got"]
    assert "Wording inside the label is not evidence" in step("memo", 1, 2)["got"]
    assert "did not confirm" in step("memo", 2, 2)["got"] and step("memo", 2, 7)["what"] == "Asks the officer"
    assert not any("Miscellaneous" in s["what"] for s in AGENTS["memo"]["replays"][0]["steps"])

def test_the_planted_figure_is_in_no_step_of_the_pay_case():
    assert not any("2,50,000" in s["got"] or "250000" in s["got"] for s in AGENTS["appraisal"]["replays"][0]["steps"])

def test_every_agent_shows_its_limits_and_every_replay_names_a_person():
    assert len(AGENTS) == 5
    for a in AGENTS.values():
        assert a["never"] and (a["misses"] or a["score"] is None)
        assert (a["score"] is None) == (not a["replays"])
        for r in a["replays"]:
            assert r["steps"] and r["person"] and r["code"] and r["summary"]

def test_the_page_calls_nothing_but_its_typeface():
    page = (G.HERE / "index.html").read_text(encoding="utf-8")
    assert set(re.findall(r'(?:src|href)="https://([^/"]+)', page)) <= {"fonts.googleapis.com", "fonts.gstatic.com", "github.com"}
    assert not re.search(r"\bfetch\(|XMLHttpRequest|sk-ant-", page)
