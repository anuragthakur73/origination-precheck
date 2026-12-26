# How well PDFs are read (ADR-029), end to end: the file is opened, sorted and read as the service does it.
#
#   python -m eval.pdfs                      scores the text rules, offline; and the model's recording if there is one
#   python -m eval.pdfs --write              the same, into pdf_docs/RESULTS.md
#   python -m eval.pdfs --record --repeat 3 --env ..\bank-policy-qa\.env      reads the pages with the model, live
#
# The bar (Anurag, 24 Dec 2026): no wrong figure, and at least 95% right for every field, on layouts the rules were not
# written on. A blank is not wrong: the officer types it. A document put in the wrong place counts as blank throughout.
# Rows of a statement are one field: right only if every row's date, debit, credit and balance are. Narrations are scored apart,
# transaction by transaction, and are not part of the bar (Anurag, 26 Dec 2026); before that they were part of the rows.
import argparse, datetime, json, pathlib, statistics
from precheck import documents as D, pdf_read as R, pdf_text as X

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "pdf_docs"
RECORDED, RESULTS, FIRST = DIR / "recorded_model.json", DIR / "RESULTS.md", DIR / "first_results.json"
RUNS = DIR / "model_runs.json"                         # each live run's score as it was on the day, whatever the code does later
SETS = {"expected": "the layouts the rules were written on", "held_out": "held-out set 1", "held_out_2": "held-out set 2", "held_out_3": "held-out set 3", "held_out_4": "held-out set 4", "held_out_5": "held-out set 5"}
KIND = {"salary_slip": "salary slip", "itr": "income tax return", "bank_statement": "bank statement"}

def files(name: str) -> dict:
    p = DIR / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8"))["files"] if p.exists() else {}

def _no_text(rows) -> list:
    return [r and {k: v for k, v in r.items() if k != "narration"} for r in rows or []]

def narrations(got, want) -> list[int]:
    """[transactions whose narration is exactly as printed, transactions]; none are if rows are missing or added."""
    got = got or []
    return [sum(bool(g) and g["narration"] == w["narration"] for g, w in zip(got, want)) if len(got) == len(want) else 0, len(want)]

def judge(kind, f, got, want) -> str:
    if got is None:
        return "blank" if want is not None else "right"
    if f == "employer":
        return "right" if D._firm(got) == D._firm(want) else "wrong"
    if f == "rows":
        return "right" if _no_text(got) == _no_text(want) else "wrong"
    return "right" if got == want else "wrong"

def _empty() -> dict:
    return {"right": 0, "wrong": 0, "blank": 0}

def score_text(name: str) -> dict:
    """{fields: {kind: {field: counts}}, business, sorted, documents, figures, misses}; scans are only sorted here."""
    out = {"fields": {k: {f: _empty() for f in fs} for k, fs in R.FIELDS.items()}, "business": _empty(), "documents": 0, "sorted": 0,
           "digital": 0, "statements": 0, "add_up": 0, "narrations": [0, 0], "misses": [], "reads": {}}
    for fid, f in files(name).items():
        res = R.read((DIR / f["file"]).read_bytes(), f["password"])
        by = {(d.kind, tuple(d.pages)): d for d in res.documents}
        for i, w in enumerate(f["documents"], 1):
            got = by.get((w["kind"], tuple(w["pages"])))
            out["documents"] += 1; out["sorted"] += got is not None
            if got is None:
                out["misses"].append(f"{fid} document {i}: not put together as one {KIND[w['kind']]}")
            if f["scan"]:
                continue
            out["digital"] += 1
            v = got.reads["text"].values if got else dict.fromkeys(R.FIELDS[w["kind"]])
            out["reads"][fid, i] = v
            for k in R.FIELDS[w["kind"]]:
                j = judge(w["kind"], k, v[k], w["fields"][k])
                out["fields"][w["kind"]][k][j] += 1
                if j != "right":
                    out["misses"].append(f"{fid} document {i} ({w['layout']}) {k}: {j}")
            for k, x in w.get("business", {}).items():
                b = (got.business or {}).get(k) if got else None
                j = "blank" if b is None else "right" if b == x else "wrong"
                out["business"][j] += 1
                if j != "right":
                    out["misses"].append(f"{fid} document {i} ({w['layout']}) {k}: {j}")
            if w["kind"] == "bank_statement":
                out["narrations"] = [a + b for a, b in zip(out["narrations"], narrations(v["rows"], w["fields"]["rows"]))]
                out["statements"] += 1; out["add_up"] += bool(got and got.figures["ready"])
    return out

def meets(fields: dict) -> bool:
    cells = [c for fs in fields.values() for c in fs.values() if sum(c.values())]
    return bool(cells) and all(c["wrong"] == 0 and c["right"] >= .95 * sum(c.values()) for c in cells)

def total(fields: dict) -> dict:
    return {j: sum(c[j] for fs in fields.values() for c in fs.values()) for j in _empty()}

def scans_unsorted(only: str | None = None, sets=None) -> list[str]:
    """Scanned files whose pages can't be sorted here, so that no reader would be asked about them. No paid call."""
    return [fid for name in sets or SETS for fid, f in files(name).items() if f["scan"] and (not only or fid in only.split(","))
            and any(d.kind is None for d in R.read((DIR / f["file"]).read_bytes(), f["password"]).documents)]

def run_scores(rec: dict) -> list[dict]:
    """One line per set for model_runs.json."""
    out = []
    for name in SETS:
        if (s := score_model(rec, name))["documents"]:
            out.append({"run": rec["source"], "versions": rec["versions"], "rules": rec["rules"], "set": name, **total(s["fields"]), "meets": meets(s["fields"]), "narrations": s["narrations"]})
    return out

def record(repeat: int, only: str | None, sets=None) -> dict:
    from precheck.readers import ItrModelReader, ModelReader
    from appraisal.readers import StatementPageReader
    readers = {"salary_slip": {"model": ModelReader()}, "itr": {"model": ItrModelReader()}, "bank_statement": {"model": StatementPageReader()}}
    if bad := scans_unsorted(only, sets):
        raise SystemExit(f"nothing recorded and nothing spent: the scanned file(s) {', '.join(bad)} could not be sorted, so the model would never be shown them. "
                         "Sorting a scan needs Tesseract: install it, or set TESSERACT_CMD to tesseract.exe, and check that KILL_SWITCH_OCR_READER is not set.")
    versions = {k: r["model"].version for k, r in readers.items()}
    reads = {}
    for name in sets or SETS:
        for fid, f in files(name).items():
            if only and fid not in only.split(","):
                continue
            for _ in range(repeat):
                res = R.read((DIR / f["file"]).read_bytes(), f["password"], readers)
                got = []
                for d in res.documents:
                    m = d.reads.get("model")
                    if m and m.error in ("switched off", "no API key"):
                        raise SystemExit(f"nothing recorded: {m.error}")
                    got.append({"kind": d.kind, "pages": d.pages} | ({k: getattr(m, k) for k in ("printed", "error", "ms", "tokens_in", "tokens_out", "cost_usd")} if m else {"error": "kind not known"}))
                reads.setdefault(f["sha256"], []).append(got)
            print(f"  {fid}: " + ", ".join(d.get("error") or "read" for d in reads[f["sha256"]][-1]))
    return {"source": f"live, {datetime.date.today()}", "model": ModelReader.model, "versions": versions, "rules": X.RULES_VERSION, "repeat": repeat, "reads": reads}

def score_model(rec: dict, name: str) -> dict:
    out = {"fields": {k: {f: _empty() for f in fs} for k, fs in R.FIELDS.items()}, "misses": [], "cost": [], "not_sent": 0, "documents": 0, "narrations": [0, 0]}
    for fid, f in files(name).items():
        for run in rec["reads"].get(f["sha256"], []):
            by = {(d["kind"], tuple(d["pages"])): d for d in run}
            for i, w in enumerate(f["documents"], 1):
                d = by.get((w["kind"], tuple(w["pages"])))
                out["documents"] += 1
                if d and d.get("cost_usd") is not None:
                    out["cost"].append(d["cost_usd"])
                out["not_sent"] += bool(d and (d.get("error") or "").startswith("not sent"))
                v = R.from_printed(w["kind"], d["printed"]) if d and not d.get("error") else dict.fromkeys(R.FIELDS[w["kind"]])
                if w["kind"] == "bank_statement":
                    out["narrations"] = [a + b for a, b in zip(out["narrations"], narrations(v["rows"], w["fields"]["rows"]))]
                for k in R.FIELDS[w["kind"]]:
                    j = judge(w["kind"], k, v[k], w["fields"][k])
                    out["fields"][w["kind"]][k][j] += 1
                    if j != "right":
                        out["misses"].append(f"{fid} document {i} ({w['layout']}) {k}: {j}")
    return out

def score_both(rec: dict, name: str, text: dict) -> dict:
    """What the officer is shown: the rules' value and the model's, for each run. Right or wrong only where they agree or only one
    of them has a value; where they differ nothing is settled, so it counts as blank. A scan has the model's reading alone.
    text: score_text(name)["reads"]."""
    out = {"fields": {k: {f: _empty() for f in fs} for k, fs in R.FIELDS.items()}, "differ": 0, "misses": [], "scans": _empty(), "digital": _empty()}
    for fid, f in files(name).items():
        for run in rec["reads"].get(f["sha256"], []):
            by = {(d["kind"], tuple(d["pages"])): d for d in run}
            for i, w in enumerate(f["documents"], 1):
                d = by.get((w["kind"], tuple(w["pages"])))
                reads = [R.from_printed(w["kind"], d["printed"])] if d and not d.get("error") else []
                reads += [text[fid, i]] if (fid, i) in text else []
                for k in R.FIELDS[w["kind"]]:
                    got = [v[k] for v in reads if v[k] is not None]
                    differ = len(got) == 2 and judge(w["kind"], k, got[0], got[1]) != "right"
                    j = "blank" if differ else judge(w["kind"], k, got[0] if got else None, w["fields"][k])
                    out["differ"] += differ
                    out["fields"][w["kind"]][k][j] += 1
                    out["scans" if f["scan"] else "digital"][j] += 1
                    if j != "right":
                        out["misses"].append(f"{fid} document {i} ({w['layout']}) {k}: {'the readings differ' if differ else j}")
    return out

def _table(fields: dict) -> list[str]:
    out = ["| Document | Field | Right | Wrong | Blank | Right % |", "|---|---|---|---|---|---|"]
    for k, fs in fields.items():
        for f, c in fs.items():
            if n := sum(c.values()):
                out.append(f"| {KIND[k]} | {f} | {c['right']} | {c['wrong']} | {c['blank']} | {100 * c['right'] / n:.0f}% |")
    return out

def _said(n: list[int]) -> str:
    return f"Narrations exactly as printed (not part of the bar): {n[0]} of {n[1]} ({100 * n[0] / n[1]:.1f}%)." if n[1] else ""

def page() -> str:
    out = ["# Reading PDFs: results", "", "Written by `python -m eval.pdfs --write`; do not edit. Synthetic documents only (ADR-029).",
           "The bar: no wrong figure, and at least 95% right for every field, on layouts the rules were not written on.",
           "A statement's rows are right only if every date, debit, credit and balance is. Narrations are scored apart and are not part of the bar (Anurag, 26 Dec 2026).",
           "Scores kept from before that day's change, in the two tables of past scores, counted a wrong narration as a wrong table.", ""]
    if FIRST.exists():
        out += ["## First scores of each rules version on layouts new to it", "", "Kept as they were, whatever the rules do now.", "",
                "| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |", "|---|---|---|---|---|---|---|"]
        for r in json.loads(FIRST.read_text(encoding="utf-8")):
            n = r["right"] + r["wrong"] + r["blank"]
            out.append(f"| {r['rules']} | {SETS[r['set']]} | {r['right']} of {n} ({100 * r['right'] / n:.0f}%) | {r['wrong']} | {r['blank']} | {r['sorted']} of {r['documents']} | {'yes' if r['meets'] else 'no'} |")
        out.append("")
    out += [f"## The text rules now ({X.RULES_VERSION})", ""]
    texts = {}
    for name, what in SETS.items():
        if not files(name):
            continue
        s = score_text(name); t = total(s["fields"]); texts[name] = s["reads"]
        out += [f"### {what[0].upper() + what[1:]}", "", f"Documents put together right: {s['sorted']} of {s['documents']} (scans included). Digital documents read: {s['digital']}. "
                f"Values right {t['right']}, wrong {t['wrong']}, blank {t['blank']}. Statements whose every balance adds up: {s['add_up']} of {s['statements']}. "
                f"Business figures of a return (shown only): right {s['business']['right']}, wrong {s['business']['wrong']}, blank {s['business']['blank']}. {_said(s['narrations'])}".rstrip(), ""]
        out += _table(s["fields"]) + ["", f"Meets the bar: {'yes' if meets(s['fields']) else 'no'}.", ""]
    at = len(out)                                      # the two readers together go first, once both are scored
    out += ["## The model readers on PDF pages, alone", ""]
    if not RECORDED.exists():
        out += ["Not measured yet: this needs a live run with an API key (`python -m eval.pdfs --record --repeat 3 --env ..\\bank-policy-qa\\.env`).", ""]
        return "\n".join(out)
    if RUNS.exists():
        out += ["### Each live run, as scored on the day", "", "| Run | Prompts | Set | Right | Wrong | Blank | Met the bar |", "|---|---|---|---|---|---|---|"]
        for r in json.loads(RUNS.read_text(encoding="utf-8")):
            n = r["right"] + r["wrong"] + r["blank"]
            out.append(f"| {r['run']} | {', '.join(r['versions'].values())} | {SETS[r['set']]} | {r['right']} of {n} ({100 * r['right'] / n:.0f}%) | {r['wrong']} | {r['blank']} | {'yes' if r['meets'] else 'no'} |")
        out += ["", "Below, the last recording scored by the code as it is now.", ""]
    rec = json.loads(RECORDED.read_text(encoding="utf-8"))
    out += [f"{rec['source']}, {rec['model']}, {rec['repeat']} run(s), prompts {', '.join(rec['versions'].values())}; names, PAN and account numbers blacked out on digital pages.", ""]
    for name, what in SETS.items():
        s = score_model(rec, name)
        if s["documents"]:
            t = total(s["fields"])
            cost = f" Median cost USD {statistics.median(s['cost']):.5f} a document." if s["cost"] else ""
            out += [f"### {what[0].upper() + what[1:]}", "", f"Values right {t['right']}, wrong {t['wrong']}, blank {t['blank']}; documents not sent because no name was found to hide: {s['not_sent']}.{cost} {_said(s['narrations'])}".rstrip(), ""]
            out += _table(s["fields"]) + ["", f"Meets the bar: {'yes' if meets(s['fields']) else 'no'}.", ""]
            out += (["Not right:", ""] + [f"- {x}" for x in sorted(set(s["misses"]))] + [""]) if s["misses"] else []
    both = ["## Both readers together", "", "The bar is judged on this (Anurag, 26 Dec 2026, after the model alone had missed it on set 5). It is what the officer is shown: the fixed rules' value and",
            "the model's, from the last recording. Where the two differ nothing is settled, and it counts as blank here.",
            "**A scan has only the model's reading**, so there the model stands alone: a value it misses is left for the officer to type.", "",
            "| Set | Model alone | Both together: right | Wrong | Blank | Of the blank, readings differ | Digital pages | Scans (model only) | Model alone met the bar | Both met the bar |", "|---|---|---|---|---|---|---|---|---|---|"]
    part = lambda c: f"{c['right']} of {sum(c.values())}"
    missed = []
    for name, what in SETS.items():
        m = score_model(rec, name)
        if m["documents"]:
            b = score_both(rec, name, texts[name]); t = total(b["fields"])
            both.append(f"| {what} | {part(total(m['fields']))} | {part(t)} | {t['wrong']} | {t['blank']} | {b['differ']} | {part(b['digital'])} | {part(b['scans'])} | {'yes' if meets(m['fields']) else 'no'} | {'yes' if meets(b['fields']) else 'no'} |")
            missed += sorted(set(b["misses"]))
    out[at:at] = both + [""] + (["Not right:", ""] + [f"- {x}" for x in missed] + [""] if missed else [])
    return "\n".join(out)

def first(name: str) -> dict:
    s = score_text(name); t = total(s["fields"])
    return {"rules": X.RULES_VERSION, "set": name, **t, "sorted": s["sorted"], "documents": s["documents"], "meets": meets(s["fields"]), "misses": s["misses"]}

def main():
    ap = argparse.ArgumentParser(description="Score PDF reading on the synthetic files.")
    ap.add_argument("--record", action="store_true", help="read the pages with the model (needs a key; pages go to the provider)")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--only", help="file ids to record, such as U01,U04 (prints, writes nothing)")
    ap.add_argument("--sets", type=lambda s: s.split(","), help="record only these sets, such as held_out_4,held_out_5; the recording then holds no others")
    ap.add_argument("--env", help="a .env file holding ANTHROPIC_API_KEY")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--first", metavar="SET", help="add this set's score to the first scores, before any rule is changed for it")
    a = ap.parse_args()
    if bad := set(a.sets or []) - set(SETS):
        ap.error(f"no such set: {', '.join(sorted(bad))}")
    if a.env:
        from dotenv import load_dotenv
        load_dotenv(a.env)
    if a.first:
        old = json.loads(FIRST.read_text(encoding="utf-8")) if FIRST.exists() else []
        if any(r["set"] == a.first for r in old):
            raise SystemExit(f"{a.first} already has its first score")
        FIRST.write_text(json.dumps(old + [first(a.first)], indent=1) + "\n", encoding="utf-8", newline="\n")
    if a.record:
        rec = record(a.repeat, a.only, a.sets)
        if a.only:
            return
        if all(d.get("error") for runs in rec["reads"].values() for run in runs for d in run):
            raise SystemExit("nothing recorded: every read failed")
        old = json.loads(RUNS.read_text(encoding="utf-8")) if RUNS.exists() else []
        RUNS.write_text(json.dumps(old + run_scores(rec), indent=1) + "\n", encoding="utf-8", newline="\n")
        RECORDED.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    text = page()
    if a.write or a.record or a.first:
        RESULTS.write_text(text, encoding="utf-8", newline="\n")
    print(text)

if __name__ == "__main__":
    main()
