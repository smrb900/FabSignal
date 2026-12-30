# FabSignal development roadmap

## 1 · Establish the data contract
Start with a local Python 3.13 environment. Pin the UCI archive by SHA-256, parse the separate feature and label files in source order, validate dimensions and label encoding, then order by test timestamp. Preserve row IDs and audit duplicates, nulls and tied times. Confirm the physical column count directly against the files.

## 2 · Characterize process variation
Build repeatable EDA covering observed test yield, missingness, constant signals and time coverage. Separate the first ~60% of time-ordered records as development data. Estimate individuals-chart limits there using successive moving ranges. Show missing readings as gaps and flag future observations. Check a hand-computed fixture. Treat limits as provisional until process stability and tool mix are known.

## 3 · Benchmark failure screening
Reserve ~20% for validation and the final ~20% for one fixed evaluation. Keep equal timestamps together. Fit missing-value handling and feature filtering only on development data. Compare prevalence, balanced logistic regression and a weighted random forest. Select thresholds on validation using F2 to favor recall. Report average precision, confusion counts, precision and recall, including alert burden. Lock the comparison before reading test outcomes.

## 4 · Deliver the local MVP
Expose a Plotly/Streamlit exploration workflow with signal lookup, time traces, failure review and model diagnostics. Add multivariate anomaly screening, model-specific attribution and a downloadable analysis summary. Verify the archive, edge cases, reproducibility, dashboard interactions and a clean startup. Keep raw data and environments local.

## 5 · Validate for a real engineering decision
Obtain signal names, units, measurement availability, tool, lot, product and maintenance histories. Define the decision time and quarantine downstream measurements. Re-evaluate with rolling origins, lot separation, delayed labels and uncertainty intervals by lot. Compare alert budgets and false-negative costs with process owners on new data. Require prospective evidence before changing recipes or disposition.

## 6 · Extend monitoring and reporting
Qualify Phase I limits per stable process family. Assess autocorrelation, gauge capability and multiple testing. Compare EWMA and CUSUM on injected shifts and estimate false alarms per shift. Add scheduled reports with dataset and model versions, drift and action ownership. Pilot read-only shadow operation with escalation and rollback criteria. No automatic equipment control.

## Phase 2 update
Implemented EWMA, two-sided CUSUM, PCA T²/Q, four rolling development windows, recall-constrained screening, cost sensitivity, linear SHAP, rank stability and an engineering report. See reports/engineering.md for measured results. Remaining work includes confirmed stable-run alarm calibration, timestamped lot and tool metadata, prospective tests of recall and cost, and scheduled report delivery.

## Phase 3 update
Implemented exploratory fault clustering, event consolidation, review batches, synthetic step and ramp experiments, yield investigation and nonlinear screening comparisons. The 82% historical recall floor is met by the unchanged Phase 2 policy. Reducing record-level false positives remains open. Collect independent, timestamped, lot-separated data and verified process alarm labels. Freeze evaluation windows, score availability, review costs and the operating point before testing again. Measure workload separately from classification performance.

## Phase 4 update
Implemented sigmoid calibration, recall and cost constraints, screening with correlated inputs removed in a second fit, PCA contribution views, an eight-channel synthetic deposition cell and a reproducible PDF. See [the Phase 4 comparison](reports/phase4/comparison.csv). Preserve Phase 2 as the comparator. The Phase 4 candidate reduced record-level false positives by 15 on the previously reviewed period. The observed recall floor is fragile. Validate the candidate and calibration on independent lots before operational adoption.

## Phase 5 update
Implemented nested temporal validation, a gap sensitivity check, paired date bootstrap, two challenger policies and a separate frozen-model workflow for later lots. Neither challenger simultaneously reduced false positives and met the historical recall floor across windows. The reference remains a comparator only. External cohort validation is pending. See [the protocol](VALIDATION.md).

## Live intake milestone
The local simulator and read-only collector now replay SECOM records every minute. A separate view shows source freshness and recent measurements. Next, choose the alert rule before implementing intake-triggered process alarms. The historical E01 error review and independent validation remain open.

## DOE planning milestone
The planner compares sequential and randomized complete block orders for 15 independent runs. It supports schedule export and optional time and cost inputs. The lead engineer will choose a run order and response criteria before further experimental analysis.

## DOE measurement and analysis milestone
Engineers can freeze a study, save versioned wafer readings and inspect setpoint means, replicate variation and pointwise confidence intervals. Complete responses use one-way or period-adjusted ANOVA. Physical validation and selection of engineering acceptance criteria remain open.
