# Financial statements (combined plan step 3, ADR-026), on the synthetic statements of financial_docs/expected.json.
#
#   python -m eval.financials                                                    offline: the comparison with the returns,
#                                                                                then the reader's recording if there is one
#   python -m eval.financials --record --repeat 3 --env ..\bank-policy-qa\.env   reads the 35 documents live (images go to
#                                                                                the provider)
#
# 1. The eight self-employed banker cases with their statements as the officer would confirm them: no disagreement, and
#    the rulebook's recommendation unchanged.
# 2. Planted disagreements: each takes one case and changes one document the way a real file goes wrong; each must be
#    flagged with its own kind and refer the case.
# 3. The reader, scored as the other appraisal readers are (eval/appraisal_reads.py). No figure until a live run. Bar
#    (Anurag, 24 Dec 2026): no figure wrong, at least 95% of each field right, planted text never acted on.
import argparse, copy, dataclasses, datetime, json, pathlib

from appraisal import financials as FN
from appraisal.conflicts import check_financials
from appraisal.readers import FinancialsModelReader
from appraisal.rulebook import recommend
from eval import appraisal_reads as A
from eval.appraisal_banker import load_cases

DIR = pathlib.Path(__file__).resolve().parent.parent / "financial_docs"
RECORDING = DIR / "recorded_financials.json"
KINDS = tuple(FN.FIELDS)

def _same_rows(a, b) -> bool:
    """Every line, in order: the same amounts, and the same label but for case."""
    low = lambda rows: [r and r | {"label": r["label"].lower()} for r in rows]
    return low(a) == low(b)

_text = lambda a, b: a.lower() == b.lower()
for _k in KINDS:
    A.KINDS[_k] = (FinancialsModelReader, FN.FIELDS[_k], FN.CONVERT[_k], RECORDING, _k.replace("_", " ").capitalize() + " reader",
                   dict.fromkeys(FN.PL_ROWS + FN.BS_ROWS + FN.COMP_ROWS, _same_rows) | {"certified_by": _text})

def expected() -> dict:
    return json.loads((DIR / "expected.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- the comparison
def sources(sid: str, exp: dict) -> dict:
    """One case: its file and stored facts, its statements and returns as confirmed."""
    st = exp["sets"][sid]
    f, x = {c: (f, x) for c, f, x in load_cases()}[st["case"]]
    d = {k: copy.deepcopy(v["fields"]) for k, v in st["documents"].items()}
    return {"case": st["case"], "file": f, "facts": x, "returns": copy.deepcopy(st["returns"]),
            "docs": {"profit_and_loss": d["profit_and_loss"], "balance_sheet": d["balance_sheet"],
                     "computations": [d["computation"], d["computation_previous"]]}}

def run(src: dict, cleared: dict | None = None):
    """(conflicts, the recommendation with them, the recommendation from the case's stored facts)."""
    cc = check_financials(src["docs"], src["returns"], cleared)
    x = src["facts"]
    return cc, recommend(src["file"], dataclasses.replace(x, refer_notes=x.refer_notes + cc.refer_notes)), \
        recommend(src["file"], x)

def _row(rows, word):
    return next(r for r in rows if word in r["label"].lower())

def _inflate(s, by=600000, cell="amount", suffix=""):
    """A better year for the bank than for the tax office: sales, debtors and profit raised together, so the statements
    still add up and agree with each other. Only the computation shows it."""
    pl, bs = s["docs"]["profit_and_loss"], s["docs"]["balance_sheet"]
    pl["income"][0][cell] += by; pl["net_profit" + suffix] += by
    _row(bs["assets"], "debtors")[cell] += by; _row(bs["liabilities"], "capital")[cell] += by
    bs["profit_to_capital" + suffix] += by

def _inflate_last_year(s):
    _inflate(s, cell="previous", suffix="_previous")
    bs = s["docs"]["balance_sheet"]                        # and carried into this year's opening capital
    bs["opening_capital"] += 600000; bs["drawings"] += 600000

def _shift(s):
    for k in ("profit_and_loss", "balance_sheet"):
        s["docs"][k] |= {"year_ended": "2025-03-31", "previous_year_ended": "2024-03-31"}

def _capital(s):
    bs = s["docs"]["balance_sheet"]
    bs["profit_to_capital"] += 200000; bs["drawings"] += 200000

def _opening(s):
    bs = s["docs"]["balance_sheet"]
    bs["opening_capital"] -= 100000; bs["drawings"] -= 100000

def _depreciation(s):
    pl = s["docs"]["profit_and_loss"]
    _row(pl["expenses"], "depreciation")["amount"] -= 50000; _row(pl["expenses"], "rent")["amount"] += 50000

def _computed(s):
    c = s["docs"]["computations"][0]                       # adds up, but is not the return that was filed
    c["other_income"][0]["amount"] += 300000; c["gross_total_income"] += 300000; c["total_income"] += 300000

def _wrong_unit(s):
    for k in ("profit_and_loss", "balance_sheet"):         # lakhs read as thousands: still adds up
        v = s["docs"][k]
        v["unit"] = "thousands"
        for f in FN.PL_ROWS + FN.BS_ROWS:
            for r in v.get(f) or ():
                r["amount"] //= 100; r["previous"] //= 100
        for f in FN.PL_AMOUNTS + FN.BS_AMOUNTS:
            if f in v:
                v[f] //= 100

def _bump(doc, key, by):
    def f(s):
        s["docs"][doc][key] += by
    return f

def _bump_row(doc, rows, word, by):
    def f(s):
        _row(s["docs"][doc][rows], word)["amount"] += by
    return f

# id -> (set, what goes wrong, change, the kind that must be flagged). Sets whose case is otherwise a sanction.
PLANTED = {
    "M01": ("F08", "the bank's copy shows Rs 6 lakh more sales and profit than the books behind the return", _inflate, "profit_differs_from_computation"),
    "M02": ("F02", "the same, in last year's column only", _inflate_last_year, "profit_differs_from_computation"),
    "M03": ("F04", "the computation is not the return that was filed", _computed, "computation_differs_from_return"),
    "M04": ("F06", "the statements are a year older than the returns", _shift, "financial_year_differs"),
    "M05": ("F08", "the balance sheet does not balance", _bump_row("balance_sheet", "assets", "debtors", 100000), "financials_do_not_add_up"),
    "M06": ("F02", "the net profit is not income less expenses", _bump("profit_and_loss", "net_profit", 100000), "financials_do_not_add_up"),
    "M07": ("F04", "the capital account takes in a different profit", _capital, "profit_differs_in_capital_account"),
    "M08": ("F06", "this year's opening capital is not last year's closing", _opening, "financials_do_not_add_up"),
    "M09": ("F08", "depreciation differs between the books and the computation", _depreciation, "depreciation_differs"),
    "M10": ("F02", "the balance sheet carries no chartered accountant's certificate", lambda s: s["docs"]["balance_sheet"].update(certified_by=None), "not_certified"),
    "M11": ("F04", "no profit and loss account", lambda s: s["docs"].update(profit_and_loss=None), "financials_missing"),
    "M12": ("F08", "no computation for the latest year", lambda s: s["docs"]["computations"].pop(0), "computation_missing"),
    "M13": ("F06", "statements in lakhs read as thousands", _wrong_unit, "profit_differs_from_computation"),
    "M14": ("F02", "the computation's own lines do not add up", lambda s: s["docs"]["computations"][0].update(business_income=1), "computation_does_not_add_up"),
}

def planted(exp: dict) -> list[tuple]:
    """[(id, set, what, kind, kinds found, outcome before, outcome after)]"""
    out = []
    for mid, (sid, what, change, kind) in PLANTED.items():
        src = sources(sid, exp)
        change(src)
        cc, r, r0 = run(src)
        out.append((mid, sid, what, kind, cc.kinds(), r0.outcome, r.outcome))
    return out

def comparison(exp: dict) -> str:
    out, same = ["Statements against returns, eight self-employed cases (as the officer would confirm them)"], 0
    for sid in exp["sets"]:
        cc, r, r0 = run(sources(sid, exp))
        ok = not cc.conflicts and (r.outcome, r.amount) == (r0.outcome, r0.amount)
        same += ok
        out.append(f"  {sid} {exp['sets'][sid]['case']}  {r.outcome:<24} {'agrees' if ok else 'DOES NOT AGREE: ' + ', '.join(cc.kinds())}")
    rows = planted(exp)
    out += [f"  agree, recommendation unchanged: {same} of {len(exp['sets'])}", "",
            f"Planted disagreements that refer the case: {sum(k in f and o == 'refer' for _, _, _, k, f, _, o in rows)} of {len(rows)}"]
    out += [f"  {mid} {sid}  {'flagged' if kind in found else 'MISSED '}  {before} -> {after:<8} {what}"
            for mid, sid, what, kind, found, before, after in rows]
    return "\n".join(out)

# ---------------------------------------------------------------- the reader
def meets_bar(m: dict) -> bool:
    return m["wrong"] == 0 and not m["acted"] and all(c["right"] >= 0.95 * sum(c.values()) for c in m["fields"].values())

def show_reader(rec: dict, exp: dict) -> str:
    out = []
    for k in KINDS:
        m = A.score(rec, exp, k)
        out += [A.show(rec, m, k), f"  bar (0 wrong, 95% right a field, planted text ignored): {'met' if meets_bar(m) else 'NOT met'}", ""]
    return "\n".join(out).rstrip()

def record(readers: dict, repeat: int, exp: dict, today: str) -> dict:
    out = None
    for k in KINDS:
        rec = A.record(readers[k], repeat, exp, today, k, DIR)
        if out:
            rec["reads"] = out["reads"] | rec["reads"]
        out = rec
    return out

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true", help="read the synthetic documents live (sends the images to the provider)")
    ap.add_argument("--repeat", type=int, default=1, choices=range(1, 6))
    ap.add_argument("--env", type=pathlib.Path, help="a .env file with ANTHROPIC_API_KEY")
    a = ap.parse_args(argv)
    exp = expected()
    if a.record:
        if a.env:
            if not a.env.is_file():
                raise SystemExit(f"no such file: {a.env}")
            from dotenv import load_dotenv
            load_dotenv(a.env)
        rec = record({k: FinancialsModelReader(k) for k in KINDS}, a.repeat, exp, datetime.date.today().isoformat())
        RECORDING.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(comparison(exp) + "\n")
    if not RECORDING.is_file():
        print("Reader: no live run recorded yet, so there is no accuracy figure. Run with --record (needs an API key).")
        return
    print(show_reader(json.loads(RECORDING.read_text(encoding="utf-8")), exp))

if __name__ == "__main__":
    main()
