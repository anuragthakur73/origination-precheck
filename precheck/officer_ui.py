# The officer page (Week 18 S1, ADR-019): a browser page in front of the hosted API, so an officer can try it
# without PowerShell. Served by this service itself (same origin: no CORS, nothing loaded from elsewhere).
#
#   GET /ui                              the page (open: it holds no data; everything it shows needs a key)
#   GET /ui/app.js                       its script (open, same reason)
#   GET /ui/examples                     the golden files an officer can start from (key needed)
#   GET /ui/examples/{golden_id}         one golden file's loan file (key needed)
#   GET /applications/{id}/report.html   the last pre-check report, rendered as the CLI writes it (key needed)
#
# The key is typed into the page and kept only in the page's memory: never stored, never put in a URL, sent only as the
# X-API-Key header. Reloading the page signs the officer out. Synthetic files only, as everywhere in this service.
import datetime, json, pathlib, re
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from precheck.report import view, to_html

HERE = pathlib.Path(__file__).resolve().parent
UI = HERE / "ui"
GOLDEN = HERE.parent / "golden"
GID = re.compile(r"^F\d{2}[a-z]?$")
# The page and the report allow nothing from elsewhere; inline styles only for the report's own <style>.
CSP_PAGE = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "frame-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
CSP_REPORT = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'; base-uri 'none'"
HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}

def examples() -> list[dict]:
    """One line per golden file: id, title, product, the file's as-on date, notes or not."""
    out = []
    for p in sorted(GOLDEN.glob("F*.json")):
        g = json.loads(p.read_text(encoding="utf-8"))
        f = g["file"]
        out.append({"id": g["golden_id"], "title": g["title"], "product": f["product"],
                    "as_on": f["as_on"],
                    "notes": bool(f.get("notes"))})
    return out

def add(api: FastAPI, *, rules, get_application) -> None:
    @api.get("/ui", include_in_schema=False)
    def page():
        return HTMLResponse((UI / "officer.html").read_text(encoding="utf-8"),
                            headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})

    @api.get("/ui/app.js", include_in_schema=False)
    def script():
        return Response((UI / "officer.js").read_text(encoding="utf-8"), media_type="text/javascript",
                        headers={**HEADERS, "Content-Security-Policy": CSP_PAGE})

    @api.get("/ui/examples")
    def example_list():
        return {"examples": examples()}

    @api.get("/ui/examples/{gid}")
    def example(gid: str):
        if not GID.match(gid) or not (GOLDEN / f"{gid}.json").is_file():
            raise HTTPException(404, f"no example {gid}")
        g = json.loads((GOLDEN / f"{gid}.json").read_text(encoding="utf-8"))
        e = next(x for x in examples() if x["id"] == g["golden_id"])
        return {**e, "file": g["file"]}

    @api.get("/applications/{aid}/report.html", include_in_schema=True)
    def report_html(aid: str):
        """The last pre-check's report as the officer reads it (the same HTML the CLI writes with --report)."""
        app = get_application(aid)
        if app.precheck is None:
            raise HTTPException(404, f"{aid} has no pre-check yet")
        r = app.precheck.report
        pol = rules.in_force(r["product"], datetime.date.fromisoformat(r["as_on"])) if r.get("policy_version") else None
        return HTMLResponse(to_html(view(r, pol, (), app.loan_file)),
                            headers={**HEADERS, "Content-Security-Policy": CSP_REPORT})
