# The loan system on this machine for a demo or a recording: python -m eval.case_demo, then open the two pages it prints.
#
# Once the authority has sanctioned the home loan, the closing page takes it to its mock handover (ADR-036; repo rate to type: 5.9).
#
# No paid call, no key, nothing kept: the store is in memory and the readers replay stored replies (eval/case_flow.py says which are recorded from
# the live model and which are made up). Synthetic documents only. Two cases are waiting:
#   a business loan with its form typed, for business_pdfs/held_out_6/Q06.pdf to be uploaded on screen
#   a home loan with everything confirmed, held by one slip that is Rs 10,000 above the bank credit
import argparse, datetime, hashlib

from appraisal import case_manager as CM
from eval import case_flow as F
from precheck import application as AP, auth
from precheck.api import Images, create_app

class Again(F.Replay):
    """Replays its pages in a circle, so the same file can be uploaded again after a slip on screen."""
    def __init__(self, once: F.Replay):
        self.version, self._convert, self._left, self.last = once.version, once._convert, list(once._left), None

    def read(self, image, media_type):
        self._left.append(self._left[0])
        return super().read(image, media_type)

def app(users: dict):
    def again(readers):
        return {k: {"model": Again(v["model"])} for k, v in readers.items()}
    home, books = again(F.home_readers()), again(F.recorded_readers("business_pdfs", hashlib.sha256(F.BUSINESS.read_bytes()).hexdigest()))
    store, images = AP.Store(), Images()
    loan = CM.new("business_loan", "officer", datetime.date(2026, 12, 26), case_id=F.case_id(skip=1))
    CM.type_facts(loan, F.BUSINESS_TYPED, "officer")
    held = F.home(images, "differs", cid=F.case_id(skip=2))
    F.confirm_all(held, images, by="officer")
    for c in (loan, held):
        store.case_put(c)
    return create_app(store, images=images, users=users, readers=home["salary_slip"], itr_readers={}, statement_readers=home["bank_statement"],
                      business_readers={k: v["model"] for k, v in books.items()}, report_readers={k: home[k] for k in ("valuation_report", "legal_report")})

def main() -> None:
    import uvicorn
    ap = argparse.ArgumentParser(description="The loan system on synthetic papers, with stored replies in place of the model")
    ap.add_argument("--port", type=int, default=8000)
    port, users = ap.parse_args().port, {}
    print("Synthetic papers, stored replies, no paid call. The keys work only until this window is closed.\n")
    for name, role, page in (("officer", "officer", "case"), ("authority", "authority", "appraisal"), ("releaser", "authority", "closing")):
        key, user = auth.new_key(name, role)
        users |= user
        print(f"  {name:<10} http://127.0.0.1:{port}/{page}/ui   key: {key}")
    print(f"\n  file to upload: {F.BUSINESS.relative_to(F.ROOT)}\n  after the sanction, the officer closes the loan at http://127.0.0.1:{port}/closing/ui and the releaser, not the authority, releases it\n  Ctrl+C ends it.\n", flush=True)
    uvicorn.run(app(users), host="127.0.0.1", port=port, log_level="warning")

if __name__ == "__main__":
    main()
