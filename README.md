# FabSignal

**[Open the interactive dashboard](https://fabsignal.samir-bayramzada.chatgpt.site)** · [Download the offline app (ZIP)](https://raw.githubusercontent.com/smrb900/FabSignal/main/web/FabSignal.zip) · [Download the full source](https://github.com/smrb900/FabSignal/archive/refs/heads/main.zip)

FabSignal is a Python and Streamlit dashboard for semiconductor process monitoring, failure screening and wafer experiments. It combines historical UCI SECOM analysis, simulated incident review and a separate copper deposition experiment planner.

[Run locally](#run-locally) · [Screening case study](experiments/CASE_STUDY.md) · [Validation](VALIDATION.md) · [Alarm logic](ALARMS.md)

![Dashboard showing test outcomes and temporal changes in failure rate](reports/overview.png)

## Try FabSignal in a browser

Open the dashboard or unzip the offline download and open **FabSignal.html**. Neither requires installation or an account. In **Screening**, adjust a cutoff to compare missed failures and false positives. Open a signal to inspect its control chart. In **DOE planner**, choose **Try synthetic values** to see a worked example. Export your entries before refreshing or closing the tab.

The portable edition uses fixed historical scores and runs calculations on the device. The [Python application](#run-locally) adds model training, the timed replay, persistent incident history, versioned wafer studies and report generation. The localhost links below refer to that application. See [browser build instructions](web/README.md).

## DOE planner · hypothetical copper deposition

Open the [DOE planner](http://127.0.0.1:8517/?view=doe) after starting Streamlit. The planner runs without loading SECOM. It compares two orders of the same 15 independent one-wafer deposition runs. The analysis uses only readings saved by the engineer. The temperatures are illustrative and have no connection to the anonymized SECOM measurements.

![DOE budget comparison with whole-hour reservations](reports/doe-budget.png)

Open **Load a workshop example** to reproduce either the original USD 500/h assumption or the USD 600/h rate implied by a seven-hour, USD 4,200 estimate. Both examples use a USD 5,000 budget, 20 minutes per wafer and 30 minutes per temperature change. Edit any assumption before selecting a schedule.

**Reservation calculation.** Add the time buffer once to all scheduled minutes. If enabled, round the total up to a whole hour. Multiply reserved hours by the hourly rate, then compare the total with the budget. The [example budget export](experiments/E02-budget-example.csv) preserves both schedules and assumptions. The original run sheet still lists direct per-run costs. The budget export includes contingency separately at the plan level.

- The [sequential plan](experiments/E02-sequential.csv) groups replicates. The [workshop example](experiments/E02-blocked.csv) includes all five levels in each five-run period. The period labels on the sequential sheet allow visual comparison only. If periods capture changes in chamber condition, account for them in the blocked analysis. Randomization reduces systematic ordering bias but cannot remove every source of drift or carryover. See [NIST on randomized blocks](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).
- Select **Seeded shuffle** for a new reproducible permutation within each block. Choose a seed before observing results and save the exported order. Wafer IDs are placeholders. Allocate comparable wafers independently of lot position before a physical trial.
- Each plan assumes its first setpoint is ready. Stabilization time equals the number of actual changes multiplied by minutes per change. Total minutes equal 15 times cycle minutes plus stabilization. Cost equals total hours times the hourly equipment rate. Include any additional fixed per-wafer overhead in cycle time. The planner excludes initial setup, variable ramp times, maintenance and consumables. Blank inputs mean unknown. Review both plans before selecting a CSV export.
- Run `.venv/bin/python -m pytest -q tests/test_doe.py` for balance, assignment, cost and interface checks.

### Record wafer measurements

1. In **Schedules**, select a run sheet, enter a unique study name and click **Create study**. This freezes all 15 assignments, including the order, setpoints, periods and replicates. Create another study for a different plan.
2. Open **Wafer results**, choose the study and select a wafer by run number and ID. W01–W15 are local to each study. Use Notes to identify the physical wafer, instrument, operator and measurement conditions.
3. Enter at least one reading and click **Save measurements** before switching views. Blank means unmeasured. Thickness, resistivity, sheet resistance and grain size must be positive. Stress can be signed. Enter measured resistivity directly. The planner does not compute it from other fields.
4. Reopen the study to add readings or correct a wafer. Each save stores a full revision with a UTC save time. Clearing a previously filled field removes it from the latest revision. **Recorded** means at least one reading exists. Check **Revision history** for earlier values.
5. **Download results CSV** exports the latest readings and original run sheet, including pending wafers. Back up `data/doe.sqlite` with the app stopped to retain all studies and revisions. This local file is ignored by Git. There is no user authentication or cloud sync. Data is separate from SECOM and never drives equipment.

Run `.venv/bin/python -m pytest -q tests/test_measurements.py tests/test_doe.py` for storage and planner checks.

### Analyze a study

In **DOE planner → Analysis**, choose a study and a response. The response menu shows coverage for each measurement. The plot groups wafers by planned setpoint, even when actual deposition temperature is the selected response. Only the latest revision per wafer contributes. Hover over markers to trace a result to its wafer, period and run. Raw SD and range include any period variation.

Partial studies show descriptive statistics and missing wafer IDs without imputation. The following tests require all 15 readings for the selected response and measurable residual variation.

| Run order | Fixed effects | Setpoint df | Residual df | Limitation |
| --- | --- | ---: | ---: | --- |
| Sequential | Categorical setpoint | 4 | 10 | Time drift is confounded with temperature |
| Randomized blocks | Categorical setpoint and period | 4 | 8 | One run per cell prevents separate interaction estimation |

The [randomized block model](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm) compares setpoints across the same three periods. In both designs the setpoint F statistic divides the setpoint mean square by the residual mean square (MSE). The null hypothesis is equal means at all five setpoints. Each pointwise 95% interval uses the setpoint mean ± t(0.975, residual df) × √(MSE / 3). These intervals describe uncertainty in means and do not predict the next wafer.

Assume independent, approximately normal errors and common variance. With only three wafers per level, review unusual readings and time trends before interpreting the test. Specify a primary response in the experiment log before comparing p-values. The exploratory 0.05 threshold has no adjustment across responses. A small p-value does not identify which pairs differ, prove a physical mechanism or establish practical significance.

Run `.venv/bin/python -m pytest -q tests/test_doe_analysis.py` to compare the calculations against SciPy one-way ANOVA and independent nested least-squares fits using synthetic fixtures.

## Lead engineer workshop

Start with [E01](experiments/README.md), then record decisions in the [experiment log](experiments/LOG.md). The [error review](experiments/ERROR_REVIEW.md) and [case study workshop](experiments/CASE_STUDY.md) are for personal completion.

## Run locally

From the repository root on macOS or Linux, use Python 3.13. For a fresh copy first run

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Then run

```sh
.venv/bin/python -m fabsignal.core
.venv/bin/python -m pytest -q
.venv/bin/streamlit run app.py --server.port 8517
```

Open http://127.0.0.1:8517 and stop with Ctrl+C. First use downloads the [UCI archive](https://archive.ics.uci.edu/static/public/179/secom.zip) into data/ and checks SHA-256. Subsequent runs work offline. The pinned environment was tested on macOS with Python 3.13.12. Floating-point scores may vary slightly across numerical libraries.

## Alarms and incident review

Open [Incidents](http://127.0.0.1:8517/?view=incidents) to investigate live replay signals or practice acknowledgment, recovery and manual closure in a separate synthetic chamber. The [engineering walkthrough](ALARMS.md) covers rules, example readings, code locations and workload checks.

## Live feed · one-minute intake prototype

With Streamlit running, open [Live feed](http://127.0.0.1:8517/?view=live). This is an accelerated local replay of the UCI archive. There is no connection to a fab, no external credential and no equipment control.

![Simulated intake showing the first automatic pickup](reports/live-feed.png)

1. The first visit starts a shared worker in the local Streamlit process. The simulator seeds five records once, then writes one row per minute to data/replay/fab.sqlite. The source follows archive order and stops after all 1,567 records. Original gaps are compressed. The reader opens the source in read-only mode. It polls immediately and then every 60 seconds. The simulator normally writes 15 seconds ahead of the next poll.
2. A different database, data/replay/monitor.sqlite, stores received measurements, pickup times and last poll status. Sequence numbers track progress even when test times are identical. A transaction stores new rows and health together. Reopening the view uses the persisted sequence without reseeding. A server restart requires opening Live feed again to restart the worker. No standalone service is installed.
3. The display refreshes every five seconds while open. Select any of the 590 measurements to examine the last 60 arrivals. The CSV exports the displayed rows and selected measurement. The outcome is the archived pass/fail label. Models and historical reports remain separate.
4. **Test time** is the archived test timestamp with unspecified timezone. **Available** is when the simulator released the row. **Picked up** is when the consumer fetched it. Both replay timestamps use UTC. Delay is pickup minus availability. None identifies when a physical fault began.
5. **Pause source** stops new simulated writes for all viewers. An already released row can still arrive. After 120 seconds without a pickup the dashboard shows a stale-feed warning while successful empty polls continue. A failed read or overdue poll has its own warning. Resume the source to recover. Completion has a separate status. The two-minute limit is a prototype assumption for a predictable one-row-per-minute simulator.
6. For a repeatable check, run `.venv/bin/python -m pytest -q tests/test_feed.py`. Tests use temporary SQLite files and exercise the read-only connection, duplicate prevention, a stopped source, recovery, tied timestamps and dashboard controls. The live data files are excluded from Git.

## Phase 5 · Validation

Open **Validation** to inspect five nested chronological tests, including an optional 24-hour training gap and paired date-bootstrap intervals. The Phase 4 reference caught 26/37 failures across these windows. The stricter model lowered false positives by 32 but lost three catches. The recall-first model reached 86.49% recall at the cost of 191 more false positives. Neither candidate met both objectives. Independent validation awaits compatible new lots.

![Temporal validation and record-level false positives](reports/phase5/validation.png)

Run `.venv/bin/python -m fabsignal.phase5` to regenerate the [internal comparison](reports/phase5/summary.csv), [window metrics](reports/phase5/windows.csv), [record margins](reports/phase5/predictions.csv) and frozen models. The dashboard reads these saved results. Use the [validation protocol](VALIDATION.md) for limitations, verification of measurement compatibility and separate prospective scoring and outcome evaluation commands.

## Phase 4 · Screening decisions

Open **Decisions** to compare a candidate with the established Phase 2 classifier. Earlier views preserve historical policies for comparison. Regenerate the [engineering PDF](reports/phase4/FabSignal.pdf) and [audit files](reports/phase4/) with `.venv/bin/python -m fabsignal.phase4`. Existing installations need the refreshed requirements file for ReportLab. The PDF uses default settings. The scenario CSV follows the controls.

![Screening decision controls](reports/phase4/decisions.png)

### Decision rule and review budget

1. Score four chronological development windows covering 627 records and 22 failures. Fit two class-balanced logistic models on earlier data only. The first reproduces Phase 2. The second omits a signal if its absolute Pearson correlation with a retained signal is at least 0.95 after training-only preprocessing. Keep the first representative in source order. The final second model excludes 171 inputs. The [audit](reports/phase4/correlations.csv) identifies each representative. This analysis does not justify removing physical sensors.
2. On the pooled forward scores, use the largest incumbent cutoff meeting 82% recall. Set the second cutoff at the smallest second-model margin among the 19 development failures the incumbent caught. Subtract those cutoffs from the corresponding decision scores and take the smaller difference. At zero both checks must pass. The resulting margin is a ranking statistic.
3. Sweep distinct margins with ties together. Minimize false positives plus miss cost times false negatives, subject to pooled recall at least 82% and a maximum fraction reviewed. Prefer fewer misses on equal costs. Illustrative defaults are 20 units per miss and 80% capacity. The default offset is zero, with development load 486/627. Below 77.51% capacity no tested threshold meets the floor. The interface reports infeasibility rather than relaxing recall.
4. Refit the two base models through record position 1,253 and apply the frozen decision to the final 314. The [comparison](reports/phase4/comparison.csv) counts records before incident grouping. [Individual decisions](reports/phase4/records.csv) show exactly 15 changed outcomes, all passing records. The new policy still flags 143 of 297 passes. Recall of 14/17 has a descriptive Wilson 95% interval of 59.0% to 93.8% under independence. A single additional miss would put recall under 82%.

The original final period has been reviewed repeatedly. Development scores are used for decision design and their results are optimistic. The historical improvement is exploratory. Cost and capacity controls support sensitivity analysis only. Freeze policy and evaluate new lots with known data availability, clustered uncertainty and confirmed review costs before operational use.

### Calibration and diagnosis

- **Calibration** fits a regularized sigmoid to the incumbent's out-of-fold raw decision scores without class weighting. It estimates failure risk separately from the two-model decision rule. The constant benchmark uses 22/627. On the final records the calibrated mean was 3.45% versus 5.41% observed. The small Brier improvement over constant risk leaves little evidence of useful absolute probabilities. Quintiles use final predictions for visualization only. Wilson intervals describe group rates, not confidence in individual predictions. See [scikit-learn calibration guidance](https://scikit-learn.org/stable/modules/calibration.html).
- **Contributions** uses the original 940-record PCA reference. Q terms are squared reconstruction residuals. Signed T² terms multiply each centered feature by the matching element of the inverse-variance-weighted score projection back to feature space. Tests verify all terms sum to the Phase 2 statistics. Extreme standardized readings can dominate because some reference variances are tiny. Check units and measurement quality before drawing conclusions. No term establishes causality.
- **Virtual cell** simulates eight measurements using three latent Gaussian factors and independent noise. A three-component PCA fit uses 1,500 synthetic normal records. An independent 1,000 set the Q limit. Four scenarios share the same 500 simulated observations. Pressure offset changes one sensor. Flow restriction changes pressure, flow and thickness. Thermal drift ramps the heater, chuck and stress channels. These are illustrative mechanisms in arbitrary units, with no inferred identities for SECOM columns.

## Phase 3 · Fault investigation

Open **Investigate**. Run `.venv/bin/python -m fabsignal.phase3` to reproduce the [report](reports/phase3/review.md) and [CSV files](reports/phase3/). All decisions are historical simulations. A fresh clone needs the same pinned environment as Phase 2. On systems with restricted CPU discovery, prefix the command with `LOKY_MAX_CPU_COUNT=1` for a single-worker run.

![Incident view](reports/phase3/patterns.png)

### Fault patterns and process alarms

1. Fit the Phase 1 transformations on the first 940 records. Rank signals by absolute standardized deviation. Average the largest five magnitudes after capping each at eight standard deviations. Flag values strictly above the training 95th percentile. This heuristic limits outlier dominance but saturates some scores.
2. Fit three K-means clusters (30 starts, seed 42) to the 46 flagged reference records using standardized summaries of the capped deviations. The summaries describe peak magnitude, mean of the largest five, RMS, breadth above three sigma and signed mean. Assign later alarms to their nearest center. The peak saturates across the training alarms and adds little information. Three groups are an exploratory choice. No labeled physical fault classes exist here.
3. Group consecutive alarms of the same pattern using a separate clock per pattern, with a default inclusive gap of 60 minutes and a strict four-hour cap from incident opening. Other patterns can interleave. Repeated readings stay visible. Confirm tool and lot relationships before treating a group as one excursion.
4. Review **Yield loss** for failure counts and Wilson intervals. Signals are ranked by frequency among the five largest deviations within each group. Small sample sizes, dependence and imputation limit interpretation. Only one of 28 failures in the monitoring period triggered this detector. Do not gate failure screening on a process alarm.

### Failure screening and queue

The existing Phase 2 classifier remains frozen. The Phase 3 comparisons use the same four expanding windows and the same pooled 82% recall floor. Every fold learns its own preprocessing. The development grid covers point-biserial feature ranking (20, 60, 150 or up to 500 inputs), three regularization strengths, clipped deviations with absolute terms, balanced depth-two gradient boosting and a logistic/boosted average. Top 500 uses all available inputs if fewer survive. The rank diagnostics use rolling 64- or 128-record score percentiles including the current observation. Their consensus averages four ranks. Those diagnostics did not improve the baseline in development.

The top 60 model had 399 development false positives versus 478 for Phase 2, but 207 versus 158 in the previously reviewed final period. Its higher average precision did not translate into fewer alarms at the selected threshold. A secondary boosted check required half the smallest boosted score among development failures caught by Phase 2. Both thresholds must be met. It removed no false positives. The two-stage score is the smaller of the two score-to-cutoff ratios. These experiments used a previously examined test period, so any future change needs independent confirmation.

**Screening queue** batches alerts using a different clock from process incidents. The first alert opens a batch, subsequent alerts join immediately until the duration expires, and a record exactly at expiry starts the next batch. At 30 minutes, 172 alerts form 132 entries. All 158 false-positive records remain. Batch membership conveys no shared mechanism. The queue preserves every record ID and result, including failures within mixed batches.

### Synthetic drift

Compare Individuals, EWMA and CUSUM using 250 paired simulations with seed 42. The reference has mean zero and unit moving-range sigma. Each trial uses 30 independent standard normal observations followed by a 50-reading step or linear ramp. Early signals count separately and exclude that chart's trial from conditional detection estimates. Median delay uses detected trials only. This comparison cannot establish fab alarm rates.

## Phase 2 · Monitoring and alert review

Run `.venv/bin/python -m fabsignal.phase2` to regenerate the [engineering report](reports/engineering.md), [candidate comparison](reports/candidates.csv), [rolling evaluation](reports/rolling.csv), [stability](reports/stability.csv) and [final comparison](reports/comparison.csv). The first Alert review load fits five windows locally and can take several seconds.

![CUSUM with two-sided decision limits](reports/cusum.png)

### Monitoring workflow

In Control chart, choose a measurement and compare the same window across methods. Use the exported CSV to inspect flagged records. Default charts use the first 940 records as the fixed reference. Test-only views continue from validation. State advances by observed reading, ignoring time gaps. Missing rows retain state and draw a gap.

- [EWMA](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc324.htm) starts at the reference mean. The newest reading gets weight λ (default 0.2). At observed step t the half-width is 3σ √[λ(1−(1−λ)²ᵗ)/(2−λ)]. A long excursion may flag many readings.
- [CUSUM](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc323.htm) accumulates standardized deviations z using max(0, previous upper + z − k) and min(0, previous lower + z + k). Both reset after crossing ±h. Defaults k = 0.5 and h = 5. Both charts use mean moving range divided by 1.128 for σ.
- PCA uses the original training preprocessing. T² sums squared component scores divided by their variances. Q sums squared reconstruction errors. The 99th percentile limits are empirical and separate. Real false alarm rates require confirmed stable data. Chart counts are not comparable to classifier false positives.

### Screening decision

Alert review uses four expanding temporal fits beginning at 40%, 50%, 60% and 70% of the series. Each scores the next 10% with newly fitted training-only preprocessing. Timestamp ties stay together. The pooled 627 records contain 22 failures. At least 19 must be caught to meet the assumed 82% floor. For each candidate choose the largest feasible cutoff, then minimize false positives and break ties by more true positives. The pooled cutoff is tuned on these windows, so per-window scores are descriptive. The earlier windows do not independently validate the policy.

Candidates are strongly regularized balanced logistic regression (Shrinkage, alpha 1000), the original weighted forest retrained within each fold, and an equal blend of forest score and prior-adjusted logistic score. The adjustment multiplies logistic odds by training failure-to-pass odds. The selected model is refitted on all 1,253 development rows. The original model used only 940, so the gain cannot be attributed to a single change.

On the previously examined 314 records, 65 fewer false alarms came with one additional missed failure. The two policies tie when one miss costs 65 false alarms, assuming linear costs and no other differences. The dashboard cost input is a sensitivity analysis. The recall floor is a development constraint with no guarantee on fresh data. Validate prospectively before operational use.

Record explanations use [interventional linear SHAP](https://shap.readthedocs.io/en/latest/generated/shap.LinearExplainer.html) in log odds, computed exactly as coefficient times displacement from the training mean after transformation. Each fit verifies reconstruction of its scores. Rank stability summarizes mean absolute contributions in the four earlier windows. Correlation limits physical interpretation.

## Original workflow

1. **Overview** shows pass/fail volume and historical rates. Failures drop from 8.09% in training to 3.51% in validation and rebound to 5.41% in test. Check for changing mix before reusing a threshold.
2. **Control chart** starts with S001. Choose Test, inspect beyond-limit points, and look up their original record numbers in Failure screening. The [NIST individuals chart](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc322.htm) uses the first 940 records and adjacent valid pairs only. Missing measurements interrupt the moving range. Equal timestamps retain source order. These provisional limits assume a stable reference and independent samples. Serial dependence, irregular sampling, outliers and searching many channels can inflate alarms. No engineering specifications are supplied.
3. **Failure screening** compares scores and frozen cutoffs. Select Missed failures to inspect escapes. Isolation Forest uses negative sample scores with a training 95th percentile cutoff. Unusual measurements and failed tests are distinct events.
4. **Signals** ranks standardized logistic coefficients and exports the complete inventory. Check missingness and correlated proxies, then request sensor definitions, calibration logs, tool history and lot genealogy. Confirm suspected mechanisms experimentally before recommending a recipe change. Model importance cannot establish causality.

## Baseline experiment design

[McCann & Johnston (2008), SECOM, UCI](https://doi.org/10.24432/C54305), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This repository includes derived summaries, renamed signals and model outputs. The catalog lists 591 features. The measurement file has 590 columns, named S001–S590 here. The separate labels file supplies test time and outcome (−1 pass, +1 fail). Row identifiers are one-based source positions. The archive has 104 failures among 1,567 records, 41,951 missing values and no identical complete row vectors.

- Stable chronological holdout with intact timestamp groups. Train 940, validate 313, test 314. Time and record ID never enter model matrices. Full-period descriptive summaries are separate from model fitting.
- Training alone determines which columns exceed 50% missingness, medians, zero-variance removal and scaling. 444 inputs remain. Balanced logistic regression uses L2 regularization (alpha 10). The 300-tree forest balances each bootstrap and requires three samples per leaf. Both use validation F2 to emphasize recall, breaking ties toward lower cutoffs. No refitting on validation. Seed 42 for both tree ensembles.
- Average precision (AP) sums precision weighted by recall increments, a stepwise PR-AUC. The constant training prevalence score provides a reference equal to test prevalence for AP. Its all-alert cutoff illustrates the cost of perfect recall. Scores are uncalibrated. Precision with no alerts is defined as zero.
- Logistic regression found 15 of 17 failures with 223 false alarms. The forest found 9 with 147 false alarms. Validation AP favored the forest, while test AP favored logistic regression. With 11 validation failures and 17 test failures, neither ranking is strong evidence of generalization. No model is recommended for automated disposition.
- This is retrospective classification. SECOM does not establish whether inputs were available before test or whether lots cross periods. Future tuning requires fresh evaluation data. See the [roadmap](ROADMAP.md) for prospective validation and monitoring.

## Repository guide

- **fabsignal/core.py** handles ingestion, preprocessing, modeling, SPC calculations and reporting.
- **app.py** renders Plotly and Streamlit views, caching fits across interactions.
- **reports/** contains the generated [audit](reports/audit.md), [metrics](reports/metrics.csv), [signal inventory](reports/signals.csv) and a browser preview. The CLI regenerates the first three files.
- **tests/** checks data integrity, time boundaries, preprocessing, hand-calculated metrics, holdout-label independence, saved results and dashboard navigation.
- **.streamlit/config.toml** binds the server to loopback. No external inference service or credentials are needed.
