# Financial statements of a self-employed applicant: from the lines as read to figures, and against the ITR
# (combined plan step 3, ADR-026).
#
# The model reader copies the lines of a profit and loss account, a balance sheet and a computation of income, and
# nothing else (appraisal/readers.py, FinancialsModelReader). This code, never the model:
#   1. turns the text into rupees (a statement in Rs lakhs is scaled here, not by the model);
#   2. checks each document adds up. One that does not gives no figures at all, as with the bank statement;
#   3. names each line it knows (sales, debtors, cash credit...) and works out the totals step 4's ratios need;
#   4. sets the documents against each other and against the confirmed returns, year by year:
#        profit in the P&L -> profit in the capital account -> profit the computation starts from
#        -> gross total income and total income in the computation -> the same two in the return.
#      Each break is a Conflict that refers the case until an officer looks into it and clears it, with a reason.
# Years are compared by the date they end: assessment year 2026-27 is the year ended 31 March 2026. A "Tax Year" label
# (Income-tax Act, 2025) is never taken for an assessment year.
#
# Two numbers here are Claude's defaults, not Anurag's decisions: PROFIT_TOLERANCE (the draft business policy's 1%,
# DB-BL-003, used for home loans too) and ITR_ROUNDING.
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from precheck.engine import _rupees as _rs
from precheck.slip_text import _GROUPED, assessment_year, date

PROFIT_TOLERANCE = 0.01        # the two profits may differ by 1% of the computation's
ITR_ROUNDING = 10              # rupees: a return's total income is rounded to the nearest ten
MAX_RUPEES = 100_000_000_000   # Rs 10,000 crore: anything larger is a misread or a wrong unit

# ---------------------------------------------------------------- text -> values
UNITS = (("lakhs", 100_000, r"\b(lakhs?|lacs?)\b"), ("thousands", 1_000, r"\b(thousands?|'?000s?)\b"),
         ("crores", 10_000_000, r"\b(crores?|cr)\b"))
SCALE = {"rupees": 1} | {u: n for u, n, _ in UNITS}

def unit(s) -> str | None:
    """'(Rs in lakhs)' -> lakhs; '(Amounts in Rs)' -> rupees; two units, or neither, -> None."""
    if not isinstance(s, str):
        return None
    hits = [u for u, _, pat in UNITS if re.search(pat, s, re.I)]
    if hits:
        return hits[0] if len(hits) == 1 else None
    return "rupees" if re.search(r"\b(rs|inr|rupees?)\b|₹", s, re.I) else None

def amount(s, scale: int = 1) -> int | None:
    """'1,43,83,000' -> 14383000; '12.40' in lakhs -> 1240000; '(5,000)' or '-5,000' -> -5000; '-' or 'nil' -> 0.
    None for anything that is not exactly one amount, or is not whole rupees once scaled (paise are dropped)."""
    if not isinstance(s, str):
        return None
    t = re.sub(r"^(rs\.?|inr|₹)\s*", "", s.strip(), flags=re.I).removesuffix("/-").strip()
    if t.lower() in ("-", "–", "—", "nil"):
        return 0
    negative = False
    if m := re.fullmatch(r"\((.+)\)|-\s*(.+)", t):
        negative, t = True, (m[1] or m[2]).strip()
    whole, dot, frac = t.partition(".")
    if not _GROUPED.fullmatch(whole) or (dot and not re.fullmatch(r"\d{1,2}", frac)):
        return None
    try:
        v = Decimal(whole.replace(",", "") + dot + frac) * scale
    except InvalidOperation:
        return None
    n = int(v)
    return None if n > MAX_RUPEES else -n if negative else n

def _label(s) -> str | None:
    """The line's name without a ledger's 'To' or 'By', or a computation's 'Add:' or 'Less:'."""
    if not isinstance(s, str) or not s.strip():
        return None
    return re.sub(r"^(to|by)\s+(?=\S)|^(add|less)\s*:\s*", "", " ".join(s.split()), flags=re.I)[:120] or None

def _rows(rows, scale, cells) -> list | None:
    """Each row -> {label, *cells}, or None in its place if it is not one label and its amounts."""
    if not isinstance(rows, list):
        return None
    out = []
    for r in rows:
        v = {"label": _label(r.get("label"))} | {c: amount(r.get(c), scale) for c in cells} if isinstance(r, dict) else {}
        out.append(v if v and None not in v.values() else None)
    return out

def _head(p) -> dict:
    c = p.get("certified_by")
    return {"unit": unit(p.get("unit")), "year_ended": date(p.get("year_ended")),
            "previous_year_ended": date(p.get("previous_year_ended")),
            "certified_by": " ".join(c.split())[:200] if isinstance(c, str) and c.strip() else None}

def _statement(p, rows, amounts) -> dict:
    """No unit read, no amounts: a figure in lakhs taken as rupees would be wrong by a hundred thousand times."""
    h = _head(p)
    n = SCALE.get(h["unit"])
    return h | {k: _rows(p.get(k), n, ("amount", "previous")) if n else None for k in rows} \
        | {k: amount(p.get(k), n) if n else None for k in amounts}

PL_ROWS, PL_AMOUNTS = ("income", "expenses"), ("net_profit", "net_profit_previous")
BS_ROWS = ("liabilities", "assets")
BS_AMOUNTS = ("opening_capital", "opening_capital_previous", "profit_to_capital", "profit_to_capital_previous",
              "drawings", "drawings_previous")
HEAD = ("unit", "year_ended", "previous_year_ended", "certified_by")
COMP_ROWS = ("added", "deducted", "other_income")
COMP_AMOUNTS = ("net_profit", "business_income", "gross_total_income", "deductions", "total_income")
# kind -> the fields the reader copies, which are also the values code gives back
FIELDS = {"profit_and_loss": HEAD + PL_ROWS + PL_AMOUNTS, "balance_sheet": HEAD + BS_ROWS + BS_AMOUNTS,
          "computation": ("assessment_year",) + COMP_ROWS + COMP_AMOUNTS}

def profit_and_loss_values(p: dict) -> dict:
    return _statement(p, PL_ROWS, PL_AMOUNTS)

def balance_sheet_values(p: dict) -> dict:
    v = _statement(p, BS_ROWS, BS_AMOUNTS)             # '(1,50,000)' for drawings only says they were taken off
    return v | {k: abs(v[k]) if v[k] is not None else None for k in ("drawings", "drawings_previous")}

def computation_values(p: dict) -> dict:
    """A computation of income is always in whole rupees."""
    ay = p.get("assessment_year")
    ay = None if isinstance(ay, str) and re.search(r"tax\s*year", ay, re.I) else assessment_year(ay)
    return {"assessment_year": ay} | {k: _rows(p.get(k), 1, ("amount",)) for k in COMP_ROWS} \
        | {k: amount(p.get(k)) for k in COMP_AMOUNTS}

CONVERT = {"profit_and_loss": profit_and_loss_values, "balance_sheet": balance_sheet_values,
           "computation": computation_values}

# ---------------------------------------------------------------- does it add up?
def _unread(v: dict, rows, amounts) -> list[str]:
    out = [f"{k.replace('_', ' ')} not read" for k in amounts if v.get(k) is None]
    for k in rows:
        if v.get(k) is None:
            out.append(f"{k.replace('_', ' ')} not read")
        elif bad := [i + 1 for i, r in enumerate(v[k]) if r is None]:
            out.append(f"{k.replace('_', ' ')}: lines not read: {', '.join(map(str, bad))}")
    return out

def _years(v: dict) -> list[str]:
    a, b = v.get("year_ended"), v.get("previous_year_ended")
    if v.get("unit") is None:
        return ["the unit (rupees, lakhs...) was not read"]
    if a is None or b is None:
        return ["a year-end date was not read"]
    if a[5:] != "03-31" or b[5:] != "03-31" or int(a[:4]) != int(b[:4]) + 1:
        return [f"the years ended {a} and {b} are not two financial years in a row"]
    return []

def _sum(rows, cell="amount") -> int:
    return sum(r[cell] for r in rows)

def profit_and_loss_problems(v: dict) -> list[str]:
    if out := _years(v) or _unread(v, PL_ROWS, PL_AMOUNTS):
        return out
    for cell, k, y in (("amount", "net_profit", "year_ended"), ("previous", "net_profit_previous", "previous_year_ended")):
        got = _sum(v["income"], cell) - _sum(v["expenses"], cell)
        if got != v[k]:
            out.append(f"year ended {v[y]}: income less expenses is {_rs(got)}, the net profit read is {_rs(v[k])}")
    return out

def balance_sheet_problems(v: dict) -> list[str]:
    if out := _years(v) or _unread(v, BS_ROWS, BS_AMOUNTS):
        return out
    capital = [r for r in v["liabilities"] if name_of(r["label"], LIABILITIES) == "capital"]
    if len(capital) != 1:
        return [f"{len(capital)} capital account lines, expected one"]
    for cell, s, y in (("amount", "", "year_ended"), ("previous", "_previous", "previous_year_ended")):
        li, at = _sum(v["liabilities"], cell), _sum(v["assets"], cell)
        if li != at:
            out.append(f"as at {v[y]}: liabilities are {_rs(li)}, assets are {_rs(at)}")
        close = v["opening_capital" + s] + v["profit_to_capital" + s] - v["drawings" + s]
        if close != capital[0][cell]:
            out.append(f"as at {v[y]}: the capital account comes to {_rs(close)}, the balance sheet shows {_rs(capital[0][cell])}")
    if not out and v["opening_capital"] != capital[0]["previous"]:
        out.append(f"this year's opening capital {_rs(v['opening_capital'])} is not last year's closing "
                   f"{_rs(capital[0]['previous'])}")
    return out

def computation_problems(v: dict) -> list[str]:
    if v.get("assessment_year") is None:
        return ["the assessment year was not read"]
    if out := _unread(v, COMP_ROWS, COMP_AMOUNTS):
        return out
    business = v["net_profit"] + _sum(v["added"]) - _sum(v["deducted"])
    gross = v["business_income"] + _sum(v["other_income"])
    for what, got, read in (("business income", business, v["business_income"]),
                            ("gross total income", gross, v["gross_total_income"]),
                            ("total income", v["gross_total_income"] - v["deductions"], v["total_income"])):
        if abs(got - read) > (ITR_ROUNDING if what == "total income" else 0):
            out.append(f"{what} comes to {_rs(got)}, the computation shows {_rs(read)}")
    return out

# ---------------------------------------------------------------- lines -> named figures
INCOME = (("sales", r"\b(sales|turnover|revenue from operations|(professional|gross) receipts|fees)\b"),
          ("closing_stock", r"\bclosing (stock|inventory)\b"))
EXPENSES = (("opening_stock", r"\bopening (stock|inventory)\b"), ("purchases", r"\bpurchases\b"),
            ("cash_credit_interest", r"\binterest\b.*\b(cash credit|cc|overdraft|od|working capital)\b"),
            ("term_loan_interest", r"\binterest\b.*\b(term|machinery|vehicle|equipment) loans?\b"),
            ("depreciation", r"\bdepreciation\b"))
LIABILITIES = (("capital", r"(?<!working )\bcapital\b"), ("term_loan_due_12_months", r"\bloans?\b.*\b(within|next) (12|twelve) months\b"),
               ("long_term_loans", r"\bterm loans?\b(?!.*\b(within|next)\b)"),
               ("cash_credit", r"\b(cash credit|overdraft)\b"),
               ("trade_creditors", r"\b(sundry|trade) (creditors|payables)\b"),
               ("expenses_payable", r"\b(expenses|salaries|statutory dues|taxes) payable\b|\boutstanding expenses\b"))
ASSETS = (("fixed_assets", r"\bfixed assets\b|\bproperty, plant\b"), ("intangible_assets", r"\b(goodwill|intangible)"),
          ("deposits", r"\bdeposits?\b"), ("stock", r"\b(stock|inventor(y|ies))\b"),
          ("debtors", r"\b(debtors|trade receivables)\b"), ("cash", r"\bcash\b"))
CURRENT_ASSETS = ("stock", "debtors", "cash")
CURRENT_LIABILITIES = ("term_loan_due_12_months", "cash_credit", "trade_creditors", "expenses_payable")

def name_of(label: str, names) -> str | None:
    """The one figure a line is, or None when it matches none or more than one."""
    hits = [k for k, pat in names if re.search(pat, label, re.I)]
    return hits[0] if len(hits) == 1 else None

@dataclass
class Year:
    """One year's figures (rupees). A total is None while a line that could belong in it has no name."""
    year_ended: str
    figures: dict
    unnamed: list[str] = field(default_factory=list)       # lines code does not know: listed for the officer

def figures(pl: dict, bs: dict) -> list[Year]:
    """This year and last, from a P&L and a balance sheet that both add up. Names as in business/cases_v0_1.json."""
    out = []
    for cell, s, y in (("amount", "", "year_ended"), ("previous", "_previous", "previous_year_ended")):
        got, unnamed = {}, []
        for rows, names, asks in ((pl["income"], INCOME, False), (pl["expenses"], EXPENSES, False),
                                  (bs["liabilities"], LIABILITIES, True), (bs["assets"], ASSETS, True)):
            for r in rows:
                k = name_of(r["label"], names)
                if k:
                    got[k] = got.get(k, 0) + r[cell]
                elif asks or re.search(r"\b(interest|finance cost)\b", r["label"], re.I):
                    unnamed.append(r["label"])             # it could change a ratio; other income or expenses cannot
        g = lambda k: got.get(k, 0)
        fig = {k: g(k) for k in ("depreciation", "cash_credit_interest", "term_loan_interest", "stock", "debtors",
                                 "trade_creditors", "cash_credit", "term_loan_due_12_months", "long_term_loans")}
        fig |= {"sales": got.get("sales"), "net_profit": pl["net_profit" + s], "drawings": bs["drawings" + s],
                "ebitda": None, "current_assets": None, "current_liabilities": None, "tangible_net_worth": None}
        if not unnamed:                                    # a proprietor's own tax is not in the business's P&L
            fig |= {"ebitda": fig["net_profit"] + g("depreciation") + g("cash_credit_interest") + g("term_loan_interest"),
                    "current_assets": sum(map(g, CURRENT_ASSETS)), "current_liabilities": sum(map(g, CURRENT_LIABILITIES)),
                    "tangible_net_worth": g("capital") - g("intangible_assets")}
        out.append(Year(pl[y], fig, unnamed))
    return out

# ---------------------------------------------------------------- against each other and against the return
def year_ended(ay: str) -> str:
    """Assessment year 2026-27 -> the year ended 2026-03-31."""
    return f"{ay[:4]}-03-31"

def compare(docs: dict, returns: list[dict], conflict, *, refer: str, check: str) -> list:
    """docs: {"profit_and_loss", "balance_sheet": values or None, "computations": [values]}, as the officer confirmed
    them; returns: the confirmed returns, latest first (precheck/documents.py ItrFields). `conflict` builds a Conflict
    (appraisal/conflicts.py, which calls this)."""
    out = []
    def add(kind, a, b, note, effect=check, rule=None):
        out.append(conflict(kind, rule, a, b, note, effect))
    pl, bs, comps = docs.get("profit_and_loss"), docs.get("balance_sheet"), list(docs.get("computations") or ())
    # 1. there, and adding up
    for name, v, problems in (("profit and loss account", pl, profit_and_loss_problems),
                              ("balance sheet", bs, balance_sheet_problems)):
        src = name.replace(" ", "_")
        if v is None:
            add("financials_missing", (src, None), ("file", "financials_2y"), f"no confirmed {name}", refer, "DB-HL-024")
        elif p := problems(v):
            add("financials_do_not_add_up", (src, "; ".join(p)), (src, None),
                f"the {name} as read does not add up, so no figure is taken from it: " + "; ".join(p), refer)
        elif v.get("certified_by") is None:
            add("not_certified", (src, None), ("file", "CA certificate"), f"the {name} shows no chartered accountant's "
                "certificate", rule="DB-HL-024")
    if not returns:
        add("return_missing", ("itr", None), ("file", "itr_2y"), "no confirmed return to set the statements against", refer,
            "DB-HL-024")
    good = {}
    for v in comps:
        if p := computation_problems(v):
            add("computation_does_not_add_up", ("computation", "; ".join(p)), ("computation", None),
                f"the computation for {v.get('assessment_year') or 'an unread year'} does not add up: " + "; ".join(p), refer)
        elif year_ended(v["assessment_year"]) in good:
            add("computation_twice", ("computation", v["assessment_year"]), ("computation", v["assessment_year"]),
                f"two computations for {v['assessment_year']}")
        else:
            good[year_ended(v["assessment_year"])] = v
    pl = pl if pl and not profit_and_loss_problems(pl) else None
    bs = bs if bs and not balance_sheet_problems(bs) else None
    # 2. the same two years as the latest two returns
    want = [year_ended(r["assessment_year"]) for r in returns[:2]]
    for src, v in (("profit_and_loss", pl), ("balance_sheet", bs)):
        if v and want and [v["year_ended"], v["previous_year_ended"]][:len(want)] != want:
            add("financial_year_differs", (src, v["year_ended"]), ("itr", want[0]),
                f"the {src.replace('_', ' ')} is for the year ended {v['year_ended']}; the latest return is for the year "
                f"ended {want[0]}")
    if pl and bs and pl["year_ended"] != bs["year_ended"]:
        add("statements_for_different_years", ("profit_and_loss", pl["year_ended"]), ("balance_sheet", bs["year_ended"]),
            f"the profit and loss account ends {pl['year_ended']}, the balance sheet {bs['year_ended']}")
    # 3. the profit, from the books to the return, for each year
    if pl and bs and pl["year_ended"] == bs["year_ended"]:
        for s, y in (("", "year_ended"), ("_previous", "previous_year_ended")):
            a, b = pl["net_profit" + s], bs["profit_to_capital" + s]
            if a != b:
                add("profit_differs_in_capital_account", ("profit_and_loss", a), ("balance_sheet", b),
                    f"year ended {pl[y]}: the profit and loss account shows a profit of {_rs(a)}, the capital account {_rs(b)}")
    if pl:
        for cell, s, y in (("amount", "", "year_ended"), ("previous", "_previous", "previous_year_ended")):
            c = good.get(pl[y])
            if c is None:
                continue
            a, b = pl["net_profit" + s], c["net_profit"]
            if abs(a - b) > PROFIT_TOLERANCE * abs(b):
                add("profit_differs_from_computation", ("profit_and_loss", a), ("computation", b),
                    f"year ended {pl[y]}: the profit and loss account shows a profit of {_rs(a)}, the computation starts "
                    f"from {_rs(b)}")
            books = sum(r[cell] for r in pl["expenses"] if name_of(r["label"], EXPENSES) == "depreciation")
            back = [r["amount"] for r in c["added"] if re.search(r"\bdepreciation\b", r["label"], re.I)]
            if back and abs(sum(back) - books) > PROFIT_TOLERANCE * books:
                add("depreciation_differs", ("profit_and_loss", books), ("computation", sum(back)),
                    f"year ended {pl[y]}: depreciation is {_rs(books)} in the profit and loss account, {_rs(sum(back))} "
                    f"in the computation")
    # 4. the computation against the return, for the two years the statements cover
    for r in returns[:2]:
        c = good.get(year_ended(r["assessment_year"]))
        if c is None:
            if not any(v.get("assessment_year") in (None, r["assessment_year"]) for v in comps):
                add("computation_missing", ("computation", None), ("itr", r["assessment_year"]),
                    f"no confirmed computation of income for {r['assessment_year']}, so the return cannot be traced to "
                    "the books", refer)
            continue
        for k in ("gross_total_income", "total_income"):
            if abs(c[k] - r[k]) > ITR_ROUNDING:
                add("computation_differs_from_return", ("computation", c[k]), ("itr", r[k]),
                    f"{r['assessment_year']}: {k.replace('_', ' ')} is {_rs(c[k])} in the computation, {_rs(r[k])} in the "
                    "return", rule="DB-HL-041")
    return out
