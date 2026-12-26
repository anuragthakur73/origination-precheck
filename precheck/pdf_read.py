# From a PDF to proposals (ADR-029): open it, sort its pages into documents, read each document twice where it can be read twice, check what
# must tie, and say what agrees. Nothing here enters a loan file: every value is a proposal for the officer.
#
#   text    fixed rules on a digital page's own text (precheck/pdf_text.py). Nothing leaves this service.
#   model   the same image readers as before, on a picture of the page. A digital page is sent with the name, PAN and
#           account number blacked out, or not sent at all if no name was found to black out. A SCANNED PAGE IS SENT WHOLE:
#           synthetic documents only, and off unless the readers are switched on.
# A page whose text is not what a reader would see on it (hidden or overprinted words) is not read by the text rules.
import copy
from dataclasses import asdict, dataclass, field

from appraisal import statement_pdf as SP
from precheck import documents as D, killswitch, pdf_text as X, pdfs as P, slip_ocr
from precheck.slip_text import itr_values, values as slip_values

KINDS = ("salary_slip", "itr", "bank_statement")
FIELDS = {"salary_slip": D.FIELDS, "itr": D.ITR_FIELDS, "bank_statement": SP.HEAD + ("rows",)}

@dataclass
class Read:
    """One reader's values for one document; blanks are None."""
    by: str
    values: dict
    error: str | None = None
    where: dict = field(default_factory=dict)          # field -> [page, x0, top, x1, bottom]
    ms: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_usd: float | None = None
    printed: list | dict | None = field(default=None, repr=False)     # for the eval's recording only

@dataclass
class Doc:
    kind: str | None
    pages: list[int]
    person: int | None
    reads: dict[str, Read] = field(default_factory=dict)
    agree: dict[str, str] = field(default_factory=dict)        # field -> same | differ | one | none
    notes: list[str] = field(default_factory=list)
    business: dict | None = None                       # an ITR's business figures, from the text; shown only
    figures: dict | None = None                        # a statement's figures, or why there are none

@dataclass
class Result:
    locked: bool
    signature: str
    pages: list[dict]
    documents: list[Doc]
    checks: list[dict]

    def view(self) -> dict:
        """For the API: a statement's rows are counted, not listed, and its balances are in rupees like every other figure."""
        out = asdict(self)
        for d in out["documents"]:
            for r in d["reads"].values():
                r.pop("printed"); r["where"].pop("rows", None); r["values"].pop("moved", None)
                for k in ("opening_balance", "closing_balance"):
                    if r["values"].get(k) is not None:
                        r["values"][k] = r["values"][k] / 100
                if rows := r["values"].pop("rows", None):
                    r["values"]["rows_read"] = len(rows)
            if "rows" in d["agree"]:
                d["agree"]["transactions"] = d["agree"].pop("rows")
        return out

def _blank(kind, by, error, **kw) -> Read:
    return Read(by, dict.fromkeys(FIELDS[kind]), error, **kw)

def _text_read(kind: str, pages: list[P.Page]) -> tuple[Read, list[str], dict | None]:
    by = X.RULES_VERSION
    if killswitch.off("pdf_text_reader"):
        return _blank(kind, by, "switched off"), [], None
    if any(p.kind == "scanned" for p in pages):
        return _blank(kind, by, "a scanned page has no text to read"), [], None
    if any(p.notes for p in pages):
        return _blank(kind, by, "the page's text is not what the page shows"), [], None
    business = None
    if kind == "salary_slip":
        r = X.slip(pages); v = slip_values(r.printed)
    elif kind == "itr":
        r, business = X.itr(pages); v = itr_values(r.printed)
    else:
        r, rows = X.statement(pages); v = SP.values(r.printed)
        r.where["rows"] = rows
    return Read(by, v, None, r.where, printed=r.printed), r.notes, business

def _one(values: list):
    """The value the pages give between them; None if two pages disagree."""
    got = [v for v in values if v is not None]
    return got[0] if got and all(v == got[0] for v in got) else None

def from_printed(kind: str, printed: list[dict]) -> dict:
    """A document's values from what a reader copied from each of its pages."""
    if kind == "bank_statement":
        return SP.sides(SP.values(SP.join(printed)))
    vals = [(slip_values if kind == "salary_slip" else itr_values)(p) for p in printed]
    return {f: _one([v[f] for v in vals]) for f in FIELDS[kind]}

def _model_read(kind: str, reader, pages: list[P.Page], pdf: P.Pdf) -> Read:
    reader = copy.copy(reader)                         # its own `last`: the service reads for several officers at once
    by = f"{getattr(reader, 'model', type(reader).__name__)} {reader.version}"
    digital = [p for p in pages if p.kind == "digital"]
    black = X.private(digital, kind) if digital else {}
    if black is None or digital and len(digital) < len(pages):
        return _blank(kind, by, "not sent: no name was found to black out" if black is None
                      else "not sent: digital and scanned pages are mixed in one document")
    pics, reads, printed = P.pictures(pdf, {p.n: black.get(p.n, []) for p in pages}), [], []
    for n in sorted(pics):
        x = reader.read(pics[n], "image/png")
        reads.append(x); printed.append(reader.last)
        if x.error:                                    # one page unread is a document unread
            break
    total = lambda k: sum(v) if (v := [getattr(x, k) for x in reads if getattr(x, k) is not None]) else None
    cost = dict(ms=total("ms"), tokens_in=total("tokens_in"), tokens_out=total("tokens_out"), cost_usd=total("cost_usd"), printed=printed)
    if bad := next((x.error for x in reads if x.error), None):
        return _blank(kind, by, bad if len(pages) == 1 else f"page {sorted(pics)[len(reads) - 1]}: {bad}", **cost)
    return Read(by, from_printed(kind, printed), **cost)

def _agree(doc: Doc) -> dict:
    ok = [r.values for r in doc.reads.values() if not r.error]
    out = {}
    for f in FIELDS[doc.kind]:
        got = [v[f] for v in ok if v[f] is not None]
        if f == "employer":
            got = [D._firm(x) for x in got]
        out[f] = "none" if not got else "one" if len(got) == 1 else "same" if all(x == got[0] for x in got) else "differ"
    return out

def _figures(doc: Doc) -> dict:
    """A statement's figures, from the first reading whose every balance adds up."""
    tried = [(name, SP.figures(r.values)) for name, r in doc.reads.items() if not r.error]
    good = [(n, f) for n, f in tried if f["ready"]]
    if len(good) > 1 and any(f != good[0][1] for _, f in good):
        return {"ready": False, "problems": ["the two readings add up to different figures"]}
    if good:
        return good[0][1] | {"from": good[0][0]}
    return tried[0][1] if tried else {"ready": False, "problems": ["not read"]}

def _value(doc: Doc, f: str):
    """The value the readings give without disagreeing."""
    return None if doc.agree.get(f) == "differ" else next((r.values[f] for r in doc.reads.values() if not r.error and r.values[f] is not None), None)

def cross(docs: list[Doc]) -> list[dict]:
    """What the documents say about each other. Never a decision: each is for the officer to look at."""
    out = []
    say = lambda code, text, ok: out.append({"code": code, "ok": ok, "text": text})
    people = {d.person for d in docs if d.person}
    if len(people) > 1:
        say("people", f"the file holds documents of {len(people)} people", False)
    pay = {}
    for d in docs:
        if d.kind == "bank_statement" and (d.figures or {}).get("ready"):
            for m, v in d.figures["salary_credits"].items():
                pay.setdefault((d.person, m), []).append(v)
    covered = {(d.person, m) for d in docs if d.kind == "bank_statement" and (d.figures or {}).get("ready") for m in d.figures["months"]}
    for d in docs:
        if d.kind == "salary_slip" and (m := _value(d, "pay_month")) and (net := _value(d, "net_pay")) is not None:
            y, k = int(m[:4]), int(m[5:])
            after = f"{y + k // 12}-{k % 12 + 1:02d}"  # pay for a month often reaches the bank early in the next
            credits = pay.get((d.person, m), []) + pay.get((d.person, after), [])
            if net in credits:
                say("salary_credit", f"{m}: the slip's net pay is in the bank statement", True)
            elif (d.person, m) in covered or (d.person, after) in covered:
                say("salary_credit", f"{m}: no salary credit equal to the slip's net pay in the bank statement", False)
        if d.kind == "itr" and (d.business or {}).get("turnover") and d.business["year_ended"]:
            y = int(d.business["year_ended"][:4])
            year = [f"{y - 1}-{k:02d}" for k in range(4, 13)] + [f"{y}-{k:02d}" for k in range(1, 4)]
            for s in docs:
                if s.kind == "bank_statement" and s.person == d.person and (s.figures or {}).get("ready") and s.figures["months"] == year:
                    c, t = s.figures["total_credits"], d.business["turnover"]
                    say("turnover", f"year ended March {y}: bank credits are {100 * c // t}% of the return's turnover", 100 * c >= 80 * t)
    return out

SIGNATURE = {"intact": (True, "the digital signature covers the whole file and nothing changed after it; who signed was not checked"),
             "changed": (False, "the file was changed after it was digitally signed"),
             "added_to": (False, "something was added to the file after its digital signature"),
             "unreadable": (False, "the file has a digital signature that could not be checked")}

def _signed(s: str) -> list[dict]:
    return [] if s == "none" else [{"code": "signature", "ok": SIGNATURE[s][0], "text": SIGNATURE[s][1]}]

def _about(pdf: P.Pdf, assume: str | None) -> list[X.About]:
    out = []
    scans = [p.n for p in pdf.pages if p.kind == "scanned"]
    pics = P.pictures(pdf, {n: [] for n in scans}) if scans and slip_ocr.available() else {}
    for p in pdf.pages:
        if p.kind == "blank":
            continue
        view = p
        if p.n in pics:                                # words from OCR sort a scan; no figure is ever taken from them
            view = copy.copy(p)
            view.words = slip_ocr.page_words(pics[p.n], p.width)
        a = X.about(view)
        if p.kind == "digital" and p.notes:
            a.pan = a.name = a.account = None
        if a.kind is None and assume:
            a.kind, a.titled = assume, assume == "salary_slip"
        out.append(a)
    return out

def read(data: bytes, password: str | None = None, readers: dict | None = None, assume: str | None = None) -> Result:
    """Everything the service can say about this PDF. readers: kind -> {name: image reader}. assume: the kind the officer
    gave, used only for pages whose kind the rules can't tell. Raises pdfs.Refused if the file can't be opened."""
    pdf = P.open_pdf(data, password)
    if killswitch.off("pdf_text_reader"):              # no rules at all: the officer says what the file is
        about = [X.About(p.n, assume, None, None, None, None, None, assume == "salary_slip") for p in pdf.pages if p.kind != "blank"]
    else:
        about = _about(pdf, assume)
    docs = []
    for g in X.sort(about):
        d = Doc(g.kind, g.pages, g.person)
        docs.append(d)
        pages = [pdf.pages[n - 1] for n in g.pages]
        d.notes += sorted({x for p in pages for x in p.notes})
        if d.kind is None:
            d.notes.append("kind_not_known")
            continue
        d.reads["text"], notes, d.business = _text_read(d.kind, pages)
        d.notes += notes
        for name, r in ((readers or {}).get(d.kind) or {}).items():
            d.reads[name] = _model_read(d.kind, r, pages, pdf)
        d.agree = _agree(d)
        if d.kind == "bank_statement":
            d.figures = _figures(d)
    return Result(pdf.locked, pdf.signature, [{"n": p.n, "kind": p.kind, "notes": p.notes} for p in pdf.pages], docs, _signed(pdf.signature) + cross(docs))
