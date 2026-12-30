# FabSignal · Case study workshop

## E01 · Failure screening on historical SECOM records

The objective was to minimize false positives while detecting at least 82% of failures. The [chronological holdout](E01/holdout.csv) contained 17 failures and 297 passes.

| Method | Failures detected | False positives | Precision | Recall | Average precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| Individuals chart | 16 | 271 | 5.6% | 94.1% | 0.045 |
| Logistic regression | 9 | 136 | 6.2% | 52.9% | 0.073 |
| Gradient boosting | 15 | 223 | 6.3% | 88.2% | 0.091 |

Gradient boosting met the recall floor with 48 fewer false positives than the chart and missed one additional failure. It still flagged 238 of 314 records for review. Logistic regression missed the recall floor. The same cohort had been examined in previous experiments, and a single additional miss changes recall by 5.9 percentage points. Independent validation and an assessment of review capacity are needed before operational use.

The following prompts support a separate engineering review. The personal error analysis remains open.

## Opening

A process engineer can investigate only a limited number of alerts. On a historical semiconductor dataset, how much review work would a simple process chart, a linear classifier and a nonlinear classifier create while trying to detect at least 82% of failed tests?

## Evidence to bring

1. Explain your choice of a recall floor and the cost of a miss in your own words. State the operational assumptions you cannot verify.
2. Draw the time split. Mark exactly where signal selection, chart limits, model weights, thresholds and final metrics were learned or measured.
3. Present the three methods in one table with counts, recall, precision and average precision. Include conventional chart alarms as a separate reference.
4. Show one investigated record from [your exercise](ERROR_REVIEW.md). Separate observations, possible explanations and the evidence you would request.
5. Reconcile your result with the [earlier rolling validation](../VALIDATION.md). Explain why reusing the same public records limits the strength of the claim.
6. Give a disposition recommendation and state what would make you revise it. Avoid estimates of yield improvement or cost savings without evidence.

## Interview rehearsal

After the case review, answer one question at a time without reading code. The interviewer will probe your design choices, leakage controls, interpretation of false alarms and next fab investigation. Record feedback and revise your explanation after the interview.

Opening prompt — A supervisor says the process chart catches failures, so the signal with the largest deviation must be the cause. How would you respond, and what would you check on the line first?
