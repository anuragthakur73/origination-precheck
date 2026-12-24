# Bank statement reader accuracy (Project 2C session 7, ADR-024 decision 20): eval/appraisal_reads.py for the bank
# statements (10 with known values, 2 with planted text; appraisal_docs/expected.json). The model copies the table; the
# salary credits and EMI lines are then found by code (appraisal/statement.py) and scored too, so a misread that the
# balance check does not catch still shows. Model only.
#
#   python -m eval.statement                                                   scores the recording, offline
#   python -m eval.statement --record --repeat 3 --env ..\bank-policy-qa\.env   reads the statements live (images go to the provider)
import functools
from eval import appraisal_reads as _A

KIND = "bank_statement"
RECORDING = _A.KINDS[KIND][3]
expected = _A.expected
documents = functools.partial(_A.documents, kind=KIND)
score = functools.partial(_A.score, kind=KIND)
show = functools.partial(_A.show, kind=KIND)
record = functools.partial(_A.record, kind=KIND)
main = functools.partial(_A.main, kind=KIND)

if __name__ == "__main__":
    main()
