# Alarm and incident walkthrough

Open [Incidents](http://127.0.0.1:8517/?view=incidents) and select **Practice chamber**. The fictional chamber has a mean of 400°C and a standard deviation of 2°C. Its lower and upper control limits are 394°C and 406°C. Neither the chamber nor its temperature units are inferred from SECOM.

## Run the review yourself

1. On a fresh sequence, enter 407, then 401, then 408 with **Add reading** after each. The first high reading raises a warning. The middle reading is in range. The second high reading opens an upper incident. Compare the values against the dashed limits under **Inspect source readings**.
2. Enter your name, choose **Acknowledge**, and save. The incident stays critical. Record an observation with **Add note**. Acknowledgment identifies who saw the alert.
3. Select **Add 3 normal readings**. The incident now says **Recovered**. The investigation is still open.
4. Enter your name, choose **Close**, document what you checked and what remains unknown, then save. Verify the closed entry and history. The practice database persists between visits. A new episode can start after closure.
5. Try **Alternating** and **Play example**. Explain what the two opposite breaches tell you and what evidence you still need before diagnosing a controller fault.

![Isolated practice chamber with an upper excursion](reports/incident-example.png)

## Follow the code

| Step | Code | Reason |
|---|---|---|
| Receive | [Collector.poll](fabsignal/feed.py) | Sequences prevent double counting when the dashboard refreshes. New rows and alarm updates commit together. |
| Establish limits | [estimate](fabsignal/alarms.py) | The first 30 received records form a provisional reference. Require 20 observed values, 15 adjacent pairs and positive variation. Freeze mean ± 3 × average absolute moving range / 1.128. No future readings or failure labels enter these calculations. |
| Detect | [transition](fabsignal/alarms.py) | Compare one measurement with its own limits. Keep the previous two sides per signal. One breach is a warning. Another within three readings triggers immediately, including on two consecutive breaches. Exactly on a control limit counts as in range. |
| Classify | [transition](fabsignal/alarms.py) | Above then above means upper, below then below means lower. Opposite sides mean alternating. With three breaches, the newest two set the pattern. This describes the observation and cannot confirm sustained oscillation. |
| Track | [apply and advance](fabsignal/alarms.py) | One open incident per signal. Persist the cursor, channel state and transitions. Three consecutive in-limit readings clear a solitary warning or mark an open incident recovered. Missing values break the escalation window and recovery streak. Polling an empty source never advances either. |
| Review | [act](fabsignal/alarms.py) | Acknowledge or save a note while critical. Close only after recovery, acknowledgment and written findings. A new breach after recovery cancels acknowledgment and returns the same open case to warning. A second breach can escalate it again. Version checks reject obsolete submissions. |
| Inspect | [workspace](fabsignal/incidents.py) | Use the chart, reading IDs and journal to reconstruct an episode. Export the complete transition log as JSON. The Live feed summary updates automatically. The incident workspace is a snapshot so a refresh does not interrupt typing. Save edits before refreshing manually. |

## What the replay establishes

Run from the repository root.

```sh
.venv/bin/python -m pytest -q tests/test_alarms.py tests/test_feed.py
.venv/bin/python -m fabsignal.alarm_replay
```

The second command processes all 1,567 archived records in sequence using temporary databases and no human actions. It does not fast-forward the live feed. Of 590 signals, 424 met the reference criteria. At the end, 293 signals had an open incident. Of those, 228 were recovered, 41 were back in warning and 24 were critical. These are outstanding cases under a no-closure simulation. Repeated transitions can occur within one case.

**Operational limitation.** Numerous signals, a short baseline, irregular sampling, missing data and unverified tool mix can inflate alarm volume. These counts cannot establish a process false-positive rate. The historical pass/fail outcome is a separate measure. Qualify limits and group related alarms using tool and recipe data before operational use. The prototype does not change equipment settings or send external alerts.

The local ledger is shared across sessions and names are self-reported. It provides a review history without authentication or tamper protection. Practice data is in data/practice.sqlite. Live incident tables are in data/replay/monitor.sqlite. Both are ignored by Git.
