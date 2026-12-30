# Phase 5 validation protocol

## Scope and acceptance
UCI SECOM has already been explored. Treat all runs on this archive as internal. Do not replace the Phase 4 reference on the basis of the final slice. Require a prospectively scored cohort with compatible measurements and outcomes, fewer false positives on the same records and at least 82% observed recall. Report uncertainty and any periods below target. Do not claim a guaranteed minimum or promote a policy automatically.

## Internal protocol
Five successive outer windows each hold about 10% of all records, beginning halfway through the archive. Keep timestamp ties together. Repeat with a 24-hour separation before each training cutoff, including inner windows. Each outer fit uses only earlier records. Four inner forward windows starting at 50%, 62.5%, 75% and 87.5% of that fit's history estimate thresholds. No training labels from an outer window enter its own fit. Older outer blocks may become training history after that block's time has passed.

Reproduce the Phase 4 dual margin at zero offset. This is the original default screening rule. Show review burden directly, without imposing a capacity cap on backtests. Compare a third logistic score trained on clipped standardized readings with unstable inputs downweighted by the variation of their means across four training periods. It may veto an alert only below the smallest third-model score among failures caught by the dual rule in the inner windows. This design prioritizes maintaining development recall. It cannot rescue failures missed by the reference.

Evaluate raw counts before grouping. Report pooled recall, precision, false-positive rate, average precision and each window's counts. Report paired differences and descriptive uncertainty by resampling whole test dates. Repeat the original 80/20 split separately for reproduction. Do not search alternative cutoffs on the final period.

## Exploratory amendment after the first replay
The third-score veto lost true positives. Keep it visible as a rejected experiment. Evaluate one recall-first alternative using the mean of the full, pruned and stability-weighted margins. Use the floor of 10% times (n + 1) as the one-based rank among n earlier failure scores, bounded below by one. This adds headroom above 82% in development. It is a heuristic under temporal drift. Compare directly with Phase 4 including false positives. The choice follows inspection of the first replay, so the results are exploratory. No additional search on the final period.

## Results on the archive

The reference reproduces every saved Phase 4 decision on the previously reviewed 314 records. Its 14/17 recall on that slice does not transfer across time. The replay refits models and thresholds at each boundary. It measures the training procedure, not five independent tests of a single frozen model.

| Separation | Policy | Caught | False positives | Recall | 95% interval |
|---|---|---:|---:|---:|---:|
| None | Phase 4 reference | 26/37 | 407 | 70.27% | 55.0–85.0% |
| None | Stability veto | 23/37 | 375 | 62.16% | 45.5–79.4% |
| None | Recall first | 32/37 | 598 | 86.49% | 76.9–95.3% |
| 24 hours | Phase 4 reference | 24/37 | 412 | 64.86% | 46.2–81.5% |
| 24 hours | Stability veto | 16/37 | 380 | 43.24% | 28.6–59.3% |
| 24 hours | Recall first | 36/37 | 602 | 97.30% | 90.0–100% |

The same 784 records are scored twice. The historical 314 are a subset. Never add these sample sizes. The no-gap reference missed six of nine failures in window 3. The recall-first alternative still missed three of nine in window 1. Neither candidate met both goals. Keep both experimental. No production recommendation follows.

Intervals use 3,000 paired resamples of 37 whole test dates, seed 42. A draw samples dates with replacement and retains all records for each date. Recall excludes draws without failures. The paired false-positive difference is candidate minus reference. These intervals condition on fitted predictions. They omit refitting uncertainty and do not account for dependencies across dates, unknown lots or evaluation reuse. Pooled average precision combines margins across retrained models, so also inspect individual windows. All decisions use margins greater than or equal to zero.

## Independent cohort procedure

The [UCI release](https://archive.ics.uci.edu/dataset/179/secom) contains the measurement and outcome files used throughout. No new compatible cohort has been verified. The following commands are for new data only. The tests use synthetic fixtures solely to check the interface.

1. Before looking at outcomes, predefine the lot population, reporting horizon, decision time and review costs. Verify all 590 anonymous signal identities, units, missing codes and measurement availability with the data owner. Require no shared lots or duplicated entities with the original archive. SECOM lacks lot IDs, so software alone cannot establish this. Use de-identified identifiers.
2. Preserve the [model manifest](reports/phase5/manifest.json) and frozen NumPy file independently. The fits use the first 1,253 SECOM records and earlier inner predictions for thresholds. No batch adaptation, external training or label-dependent selection occurs. Exact vectors matching any of the 1,567 records are rejected even with changed identifiers.
3. Copy the [measurement header](reports/phase5/measurements-template.csv) to data/new.csv. Keep the exact column order. Use unique record IDs, at least two distinct lot IDs, ascending YYYY-MM-DD HH:MM:SS timestamps after the archive, numeric measurements and blanks for missing values. Later timestamps and distinct rows do not by themselves prove independence. Confirm provenance manually.
4. Run the first command below. Archive scores.csv and receipt.json with an independent reviewer before obtaining outcomes. SHA-256 checks detect accidental changes, but the local files are not an immutable timestamp service. Keep each run directory unique.
5. Once all outcomes mature, use the [outcome header](reports/phase5/outcomes-template.csv) for data/outcomes.csv. Encode pass as 0 and failure as 1. Every scored record must appear once, with both classes represented. Run the second command. The results file is created only once and uses paired lot bootstrap intervals. A small number of lots cannot support reliable inference.

```sh
.venv/bin/python -m fabsignal.prospective score data/new.csv data/cohort-01
.venv/bin/python -m fabsignal.prospective assess data/outcomes.csv data/cohort-01
```

Review the resulting evaluation.csv. A true value for the observed targets is descriptive only. Check lot mix, misses, confidence bounds and the cost of false alerts before drawing conclusions. Validate again on fresh lots if any model, feature map or operating point is changed. The dashboard displays the internal replay only. New cohort files stay under ignored data/.
