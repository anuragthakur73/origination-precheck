# python -m review book.csv --out folder     -> folder/review.html (opens offline) and folder/exceptions.csv
# python -m review --sample --out folder     -> the same on the made-up book
import argparse, csv, json, pathlib, sys
from review.book import BadExport, read
from review.check import CLEAN, review

HERE = pathlib.Path(__file__).resolve().parent
SAMPLE = HERE / "data" / "sample_book.csv"
SAMPLE_LABEL = ("Sample data: 300 made-up loans at a fictional bank, with 29 exceptions planted on purpose. "
                "The results come from the real engine; the pattern is invented.")

def html(result: dict, label: str) -> str:
    data = json.dumps({**result, "label": label}, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028")
    page = (HERE / "template.html").read_text(encoding="utf-8")
    assert page.count("/*DATA*/null") == 1
    return page.replace("/*DATA*/null", data)

def _safe(v) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in "=+-@\t\r" and s[:1] else s           # a cell Excel would run as a formula

def register(result: dict, path: pathlib.Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["loan_ref", "branch", "sanction_date", "loan_amount", "policy_version", "outcome", "rule_id", "finding",
                    "on_file", "policy_limit", "working", "passes_on_earlier_version"])
        for x in result["loans"]:
            if x["outcome"] != CLEAN:
                for f in x["findings"]:
                    w.writerow([_safe(v) for v in (x["ref"], x["branch"], x["sanction_date"], x["amount"], x["policy_version"],
                                                   x["outcome"], f["rule_id"], f["text"], f["observed"], f["limit"],
                                                   f["working"], f["earlier_version"])])

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="review", description="Check sanctioned home loans against the policy of their day")
    p.add_argument("book", nargs="?"); p.add_argument("--sample", action="store_true"); p.add_argument("--out", default="review-out")
    a = p.parse_args(argv)
    if bool(a.book) == a.sample:
        p.error("give a CSV export, or --sample")
    src = SAMPLE if a.sample else pathlib.Path(a.book)
    try:
        r = review(read(src.read_text(encoding="utf-8")))
    except (BadExport, OSError, UnicodeDecodeError) as e:
        print(f"cannot review {src.name}: {e}", file=sys.stderr)
        return 2
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "review.html").write_text(html(r, SAMPLE_LABEL if a.sample else f"Export: {src.name}"), encoding="utf-8")
    register(r, out / "exceptions.csv")
    print(f"{r['total']} loans, {r['exceptions']} exceptions, {r['earlier_policy']} within the policy that had just ended; "
          f"see {out / 'review.html'}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
