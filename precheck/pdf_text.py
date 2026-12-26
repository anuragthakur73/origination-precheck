# Reading a digital PDF page by fixed rules, no model (ADR-029): what kind of page it is, whose it is, and the fields of a salary
# slip, a return or a bank statement, each as printed and with the place on the page it was read from.
#
# Same manners as the other readers: this module gives the text as printed, the converters make values, and anything not
# clearly one value is blank. A figure printed twice with two values is blank. Figures that must tie (gross less
# deductions is net; gross total income less deductions is total income; every running balance) and don't are all blank.
#
# pdf-text-v1 was written on pdf_docs/files and frozen; held-out set 1 was drawn afterwards and scored (0 wrong, 22 of 115
# blank). pdf-text-v2 learnt from set 1 and was frozen before set 2 was drawn; v3 learnt from set 2 and was frozen before
# set 3, where a third of the fields were blank: fixed rules do not carry over to new layouts by themselves. v4 learnt from
# set 3 and has no score on layouts new to it. First scores: pdf_docs/RESULTS.md.
# Change a rule = change RULES_VERSION, and a new set of layouts is needed for a score that counts.
import re
from dataclasses import dataclass, field

from precheck import slip_text as T
from precheck.pdfs import Page, Word
from precheck.slip_ocr import DATE as _DATE4, FIRM

RULES_VERSION = "pdf-text-v5"                         # v5: v4, and "+500.00" is an amount
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
DATE = rf"{_DATE4}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2}}(?!\d)|\d{{1,2}}[\s-]{T._NAME}[\s-]\d{{2}}(?!\d)"
MONEY = re.compile(r"(?:rs\.?|inr|₹)?\s*[-(]?\s*\d[\d,]*(?:\.\d{1,2})?\s*\)?\s*(?:/-)?\s*\(?(?:cr|dr)?\.?\)?", re.I)

_VALUE = re.compile(rf"{MONEY.pattern}|{DATE}|20\d\d\s*[-–]\s*(?:20)?\d\d|\d{{1,2}}\s?[/-]\s?20\d\d", re.I)

# ------------------------------------------------------------------ lines and cells
@dataclass
class Cell:
    """Words printed together, apart from the rest of the line."""
    words: list[Word]
    page: int
    @property
    def text(self): return " ".join(w.text for w in self.words)
    @property
    def x0(self): return min(w.x0 for w in self.words)
    @property
    def x1(self): return max(w.x1 for w in self.words)
    @property
    def top(self): return min(w.top for w in self.words)
    @property
    def bottom(self): return max(w.bottom for w in self.words)
    @property
    def box(self): return (self.page, self.x0, self.top, self.x1, self.bottom)

def lines(page: Page) -> list[list[Cell]]:
    """The page's lines from the top, each split into cells at the wide gaps."""
    rows: list[list[Word]] = []
    for w in sorted(page.words, key=lambda w: (w.top + w.bottom) / 2):
        mid = (w.top + w.bottom) / 2
        if rows:
            last = rows[-1]
            m = sum((x.top + x.bottom) / 2 for x in last) / len(last)
            if abs(mid - m) <= .4 * min(w.bottom - w.top, last[0].bottom - last[0].top):
                last.append(w)
                continue
        rows.append([w])
    out = []
    for r in rows:
        r.sort(key=lambda w: w.x0)
        cells = [[r[0]]]
        for a, b in zip(r, r[1:]):
            (cells.append([b]) if b.x0 - a.x1 > .75 * (b.bottom - b.top) else cells[-1].append(b))
        out.append([Cell(c, page.n) for c in cells])
    return out

def text(page: Page) -> str:
    """The page's lines, one under the other."""
    return "\n".join(" ".join(c.text for c in ln) for ln in lines(page))

def norm(s: str) -> str:
    """A label without case, brackets or punctuation: 'Net Salary Payable (A - B)' -> 'net salary payable'."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", re.sub(r"\([^)]*\)", " ", s.lower())).split())

def _part(c: Cell, start: int) -> Cell | None:
    """The cell's words from this character of its text on."""
    at, ws = 0, []
    for w in c.words:
        if at >= start:
            ws.append(w)
        at += len(w.text) + 1
    return Cell(ws, c.page) if ws else None

def _split(c: Cell, figure_beside=False) -> tuple[str, Cell | None]:
    """'Net Pay: Rs 500' -> ('Net Pay', the rest); 'DOJ' -> ('DOJ', None). At the colon, else where a figure or a date
    begins, if that is all that follows: 'Depreciation u/s 32' stays whole when an amount is printed beside it."""
    t = c.text
    less = re.match(r"(less|add)\s*:\s*", t, re.I)
    m = re.compile(r"\s*:\s*").search(t, less.end() if less else 0)
    if not m:
        m = next((x for x in re.finditer(r"\s(?=(?:rs\.?|inr|₹)\s*\d|\d)", t, re.I) if _VALUE.fullmatch(t[x.end():])
                  and t[:x.start()].count("(") == t[:x.start()].count(")")), None)
        if m and figure_beside and re.fullmatch(r"\d{1,3}", t[m.end():]):
            m = None
    if not m or m.start() == 0:
        return t, None
    return t[:m.start()], _part(c, m.end())

_FILL = re.compile(r"[:\-–|]+|rs\.?|inr|₹", re.I)         # between a label and its value: a colon, a currency sign

@dataclass
class Pair:
    label: str
    values: list[Cell]                                 # the cells the label may be naming: the one beside it, or a row of figures
    at: Cell
    line: int
    below: bool = False

def _is_money(s: str) -> bool:
    return bool(MONEY.fullmatch(s.strip()) and re.search(r"\d", s))

def _strip(c: Cell) -> Cell | None:
    ws = list(c.words)
    while ws and _FILL.fullmatch(ws[0].text):
        ws = ws[1:]
    if ws and len(ws[0].text) > 1 and ws[0].text[0] == ":":
        ws[0] = Word(ws[0].text[1:], *(getattr(ws[0], k) for k in ("x0", "top", "x1", "bottom")))
    return Cell(ws, c.page) if ws else None

def _unnumbered(c: Cell) -> Cell:
    """'7. Gross Total Income' without its number."""
    return Cell(c.words[1:], c.page) if len(c.words) > 1 and re.fullmatch(r"\(?\d{1,2}[.)]", c.words[0].text) else c

def pairs(ls: list[list[Cell]], skip: set[int] = frozenset()) -> list[Pair]:
    """Every label with what is printed beside it, or, where nothing is beside it, directly under it."""
    out = []
    for i, ln in enumerate(ls):
        if i in skip:
            continue
        for k, c in enumerate(ln):
            if not re.search(r"[A-Za-z]{2}", c.text) or _is_money(c.text):
                continue
            c = _unnumbered(c)
            label, rest = _split(c, k + 1 < len(ln) and _is_money(ln[k + 1].text))
            rest = _strip(rest) if rest else None
            vals = [rest] if rest else []
            if not vals or _is_money(rest.text):
                for d in ln[k + 1:]:
                    if (s := _strip(d)) is None:
                        continue
                    if _is_money(s.text) or not vals:
                        vals.append(s)
                        if not _is_money(s.text):
                            break
                    else:
                        break
            if vals:
                out.append(Pair(norm(label), vals, c, i))
            if not rest and i + 1 < len(ls) and i + 1 not in skip and (not vals or not _is_money(vals[0].text)):
                under = [d for d in ls[i + 1] if min(c.x1, d.x1) - max(c.x0, d.x0) > 0]
                if len(under) == 1 and ls[i + 1][0].top - c.bottom < 2 * (c.bottom - c.top):
                    out.append(Pair(norm(label), [under[0]], c, i, below=True))
    return out

# ------------------------------------------------------------------ one value for a field
@dataclass
class Found:
    """What a rule found for one field: the text as printed and where, or nothing."""
    text: str | None = None
    where: tuple | None = None

NOT_THIS = re.compile(r"year|ytd|y t d|cumulative|till|to date|fixed|rate|standard|master|entitle|annual|ctc|arrear|previous|budget")
THIS = re.compile(r"month|current|earned|actual|paid|amount|payable|rs")

LAST_YEAR = re.compile(r"previous|prior|last|preceding|earlier")

def _column(p: Pair, ls: list[list[Cell]], other: re.Pattern = NOT_THIS) -> Cell | None:
    """Of several figures on a line, the one under a heading for this month (or, on a return, this year). None if the headings don't settle it."""
    vals = [v for v in p.values if _is_money(v.text)]
    if len(vals) > 1 and any(len(re.sub(r"\D", "", v.text)) > 2 for v in vals):
        vals = [v for v in vals if not re.fullmatch(r"\d{1,2}", v.text)] or vals        # an item number, not an amount
    if len(vals) <= 1:
        return vals[0] if vals else None
    keep = []
    for v in vals:
        head = None
        for ln in reversed(ls[:p.line]):
            near = [c for c in ln if not _is_money(c.text) and re.search(r"[A-Za-z]", c.text)
                    and (abs(c.x1 - v.x1) < 12 or abs(c.x0 - v.x0) < 12 or abs((c.x0 + c.x1) - (v.x0 + v.x1)) < 16)]
            if near and (other.search(norm(near[0].text)) or THIS.search(norm(near[0].text))):
                head = norm(near[0].text)
                break
        if head is None:
            return None
        if not other.search(head):
            keep.append(v)
    return keep[0] if len(keep) == 1 else None

def _pick(cands: list[tuple[str, tuple]], convert) -> Found:
    """One value however often it is printed; two different values, or one that can't be read, is none."""
    got = {}
    for text, where in cands:
        got.setdefault(convert(text), (text, where))
    if len(got) != 1 or None in got:
        return Found()
    return Found(*next(iter(got.values())))

def _figure(ps, ls_by_page, label: re.Pattern, convert, other: re.Pattern = NOT_THIS) -> Found:
    beside, under = [], []
    for page, plist in ps:
        for p in plist:
            if label.fullmatch(p.label) and (v := _column(p, ls_by_page[page], other)):
                (under if p.below else beside).append((v.text, v.box))
            elif label.fullmatch(p.label) and not p.below and sum(_is_money(v.text) for v in p.values) > 1:
                return Found()                         # figures there, and no telling which
    return _pick(beside or under, convert)

def _labelled(ps, label: re.Pattern, convert) -> Found:
    """A date, month or name beside its label; a value the converter can't use is passed over only if it is under the label."""
    beside = [(v.text, v.box) for _, plist in ps for p in plist if not p.below and label.fullmatch(p.label) for v in p.values[:1]]
    good = [x for x in beside if convert(x[0]) is not None]
    if not good:
        good = [(v.text, v.box) for _, plist in ps for p in plist if p.below and label.fullmatch(p.label) for v in p.values[:1]
                if convert(v.text) is not None]
    return _pick(good, convert)

def day(s) -> str | None:
    """A date as slip_text.date reads it, or with a two-digit year (20yy), which bank statements commonly print."""
    if isinstance(s, str):
        s = re.sub(r"\s+\d{1,2}:\d\d(:\d\d)?(\s*[ap]m)?$", "", s.strip(), flags=re.I)      # a time after the date
    if v := T.date(s):
        return v
    if not isinstance(s, str) or not (m := re.fullmatch(rf"(\d{{1,2}}[/.\s-](?:\d{{1,2}}|{T._NAME})[/.\s-])(\d\d)", s.strip(), re.I)):
        return None
    return T.date(m[1] + "20" + m[m.lastindex])

def paise(s) -> int | None:
    """'1,18,000.50' -> 11800050; '500.00 Dr' and '(500.00)' -> negative. None unless it is exactly one amount."""
    if not isinstance(s, str):
        return None
    m = re.fullmatch(r"(?:rs\.?|inr|₹)?\s*([-+(]?)\s*(\d[\d,]*)(?:\.(\d{1,2}))?\s*(\)?)\s*(?:/-)?\s*\(?(cr|dr)?\.?\)?", s.strip(), re.I)
    if not m or not T._GROUPED.fullmatch(m[2]) or (m[1] == "(") != (m[4] == ")") and m[1] == "(":
        return None
    v = int(m[2].replace(",", "")) * 100 + int((m[3] or "0").ljust(2, "0"))
    if v > 10 ** 14:
        return None
    return -v if m[1] in ("-", "(") or (m[5] or "").lower() == "dr" else v

def rupees(s) -> int | None:
    v = paise(s)
    return v // 100 if v is not None and v >= 0 else None

@dataclass
class TextRead:
    """What the rules read from one document. printed: as printed, for the converters the model readers use too."""
    printed: dict
    where: dict                                        # field -> (page, x0, top, x1, bottom), points from the top left
    notes: list[str] = field(default_factory=list)     # codes of what to look at

def _read(found: dict[str, Found], notes) -> TextRead:
    return TextRead({k: f.text for k, f in found.items()}, {k: f.where for k, f in found.items() if f.where}, notes)

def _all(pages: list[Page]):
    ls = {p.n: lines(p) for p in pages}
    return ls, [(n, pairs(x)) for n, x in ls.items()]

# ------------------------------------------------------------------ salary slip
NET = re.compile(r"(total )?net (pay|salary|amount|wages|earnings|payable|take home)( (pay|salary|payable|credited|paid|transferred|in hand))*"
                 r"( to bank)?( (for the|this|current) month)?|take home( (pay|salary))?|(salary )?in hand( salary)?|amount payable|net")
GROSS = re.compile(r"(total )?gross( (earnings?|pay|salary|emoluments|amount|wages|income))?( (for the|this) month)?|total (earnings|salary|emoluments|pay)")
TAKEN = re.compile(r"(total|gross) (deductions?|recoveries)")
JOINED = re.compile(r"date of (joining|appointment)|joining (date|dt)|date joined|joined( on)?|d ?o ?j")
SLIP_MONTH = re.compile(r"(pay|salary|wage|payroll) ?(period|month|slip|statement|bill)?( for)?( the)?( month)?( of)?|month( and year| of)?|for the month( of)?|pay slip|payslip")
SLIP_TITLE = re.compile(r"pay\s*slip|salary\s+(slip|statement|certificate)|pay\s+bill|wage\s+slip|pay\s+advice", re.I)

def _month_in(s: str) -> str | None:
    """Only the month out of the text it stands in."""
    m = re.search(rf"\b{T._NAME}[\s.,'’-]*(?:20\d\d|\d\d)\b|(?<![\d/.-])\d{{1,2}}\s?[/-]\s?20\d\d\b|\b20\d\d-\d\d\b", s, re.I)
    return m[0] if m else None

EMPLOYER = re.compile(r"(name of )?(the )?(employer|company|organisation)( s)?( name)?")

def _largest(top: list[Cell]) -> Cell | None:
    """A firm without 'Ltd' or the like: the first thing on the page, if it is printed clearly larger than the rest."""
    if not top:
        return None
    first, size = top[0], lambda c: max(w.bottom - w.top for w in c.words)
    rest = sorted(size(c) for c in top[1:])
    return first if rest and size(first) > 1.2 * rest[-1] and re.fullmatch(r"[A-Za-z&.,'() -]{4,80}", first.text) \
        and not SLIP_TITLE.search(first.text) and T.employer(first.text) else None

def slip(pages: list[Page]) -> TextRead:
    ls, ps = _all(pages)
    notes = []
    net, gross, taken = (_figure(ps, ls, x, T.money) for x in (NET, GROSS, TAKEN))
    n, g, t = (T.money(x.text) for x in (net, gross, taken))
    if None not in (n, g, t):
        if g - t != n:
            net = gross = Found(); notes.append("pay_does_not_tie")
    elif n is not None or g is not None:
        notes.append("pay_not_checked")                # no total of deductions found, so nothing to check the two against
    months = [(m, c.box) for lls in ls.values() for ln in lls for c in ln
              if SLIP_TITLE.search(c.text) and (m := _month_in(c.text))]
    months += [(m, p.values[0].box) for _, plist in ps for p in plist if not p.below and SLIP_MONTH.fullmatch(p.label)
               and (m := _month_in(p.values[0].text)) and not re.search(DATE, p.values[0].text, re.I)]
    top = [c for p in pages[:1] for ln in ls[p.n] for c in ln if c.top < p.height * .25]
    firm = next((c for c in top if re.search(FIRM, c.text, re.I) and not SLIP_TITLE.search(c.text) and ":" not in c.text and not EMPLOYER.fullmatch(norm(c.text))
                 and T.employer(c.text)), None) or _largest(top)
    named = _labelled(ps, EMPLOYER, T.employer)
    found = {"employer": named if named.text else Found(firm.text, firm.box) if firm else Found(),
             "pay_month": _pick(months, T.month), "net_pay": net, "gross_pay": gross, "date_of_joining": _labelled(ps, JOINED, T.date)}
    return _read(found, notes)

# ------------------------------------------------------------------ income tax return
GTI = re.compile(r"gross total income")
TI = re.compile(r"(total|net|total taxable|net taxable|taxable) income( rounded off.*)?|total income .*rounded.*")
VIA = re.compile(r"(less )?(total )?(deductions?( allowable)?( (under|u s))?( chapter)?( vi ?a)?|chapter vi ?a)( deductions?)?( 80[a-z0-9 ]*)?")
FILED = re.compile(r"(date of |e )?(filing|submission)( date| of return)?|(e )?(filed|submitted) on|date of (e )?filing( of return)?|return filed on|filing date")
AY = re.compile(r"(?:assessment\s+year|\bA\.?\s?Y\.?)\s*\)?\s*[:\-]?\s*(20\d\d\s*[-–]\s*(?:20)?\d\d)\b", re.I)
FY = re.compile(r"(?:financial\s+year|previous\s+year|tax\s+year|\bF\.?\s?Y\.?)\s*(?:\(F\.?\s?Y\.?\))?\s*[:\-]?\s*(20\d\d)\s*[-–]\s*(?:20)?(\d\d)\b", re.I)
ENDED = re.compile(r"year\s+ended\s+(?:on\s+)?(?:31(?:st)?\s*(?:march|mar|[./-]0?3[./-])[\s,]*)(20\d\d)", re.I)
FORM = re.compile(r"\bITR\s*[-–]?\s*[1-7]\b", re.I)
BUSINESS = {"turnover": re.compile(r"(gross |total )?(turnover|receipts|sales)( (or|and))?( gross)?( receipts| turnover)?( (for the|of) (year|business|profession))?|(total )?revenue from operations"),
            "net_profit": re.compile(r"(net )?profits?( and gains)?( as per profit and loss account| (from|of) business( or profession)?)|net profit|profit before tax"),
            "depreciation": re.compile(r"depreciation( (u s|under section) 32)?( allowable| allowed)?"),
            "interest": re.compile(r"interest( (paid|expenses?|debited|on (borrowings|loans|borrowed capital)( debited)?))")}

def _cell_at(c: Cell, m: re.Match, group=1) -> tuple:
    return (m[group], c.box)

def itr(pages: list[Page]) -> tuple[TextRead, dict]:
    """The five fields, and the business figures a return with business income usually comes with (shown, never filled)."""
    ls, ps = _all(pages)
    notes = []
    whole = [Cell([w for c in ln for w in c.words], n) for n, lls in ls.items() for ln in lls]
    ay = _pick([_cell_at(c, m) for c in whole for m in AY.finditer(re.sub(r"\s:\s", " ", c.text))], T.assessment_year)
    if ay.text is None:
        ay = _labelled(ps, re.compile(r"assessment year|a y"), T.assessment_year)
    form = _pick([(m[0], c.box) for c in whole for m in FORM.finditer(c.text)], T.itr_form)
    gti, ti, ded = (_figure(ps, ls, x, rupees, LAST_YEAR) for x in (GTI, TI, VIA))
    g, t, d = (rupees(x.text) for x in (gti, ti, ded))
    if None not in (g, t, d):
        if abs(g - d - t) > 10:                        # section 288A rounds to the nearest ten rupees
            gti = ti = Found(); notes.append("income_does_not_tie")
    elif None not in (g, t):
        if t > g:
            gti = ti = Found(); notes.append("income_does_not_tie")
        else:
            notes.append("income_not_checked")
    filed = _labelled(ps, FILED, T.date)
    if filed.text is None:
        filed = _pick([(m[1], c.box) for c in whole if (m := re.search(rf"\b(?:filed|submitted)\b.*?\bon\s+({DATE})", c.text, re.I))], T.date)
    ends = ({int(m[1]) for c in whole for m in ENDED.finditer(c.text)} | {int(m[1]) + 1 for c in whole for m in FY.finditer(c.text)}
            | ({int(T.assessment_year(ay.text)[:4])} if ay.text else set()))
    if len(ends) > 1:
        notes.append("years_disagree")
    if any(re.search(r"tax\s+year", c.text, re.I) for c in whole):
        notes.append("tax_year_label")                 # Income-tax Act 2025: a tax year is the year of income itself
    biz = {k: _figure(ps, ls, x, rupees, LAST_YEAR) for k, x in BUSINESS.items()}
    business = {"year_ended": f"{next(iter(ends))}-03-31" if len(ends) == 1 else None} | {k: rupees(f.text) for k, f in biz.items()}
    r = _read({"assessment_year": ay, "itr_form": form, "gross_total_income": gti, "total_income": ti, "filed_on": filed}, notes)
    r.where |= {k: f.where for k, f in biz.items() if f.where}
    return r, business



# ------------------------------------------------------------------ bank statement
HEAD = {"date": re.compile(r"(s no |sr no )?(txn |tran |transaction |trans |post(ing)? )?date"),
        "value_date": re.compile(r"value (date|dt)"),
        "narration": re.compile(r"(transaction )?(narration|description|particulars|details|remarks)( of transaction)?|transaction (details|description|remarks)"),
        "ref": re.compile(r"(chq|cheque|ref|chq ref|cheque ref|ref cheque|instrument|ref chq)( (no|number|id|ref no|cheque no))*|init br|branch( code)?|s no|sr no|sl no|serial no"),
        "debit": re.compile(r"(debits?|withdrawals?|paid out|dr)( (amount|amt|dr))*( rs| inr)?"),
        "credit": re.compile(r"(credits?|deposits?|paid in|cr)( (amount|amt|cr))*( rs| inr)?"),
        "amount": re.compile(r"(transaction |txn )?amount( rs| inr)?|withdrawal deposit|debit credit"),
        "side": re.compile(r"dr cr|cr dr|type|d c"),
        "balance": re.compile(r"(closing |running |available |account )?(balance|bal)( rs| inr| amount)?")}
CARRY = re.compile(r"(balance )?(brought|carried) (forward|down|over)|b f|c f|(opening|closing) (balance|bal)|(page |grand )?totals?( .*)?")
OPEN, CLOSE = re.compile(r"opening (balance|bal)"), re.compile(r"closing (balance|bal)")

@dataclass
class Column:
    kind: str
    x0: float
    x1: float

def _heading(s: str) -> str | None:
    n = norm(re.sub(r"\(\s*(dr|cr)\.?\s*\)", r" \1 ", s, flags=re.I))
    n = re.sub(r"^withdrawals?( dr)? deposits?( cr)?$", "withdrawal deposit", n)
    return next((k for k, x in HEAD.items() if x.fullmatch(n)), None)

def _headings(c: Cell) -> list[Column]:
    """The heading in this cell, or the several of them where they are printed close together."""
    if k := _heading(c.text):
        return [Column(k, c.x0, c.x1)]
    words = []
    for w in c.words:                                  # 'NoWithdrawal': two headings that touch; split in proportion
        bits, at = re.split(r"(?<=[a-z])(?=[A-Z][a-z]{3})", w.text), w.x0
        for b in bits:
            end = at + (w.x1 - w.x0) * len(b) / len(w.text)
            words.append(Word(b, at, w.top, end, w.bottom)); at = end
    out, i, n = [], 0, len(words)
    while i < n:
        j = next((j for j in range(n, i, -1) if _heading(" ".join(w.text for w in words[i:j]))), None)
        if j is None:
            return [Column("other", c.x0, c.x1)]
        ws = words[i:j]
        out.append(Column(_heading(" ".join(w.text for w in ws)), ws[0].x0, ws[-1].x1)); i = j
    return out

def head_of(ln: list[Cell]) -> list[Column] | None:
    """The columns, if this line is a transactions table's heading: a date, a narration, a balance and somewhere for amounts."""
    cols = [x for c in ln for x in _headings(c)]
    kinds = [c.kind for c in cols]
    ok = "narration" in kinds and kinds.count("balance") == 1 and ("date" in kinds or "value_date" in kinds) and (
        kinds.count("debit") == kinds.count("credit") == 1 or kinds.count("amount") == 1)
    return cols if ok else None

def heads(ls: list[list[Cell]]) -> dict[int, tuple[list[Column], int]]:
    """Line number -> (columns, how many lines the heading takes): some banks print it over two."""
    out = {}
    for i, ln in enumerate(ls):
        if h := head_of(ln):
            out[i] = (h, 1)
        elif i + 1 < len(ls) and i - 1 not in out and len(ln) > 3 and not any(re.search(r"\d", c.text) for c in ln + ls[i + 1]) \
                and ls[i + 1][0].top - ln[0].bottom < ln[0].bottom - ln[0].top:
            both, rest = [], list(ls[i + 1])
            for c in ln:
                under = [d for d in rest if min(c.x1, d.x1) > max(c.x0, d.x0)]
                rest = [d for d in rest if d not in under]
                both.append(Cell(c.words + [w for d in under for w in d.words], c.page))
            if h := head_of(sorted(both + rest, key=lambda c: c.x0)):
                out[i] = (h, 2)
    return out

RIGHT = {"debit", "credit", "amount", "balance"}

def _to_columns(ln: list[Cell], cols: list[Column]) -> dict[str, list[Word]]:
    """Each word of a table line, under its column: amounts by the nearest edge, words by the column they start in."""
    out: dict[str, list[Word]] = {}
    figures = [c for c in cols if c.kind in RIGHT]
    left = [c for c in cols if c.kind not in RIGHT]
    first_fig = min(c.x0 for c in figures)
    for c in ln:
        for w in c.words:
            near = min(figures, key=lambda k: min(abs(k.x1 - w.x1), abs(k.x0 - w.x0), abs((k.x0 + k.x1) - (w.x0 + w.x1)) / 2))
            if re.fullmatch(r"[-–—]+|nil", w.text, re.I) and w.x1 > first_fig - 25:
                continue                               # an empty column, printed as a dash
            aside = [k for k in left if re.fullmatch(r"\d+", w.text) and (abs(k.x0 - w.x0) < 4 or k.x0 <= w.x0 and w.x1 <= k.x1 + 4)]
            if aside:                                  # a cheque or serial number, standing under its own heading
                out.setdefault(aside[0].kind, []).append(w)
            elif re.fullmatch(r"[-(+]?\d[\d,]*(\.\d{1,2})?\)?(\(?(cr|dr)\)?)?", w.text, re.I) and w.x1 > first_fig - 25:
                out.setdefault(near.kind, []).append(w)
            elif re.fullmatch(r"\(?(cr|dr|c|d)\)?\.?", w.text, re.I) and w.x0 > first_fig - 5:
                side = next((k for k in cols if k.kind == "side"), None)
                if side and side.x0 - 6 <= w.x0 <= side.x1 + 6:
                    out.setdefault("side", []).append(w)
                else:                                  # after the figure it belongs to
                    before = max((k for k in figures if k.x0 - 30 <= w.x0), key=lambda k: k.x0, default=near)
                    out.setdefault(before.kind, []).append(w)
            else:
                col = max((k for k in left if k.x0 <= w.x0 + 3), key=lambda k: k.x0, default=left[0])
                out.setdefault(col.kind, []).append(w)
    return out

def _t(ws) -> str:
    return " ".join(w.text for w in sorted(ws or [], key=lambda w: (round(w.top), w.x0)))

@dataclass
class Table:
    rows: list[dict]                                   # as printed: date, narration, debit, credit, balance
    where: list[tuple]
    opening: list[tuple]
    closing: list[tuple]
    heads: set[int]                                    # line numbers of headings
    first: int | None                                  # the line the table starts at
    cols: list[Column] | None

def table(page: Page, ls: list[list[Cell]], cols: list[Column] | None) -> Table:
    """The transactions on one page. A page without a heading goes on with the columns of the page before."""
    t = Table([], [], [], [], set(), None, cols)
    hs = heads(ls)
    inside, last_bottom = cols is not None and not hs, None
    for i, ln in enumerate(ls):
        if i in t.heads:                               # the second line of a heading
            continue
        if i in hs:
            t.cols, inside = hs[i][0], True
            t.heads |= set(range(i, i + hs[i][1]))
            t.first = i if t.first is None else t.first
            last_bottom = None
            continue
        if not inside:
            continue
        got = _to_columns(ln, t.cols)
        when, text, bal = _t(got.get("date") or got.get("value_date")), _t(got.get("narration")), _t(got.get("balance"))
        side = _t(got.get("side")).strip("(). ").lower()
        amount = _t(got.get("amount"))
        dr, cr = _t(got.get("debit")), _t(got.get("credit"))
        if amount:
            side = side or (m[1].lower() if (m := re.search(r"\(?(cr|dr)\)?\.?$", amount, re.I)) else "")
            side = side or ("d" if amount[0] == "-" else "c")     # a signed amount; the running balance proves it or refuses it
            bare = re.sub(r"^[-+]|\s*\(?(cr|dr)\)?\.?$", "", amount, flags=re.I)
            dr, cr = (bare if side[:1] == "d" else ""), (bare if side[:1] == "c" else "")
            if not dr and not cr:
                dr = cr = amount                       # no telling which side: the row fails its conversion
        label = norm(text or _t(got.get("date")))
        box = (page.n, min(c.x0 for c in ln), min(c.top for c in ln), max(c.x1 for c in ln), max(c.bottom for c in ln))
        if CARRY.fullmatch(label) and not (dr and cr) and bal:
            if OPEN.fullmatch(label) or re.search("brought|b f", label):
                t.opening.append((bal, box, bool(OPEN.fullmatch(label))))
            elif CLOSE.fullmatch(label):
                t.closing.append((bal, box))
            last_bottom = None
            t.first = i if t.first is None else t.first
        elif day(when) and (bal or dr or cr):
            t.first = i if t.first is None else t.first
            t.rows.append({"date": when, "narration": text or None, "debit": dr or None, "credit": cr or None, "balance": bal or None})
            t.where.append(box); last_bottom = box[4]
        elif t.rows and last_bottom is not None and text and not (when or bal or dr or cr or got.get("ref")) \
                and box[2] - last_bottom < 6 and all(c.x0 >= min(k.x0 for k in t.cols if k.kind == "narration") - 3 for c in ln):
            t.rows[-1]["narration"] = f"{t.rows[-1]['narration'] or ''} {text}".strip()        # a narration over two lines
            p, a, b, c_, _ = t.where[-1]
            t.where[-1] = (p, a, b, max(c_, box[3]), box[4]); last_bottom = box[4]
        else:
            if (bal or dr or cr) and (when or text):   # something with money in it that is not a transaction the rules know
                last_bottom = None                     # (a summary, say); a transaction lost here breaks the running balance
            if not (when or bal or dr or cr):
                inside = inside and last_bottom is not None and box[2] - last_bottom < 60
                last_bottom = None if not inside else last_bottom
    return t

def _period(ls_all) -> tuple[Found, Found]:
    """The first line about a period, or from and to, that holds exactly two dates or two months."""
    for n, ls in ls_all:
        for ln in ls[:25]:
            c = Cell([w for x in ln for w in x.words], n)
            s = c.text
            if not re.search(r"\b(from|period|statement|between)\b", s, re.I):
                continue
            found = [m[0] for m in re.finditer(DATE, s, re.I)]
            if len(found) != 2:
                found = [m[0] for m in re.finditer(rf"\b{T._NAME}[\s,'’-]*20\d\d\b", s, re.I)]
            if len(found) == 2:
                iso = [(day(x) or "")[:7] or T.month(x) for x in found]
                if all(iso) and iso[0] <= iso[1]:
                    return Found(iso[0], c.box), Found(iso[1], c.box)
    return Found(), Found()

def statement(pages: list[Page]) -> tuple[TextRead, list[tuple]]:
    """The table over all its pages, as printed, and the place of each row."""
    ls_all = [(p.n, lines(p)) for p in pages]
    rows, where, opening, closing, cols, notes, ps = [], [], [], [], None, [], []
    for p, (n, ls) in zip(pages, ls_all):
        t = table(p, ls, cols)
        cols = t.cols
        if rows and t.opening and paise(t.opening[0][0]) != paise(rows[-1]["balance"]):
            notes.append("page_break_does_not_tie")    # the balance brought forward is not the last page's: a page is missing
        rows += t.rows; where += t.where
        opening += [x[:2] for x in t.opening if x[2] or n == pages[0].n]; closing += t.closing
        ps.append((n, pairs(ls, skip=t.heads)))
    if not cols:
        notes.append("no_table")
    lab = lambda pat: [(v.text, v.box) for _, pl in ps for q in pl if pat.fullmatch(q.label) for v in q.values[:1] if paise(v.text) is not None]
    op, cl = _pick(opening + lab(OPEN), paise), _pick(closing + lab(CLOSE), paise)
    a, b = _period(ls_all)
    if a.text is None:
        lab = lambda which: _labelled(ps, re.compile(rf"(statement |period )?{which}( date)?"), day)
        x, y = lab("(from|start)"), lab("(to|end)")
        if x.text and y.text and day(x.text) <= day(y.text):
            a, b = Found(day(x.text)[:7], x.where), Found(day(y.text)[:7], y.where)
    r = _read({"period_from": a, "period_to": b, "opening_balance": op, "closing_balance": cl}, notes)
    r.printed["rows"] = rows or None
    return r, where

# ------------------------------------------------------------------ what kind of page, and whose
KIND = {"salary_slip": [SLIP_TITLE, re.compile(r"\bnet\s+(pay|salary|amount)|take\s*home", re.I), re.compile(r"provident\s+fund|\bP\.?F\b", re.I),
                        re.compile(r"professional\s+tax|total\s+(deductions|recoveries)|\bprof\.?\s+tax", re.I), re.compile(r"\bHRA\b|house\s+rent|basic", re.I)],
        "itr": [re.compile(r"income\s+tax\s+return|computation\s+of\s+(total\s+)?income|return\s+of\s+income|\bITR\b", re.I),
                re.compile(r"assessment\s+year|\bA\.?Y\.?\s*:?\s*20", re.I), re.compile(r"gross\s+total\s+income", re.I),
                re.compile(r"chapter\s+VI|\b80C\b|business\s+or\s+profession", re.I), re.compile(r"acknowledge?ment|e-?fil(ed|ing)", re.I)],
        "bank_statement": [re.compile(r"statement\s+of\s+account|account\s+statement|statement\s+summary", re.I),
                           re.compile(r"opening\s+bal|closing\s+bal|balance\s+(brought|carried)", re.I), re.compile(r"withdrawal|deposit\b", re.I),
                           re.compile(r"\b(narration|particulars|transaction\s+remarks)\b", re.I), re.compile(r"\b(NEFT|UPI|ACH|NACH|IMPS|RTGS)\b")]}
ACCOUNT = re.compile(r"(?:account|a\s*/\s*c|acct)\s*(?:no|number)?\s*\.?\s*:?\s*([Xx*\d][Xx*\d ]{7,20}\d)", re.I)
NAME = re.compile(r"(employee|emp|account holder|customer|assessee|taxpayer|applicant|account|holder)( s)?( name)?|name( of (the )?(employee|account holder|assessee|taxpayer|customer))?")
MASKED = re.compile(NAME.pattern + r"|.*\b(address|mobile|phone|email|e mail|aadhaar|aadhar|uan|pf no|pf number|bank a c|bank account|account no|a c no|account number|acknowledge?ment no|acknowledge?ment number|ack no|customer id|cif)\b.*|pan( no)?|employee (code|id|no)|emp (code|id|no)")

@dataclass
class About:
    """What a page is and whose. The PAN, name and account number stay in memory: they are compared, never kept."""
    n: int
    kind: str | None
    pan: str | None
    name: str | None
    account: str | None
    number: int | None                                 # 'Page 2 of 5' -> 2
    year: str | None                                   # an ITR page's assessment year, a slip's month
    titled: bool
    columns: tuple | None = None                       # a statement page's table headings, in order
    who: dict = field(default_factory=dict, repr=False)     # names and numbers to compare business documents by

def about(page: Page) -> About:
    ls = lines(page)
    text = "\n".join(" ".join(c.text for c in ln) for ln in ls)
    score = {k: sum(bool(x.search(text)) for x in pats) for k, pats in KIND.items()}
    hs = heads(ls)
    if hs:
        score["bank_statement"] += 3
    top = sorted(score.items(), key=lambda x: -x[1])
    kind = top[0][0] if top[0][1] >= 2 and top[0][1] > top[1][1] else None
    if kind != "bank_statement" and kind is None and score["itr"] == max(score.values()) and re.search(r"business\s+or\s+profession|return\s+of\s+income", text, re.I):
        kind = "itr"
    pans = set(PAN.findall(text))
    names = {" ".join(c.text.upper().split()) for c in _names(pairs(ls))}
    acc = {re.sub(r"\s", "", m[1]) for m in ACCOUNT.finditer(text)} if kind == "bank_statement" else set()
    num = re.search(r"\bpage\s*(?:no)?\s*\.?\s*:?\s*(\d{1,3})\b", text, re.I)
    year = None
    if kind == "itr":
        year = T.assessment_year(itr([page])[0].printed["assessment_year"])
    if kind == "salary_slip":
        year = T.month(slip([page]).printed["pay_month"])
    only = lambda s: next(iter(s)) if len(s) == 1 else None
    return About(page.n, kind, only(pans), only(names), only(acc), int(num[1]) if num else None, year, bool(SLIP_TITLE.search(text)),
                 tuple(c.kind for c in next(iter(hs.values()))[0]) if hs else None)

def _nameish(s: str) -> bool:
    s = re.sub(r"\(\s*\)", "", PAN.sub("", s))
    return bool(re.fullmatch(r"[A-Za-z][A-Za-z .']{2,60}", s.strip())) and not _LABEL.search(s)

# words of a form, not of a name: where labels stand above their values, the next label is not the person
_LABEL = re.compile(r"\b(pan|doj|dob|date|designation|department|code|id|no|number|address|period|status|type|form|year|month|branch|location|account|bank|currency|email|mobile)\b", re.I)

def _is_label(c: Cell) -> bool:
    """A field's name, not somebody's details: 'Assessment Year', 'AY', 'Opening Balance'."""
    return not re.search(r"\d", c.text) and bool(_LABEL.search(c.text) or re.search(r"\b(ay|a\.y|balance|income|pay|salary|joining|joined|filed|filing)\b", c.text, re.I))

def _details(ps: list[Pair]) -> list[Cell]:
    """What stands beside or under the labels of identifying details. Where one of the two is itself a label, it is the next
    field's name and must stay readable; the other is the detail."""
    out = []
    for p in ps:
        if MASKED.fullmatch(p.label):
            other = [q for q in ps if q is not p and q.at.box == p.at.box]
            if not (_is_label(p.values[0]) and any(not _is_label(q.values[0]) for q in other)):
                out.append(p.values[0])
    return out

_PERIOD = re.compile(r"(statement |transaction )?(period|from|to|start|end|from date|to date|start date|end date|period from|period to|date from|date to)( of statement)?")
_DATES = re.compile(rf"(?:from\s+)?(?:{DATE})(?:\s*(?:to|-|–)\s*(?:{DATE}))?", re.I)

def _head_kept(ln: list[Cell], above: list[Cell]) -> list[Cell]:
    """What stays readable of a line above a statement's table: an amount, which names nobody, and the period, only beside its own
    label or under it. above: the line before this one."""
    kept, label = [], None                             # label: what the nearest label to the left is about
    for c in ln:
        s = _strip(c)
        text = s.text if s else ""
        if ACCOUNT.search(text) or PAN.search(text):
            label = None
            continue
        n = norm(text)
        if OPEN.match(n) or CLOSE.match(n):
            label = "balance"; kept.append(c)
        elif re.search(rf"\b(from|to|period|statement)\b.*({DATE}|20\d\d)", text, re.I):
            kept.append(c)
        elif _PERIOD.fullmatch(n):
            label = "period"; kept.append(c)
        elif not text or _is_money(text) and (label == "balance" or re.search(r"\.\d\d(?!\d)", text)):
            kept.append(c)
        elif _DATES.fullmatch(text) and (label == "period" or any(_PERIOD.fullmatch(norm(a.text)) and min(a.x1, c.x1) > max(a.x0, c.x0) for a in above)):
            kept.append(c)
        elif re.search(r"[A-Za-z]{2}", text):
            label = None
    return kept

def _names(ps: list[Pair]) -> list[Cell]:
    """The cells that hold a person's name: beside a name label, or under it where a label is all that is beside it."""
    beside = [p.values[0] for p in ps if not p.below and NAME.fullmatch(p.label) and _nameish(p.values[0].text)]
    return beside or [p.values[0] for p in ps if p.below and NAME.fullmatch(p.label) and _nameish(p.values[0].text)]

@dataclass
class Group:
    kind: str | None                                   # None: the rules can't tell; the officer says
    pages: list[int]
    person: int | None = None                          # 1, 2, ... in the order people appear in the file; no name kept
    who: dict = field(default_factory=dict, repr=False)     # PAN, name and account, to number the people by: in memory only

def number_people(whos: list[dict]) -> list[int | None]:
    """A number for each person, in the order they appear: the same one where a PAN, a name or an account is the same and no PAN differs."""
    out, people = [], []
    for who in whos:
        if not any(who.values()):
            out.append(None); continue
        for i, p in enumerate(people):
            same = [k for k in who if who[k] and p.get(k) and who[k] == p[k]]
            differ = who["pan"] and p.get("pan") and who["pan"] != p["pan"]
            if same and not differ:
                p.update({k: v for k, v in who.items() if v and not p.get(k)}); out.append(i + 1)
                break
        else:
            people.append({k: v for k, v in who.items() if v}); out.append(len(people))
    return out

def sort(abouts: list[About]) -> list[Group]:
    """Pages into documents, in the file's order. A new document starts where the kind, the person, the account, the
    year or the month changes, or the page numbering starts again."""
    out, cur, seen = [], None, {}
    for a in abouts:
        new = cur is None or a.kind != cur.kind
        if not new:
            clash = lambda k: getattr(a, k) and seen.get(k) and getattr(a, k) != seen[k]
            new = bool(a.kind is None or clash("pan") or clash("name") or clash("account") or clash("year") or clash("columns")
                       or a.kind == "salary_slip" and a.titled or a.number == 1)
        if a.kind is None and cur is not None and cur.kind and a.number and a.number > 1 and a.number == (seen.get("number") or 0) + 1:
            new = False                                # not enough on it to know, but it is numbered as the next page
        if new:
            cur, seen = Group(a.kind, []), {}
            out.append(cur)
        cur.pages.append(a.n)
        for k in ("pan", "name", "account", "year", "number", "columns"):
            seen[k] = getattr(a, k) or seen.get(k)
        cur.who = {k: seen.get(k) for k in ("pan", "name", "account")}
    for g, n in zip(out, number_people([g.who for g in out])):
        g.person = n
    return out

# ------------------------------------------------------------------ what is blacked out before a page goes to a model
def private(pages: list[Page], kind: str) -> dict[int, list[tuple]] | None:
    """Page number -> areas to black out on a digital document: name, PAN, account and other identifying numbers. None: no
    name was found to hide, so no page of it is sent. On a statement everything above the table goes, except the period
    and the balances."""
    ls_all, out, hide, named = {p.n: lines(p) for p in pages}, {p.n: [] for p in pages}, set(), False
    starts = {n: next(iter(heads(ls)), None if n == pages[0].n else 0)
              for n, ls in ls_all.items()} if kind == "bank_statement" else {}
    if starts and starts[pages[0].n] is None:
        return None
    for n, ls in ls_all.items():
        ps = pairs(ls[:starts.get(n)])                 # inside a statement's table a "label" is only a narration
        out[n] += [c.box[1:] for c in _details(ps)]
        for c in _names(ps):
            named = True
            out[n].append(c.box[1:])
            hide.add(tuple(w.text.upper().strip(",.") for w in c.words if not PAN.search(w.text)))
    for page in pages:
        for w in page.words:
            if PAN.search(w.text.upper()) or "@" in w.text or kind != "bank_statement" and re.fullmatch(r"\d{12}|[X*]{4,}\d{3,}", w.text.upper()):
                out[page.n].append((w.x0, w.top, w.x1, w.bottom))
    for n, start in starts.items():
        for i, ln in enumerate(ls_all[n][:start]):
            kept = _head_kept(ln, ls_all[n][i - 1] if i else [])
            out[n] += [c.box[1:] for c in ln if c not in kept]
        named = True
    for n, ls in ls_all.items():                       # the same name wherever else it is printed
        for ln in ls:
            ws = [w for c in ln for w in c.words]
            up = [w.text.upper().strip(",.") for w in ws]
            for h in hide:
                for i in range(len(up) - len(h) + 1):
                    if h and tuple(up[i:i + len(h)]) == h:
                        out[n] += [(w.x0, w.top, w.x1, w.bottom) for w in ws[i:i + len(h)]]
    return out if named else None
