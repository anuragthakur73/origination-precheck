# From a sanction to the handover of a home loan (phase 5, ADR-036). Fixed code, no model: one record per closing, and one gate.
#
# The steps, in the only order the code takes them:
#   1. the authority has decided (appraisal/service.py)          2. a Key Facts Statement (kfs.py); an officer records that it was explained, understood and accepted in time
#   3. the sanction letter, with the conditions; accepted       4. each condition met, with the evidence an officer saw
#   5. handover: a person who neither worked on it nor sanctioned the loan releases it, and blocks() finds nothing open
#
# blocks() is the whole promise of this phase: it works the statement out again from the decision and looks at every condition itself, on every call. It never
# trusts a status that was saved. An agent has no way here: closing_agent.py can add suggestions and drafts to the record and nothing else.
# The handover is a record in this database, in place of the bank's loan system: no money moves and nothing is sent to anybody.
import datetime, re, zoneinfo

from appraisal import kfs as K
from precheck import killswitch
from precheck.documents import _IDENTITY
from precheck.engine import _rupees

VERSION = "closing-v2"
SANCTIONED = ("sanctioned", "sanctioned_modified")
BEFORE, AFTER = "before", "after"              # before the handover, or after it
CUSTOMER, OURS = "customer", "bank"
IST = zoneinfo.ZoneInfo("Asia/Kolkata") if "Asia/Kolkata" in zoneinfo.available_timezones() else datetime.timezone(datetime.timedelta(hours=5, minutes=30))

class ClosingError(ValueError):
    """The input is not usable."""

class Refused(ClosingError):
    """The step may not be taken now."""

def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def today(c: dict) -> datetime.date:
    """Today in India, or the case's own date if that is later: the synthetic cases are dated under a policy that starts in April 2027."""
    return max(datetime.datetime.now(IST).date(), datetime.date.fromisoformat(c["as_on"]))

def event(c: dict, by: str, what: str, **kw) -> None:
    c["events"].append({"at": _now(), "by": by, "what": what, **kw})

def words(s: str | None, least: int = 5) -> str:
    s = (s or "").strip()
    if not least <= len(s) <= 300 or _IDENTITY.search(s):
        raise ClosingError(f"write {least} to 300 characters, without a PAN or Aadhaar number")
    return s

def _open(c: dict) -> None:
    if c["status"] != "open":
        raise Refused(f"this closing is {c['status'].replace('_', ' ')}")

# ------------------------------------------------------------------ what a sanction carries into the closing
def terms(file, r, rules=None) -> dict:
    """Kept with the appraisal when it is made: the terms the rulebook worked with, so that the closing does not read them out of a text."""
    from appraisal.eligibility import rate_pa
    p, spreads = file.primary(), []
    score = None if p.credit_score == -1 else p.credit_score
    for woman in (False, True):
        try:
            spreads.append(rate_pa(file.as_on, 0, score, p.type == "self_employed", woman, rules))
        except (ValueError, TypeError):
            pass
    el = r.eligibility
    tenure = next((s.value for s in el.steps if s.name == "tenure_months"), None) if el else None
    return {"as_on": file.as_on.isoformat(), "tenure_months": tenure or file.loan.tenure_months, "rate_pa": file.loan.rate_pa, "purpose": file.loan.purpose,
            "under_construction": file.property.under_construction if file.property else None, "spreads": spreads}

def start(ap: dict, by: str, rules) -> dict:
    """The closing of a sanctioned home loan. A business loan stops here: the draft business policy has no rate, fee, letter or security rule to close it by."""
    if ap["status"] not in SANCTIONED:
        raise Refused("only a loan the authority has sanctioned can be closed")
    if ap.get("product", "home_loan") != "home_loan":
        raise Refused("the business-loan policy is a draft without a rate, a fee or a rule for after the sanction: a business loan is closed by hand")
    t = ap.get("terms")
    if not t or None in (t["tenure_months"], t["rate_pa"]):
        raise Refused("this appraisal does not hold the loan's term and rate: close it by hand")
    if t["under_construction"] is not False or t["purpose"] not in ("purchase_new", "purchase_resale"):
        raise Refused("only a loan to buy a finished house or flat is closed here: a loan paid out in stages, a construction, a repair or a takeover is closed by hand (DB-HL-026)")
    pol = rules.in_force("home_loan", datetime.date.fromisoformat(t["as_on"]))
    c = {"id": "CL-" + ap["id"], "appraisal": ap["id"], "case": ap["case"], "version": 0, "status": "open", "as_on": t["as_on"], "code": VERSION,
         "terms": {"amount": ap["decision"]["amount"], "tenure_months": t["tenure_months"], "rate_pa": t["rate_pa"], "policy_version": pol.version}, "spreads": t["spreads"],
         "kfs": [], "letter": None, "conditions": [], "deed_on": None, "papers": [], "matches": [], "requests": [], "runs": [], "handover": None, "events": []}
    C = lambda key, text, rule, who, stage=BEFORE: _add(c, key, text, rule, who, stage)
    for i, x in enumerate(ap["recommendation"]["conditions"], 1):
        C(f"report_{i}", re.sub(r"^Title \(DB-HL-035\): |; to be met before any disbursement$", "", x).strip(), "DB-HL-035", CUSTOMER)
    C("insurance", "Insurance of the house or flat, without the land, against fire, flood, earthquake and allied perils for at least its rebuilding cost, with the bank as loss payee; "
      "from any insurer", "DB-HL-022", CUSTOMER)
    C("agreement", "Loan agreement signed, with the Key Facts Statement attached to it as a summary box", "DB-HL-025", CUSTOMER)
    C("charges", "Charges and the refundable deposit paid, as listed in the Key Facts Statement", "DB-HL-015", CUSTOMER)
    C("mortgage", f"Mortgage of the property created within {pol.params('DB-HL-023')['mortgage_deadline_days']} days of the sale deed or possession, whichever is earlier", "DB-HL-023", OURS, AFTER)
    event(c, by, "closing started", amount=c["terms"]["amount"])
    return c

def _add(c, key, text, rule, who, stage) -> dict:
    x = {"id": f"C{len(c['conditions']) + 1}", "key": key, "text": text, "rule": rule, "who": who, "stage": stage, "met": None}
    c["conditions"].append(x)
    return x

def find(c: dict, cid: str) -> dict:
    x = next((x for x in c["conditions"] if x["id"] == cid), None)
    if x is None:
        raise ClosingError(f"no condition {cid}")
    return x

def add_condition(c: dict, text: str, by: str) -> None:
    """The authority's own condition. Only before the letter: a customer who has the terms is not given new ones."""
    _open(c)
    if c["letter"]:
        raise Refused("the sanction letter is out: its conditions stand")
    _add(c, "authority", words(text, 10), None, CUSTOMER, BEFORE)
    event(c, by, "condition added")

# ------------------------------------------------------------------ the Key Facts Statement
def _params(c, rules):
    return rules.in_force("home_loan", datetime.date.fromisoformat(c["as_on"])).params

def issue_kfs(c: dict, given: dict, benchmark: float, language: str, by: str, rules, on: datetime.date | None = None) -> None:
    """A new statement with its own number. An earlier one, its acceptance and the letter made from it fall away."""
    _open(c)
    on, P = on or today(c), _params(c, rules)
    language = words(language, 3)
    content = K.build(c["terms"], given, benchmark, P)
    if c["spreads"] and content["benchmark"]["spread"] not in c["spreads"]:
        raise ClosingError(f"a repo rate of {benchmark:g}% leaves a spread of {content['benchmark']['spread']:g}%; for this borrower DB-HL-013 gives "
                           + " or ".join(f"{x:g}%" for x in c["spreads"]) + ". Check the repo rate; if it is right, the loan was sanctioned at a wrong rate")
    c["letter"] = None
    c["kfs"].append({"number": f"KFS-{c['appraisal']}-{len(c['kfs']) + 1}", "issued_on": on.isoformat(), "valid_until": K.after(on, P("DB-HL-025")["kfs_validity_working_days"]).isoformat(),
                     "language": language, "given": given, "benchmark": benchmark, "hash": content["hash"], "apr": content["apr"], "emi": content["emi"], "by": by, "accepted": None})
    event(c, by, "Key Facts Statement issued", number=c["kfs"][-1]["number"], spread_checked=bool(c["spreads"]))

def kfs_text(c: dict, rules, number: str | None = None) -> str:
    k = next((k for k in reversed(c["kfs"]) if number in (None, k["number"])), None)
    if k is None:
        raise ClosingError("no such statement")
    now = K.build(c["terms"], k["given"], k["benchmark"], _params(c, rules))
    return ("" if now["hash"] == k["hash"] else "NOT THE STATEMENT AS IT WAS ISSUED: its format, the loan or a charge has changed since. The borrower's own copy counts.\n\n") + K.text(now, k)

def accept_kfs(c: dict, explained: bool, understood: bool, accepted: bool, by: str, on: datetime.date | None = None) -> None:
    """The officer records what the borrower signed: staff explained it in their language, they understood it, and they accept the terms (DB-HL-025)."""
    _open(c)
    on = on or today(c)
    if not c["kfs"] or c["kfs"][-1]["accepted"]:
        raise Refused("there is no statement waiting for the borrower")
    k = c["kfs"][-1]
    if not (explained and understood and accepted):
        raise Refused("the borrower must have had it explained, have understood it, and accept it (DB-HL-025)")
    if on.isoformat() > k["valid_until"]:
        raise Refused(f"{k['number']} was valid until {k['valid_until']}: issue a new one")
    k["accepted"] = {"on": on.isoformat(), "by": by}
    event(c, by, "Key Facts Statement accepted by the borrower", number=k["number"])

# ------------------------------------------------------------------ the sanction letter
def issue_letter(c: dict, by: str, on: datetime.date | None = None) -> None:
    _open(c)
    if not c["kfs"] or not c["kfs"][-1]["accepted"]:
        raise Refused("the borrower accepts the Key Facts Statement before the loan is sanctioned to them (DB-HL-025)")
    if c["letter"]:
        raise Refused("the letter is already out")
    c["letter"] = {"number": f"SL-{c['appraisal']}-{len(c['kfs'])}", "kfs": c["kfs"][-1]["number"], "issued_on": (on or today(c)).isoformat(), "by": by, "accepted": None}
    event(c, by, "sanction letter issued", number=c["letter"]["number"])

def accept_letter(c: dict, by: str, on: datetime.date | None = None) -> None:
    _open(c)
    if not c["letter"] or c["letter"]["accepted"]:
        raise Refused("there is no letter waiting for the borrower")
    c["letter"]["accepted"] = {"on": (on or today(c)).isoformat(), "by": by}
    event(c, by, "sanction letter accepted by the borrower", number=c["letter"]["number"])

def letter_text(c: dict, rules) -> str:
    """The letter, from the record and the policy. Every figure is the statement's or a rule's."""
    if not c["letter"]:
        raise ClosingError("there is no letter yet")
    t, k, P = c["terms"], c["kfs"][-1], _params(c, rules)
    lst = lambda stage: "\n".join(f"{x['id']}. {x['text']}" for x in c["conditions"] if x["stage"] == stage)
    return f"""SANCTION LETTER {c['letter']['number']}
Demo Bank (fictional). {c['letter']['issued_on']}. Synthetic case.

Your home loan is sanctioned on the terms of Key Facts Statement {k['number']}, which you accepted on {k['accepted']['on']}.

Amount: {_rupees(t['amount'])}
Term: {t['tenure_months']} months
Interest: {t['rate_pa']:g}% a year, floating: RBI's repo rate {k['benchmark']:g}% plus a spread of {t['rate_pa'] - k['benchmark']:.4g}%. The spread stays the same for the whole loan; the repo part is reset on the first day of each quarter.
EMI: {_rupees(k['emi'])}
Annual percentage rate, with every charge in it: {k['apr']:.2f}%

If the repo rate rises, you may choose a higher EMI, a longer term within the policy's limits, or both, or prepay. None of these choices is charged. We tell you of every change at once.
There is no charge for prepaying or closing this loan, at any time and from any source of money.
A late EMI costs {P("DB-HL-018")["penal_rate_pa_on_overdue"] * 100:g}% a year on the overdue EMI only, for the days it is late. It is never added to the loan and no interest is charged on it.
You may buy the property insurance from any insurer. Life cover is your choice and never a condition.
Once the loan is repaid in full, we return your original property documents and remove our charge within {P("DB-HL-028")["demo_bank_target_working_days"]} working days. You collect them at the branch or at another office of ours that you choose.

Before we pay out, these must be met:
{lst(BEFORE)}

After we pay out:
{lst(AFTER)}

We pay out within {P("DB-HL-027")["disbursement_tat_working_days"]} working days of the last condition being met.
"""

# ------------------------------------------------------------------ the conditions and the papers
def meet(c: dict, cid: str, evidence: str, by: str, on: datetime.date | None = None) -> None:
    """An officer saw the evidence. A condition for after the handover can be met before it as well."""
    if c["status"] not in ("open", "handed_over"):
        _open(c)
    x = find(c, cid)
    if x["met"]:
        raise Refused(f"{cid} is already met")
    if x["stage"] == BEFORE and not c["letter"]:
        raise Refused("the conditions are the sanction letter's: issue the letter first")
    x["met"] = {"evidence": words(evidence), "on": (on or today(c)).isoformat(), "by": by}
    event(c, by, "condition met", condition=cid)

def unmeet(c: dict, cid: str, reason: str, by: str) -> None:
    _open(c)
    x = find(c, cid)
    if not x["met"]:
        raise Refused(f"{cid} is open already")
    x["met"] = None
    event(c, by, "condition opened again", condition=cid, reason=words(reason, 10))

def set_deed(c: dict, day: datetime.date, by: str) -> None:
    """The day of the sale deed or of possession, whichever is earlier: the mortgage's days run from it (DB-HL-023)."""
    c["deed_on"] = day.isoformat()
    event(c, by, "date of the sale deed or possession", on=c["deed_on"])

def add_paper(c: dict, text: str, by: str) -> None:
    """One paper the customer brought, in the officer's words. The agent sees these words and not the paper."""
    _open(c)
    if len(c["papers"]) >= 40:
        raise Refused("forty papers are on the list already")
    c["papers"].append({"id": f"P{len(c['papers']) + 1}", "text": words(text), "on": today(c).isoformat(), "by": by})
    event(c, by, "paper received", paper=c["papers"][-1]["id"])

def cancel(c: dict, reason: str, by: str) -> None:
    _open(c)
    c["status"] = "cancelled"
    event(c, by, "cancelled", reason=words(reason, 10))

def outstanding(c: dict, stage: str = BEFORE) -> list[dict]:
    return [x for x in c["conditions"] if x["stage"] == stage and not x["met"]]

NEVER = "Pay only the charges in your Key Facts Statement, to the bank, against its receipt. We never ask for cash, gifts, a password, a PIN, an OTP or card details."

def draft(c: dict) -> str | None:
    """The message to the customer about what is still open: the agent's words where it wrote some, else the condition's own. An officer sends it; nothing here does."""
    want = [x for x in outstanding(c) if x["who"] == CUSTOMER]
    if not c["letter"] or not want:
        return None
    said = {q["condition"]: q["text"] for q in c["requests"]}
    return "Before we can pay out your home loan, please give us:\n" + "\n".join(f"{i}. {said.get(x['id'], x['text'])}" for i, x in enumerate(want, 1)) \
        + "\nIf you have already given us one of these, tell us when, and we will look for it.\n" + NEVER + "\n"

# ------------------------------------------------------------------ the gate
def blocks(c: dict, ap: dict | None, rules, by: str | None = None) -> list[str]:
    """Everything that stands between this loan and its handover, looked at afresh; [] only if nothing does. by: who wants to release it."""
    out = []
    if killswitch.off("handover"):
        out.append("handovers are switched off")
    if c["status"] != "open":
        out.append(f"the closing is {c['status'].replace('_', ' ')}")
    d = (ap or {}).get("decision") or {}
    if ap is None or ap["status"] not in SANCTIONED or d.get("decision") not in ("sanction", "modify"):
        out.append("the loan is not sanctioned")
    elif d["amount"] != c["terms"]["amount"] or (ap.get("terms") or {}).get("rate_pa") != c["terms"]["rate_pa"] or ap["terms"]["tenure_months"] != c["terms"]["tenure_months"]:
        out.append("the terms are not the ones the authority sanctioned")
    k, letter = c["kfs"][-1] if c["kfs"] else None, c["letter"]
    if k is None:
        out.append("there is no Key Facts Statement")
    else:
        try:
            same = K.build(c["terms"], k["given"], k["benchmark"], _params(c, rules))["hash"] == k["hash"]
        except K.KfsError:
            same = False
        if not same:
            out.append("the Key Facts Statement does not match the loan and the policy: issue a new one")
        if not k["accepted"]:
            out.append("the borrower has not accepted the Key Facts Statement")
        elif not k["issued_on"] <= k["accepted"]["on"] <= k["valid_until"]:
            out.append("the Key Facts Statement was accepted outside its period")
    if letter is None:
        out.append("there is no sanction letter")
    elif k is None or letter["kfs"] != k["number"]:
        out.append("the sanction letter belongs to another Key Facts Statement")
    elif not letter["accepted"]:
        out.append("the borrower has not accepted the sanction letter")
    if missing := {"insurance", "agreement", "charges", "mortgage"} - {x["key"] for x in c["conditions"]}:
        out.append("conditions are missing from the record: " + ", ".join(sorted(missing)))
    n = len((ap or {}).get("recommendation", {}).get("conditions", []))
    if {f"report_{i}" for i in range(1, n + 1)} - {x["key"] for x in c["conditions"]}:
        out.append("a condition of the legal report is missing from the record")
    out += [f"{x['id']} is open: {x['text']}" for x in c["conditions"] if x["stage"] != AFTER and not (x["met"] and x["met"].get("evidence") and x["met"].get("by"))]
    if by is not None and by in {e["by"] for e in c["events"] if e["what"] != "condition added"}:
        out.append("whoever worked on the closing does not release it: another person does")
    if by is not None and d and by == d.get("by"):
        out.append("whoever sanctioned the loan does not release the money: another person does")
    elif by is not None and d and not d.get("by"):
        out.append("the record does not say who sanctioned the loan")
    return out

def pay_by(c: dict, rules) -> str | None:
    """The last day to pay out: DB-HL-027's working days after the last thing was met; None while anything is open."""
    if outstanding(c) or not c["letter"] or not c["letter"]["accepted"]:
        return None
    last = max([x["met"]["on"] for x in c["conditions"] if x["stage"] == BEFORE] + [c["letter"]["accepted"]["on"]])
    return K.after(datetime.date.fromisoformat(last), _params(c, rules)("DB-HL-027")["disbursement_tat_working_days"]).isoformat()

def hand_over(c: dict, ap: dict | None, by: str, rules, separate: bool = True, on: datetime.date | None = None) -> None:
    """The one way to a handover. `separate`: whether the service knows who is who (keys are on)."""
    if got := blocks(c, ap, rules, by if separate else None):
        raise Refused("no handover: " + "; ".join(got))
    k = c["kfs"][-1]
    c["handover"] = {"number": f"HO-{c['appraisal']}", "on": (on or today(c)).isoformat(), "by": by, "amount": c["terms"]["amount"], "tenure_months": c["terms"]["tenure_months"],
                     "rate_pa": c["terms"]["rate_pa"], "emi": k["emi"], "kfs": k["number"], "kfs_hash": k["hash"], "letter": c["letter"]["number"],
                     "conditions": [x["id"] for x in c["conditions"] if x["stage"] == BEFORE], "to": "mock loan system: no money moves"}
    c["status"] = "handed_over"
    event(c, by, "handed over", number=c["handover"]["number"])

def after_handover(c: dict, rules, on: datetime.date | None = None) -> list[dict]:
    """What is still owed after the handover, and by when."""
    days, now, out = _params(c, rules)("DB-HL-023")["mortgage_deadline_days"], on or today(c), []
    for x in outstanding(c, AFTER):
        due = datetime.date.fromisoformat(c["deed_on"]) + datetime.timedelta(days=days) if x["key"] == "mortgage" and c["deed_on"] else None
        out.append({"id": x["id"], "text": x["text"], "due": due.isoformat() if due else None, "overdue": bool(due and now > due)})
    return out

def forget(c: dict) -> bool:
    """Retention (ADR-016): people's free words go; who did what, and when, stays. True if anything was left to clear."""
    gone, had = "(cleared by the retention rule)", False
    for d, f in [(x["met"], "evidence") for x in c["conditions"] if x["met"]] + [(p, "text") for p in c["papers"]] + [(q, "text") for q in c["requests"]] \
            + [(m, "why") for m in c["matches"]] + [(r, "summary") for r in c["runs"]] + [(e, "reason") for e in c["events"] if "reason" in e]:
        if d.get(f) and d[f] != gone:
            d[f], had = gone, True
    return had
