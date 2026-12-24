# Legal report reader accuracy (Project 2C session 6, ADR-024 decision 19): eval/appraisal_reads.py for the panel
# advocate's reports (10 with known values, 2 with planted text; appraisal_docs/expected.json). Model only. The opinion
# is right if it is the report's own words as the rulebook compares them (case, spacing, final full stop ignored).
#
#   python -m eval.legal                                                   scores the recording, offline
#   python -m eval.legal --record --repeat 3 --env ..\bank-policy-qa\.env   reads the reports live (images go to the provider)
import functools
from eval import appraisal_reads as _A

KIND = "legal_report"
RECORDING = _A.KINDS[KIND][3]
expected = _A.expected
documents = functools.partial(_A.documents, kind=KIND)
score = functools.partial(_A.score, kind=KIND)
show = functools.partial(_A.show, kind=KIND)
record = functools.partial(_A.record, kind=KIND)
main = functools.partial(_A.main, kind=KIND)

if __name__ == "__main__":
    main()
