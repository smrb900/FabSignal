# FabSignal · Engineering shift review

Selected Shrinkage at 0.27884835 with a pooled recall floor of 82%.

False alarms changed by -65 and misses by +1. False-positive rate moved from 75.08% to 53.20% of passing tests.

## Previously reviewed final period

```
                       AP  Precision  Recall  TP   FP  FN   TN     FPR
Original          0.08490    0.06303 0.88235  15  223   2   74 0.75084
Rolling selection 0.12101    0.08140 0.82353  14  158   3  139 0.53199
```

AP is average precision. The baseline used 940 training records and the new fit used 1,253. This comparison includes both training and policy changes. Only 17 failures were available. Revalidate on new lots before considering deployment.

## Development comparison

```
           Cutoff      AP  Precision  Recall  TP   FP  FN   TN
Model                                                         
Shrinkage 0.27885 0.04587    0.03823 0.86364  19  478   3  127
Forest    0.04591 0.05710    0.03405 0.86364  19  539   3   66
Blend     0.03768 0.05437    0.03369 0.86364  19  545   3   60
```

Four expanding time windows. The cutoff was chosen on pooled earlier predictions. Individual windows can fall below the target. These are tuning diagnostics.

```
                Start    N  Failures      AP  Precision  Recall  TP   FP  FN  TN
0 2008-09-01 06:52:00  157         2 0.01371    0.01408 1.00000   2  140   0  15
1 2008-09-11 08:06:00  157         9 0.17352    0.05926 0.88889   8  127   1  21
2 2008-09-20 06:08:00  156         2 0.02033    0.01709 1.00000   2  115   0  39
3 2008-09-26 03:12:00  157         9 0.05732    0.06796 0.77778   7   96   2  52
```

## Monitoring on final records
S001 flagged readings with default settings — 16 individuals, 10 EWMA, 6 CUSUM. PCA retained 81 components. T² exceeded its limit on 8 records and Q on 48. No process-shift ground truth is available. These counts do not measure classifier false alarms.

## Logistic attribution stability

```
      Top 10 folds  Folds available  Median rank
S001             4                4      5.00000
S545             3                4      4.50000
S060             3                4      6.00000
S461             2                4     10.50000
S144             2                4     14.00000
S279             2                4     21.50000
S123             2                4     22.00000
S563             2                4     22.50000
S128             2                4     29.00000
S130             2                4     79.00000
```

Ranks use mean absolute interventional linear SHAP on each forward block. Correlated signals may exchange rank. No causal conclusions follow.

[UCI SECOM](https://doi.org/10.24432/C54305) · McCann and Johnston · CC BY 4.0
