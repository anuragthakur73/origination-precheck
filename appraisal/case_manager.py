# The case manager (phase 4 of the multi-agent plan, ADR-034): one loan case, home or business, from the first PDF to the sanctioning
# authority. Fixed code, no model. advance() takes every step that needs nobody, and todo() says what a person has to do before the next one.
#
#   files -> sorted and read (precheck/pdf_read.py) -> each figure accepted by checks or sent to the officer (appraisal/accept.py)
#         -> the documents compared -> (home loan) the completeness agent's last look -> the rulebook of the product -> the agent's memo or note, if one is switched on -> an appraisal, which a
#         person sanctions or declines (appraisal/service.py)
#
# The record is one JSON document: that is the state, so a case can wait for days and any step can be worked out again from it. Nothing worked
# out is trusted because it was stored: the routes, the comparison and the recommendation are done afresh every time.
#   - A figure is used only when `by` names who confirmed it: an officer, or "checks" (never an officer's name for what checks accepted).
#   - Names, PAN and account numbers are not in the record. They are read again from the kept pages, in memory, to compare whose they are.
#   - A bank statement's rows are not kept either, only the figures worked out from them.
#   - An agent proposes heads, questions and words. It confirms, clears and decides nothing. If it stops early, an officer says whether to go on.
# One applicant or proprietor per case. Home loans under policy v1.2 and later, the first with the appraisal rules.
import copy, dataclasses, datetime, hashlib, json, re, uuid
from types import SimpleNamespace

from appraisal import accept as K, agent as A, business_docs as BD, business_rulebook as B, financials as FN, memo as M, memo_agent as MA, note as N
from appraisal import closing as CL, closing_business as CB
from appraisal import statement_pdf as SP
from appraisal.eligibility import SlipMonth
from appraisal.rulebook import Account, Facts, recommend
from precheck import bureau as BU, consistency as C, documents as D, pdf_read as R, pdf_text as X, pdfs as P
from precheck.completeness import pending
from precheck.engine import _rupees as _rs
from precheck.rules import SnapshotRules
from precheck.schema import LoanFile

VERSION = "case-manager-v1"
CHECKS = "checks"                                      # who confirmed a figure no officer looked at
PRODUCTS = ("home_loan", "business_loan")
AGENT = {"home_loan": "appraisal_agent", "business_loan": "memo_agent"}
NEEDED = {"business_loan": {"profit_and_loss": 1, "balance_sheet": 1, "computation": 1, "itr": 1, "gst_certificate": 1, "udyam_certificate": 1}}
HOME_BOTH = {"bank_statement": 1, "valuation_report": 1, "legal_report": 1}
NAME = BD.NAME | {"salary_slip": "salary slip", "bank_statement": "bank statement", "valuation_report": "valuation report",
                  "legal_report": "legal scrutiny report", "itr": "income tax return"}
TERM_FACTS = {"term_months": "over how many months the term loan is repaid", "asset_cost": "what the machinery bought with the term loan costs, taxes included"}
TICKS = {"salary_slip": "salary_slips_3m", "bank_statement": "bank_statement_6m"}     # documents the file's checklist gets from the case itself
MAX_RUNS = 4                                           # of one agent on one case, whatever changes; Claude's default

class CaseError(ValueError):
    """The change makes no sense (API: 422); the record is unchanged."""

class Refused(CaseError):
    """The case's state does not allow it (API: 409)."""

def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def _hash(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16]

def event(case: dict, by: str, what: str, **kw) -> None:
    case["events"].append({"at": _now(), "by": by, "what": what, **kw})

def new(product: str, by: str, as_on: datetime.date | None = None, rules=None, case_id: str | None = None) -> dict:
    if product not in PRODUCTS:
        raise CaseError(f"product must be one of {', '.join(PRODUCTS)}")
    as_on = as_on or datetime.date.today()
    if product == "home_loan":
        pol = (rules or SnapshotRules()).in_force("home_loan", as_on)
        if pol is None or "DB-HL-035" not in pol.rules:
            raise CaseError("a home loan case needs policy v1.2, in force from 1 April 2027: give a later date (as_on)")
    cid = case_id or f"C-{uuid.uuid4().hex[:8]}"
    case = {"id": cid, "product": product, "as_on": as_on.isoformat(), "status": "open", "version": 0, "created_by": by, "sample": K.sampled(cid),
            "docs": [], "typed": {}, "facts": {}, "heads": {}, "cleared": {}, "answers": [], "bureau": None, "requests": [], "runs": [],
            "proposals": {}, "suggestions": [], "go_on": None, "without_agent": None, "appraisal": None, "events": []}
    event(case, by, "created", product=product, as_on=case["as_on"], manager=VERSION)
    return case

# ------------------------------------------------------------------ documents
def _figures(d) -> dict | None:
    f = d.figures
    return None if f is None else {k: v for k, v in f.items()}

def from_read(pdf: P.Pdf, d: R.Doc, sha: str, file_sha: str, n: int) -> dict:
    """A document as the record keeps it: no name, PAN, account number or statement row."""
    fields = R.FIELDS.get(d.kind, ())
    agree = {f: d.agree.get(f, "none") for f in fields}
    if d.kind == "bank_statement":
        ok = [r.values for r in d.reads.values() if not r.error]
        agree["rows"] = "same" if len(ok) == 2 and K.statement_agrees(*ok) else "differ" if len(ok) == 2 and agree["rows"] != "none" else agree["rows"]
    values = {f: R._value(d, f) for f in fields if f != "rows"}
    if d.kind == "bank_statement":
        values["figures"] = _figures(d)
    keep = lambda r: {f: v for f, v in r.values.items() if f not in ("rows", "moved")}
    unread = d.kind and (any(k != "text" and r.error for k, r in d.reads.items()) or all(a == "none" for a in agree.values()))
    return {"id": f"D{n}", "kind": d.kind, "told": None, "sha": sha, "file": file_sha, "pages": list(d.pages), "locked": pdf.locked,
            "signature": pdf.signature, "notes": list(d.notes), "business": d.business or {}, "agree": agree, "values": values,
            "legible": R.legible(pdf, d.pages) if unread else None,     # only asked where a reader got nowhere (ADR-042)
            "reads": {k: {"by": r.by, "error": r.error, "values": keep(r), "ms": r.ms, "cost_usd": r.cost_usd} for k, r in d.reads.items()},
            "confirmed": {}, "by": {}}

def fields_of(doc: dict) -> tuple:
    return tuple(doc["agree"])

def _open(case: dict) -> None:
    if case["status"] != "open":
        raise Refused(f"{case['id']} is {case['status'].replace('_', ' ')}; reopen it first")

def _touched(case: dict) -> None:
    """Something changed: whatever was said about sending the case on no longer holds."""
    case["go_on"] = case["without_agent"] = None

def add_files(case: dict, files: list[tuple[bytes, str | None]], images, readers, by: str, assume: str | None = None) -> list[str]:
    """Every file opened, split into its documents, read, and a copy of each document's pages kept. All of them or none."""
    _open(case)
    shas = [hashlib.sha256(data).hexdigest() for data, _ in files]
    if len(set(shas)) < len(shas) or {d["file"] for d in case["docs"]} & set(shas):
        raise Refused("this file is already in the case")
    got, new_docs, kept = R.open_together(files, readers, assume), [], []
    n = 1 + sum(e["what"] == "document added" for e in case["events"])
    for (data, pw), sha, (pdf, docs) in zip(files, shas, got):
        if not docs:
            raise CaseError("a file has no page to read")
        whole = len(docs) == 1 and len(docs[0].pages) == len(pdf.pages) and not pdf.locked
        parts = [data] if whole else P.split(P.Pdf(data, [], pdf.locked, pdf.signature, pw), [d.pages for d in docs])
        for d, part in zip(docs, parts):
            x = from_read(pdf, d, hashlib.sha256(part).hexdigest(), sha, n)
            n += 1
            if assume and "kind_not_known" not in x["notes"] and d.kind == assume:
                x["assumed"] = True
            new_docs.append(x); kept.append(part)
            _WHO[x["sha"], x["kind"]] = d.who
    for x, part in zip(new_docs, kept):
        images.put(case["id"], x["sha"], part)
        case["docs"].append(x)
        event(case, by, "document added", document=x["id"], kind=x["kind"], pages=len(x["pages"]), readers={k: r["error"] or r["by"] for k, r in x["reads"].items()})
    _touched(case)
    return [x["id"] for x in new_docs]

def doc_of(case: dict, did: str) -> dict:
    d = next((d for d in case["docs"] if d["id"] == did), None)
    if d is None:
        raise CaseError(f"no document {did[:8]!r} in this case")
    return d

def reread(case: dict, did: str, images, readers, by: str, kind: str | None = None) -> dict:
    """Read a kept document again: with the kind a person or the document agent gave it, or after a reader failed. What was confirmed on it goes."""
    _open(case)
    old = doc_of(case, did)
    kind = kind or old["kind"]
    if kind not in R.KINDS:
        raise CaseError(f"kind must be one of {', '.join(R.KINDS)}")
    data = images.get(case["id"], old["sha"])
    if data is None:
        raise Refused("the document's pages are no longer kept")
    pdf, docs = R._documents(data, None, readers, kind)
    if len(docs) != 1 or docs[0].kind != kind:
        raise CaseError(f"its pages do not read as one {NAME[kind]}")
    x = from_read(pdf, docs[0], old["sha"], old["file"], 0) | {"id": did, "pages": old["pages"], "locked": old["locked"], "signature": old["signature"]}
    x["told"] = by if kind != old["kind"] else old["told"]
    case["docs"][case["docs"].index(old)] = x
    _WHO[x["sha"], kind] = docs[0].who
    event(case, by, "document read again", document=did, kind=kind, told=x["told"])
    _touched(case)
    return x

def discard(case: dict, did: str, images, by: str) -> None:
    _open(case)
    d = doc_of(case, did)
    case["docs"].remove(d)
    images.drop(case["id"], d["sha"])
    event(case, by, "document discarded", document=did, kind=d["kind"])
    _touched(case)

_DATES = {"date_of_joining", "filed_on", "report_date", "year_ended", "previous_year_ended"}

def _clean(kind: str, f: str, v):
    """The officer's value for one field, in the form the readers give; None = the document does not show it."""
    if v is None:
        return None
    if f == "rows":
        if v is not True:
            raise CaseError("a statement's transactions are confirmed as read, or the statement is discarded and a better copy asked for")
        return True
    if isinstance(v, str):
        v = v.strip()
        if not v:
            return None
        if D._IDENTITY.search(v):
            raise CaseError(f"{f}: this looks like it holds a PAN or Aadhaar number")
        if f in _DATES:
            try:
                return datetime.date.fromisoformat(v).isoformat()
            except ValueError:
                raise CaseError(f"{f}: give the date as YYYY-MM-DD") from None
        return v[:500]
    if isinstance(v, bool) or not isinstance(v, (int, list)):
        raise CaseError(f"{f}: whole rupees, a date, words or a list of lines")
    if isinstance(v, list):
        out = []
        for r in v:
            if isinstance(r, str):
                out.append(r.strip()[:500])
            elif isinstance(r, dict) and isinstance(r.get("label"), str) and r["label"].strip() and set(r) <= {"label", "amount", "previous"} \
                    and all(isinstance(r.get(k), (int, type(None))) and not isinstance(r.get(k), bool) for k in ("amount", "previous")):
                if D._IDENTITY.search(r["label"]):
                    raise CaseError(f"{f}: a line looks like it holds a PAN or Aadhaar number")
                out.append({"label": r["label"].strip()[:200]} | {k: r[k] for k in ("amount", "previous") if k in r})
            else:
                raise CaseError(f"{f}: each line needs its words and whole rupees")
        return out
    return v

_MODEL = {"salary_slip": D.SlipFields, "itr": D.ItrFields}

def confirm(case: dict, did: str, fields: dict, by: str) -> None:
    """An officer's values. A field left out of `fields` stays as it was."""
    _open(case)
    d = doc_of(case, did)
    if d["kind"] is None:
        raise Refused("say what kind of document this is first")
    if unknown := set(fields) - set(fields_of(d)):
        raise CaseError(f"not a field of a {NAME[d['kind']]}: {', '.join(sorted(unknown))}")
    clean = {f: _clean(d["kind"], f, v) for f, v in fields.items()}
    if clean.get("rows") and not (d["values"].get("figures") or {}).get("ready"):
        raise CaseError("no figure can be taken from this statement: " + "; ".join((d["values"].get("figures") or {"problems": ["not read"]})["problems"]))
    if model := _MODEL.get(d["kind"]):                 # the same limits as a document of the pre-check: a wrong form or month is refused
        whole = values_of(d) | clean
        try:
            if all(whole.get(f) is not None for f in fields_of(d) if f != "date_of_joining"):
                model.model_validate(whole)
        except ValueError as e:
            raise CaseError(str(e)) from None
    corrected = sorted(f for f, v in clean.items() if d["values"].get(f) is not None and f != "rows" and v != d["values"][f])
    d["confirmed"].update(clean)
    d["by"].update(dict.fromkeys(clean, by))
    event(case, by, "document confirmed", document=did, fields=sorted(clean), corrected=corrected)
    _touched(case)

def _officers(d: dict) -> set:
    return {f for f, who in d["by"].items() if who != CHECKS}

def values_of(d: dict) -> dict:
    """The values as they stand, confirmed or not: the officer's, else what the readings give without disagreeing."""
    return d["values"] | {f: v for f, v in d["confirmed"].items() if f in _officers(d) and f != "rows"}

def settled(d: dict) -> dict:
    """Only what somebody confirmed; everything else is None and is used for nothing."""
    v = values_of(d)
    out = {f: v.get(f) if f in d["by"] else None for f in fields_of(d) if f != "rows"}
    if "rows" in d["agree"]:
        out["figures"] = d["values"]["figures"] if d["by"].get("rows") and (d["by"]["rows"] == CHECKS or d["confirmed"].get("rows")) else None
    return out

_WHO: dict = {}                                        # (sha of the kept pages, kind) -> whose they are: this process's memory only

def who(case: dict, d: dict, images) -> dict:
    key = (d["sha"], d["kind"])
    if key not in _WHO:
        data = images.get(case["id"], d["sha"])
        docs = R._documents(data, None, None, d["kind"])[1] if data else []
        _WHO[key] = docs[0].who if docs else {}
    return _WHO[key]

# ------------------------------------------------------------------ what an officer types
HOME_TYPED = {"loan": ("amount", "tenure_months", "rate_pa", "purpose"),
              "applicant": ("type", "constitution", "age", "pension_earning", "total_experience_years", "current_employer_months", "business_vintage_years",
                            "itr_years", "second_itr_obtainable", "credit_score", "existing_emis", "card_outstanding"),
              "property": None, "documents": None}
BUREAU_CONSENT = "bureau_consent"

def type_facts(case: dict, typed: dict, by: str) -> None:
    """The application form: for a home loan the loan file's parts, for a business loan what is asked for and the facts of memo_agent.FACTS."""
    _open(case)
    t, f = copy.deepcopy(case["typed"]), copy.deepcopy(case["facts"])
    if case["product"] == "home_loan":
        for part, v in typed.items():
            if part == BUREAU_CONSENT:
                f[part] = v is True
            elif part == "bureau_case":                     # which report the mock bureau gives; a real bureau has no such choice
                if v is not None and not re.fullmatch(r"[a-z_]{1,30}", str(v)):
                    raise CaseError("bureau case: the name of a mock report")
                f[part] = v
            elif part not in HOME_TYPED:
                raise CaseError(f"unknown part {part[:20]!r}")
            elif part == "documents":
                t[part] = sorted(set(v))
            else:
                if HOME_TYPED[part] and (odd := set(v) - set(HOME_TYPED[part])):
                    raise CaseError(f"{part}: {', '.join(sorted(odd))} comes from a document or the bureau, or is not known")
                t[part] = {k: x for k, x in (t.get(part, {}) | v).items() if x is not None}
        try:
            _file(case | {"typed": t}, {}, None)
        except ValueError as e:
            raise CaseError(str(e)) from None
    else:
        for k, v in typed.items():
            if k == "borrower":
                if v not in ("sole_proprietor", "partnership_firm", "llp", "company"):
                    raise CaseError("borrower must be sole_proprietor, partnership_firm, llp or company")
                t[k] = v
            elif k in ("term_loan", "cash_credit", "asset_cost"):
                t[k] = _whole(k, v)
            elif k == "term_months":
                if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 360:
                    raise CaseError("term loan's months: a whole number, 1 to 360")
                t[k] = v
            elif k in MA.FACTS:
                f[k] = _fact(k, v)
                if f[k] is None:
                    f.pop(k)
            else:
                raise CaseError(f"unknown fact {k[:30]!r}")
    case["typed"], case["facts"] = t, f
    event(case, by, "facts typed", fields=sorted(typed))
    _touched(case)

def _whole(k: str, v) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 10_000_000_000:
        raise CaseError(f"{k.replace('_', ' ')}: whole rupees")
    return v

def _fact(k: str, v):
    if v is None:
        return None
    if k == "debtors_within_90_days":
        return _whole(k, v)
    if k == "defaulter_search":
        if not isinstance(v, bool):
            raise CaseError("defaulter search: true if someone is on a list, else false")
        return v
    if not isinstance(v, dict):
        raise CaseError(f"{k.replace('_', ' ')}: a set of named values")
    if k == "repayment_schedule":
        if set(v) != {"principal", "interest"}:
            raise CaseError("repayment schedule: the first year's principal and interest")
        return {x: _whole(x, v[x]) for x in v}
    if not set(v) <= {"score", "npa", "no_history"} or not isinstance(v.get("npa"), bool) \
            or not (v.get("no_history") is True or isinstance(v.get("score"), int) and not isinstance(v["score"], bool) and 300 <= v["score"] <= 900):
        raise CaseError("credit bureau: the owner's score (300 to 900) or no_history, and npa true or false")
    return v

def put_head(case: dict, line: str, head: str | None, by: str) -> None:
    """The officer's head for a line of the accounts code has none for."""
    _open(case)
    if case["product"] != "business_loan":
        raise Refused("a home loan case has no accounts to sort")
    bc = business_case(case, None, heads={})
    row = next((r for r in bc._lines() if r["line"] == line), None)
    if row is None:
        raise CaseError("no such line to sort")
    if head is None:
        case["heads"].pop(line, None)
    elif head not in M.HEADS[row["section"]]:
        raise CaseError(f"not a head for {row['section']}: use {', '.join(M.HEADS[row['section']])}")
    else:
        case["heads"][line] = head
    event(case, by, "line put under a head", line=line[:80], head=head)
    _touched(case)

def clear(case: dict, code: str, reason: str, by: str, images) -> None:
    """An officer looked into a check that failed, and says why the case can go on with it."""
    _open(case)
    reason = (reason or "").strip()
    if not 10 <= len(reason) <= 300:
        raise CaseError("give the reason in 10 to 300 characters")
    if D._IDENTITY.search(reason):
        raise CaseError("the reason looks like it holds a PAN or Aadhaar number")
    f = next((m for m in work(case, images)["mismatches"] if m["code"] == code), None)
    if f is None or not f["clearable"]:
        raise Refused("only a check that failed can be cleared; a missing or unread document cannot")
    case["cleared"][code] = {"text": f["text"], "reason": reason, "by": by}
    event(case, by, "check cleared", check=code)
    _touched(case)

def pull_bureau(case: dict, bureau, by: str, name: str | None = None) -> None:
    """The mock bureau, once the customer's consent is recorded. The score and history are the report's; each open loan on it is the officer's
    to decide (ADR-012), and with no open loan there is nothing to decide."""
    _open(case)
    if case["product"] != "home_loan" or not case["facts"].get(BUREAU_CONSENT):
        raise Refused("record the customer's consent to a bureau check first")
    try:
        rep = bureau.pull("A-" + case["id"][2:], 0, datetime.date.fromisoformat(case["as_on"]), name)
    except KeyError:
        raise CaseError("the mock bureau has no report of that name") from None
    rec = BU.Record(report=rep, pulled_at=datetime.datetime.now(datetime.timezone.utc))
    if not rep.loans():
        rec = rec.model_copy(update={"confirmed_by": CHECKS, "confirmed_at": rec.pulled_at})
    case["bureau"] = rec.model_dump(mode="json")
    event(case, by, "bureau report pulled", report=rep.case, open_loans=len(rep.loans()))
    _touched(case)

def decide_loans(case: dict, decisions: list[dict], by: str) -> None:
    _open(case)
    if not case["bureau"]:
        raise Refused("no bureau report in this case")
    rec = BU.Record.model_validate(case["bureau"])
    try:
        mine = [BU.Decision.model_validate(x) for x in decisions]
    except ValueError as e:
        raise CaseError(str(e)) from None
    if wrong := BU.problems(rec, mine, 0, {}, (case["typed"].get("loan") or {}).get("purpose")):
        raise CaseError("; ".join(wrong))
    case["bureau"] = rec.model_copy(update={"decisions": mine, "confirmed_by": by, "confirmed_at": datetime.datetime.now(datetime.timezone.utc)}).model_dump(mode="json")
    event(case, by, "bureau loans decided", loans=len(mine), left_out=sum(x.leave_out is not None for x in mine))
    _touched(case)

def request(case: dict, kind: str | None, why: str, by: str, document: str | None = None) -> None:
    """A document to ask the customer for. It goes on the officer's list; the officer sends the letter, never the service."""
    _open(case)
    if any(q["document"] == document and q["kind"] == kind and not q["sent"] for q in case["requests"]):
        raise CaseError("this is already on the list")
    case["requests"].append({"kind": kind, "document": document, "why": why, "by": by, "at": _now(), "sent": None})
    event(case, by, "copy asked for", document=document, kind=kind, why=why)

OURS = ("valuation_report", "legal_report")              # the bank gets these from its own valuer and advocate, not from the customer

def letter(case: dict, w: dict) -> str | None:
    """The words an officer can send the customer: what is missing and what is needed again. Fixed text, no name and no figure."""
    docs = {d["id"]: d for d in case["docs"]}
    wants = [f"- {NAME[t['document_kind']]}" + (f" ({t['more']} more)" if t["more"] > 1 else "") for t in w["todo"] if t["kind"] == "upload" and t["document_kind"] not in OURS]
    wants += [f"- {'the document you sent as ' + q['document'] if q['kind'] is None else NAME[q['kind']]}: a better copy, because {q['why']}"
              for q in case["requests"] if q["document"] in docs and not q["sent"] and q["kind"] not in OURS]
    if not wants:
        return None
    return "\n".join([f"Reference: {case['id']}", "", "To go on with your loan application we need:", *wants, "",
                      "Please send clear copies of every page, as PDF if you can. If a file has a password, send it separately."])

def letter_sent(case: dict, by: str) -> None:
    _open(case)
    for q in case["requests"]:
        q["sent"] = q["sent"] or {"by": by, "at": _now()}
    event(case, by, "letter to the customer sent")

def try_agent_again(case: dict, by: str) -> None:
    """One more run on the same facts, because an officer asks for it."""
    _open(case)
    r = case["runs"][-1] if case["runs"] else None
    if r is None or r["stop"] == "submitted" or r["on"] is None:
        raise Refused("no run of the assistant has stopped early")
    if sum(x["agent"] == r["agent"] for x in case["runs"]) >= MAX_RUNS:
        raise Refused(f"the assistant has run {MAX_RUNS} times on this case: go on without it")
    r["on"] = None
    event(case, by, "to try the assistant again")

CLOSED = ("sanctioned", "sanctioned_modified", "declined")
_TEXT = ("employer", "date_of_joining", "certified_by", "valuer", "advocate", "opinion", "documents_to_deposit")

def ended(case: dict, db) -> datetime.date | None:
    """The day the case ended: decided, with a decline's review, or withdrawn. None while it is open."""
    if case["status"] == "withdrawn":
        return datetime.datetime.fromisoformat(case["events"][-1]["at"]).date()
    ap = db.appraisal_get(case["appraisal"]) if case["appraisal"] else None
    return datetime.datetime.fromisoformat(ap["events"][-1]["at"]).date() if ap and ap["status"] in CLOSED else None

def withdraw(case: dict, reason: str, by: str) -> None:
    case["status"] = "withdrawn"
    event(case, by, "withdrawn", reason=reason)

def forget(case: dict, images, by: str = "system") -> None:
    """Retention (ADR-016): the pages go, and with them every word read from them. Kept: the figures, who confirmed each, the pages' SHA-256."""
    at = _now()
    for d in case["docs"]:
        images.drop(case["id"], d["sha"])
        _WHO.pop((d["sha"], d["kind"]), None)
        d["reads"] = {k: r | {"values": {}} for k, r in d["reads"].items()}
        for v in (d["values"], d["confirmed"]):
            v.update({f: None for f in _TEXT if f in v})
        if fig := d["values"].get("figures"):
            for part in ("emi_debits", "bounces"):
                fig[part] = [{k: x for k, x in r.items() if k != "narration"} for r in fig.get(part, [])]
        d["deleted"] = at
    for c in case["cleared"].values():
        c["reason"] = "(cleared by the retention rule)"
    for r in case["runs"]:
        r["summary"], r["narrative"] = "", None
    from appraisal import completeness_agent as CO
    CO.forget(case)
    event(case, by, "pages deleted", documents=len(case["docs"]))

def go_on(case: dict, reason: str, by: str, without_agent: bool = False) -> None:
    """An officer sends the case on with points still open (the rules then refer it), or without the agent that stopped."""
    _open(case)
    reason = (reason or "").strip()
    if not 10 <= len(reason) <= 300 or D._IDENTITY.search(reason):
        raise CaseError("give the reason in 10 to 300 characters, without a PAN or Aadhaar number")
    t = case["typed"]
    least = [t.get("term_loan") or t.get("cash_credit"), t.get("borrower")] if case["product"] == "business_loan" else \
        [(t.get("loan") or {}).get(k) for k in ("amount", "tenure_months", "rate_pa")] + [(t.get("property") or {}).get("cost")]
    if None in least:
        raise Refused("type what is asked for first: nobody can decide a case without it")
    case["without_agent" if without_agent else "go_on"] = {"by": by, "reason": reason}
    event(case, by, "to go on without the agent" if without_agent else "to go on with points open", reason=reason)

# ------------------------------------------------------------------ the two products, worked out from the record
class Officer:
    """What an agent meets when it asks the officer during a run: only what is on record. A question that is not answered yet stays open."""
    def __init__(self, case: dict):
        self.case = case
        people = sorted({w for d in case["docs"] for w in d["by"].values()} | {c["by"] for c in case["cleared"].values()})
        self.name = ", ".join(people) or case["created_by"]
        self.asked: list[dict] = []

    def confirm_head(self, row, proposed):
        return self.case["heads"].get(row["line"])

    def fact(self, name):
        return self.case["facts"].get(name)

    def confirm(self, doc_id, kind, proposed):
        return None                                    # every document that can be confirmed already is

    def answer(self, question, finding):
        code = getattr(finding, "code", None) or getattr(finding, "note", None)
        if code and (c := self.case["cleared"].get(code)):
            return c["reason"], True
        self.asked.append({"question": question, "about": code})
        return "The question is on the officer's list and not answered yet.", False

def _papers(case: dict, images, give) -> list[BD.Paper]:
    out = []
    for d in case["docs"]:
        if d["kind"] in K.MET and d["kind"] not in ("salary_slip", "bank_statement"):
            w = who(case, d, images) if images is not None else {}
            out.append(BD.Paper(d["kind"], give(d), w.get("pan"), w.get("names") or set(), w.get("number"), d["business"], bool(w.get("scan")),
                                any(not r["error"] for r in d["reads"].values()) or bool(_officers(d))))
    return out

OTHERS = "people_pan"

def _extra(case: dict, images) -> list[BD.Finding]:
    """Checks on the files themselves, for either product: a signature that does not hold, and documents of more than one person."""
    out = [BD.Finding(f"signature_{d['id']}", False, f"{d['id']}: {R.SIGNATURE[d['signature']][1]}", None) for d in case["docs"]
           if d["signature"] != "none" and not R.SIGNATURE[d["signature"]][0]]
    if case["product"] == "home_loan" and images is not None:
        ws = [who(case, d, images) for d in case["docs"] if d["kind"] in ("salary_slip", "itr", "bank_statement")]
        people = {n for n in X.number_people([{k: w.get(k) for k in ("pan", "name", "account")} for w in ws]) if n} if ws else set()
        if len({w["pan"] for w in ws if w.get("pan")}) > 1:            # two PANs are two people: no reason of an officer's makes them one
            out.append(BD.Finding(OTHERS, False, f"the documents belong to {len(people)} different people: their PANs differ", None))
        elif len(people) > 1:
            out.append(BD.Finding("people", False, f"the documents belong to {len(people)} different people", None))
    return out

def business_case(case: dict, images, give=settled, officer=None, heads=None) -> MA.BusinessCase:
    asked = {"borrower": case["typed"].get("borrower") or "sole_proprietor", "cash_credit": case["typed"].get("cash_credit", 0)}
    if case["typed"].get("term_loan"):
        asked["term_loan"] = case["typed"]["term_loan"]
    papers = _papers(case, images, give)
    bc = MA.BusinessCase(case["id"], papers, asked, officer or Officer(case), today=datetime.date.fromisoformat(case["as_on"]))
    bc.findings = [f for f in bc.findings] + _extra(case, images)
    have = {f.code for f in bc.findings if f.ok is False}
    bc.heads, bc.facts = dict(case["heads"] if heads is None else heads), copy.deepcopy({k: v for k, v in case["facts"].items() if k in MA.FACTS})
    bc.cleared = {k: v["reason"] for k, v in case["cleared"].items() if k in have and _same(case, k, bc.findings)}
    bc.questions = [{"question": f.text, "mismatch": f.code, "answer": case["cleared"][f.code]["reason"], "cleared": True} for f in bc.findings if f.code in bc.cleared]
    return bc

def _same(case: dict, code: str, findings) -> bool:
    """A clearance holds for the difference it was given for: if the figures change, the text does, and the officer looks again."""
    return _text(findings, code) == case["cleared"][code]["text"]

def _text(findings, code: str) -> str:
    """Every failed check of one code, in words: they are looked into together, because the rulebook clears by code."""
    return "; ".join(f.text for f in findings if f.code == code and f.ok is False)

def _grouped(case: dict, findings, clearable, cleared) -> list[dict]:
    out = {f.code: {"code": f.code, "text": _text(findings, f.code), "rule": f.rule, "clearable": clearable(f)} for f in findings if f.ok is False}
    return [m | {"cleared": m["code"] in cleared if cleared is not None else m["code"] in case["cleared"] and _same(case, m["code"], findings)} for m in out.values()]

def _slips(case: dict, give) -> list[tuple[dict, dict]]:
    return [(d, give(d)) for d in case["docs"] if d["kind"] == "salary_slip"]

def _income(case: dict, give) -> D.Summary | None:
    """The income facts from the slips or returns, by the pre-check's own rules (precheck/documents.py)."""
    a = (case["typed"].get("applicant") or {})
    kind = "itr" if any(d["kind"] == "itr" for d in case["docs"]) else "salary_slip"
    docs, at = [], datetime.datetime.now(datetime.timezone.utc)
    for d in case["docs"]:
        if d["kind"] == kind:
            v = {f: x for f, x in give(d).items()}
            try:
                ok = _MODEL[kind].model_validate(v)
            except ValueError:
                ok = None
            docs.append(D.Document(id=d["id"], type=kind, applicant=0, added_at=at, sha256=d["sha"], media_type="application/pdf", size=1,
                                   pdf=D.FromPdf(sha256=d["file"], pages=d["pages"]), confirmed=ok, confirmed_by=CHECKS if ok else None, confirmed_at=at if ok else None,
                                   count_reason=(case["facts"].get("count_reason") or {}).get(d["id"]) if kind == "salary_slip" else None))
    return D.summarise_any(docs, kind, "home_loan", datetime.date.fromisoformat(case["as_on"]), {"type": a.get("type")}) if docs else None

def _one(case: dict, kind: str, give) -> dict | None:
    """The latest of a kind, or None."""
    got = [give(d) for d in case["docs"] if d["kind"] == kind]
    if kind == "bank_statement":
        got = [{**v["figures"]} for v in got if v.get("figures")]
        return max(got, key=lambda f: max(f.get("months") or [""]), default=None)
    return max(got, key=lambda v: v.get("report_date") or "", default=None)

def _file(case: dict, income: dict, valuation: dict | None) -> LoanFile:
    t, prop = case["typed"], dict(case["typed"].get("property") or {})
    if valuation and valuation.get("market_value") is not None:
        prop.setdefault("market_value", valuation["market_value"])
    kinds = {d["kind"] for d in case["docs"]}
    prop |= {k: k in kinds for k in ("valuation_report", "legal_report")}
    applicant = {"role": "primary"} | (t.get("applicant") or {}) | income
    rec = BU.Record.model_validate(case["bureau"]) if case["bureau"] else None
    if rec and rec.confirmed_at:
        applicant |= BU.facts(rec, rec.decisions, [])
    codes = sorted(set(t.get("documents") or []) | {TICKS[k] for k in kinds if k in TICKS} | ({"itr_2y"} if "itr" in kinds else set()))
    return LoanFile.model_validate({"file_id": case["id"], "product": "home_loan", "as_on": case["as_on"], "loan": t.get("loan") or {},
                                    "applicants": [applicant], "property": prop, "documents": codes})

def home_case(case: dict, images, give=settled, officer=None, rules=None) -> tuple[A.Case, dict]:
    """The Appraisal copilot's case, with every document confirmed beforehand; and what is still wrong with the file's own facts."""
    inc, valuation = _income(case, give), _one(case, "valuation_report", give)
    file = _file(case, inc.facts if inc and inc.ready else {}, valuation)
    slips = tuple(SlipMonth(v["pay_month"], v["net_pay"], None, None) for v in sorted((v for _, v in _slips(case, give) if v.get("pay_month") and v.get("net_pay") is not None),
                                                                                       key=lambda v: v["pay_month"]))
    itrs = tuple(v["total_income"] for v in sorted((give(d) for d in case["docs"] if d["kind"] == "itr"), key=lambda v: v.get("assessment_year") or "", reverse=True)
                 if v.get("total_income") is not None)
    rec = BU.Record.model_validate(case["bureau"]) if case["bureau"] else None
    accounts, notes = (), []
    if rec:
        month = rec.report.pulled_on.replace(day=1)
        accounts = (tuple(Account(f"{a.kind.replace('_', ' ')} {a.ref}", ((month, a.worst_dpd_12m),) if a.worst_dpd_12m is not None else (), a.written_off_or_settled_on)
                          for a in rec.report.accounts),)
        if any(a.worst_dpd_12m is None for a in rec.report.accounts):
            notes.append("the bureau report does not show every account's last 12 months, so DB-HL-037 is not tested")
        if s := BU.stale(rec.report, file.as_on):
            notes.append(s)
    found = [f for f in _extra(case, images)] + [BD.Finding(f["item"], False, f["text"], None)
                                                 for f in C.findings(SimpleNamespace(loan_file=file.model_dump(mode="json", exclude_none=True), documents=[]))]
    if inc and not inc.ready:
        notes += [f"income: {p.text}" for p in inc.problems]
    if case["go_on"]:                                  # sent on with the agent's point open: referred, as with any other point (ADR-034 decision 10)
        from appraisal import completeness_agent as CO
        notes += [f"the completeness agent's point on {s['item']} was not answered" for s in CO.open_points(case)]
    notes += [f.text for f in found if not (f.code in case["cleared"] and _same(case, f.code, found))]
    base = Facts("", None, None, rec.report.pulled_on if rec else None, accounts, (slips,), (itrs,), ((),), tuple(notes))
    # the statement's own documents, already confirmed: the agent looks at them and has nothing to read or ask for
    docs, confirmed = [], {}
    for kind in ("valuation_report", "legal_report", "bank_statement"):
        if v := _one(case, kind, give):
            did = A.KIND_PREFIX[kind]
            docs.append(A.Document(did, kind, b"", "application/pdf"))
            confirmed[did] = v
    ac = A.Case(case["id"], file, base, docs, {}, officer or Officer(case), rules)
    ac.confirmed = confirmed
    for note, c in case["cleared"].items():
        if note[:7] in {s.month for s in slips} and "salary credit" in note:
            ac.resolved[note[:7]] = c["by"]
        ac.cleared[note] = c["by"]
    ac.questions = [{"question": c["text"], "conflict": -1, "answer": c["reason"], "cleared": True} for c in case["cleared"].values()]
    return ac, {"income": inc, "findings": found}

# ------------------------------------------------------------------ routes: who confirms what
def _tentative(case: dict, routes: dict):
    """The values the case would have if the routes held: what an officer confirmed and what checks would accept."""
    def give(d):
        v, ok = values_of(d), {f for f, why in routes[d["id"]].items() if why is None} | _officers(d)
        out = {f: v.get(f) if f in ok else None for f in fields_of(d) if f != "rows"}
        if "rows" in d["agree"]:
            out["figures"] = d["values"]["figures"] if "rows" in ok else None
        return out
    return give

def _as_read(d: dict) -> dict:
    return values_of(d)

def routes(case: dict, images, rules=None) -> dict[str, dict]:
    """document id -> field -> None (checks accept it) or why an officer confirms it (accept.route)."""
    home = case["product"] == "home_loan"
    if home:
        found = _extra(case, images)
    else:
        found = business_case(case, images, _as_read).findings
    failed = K.failed_kinds([f for f in found if not (f.code in case["cleared"] and _same(case, f.code, found)) and f.rule != B.MISSING_RULE or f.code == "not_certified"])
    if home:
        failed |= _pay_checks(case)
    go = lambda close: {d["id"]: K.route(d, values_of(d), _officers(d), sample=case["sample"], failed=failed, close=close) if d["kind"] else {} for d in case["docs"]}
    first = go({})
    try:
        if home:
            ac, _ = home_case(case, images, _tentative(case, first), rules=rules)
            close = K.close_home(ac.file, ac.facts()[0], ac.rules)
        else:
            bc = business_case(case, images, _tentative(case, first))
            close = K.close_business(bc.confirmed(), bc.policy)
    except ValueError:                                 # not enough of a file yet to work out a result
        close = {}
    return go(close)

def _pay_checks(case: dict) -> dict[str, str]:
    """Each slip's net pay against the statement's salary credit of that month (DB-HL-040), on the values as read: document id -> what differs.
    It involves that slip and the statement, not the other months' slips."""
    s, out = _one(case, "bank_statement", _as_read), {}
    slips = _slips(case, _as_read)
    for f in ("employer", "date_of_joining"):          # the same on every slip of one job
        if len({D._firm(v[f]) if f == "employer" else v[f] for _, v in slips if v.get(f)}) > 1:
            out |= {d["id"]: f"the slips do not give the same {f.replace('_', ' ')}" for d, _ in slips}
    if s and s.get("ready"):
        for d, v in slips:
            m, net = v.get("pay_month"), v.get("net_pay")
            if m in s["months"] and net is not None and s["salary_credits"].get(m) != net:
                out |= {k: f"{m}: the slip's net pay is not the statement's salary credit" for k in [d["id"]] + [x["id"] for x in case["docs"] if x["kind"] == "bank_statement"]}
    return out

def accept(case: dict, images, rules=None) -> dict:
    """Apply the routes: a field checks accept is confirmed by "checks"; one they no longer accept goes back to being open."""
    got, changed = routes(case, images, rules), {}
    for d in case["docs"]:
        mine, was = _officers(d), {f for f, w in d["by"].items() if w == CHECKS}
        now = {f for f, why in got[d["id"]].items() if why is None} - mine
        for f in was - now:
            d["by"].pop(f)
        d["by"].update(dict.fromkeys(now, CHECKS))
        if now != was:
            changed[d["id"]] = {"accepted": sorted(now - was), "to_officer": sorted(was - now)}
    if changed:
        event(case, CHECKS, "figures routed", documents=changed, version=K.VERSION)
    return got

# ------------------------------------------------------------------ what is open
def _by_hand(d: dict) -> str:
    """For a document no reader got anything from, though its pages can be made out (ADR-042): what the officer can do."""
    if d.get("legible") != "yes" or _officers(d) or any(a != "none" for a in d["agree"].values()):
        return ""
    if d["kind"] == "bank_statement":
        return ". Nothing was read from it, though its pages can be made out. Transactions can't be typed in: discard it, and the letter asks for the bank's own statement"
    return ". Nothing was read from it, though its pages can be made out: type them from the page"

def work(case: dict, images, rules=None) -> dict:
    """Everything that is worked out from the record: the routes, the mismatches, what is missing, and the product's own case."""
    got = routes(case, images, rules)
    todo, mismatches = [], []
    add = lambda kind, text, **kw: todo.append({"kind": kind, "text": text, **kw})
    counts = {k: sum(d["kind"] == k for d in case["docs"]) for k in R.KINDS}
    for d in case["docs"]:
        if d["kind"] is None:
            add("document_kind", f"{d['id']}: say what kind of document this is, or discard it", document=d["id"])
            continue
        left = {f: why for f, why in got[d["id"]].items() if why is not None and f not in _officers(d)}
        if ask := {f: why for f, why in left.items() if not why.startswith(K.WAITS)}:
            add("confirm", f"{d['id']}, {NAME[d['kind']]}: confirm {len(ask)} field{'s' if len(ask) > 1 else ''}{_by_hand(d)}", document=d["id"], fields=ask)
    home, facts_left = case["product"] == "home_loan", []
    docs_open = any(t["kind"] in ("confirm", "document_kind") for t in todo)
    if home:
        self_employed = (case["typed"].get("applicant") or {}).get("type") not in (None, "salaried")
        need = HOME_BOTH | ({"itr": 2} if self_employed or counts["itr"] else {"salary_slip": 3})
        ac, extra = home_case(case, images, rules=rules)
        pol = ac.rules.in_force("home_loan", ac.file.as_on)
        mine = {"net_monthly_income", "annual_income_itr", "previous_itr_income", "third_itr_income"}
        for q in (p for p in pending(ac.file, pol) if p.stage == "pre_submission"):
            key = q.id
            leaf = key.rsplit(".", 1)[-1]
            if leaf in mine or leaf in ("market_value", "valuation_report", "legal_report") or key.removeprefix("doc:") in (*TICKS.values(), "itr_2y"):
                continue                               # comes from a document, listed above or below
            if leaf == "current_employer_months" and (docs_open or any(v.get("date_of_joining") for _, v in _slips(case, _as_read))):
                continue                               # from the slips' joining date
            if leaf in ("credit_score", "existing_emis", "card_outstanding"):
                continue                               # from the bureau
            facts_left.append({"field": key, "label": q.label, "what": q.kind})
        if not case["facts"].get(BUREAU_CONSENT) and not case["bureau"]:
            add("fact", "record that the customer agreed to a credit bureau check", field=BUREAU_CONSENT)
        elif not case["bureau"]:
            add("bureau", "the credit bureau report has not been pulled")
        elif not case["bureau"]["confirmed_at"]:
            rep = BU.Report.model_validate(case["bureau"]["report"])
            add("bureau", f"decide {len(rep.loans())} open loan(s) on the bureau report", loans=[a.model_dump(mode="json") for a in rep.loans()])
        cc = ac.cross_check()
        from appraisal.conflicts import CHECK, CORRECT, UNUSABLE
        mismatches += _grouped(case, extra["findings"], lambda f: f.code != OTHERS, None)
        for c in cc.conflicts:
            if c.kind in UNUSABLE or c.kind in ("valuation_missing", "legal_missing", "legal_incomplete"):
                continue
            clearable = c.effect in (CHECK, CORRECT) or c.kind == "salary_credit_differs"
            open_ = c.note[:7] not in ac.resolved if c.kind == "salary_credit_differs" else c.cleared_by is None
            refers = clearable and open_ or c.kind == "salary_credit_missing"
            if clearable or refers:
                mismatches.append({"code": c.note.split("; resolved by ")[0], "text": c.note, "rule": c.rule, "clearable": clearable, "cleared": not refers})
        inc = extra["income"]
        if inc and not inc.ready and not docs_open and counts["itr" if counts["itr"] else "salary_slip"] >= need.get("itr" if counts["itr"] else "salary_slip", 0) \
                and (case["typed"].get("applicant") or {}).get("type"):
            add("income", "the income cannot be taken from the documents: " + "; ".join(p.text for p in inc.problems))
        subject = ac
    else:
        need = NEEDED["business_loan"]
        bc = subject = business_case(case, images)
        if not case["typed"].get("borrower"):
            facts_left.append({"field": "borrower", "label": "What kind of borrower it is", "what": "field"})
        if not (case["typed"].get("term_loan") or case["typed"].get("cash_credit")):
            facts_left.append({"field": "term_loan", "label": "What is asked for: a term loan, a cash credit limit, or both", "what": "field"})
        if case["typed"].get("term_loan"):             # what the closing needs, on record before the authority decides (ADR-043)
            facts_left += [{"field": k, "label": label, "what": "field"} for k, label in TERM_FACTS.items() if case["typed"].get(k) is None]
        facts_left += [{"field": k, "label": MA.FACTS[k], "what": "field"} for k in bc._missing()]
        for r in bc._lines():
            p = case["proposals"].get(r["line"])
            if r["needed"] or p and p["head"] != "leave":
                (add if r["needed"] else lambda *a, **k: None)("head", f"say what this line of the accounts is: {r['line']}", line=r["line"], section=r["section"],
                                                                 heads=list(M.HEADS[r["section"]]), proposed=p)
        mismatches += _grouped(case, bc.findings, lambda f: f.rule != B.MISSING_RULE, bc.cleared)
    for k, n in need.items():
        if counts[k] < n:
            add("upload", f"{NAME[k]}: {counts[k]} of {n} in the case", document_kind=k, more=n - counts[k])
    for q in facts_left:
        add("fact", q["label"], field=q["field"], what=q["what"])
    if not docs_open:                                  # before every figure is confirmed a difference may only be a gap
        for m in mismatches:
            if m["clearable"] and not m["cleared"]:
                add("check", m["text"], code=m["code"], rule=m["rule"], proposed=case["proposals"].get(m["code"]))
            elif not m["clearable"] and not m["cleared"]:          # nothing the officer writes settles it: another paper does, or the case goes on and is referred
                add("paper", m["text"] + ": bring the right paper, or send the case on as it is", code=m["code"], rule=m["rule"])
    if home:
        from appraisal import completeness_agent as CO
        for s in CO.open_points(case):
            add("suggestion", s["text"], id=s["id"], item=s["item"], why=s["why"], before=CO.before(case, s))
    if case["runs"] and (r := case["runs"][-1]) and r["agent"] == AGENT[case["product"]] and r["stop"] != "submitted" and r["purpose"] == "write" \
            and r["on"] == fingerprint(case) and not case["without_agent"]:
        add("agent", f"the assistant stopped ({r['stop'].replace('_', ' ')}): try it again, or go on without it", stop=r["stop"])
    return {"routes": got, "todo": todo, "mismatches": mismatches, "subject": subject}

def fingerprint(case: dict) -> str:
    """The facts an agent worked from: a run is not repeated on the same ones, and its words are not used on others."""
    return _hash([[(d["id"], d["kind"], d["confirmed"], sorted(d["by"])) for d in case["docs"]], case["typed"], case["facts"], case["heads"], case["cleared"], case["bureau"]])

# ------------------------------------------------------------------ the automatic steps
HOME_SPEC = dataclasses.replace(A.HOME, opening="Every document is already confirmed: look at them with list_documents, and do not read or confirm any. "
                                "Prepare the appraisal for the sanctioning authority.")
SPECS = {"home_loan": HOME_SPEC, "business_loan": MA.SPEC}

def run_agent(case: dict, images, client, purpose: str, rules=None) -> None:
    """One run of the product's agent. purpose "propose": heads and explanations for the officer; "write": the memo or note."""
    off = Officer(case)
    subject = business_case(case, images, officer=off) if case["product"] == "business_loan" else home_case(case, images, officer=off, rules=rules)[0]
    r = A.run(subject, client, spec=SPECS[case["product"]])
    case["runs"].append({"agent": AGENT[case["product"]], "purpose": purpose, "on": fingerprint(case), "at": _now(), "version": r.version, "model": r.model, "stop": r.stop,
                         "detail": r.detail[:300], "steps": len(r.steps), "cost_usd": r.cost_usd, "outcome": r.outcome, "summary": r.summary,
                         "narrative": r.audit.get("narrative") if r.stop == "submitted" else None})
    if case["product"] == "business_loan":
        for p in subject.proposals:
            case["proposals"][p["line"]] = {"head": p["proposed"], "why": p["why"]}
        for s in subject.suggestions:
            case["proposals"].setdefault(s["mismatch"], {})["note"] = s["note"]
        for q in off.asked:
            if q["about"]:
                case["proposals"].setdefault(q["about"], {})["question"] = q["question"]
    event(case, AGENT[case["product"]], "agent run", purpose=purpose, stop=r.stop, steps=len(r.steps), cost_usd=r.cost_usd)

def _papers_state(case: dict) -> str:
    return _hash([[d["id"], d["kind"], d["agree"], d["notes"], [r["error"] for r in d["reads"].values()]] for d in case["docs"]])

def advance(case: dict, images, *, readers=None, bureau=None, client=None, db=None, rules=None) -> dict:
    """Every step that needs nobody, one after the other. Returns work() as it stands. client: the agents' API client; None = agents are off."""
    if case["status"] != "open":
        return {"routes": {}, "todo": [], "mismatches": [], "subject": None}
    if client is not None:                             # the papers first: what the document agent can finish, nobody else has to
        from appraisal import document_agent as DA
        past = [r for r in case["runs"] if r["agent"] == "document_agent"]
        if DA.has_work(case) and len(past) < MAX_RUNS and not any(r["on"] == _papers_state(case) for r in past):
            DA.run(case, images, readers, client)
            case["runs"][-1]["on"] = _papers_state(case)
    accept(case, images, rules)
    if case["product"] == "home_loan" and bureau is not None and case["facts"].get(BUREAU_CONSENT) and not case["bureau"]:
        try:
            pull_bureau(case, bureau, CHECKS, case["facts"].get("bureau_case"))
        except BU.Unavailable:
            pass                                       # the switch is on: it stays on the officer's list
    w = work(case, images, rules)
    kinds = {t["kind"] for t in w["todo"]}
    mine = [r for r in case["runs"] if r["agent"] == AGENT[case["product"]]]
    fp = fingerprint(case)
    may = client is not None and len(mine) < MAX_RUNS and not any(r["on"] == fp for r in mine)
    if may and case["product"] == "business_loan" and kinds & {"head", "check"} and not kinds & {"confirm", "document_kind", "upload"}:
        run_agent(case, images, client, "propose", rules)
        w = work(case, images, rules)
    kinds = {t["kind"] for t in w["todo"]}
    if kinds and not (case["go_on"] and kinds != {"agent"}):
        return w
    if client is not None and not kinds:               # nothing left on the fixed list: one more look, for facts that can't both be right (ADR-041)
        from appraisal import completeness_agent as CO
        if CO.due(case):
            CO.run(case, images, client, rules)
            w = work(case, images, rules)
            if w["todo"]:
                return w
    wrote = next((r for r in reversed(case["runs"]) if r["on"] == fp and r["purpose"] == "write"), None)
    if client is not None and not wrote and len(mine) < MAX_RUNS and not case["without_agent"]:
        run_agent(case, images, client, "write", rules)
        wrote, w = case["runs"][-1], work(case, images, rules)
        if any(t["kind"] == "agent" for t in w["todo"]):
            return w
    if db is not None:
        hand_over(case, w["subject"], db, wrote["narrative"] if wrote and wrote["stop"] == "submitted" and not case["without_agent"] else None, wrote)
        return {**w, "todo": []}
    return w

def tally(case: dict) -> dict:
    """How many figures an officer confirmed and how many checks accepted: the autonomy result (ADR-034)."""
    by = [w for d in case["docs"] for w in d["by"].values()]
    return {"fields": sum(len(fields_of(d)) for d in case["docs"]), "by_checks": by.count(CHECKS), "by_officer": len(by) - by.count(CHECKS)}

def makers(case: dict) -> set[str]:
    """Everybody who worked on the case. None of them may decide it."""
    return {e["by"] for e in case["events"]} - {CHECKS, "document_agent", "completeness_agent", *AGENT.values()}

def _trail(case: dict) -> list[str]:
    t = tally(case)
    out = ["## Who confirmed the figures", f"- {t['by_checks']} of {t['fields']} document fields accepted by checks ({K.VERSION}), {t['by_officer']} confirmed by an officer"
           + (", who checked this case in full as part of the sample" if case["sample"] else "")]
    for d in case["docs"]:
        n = sum(w == CHECKS for w in d["by"].values())
        out.append(f"- {d['id']}, {NAME.get(d['kind'], 'kind not known')}: {n} by checks, {len(d['by']) - n} by an officer, {len(fields_of(d)) - len(d['by'])} not confirmed")
    from appraisal import completeness_agent as CO
    out += CO.trail(case)
    if case["go_on"]:
        out.append(f"- Sent on with points open by {case['go_on']['by']}: {case['go_on']['reason']}")
    if case["without_agent"]:
        out.append(f"- Written without the assistant, by {case['without_agent']['by']}'s choice: {case['without_agent']['reason']}")
    return out

def hand_over(case: dict, subject, db, narrative: str | None, run: dict | None) -> str:
    """The case becomes an appraisal for the sanctioning authority (appraisal/service.py). The outcome is worked out here again, by the rulebook."""
    from appraisal.service import blind
    if case["product"] == "home_loan":
        facts, cc = subject.facts()
        r = recommend(subject.file, facts, subject.rules)
        code = lambda n: N.render(r, subject.file, cc.conflicts, n, subject.questions)
        stray = lambda t: N.stray_numbers(t, r, subject.file, cc.conflicts, subject.questions)
        shown, lines = N.facts_section(r, subject.file, cc.conflicts, subject.questions), N.recommendation_section(r)
        rec = {"outcome": r.outcome, "amount": r.amount, "eligible": r.eligibility.eligible if r.eligibility else None, "deviations": r.deviations,
               "approver": r.approver, "conditions": r.conditions}
        terms = CL.terms(subject.file, r, subject.rules)
    else:
        r = B.recommend(subject.confirmed(), subject.policy)
        args = subject.code(r)
        code, stray = (lambda n: M.render(n, *args)), (lambda t: M.stray_numbers(t, *args))
        shown, lines = M.facts_section(*args), M.recommendation_section(r)
        rec = {"outcome": r.outcome, "amount": r.amount, "eligible": B._amount(subject.confirmed()) + case["typed"].get("cash_credit", 0), "deviations": [], "approver": None, "conditions": []}
        terms = CB.terms(case, subject.confirmed())
        shown = shown + CB.lines(terms)
    if narrative and run["outcome"] != r.outcome:      # its words are about another outcome: they are left out
        narrative = None
    note = code(narrative)
    if bad := stray(note):
        raise Refused(f"the note holds numbers no code output gives: {', '.join(bad)}")
    source = f"case {case['id']}, " + (f"agent run ({run['version']}, {run['model']})" if narrative else "no agent")
    def make(aid):
        ap = {"id": aid, "set": case["id"], "case": case["id"], "product": case["product"], "status": "awaiting_sanction", "blind": blind(aid), "source": source,
              "facts": shown + _trail(case), "makers": sorted(makers(case)), "recommendation": rec | {"lines": lines}, "note": note + "\n" + "\n".join(_trail(case)) + "\n",
              "terms": terms, "events": [], "decision": None, "review": None}
        event(ap, CHECKS, "created", source=source)
        return ap
    ap = db.appraisal_new(make)
    case["appraisal"], case["status"] = ap["id"], "with_authority"
    event(case, CHECKS, "sent to the sanctioning authority", appraisal=ap["id"])
    return ap["id"]

def reopen(case: dict, reason: str, by: str, db) -> None:
    """Back to the officer, as long as nobody has decided. The appraisal made from it is withdrawn, not deleted."""
    if case["status"] != "with_authority":
        raise Refused("only a case waiting for a decision can be reopened")
    reason = (reason or "").strip()
    if not 10 <= len(reason) <= 300 or D._IDENTITY.search(reason):
        raise CaseError("give the reason in 10 to 300 characters, without a PAN or Aadhaar number")
    ap = db.appraisal_get(case["appraisal"])
    if ap["decision"] or ap["status"] != "awaiting_sanction":
        raise Refused("the case has been decided")
    ap["status"] = "withdrawn"
    event(ap, by, "withdrawn", reason=reason)
    db.appraisal_put(ap)
    case["status"], case["appraisal"] = "open", None
    event(case, by, "reopened", reason=reason, appraisal=ap["id"])
    _touched(case)
