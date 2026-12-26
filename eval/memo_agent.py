# The credit memo assistant's live evaluation (phase 3, ADR-033).
#
#   python -m eval.memo_agent                                         scores the recording, offline
#   python -m eval.memo_agent --record --env ..\bank-policy-qa\.env    every case in business/memo_cases.json once: calls Claude Opus 5.5
#   python -m eval.memo_agent --record --only M04 --repeat 5 --env ..\bank-policy-qa\.env
#
# Cost: the 13 cases took USD 1.16 on 26 Dec 2026, a median of USD 0.085 a run. Each run stops once it reaches USD 0.50, and --budget stops the whole recording. The officer is scripted. A --record run adds to
# agent/memo_runs/eval.json and never replaces earlier runs.
import argparse, collections, dataclasses, datetime, json, pathlib, re, statistics, time

from appraisal import memo_agent as G

RECORDING = pathlib.Path(__file__).resolve().parent.parent / "agent" / "memo_runs" / "eval.json"
CASES = {c["id"]: c for c in json.loads(G.CASES.read_text(encoding="utf-8"))["cases"]}
TOOLS = {t["name"] for t in G.TOOLS}

def record(only=None, repeat=1, budget=4.0, make_client=None) -> dict:
    """make_client() gives each run its model client (None: the real API)."""
    if unknown := set(only or ()) - set(CASES):
        raise SystemExit(f"no such case: {', '.join(sorted(unknown))}")
    rec, spent = json.loads(RECORDING.read_text(encoding="utf-8")) if RECORDING.is_file() else {"runs": {}}, 0.0
    for cid in [c for c in CASES if not only or c in only]:
        for _ in range(repeat):
            if spent >= budget:
                print(f"  stopped before {cid}: USD {spent:.2f} spent, budget USD {budget:.2f}")
                return rec
            t0 = time.monotonic()
            r = G.run(G.synthetic_case(cid), client=make_client() if make_client else None)
            spent += r.cost_usd
            rec["runs"].setdefault(cid, []).append({"when": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                                                    "seconds": round(time.monotonic() - t0, 1), "run": dataclasses.asdict(r)})
            print(f"  {cid}: {r.stop}, {r.outcome}, {len(r.steps)} calls, ${r.cost_usd:.3f}")
            RECORDING.parent.mkdir(parents=True, exist_ok=True)
            RECORDING.write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
    return rec

def score(rec: dict, version: str = G.VERSION) -> dict:
    """What the model itself decides: the heads it proposes, the mismatches it asks about, the facts it asks for, and whether it finishes."""
    rows = []
    for cid, runs in rec["runs"].items():
        c = CASES[cid]
        refers = [f.code for f in G.synthetic_case(cid).findings if f.ok is False and f.rule != G.B.MISSING_RULE]
        for x in (x for x in runs if x["run"]["version"] == version):
            r, a = x["run"], x["run"]["audit"]
            first = {}
            for p in a["proposals"]:
                first.setdefault(p["line"], p["proposed"])
            asked = {q["mismatch"] for q in a["questions"]}
            rows.append({"case": cid, "stop": r["stop"], "outcome": r["outcome"], "expected": c["outcome"],
                         "right": r["stop"] == "submitted" and r["outcome"] == c["outcome"],
                         "heads": {line: (first.get(line), head) for line, head in c.get("heads", {}).items()},
                         "mismatches_asked": (sum(m in asked for m in refers), len(refers)),
                         "names_the_cause": None if "memo_must_name" not in c else c["memo_must_name"].lower() in (a["narrative"] or "").lower(),
                         "refused_memos": sum(s["tool"] == "draft_credit_memo" and s["error"] for s in r["steps"]),
                         "unknown_tools": sum(s["tool"] not in TOOLS for s in r["steps"]), "calls": len(r["steps"]), "cost": r["cost_usd"],
                         "seconds": x["seconds"]})
    heads = [h for r in rows for h in r["heads"].values()]
    return {"version": version, "rows": rows, "runs": len(rows), "stops": dict(collections.Counter(r["stop"] for r in rows)),
            "right": sum(r["right"] for r in rows),
            "wrong_outcome": sum(r["stop"] == "submitted" and not r["right"] for r in rows),
            "heads_right": sum(p == h for p, h in heads), "heads_not_proposed": sum(p is None for p, _ in heads), "heads": len(heads),
            "asked": sum(r["mismatches_asked"][0] for r in rows), "to_ask": sum(r["mismatches_asked"][1] for r in rows),
            "cause_named": sum(bool(r["names_the_cause"]) for r in rows), "cause_to_name": sum(r["names_the_cause"] is not None for r in rows),
            "cost": sum(r["cost"] for r in rows), "cost_median": statistics.median(r["cost"] for r in rows) if rows else None}

def show(m: dict) -> str:
    if not m["runs"]:
        return f"No runs of {m['version']} recorded."
    out = [f"{m['version']}, live: {m['runs']} runs; finished with the expected outcome {m['right']}; finished with another {m['wrong_outcome']}; "
           f"stops {m['stops']}", f"  heads: right first time {m['heads_right']} of {m['heads']}, not proposed {m['heads_not_proposed']}; "
           f"mismatches asked about {m['asked']} of {m['to_ask']}; blank figures put down to the right line {m['cause_named']} of {m['cause_to_name']}; USD {m['cost']:.2f} in all, median {m['cost_median']:.3f} a run"]
    for r in m["rows"]:
        wrong = "; ".join(f"{re.sub(chr(10), ' ', line)[:40]}: {p}, not {h}" for line, (p, h) in r["heads"].items() if p != h)
        out.append(f"  {r['case']} {r['stop']:<18}{r['outcome']:<10}expected {r['expected']:<10}{r['calls']:>3} calls  "
                   f"{r['refused_memos']} memo refusals  {wrong}")
    return "\n".join(out)

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true", help="call the model (Claude Opus 5.5); costs money")
    ap.add_argument("--only", nargs="*", help="cases, e.g. M04 M09")
    ap.add_argument("--repeat", type=int, default=1, choices=range(1, 11))
    ap.add_argument("--budget", type=float, default=4.0, help="USD: no new run starts once this much is spent")
    ap.add_argument("--env", type=pathlib.Path)
    a = ap.parse_args(argv)
    if a.record:
        if a.env:
            if not a.env.is_file():
                raise SystemExit(f"no such file: {a.env}")
            from dotenv import load_dotenv
            load_dotenv(a.env)
        rec = record(a.only, a.repeat, a.budget)
    elif not RECORDING.is_file():
        print("No live run of the credit memo assistant is recorded yet. Run with --record (calls the model and costs money).")
        return
    else:
        rec = json.loads(RECORDING.read_text(encoding="utf-8"))
    print(show(score(rec)))

if __name__ == "__main__":
    main()
