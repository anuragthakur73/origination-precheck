# Appraisal copilot banker set v1 (Project 2C session 4)

30 synthetic home-loan cases (BS01-BS30), sanction date 15 Apr 2027, policy v1.2: one applicant each, all documents on
file. Claude generated the facts ([cases.json](cases.json)) and saved them before any label; Anurag labelled every case
in a sheet that showed the facts only (no rulebook result, no case category), on 24 Dec 2026: decision, amount, main
reason, note ([labels.json](labels.json)). He corrected two slips before any result was shown (rule number 004 -> 040
on BS01, BS04, BS30; BS11 relabelled after the overdue date was pointed out); both are recorded in the labels.

**Never used for tuning.** A disagreement is recorded first; any rule change is Anurag's decision and is named in
[explained.json](explained.json), never folded into the labels. First result (rulebook S3, f81bad0): 22 of 30.
Score now: [RESULTS.md](RESULTS.md), written by `python -m eval.appraisal_banker --write`; not a CI gate.

Limits: one labeller; cases built by Claude, so this measures agreement with Anurag's reading of Demo Bank's policy,
not with real-world credit practice. Synthetic data only.
