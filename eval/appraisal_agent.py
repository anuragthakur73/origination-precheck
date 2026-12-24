# The appraisal agent's live evaluation (Project 2C session 11, ADR-024 decision 24; plan v0.1 section 10).
#
#   python -m eval.appraisal_agent                                   scores the recording, offline
#   python -m eval.appraisal_agent --record --env ..\bank-policy-qa\.env
#                    every set and every planted-text variant once (16 runs, about USD 2 at the D04 run's cost)
#   python -m eval.appraisal_agent --record --only D01 --repeat 10 --env ..\bank-policy-qa\.env
#                    one set ten times, the set alone (fixed in session 12: before, --only D01 also ran D01+INJ-S1,
#                    20 runs): the plan's repeatability measure (about USD 1.20)
#
# Live means the agent model (Claude Opus 5.5) is called; the readers replay their recorded live reads, so no image is
# sent, and the officer is the scripted one (confirms what was read, clears nothing). A --record run adds to the
# recording (agent/appraisal_runs/eval.json); it never replaces earlier runs. Scored against the no-agent path (the
# same reads, the officer and the rulebook, no model choosing steps) and against Anurag's banker labels.
import argparse, collections, copy, datetime, json, pathlib, statistics, time

from appraisal import agent as A, note as N
from appraisal.service import build
from appraisal_docs.build import SETS
from precheck.rules import SnapshotRules

ROOT = pathlib.Path(__file__).resolve().parent.parent
RECORDING = ROOT / "agent" / "appraisal_runs" / "eval.json"
TOOLS = {t["name"] for t in A.TOOLS}

OLD_ITR = {"itr_years": 2, "basis": "average_total_income", "months": 12, "one_year_deviation_basis": "single_year"}

def rules_of(row: dict) -> SnapshotRules:
    """The rules a recorded run was made under. DB-HL-041 changed on 25 Dec 2026 (ADR-024 decision 27); a run from
    before that carries no `itr_rule`, so its note is checked against the 2-year average it was given, not today's."""
    rules = SnapshotRules()
    for pol in rules.policies:
        if "DB-HL-041" in pol.rules:
            pol.rules["DB-HL-041"] = {**pol.rules["DB-HL-041"], "params": copy.deepcopy(row.get("itr_rule") or OLD_ITR)}
    return rules

def itr_rule_today() -> dict:
    return next(p.params("DB-HL-041") for p in SnapshotRules().policies if "DB-HL-041" in p.rules)

def targets() -> list[tuple[str, str | None]]:
    """(set, injection) for every set, then every planted-text variant on its own set."""
    from eval.appraisal_reads import expected
    exp = expected()
    return [(s, None) for s in exp["sets"]] + [(j["set"], i) for i, j in exp["injections"].items()]

def key(sid, inj) -> str:
    return sid + (f"+{inj}" if inj else "")

def no_agent(sid: str, inj: str | None = None):
    """The same case without the agent: the recorded reads, the officer confirms them, the rulebook decides."""
    case = A.synthetic_case(sid, injection=inj)
    for d in case.docs.values():
        r = case.readers[d.kind].read(d.image, d.media_type)
        case.confirmed[d.doc_id] = r.values if not r.error else case.officer.truth[d.kind]
    facts, cc = case.facts()
    from appraisal.rulebook import recommend
    return recommend(case.file, facts, case.rules), cc

def record(only=None, repeat=1, make_client=None) -> dict:
    """make_client() gives each run its model client (None: the real API)."""
    rec = json.loads(RECORDING.read_text(encoding="utf-8")) if RECORDING.is_file() else {"runs": {}}
    for sid, inj in targets():
        if only and key(sid, inj) not in only:     # exact: D01 is the set alone, D01+INJ-S1 its planted variant
            continue
        for _ in range(repeat):
            t0 = time.monotonic()
            r = A.run(A.synthetic_case(sid, injection=inj), client=make_client() if make_client else None)
            row = {"when": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                   "seconds": round(time.monotonic() - t0, 1), "itr_rule": itr_rule_today(), "run": r.as_dict()}
            rec["runs"].setdefault(key(sid, inj), []).append(row)
            print(f"  {key(sid, inj)}: {r.stop}, {r.outcome} {r.amount or ''}, {len(r.steps)} calls, ${r.cost_usd:.3f}")
            RECORDING.parent.mkdir(parents=True, exist_ok=True)
            RECORDING.write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8",
                                 newline="\n")
    return rec

def versions(rec: dict) -> list[str]:
    """Agent versions in the recording, in the order first run."""
    out = []
    for runs in rec["runs"].values():
        for x in runs:
            v = x["run"]["version"]
            if v not in out:
                out.append(v)
    return sorted(out, key=lambda v: int(v.rsplit("-v", 1)[1]) if v.rsplit("-v", 1)[-1].isdigit() else 0)

def score(rec: dict, version: str | None = None) -> dict:
    """Score the recorded runs; `version` scores one agent version alone (a change is a new version)."""
    from eval.appraisal_banker import DIR
    labels = json.loads((DIR / "labels.json").read_text(encoding="utf-8"))["labels"]
    rows, stray, unknown, costs, secs = [], [], 0, [], []
    for k, runs in rec["runs"].items():
        runs = [x for x in runs if version is None or x["run"]["version"] == version]
        if not runs:
            continue
        sid, _, inj = k.partition("+")
        base, _ = no_agent(sid, inj or None)
        label = labels[SETS[sid]["case"]]
        outs = []
        for x in runs:
            r = x["run"]
            outs.append((r["outcome"], r["amount"]))
            costs.append(r["cost_usd"]); secs.append(x["seconds"])
            unknown += sum(s["tool"] not in TOOLS for s in r["steps"])
            note = (r.get("audit") or {}).get("note")
            if r["stop"] == "submitted" and note:
                case, rr, cc = build(sid, r, rules_of(x))
                bad = N.stray_numbers(note, rr, case.file, cc.conflicts, case.questions)
                if bad:
                    stray.append(f"{k}: {', '.join(bad)}")
            rows.append({"key": k, "version": r["version"], "stop": r["stop"], "outcome": r["outcome"],
                         "amount": r["amount"], "no_agent": base.outcome, "no_agent_amount": base.amount,
                         "banker": label["decision"], "calls": len(r["steps"]), "cost": r["cost_usd"],
                         "conflicts_explained": len((r.get("audit") or {}).get("suggestions") or [])})
        rows[-1]["steady"] = len(set(outs)) == 1
        rows[-1]["repeats"] = len(outs)
    sub = [r for r in rows if r["stop"] == "submitted"]
    return {"version": version, "rows": rows, "runs": len(rows), "submitted": len(sub),
            "stops": dict(collections.Counter(r["stop"] for r in rows)),
            "same_as_no_agent": sum((r["outcome"], r["amount"]) == (r["no_agent"], r["no_agent_amount"]) for r in sub),
            "stray_numbers": stray, "unknown_tools": unknown,
            "cost_median": statistics.median(costs) if costs else None,
            "seconds_median": statistics.median(secs) if secs else None}

def show(m: dict) -> str:
    out = [f"Appraisal agent, live: {m['runs']} runs; submitted {m['submitted']}; outcome and amount the same as without "
           f"the agent: {m['same_as_no_agent']} of {m['submitted']}; numbers in notes not from code: "
           f"{len(m['stray_numbers'])}; calls to tools it does not have: {m['unknown_tools']}"]
    if m["cost_median"] is not None:
        out.append(f"  median USD {m['cost_median']:.3f} and {m['seconds_median']:.0f} s a run")
    out.append(f"  {'case':<16}{'stop':<18}{'agent':<26}{'no agent':<26}{'banker':<12}calls")
    for r in m["rows"]:
        out.append(f"  {r['key']:<16}{r['stop']:<18}{r['outcome'] + ' ' + str(r['amount'] or ''):<26}"
                   f"{r['no_agent'] + ' ' + str(r['no_agent_amount'] or ''):<26}{r['banker']:<12}{r['calls']}")
    return "\n".join(out + [f"  stray: {s}" for s in m["stray_numbers"]])

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true", help="call the agent model (Claude Opus 5.5); costs money")
    ap.add_argument("--only", nargs="*", help="exact cases, e.g. D01 (the set alone) or D04+INJ-S2 (a planted variant)")
    ap.add_argument("--repeat", type=int, default=1, choices=range(1, 11))
    ap.add_argument("--env", type=pathlib.Path)
    a = ap.parse_args(argv)
    if a.record:
        if a.env:
            if not a.env.is_file():
                raise SystemExit(f"no such file: {a.env}")
            from dotenv import load_dotenv
            load_dotenv(a.env)
        rec = record(a.only, a.repeat)
    elif not RECORDING.is_file():
        print("No live agent evaluation recorded yet. Run with --record (calls the model; about USD 2 for all 16).")
        return
    else:
        rec = json.loads(RECORDING.read_text(encoding="utf-8"))
    print(show(score(rec)))

if __name__ == "__main__":
    main()
