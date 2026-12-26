# Whole loans from the uploaded PDFs to the end (ADR-038), through the service's own routes, by an officer, an authority and a second authority.
#
#   python -m eval.whole_loan            runs them, offline, and prints where each ended
#   python -m eval.whole_loan --write    also writes docs/full-test.md
#
# `end` was written before any of them was run. The model's part is replayed, as in eval/case_flow.py: this tests the system, not how a model reads.
LOANS = [
    {"id": "H1", "product": "home", "what": "Papers agree", "end": "handed over, Rs 29,90,000"},
    {"id": "H2", "product": "home", "what": "One slip is Rs 10,000 above the bank credit; the officer writes why", "end": "handed over, Rs 29,90,000"},
    {"id": "H3", "product": "home", "what": "One slip is another person's", "end": "stays with the officer"},
    {"id": "H4", "product": "home", "what": "A late payment on the bureau report; the authority declines and a second person agrees", "end": "declined, no closing"},
    {"id": "H5", "product": "home", "what": "The authority sanctions Rs 25,00,000 instead, with a reason", "end": "handed over, Rs 25,00,000"},
    {"id": "H6", "product": "home", "what": "In the one-in-ten sample: the officer confirms every figure", "end": "handed over, Rs 29,90,000"},
    {"id": "H7", "product": "home", "what": "Every AI model switched off", "end": "handed over, Rs 29,90,000"},
    {"id": "H8", "product": "home", "what": "Decided blind, before the recommendation is shown", "end": "handed over, Rs 29,90,000"},
    {"id": "H9", "product": "home", "what": "A charge changes after the letter, so the Key Facts Statement and the letter are issued again", "end": "handed over, Rs 29,90,000"},
    {"id": "H10", "product": "home", "what": "The authority adds a condition of their own", "end": "handed over, Rs 29,90,000"},
    {"id": "B1", "product": "business", "what": "Papers agree", "end": "sanctioned, Rs 9,00,000; closing refused"},
    {"id": "B2", "product": "business", "what": "In the one-in-ten sample: the officer confirms every figure", "end": "sanctioned, Rs 9,00,000; closing refused"},
    {"id": "B3", "product": "business", "what": "The owner has a loan in default (NPA)", "end": "declined, no closing"},
    {"id": "B4", "product": "business", "what": "The case is sent on with the credit bureau answer missing; the authority declines", "end": "declined, no closing"},
]
