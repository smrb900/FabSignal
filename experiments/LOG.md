# FabSignal engineering log

## E01 · Can isolated excursions help screen failed tests?

**Lead engineer** Samir Bayramzada  
**Status** E01 evaluated twice with identical outputs. Lead interpretation pending.

### Decisions before evaluation

1. **Objective chosen by Samir.** Minimize false positives subject to recall of at least 82%. Catching failures takes priority even if the review workload grows. Count individual records before any grouping.
2. **SPC chosen by Samir.** Use the largest standardized individuals-chart deviation across eligible signals to detect isolated spikes. A large excursion is a screening signal. SECOM labels identify test outcomes only.
3. **Advanced classifier chosen by Samir.** Fit 100 shallow gradient-boosted trees with balanced sample weights. Sequential fitting can focus on difficult examples but may amplify noisy failure labels. Compare with balanced logistic regression and the individuals chart on the same eligible signals.

### Coaching note before evaluation

The assistant tentatively predicts logistic regression. With 76 training failures and 444 eligible measurements, regularization may help combine weak additive effects. Interactions could favor boosting. Searching hundreds of signals creates many opportunities for an extreme reading. This prediction draws on earlier phases and is not a blind forecast. It fails if logistic regression falls below the recall floor or another eligible method has fewer false positives.

### Hypothesis · Samir

- “Logistic regression will win because the failure sample is small.”
- Falsification rule from the objective — logistic regression misses 82% recall or another qualifying method has fewer false positives.
- One operational assumption about when measurements are available —

### Run evidence

[Manifest](E01/manifest.json) · [Validation](E01/validation.csv) · [Holdout](E01/holdout.csv) · [Individual records](E01/predictions.csv) · [Chart reference](E01/chart_reference.csv)

The same cohort was previously examined. Both runs produced byte-identical outputs. No cutoffs were adjusted on the final period.

### Interpretation · Samir completes after the run

- Run directory and frozen settings —
- Which methods met the recall floor? Include TP, FN, FP, TN, precision, recall, average precision and total alerts —
- Which method would I choose, or why would I reject all three? —
- How much would recall change with one extra miss? —
- What limits my confidence in that choice? —

### Lessons · Samir completes after the error review

- What surprised me —
- Which assumption I would revise and why —
- One follow-up experiment and its acceptance criterion —
- What new data would be needed for a fair confirmation —

For another experiment, append a new dated entry with a distinct ID. Preserve the earlier hypothesis and any result that contradicted it.

## Intake milestone · automatic polling

**Lead decision.** Samir chose automatic retrieval over routine manual file uploads and a one-minute check over waiting for lot completion. The engineering motivation is earlier investigation in high-volume production. Increasing polling frequency shortens potential discovery delay. Equipment logging determines timestamp resolution.

**Prototype assumption.** A predictable simulator releases one reading per minute. Signal stale data after two missed minutes, and show check failures separately. Do not infer a fault occurrence time from the SECOM test time.

**Observed acceptance check.** The browser moved from five records to six with no manual reload. The first scheduled pickup occurred 60.01 seconds after startup pickup and 15.00 seconds after simulated availability. These numbers describe the local replay only.

**Next lead decision.** Should the first alert for a new record concern a single extreme measurement or a sustained shift? State which failure scenario matters most and what delay or false-alarm burden is acceptable.

## Alarm milestone · two-level escalation and hybrid recovery

**Lead decisions.** Samir selected early warnings followed by a critical incident on two violations in three readings. He wanted to distinguish upper, lower and alternating breaches for troubleshooting. A return to normal for three consecutive readings establishes statistical recovery. An engineer must acknowledge and document the review before closure.

**Implementation assumptions.** Provisional first-30 reference, per-signal windows, the two newest violations determine the pattern, missing readings interrupt both streaks, and a recurrence after recovery requires another acknowledgment. See [the walkthrough](../ALARMS.md).

**Open exercise for Samir.** Compare an upper and alternating example. What measurement or equipment evidence would change your first troubleshooting step? What would justify closing each incident?

## E02 · PVD schedule selection

**Lead decision.** Samir chose five hypothetical temperature levels and three independent runs per level. The planner supports both sequential and randomized complete block designs so an engineer can weigh chamber stability against time and equipment cost.

**Planning evidence.** The example schedules share all 15 wafer assignments. At 30 minutes per change the ascending sequence incurs 120 minutes of stabilization. The workshop blocked order incurs 390 minutes. The last temperature in period two equals the first in period three, so that boundary adds no time. This comparison excludes initial stabilization. No wafers were processed.

**Lead engineer to complete before the trial**

- My hypothesis about the temperature response and what would contradict it —
- Evidence about chamber stability, drift or maintenance history —
- Cycle minutes, hourly rate and available equipment time —
- Order chosen, block definition and saved run sheet or seed —
- Why the extra stabilization time is or is not justified —
- Primary measurement and guardrails —
- After the trial, observations, anomalies and lessons —

### E02 planning update · time contingency

Samir proposed an additional allowance for unexpected delays. The planner now separates the percentage buffer from optional whole-hour rounding. Under the alternate USD 600/h example, seven hours cost USD 4,200. Adding 10% gives 7.7 hours and USD 4,620. Rounding to eight hours gives USD 4,800. The availability of hourly billing and the actual equipment rate remain assumptions. No run order was approved or executed.
