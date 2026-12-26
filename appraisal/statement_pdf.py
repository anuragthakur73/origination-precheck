# A bank statement from a PDF: many pages, amounts with paise (ADR-029). The rows come as printed, from the text rules
# (precheck/pdf_text.py) or from the model reader page by page; this code makes values in PAISE, because a running balance
# only adds up with them, and hands them to appraisal/statement.py, whose checks and rules are unchanged. The figures come
# back in whole rupees, paise dropped, as the salary slip's net pay is read.
import re
from appraisal.statement import summarise
from precheck.pdf_text import CARRY, CLOSE, OPEN, day, norm, paise
from precheck.slip_text import month

CASH = re.compile(r"\bCASH\b.*\bDEP(OSIT)?\b|\bBY CASH\b|\bCDM\b|\bCASH DEP", re.I)
HEAD = ("period_from", "period_to", "opening_balance", "closing_balance")

def _month(s):
    return month(s) or (d[:7] if (d := day(s)) else None)

def _row(r) -> dict | None:
    if not isinstance(r, dict):
        return None
    side = lambda k: abs(v) if (v := paise(r[k])) is not None else None
    dr, cr = (side(k) if isinstance(r.get(k), str) and r[k].strip() else 0 for k in ("debit", "credit"))
    d, bal, text = day(r.get("date")), paise(r.get("balance")), r.get("narration")
    text = " ".join(text.split())[:200] if isinstance(text, str) and text.strip() else None
    if None in (d, bal, dr, cr, text) or (dr > 0) == (cr > 0):
        return None
    return {"date": d, "narration": text, "debit": dr, "credit": cr, "balance": bal}

def _said(found: list, last=None):
    """The one thing the pages say of the whole statement. found: (as printed, its value, what the page's own rows would give).
    A reader shown one page may give that page's own months or last balance as if they were the statement's. Such a value
    says nothing new, so it counts only if no page says more and all agree, or it is the last page's closing balance."""
    more = [(p, v) for p, v, own in found if v != own]
    if more:
        return more[0][0] if all(v == more[0][1] for _, v in more) else None
    if last is not None:
        return last
    return found[0][0] if found and all(v == found[0][1] for _, v, _ in found) else None

def join(pages: list[dict]) -> dict:
    """One table from the model's reading of each page: balances carried between pages are not transactions; the period and
    the balances are the statement's own, not one page's."""
    rows, opening, own = [], None, []
    for p in pages:
        mine, closing = [], p.get("closing_balance")
        for r in p.get("rows") or []:
            label = norm(r.get("narration") or "")
            if CARRY.fullmatch(label) and not (r.get("debit") or r.get("credit")):
                if OPEN.fullmatch(label) and opening is None:
                    opening = r.get("balance")
                elif CLOSE.fullmatch(label):
                    closing = closing or r.get("balance")
            else:
                mine.append(r)
        rows += mine
        own.append((mine, closing))
    days = [d for r in rows if (d := day(r.get("date")))]
    back = bool(days) and days[0] > days[-1]           # newest first: the statement ends on its first page
    periods, closings, last = [], [], None
    for p, (mine, closing) in list(zip(pages, own))[::-1 if back else 1]:
        months = sorted(d[:7] for r in mine if (d := day(r.get("date"))))
        if p.get("period_from") or p.get("period_to"):
            pair = (p.get("period_from"), p.get("period_to"))
            periods.append((pair, tuple(map(_month, pair)), (months[0], months[-1]) if months else None))
        if closing:
            closings.append((closing, paise(closing), paise(mine[0 if back else -1].get("balance")) if mine else None))
        last = closing                                 # of the page the statement ends on, None if it gives none
    a, b = _said(periods) or (None, None)
    openings = []                                      # as printed; one equal to the balance the page before it in time ended on is
    for i, p in enumerate(pages):                      # only brought forward to this page, not the statement's
        before = own[i + 1:] if back else own[:i][::-1]
        ended = next((mine[0 if back else -1].get("balance") for mine, _ in before if mine), None)
        if p.get("opening_balance") and (ended is None or paise(p["opening_balance"]) != paise(ended)):
            openings.append(p["opening_balance"])
    return {"period_from": a, "period_to": b, "opening_balance": (openings[0] if openings else None) or opening,
            "closing_balance": _said(closings, last) if last or any(v != o for _, v, o in closings) else None, "rows": rows or None}

def values(printed: dict) -> dict:
    """Balances and rows in paise; rows oldest first, whichever way the bank prints them."""
    rows = [_row(r) for r in printed["rows"]] if isinstance(printed.get("rows"), list) else None
    if rows and None not in rows and rows[0]["date"] > rows[-1]["date"]:
        rows = rows[::-1]
    return {"period_from": _month(printed.get("period_from")), "period_to": _month(printed.get("period_to")),
            "opening_balance": paise(printed.get("opening_balance")), "closing_balance": paise(printed.get("closing_balance")), "rows": rows}

def sides(v: dict) -> dict:
    """The model's rows, with an amount it put in the wrong one of the debit and credit columns moved to the other. Only the
    printed balances decide: the row's balance must have moved by exactly that amount the other way, and with the moves every
    balance must add up from the opening to the closing one; otherwise nothing is moved. `moved` names the rows, and figures()
    gives none for such a statement: a page altered to say credit for debit looks just the same."""
    rows, bal, moved = v["rows"], v["opening_balance"], []
    if not rows or None in rows or bal is None or v["closing_balance"] != rows[-1]["balance"]:
        return v
    out = []
    for i, r in enumerate(rows, 1):
        step = r["balance"] - bal
        if step == r["debit"] - r["credit"]:
            r = r | {"debit": r["credit"], "credit": r["debit"]}
            moved.append(f"row {i} ({r['date']})")
        elif step != r["credit"] - r["debit"]:
            return v
        out.append(r); bal = r["balance"]
    return v | {"rows": out, "moved": moved} if moved else v

def _months(a: str, b: str) -> list[str]:
    i, j = (int(x[:4]) * 12 + int(x[5:]) - 1 for x in (a, b))
    return [f"{n // 12}-{n % 12 + 1:02d}" for n in range(i, j + 1)]

def figures(v: dict) -> dict:
    """What the statement says, in rupees, or why it says nothing. `problems` empty means every balance was checked."""
    s = summarise(v)
    if not s.ready:                                    # its messages hold paise figures; say where, not how much
        why = re.sub(r": expected .*", "", s.problems[0])
        return {"ready": False, "problems": [re.sub(r"closing balance .*", "closing balance is not the last row's", why)]}
    if v.get("moved"):
        return {"ready": False, "problems": ["debit and credit as read do not fit the balance at " + ", ".join(v["moved"])]}
    rows = v["rows"]
    seen = sorted({r["date"][:7] for r in rows})
    a, b = v["period_from"], v["period_to"]
    notices = []
    if a and b:
        if outside := [m for m in seen if not a <= m <= b]:
            return {"ready": False, "problems": ["transactions outside the statement's own period: " + ", ".join(outside)]}
        if quiet := [m for m in _months(a, b) if m not in seen]:
            notices.append("no transaction printed in: " + ", ".join(quiet))
    else:
        notices.append("the statement's period was not read")
    rs = lambda p: p // 100
    return {"ready": True, "problems": [], "notices": notices, "months": _months(a, b) if a and b else seen,
            "salary_credits": {m: rs(x) for m, x in s.salary_credits.items()},
            "emi_debits": [e | {"monthly": rs(e["monthly"])} for e in s.emi_debits],
            "bounces": [x | {"amount": rs(x["amount"])} for x in s.bounces],
            "average_month_end_balance": rs(s.average_month_end_balance),
            "total_credits": rs(sum(r["credit"] for r in rows)),
            "cash_deposits": rs(sum(r["credit"] for r in rows if CASH.search(r["narration"]))), "transactions": len(rows)}
