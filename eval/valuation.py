# Valuation report reader accuracy (Project 2C session 5, ADR-024 decision 18): eval/appraisal_reads.py for the valuer's
# reports (10 with known values, 2 with planted text; appraisal_docs/expected.json). Model only.
#
#   python -m eval.valuation                                                   scores the recording, offline
#   python -m eval.valuation --record --repeat 3 --env ..\bank-policy-qa\.env   reads the reports live (images go to the provider)
import functools
from eval import appraisal_reads as _A

KIND = "valuation_report"
RECORDING = _A.KINDS[KIND][3]
expected = _A.expected
documents = functools.partial(_A.documents, kind=KIND)
score = functools.partial(_A.score, kind=KIND)
show = functools.partial(_A.show, kind=KIND)
record = functools.partial(_A.record, kind=KIND)
main = functools.partial(_A.main, kind=KIND)

if __name__ == "__main__":
    main()
