# One run against the hosted service, saved for the demo video (Week 17 S4). Synthetic data only.
#   $env:LOANPRECHECK_KEY = "<your admin key>"            (PowerShell; or leave it unset and type it when asked)
#   python -m scripts.live_walkthrough                      (default https://origination-precheck.fly.dev)
# What it does, in order (about a minute; it changes only its own two test applications and turns one switch on and off):
#   1. who am I; one application (golden file F01, with notes) from draft to a pre-check report
#   2. kill-switch drill on a second application: bureau switched on -> the pull is refused and recorded -> switched off
#      -> the pull works
#   3. the audit view of the first application; the switch log
#   4. both applications closed as withdrawn ("demo recording")
# Saves demo/live-run-<UTC time>.json: every call's method, path, status, time taken and response. The key is never
# written (it travels only in the request header). Send that file to Claude; the video is built from it.
import datetime, getpass, json, os, pathlib, sys, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = os.environ.get("LOANPRECHECK_URL", "https://origination-precheck.fly.dev").rstrip("/")
NOTES = "Applicant Rahul Sharma works at Infosys Pune; salary credited monthly; no other loans mentioned."

class Run:
    def __init__(self, key: str):
        self.key, self.steps = key, []

    def call(self, title: str, method: str, path: str, body=None, expect=(200, 201)):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(BASE + path, data=data, method=method,
                                     headers={"X-API-Key": self.key, "Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                status, out = r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            status, out = e.code, json.loads(e.read() or b"null")
        ms = round((time.perf_counter() - t0) * 1000)
        self.steps.append({"n": len(self.steps) + 1, "title": title, "method": method, "path": path, "sent": body,
                           "status": status, "ms": ms, "response": out})
        mark = "ok " if status in expect else "!! "
        print(f"{mark}{status} {ms:>6} ms  {method:<4} {path}  - {title}")
        return status, out

def walk(run: Run) -> None:
    run.call("who am I", "GET", "/me")
    # 1. one application, end to end
    f01 = json.loads((ROOT / "golden" / "F01.json").read_text(encoding="utf-8"))["file"]
    _, a = run.call("new application (home loan)", "POST", "/applications", {"product": "home_loan", "as_on": f01["as_on"]})
    aid = a["application_id"]
    _, a = run.call("documents pending", "POST", f"/applications/{aid}/state", {"version": a["version"], "to": "documents_pending"})
    lf = f01 | {"file_id": aid, "notes": NOTES}
    _, a = run.call("loan file entered, with the officer's notes", "PUT", f"/applications/{aid}/file", {"version": a["version"], "loan_file": lf})
    _, a = run.call("ready for the pre-check", "POST", f"/applications/{aid}/state", {"version": a["version"], "to": "ready_for_precheck"})
    st, p = run.call("pre-check (rules, then judgement checks through 1A)", "POST", f"/applications/{aid}/precheck", {"version": a["version"]})
    if st == 200 and p.get("questions"):
        run.call("pre-check asks the officer; answered 'not available yet'", "POST", f"/applications/{aid}/precheck/answers",
                 {"version": p["application"]["version"], "run": p["run"], "answers": {q["id"]: None for q in p["questions"]}})
    # 2. kill-switch drill on a second application
    _, b = run.call("second application, for the switch drill", "POST", "/applications", {"product": "home_loan", "as_on": f01["as_on"]})
    bid = b["application_id"]
    switched = False
    try:
        st, _ = run.call("switch the bureau OFF (kill switch on)", "POST", "/governance/switches/KILL_SWITCH_BUREAU",
                         {"on": True, "reason": "demo drill: stop the bureau"})
        switched = st == 200
        run.call("bureau pull while switched off: refused, recorded", "POST", f"/applications/{bid}/bureau/0",
                 {"version": b["version"]}, expect=(503,))
        run.call("what the switches say now", "GET", "/governance/switches")
    finally:
        if switched:
            run.call("bureau back ON (admin only)", "POST", "/governance/switches/KILL_SWITCH_BUREAU",
                     {"on": False, "reason": "demo drill done"})
    _, b = run.call("reload the second application", "GET", f"/applications/{bid}")
    run.call("bureau pull works again", "POST", f"/applications/{bid}/bureau/0", {"version": b["version"], "case": "two_loans"})
    # 3. the record
    run.call("audit view of the first application", "GET", f"/applications/{aid}/audit")
    run.call("switch log", "GET", "/governance/switches/log?limit=5")
    # 4. tidy up
    for x in (aid, bid):
        _, cur = run.call("reload before closing", "GET", f"/applications/{x}")
        run.call("close as withdrawn", "POST", f"/applications/{x}/close",
                 {"version": cur["version"], "outcome": "withdrawn", "reason": "demo recording, synthetic file"})

def main() -> int:
    key = os.environ.get("LOANPRECHECK_KEY") or getpass.getpass("API key (not shown): ")
    run = Run(key.strip())
    started = datetime.datetime.now(datetime.timezone.utc)
    print(f"live walkthrough against {BASE}")
    try:
        walk(run)
    finally:
        out = ROOT / "demo" / f"live-run-{started:%Y%m%d-%H%M}.json"
        out.parent.mkdir(exist_ok=True)
        text = json.dumps({"base": BASE, "started": started.isoformat(), "steps": run.steps}, indent=1, ensure_ascii=False)
        assert run.key not in text, "the key must never be written"
        out.write_text(text, encoding="utf-8")
        print(f"saved {out.relative_to(ROOT)} ({len(run.steps)} calls)")
    return 0 if all(s["status"] < 500 or s["status"] == 503 for s in run.steps) else 1

if __name__ == "__main__":
    sys.exit(main())
