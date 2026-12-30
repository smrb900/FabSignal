# FabSignal / SECOM screening audit

1567 records · 590 signals · 104 failures · 93.36% observed pass rate

41951 missing readings · 116 constant or empty signals · 0 repeated measurement vectors · 444 model inputs

## Chronological partitions

- Train (2008-07-19 11:55:00 to 2008-09-20 05:34:00) — 76 failures / 940 (8.09%)
- Validation (2008-09-20 06:08:00 to 2008-10-02 19:25:00) — 11 failures / 313 (3.51%)
- Test (2008-10-02 20:54:00 to 2008-10-17 06:07:00) — 17 failures / 314 (5.41%)

## Held-out performance

AP is non-interpolated PR-AUC (average precision). Only validation AP refers to earlier data. Supervised cutoffs maximize validation F2.

```
            Validation AP  Cutoff      AP  Precision  Recall       TP        FP       FN        TN
Prevalence        0.03514 0.00000 0.05414    0.05414 1.00000 17.00000 297.00000  0.00000   0.00000
Logistic          0.02927 0.00010 0.08490    0.06303 0.88235 15.00000 223.00000  2.00000  74.00000
Forest            0.07242 0.08701 0.07537    0.05769 0.52941  9.00000 147.00000  8.00000 150.00000
Isolation         0.05010 0.43751 0.05042    0.06250 0.05882  1.00000  15.00000 16.00000 282.00000
```

## Largest absolute standardized logistic coefficients

```
S060    0.8586
S057    0.6575
S001   -0.5967
S545    0.5843
S461    0.4682
S563   -0.4519
S487    0.4435
S486   -0.4165
S564   -0.3965
S489   -0.3949
```

Associations depend on correlated inputs and missingness. No physical causes are identified. Measurement availability before test and lot independence are unknown. Isolation flags use a training 95th percentile. Scores are uncalibrated.

[McCann & Johnston, UCI SECOM](https://doi.org/10.24432/C54305) · CC BY 4.0 · SHA-256 eea568baf3c2229096d7d294cf0b096b5502bd96d92c0b80a65b84714059be8e
