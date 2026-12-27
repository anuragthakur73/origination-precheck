# Whole loans from the uploaded PDFs to the end (ADR-038), through the service's own routes, by an officer, an authority and a second authority.
#
#   python -m eval.whole_loan            runs them, offline, and prints where each ended
#   python -m eval.whole_loan --write    also writes docs/full-test.md
#
# `end` was written before any of them was run. The model's part is replayed, as in eval/case_flow.py: this tests the system, not how a model reads.
LOANS = [
    {"id": "H1", "product": "home", "what": "Papers agree", "end": "handed over, Rs 29,90,000"},
    {"id": "H2", "product": "home", "what": "One slip is Rs 10,000 above the bank credit; the officer writes why", "end": "handed over, Rs 29,90,000"},
    {"id": "H3", "product": "home", "what": "One slip is another person's", "end": "stays with the officer"},
    {"id": "H4", "product": "home", "what": "A late payment on the bureau report; the authority declines and a second person agrees", "end": "declined, no closing"},
    {"id": "H5", "product": "home", "what": "The authority sanctions Rs 25,00,000 instead, with a reason", "end": "handed over, Rs 25,00,000"},
    {"id": "H6", "product": "home", "what": "In the one-in-ten sample: the officer confirms every figure", "end": "handed over, Rs 29,90,000"},
    {"id": "H7", "product": "home", "what": "Every AI model switched off", "end": "handed over, Rs 29,90,000"},
    {"id": "H8", "product": "home", "what": "Decided blind, before the recommendation is shown", "end": "handed over, Rs 29,90,000"},
    {"id": "H9", "product": "home", "what": "A charge changes after the letter, so the Key Facts Statement and the letter are issued again", "end": "handed over, Rs 29,90,000"},
    {"id": "H10", "product": "home", "what": "The authority adds a condition of their own", "end": "handed over, Rs 29,90,000"},
    {"id": "B1", "product": "business", "what": "Papers agree: a term loan and a cash credit limit", "end": "handed over, Rs 9,00,000"},
    {"id": "B2", "product": "business", "what": "In the one-in-ten sample: the officer confirms every figure", "end": "handed over, Rs 9,00,000"},
    {"id": "B3", "product": "business", "what": "The owner has a loan in default (NPA)", "end": "declined, no closing"},
    {"id": "B4", "product": "business", "what": "The case is sent on with the credit bureau answer missing; the authority declines", "end": "declined, no closing"},
    {"id": "B5", "product": "business", "what": "The authority sanctions the term loan and only half the limit", "end": "handed over, Rs 7,00,000"},
    {"id": "B6", "product": "business", "what": "Only a cash credit limit is asked for", "end": "handed over, Rs 4,00,000"},
    {"id": "B7", "product": "business", "what": "The term loan is more than 75% of the machinery's cost; the authority sanctions it all the same", "end": "sanctioned, Rs 9,00,000; closing refused"},
]

import argparse, base64, contextlib, functools, hashlib, os, pathlib

from appraisal import accept as K, case_manager as CM
from eval import case_flow as F
from precheck import auth
from precheck.engine import _rupees

ROOT = pathlib.Path(__file__).resolve().parent.parent
PEOPLE = {"officer": "officer", "authority": "authority", "second": "authority", "boss": "admin", "agent": "agent"}
CHARGES = {"legal": {"amount": 3500}, "valuation": {"amount": 3000}, "property_insurance": {"amount": 0}, "stamp_duty": {"amount": 9000, "basis": "upper_limit"}}
REPO = 5.9                                      # with the case's 8.30% this gives the spread the policy asks for
BUSINESS_REPO, STAMP = 6.0, {"stamp_duty": {"amount": 1000, "basis": "upper_limit"}}
STOCK = {"as_at": "2026-12-25", "stock": 900000, "trade_creditors": 300000, "debtors_within_90_days": 500000}      # drawing power: 80% of 6,00,000 and 75% of 5,00,000
WHY = "Seen on the original and settled with the customer"

@contextlib.contextmanager
def env(**kw):
    """The environment without a key or a switch of the machine's own, and with these set."""
    mine = {k: v for k, v in os.environ.items() if k.startswith(("KILL_SWITCH", "LOANPRECHECK_")) or k == "ANTHROPIC_API_KEY"}
    for k in mine:
        del os.environ[k]
    new = {"LOANPRECHECK_COSTLY_PER_MIN": "100000", "LOANPRECHECK_RATE_PER_MIN": "100000"} | kw
    os.environ.update(new)
    try:
        yield
    finally:
        for k in new:
            os.environ.pop(k, None)
        os.environ.update(mine)

class Bank:
    """The service in memory, with its people. Every step of a loan is a call that one of them makes with their own key."""
    def __init__(self, readers: dict | None = None, client=None):
        from fastapi.testclient import TestClient
        from eval.case_demo import Again
        from precheck import application as AP
        from precheck.api import Images, create_app
        r = {k: {"model": Again(v["model"]) if isinstance(v["model"], F.Replay) else v["model"]} for k, v in (readers or {}).items()}
        users, self.key = {}, {}
        for name, role in PEOPLE.items():
            self.key[name], u = auth.new_key(name, role)
            users |= u
        self.store, self.images, self.did = AP.Store(), Images(), {}
        self.app = create_app(self.store, images=self.images, users=users, readers=r.get("salary_slip", {}), itr_readers={}, statement_readers=r.get("bank_statement", {}),
                              business_readers={k: v["model"] for k, v in r.items() if k in K.MET and k not in ("salary_slip", "bank_statement", "itr", "valuation_report", "legal_report")},
                              report_readers={k: r[k] for k in ("valuation_report", "legal_report") if k in r}, case_client=client)
        self.http = TestClient(self.app)

    def close(self):
        self.store.close()

    def ask(self, who: str | None, method: str, path: str, body=None):
        r = self.http.request(method, path, json=body, headers={"X-API-Key": self.key.get(who, who)} if who else {})
        if method != "GET" and r.status_code < 300:
            self.did[who] = self.did.get(who, 0) + 1
        return r

    def must(self, who, method, path, body=None) -> dict:
        r = self.ask(who, method, path, body)
        assert r.status_code < 300, f"{who} {method} {path}: {r.status_code} {r.text[:300]}"
        return r.json()

    # -------------------------------------------------------------- the case
    def case(self, product: str, files: list[bytes], typed: dict, as_on: str, sample: bool = False, bureau: str | None = None, who: str = "officer") -> dict:
        """A case with its papers in and its form typed. The case's id decides the one-in-ten sample, so it is chosen here; the rest is typed."""
        import datetime
        self.store.case_put(CM.new(product, who, datetime.date.fromisoformat(as_on), case_id=F.case_id(sample)))
        c = self.must(who, "GET", f"/cases/{F.case_id(sample)}")
        c = self.on(c, "files", {"files": [{"data": base64.b64encode(f).decode()} for f in files]}, who)
        c = self.on(c, "facts", {"typed": typed}, who)
        if bureau:
            c = self.on(c, "facts", {"typed": {"bureau_consent": True}}, who)
            c = self.on(c, "bureau", {"report": bureau}, who)
        return c

    def on(self, c: dict, step: str, body: dict | None = None, who: str = "officer") -> dict:
        return self.must(who, "POST", f"/cases/{c['id']}/{step}", {"version": c["version"]} | (body or {}))

    def officer(self, c: dict, truth: list[dict] = (), clears: bool = False, who: str = "officer") -> dict:
        """The officer agrees with every value put to them, types what no reader read from the page (`truth`), and names a page no rule could name."""
        for _ in range(12):
            if c["status"] != "open":
                return c
            t = next((t for t in c["todo"] if t["kind"] in ("confirm", "document_kind") or t["kind"] == "bureau" and "loans" in t or clears and t["kind"] == "check"), None)
            if t is None:
                return c
            if t["kind"] == "bureau":
                c = self.on(c, "loans", {"decisions": [{"ref": x["ref"]} for x in t["loans"]]}, who)
            elif t["kind"] == "check":
                c = self.on(c, "checks", {"code": t["code"], "reason": WHY}, who)
            else:
                i = next(i for i, d in enumerate(c["documents"]) if d["id"] == t["document"])
                d = c["documents"][i]
                if t["kind"] == "document_kind":
                    c = self.on(c, f"documents/{d['id']}/kind", {"kind": truth[i]["kind"]}, who)
                else:
                    c = self.on(c, f"documents/{d['id']}/confirm", {"fields": {f: True if f == "rows" else d["values"][f] if d["values"].get(f) is not None else truth[i]["fields"][f] if i < len(truth) else None
                                                                               for f in t["fields"]}}, who)
        return c

    # -------------------------------------------------------------- the decision
    def decide(self, aid: str, body: dict | None = None, who: str = "authority") -> dict:
        """The authority reads the facts, asks for the recommendation unless the case is blind, and decides (the recommendation, if no body is given)."""
        ap = self.must(who, "GET", f"/appraisals/{aid}")
        if not ap["blind"]:
            self.must(who, "POST", f"/appraisals/{aid}/reveal")
        return self.must(who, "POST", f"/appraisals/{aid}/decision", body or {"decision": "sanction"})

    # -------------------------------------------------------------- the closing
    def step(self, v: dict, step: str, body: dict | None = None, who: str = "officer") -> dict:
        return self.must(who, "POST", f"/closings/{v['id']}/{step}", {"version": v["version"]} | (body or {}))

    def kfs(self, v: dict, **change) -> dict:
        home = v.get("product") != "business_loan"
        v = self.step(v, "kfs", {"benchmark": REPO if home else BUSINESS_REPO, "language": "Hindi", "charges": (CHARGES if home else STAMP) | change})
        return self.step(v, "kfs-accepted", {"explained": True, "understood": True, "accepted": True})

    def letter(self, v: dict) -> dict:
        return self.step(self.step(v, "letter"), "letter-accepted")

    def conditions(self, v: dict) -> dict:
        for x in [x for x in v["conditions"] if x["stage"] == "before" and not x["met"]]:
            v = self.step(v, "stock", STOCK) if x["key"] == "stock_statement" else self.step(v, "met", {"condition": x["id"], "evidence": "original seen at the branch"})
        return v

def rupees_of(s: str) -> int:
    return int(s.replace("Rs ", "").replace(",", ""))

def home_bank(name: str = "income", readers=None, client=None) -> Bank:
    return Bank(F.home_readers(name) if readers is None else readers, client)

def home_case(b: Bank, name: str = "income", sample: bool = False, bureau: str = "home_flow", files: list[bytes] | None = None) -> dict:
    return b.case("home_loan", files or [F.home_file(name), F.home_file("reports")], F.HOME_TYPED, "2027-04-15", sample, bureau)

def business_bank(client=None) -> Bank:
    return Bank(F.recorded_readers("business_pdfs", hashlib.sha256(F.BUSINESS.read_bytes()).hexdigest()), client)

def business_case(b: Bank, sample: bool = False, typed: dict | None = None) -> dict:
    return b.case("business_loan", [F.BUSINESS.read_bytes()], F.BUSINESS_TYPED if typed is None else typed, "2026-12-26", sample)

def truth_of(name: str = "income") -> list[dict]:
    return F.HOME[name]["documents"] + F.HOME["reports"]["documents"]

def _to_blind(b: Bank) -> None:
    """Other appraisals first, until the next one falls in the one-in-ten that is decided blind."""
    from appraisal.service import blind
    n = 1
    while not blind(b.next_id(n)):
        b.must("officer", "POST", "/appraisals", {"set": "D05"})
        n += 1

def _next_id(self, n: int) -> str:
    return f"AP-{n:04d}"
Bank.next_id = _next_id

# ------------------------------------------------------------------ the runs
def run(loan: dict) -> dict:
    """One loan of LOANS, by its people. Returns where it ended, the counts, and what was found wrong on the way."""
    lid, home = loan["id"], loan["product"] == "home"
    name = {"H2": "differs", "H3": "stranger"}.get(lid, "income")
    off = {f"KILL_SWITCH_{s.upper()}": "1" for s in K.SWITCHES if "text_reader" not in s} if lid == "H7" else {}
    with env(**off):
        b = home_bank(name, {} if lid == "H7" else None) if home else business_bank()
        try:
            return _run(b, lid, home, name)
        finally:
            b.close()

def _run(b: Bank, lid: str, home: bool, name: str) -> dict:
    if lid == "H8":
        _to_blind(b)
        b.did.clear()
    if home:
        c = home_case(b, name, sample=lid == "H6", bureau="home_flow_late" if lid == "H4" else "home_flow")
        c = b.officer(c, truth_of(name), clears=lid == "H2")
    else:
        typed = dict(F.BUSINESS_TYPED)
        if lid == "B3":
            typed["credit_bureau"] = {"score": 760, "npa": True}
        if lid == "B4":
            del typed["credit_bureau"]
        if lid == "B6":
            typed = {k: x for k, x in typed.items() if k not in ("term_loan", "term_months", "asset_cost", "repayment_schedule")}
        if lid == "B7":
            typed["asset_cost"] = 600000
        c = b.officer(business_case(b, sample=lid == "B2", typed=typed))
        if lid == "B4":
            c = b.on(c, "go-on", {"reason": "The report comes next week, a senior is to look at it"})
    out = {"id": lid, "tally": c["tally"], "wrong": []}
    if c["status"] == "open":
        return out | {"end": "stays with the officer", "why": "; ".join(t["text"] for t in c["todo"]), "did": dict(b.did)}
    aid = c["appraisal"]
    if lid in ("H4", "B3", "B4"):
        b.decide(aid, {"decision": "decline"} | ({"reason_code": "DOCUMENT_ISSUE", "text": "The credit bureau report is missing"} if lid == "B4" else {}))
        b.must("second", "POST", f"/appraisals/{aid}/review", {"agree": True, "text": "The reasons hold"})
    elif lid == "H5":
        b.decide(aid, {"decision": "modify", "amount": 2500000, "reason_code": "AMOUNT_REDUCED", "text": "The customer asked for a smaller loan"})
    elif lid == "B5":
        b.decide(aid, {"decision": "modify", "amount": 700000, "cash_credit": 200000, "reason_code": "AMOUNT_REDUCED", "text": "Half the limit until the next accounts are in"})
    else:
        b.decide(aid)
    ap = b.store.appraisal_get(aid)
    out["recommended"], out["blind"] = ap["recommendation"]["outcome"], ap["blind"]
    r = b.ask("officer", "POST", "/closings", {"appraisal": aid})
    if r.status_code != 201:
        what = "declined, no closing" if ap["status"] == "declined" else f"{ap['status']}, {_rupees(ap['decision']['amount'])}; closing refused"
        return out | {"end": what, "why": r.json()["detail"], "did": dict(b.did)}
    v = r.json()
    if lid == "H10":
        v = b.step(v, "condition", {"text": "The housing society gives its no-objection letter"}, who="authority")
    v = b.letter(b.kfs(v))
    if lid == "H9":
        first = v["kfs"][-1]["number"]
        v = b.letter(b.kfs(v, stamp_duty={"amount": 12000, "basis": "upper_limit"}))
        if v["kfs"][-1]["number"] == first or len(v["kfs"]) != 2:
            out["wrong"].append("no second statement")
    v = b.conditions(v)
    v = b.step(v, "handover", who="second")
    out["wrong"] += checked(b, v, ap)
    return out | {"end": f"{v['status'].replace('_', ' ')}, {_rupees(v['handover']['amount'])}", "why": "", "did": dict(b.did), "apr": v["kfs"][-1]["apr"]}

def checked(b: Bank, v: dict, ap: dict) -> list[str]:
    """What must be true of a loan that was handed over, worked out here and not by the code that closed it."""
    out, k, h, d = [], v["kfs"][-1], v["handover"], ap["decision"]
    letter = b.http.get(f"/closings/{v['id']}/letter", headers={"X-API-Key": b.key["officer"]}).text
    statement = b.http.get(f"/closings/{v['id']}/kfs", headers={"X-API-Key": b.key["officer"]}).text
    tl = next((x for x in h["parts"] if x["what"] == "term_loan"), None) if "parts" in h else {"amount": h["amount"]}       # what the instalment repays
    cc = next((x for x in h.get("parts", []) if x["what"] == "cash_credit_limit"), None)
    i, n = h["rate_pa"] / 1200, h["tenure_months"]
    parts = [x["amount"] for x in (tl, cc) if x]
    for ok, what in ((h["amount"] == d["amount"], "the amount handed over is not the amount sanctioned"),
                     (sum(parts) == d["amount"] and all(_rupees(a) in letter and _rupees(a) in statement for a in parts), "the letter or the statement shows another amount"),
                     (abs(tl["amount"] * i / (1 - (1 + i) ** -n) - h["emi"]) <= 1 if tl else h["emi"] is None and "EMI" not in letter, "the EMI is not the formula's"),
                     (k["apr"] > h["rate_pa"] if tl else k["apr"] is None and "no APR" in statement, "the annual rate with charges is not above the interest rate"),
                     (cc is None or cc["may_use_now"] == min(cc["amount"], 855000), "the borrower may use another amount than the drawing power allows"),
                     (all(x["met"] for x in v["conditions"] if x["stage"] == "before"), "a condition was open"),
                     (len({"officer", d["by"], h["by"]}) == 3, "fewer than three people"),
                     (h["kfs"] == k["number"] == v["letter"]["kfs"], "the statement, the letter and the handover do not belong together")):
        if not ok:
            out.append(what)
    return out

@functools.lru_cache
def results() -> tuple:
    return tuple(run(x) for x in LOANS)

def page() -> str:
    rs = results()
    ok = sum(r["end"] == x["end"] and not r["wrong"] for x, r in zip(LOANS, rs))
    n = lambda r, who: r["did"].get(who, 0)
    rows = [f"| {x['id']} | {x['product'].capitalize()} | {x['what']} | {r['tally']['by_checks']} of {r['tally']['fields']} | {n(r, 'officer')} / {n(r, 'authority') + n(r, 'second')} | {r['end']} | {'yes' if r['end'] == x['end'] and not r['wrong'] else 'NO'} |"
            for x, r in zip(LOANS, rs)]
    return "\n".join([
        "# Whole loans, from the uploaded PDFs to the end: results", "",
        "Written by `python -m eval.whole_loan --write`; a test fails if it no longer matches the code. No API call. Every person and paper is synthetic. Design: [ADR-038](adr/038-full-test-and-attacks.md).", "",
        f"**{ok} of {len(LOANS)} loans ended where they should.** The right end of each was written down before any was run.", "",
        "Each loan goes through the service's own routes. An officer uploads, confirms and closes, an authority decides, and a second person releases the loan or reviews the decline, each with their own key.", "",
        "| Loan | Kind | What is special | Figures accepted by checks | Steps by the officer / the authorities | Where it ended | As expected |", "|---|---|---|---|---|---|---|", *rows, "",
        "For every loan handed over, the test also works out the EMI by the formula and checks that the amount is the same in the decision, the Key Facts Statement, the letter and the handover, that every "
        "condition was met, and that three different people acted.", "",
        "## What the first run found", "",
        "- **A statement's balance could not always be confirmed.** The page showed the opening and closing balance in rupees while the case kept them in paise. A balance with paise was refused, and any other "
        "was counted as an officer's correction. It showed in the four loans where an officer had to confirm the statement (H2, H3, H6, H7). It is fixed. No figure used for a decision was wrong.", "",
        "## Limits", "",
        f"- One home loan and one business loan, in {len(LOANS)} situations, both made by the author of the code.",
        "- The model's readings are replayed or made up from the printed figures, and no AI agent runs in these loans. The agents have their own tests.",
        "- A business loan is closed under policy v0.2.0, whose rules for rate, fee, letter and security were set against published bank terms; no MSME lender has checked them ([ADR-043](adr/043-business-loan-closing.md)).",
        "- B7 stops on purpose: the authority was shown before deciding that such a loan is closed by hand.",
        "- No money moves. The handover is a record for a mock loan system."]) + "\n"

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    if p.parse_args().write:
        (ROOT / "docs" / "full-test.md").write_text(page(), encoding="utf-8", newline="\n")
    print(page())
