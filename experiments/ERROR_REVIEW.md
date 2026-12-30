# E01 · Personal error review

**Owner** Samir. Write your own analysis before requesting feedback. Use the run's predictions, training signal statistics and the original measurements. Do not change the frozen thresholds during this exercise.

## Select cases without cherry-picking

1. In chronological order, find the first actual failure missed by the advanced method. If none exists, take the first failure missed by another method. If all have perfect recall, record that and take the lowest-scoring caught failure instead.
2. Find the first passing record flagged by SPC. Prefer one the classifiers handled differently. If there is no SPC false positive, take the first false positive from either classifier. Record an absent category explicitly.
3. Choose a nearby correctly screened record for comparison. Match on outcome and approximate sensor coverage when possible. Explain why it is an imperfect control.

## Inspect each record

| Field | Case A | Case B | Comparison |
|---|---|---|---|
| Source ID and test time | | | |
| True outcome and three decisions | | | |
| Each score minus its own cutoff | | | |
| Number of observed eligible signals | | | |
| Largest-deviation signal and raw reading | | | |
| Training mean and moving-range sigma | | | |
| My hand-calculated absolute deviation in sigma units | | | |
| One plausible explanation and one competing explanation | | | |
| Evidence needed to distinguish them | | | |

Recompute one SPC value from the raw reading. Check the previous five readings for that signal in test-time order, including gaps. Which observation supports or weakens your expectation of an isolated spike? Consider how an unusually small training sigma or many simultaneous signals could affect the maximum.

## Lead decision

Would you investigate measurement quality first or change the screening strategy in a future experiment? Justify the decision with one case and a count from the full comparison. Identify one additional fab record you would request. An association in an anonymous channel does not identify an equipment fault.

Return your completed table and a short recommendation for review. Leave the original E01 results intact.

## Retrieve the six readings yourself

From the repository root, replace RECORD and SIGNAL with your chosen ID and column name when prompted. The last row is the selected record. The preceding rows are in chronological order, including missing values.

```sh
.venv/bin/python -c 'from fabsignal.core import load
x,m=load()
record=int(input("RECORD > "))
signal=input("SIGNAL > ").strip()
i=m.index[m.record.eq(record)][0]
print(m.join(x[[signal]]).iloc[max(i-5,0):i+1].to_string(index=False))'
```
