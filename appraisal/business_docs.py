# A business borrower's documents against each other (ADR-031): the accounts, the computation and the returns (appraisal/financials.py
# compares those), and the GST and Udyam certificates against them and against each other. Code only, never the model.
#
# Every difference is a Finding with ok=False: it refers the case until an officer looks into it (DB-BL-003, draft policy). ok=None is
# something that could not be compared because the other document is not there: said, so that silence is never taken for agreement.
# Nothing here says a registration is live: a certificate doesn't show a cancellation, so that stays a check on the GST portal.
import datetime
from dataclasses import dataclass, field

from precheck.engine import _rupees as _rs
from appraisal import financials as FN
from appraisal.conflicts import check_financials

TOLERANCE = .01                                       # DB-BL-003: turnover and profit may differ by 1%
# Turnover limits by size in rupees from 1 April 2025: Ministry of MSME notification S.O. 1364(E) of 21 March 2025. Investment has limits
# too, and exports are left out of turnover; neither is in these documents, so turnover over the limit is a question, not an answer.
SIZE_LIMIT = {"micro": 100_000_000, "small": 1_000_000_000, "medium": 5_000_000_000}
MISSING = ("financials_missing", "return_missing", "computation_missing")

@dataclass
class Paper:
    """One document as read: values both readings agree on or only one gave; whose it is, in memory only."""
    kind: str
    values: dict
    pan: str | None = None
    names: set = field(default_factory=set)
    number: str | None = None                          # a certificate's own number: ok | fails | malformed | several | missing | unclear
    business: dict = field(default_factory=dict)       # a return's turnover and depreciation
    scan: bool = False
    read: bool = True                                  # False: no reader could read it at all

@dataclass(frozen=True)
class Finding:
    code: str
    ok: bool | None
    text: str
    rule: str | None = None

NAME = {"profit_and_loss": "profit and loss account", "balance_sheet": "balance sheet", "computation": "computation of income", "itr": "return",
        "gst_certificate": "GST certificate", "udyam_certificate": "Udyam certificate"}
BUSINESS = ("profit_and_loss", "balance_sheet", "computation", "gst_certificate", "udyam_certificate")

def _statements(papers, out) -> tuple[dict | None, list[dict]]:
    one, unread = {}, {p.kind for p in papers if not p.read}
    papers = [p for p in papers if p.read]
    for k in ("profit_and_loss", "balance_sheet"):
        got = [p.values for p in papers if p.kind == k]
        if len(got) > 1:
            out.append(Finding(f"{k}_twice", False, f"there are {len(got)} {NAME[k]}s; only the latest is compared", "DB-BL-003"))
        one[k] = max(got, key=lambda v: v.get("year_ended") or "") if got else None
    comps = [p.values for p in papers if p.kind == "computation"]
    itrs = [p for p in papers if p.kind == "itr"]
    need = ("assessment_year", "gross_total_income", "total_income")
    returns = []
    for p in itrs:
        if blank := [f.replace("_", " ") for f in need if p.values.get(f) is None]:
            out.append(Finding("return_not_read", False, f"a return's {', '.join(blank)} could not be read, so it is not compared", "DB-BL-002"))
        elif p.values["assessment_year"] in [r["assessment_year"] for r in returns]:
            out.append(Finding("return_twice", False, f"two returns for {p.values['assessment_year']}; the first is compared", "DB-BL-003"))
        else:
            returns.append(p.values | {"business": p.business})
    returns.sort(key=lambda r: r["assessment_year"], reverse=True)
    found = check_financials(one | {"computations": comps}, returns).conflicts
    for c in found:
        if c.kind in MISSING:
            if c.kind == "computation_missing" and comps:
                out.append(Finding(c.kind, False, c.note, "DB-BL-002"))
            continue                                   # said once, below
        if c.kind == "financial_year_differs" and len(returns) == 0:
            continue
        out.append(Finding(c.kind, False, c.note.replace("confirmed ", ""), "DB-BL-002" if c.kind == "not_certified" else "DB-BL-003"))
    absent = [NAME[k] for k in ("profit_and_loss", "balance_sheet") if one[k] is None and k not in unread] + ([NAME["computation"]] if not comps and "computation" not in unread else []) + ([] if itrs or "itr" in unread else ["return"])
    if absent:
        out.append(Finding("not_there", None, "not here, so not compared: " + ", ".join(absent), "DB-BL-002"))
    pl = one["profit_and_loss"]
    if pl and not FN.profit_and_loss_problems(pl):
        _turnover(pl, returns, out)
        _depreciation(pl, comps, returns, out)
        return pl, returns
    return None, returns

def _by_year(pl):
    return (("amount", pl["year_ended"]), ("previous", pl["previous_year_ended"]))

def _sales(pl, cell) -> int | None:
    got = [r[cell] for r in pl["income"] if FN.name_of(r["label"], FN.INCOME) == "sales"]
    return sum(got) if got else None

def _turnover(pl, returns, out):
    agreed = []
    for cell, year in _by_year(pl):
        for r in returns:
            if FN.year_ended(r["assessment_year"]) != year:
                continue
            a, b = _sales(pl, cell), r["business"].get("turnover")
            if a is None or b is None:
                out.append(Finding("turnover_not_compared", None, f"year ended {year}: turnover could not be read in the {'accounts' if a is None else 'return'}, so it is not compared", "DB-BL-003"))
            elif abs(a - b) > TOLERANCE * b:
                out.append(Finding("turnover_differs", False, f"year ended {year}: turnover is {_rs(a)} in the profit and loss account, {_rs(b)} in the return", "DB-BL-003"))
            else:
                agreed.append(year)
    if agreed:
        out.append(Finding("turnover_agrees", True, f"turnover in the accounts and the return agree (year ended {', '.join(agreed)})", "DB-BL-003"))

def _depreciation(pl, comps, returns, out):
    """The books' and the return's depreciation differ, and the computation has no line that says why."""
    for cell, year in _by_year(pl):
        c = next((c for c in comps if c.get("assessment_year") and FN.year_ended(c["assessment_year"]) == year), None)
        r = next((r for r in returns if FN.year_ended(r["assessment_year"]) == year), None)
        if not c or not r or r["business"].get("depreciation") is None or FN.computation_problems(c):
            continue
        books = sum(x[cell] for x in pl["expenses"] if FN.name_of(x["label"], FN.EXPENSES) == "depreciation")
        tax = r["business"]["depreciation"]
        if abs(books - tax) > TOLERANCE * max(books, tax) and not any("depreciation" in x["label"].lower() for x in c["added"] + c["deducted"]):
            out.append(Finding("depreciation_not_explained", False, f"year ended {year}: depreciation is {_rs(books)} in the accounts and {_rs(tax)} in the return, and the computation doesn't explain it", "DB-BL-003"))

NUMBER = {"fails": "the {} number fails its own check character, so it is misprinted or not a real number", "malformed": "the {} number is not in the form such a number has",
          "several": "the certificate shows more than one {} number", "missing": "no {} number was found on the certificate",
          "unclear": "the {} number could not be checked on the scan: check it by eye"}

def _numbers(papers, out):
    for kind, word in (("gst_certificate", "GST"), ("udyam_certificate", "Udyam")):
        for p in papers:
            if p.kind != kind:
                continue
            if p.number in NUMBER:
                out.append(Finding(f"{word.lower()}_number", False, NUMBER[p.number].format(word), "DB-BL-003"))
            elif p.number == "ok":
                out.append(Finding(f"{word.lower()}_number", True, "the GST number passes its own check character" if word == "GST" else
                                   "the Udyam number has the right form (it carries no check character)"))

def _same_borrower(papers, out):
    pans = {}
    for p in papers:
        if p.pan:
            pans.setdefault(p.pan, []).append(p.kind)
    gst = {p.pan for p in papers if p.kind == "gst_certificate" and p.pan}
    rest = {p.pan for p in papers if p.kind != "gst_certificate" and p.pan}
    if gst and rest and not gst <= rest:
        out.append(Finding("gst_pan", False, "the PAN inside the GST number is not the PAN on the other documents", "DB-BL-003"))
    elif gst and rest:
        out.append(Finding("gst_pan", True, "the PAN inside the GST number is the PAN on the other documents", "DB-BL-003"))
    if len(rest) > 1:
        out.append(Finding("pan_differs", False, "the documents carry more than one PAN", "DB-BL-003"))
    # names: two documents belong together if they share a name, and through a third that shares one with each
    named = [(p, set(p.names)) for p in papers if p.names]
    groups: list[tuple[set, list]] = []
    for p, names in named:
        keys = names | ({p.pan} if p.pan else set())
        hit = [g for g in groups if g[0] & keys]
        groups = [g for g in groups if g not in hit] + [(keys.union(*(g[0] for g in hit)), [p] + [q for g in hit for q in g[1]])]
    if len(groups) > 1:
        groups.sort(key=lambda g: len(g[1]))
        for _, ps in groups[:-1]:
            what = ", ".join(sorted({NAME.get(p.kind, p.kind) for p in ps}))
            out.append(Finding("name_differs", False, f"the name on the {what} is not on the other documents", "DB-BL-003"))
    elif len(named) > 1:
        out.append(Finding("name_agrees", True, "the names on the documents agree", "DB-BL-003"))
    if any(p.kind in BUSINESS and not p.names for p in papers) and len(papers) > 1:
        out.append(Finding("name_not_compared", None, "a scanned page's name is not compared: check it by eye" if any(p.scan for p in papers) else
                           "on some documents no name was found to compare: check them by eye", "DB-BL-003"))

def _certificates(papers, pl, returns, today, out):
    gst, udyam = ([p.values for p in papers if p.kind == k] for k in ("gst_certificate", "udyam_certificate"))
    for v in gst:
        if (end := v.get("valid_to")) and end != "none" and end < today.isoformat():
            out.append(Finding("gst_expired", False, f"the GST registration was valid only up to {end}"))
        if v.get("registration_type") in ("casual", "non_resident"):
            out.append(Finding("gst_temporary", False, "the GST registration is a temporary one, for a casual or non-resident taxpayer"))
        c, form = v.get("constitution"), {r["itr_form"] for r in returns if r.get("itr_form")}
        if c and c not in ("proprietorship", "huf") and "ITR-3" in form:
            out.append(Finding("constitution_differs", False, f"the GST certificate says {c.replace('_', ' ')}, but the return is an ITR-3, which only individuals and Hindu undivided families file", "DB-BL-003"))
        elif c and form:
            out.append(Finding("constitution_agrees", True, "the constitution on the GST certificate fits the form of return", "DB-BL-003"))
        out.append(Finding("gst_status", None, "a certificate doesn't show whether the registration was cancelled: check the status on the GST portal"))
    began = [(d, w) for v in udyam for d, w in ((v.get("commenced_on"), "business began"), (v.get("incorporated_on"), "the enterprise was formed")) if d]
    if pl and began:
        first, why = max(began)
        if first > pl["previous_year_ended"]:
            out.append(Finding("younger_than_accounts", False, f"by the Udyam certificate {why} on {first}, after the earlier year of the accounts ended ({pl['previous_year_ended']})", "DB-BL-003"))
    for v in udyam:
        on, made = v.get("registered_on"), v.get("incorporated_on")
        if on and made and on < made:
            out.append(Finding("udyam_dates", False, f"the Udyam registration ({on}) is before the enterprise was formed ({made})", "DB-BL-003"))
        size = v.get("enterprise_type")
        if size and pl and (t := _sales(pl, "amount")) is not None:
            if t > SIZE_LIMIT[size]:
                out.append(Finding("size_differs", False, f"the Udyam certificate says {size}, but turnover of {_rs(t)} is over that size's limit of {_rs(SIZE_LIMIT[size])} (exports are left out of the limit)", "DB-BL-014"))
            else:
                out.append(Finding("size_agrees", True, f"turnover is within the limit for a {size} enterprise (investment is not checked)", "DB-BL-014"))

def compare(papers: list[Paper], today: datetime.date | None = None) -> list[Finding]:
    """Every difference between the documents, and what agrees or could not be compared. Empty when none is a business document."""
    if not any(p.kind in BUSINESS for p in papers):
        return []
    papers, out = [p for p in papers if p.kind in BUSINESS + ("itr",)], []
    for k in sorted({p.kind for p in papers if not p.read}):
        out.append(Finding("not_read", False, f"a {NAME[k]} could not be read, so nothing on it is compared: type it in", "DB-BL-002"))
    pl, returns = None, [p.values for p in papers if p.kind == "itr"]
    if any(p.kind in BUSINESS[:3] for p in papers):
        pl, returns = _statements(papers, out)
    _numbers(papers, out)
    _same_borrower(papers, out)
    _certificates(papers, pl, returns, today or datetime.date.today(), out)
    return sorted(out, key=lambda f: {False: 0, None: 1, True: 2}[f.ok])

def refers(findings: list[Finding]) -> bool:
    return any(f.ok is False for f in findings)
