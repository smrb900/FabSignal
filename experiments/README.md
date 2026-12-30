# E01 · Screening benchmark

Start in [the engineering log](LOG.md). Record the hypothesis before evaluating. Review the [personal exercise](ERROR_REVIEW.md) after evaluation. Complete the case study after interpreting the errors.

## Run from the repository root

Use the pinned Python 3.13 environment in the [project setup](../README.md). The first command runs on synthetic fixtures. The second evaluates the historical holdout. It requires a new directory so an earlier run cannot be overwritten.

```sh
.venv/bin/python -m pytest -q tests/test_comparison.py
.venv/bin/python -m fabsignal.comparison --out experiments/E01
```

For a reproducibility check use a different output name. Keep thresholds and model settings fixed. The manifest records versions, archive checksum, code hashes and time boundaries. Compare CSVs within floating point tolerance.

## Protocol

Use the [UCI SECOM archive](https://doi.org/10.24432/C54305). The cohort is retrospective and was examined in earlier phases. A record is one production entity with a test timestamp. Failure is positive. Timestamp and source row number never enter the predictors.

| Window | Records | Use |
|---|---:|---|
| Earliest | 940 | Learn preprocessing, eligible signals, reference statistics and model parameters |
| Middle | 313 | Choose each cutoff and estimate review burden |
| Latest | 314 | Score frozen methods on identical records |

The split preserves timestamp ties. The training filter excludes signals above 50% missingness, constants after median imputation and signals without usable adjacent variation. Both classifiers use training medians and standardized inputs. The chart uses observed readings with raw training means and average absolute consecutive differences divided by 1.128. Missing readings interrupt moving ranges. A record without any eligible measurement stops the run for investigation.

- **Individuals chart** uses the maximum absolute standardized deviation. Each reading above three sigma triggers a conventional alarm, reported separately at the record level. Searching hundreds of signals increases alarm opportunity. The validation-selected version is a screening adaptation. Control limits do not define product specifications.
- **Logistic regression** uses class balancing and L2 regularization with alpha 1000, as in Phase 2.
- **Gradient boosting** uses balanced training sample weights, 100 depth-two trees, minimum leaf size 20, learning rate 0.04, square-root feature sampling and seed 42, as in Phase 3. Weighted scores are not calibrated failure probabilities.

Weights, filters and classifiers use training only. For each method, sort validation failure scores descending. The cutoff is the score at rank ceil(0.82 × validation failures). Include ties. This is the highest cutoff meeting the recall floor and minimizes validation false positives for that score. Never adjust it to the final records. The fixed three-sigma diagnostic is outside the competition.

In holdout.csv compare methods with recall at least 82% by raw false positives. Report a tie if tied, or no qualifying method if none achieves the floor. This is an exploratory ranking, not a deployment decision. AP is step-weighted average precision, FPR is FP divided by all passes. Scores have different units. A high AP need not imply a low false-positive count at the chosen operating point.

Use training_signals.csv to audit limits. validation.csv and validation_rows.csv show threshold evidence. predictions.csv links holdout decisions to the one-based source record, observed coverage and maximum-deviation signal. chart_reference.csv reports the strict three-sigma diagnostic. No aggregation of alerts is used.
