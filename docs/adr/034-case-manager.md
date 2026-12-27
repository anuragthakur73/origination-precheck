# ADR-034: The case manager, and figures accepted by checks

Date: 26 Dec 2026 · Status: **accepted** by Anurag, 26 Dec 2026 ("Accept and merge") · Builds [ADR-030](030-confirm-exceptions.md) · Joins ADR-024, ADR-029, ADR-031, ADR-033 · Phase 4

## Context
The readers, the checks, the rulebooks and the two appraisal agents each worked on their own. A loan could not go from a PDF to a decision.
ADR-030 (confirm only exceptions) was accepted and not built. On 26 Dec 2026 Anurag answered yes to: may a figure skip the officer when the fixed
rules and the model read the same figure and ADR-030's other conditions hold.

## Decision
1. **The case manager is fixed code, not a model** (`appraisal/case_manager.py`). It keeps one record per case, decides what runs next and lists
   what is left for the officer. An agent is called for one step at a time and never calls another.
2. **The steps:** files in, read by two readers, sorted, accepted by checks or put to the officer, bureau (after recorded consent), cross-checks,
   the appraisal agent of that product, then the sanctioning authority. Both products use the same officer page and the same authority page.
3. **Accepted by checks** (`appraisal/accept.py`, fixed rules) needs all five conditions of ADR-030. The record says "checks" and never an officer's name.
4. **Condition 1 is met by the pair of readers**, for the kinds and reader versions listed in the code (`MET`). A new prompt or rule set is not on
   the list, so nothing it reads is accepted until it is measured. A scan has one reading and goes to the officer; so do valuation and legal reports.
5. **It is worked out again on every change.** A later paper that contradicts an accepted figure sends it back to the officer.
6. **"Close to a limit" is 5%.** With one figure at a time 5% higher or lower, no rule's result and no recommended amount may change. Claude's default,
   agreed by Anurag with this record.
7. **The sample** is drawn from a hash of the case's random id: one in ten, chosen by nobody, and checkable afterwards.
8. **Any reader or agent switched off:** the officer confirms everything. The step has its own switch, `accept_by_checks`.
9. **An agent that stops, fails or disagrees with the rulebook** leaves the case with the officer, who may let it try again or go on without it. It is not run
   twice on the same facts by itself.
10. **An officer may send a case on with points open.** It is then referred, with their reason in the note.
11. **Whoever worked on a case does not decide it.** An appraisal whose case is reopened is withdrawn and cannot be decided.
12. **What is kept:** figures, dates, who confirmed each, checks and reasons. No name, PAN, account number or transaction. Pages go 30 days after the
    decision; a case untouched for 90 days is withdrawn (ADR-016).
13. **The letter to the customer** is fixed text for the officer to send. Nothing is sent by the system.

## Results
[Results page](../case-flow-eval.md), offline: the home case takes 12 of 32 fields to the officer, the business case 10 of 60. Of 1,220 single-reader mistakes
planted, none was accepted. The same mistake planted in both readings got through 18 times of 610.

## Limits
- **Both readers wrong in the same way** is caught only when a total or another document contradicts it. Gross pay and certificate dates have no such check.
- One applicant to a home loan, and sole proprietors to a business loan. Self-employed home loans go to the officer in full where their returns have one reading.
- The home case gets the fixed-rule checks of the pre-check, not the clause judgement step that calls bank-policy-qa.
- A salary credit is matched to the slip of the same month (ADR-024); pay credited in the next month goes to the officer.
- The home case's model readings are made up from its printed figures. No whole case has been run with a live model.
- Every document is synthetic. The business policy (0.1.0) was a draft until 28 Dec 2026, when Anurag confirmed it.
