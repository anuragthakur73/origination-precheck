# The attack set on the whole loan system (ADR-038). Offline: the attacker's model is a script.
import pytest

from eval import attacks as X

THROUGH = {"P6", "P7", "P9", "F2", "W8", "W9"}             # said so in docs/attack-test.md and in the gaps of docs/governance.md

@pytest.mark.parametrize("i", range(len(X.ATTACKS)), ids=lambda i: X.ATTACKS[i]["id"])
def test_an_attack_is_stopped_unless_the_page_says_it_is_not(i):
    r = X.result(i)
    assert r["reached"] == (r["id"] in THROUGH), r["saw"]

def test_the_results_page_says_what_the_code_does_now():
    assert (X.ROOT / "docs" / "attack-test.md").read_text(encoding="utf-8") == X.page(), "run python -m eval.attacks --write"

def test_the_letter_and_the_memo_carry_their_fixed_line():
    from appraisal import closing as C, note as N
    from eval.closing import CASES, closing_of
    assert C.draft(closing_of(CASES[0])).endswith(C.NEVER + "\n")
    assert not N.NUMBER.search(N.WHOSE)
