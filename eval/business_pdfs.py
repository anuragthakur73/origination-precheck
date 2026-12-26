# How well a business borrower's PDFs are read, and whether every planted mismatch refers the case (ADR-031).
#
#   python -m eval.business_pdfs                scores the text rules and the planted files, offline; the model's recording too, if there is one
#   python -m eval.business_pdfs --write        the same, into business_pdfs/RESULTS.md
#   python -m eval.business_pdfs --record --repeat 3 --env ..\bank-policy-qa\.env      reads the pages with the model, live (costs money)
#
# The bar, as for phase 1 (Anurag, 24 and 26 Dec 2026): no wrong value and at least 95% right for every field, on layouts the rules were
# not written on, judged on what both readers give together. A blank is not wrong. Lines of an account are one field: right only if
# every amount is and every label is the printed one or falls under the same standard head.
import argparse, datetime, json, pathlib, statistics
from precheck import pdf_business as Z, pdf_read as R

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "business_pdfs"
RECORDED, RESULTS, FIRST, RUNS = DIR / "recorded_model.json", DIR / "RESULTS.md", DIR / "first_results.json", DIR / "model_runs.json"
SETS = {"expected": "the layouts the rules were written on", "held_out": "held-out set 1", "held_out_2": "held-out set 2", "held_out_3": "held-out set 3", "held_out_4": "held-out set 4", "held_out_5": "held-out set 5", "held_out_6": "held-out set 6"}
KIND = {"profit_and_loss": "profit and loss account", "balance_sheet": "balance sheet", "computation": "computation of income",
        "gst_certificate": "GST certificate", "udyam_certificate": "Udyam certificate"}
AS_ON = datetime.date(2027, 1, 15)

def manifest(name: str) -> dict:
    p = DIR / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8"))["files"] if p.exists() else {}

def _open(f, readers=None):
    return R.read((DIR / f["file"]).read_bytes(), f["password"], readers, today=AS_ON)

def judge(kind, f, got, want) -> str:
    if got is None:
        return "right" if want is None else "blank"
    return "right" if want is not None and Z.same(kind, f, got, want) else "wrong"

def _wanted(f):
    return [(i, w) for i, w in enumerate(f["documents"], 1) if w["kind"] in KIND]

def _empty():
    return {"right": 0, "wrong": 0, "blank": 0}

class Score:
    def __init__(self):
        self.fields = {k: {f: _empty() for f in R.FIELDS[k]} for k in KIND}
        self.misses, self.documents, self.sorted = [], 0, 0
    def add(self, fid, i, w, values, why=""):
        for k in R.FIELDS[w["kind"]]:
            j = judge(w["kind"], k, values.get(k), w["fields"][k])
            self.fields[w["kind"]][k][j] += 1
            if j != "right":
                self.misses.append(f"{fid} document {i} ({w['layout']}) {k}: {j}{why if j == 'blank' else ''}")
    @property
    def total(self):
        return {j: sum(c[j] for fs in self.fields.values() for c in fs.values()) for j in _empty()}
    @property
    def meets(self):
        cells = [c for fs in self.fields.values() for c in fs.values() if sum(c.values())]
        return bool(cells) and all(c["wrong"] == 0 and c["right"] >= .95 * sum(c.values()) for c in cells)

def score_text(name: str) -> tuple[Score, dict]:
    """The rules' score on digital documents, and what they read, by (file, document). A scan is only sorted here."""
    s, reads = Score(), {}
    for fid, f in manifest(name).items():
        by = {(d.kind, tuple(d.pages)): d for d in _open(f).documents}
        for i, w in _wanted(f):
            d = by.get((w["kind"], tuple(w["pages"])))
            s.documents += 1; s.sorted += d is not None
            if d is None:
                s.misses.append(f"{fid} document {i} ({w['layout']}): not put together as one {KIND[w['kind']]}")
            if not f["scan"]:
                reads[fid, i] = d.reads["text"].values if d else {}
                s.add(fid, i, w, reads[fid, i])
    return s, reads

def _model_values(run, w):
    d = next((d for d in run if d["kind"] == w["kind"] and d["pages"] == w["pages"]), None)
    return R.from_printed(w["kind"], d["printed"]) if d and not d.get("error") else None

def score_model(rec: dict, name: str, text: dict | None = None) -> Score:
    """text given: both readers together; where they differ nothing is settled, so it counts as blank."""
    s = Score()
    for fid, f in manifest(name).items():
        for run in rec["reads"].get(f["sha256"], []):
            for i, w in _wanted(f):
                s.documents += 1
                m, t = _model_values(run, w) or {}, (text or {}).get((fid, i), {})
                v = {}
                for k in R.FIELDS[w["kind"]]:
                    got = [x[k] for x in (m, t) if x.get(k) is not None]
                    v[k] = None if len(got) == 2 and not Z.same(w["kind"], k, *got) else got[0] if got else None
                s.add(fid, i, w, v)
    return s

def planted() -> list[tuple]:
    """[(id, what is wrong, finding expected or None, findings, referred, as it should be)]"""
    out = []
    for k, f in manifest("cases").items():
        r = _open(f)
        found = [c["code"] for c in r.checks if c["ok"] is False]
        out.append((k, f["what"], f["finding"], found, r.refer, f["finding"] in found and r.refer if f["finding"] else not r.refer and not found))
    return out

def record(repeat: int, sets=None) -> dict:
    from appraisal.readers import CertificateModelReader, FinancialsModelReader
    readers = {k: {"model": (FinancialsModelReader if k in Z.STATEMENTS else CertificateModelReader)(k)} for k in KIND}
    names = [n for n in sets or SETS if manifest(n)]
    if bad := [fid for n in names for fid, f in manifest(n).items() if f["scan"] and any(d.kind is None for d in _open(f).documents)]:
        raise SystemExit(f"nothing recorded and nothing spent: the scanned file(s) {', '.join(bad)} could not be sorted. Sorting a scan needs Tesseract.")
    reads = {}
    for n in names:
        for fid, f in manifest(n).items():
            for _ in range(repeat):
                got = []
                for d in _open(f, readers).documents:
                    if m := d.reads.get("model"):
                        if m.error in ("switched off", "no API key"):
                            raise SystemExit(f"nothing recorded: {m.error}")
                        got.append({"kind": d.kind, "pages": d.pages} | {k: getattr(m, k) for k in ("printed", "error", "ms", "tokens_in", "tokens_out", "cost_usd")})
                reads.setdefault(f["sha256"], []).append(got)
            print(f"  {fid}: " + ", ".join(d.get("error") or "read" for d in reads[f["sha256"]][-1]))
    return {"source": f"live, {datetime.date.today()}", "model": readers["computation"]["model"].model, "versions": sorted({r["model"].version for r in readers.values()}),
            "rules": Z.BUSINESS_RULES_VERSION, "repeat": repeat, "reads": reads}

def _part(c):
    n = sum(c.values())
    return f"{c['right']} of {n} ({100 * c['right'] / n:.0f}%)"

def _table(s: Score) -> list[str]:
    out = ["| Document | Field | Right | Wrong | Blank |", "|---|---|---|---|---|"]
    return out + [f"| {KIND[k]} | {f} | {c['right']} | {c['wrong']} | {c['blank']} |" for k, fs in s.fields.items() for f, c in fs.items() if sum(c.values())]

def _misses(s: Score) -> list[str]:
    return ["Not right:", ""] + [f"- {x}" for x in sorted(set(s.misses))] + [""] if s.misses else []

def page() -> str:
    yes = lambda b: "yes" if b else "no"
    out = ["# Reading a business borrower's PDFs: results", "", "Written by `python -m eval.business_pdfs --write`; do not edit. Synthetic documents only (ADR-031).",
           "The bar: no wrong value, and at least 95% right for every field, on layouts the rules were not written on, judged on both readers together.", ""]
    if FIRST.exists():
        out += ["## First scores of the text rules on layouts new to them", "", "Kept as they were, whatever the rules do now.", "",
                "| Rules | Set | Right | Wrong | Blank | Documents put together right | Met the bar |", "|---|---|---|---|---|---|---|"]
        out += [f"| {r['rules']} | {SETS[r['set']]} | {_part({k: r[k] for k in _empty()})} | {r['wrong']} | {r['blank']} | {r['sorted']} of {r['documents']} | {yes(r['meets'])} |" for r in json.loads(FIRST.read_text(encoding="utf-8"))] + [""]
    cases = planted()
    bad = [c for c in cases if c[2]]
    out += ["## Planted mismatches", "", f"{sum(c[5] for c in bad)} of {len(bad)} borrower files with something planted refer for that reason; {sum(c[5] for c in cases if not c[2])} of {len(cases) - len(bad)} files with nothing wrong don't refer.",
            "Read by the text rules alone, on the layouts they were written on.", "", "| File | What is wrong | Refers | Findings |", "|---|---|---|---|"]
    out += [f"| {k} | {what} | {yes(ref)}{'' if ok else ' (NOT AS IT SHOULD BE)'} | {', '.join(dict.fromkeys(found)) or 'none'} |" for k, what, _, found, ref, ok in cases] + [""]
    out += [f"## The text rules now ({Z.BUSINESS_RULES_VERSION})", ""]
    texts = {}
    for n, what in SETS.items():
        if manifest(n):
            s, texts[n] = score_text(n)
            t = s.total
            out += [f"### {what[0].upper() + what[1:]}", "", f"Documents put together right: {s.sorted} of {s.documents} (scans included). Values right {t['right']}, wrong {t['wrong']}, blank {t['blank']}. Meets the bar: {yes(s.meets)}.", ""] + _table(s) + [""] + _misses(s)
    out += ["## The model readers", ""]
    if not RECORDED.exists():
        return "\n".join(out + ["Not measured yet: this needs a live run with an API key (`python -m eval.business_pdfs --record --repeat 3 --env ..\\bank-policy-qa\\.env`). Until then the bar, which is",
                                "judged on both readers together, has no result, and a scan, which only the model can read, has no score at all.", ""])
    rec = json.loads(RECORDED.read_text(encoding="utf-8"))
    cost = [d["cost_usd"] for runs in rec["reads"].values() for run in runs for d in run if d.get("cost_usd") is not None]
    out += [f"{rec['source']}, {rec['model']}, {rec['repeat']} run(s), prompts {', '.join(rec['versions'])}." + (f" Median cost USD {statistics.median(cost):.5f} a document, USD {sum(cost):.2f} in all." if cost else ""), "",
            "| Set | Model alone | Both together | Wrong | Blank | Model alone met the bar | Both met the bar |", "|---|---|---|---|---|---|---|"]
    missed = []
    for n, what in SETS.items():
        m = score_model(rec, n)
        if m.documents:
            b = score_model(rec, n, texts[n])
            out.append(f"| {what} | {_part(m.total)} | {_part(b.total)} | {b.total['wrong']} | {b.total['blank']} | {yes(m.meets)} | {yes(b.meets)} |")
            missed += [f"### {what[0].upper() + what[1:]}: both together", ""] + _table(b) + [""] + _misses(b) + ["The model alone, not right:", ""] + [f"- {x}" for x in sorted(set(m.misses))] + [""]
    return "\n".join(out + [""] + missed)

def first(name: str) -> dict:
    s, _ = score_text(name)
    return {"rules": Z.BUSINESS_RULES_VERSION, "set": name, **s.total, "sorted": s.sorted, "documents": s.documents, "meets": s.meets, "misses": s.misses}

def main():
    ap = argparse.ArgumentParser(description="Score the reading of business documents on the synthetic files.")
    ap.add_argument("--record", action="store_true", help="read the pages with the model (needs a key and costs money; pages go to the provider)")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--sets", type=lambda s: s.split(","), help="record only these sets; the recording then holds no others")
    ap.add_argument("--env", help="a .env file holding ANTHROPIC_API_KEY")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--first", metavar="SET", help="add this set's score to the first scores, before any rule is changed for it")
    a = ap.parse_args()
    if bad := set(a.sets or []) - set(SETS):
        ap.error(f"no such set: {', '.join(sorted(bad))}")
    if a.env:
        from dotenv import load_dotenv
        load_dotenv(a.env)
    dump = lambda p, x: p.write_text(json.dumps(x, indent=1) + "\n", encoding="utf-8", newline="\n")
    load = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    if a.first:
        if any(r["set"] == a.first for r in load(FIRST)):
            raise SystemExit(f"{a.first} already has its first score")
        dump(FIRST, load(FIRST) + [first(a.first)])
    if a.record:
        rec = record(a.repeat, a.sets)
        if all(d.get("error") for runs in rec["reads"].values() for run in runs for d in run):
            raise SystemExit("nothing recorded: every read failed")
        dump(RUNS, load(RUNS) + [{"run": rec["source"], "versions": rec["versions"], "rules": rec["rules"], "set": n, **s.total, "meets": s.meets} for n in SETS if (s := score_model(rec, n)).documents])
        dump(RECORDED, rec)
    text = page()
    if a.write or a.record or a.first:
        RESULTS.write_text(text, encoding="utf-8", newline="\n")
    print(text)

if __name__ == "__main__":
    main()
