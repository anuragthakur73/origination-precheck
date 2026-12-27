# A business loan from its sanction to the handover (ADR-043). The same promise as for a home loan: no handover opens while anything is open.
import copy, dataclasses, datetime, itertools

import pytest

from appraisal import business_rulebook as BR, closing as C, closing_business as CB, kfs as K
from eval import whole_loan as W
from precheck.rules import SnapshotRules

RULES, P = SnapshotRules(), CB.policy("0.2.0").params
DAY, GIVEN = datetime.date(2027, 8, 2), {"stamp_duty": {"amount": 1000, "basis": "upper_limit"}}
STOCK = (900_000, 300_000, 500_000)                      # stock, trade creditors, debtors: 80% of 6,00,000 and 75% of 5,00,000

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for k in ("KILL_SWITCH", "KILL_SWITCH_HANDOVER", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)

def sanctioned(tl=500_000, cc=400_000, amount=None, limit=None, **kw) -> dict:
    t = {"as_on": DAY.isoformat(), "policy_version": "0.2.0", "term_loan": tl, "cash_credit": cc, "spread": 4.5, "tenure_months": 60 if tl else None, "asset_cost": 700_000 if tl else None,
         "first_year": 130_000 if tl else None, "enterprise_size": "micro"} | kw
    d = {"decision": "sanction", "amount": tl + cc if amount is None else amount, "by": "rcb"} | ({} if limit is None else {"cash_credit": limit})
    return {"id": "AP-0001", "case": "CASE-1", "product": "business_loan", "status": "sanctioned", "terms": t, "recommendation": {"conditions": []}, "decision": d}

def closing(ap, upto="ready") -> dict:
    c = C.start(ap, "priya", RULES)
    if upto == "started":
        return c
    C.issue_kfs(c, copy.deepcopy(GIVEN), 6.0, "Hindi", "priya", RULES, DAY)
    C.accept_kfs(c, True, True, True, "priya", DAY); C.issue_letter(c, "priya", DAY); C.accept_letter(c, "priya", DAY)
    if upto == "ready":
        for x in C.outstanding(c):
            if x["key"] == "stock_statement":
                C.set_stock(c, datetime.date(2027, 7, 31), *STOCK, "priya", RULES, DAY)
            else:
                C.meet(c, x["id"], "seen: the original, 2 August", "priya", DAY)
    return c

BOTH, LOAN, LIMIT = (500_000, 400_000), (500_000, 0), (0, 400_000)

# ------------------------------------------------------------------ the gate
@pytest.mark.parametrize("parts,n", [(BOTH, 7), (LOAN, 6), (LIMIT, 5)])
def test_every_combination_of_open_conditions_keeps_it_shut(parts, n):
    ap = sanctioned(*parts)
    ready = closing(ap)
    ids = [x["id"] for x in ready["conditions"] if x["stage"] == C.BEFORE]
    assert len(ids) == n and C.blocks(ready, ap, RULES, "rca") == []
    for k in range(1, n + 1):
        for some in itertools.combinations(ids, k):
            c = copy.deepcopy(ready)
            for i in some:
                C.unmeet(c, i, "the paper was another firm's", "priya")
            with pytest.raises(C.Refused) as e:
                C.hand_over(c, ap, "rca", RULES)
            assert all(f"{i} is open" in str(e.value) for i in some) and c["handover"] is None
    C.hand_over(ready, ap, "rca", RULES)
    h = ready["handover"]
    assert ready["status"] == "handed_over" and h["amount"] == sum(parts) == sum(x["amount"] for x in h["parts"]) and h["rate_pa"] == 10.5

def _set(d, **kw): d.update(kw)
SPOILT = {
    "no statement": lambda c, a: c["kfs"].clear(), "statement not accepted": lambda c, a: _set(c["kfs"][-1], accepted=None), "stamp duty changed": lambda c, a: _set(c["kfs"][-1]["given"]["stamp_duty"], amount=5),
    "repo rate changed": lambda c, a: _set(c["kfs"][-1], benchmark=5.0), "no letter": lambda c, a: _set(c, letter=None), "letter not accepted": lambda c, a: _set(c["letter"], accepted=None),
    "hypothecation taken off": lambda c, a: _set(c, conditions=[x for x in c["conditions"] if x["key"] != "hypothecation"]), "stock condition taken off": lambda c, a: _set(c, conditions=[x for x in c["conditions"] if x["key"] != "stock_statement"]),
    "no stock statement": lambda c, a: _set(c, stock=None), "drawing power raised": lambda c, a: _set(c["stock"], drawing_power=9_000_000), "stock raised": lambda c, a: _set(c["stock"], stock=9_000_000),
    "a larger term loan": lambda c, a: _set(c["terms"], term_loan=600_000), "a larger limit": lambda c, a: _set(c["terms"], cash_credit=500_000), "a lower spread": lambda c, a: _set(c["terms"], spread=1.0),
    "a longer loan": lambda c, a: _set(c["terms"], tenure_months=80), "dearer machinery": lambda c, a: _set(c["terms"], asset_cost=9_000_000), "another policy": lambda c, a: _set(c["terms"], enterprise_size="small"),
    "the parts swapped in the decision": lambda c, a: _set(a["decision"], amount=700_000, cash_credit=200_000), "sanction taken back": lambda c, a: _set(a, status="awaiting_sanction", decision=None),
    "declined": lambda c, a: _set(a, status="declined"), "cancelled": lambda c, a: _set(c, status="cancelled")}

@pytest.mark.parametrize("how", SPOILT)
def test_a_record_changed_behind_the_steps_keeps_it_shut(how):
    ap = sanctioned()
    c = closing(ap)
    SPOILT[how](c, ap)
    with pytest.raises(C.Refused):
        C.hand_over(c, ap, "rca", RULES)
    assert c["handover"] is None

def test_two_people_are_needed_beside_the_officer():
    ap = sanctioned()
    for who, why in (("priya", "another person"), ("rcb", "does not release the money")):
        with pytest.raises(C.Refused, match=why):
            C.hand_over(closing(ap), ap, who, RULES)

@pytest.mark.parametrize("day,open_", [(datetime.date(2027, 8, 2), True), (datetime.date(2027, 10, 10), True), (datetime.date(2027, 10, 11), False)])
def test_an_old_stock_statement_shuts_it(day, open_):
    """The statement of 31 July is followed by that of 31 August, due on 10 September; from 11 October it is more than 30 days late (DB-BL-024)."""
    assert ("the stock statement is too old: ask for a new one" not in CB.blocks(closing(sanctioned()), day)) == open_

@pytest.mark.parametrize("day,open_", [(datetime.date(2027, 10, 31), True), (datetime.date(2027, 11, 1), False)])
def test_the_letter_lapses_after_90_days(day, open_):
    assert (CB.blocks(closing(sanctioned(*LOAN)), day) == []) == open_

# ------------------------------------------------------------------ what cannot be closed here
@pytest.mark.parametrize("kw,why", [({"tl": 1_700_000, "asset_cost": 3_000_000}, "more than Rs 20,00,000"), ({"enterprise_size": "medium"}, "not micro or small"), ({"enterprise_size": None}, "size nobody"),
                                    ({"tenure_months": 85}, "longer than 84"), ({"asset_cost": 666_666}, "more than 75%"), ({"tenure_months": None}, "not on record"), ({"first_year": None}, "not on record")])
def test_a_loan_outside_the_rules_is_closed_by_hand_and_the_authority_is_told_before(kw, why):
    ap = sanctioned(**kw)
    with pytest.raises(C.Refused, match=why):
        C.start(ap, "priya", RULES)
    assert any(why in x for x in CB.lines(ap["terms"]))

def test_the_edges_are_allowed():
    for kw in ({"tl": 1_600_000, "asset_cost": 3_000_000}, {"tenure_months": 84}, {"asset_cost": 666_667}, {"enterprise_size": "small"}):
        assert C.start(sanctioned(**kw), "priya", RULES)["status"] == "open"

def test_an_appraisal_without_terms_is_not_closed():
    with pytest.raises(C.Refused, match="by hand"):
        C.start(sanctioned() | {"terms": None}, "priya", RULES)

def test_instalments_above_what_the_dscr_counted_send_it_back():
    c = C.start(sanctioned(first_year=128_000), "priya", RULES)
    with pytest.raises(K.KfsError, match="new appraisal"):
        C.issue_kfs(c, GIVEN, 6.0, "Hindi", "priya", RULES, DAY)

# ------------------------------------------------------------------ the split of a smaller amount
@pytest.mark.parametrize("amount,limit,want", [(900_000, None, (500_000, 400_000)), (700_000, 200_000, (500_000, 200_000)), (500_000, 0, (500_000, 0)), (400_000, 400_000, (0, 400_000))])
def test_the_authority_says_how_a_smaller_amount_is_split(amount, limit, want):
    c = C.start(sanctioned(amount=amount, limit=limit), "priya", RULES)
    assert (c["terms"]["term_loan"], c["terms"]["cash_credit"]) == want and ("stock_statement" in {x["key"] for x in c["conditions"]}) == bool(want[1])

@pytest.mark.parametrize("amount,limit", [(700_000, None), (800_000, 100_000), (700_000, 500_000), (300_000, 400_000)])
def test_a_split_that_is_missing_or_above_what_was_asked_is_refused(amount, limit):
    with pytest.raises(C.Refused):
        C.start(sanctioned(amount=amount, limit=limit), "priya", RULES)

def test_the_service_asks_for_the_split_before_it_records_the_decision():
    with W.env():
        b = W.business_bank()
        aid = b.officer(W.business_case(b))["appraisal"]
        ap = b.must("authority", "GET", f"/appraisals/{aid}")
        assert ap["two_parts"] and "RBI's repo rate plus 4.50%" in str(ap["facts"])
        b.must("authority", "POST", f"/appraisals/{aid}/reveal")
        body = {"decision": "modify", "amount": 700_000, "reason_code": "AMOUNT_REDUCED", "text": "Half the limit for the first year"}
        assert b.ask("authority", "POST", f"/appraisals/{aid}/decision", body).status_code == 422
        assert b.ask("authority", "POST", f"/appraisals/{aid}/decision", body | {"cash_credit": 500_000}).status_code == 422
        assert b.must("authority", "POST", f"/appraisals/{aid}/decision", body | {"cash_credit": 200_000}) and b.store.appraisal_get(aid)["decision"]["cash_credit"] == 200_000
        b.close()

# ------------------------------------------------------------------ the figures and the texts
@pytest.mark.parametrize("score,want", [(None, 5.5), (699, 5.5), (700, 5.0), (749, 5.0), (750, 4.5)])
def test_the_spread_follows_the_owners_score(score, want):
    assert CB.spread(score, P) == want

@pytest.mark.parametrize("amount,want", [(100_000, 1_000), (500_000, 2_500), (1_500_001, 7_500), (20_000_000, 25_000)])
def test_the_fee_has_a_floor_and_a_ceiling(amount, want):
    assert CB._fee(amount, P("DB-BL-020"), "processing") == want

def test_the_figures_by_hand():
    """Rs 5,00,000 at 10.50% over 60 months. EMI by the formula 10,746.95, so 10,747. Taken out: fee 2,500 + GST 450, stamp duty 1,000, CERSAI 50 + GST 9."""
    k = CB.build(closing(sanctioned())["terms"], GIVEN, 6.0, P)
    tl, cc = k["term_loan"], k["cash_credit"]
    i = 10.5 / 1200
    assert tl["emi"] == 10_747 and 0 <= tl["emi"] - 500_000 * i / (1 - (1 + i) ** -60) < 1
    assert tl["net"] == (500_000 - 2_950 - 1_000 - 59) * 100 and tl["instalments"] == 60 and tl["schedule"][-1]["principal"] == tl["schedule"][-1]["opening"]
    r = tl["apr"] / 1200                                   # the APR is the rate at which the instalments are worth the net amount
    assert abs(sum(x["instalment"] / (1 + r) ** x["n"] for x in tl["schedule"]) - tl["net"]) < 20_000 and k["apr"] > 10.5
    assert [(c["amount"], c["gst"]) for c in cc["charges"]] == [(200_000, 36_000), (5_000, 900)] and "apr" not in cc

def test_stamp_duty_is_charged_once():
    both, limit = (CB.build(closing(sanctioned(*x))["terms"], GIVEN, 6.0, P) for x in (BOTH, LIMIT))
    has = lambda f: any(c["key"] == "stamp_duty" for c in f["charges"])
    assert has(both["term_loan"]) and not has(both["cash_credit"]) and has(limit["cash_credit"])

@pytest.mark.parametrize("given,repo", [({}, 6.0), (GIVEN | {"legal": {"amount": 1, "basis": "actual"}}, 6.0), ({"stamp_duty": {"amount": -1, "basis": "actual"}}, 6.0), ({"stamp_duty": {"amount": 1, "basis": "guess"}}, 6.0), (GIVEN, 0), (GIVEN, 60)])
def test_a_statement_needs_its_inputs(given, repo):
    with pytest.raises(K.KfsError):
        CB.build(closing(sanctioned())["terms"], given, repo, P)

@pytest.mark.parametrize("parts", [BOTH, LOAN, LIMIT])
def test_the_texts_say_what_this_loan_is(parts):
    c = closing(sanctioned(*parts))
    kfs, letter = C.kfs_text(c, RULES), C.letter_text(c, RULES)
    for t in (kfs, letter):
        assert "home loan" not in t.lower() and "property insurance" not in t and "None" not in t and "Refundable deposit" not in t
        assert "draft" not in t
    assert ("ANNUAL PERCENTAGE RATE" in kfs) == bool(parts[0]) and ("TERMS OF YOUR CASH CREDIT LIMIT" in kfs) == bool(parts[1])
    assert "No charge, at any time and from any source of money" in kfs and "no charge for prepaying" in letter and all(x["text"] in letter for x in c["conditions"])
    if parts[0]:
        assert "business term loan" in kfs and "the last date does not" in kfs and "the last date does not" in letter and "at the same EMI" not in kfs and kfs.count("in one payment to the supplier") == 2

def test_under_a_draft_policy_every_text_says_so(monkeypatch):
    real = CB.policy
    monkeypatch.setattr(CB, "policy", lambda v=None: dataclasses.replace(real(v), status="draft"))
    ap = sanctioned()
    c = closing(ap)
    assert "are a draft" in C.kfs_text(c, RULES) and "are a draft" in C.letter_text(c, RULES) and "DRAFT policy" in CB.lines(ap["terms"])[0]

def test_the_drawing_power_is_the_rulebooks():
    s = {"stock": 900_000, "trade_creditors": 300_000, "debtors_within_90_days": 500_000}
    assert CB.drawing_power(s, P) == 855_000 and CB.drawing_power(s | {"trade_creditors": 2_000_000, "debtors_within_90_days": 0}, P) == 0

def test_the_borrower_may_use_the_lower_of_limit_and_drawing_power():
    ap = sanctioned(*LIMIT)
    c = closing(ap)
    C.set_stock(c, DAY, 400_000, 100_000, 0, "priya", RULES, DAY)
    C.hand_over(c, ap, "rca", RULES)
    assert c["handover"]["parts"] == [{"what": "cash_credit_limit", "amount": 400_000, "to": "opened in the borrower's account", "rate_pa": 10.5, "may_use_now": 240_000}] and c["handover"]["emi"] is None

def test_nil_drawing_power_shuts_it():
    ap = sanctioned()
    c = closing(ap)
    C.set_stock(c, DAY, 100_000, 300_000, 0, "priya", RULES, DAY)
    assert "the drawing power is nil: there is nothing the borrower could use" in C.blocks(c, ap, RULES)

# ------------------------------------------------------------------ the steps
def test_the_stock_condition_takes_figures_and_not_words():
    c = closing(sanctioned(), "letter")
    i = next(x["id"] for x in c["conditions"] if x["key"] == "stock_statement")
    with pytest.raises(C.Refused, match="figures"):
        C.meet(c, i, "seen the statement", "priya", DAY)
    with pytest.raises(C.ClosingError):
        C.set_stock(c, DAY + datetime.timedelta(days=1), *STOCK, "priya", RULES, DAY)
    with pytest.raises(C.Refused, match="no cash credit"):
        C.set_stock(closing(sanctioned(*LOAN), "letter"), DAY, *STOCK, "priya", RULES, DAY)
    with pytest.raises(C.Refused, match="letter first"):
        C.set_stock(closing(sanctioned(), "started"), DAY, *STOCK, "priya", RULES, DAY)

def test_the_payout_date_and_what_is_owed_after_it():
    ap = sanctioned()
    c = closing(ap)
    assert C.pay_by(c, RULES) == "2027-08-05"
    C.hand_over(c, ap, "rca", RULES, on=DAY)
    assert [(x["due"], x["overdue"]) for x in C.after_handover(c, RULES, datetime.date(2027, 9, 2))] == [("2027-09-01", True)] * 2
    for x in C.outstanding(c, C.AFTER):
        C.meet(c, x["id"], "seen: registration and visit note", "priya", DAY)
    assert C.after_handover(c, RULES) == []

def test_the_version_with_the_closing_rules_appraises_a_loan_as_the_first_one_did():
    a, b = BR.policy("0.1.0"), CB.policy()
    assert BR.policy().version == b.version == "0.2.0" and a.status == b.status == "approved"
    own = {"id", "link", "policy_version", "policy_status", "effective_from", "effective_to"}
    same = lambda r: {k: v for k, v in r.items() if k not in own}
    assert len(a.rules) == 17 and all(same(b.rules[r]) == same(a.rules[r]) for r in a.rules)      # the closing's version changes nothing the loan was appraised by
