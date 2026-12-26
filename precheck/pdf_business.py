# Reading a business borrower's documents by fixed rules, no model (ADR-031): profit and loss account, balance sheet, computation of
# income, GST registration certificate (Form GST REG-06) and Udyam registration certificate, from a digital page's own text.
#
# Same manners as precheck/pdf_text.py: this module gives the text as printed, the converters make values (appraisal/financials.py for
# the three statements, certificate_values here), and anything not clearly one value is blank. A statement whose lines don't add up
# gives no figure at all, only the reason.
#
# Identity: the PAN, the GST and Udyam numbers and every name stay in memory. They are checked and compared, never kept, never given in
# an answer, never sent to a model from a digital page. Social category, gender and disability are printed on a Udyam certificate;
# no rule here looks for them and they are blacked out with the rest (DB-BL-016).
#
# business-text-v1 read 135 of 211 values right on held-out set 1, none wrong. v2 learnt from that set: labels over two lines, a cost of
# goods worked out inside the account, a capital account on its own page, drawings in brackets, "Rs. P." over a column. v2 read 186 of
# 220 right on set 2, none wrong. v3 learnt from that: roman numerals before a label, a colon in a column of its own, a year printed
# beside the enterprise type. v3 read 121 of 173 right on set 3, none wrong. v4 learnt from that: serial numbers in a column of their own,
# a dash between label and value, classification years in columns, a firm's name inside the title. v4 read 134 of 182 right on set 4, none
# wrong, and could not say what one scanned account was. v5 changes one thing, how a page is recognised: a title that comes in two pieces.
# No rule that reads a value has learnt from set 4, so the values left blank there are still blank.
# The model's run on set 4 then showed two faults in how its copies are made into values: a heading with words round its date gave no year,
# and two pages that print one thing in two ways were taken to disagree. v6 mends both (heading_year, join), and
# learns one wording from set 4: "Income chargeable under the head Business". v6 read 126 of 182 right on set 5,
# none wrong, and five accounts over two pages were not put together. v7 learnt from that: a page that holds one side of an account, a side's
# name in the line of the years ("Capital and Liabilities"), "Valid from" and "Valid upto" on lines of their own. v7
# read every value of set 6 it was given, but knew no page of a computation over two pages. v8 changes how a page is
# recognised, and leaves the heading "Income from Other Sources" uncovered at the top of a page;
# no rule that reads a value has learnt from set 6.
# Change a rule = change BUSINESS_RULES_VERSION, and a new set of layouts is needed for a score that counts (business_pdfs/RESULTS.md).
import re
from dataclasses import dataclass, field

from appraisal import financials as FN
from appraisal.readers import CERTIFICATE_FIELDS
from precheck import slip_text as T
from precheck.pdf_text import AY, DATE, FORM, PAN, Cell, _is_money, _strip, _unnumbered, day, heads, lines, norm
from precheck.pdfs import Page

BUSINESS_RULES_VERSION = "business-text-v8"
STATEMENTS = ("profit_and_loss", "balance_sheet", "computation")
CERTIFICATES = ("gst_certificate", "udyam_certificate")
KINDS = STATEMENTS + CERTIFICATES
FIELDS = FN.FIELDS | CERTIFICATE_FIELDS

# ------------------------------------------------------------------ registration numbers
_36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN = re.compile(r"(?<![A-Z0-9])\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z](?![A-Z0-9])")
_GSTIN_LIKE = re.compile(r"(?<![A-Z0-9])\d{2}[A-Z0-9]{12,14}(?![A-Z0-9])")
UDYAM = re.compile(r"\bUDYAM-[A-Z]{2}-\d{2}-\d{7}(?!\d)")
_UDYAM_LIKE = re.compile(r"\bUDYAM-[A-Z0-9][A-Z0-9-]*", re.I)
STATES = {f"{n:02d}" for n in range(1, 39)} | {"97", "99"}     # the GST state codes; 97 other territory, 99 centre

def gstin_check(s: str) -> str:
    """The 15th character of a GST number, worked out from the first 14."""
    t = 0
    for i, c in enumerate(s[:14]):
        p = _36.index(c) * (1 + i % 2)
        t += p // 36 + p % 36
    return _36[-t % 36]

def gstin_state(found: set[str], like: bool) -> str:
    """ok | fails | malformed | several | missing."""
    if len(found) > 1:
        return "several"
    if not found:
        return "malformed" if like else "missing"
    g = next(iter(found))
    return "ok" if g[:2] in STATES and gstin_check(g) == g[14] else "fails"

# ------------------------------------------------------------------ which of the five a page is
_TITLE = {"profit_and_loss": re.compile(r"(trading[, ]+(and |& ?)?)?(profit\s*(and|&)\s*loss|income\s*(and|&)\s*expenditure)(\s+(account|a/c|statement))?\b|statement\s+of\s+profit\s*(and|&)\s*loss", re.I),
          "balance_sheet": re.compile(r"balance\s*sheet|statement\s+of\s+assets\s*(and|&)\s*liabilities|(proprietor'?s?\s+)?capital\s+account\b", re.I),
          "computation": re.compile(r"(computation|statement|calculation)\s+of\s+((total|taxable|gross)\s+)*income|income\s+computation", re.I)}
_SEEN = {"profit_and_loss": (r"\b(sales|turnover|receipts|revenue)\b", r"\bdepreciation\b", r"\b(purchases|opening stock|cost of)\b", r"\bnet profit|profit for the year", r"\b(salar|rent\b|wages)"),
         "balance_sheet": (r"\bcapital\b", r"\b(creditors|payables?)\b", r"\b(debtors|receivables?)\b", r"\bfixed assets|property, plant", r"\bloans?\b", r"\bdrawings\b"),
         "computation": (r"profit.{0,20}(as )?per (the )?(profit|p ?&|books)", r"gross total income", r"(disallow|inadmissible|added back|as per books|considered separately|debited to)")}
_GST_TITLE = re.compile(r"form\s+gst\s+reg\s*-?\s*0?6|goods\s+and\s+services\s+tax.*regist|gst\s+registration\s+certificate", re.I | re.S)
_UDYAM_TITLE = re.compile(r"udyam\s+registration\s+(certificate|number)", re.I)

def _text(ls) -> str:
    return "\n".join(" ".join(c.text for c in ln) for ln in ls)

def kind_of(page: Page, ls=None) -> str | None:
    """One of the five, or None: not one of them, or the rules can't tell. A page that carries two of them is None."""
    ls = ls or lines(page)
    text = _text(ls)
    if heads(ls):
        return None                                    # a bank statement's table
    gst = bool(_GST_TITLE.search(text)) or bool(re.search(r"annexure\s*[-–]?\s*[AB]\b", text, re.I) and re.search(r"\bGSTIN\b", text))
    if gst and not re.search(r"\bGSTR|return\s+of\s+outward", text, re.I):
        return "gst_certificate"
    if _UDYAM_TITLE.search(text) and re.search(r"(type|name)\s+of\s+(the\s+)?enterprise|enterprise\s+(type|name)|major\s+activity", text, re.I):
        return "udyam_certificate"
    if FORM.search(text) or re.search(r"acknowledge?ment", text, re.I):
        return None                                    # a return, or its own computation: precheck/pdf_text.py reads it
    top = [_unnumbered(c).text for ln in ls for c in ln if c.top < page.height * .3 and not any(_is_money(d.text) for d in ln if d is not c)]
    top += [" ".join(c.text for c in ln) for ln in ls if len(ln) > 1 and ln[0].top < page.height * .3 and not any(_is_money(c.text) for c in ln)]
    top = [t for t in top if not re.search(r"\bper\b", t, re.I)]          # 'Net profit as per Profit & Loss A/c' names another document
    columns, got = any(_year_line(ln) for ln in ls), []
    for k in STATEMENTS:
        # one page can hold half of an account or of a computation and no more; one that speaks of a salary, or of turnover as the
        # page that comes with a return does, must show more
        need = (3 if re.search(r"\bsalar(y|ies)\b|\bturnover\b|gross receipts", text, re.I) else 1) if k == "computation" else 1 if columns else 2
        if any(_TITLE[k].search(t) for t in top) and sum(bool(re.search(p, text, re.I)) for p in _SEEN[k]) >= need:
            got.append(k)
    return got[0] if len(got) == 1 else None

# ------------------------------------------------------------------ whose it is: in memory only
_NAMED = re.compile(r"(legal |trade |business |firm |enterprise )?name( of (the )?(enterprise|business|firm|assessee|proprietor|taxpayer|unit|concern))?( if( any)?)?|(name of )?(the )?(assessee|proprietor|proprietrix)|prop")
_NOT_NAME = re.compile(r"\b(tax|pan|gstin|address|road|street|floor|page|annexure|certificate|government|ministry|rupees|lakhs?|account|a/c|statement|sheet|income|year|assessment|particulars|specimen -|not a real|chartered|udin|note|partner|membership|officer|designation|status|name of|proprietor of|assessee|previous|individual|huf|resident|profits?|gains|total|computation|schedule|description|expenses?|assets|liabilities)\b|\d", re.I)

def person(s: str) -> str | None:
    """A name as it is compared: 'M/s. Sample Traders (Prop.)' -> 'SAMPLE TRADERS'."""
    s = re.sub(r"\([^)]*\)", " ", s.upper())
    s = re.sub(r"^\s*(PROP(RIETOR|RIETRIX)?\.?\s*:?|M/S\.?|MESSRS\.?|SHRI|SMT\.?|MRS?\.?|MS\.?)\s+", "", s)
    s = re.sub(r"\bPVT\b", "PRIVATE", re.sub(r"\bLTD\b", "LIMITED", s))
    s = " ".join(re.sub(r"[^A-Z0-9& ]", " ", s).split())
    return s if len(s) > 3 and re.search(r"[A-Z]{3}", s) else None

def _name(s: str) -> str | None:
    """person(), unless the words are a form's and not somebody's name."""
    s = re.sub(r"\([^)]*\)?|" + PAN.pattern, " ", s)
    return None if _NOT_NAME.search(s) or _NAMED.fullmatch(norm(s)) else person(s)

@dataclass
class Ids:
    """Whose the document is. Compared, never kept."""
    pan: str | None = None
    names: set = field(default_factory=set)
    number: str | None = None                          # a certificate's own number: ok | fails | malformed | several | missing

def ids(page: Page, kind: str) -> Ids:
    ls = lines(page)
    text = _text(ls).upper()
    names = set()
    for i, ln in enumerate(ls):
        for k, c in enumerate(ln):
            label, value = _label_value(ln, k, ls[i + 1] if i + 1 < len(ls) else [])
            if label and _NAMED.fullmatch(label) and (kind != "gst_certificate" or re.match(r"legal|trade", label)) and value and (n := _name(value.text)) and not _is_known(value.text):
                names.add(n)
    if kind in STATEMENTS:
        t = _first_figure(ls)
        for ln in ls[:t]:
            for c in ln:
                names |= {n for s in re.split(r"\s*;\s*|\s*(?:[,(]\s*prop(?:rietor|rietrix)?\b\.?\s*:?|\bproprietor\s*:|\bprop\.?\s*:)\s*", _of(c.text) or c.text, flags=re.I)
                          if not _head_word(s) and ":" not in s and (n := _name(s))}
    if kind == "gst_certificate":
        found = set(GSTIN.findall(text))
        pans = {g[2:12] for g in found}
        return Ids(next(iter(pans)) if len(pans) == 1 else None, names, gstin_state(found, bool(_GSTIN_LIKE.search(text))))
    pans = set(PAN.findall(text))
    number = None
    if kind == "udyam_certificate":
        like, good = {x.upper() for x in _UDYAM_LIKE.findall(text)}, set(UDYAM.findall(text))
        number = "several" if len(good) > 1 else "ok" if good and like == good else "malformed" if like else "missing"
    return Ids(next(iter(pans)) if len(pans) == 1 else None, names, number)

def _of(s: str) -> str | None:
    """The name inside a title: 'Balance Sheet of Sample Traders as at 31 March 2026'."""
    m = re.search(r"\b(?i:of|for)\s+((?:(?i:m/s)\.?\s+)?[A-Z][\w&.' -]{3,60}?)\s*(?:\b(?:for the|as at|as on)\b|$)", s)
    return m[1] if m and any(t.search(s) for t in _TITLE.values()) and not re.search(r"profit|assets|income", m[1], re.I) else None

def year_of(page: Page, kind: str) -> str | None:
    """What tells two documents of one kind apart: the accounts' year, a computation's assessment year."""
    if kind == "computation":
        got = {T.assessment_year(m[1]) for m in AY.finditer(re.sub(r"\s:\s", " ", _text(lines(page))))}
        return next(iter(got)) if len(got) == 1 else None
    cols = next((c for ln in lines(page) if (c := _year_line(ln))), None) if kind in STATEMENTS else None
    return max(c.year for c in cols) if cols else None

def begins(page: Page, kind: str) -> bool:
    """The first page of a certificate, not its annexure."""
    text = _text(lines(page))
    return kind in CERTIFICATES and bool((_GST_TITLE if kind == "gst_certificate" else _UDYAM_TITLE).search(text)) and not re.search(r"^\s*annexure", text, re.I | re.M)

# ------------------------------------------------------------------ the year columns of a statement
_FY = r"(?:F\.?\s?Y\.?\s*:?\s*)?(20\d\d)\s*[-–]\s*(?:20)?(\d\d)(?!\d)"
_YEAR = re.compile(rf"({DATE}|\d{{1,2}}(?:st|nd|rd|th)\s+{T._NAME},?\s+20\d\d|{T._NAME}\s+\d{{1,2}},?\s+20\d\d)|{_FY}", re.I)

def _year(m: re.Match) -> str | None:
    s = m[0]
    if m[1]:
        if x := re.fullmatch(rf"{T._NAME}\s+(\d{{1,2}}),?\s+(20\d\d)", s, re.I):
            s = f"{x[2]} {x[1]} {x[3]}"
        return day(s.replace(",", " ").replace("  ", " "))
    f = re.search(r"(20\d\d)\s*[-–]\s*(?:20)?(\d\d)", s)
    return f"{int(f[1]) + 1}-03-31" if (int(f[1]) + 1) % 100 == int(f[2]) else None

@dataclass
class Col:
    x0: float
    x1: float
    year: str

def _year_line(ln: list[Cell]) -> list[Col] | None:
    """The columns, if this line heads a table with a column for each year (four when two sides stand next to each other)."""
    ws = [w for c in ln for w in c.words]
    text, at = "", []
    for w in ws:
        at.append(len(text)); text += w.text + " "
    if any(_YEAR.search(c.text) and re.search(r"\b(and|with|compared|between)\b", c.text, re.I) for c in ln):
        return None                                    # a sentence that names two years, not two columns
    cols = []
    for m in _YEAR.finditer(text):
        y = _year(m)
        inside = [w for w, a in zip(ws, at) if a < m.end() and a + len(w.text) > m.start()]
        if y and inside:
            cols.append(Col(inside[0].x0, inside[-1].x1, y))
    return cols if len(cols) in (2, 4) and len({c.year for c in cols}) == 2 and (len(cols) == 2 or cols[0].year == cols[2].year and cols[1].year == cols[3].year) else None

@dataclass
class Item:
    label: str
    amounts: dict                                      # year -> as printed
    page: int
    box: tuple
    side: int = 0                                      # 0 the left or only side, 1 the right side

_AMOUNT = re.compile(r"[-(]?\d[\d,]*(\.\d{1,2})?\)?|[-–—]+|nil", re.I)
_MONEY_SIGN = re.compile(r"rs\.?|inr|₹", re.I)

_SIDE = re.compile(r"((capital|equity|funds|income|expenses?|expenditure|revenue|assets|liabilities|and) ?)+")

def _side_items(ln: list[Cell], cols: list[Col], lo: float, hi: float, page: int, side: int) -> Item | None:
    ws = [w for c in ln for w in c.words if lo <= w.x0 < hi]
    if not ws:
        return None
    got, rest = {}, []
    first = min(c.x0 for c in cols)
    for w in reversed(ws):                             # from the right: 'due within 12 months' can end where a column begins
        gap = lambda c: min(abs(c.x1 - w.x1), abs(c.x0 - w.x0), abs((c.x0 + c.x1) - (w.x0 + w.x1)) / 2)
        c = min(cols, key=gap)
        if _AMOUNT.fullmatch(w.text) and w.x1 > first - 6 and gap(c) < 22 and c.year not in got:
            got[c.year] = w.text
        elif not (_MONEY_SIGN.fullmatch(w.text) and w.x1 > first - 25):
            rest.insert(0, w)
    if got:                                            # a schedule or note number stands between the label and the figures
        while len(rest) > 1 and re.fullmatch(r"\(?[\dA-Z]{1,2}\)?", rest[-1].text) and rest[-1].x0 - rest[-2].x1 > 10:
            rest.pop()
    if len(rest) > 1 and re.fullmatch(r"\(?[IVX]{1,4}[.)]?", rest[0].text):
        rest.pop(0)                                    # 'IV  Expenses'
    b = rest or ws
    return Item(" ".join(w.text for w in rest).strip(" :"), got, page, (page, b[0].x0, min(w.top for w in ws), ws[-1].x1, max(w.bottom for w in ws)), side)

def _first_figure(ls) -> int:
    """The number of the line where the statement's table begins."""
    for i, ln in enumerate(ls):
        if _year_line(ln):
            return i
    return next((i for i, ln in enumerate(ls) if len(ln) > 1 and any(re.search(r"\d[\d,]{3,}|\d\.\d\d$", c.text) and _is_money(c.text) for c in ln[1:])), len(ls))

_SIGNED = re.compile(r"chartered\s+accountants?|as\s+per\s+our\s+(\w+\s+)?report|\bmembership\s+no|\bUDIN\b|^\s*for\s+(m/s\.?\s+)?[A-Z]", re.I)

def _foot(ls, start: int) -> int:
    """The number of the line where the signatures begin, under the last table."""
    last = max((i for i, ln in enumerate(ls) if _year_line(ln)), default=start)
    return next((i for i in range(max(start, last), len(ls)) if any(_SIGNED.search(c.text) for c in ls[i])), len(ls))

_PAGE_NO = re.compile(r"\s*(page\s*(no\.?)?\s*:?\s*)?\d{1,3}\s*(of|/)\s*\d{1,3}\s*|\s*page\s*(no\.?)?\s*:?\s*\d{1,3}\s*", re.I)
_LOWER = re.compile(r"^[(a-z]")

def items(pages: list[Page]) -> tuple[list[Item], list[Col]]:
    """Every line of the table with its figures by year, the left side of every page first. Headings come with no figures."""
    cols, out, years = None, [], None
    for p in pages:
        ls = lines(p)
        i0, here = next(((i, c) for i, ln in enumerate(ls) if (c := _year_line(ln))), (-1, None))
        if here:
            if years and {c.year for c in here} != years:
                return [], []                          # another pair of years on a later page: not one statement
            cols, years = here, {c.year for c in here}
        ls = [[] if all(_PAGE_NO.fullmatch(c.text) for c in ln) else ln for ln in ls[:_foot(ls, i0 + 1)]]
        if not cols:
            continue
        if here and out:
            out.append(Item("", {}, p.n, (p.n, 0, 0, 0, 0), -1))                    # a table of its own, or the last one carried on
        def sides(cols, body):
            if len(cols) == 2:
                return [(cols, 0, 1e9, 0)]
            cut = min((w.x0 for ln in body for c in ln for w in c.words if re.search(r"[A-Za-z]{2}", w.text) and cols[1].x1 < w.x0 < cols[2].x0
                       and not _MONEY_SIGN.fullmatch(w.text)), default=(cols[1].x1 + cols[2].x0) / 2)
            return [(cols[:2], 0, cut - 1, 0), (cols[2:], cut - 1, 1e9, 1)]
        start = i0 + 1 if here else 0
        # a second heading further down starts a table of its own, such as the capital account under the balance sheet
        starts = [start] + [i for i in range(start, len(ls)) if _year_line(ls[i])]
        for n, s in enumerate(starts):
            e = starts[n + 1] if n + 1 < len(starts) else len(ls)
            if n:
                cols = _year_line(ls[s]); s += 1
                if {c.year for c in cols} != years:
                    return [], []
            for cs, lo, hi, side in sides(cols, ls[s:e]):
                if n and side == 0:
                    out.append(Item("", {}, p.n, (p.n, 0, 0, 0, 0), -1))        # a new table
                side_out: list[Item] = []
                if (n or here) and (t := [c for c in ls[s - 1] if lo <= c.x0 < hi and not _YEAR.search(c.text) and _SIDE.fullmatch(norm(c.text))]):
                    side_out.append(Item(t[0].text, {}, p.n, t[0].box, side))         # the side's name, in the line of the years
                for ln in ls[s:e]:
                    it = _side_items(ln, cs, lo, hi, p.n, side)
                    if it is None:
                        continue
                    last = side_out[-1] if side_out else None
                    if last and not it.amounts and last.amounts and _LOWER.match(it.label) and it.box[2] - last.box[4] < 8:
                        last.label += " " + it.label; continue                      # the rest of a long label, under it
                    if last and it.amounts and not last.amounts and _LOWER.match(it.label) and it.box[2] - last.box[4] < 8:
                        it.label = last.label + " " + it.label; side_out.pop()
                    side_out.append(it)
                out += side_out
    return out, cols or []

# ------------------------------------------------------------------ profit and loss account, balance sheet
_TOTAL = re.compile(r"((grand|sub) )?totals?\b.*|(to |by |add |less )?gross (profit|loss)\b.*|cost of (goods sold|sales)|(profit|surplus) before (interest|depreciation).*|ebitda|operating profit")
_NET = re.compile(r"(to |by )?(net (profit|surplus)|(net )?profit (for the (year|period)|before tax)|(excess|surplus) of income over expenditure)\b.*")
_LOSS = re.compile(r"(to |by )?net loss\b.*")
_INCOME = re.compile(r"\b(income|revenue|receipts|credits?|cr)\b")
_EXPENSE = re.compile(r"\b(expenses?|expenditure|payments|costs?|debits?|dr)\b")
_CLOSING_STOCK = re.compile(r"(to |by |less |add )?closing (stock|inventory)\b.*")
_OPENING = re.compile(r"(to |by )?(opening (balance|capital)|(balance|capital) (b f|b d|brought forward|brought down|as per last.*|at the beginning.*)|(as )?per last (balance sheet|year))\b.*")
_CLOSE = re.compile(r"(to |by )?(closing (balance|capital)|balance (c f|c d|carried\b.*|transferred to.*|at the end.*|as per balance sheet))\b.*")
_PROFIT_IN = re.compile(r"(to |by |add )?(net profit|profit (for the year|transferred|as per|from)|share of profit)\b.*")
_DRAWINGS = re.compile(r"(to |by |less )?(drawings|withdrawals?)\b.*")
_ASSETS = re.compile(r"\bassets\b|\bapplications? of funds\b")
_LIABS = re.compile(r"liabilit|\bsources of funds\b|\bcapital\b|\bequity\b|\bloan funds\b")
_UNIT = re.compile(r"[^\n]{0,30}\b(?:in|amounts?|figures?)\b[^\n]{0,20}(?:\b(?:lakhs?|lacs?|thousands?|crores?|rupees?|rs|inr)\b|₹|'?000)[^\n]{0,20}|[(₹]\s*(?:rs\.?|₹|inr)?\s*(?:in\s+)?(?:lakhs?|lacs?|thousands?|crores?|rs\.?|rupees)\s*\)", re.I)

@dataclass
class BusinessRead:
    """printed: as printed, for the converters the model reader uses too. problems: why it doesn't add up."""
    printed: dict
    where: dict
    notes: list[str] = field(default_factory=list)

def _unit(pages) -> str | None:
    """The words that say what the amounts are in: one unit, wherever and however often it is printed."""
    got, column = {}, {}
    for p in pages:
        for ln in lines(p):
            for c in ln:
                if re.fullmatch(r"\(?\s*(rs\.?|₹|inr|rupees)(\s*p\.?)?\s*\)?", c.text, re.I):
                    column.setdefault("rupees", c.text)                             # over a column of figures; anything said in words wins
                for m in _UNIT.finditer(c.text):
                    if u := FN.unit(m[0]):
                        got.setdefault(u, m[0].strip())
    got = got or column
    return next(iter(got.values())) if len(got) == 1 else None

_FIRM = re.compile(r"&|\b(associates|and co|co|company|llp|chartered)\b", re.I)
_CA = re.compile(r"chartered\s+accountants?", re.I)

def _signed(pages) -> tuple[str, tuple] | None:
    """The accountant who signed: 'For Example & Co.' with 'Chartered Accountants' beside it or under it."""
    got = {}
    for p in pages:
        ls = lines(p)
        for i, ln in enumerate(ls):
            for c in ln:
                if not _CA.search(c.text):
                    continue
                own = re.sub(r"^\s*(for\s+|M/s\.?\s+)+", "", _CA.split(c.text)[0], flags=re.I).strip(" ,-")
                own = re.sub(r"^(prepared|certified|audited|signed)( by)?\s*:?\s*", "", own, flags=re.I)
                if own:
                    got.setdefault(norm(own), (own, c.box)); continue
                up = [d for d in (ls[i - 1] if i else []) if min(d.x1, c.x1) > max(d.x0, c.x0)]
                if len(up) == 1 and (m := re.match(r"\s*for\s+(?:M/s\.?\s+)?(.{3,80})", up[0].text, re.I)):
                    got.setdefault(norm(m[1]), (m[1].strip(" ,"), up[0].box))
                elif len(up) == 1 and _FIRM.search(up[0].text) and not re.search(r"\d", up[0].text) and c.top - up[0].bottom < c.bottom - c.top:
                    got.setdefault(norm(up[0].text), (up[0].text.strip(" ,"), up[0].box))
    return next(iter(got.values())) if len(got) == 1 else None

def _amounts(it: Item, years) -> dict:
    return {"amount": it.amounts.get(years[0], "-"), "previous": it.amounts.get(years[1], "-")}

def _start(pages, kind) -> tuple[dict, dict, list[Item], tuple]:
    its, cols = items(pages)
    printed, where = dict.fromkeys(FN.FIELDS[kind]), {}
    printed["unit"] = _unit(pages)
    if s := _signed(pages):
        printed["certified_by"], where["certified_by"] = s
    years = tuple(sorted({c.year for c in cols}, reverse=True))
    if years:
        printed["year_ended"], printed["previous_year_ended"] = years
    return printed, where, its, years

def _tie(kind: str, printed: dict, where: dict, notes: list[str], keep: tuple) -> BusinessRead:
    """Figures only if the statement adds up; else every figure is blank and the reason is a note."""
    v = FN.CONVERT[kind](printed)
    if why := {"profit_and_loss": FN.profit_and_loss_problems, "balance_sheet": FN.balance_sheet_problems, "computation": FN.computation_problems}[kind](v):
        notes.append("does_not_add_up: " + "; ".join(why))
        printed = {k: x if k in keep else None for k, x in printed.items()}
        where = {k: x for k, x in where.items() if k in keep}
    return BusinessRead(printed, where, notes)

def profit_and_loss(pages: list[Page]) -> BusinessRead:
    printed, where, its, years = _start(pages, "profit_and_loss")
    rows, net, notes = {"income": [], "expenses": []}, [], []
    two = any(it.side == 1 for it in its)
    heading = {s: " ".join(norm(it.label) for it in its if it.side == s and not it.amounts) for s in (0, 1)}
    to = {s: sum(bool(re.match(r"to\s", it.label, re.I)) for it in its if it.side == s) for s in (0, 1)}
    left = "expenses"
    if two and not to[0] and (to[1] or _INCOME.search(heading[0]) and not _EXPENSE.search(heading[0])):
        left = "income"
    now, done = "income", False
    for it in its:
        n = norm(it.label)
        if two and it.side in (0, 1):
            now = left if it.side == 0 else {"income": "expenses", "expenses": "income"}[left]
        elif not it.amounts:
            if _EXPENSE.search(n):
                now = "expenses"
            elif _INCOME.search(n):
                now = "income"
        elif re.match(r"(add )?gross profit\b", n):
            now = "income"                             # what follows is added to it, until expenses are named
        if not it.amounts or not n or _TOTAL.fullmatch(n) or done and not two:
            continue
        if _LOSS.fullmatch(n):
            notes.append("net_loss"); continue
        if _NET.fullmatch(n):
            net.append(it); done = True; continue
        side = "income" if _CLOSING_STOCK.fullmatch(n) or not two and re.match(r"add\b", n) else "expenses" if not two and re.match(r"less\b", n) else now
        rows[side].append({"label": it.label} | _amounts(it, years)); where.setdefault(side, it.box)
    if its:
        printed |= rows
    if len({tuple(sorted(i.amounts.items())) for i in net}) == 1:
        a = _amounts(net[0], years)
        printed["net_profit"], printed["net_profit_previous"], where["net_profit"] = a["amount"], a["previous"], net[0].box
    return _tie("profit_and_loss", printed, where, notes, FN.HEAD)

def balance_sheet(pages: list[Page]) -> BusinessRead:
    printed, where, its, years = _start(pages, "balance_sheet")
    rows, cap, close, notes = {"liabilities": [], "assets": []}, {}, [], []
    now, schedule = "liabilities", False
    swap = False
    if any(it.side == 1 for it in its):
        first = {s: next((norm(it.label) for it in its if it.side == s and it.amounts), "") for s in (0, 1)}
        swap = FN.name_of(first[0], FN.ASSETS) is not None and FN.name_of(first[1], FN.LIABILITIES) is not None
    for it in its:
        n = norm(it.label)
        if it.side == -1:
            schedule = True; continue
        hit = next((k for k, x in (("opening_capital", _OPENING), ("profit_to_capital", _PROFIT_IN), ("drawings", _DRAWINGS)) if x.fullmatch(n)), None)
        if not it.amounts:
            if re.search(r"\bcapital account\b", n):
                now = "liabilities"
            elif _ASSETS.search(n):
                now, schedule = "assets", False
            elif _LIABS.search(n):
                now, schedule = "liabilities", False
            continue
        if hit:
            cap.setdefault(hit, []).append(it); continue
        if _CLOSE.fullmatch(n):
            close.append(it); continue
        if not n or _TOTAL.fullmatch(n):
            continue
        if any(x.side == 1 for x in its) and not schedule:
            now = ("assets" if it.side else "liabilities") if not swap else ("liabilities" if it.side else "assets")
        if schedule and re.search(r"\bcapital\b", n) and any(FN.name_of(r["label"], FN.LIABILITIES) == "capital" for r in rows["liabilities"]):
            continue                                   # the schedule's own closing line
        rows[now].append({"label": it.label} | _amounts(it, years)); where.setdefault(now, it.box)
    if close and not any(FN.name_of(r["label"], FN.LIABILITIES) == "capital" for r in rows["liabilities"]):
        rows["liabilities"].insert(0, {"label": "Capital account"} | _amounts(close[0], years))
    if its:
        printed |= rows
    for k, found in cap.items():
        if len({tuple(sorted(i.amounts.items())) for i in found}) == 1:
            a = _amounts(found[0], years)
            printed[k], printed[k + "_previous"], where[k] = a["amount"], a["previous"], found[0].box
    return _tie("balance_sheet", printed, where, notes, FN.HEAD)

# ------------------------------------------------------------------ computation of income
_BOOKS = re.compile(r"(net )?(profits?|surplus)\b.*\b(as )?per\b.*|net profit( before tax)?")
_BUSINESS = re.compile(r"(taxable |net )?((income|profits?|profits? and gains) (from|of|under)( the)?( head)?( profits? and gains (of|from))? ?business( ?(or|and) ?profession)?|business income|income chargeable under( the)? head( profits? and gains (of|from))? ?business)\b.*")
_GTI = re.compile(r"gross total income\b.*")
_VIA = re.compile(r"(total )?(less )?(total )?(deductions?\b.*|chapter vi ?a\b.*|(u s |section )?80[a-z]+\b.*)")
_TI = re.compile(r"((total|taxable|net taxable) income|total taxable income|(total )?income rounded|rounded off)\b.*")
_OTHER = re.compile(r"(add )?income from other sources?")

def _plain(pages) -> list[Item]:
    """Lines of label and amount; of two amounts on a line, the inner column's is the line's own."""
    out = []
    for p in pages:
        for ln in lines(p):
            k = next((i for i, c in enumerate(ln) if i and (s := _strip(c)) and _AMOUNT.fullmatch(s.text) and c.x1 > p.width * .45), None)
            cells = [_unnumbered(c) for c in (ln[:k] if k else ln)]
            if len(cells) > 1 and re.fullmatch(r"\(?(\d{1,2}|[a-z]|[ivx]{1,4})\)?[.)]?", cells[0].text, re.I):
                cells.pop(0)                           # a serial number in a column of its own
            label = " ".join(c.text for c in cells).strip()
            out.append(Item(label, {"": _strip(ln[k]).text} if k else {}, p.n, ln[0].box[:3] + (ln[-1].x1, ln[0].bottom)))
    return out

def computation(pages: list[Page]) -> BusinessRead:
    printed, where, notes = dict.fromkeys(FN.FIELDS["computation"]), {}, []
    ls = [ln for p in pages for ln in lines(p)]
    text = _text(ls)
    ays = {T.assessment_year(m[1]): m[1] for m in AY.finditer(re.sub(r"\s:\s", " ", text))}
    if len(ays) == 1 and None not in ays:
        printed["assessment_year"] = "A.Y. " + next(iter(ays.values()))
    if re.search(r"tax\s+year", text, re.I):
        notes.append("tax_year_label")
    rows, at, mode, parts = {"added": [], "deducted": [], "other_income": []}, "start", "added", []
    for it in _plain(pages):
        n = norm(re.sub(r"^\(?[ivx]+\)\s+", "", it.label, flags=re.I))
        a = it.amounts.get("")
        if re.match(r"add\b", n): mode = "added"
        elif re.match(r"less\b", n): mode = "deducted"
        if a is None or not n:
            continue
        def take(k):
            printed[k] = a; where[k] = it.box
        if at == "start":
            if _BOOKS.fullmatch(n):
                take("net_profit"); at = "business"; mode = "added"
        elif at == "business":
            if _BUSINESS.fullmatch(n):
                take("business_income"); at = "other"
            elif not re.match(r"(sub )?total\b", n):
                rows[mode].append({"label": it.label, "amount": a}); where.setdefault(mode, it.box)
        elif at == "other":
            if _GTI.fullmatch(n):
                take("gross_total_income"); at = "deductions"
            elif not re.match(r"(sub )?total\b", n):
                rows["other_income"].append({"label": it.label, "amount": a}); where.setdefault("other_income", it.box)
        elif at == "deductions":
            if _TI.fullmatch(n):
                take("total_income"); at = "end"
            elif _VIA.fullmatch(n):
                parts.append((n, a, it.box))
        elif at == "end" and "rounded" in n and _TI.fullmatch(n):
            take("total_income")
    total = [x for x in parts if re.match(r"(less )?total\b", x[0])] or parts
    if len(total) == 1:
        printed["deductions"], where["deductions"] = total[0][1:]
    elif not parts and at == "end":
        printed["deductions"] = "-"
    if at != "start":
        printed |= rows
        heads_ = [r for r in rows["other_income"] if _OTHER.fullmatch(norm(r["label"]))]
        b, g = FN.amount(printed["business_income"]), FN.amount(printed["gross_total_income"])
        if len(heads_) == 1 and len(rows["other_income"]) > 1 and None not in (b, g):      # the head's own total beside its lines
            rest = [r for r in rows["other_income"] if r is not heads_[0]]
            if sum(FN.amount(r["amount"]) or 0 for r in rest) == g - b:
                printed["other_income"] = rest
    return _tie("computation", printed, where, notes, ("assessment_year",))

# ------------------------------------------------------------------ certificates
_CONSTITUTION = (("proprietorship", r"\bpropriet(or|ary)"), ("llp", r"\blimited liability partnership|\bLLP\b"), ("partnership", r"\bpartnership\b"),
                 ("private_company", r"\bprivate limited|\bpvt"), ("public_company", r"\bpublic (limited|sector)"), ("huf", r"\bhindu undivided|\bHUF\b"),
                 ("society_or_trust", r"\b(society|trust|club)\b"))
_REG_TYPE = (("casual", r"\bcasual\b"), ("non_resident", r"\bnon[- ]?resident"), ("composition", r"\bcomposition\b"), ("input_service_distributor", r"\binput service"),
             ("tax_deductor", r"\btax deduct"), ("tax_collector", r"\btax collect"), ("sez", r"\bSEZ\b"), ("regular", r"\b(regular|normal)\b"))
_SIZE = re.compile(r"\b(micro|small|medium)\b", re.I)
_ACTIVITY = re.compile(r"\b(manufacturing|services?|trading)\b", re.I)
_NONE = re.compile(r"(not applicable|n\.?\s?/?\s?a\.?|-+|nil)", re.I)

def _word(table):
    def f(s):
        if not isinstance(s, str):
            return None
        for k, x in table:                             # in order: 'Limited Liability Partnership' before 'Partnership'
            if re.search(x, s, re.I):
                return k
        return None
    return f

def _one_of(x):
    def f(s):
        got = {m.lower() for m in x.findall(s)} if isinstance(s, str) else set()
        got = {"services" if g == "service" else g for g in got}
        return got.pop() if len(got) == 1 else None
    return f

def _fy(s) -> str | None:
    return T.assessment_year(s) if isinstance(s, str) and not re.search(r"assessment", s, re.I) else None

def _until(s) -> str | None:
    """A date, or 'none' where the certificate says there is no end date."""
    if not isinstance(s, str):
        return None
    s = re.sub(r"^\s*to\s*:?\s+", "", s, flags=re.I).strip()
    return "none" if _NONE.fullmatch(s) else day(s)

_CONVERT = {"constitution": _word(_CONSTITUTION), "registration_type": _word(_REG_TYPE), "liability_from": day, "valid_from": day, "valid_to": _until, "issued_on": day,
            "enterprise_type": _one_of(_SIZE), "classification_year": _fy, "major_activity": _one_of(_ACTIVITY),
            "incorporated_on": day, "commenced_on": day, "registered_on": day}

def certificate_values(kind: str, printed: dict) -> dict:
    return {f: _CONVERT[f](printed.get(f)) for f in CERTIFICATE_FIELDS[kind]}

_LABELS = {"constitution": re.compile(r"constitution( of( the)?)?( business)?"), "registration_type": re.compile(r"type of registration|registration type"),
           "liability_from": re.compile(r"date of liability|liability date"), "issued_on": re.compile(r"date of issue( of( the| this)?( registration)? certificate)?|issue date|certificate issued on"),
           "period": re.compile(r"((period|date) of )?validity( period)?|validity period"),
           "valid_from": re.compile(r"valid(ity)? from"), "valid_to": re.compile(r"valid(ity)? (up ?to|to|till)"),
           "enterprise_type": re.compile(r"(type of enterprise|enterprise type|enterprise category|category of enterprise)( as on.*)?"),
           "classification_year": re.compile(r"classification year|year of classification"),
           "major_activity": re.compile(r"(major|main) activity( of( the)? enterprise)?"),
           "incorporated_on": re.compile(r"date of incorporation( registration)?( of( the)? enterprise)?|incorporation date|incorporated on"),
           "commenced_on": re.compile(r"date of commencement( of)?( production)?( ?(business|or business))?|commencement date|commenced on"),
           "registered_on": re.compile(r"date of udyam registration|udyam registration date|registered on")}
_OTHERS = re.compile(r"(gstin|registration number|udyam registration number|legal name|trade name|name|address|principal|additional|particulars|details|designation|signature|office|jurisdiction|social|gender|"
                     r"specially|name of|official|flat|village|block|road|city|state|district|pin|mobile|email|national industry|nic|organisation|unit|dic|msme|date of|sno|s no|photo|resident|disclaimer|plot|classification)\b.*")

def _is_known(s: str) -> bool:
    n = norm(s)
    if re.search(r"\d|,\s*[A-Z][a-z]+.*,", re.sub(r"\bnic \d", "", n) + s.replace("Digit", "") if not n.startswith("nic") else ""):
        return False                                   # an address, or a value: a label carries no figures
    return any(x.fullmatch(n) for x in _LABELS.values()) or bool(_OTHERS.fullmatch(n))

def _label_value(ln: list[Cell], k: int, under: list[Cell]) -> tuple[str | None, Cell | None]:
    """The label this cell is, and its value: after the colon, else the next cell, else what stands under it."""
    c = _unnumbered(ln[k])
    ln = ln[:k + 1] + [d for d in ln[k + 1:] if _strip(d)]                           # a colon can have a column of its own
    m = re.search(r"\s*:\s*", c.text)
    if d := _dash(c):
        return norm(c.text[:d.start()]), Cell([w for w in c.words if w.x0 > _x_after(c, d.end())], c.page)
    if m and m.start() and m.end() < len(c.text):
        at, ws = 0, []
        for w in c.words:
            if at >= m.end() - 1 and w.text != ":":
                ws.append(w)
            at += len(w.text) + 1
        if ws:
            return norm(c.text[:m.start()]), Cell(ws, c.page)
    label = norm(c.text)
    if not re.search(r"[a-z]{3}", label):
        return None, None
    if k + 1 < len(ln) and (v := _strip(ln[k + 1])) and not _is_known(v.text):
        return label, v
    below = [d for d in under if min(c.x1, d.x1) > max(c.x0, d.x0)]
    if (k + 1 == len(ln) or _is_known(ln[k + 1].text)) and len(below) == 1 and below[0].top - c.bottom < 2 * (c.bottom - c.top) and not _is_known(below[0].text):
        return label, below[0]
    return label, None

# only a form's own words can be the second line of a label: a name printed under its label is not one
_LABEL_WORDS = re.compile(r"((any|if|place|of|the|business|registration|enterprise|certificate|principal|production|or|and|liability|validity|entrepreneur|issue|incorporation|commencement|approving|authority) ?)+")

def _rest(ls, i: int, c: Cell) -> Cell | None:
    """The second line of a label: alone at the label's own left edge, close under it."""
    c = _unnumbered(c)
    under = ls[i + 1] if i + 1 < len(ls) else []
    d = next((d for d in under if abs(d.x0 - c.x0) < 3), None)
    return d if d and len(under) == 1 and d.top - c.bottom < c.bottom - c.top and ":" not in c.text and _LABEL_WORDS.fullmatch(norm(d.text)) and _is_known(f"{c.text} {d.text}") else None

def _years_across(ln: list[Cell]) -> list[Cell]:
    """The years of a Udyam certificate's classification table when they stand side by side."""
    ys = [c for c in ln if re.fullmatch(r"20\d\d\s?[-–]\s?(20)?\d\d", c.text)]
    return ys if len(ys) > 1 else []

def _sizes_under(years: list[Cell], under: list[Cell]) -> list[tuple[Cell, Cell]]:
    """Each year with the size right under it; none if one year has no size of its own."""
    got = []
    for y in years:
        s = [c for c in under if re.fullmatch(r"micro|small|medium", c.text, re.I) and min(c.x1, y.x1) > max(c.x0, y.x0)]
        if len(s) != 1:
            return []
        got.append((y, s[0]))
    return got

def certificate(pages: list[Page], kind: str) -> BusinessRead:
    printed, where, seen = dict.fromkeys(CERTIFICATE_FIELDS[kind]), {}, {}
    ask = set(CERTIFICATE_FIELDS[kind])
    classed = []
    for p in pages:
        ls, across = lines(p), set()
        for i, ln in enumerate(ls):
            whole = " ".join(c.text for c in ln)
            box = (p.n, ln[0].x0, ln[0].top, ln[-1].x1, ln[0].bottom)
            if kind == "udyam_certificate" and (m := re.search(rf"\b(20\d\d\s?-\s?(?:20)?\d\d)\s+(micro|small|medium)\s+(?:{DATE})", whole, re.I)):
                classed.append((T.assessment_year(m[1]) or "", m[1], m[2], box)); continue
            if kind == "udyam_certificate" and (cols := _years_across(ln)):
                for y, size in _sizes_under(cols, ls[i + 1] if i + 1 < len(ls) else []):
                    classed.append((T.assessment_year(y.text) or "", y.text, size.text, box))
                across.add(i); across.add(i + 1); continue
            if i in across:
                continue
            for k, c in enumerate(ln):
                label, v = _label_value(ln, k, ls[i + 1] if i + 1 < len(ls) else [])
                if label and not any(x.fullmatch(label) for x in _LABELS.values()) and (more := _rest(ls, i, c)):      # a label printed over two lines
                    label = f"{label} {norm(more.text)}"
                if label and v is None and (m := re.fullmatch(rf"(.*?)\s*[-–]\s*({DATE})", c.text, re.I)):
                    label, v = norm(m[1]), Cell([w for w in c.words if w.x0 > _x_after(c, m.start(2) + 1)], c.page)
                    v = v if v.words and day(v.text) else None
                f = next((f for f, x in _LABELS.items() if label and x.fullmatch(label)), None)
                pair = False
                if f in ("period", "valid_from") and kind == "gst_certificate":
                    rest = " ".join([whole[whole.find(c.text):]] + ([" ".join(d.text for d in ls[i + 1])] if i + 1 < len(ls) and not _is_known(ls[i + 1][0].text) else []))
                    if m := re.search(rf"(?:from\s*:?\s*)?({DATE})\s*(?:[-–]|to|till|upto|valid to)\s*:?\s*(?:to\s*:?\s*)?({DATE}|not applicable|n\.?/?a\.?(?!\w)|nil|-)", rest, re.I):
                        seen.setdefault("valid_from", []).append((m[1], box)); seen.setdefault("valid_to", []).append((m[m.lastindex], box))
                        pair = True
                if f in ask and not pair and v is not None:
                    if f == "enterprise_type" and (m := re.search(r"\b20\d\d\s?-\s?(?:20)?\d\d\b", v.text)):
                        seen.setdefault("classification_year", []).append((m[0], v.box))
                    seen.setdefault(f, []).append((v.text, v.box))
    if classed:                                        # one line for each year: the latest year's class is the one in force
        last = max(classed)
        if len({c[2].lower() for c in classed if c[0] == last[0]}) == 1 and last[0]:
            printed["classification_year"], printed["enterprise_type"] = last[1], last[2]
            where["classification_year"] = where["enterprise_type"] = last[3]
    for f, got in seen.items():
        vals = {}
        for t, box in got:
            vals.setdefault(_CONVERT[f](t), (t, box))
        vals.pop(None, None)
        if len(vals) == 1 and printed[f] is None:
            printed[f], where[f] = next(iter(vals.values()))
    return BusinessRead(printed, where, [])

READ = {"profit_and_loss": profit_and_loss, "balance_sheet": balance_sheet, "computation": computation}

def read(kind: str, pages: list[Page]) -> BusinessRead:
    return READ[kind](pages) if kind in READ else certificate(pages, kind)

def heading_year(s) -> str | None:
    """The year a column's heading names, with whatever words stand round it: 'As at 31.03.2026', 'March 31, 2026', 'F.Y. 2025-26'. None if it
    names two, or an assessment or tax year, which is another year."""
    if not isinstance(s, str) or re.search(r"assessment|\ba\.?\s?y\b|tax\s+year", s, re.I):
        return None
    got = {_year(m) for m in _YEAR.finditer(s)}
    return next(iter(got)) if len(got) == 1 else None

def values(kind: str, printed: dict) -> dict:
    if kind in STATEMENTS:
        printed = printed | {f: heading_year(printed[f]) or printed[f] for f in ("year_ended", "previous_year_ended") if printed.get(f)}
    li = printed.get("liabilities")
    if kind == "balance_sheet" and isinstance(li, list) and all(isinstance(r, dict) for r in li):
        # a capital account worked out inside the balance sheet ends in a 'Closing balance' with no name of its own
        close = [r for r in li if _CLOSE.fullmatch(norm(str(r.get("label") or "")))]
        if len(close) == 1 and not any(FN.name_of(str(r.get("label") or ""), FN.LIABILITIES) == "capital" for r in li):
            printed = printed | {"liabilities": [r | {"label": "Capital account"} if r is close[0] else r for r in li]}
    return FN.CONVERT[kind](printed) if kind in STATEMENTS else certificate_values(kind, printed)

def join(kind: str, printed: list[dict]) -> dict:
    """What a reader copied from each page of one document, as one document: lines one after another; a single value where the pages
    that print it mean the same by it: 'As at 31.03.2026' on one page and '31.03.2026' on the next are one date, 'Rupees' and '(Rupees)' one unit."""
    if len(printed) == 1:
        return printed[0]
    out, blank = {}, dict.fromkeys(FIELDS[kind])
    def means(f, x):
        return values(kind, blank | {"unit": out.get("unit")} | {f: x})[f]
    def agree(f, x, y):
        a, b = means(f, x), means(f, y)
        return x == y or a is not None and b is not None and same(kind, f, a, b)
    for f in FIELDS[kind]:
        got = [p.get(f) for p in printed if p and p.get(f) is not None]
        if any(isinstance(x, list) for x in got):
            out[f] = [r for x in got if isinstance(x, list) for r in x]
        else:
            out[f] = got[0] if got and all(agree(f, x, got[0]) for x in got) else None
    return out

def same(kind: str, f: str, a, b) -> bool:
    """Two readings of one field. A line is the same if its amounts are and its label is, whatever the case or punctuation, or if both
    labels belong under one standard head."""
    if f == "certified_by":
        clean = lambda s: norm(_CA.sub("", re.sub(r"^\s*(for|m/s\.?)\s+", "", s, flags=re.I)))
        return clean(a) == clean(b)
    if isinstance(a, list) and isinstance(b, list):
        def line(x, y):
            if not x or not y or (x["amount"], x.get("previous")) != (y["amount"], y.get("previous")):
                return False
            return norm(x["label"]) == norm(y["label"]) or f in _NAMES and (h := head_of(f, x["label"])) is not None and h == head_of(f, y["label"])
        left = list(b)                                 # the order of lines means nothing
        for x in a:
            if (k := next((i for i, y in enumerate(left) if line(x, y)), None)) is None:
                return False
            left.pop(k)
        return not left
    return a == b

# ------------------------------------------------------------------ each line under a standard head, for the officer to see
# FN's own names first: its totals and ratios use only those. The rest are shown, and change no total.
_MORE = {"liabilities": (("unsecured_loans", r"\bunsecured loans?\b|\bloans? from (relatives|friends|partners|directors)\b"), ("statutory_dues", r"\b(gst|tds|duties|statutory)\b"), ("provisions", r"\bprovisions?\b")),
         "assets": (("advances", r"\badvances?\b|\btds receivable|\binput (tax )?credit"), ("investments", r"\binvestments?\b|\bmutual funds?\b"), ("bank_balance", r"\bbank\b")),
         "income": (("other_income", r"\b(other|misc\w*|interest|commission|discount) ?(income|received)?\b"),),
         "expenses": (("wages_and_salaries", r"\b(salar\w+|wages)\b"), ("rent", r"\brent\b"), ("other_interest", r"\binterest\b|\bbank charges\b"), ("other_expenses", r"\b(expenses?|charges|repairs?|electricity|freight|insurance|fees|telephone|travel\w*)\b"))}
_NAMES = {"income": FN.INCOME, "expenses": FN.EXPENSES, "liabilities": FN.LIABILITIES, "assets": FN.ASSETS}

def head_of(side: str, label: str) -> str | None:
    """The standard head a line belongs under; None if no head, or more than one, fits: the officer sorts it."""
    if k := FN.name_of(label, _NAMES[side]):
        return k
    return next((k for k, x in _MORE[side] if re.search(x, label, re.I)), None) if not any(re.search(x, label, re.I) for _, x in _NAMES[side]) else None

# ------------------------------------------------------------------ what is blacked out before a page goes to a model
_HEAD_WORDS = re.compile(r"particulars|amounts?|note|no\.?|sch(edule)?\.?|liabilities|assets|income|expenditure|expenses|debit|credit|dr\.?|cr\.?|to|by|rs\.?", re.I)

def _head_word(s: str) -> bool:
    """Part of a statement's own heading: its title, its year, its unit, a column's name."""
    return bool(any(x.search(s) for x in _TITLE.values()) or re.fullmatch(r"\s*a\.?\s?y\.?\s*:?|.*\b(income|gains)\b.*\b(business|profession|other sources|house property)\b.*", s, re.I) or _YEAR.search(s) or AY.search(s) or FN.unit(s) or re.search(r"\byear\b|\bschedule\b", s, re.I)
                or all(_HEAD_WORDS.fullmatch(w) for w in re.findall(r"[A-Za-z.]+", s)))

_WANTED = re.compile(rf".*(?:{DATE}).*|.*\b(micro|small|medium|manufacturing|services|trading)\b.*|.*\b(proprietorship|partnership|private limited|public limited|hindu undivided).*|.*\b(regular|composition|casual|non-resident)\b.*|(from|to)\b.*|not applicable|n\.?/?a\.?|.*20\d\d\s?-\s?\d\d.*", re.I)
_CERT_TITLE = re.compile(r"form\s+gst|registration\s+certificate|annexure|goods\s+and\s+services|\brule\b", re.I)

def private(pages: list[Page], kind: str) -> dict[int, list[tuple]] | None:
    """Page number -> areas to black out. Everything is covered but what the reader is asked for: on a statement the title, the years,
    the unit, the table and the accountant's signature; on a certificate the labels and the wanted values. None: no table, or nothing
    that looks like a holder's name, was found, so no page is sent."""
    out, hide = {p.n: [] for p in pages}, set()
    alls = {p.n: lines(p) for p in pages}
    cover = lambda n, ws: out[n].extend((w.x0, w.top, w.x1, w.bottom) for w in ws)
    who = set()
    for p in pages:
        who |= ids(p, kind).names
    for p in pages:
        ls = alls[p.n]
        if kind in CERTIFICATES:
            second = {x.box for i, ln in enumerate(ls) for c in ln if (d := _rest(ls, i, c)) for x in (_unnumbered(c), d)}      # labels over two lines
            for i, ln in enumerate(ls):                # what stands under a label whose value is never sent, where the value is not beside it
                for k, c in enumerate(ln):
                    beside = k + 1 < len(ln) and not _is_known(ln[k + 1].text)
                    if _private_label(c.text) and not beside and ":" not in c.text and not _dash(c) and i + 1 < len(ls):
                        for d in ls[i + 1]:
                            if min(c.x1, d.x1) > max(c.x0, d.x0) and d.box not in second and not _is_known(d.text):
                                cover(p.n, d.words)
            for ln in ls:
                for c in ln:
                    c = _unnumbered(c)
                    if c.box in second:
                        continue
                    m = re.search(r"\s*:\s*", c.text) or _dash(c)
                    value = Cell([w for w in c.words if w.x0 > _x_after(c, m.end())], c.page) if m and m.start() and _is_known(c.text[:m.start()]) else None
                    if value and value.words:
                        if not _WANTED.fullmatch(value.text) or _private_label(c.text[:m.start()]):
                            cover(p.n, value.words)
                    elif not (_is_known(c.text) or _CERT_TITLE.search(c.text) or _WANTED.fullmatch(c.text)) or person(c.text) in who:
                        cover(p.n, c.words)
                for a, b in zip(cells := [c for c in ln if _strip(c)], cells[1:]):           # a wanted-looking word beside a label that is not wanted
                    if _private_label(a.text) and not _is_known(b.text):
                        cover(p.n, b.words)
            continue
        first = _first_figure(ls)
        if first == len(ls):
            if p is pages[0]:
                return None
            first = 0
        foot = _foot(ls, first)
        last = max((i for i, ln in enumerate(ls[:foot]) if len(ln) > 1 and _AMOUNT.fullmatch(ln[-1].text.split()[-1]) and re.search(r"\d", ln[-1].text)), default=first)
        if p is not pages[0] and not any(_head_word(c.text) for ln in ls[:first] for c in ln):
            first = 0
        for i, ln in enumerate(ls):
            for c in ln:
                above = [d for d in (ls[i + 1] if i + 1 < len(ls) else []) if min(d.x1, c.x1) > max(d.x0, c.x0)]
                if i < first and not _head_word(c.text) or i > last and not (_CA.search(c.text) or any(_CA.search(d.text) for d in above) or _head_word(c.text)):
                    cover(p.n, c.words)
    for n in who:
        hide.add(tuple(n.split()))
    for p in pages:
        for ln in alls[p.n]:
            ws = [w for c in ln for w in c.words]
            up = [re.sub(r"[^A-Z0-9&]", "", w.text.upper()) for w in ws]
            for h in hide:
                for i in range(len(up) - len(h) + 1):
                    if tuple(up[i:i + len(h)]) == h:
                        cover(p.n, ws[i:i + len(h)])
            for w in ws:
                t = w.text.upper()
                if PAN.search(t) or _GSTIN_LIKE.search(t) or _UDYAM_LIKE.search(t) or "@" in t or re.fullmatch(r"\+?\d{10,14}", t):
                    cover(p.n, [w])
    return out if who else None

def _dash(c: Cell) -> re.Match | None:
    """'Name of Enterprise - Sample Traders': a label the form has, a dash, its value."""
    m = re.search(r"\s+[-–]\s+", c.text)
    return m if m and ":" not in c.text and _is_known(c.text[:m.start()]) else None

def _x_after(c: Cell, start: int) -> float:
    at = 0
    for w in c.words:
        if at + len(w.text) >= start:
            return w.x0 - .1
        at += len(w.text) + 1
    return c.x1

def _private_label(s: str) -> bool:
    """Labels whose value is never sent, however ordinary it looks."""
    return bool(re.match(r"(social|gender|specially|physically|name|legal|trade|address|office|official|mobile|email|flat|village|block|road|city|state|district|pin|plot|premises)", norm(re.sub(r"^\d+\.\s*", "", s))))
