# FabSignal · Fault patterns and alert workload

Retained Phase 2. It flagged 172 of 314 final records, including 14 of 17 failures. Recall 82.35% (descriptive Wilson 95% interval 59.0%–93.8%).

158 passing records were flagged. The 30-minute queue contains 132 batches, 120 with only passing records. Every member still needs review. Batching never changes a classification.

## Previously reviewed final period

```
                    AP  Precision  Recall       TP        FP      FN        TN     FPR
Phase 2        0.12101    0.08140 0.82353 14.00000 158.00000 3.00000 139.00000 0.53199
Top 60 · α 100 0.14761    0.06757 0.88235 15.00000 207.00000 2.00000  90.00000 0.69697
Two-stage      0.12101    0.08140 0.82353 14.00000 158.00000 3.00000 139.00000 0.53199
```

AP is average precision. Thresholds came from four earlier windows. The second-stage boosted cutoff was 0.060351. These exploratory comparisons reuse the final period. Future performance remains unknown.

## Process monitoring across validation and test
627 records, 31 readings above 7.1692, 30 incidents. Same-pattern events group within 60 minutes with a four-hour maximum duration. Cluster names describe statistical patterns only.

```
      Peak  Top five     RMS  Beyond 3σ  Mean z  Reference count
P1 8.00000   7.48573 1.18943   10.00000 0.05260               14
P2 8.00000   7.96646 1.40799   15.03571 0.11300               28
P3 8.00000   8.00000 2.37752   47.00000 0.60469                4
```


```
             Records  Failures    Rate     Low    High                            Frequent
Pattern                                                                                   
Below limit      596        27 0.04530 0.03132 0.06511  S543 (194), S130 (184), S544 (123)
P2                16         1 0.06250 0.01112 0.28329        S141 (4), S276 (4), S005 (4)
P1                14         0 0.00000 0.00000 0.21531        S546 (4), S544 (4), S156 (4)
P3                 1         0 0.00000 0.00000 0.79345        S339 (1), S203 (1), S340 (1)
```

Low and High are descriptive Wilson 95% limits for failure rates. Frequent signals are the most common top-five absolute deviations. Groups can be small and serially dependent.

## Synthetic detection benchmark

```
         Chart Shift  Early  Eligible  Detected  Detection   Median
0  Individuals  Step     21       229       167    0.72926 20.00000
1  Individuals  Ramp     21       229        91    0.39738 36.00000
2         EWMA  Step     14       236       235    0.99576  9.00000
3         EWMA  Ramp     14       236       205    0.86864 36.00000
4        CUSUM  Step     13       237       237    1.00000  8.00000
5        CUSUM  Ramp     13       237       216    0.91139 35.00000
```

250 runs per scenario with 30 independent standard normal readings followed by 50 readings with a +1σ step or linear ramp to +1σ. Early signals exclude a run. Median counts post-change readings among detected runs only.

[UCI SECOM](https://doi.org/10.24432/C54305) · McCann and Johnston · CC BY 4.0
