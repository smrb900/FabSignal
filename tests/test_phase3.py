import numpy as np
import pandas as pd
from fabsignal.phase3 import (batches, benchmark, consolidate, interval,
                              load, partitions, patterns, simulate, ROOT)


def test_pattern_and_incident_boundaries():
    t = pd.Timestamp("2026-01-01")+pd.to_timedelta([0,10,60,120,180,240,301],unit="m")
    frame = pd.DataFrame(dict(time=t, Pattern=list("ABAAAAA"), fail=0, Strength=2, record=range(7)))
    detail, groups = consolidate(frame)
    assert groups.Readings.tolist() == [4,1,1,1]
    assert detail.record.tolist() == list(range(7))
    assert consolidate(frame.iloc[:5])[0].Incident.tolist() == detail.Incident.tolist()[:5]


def test_batch_boundary_and_retention():
    t = pd.Timestamp("2026-01-01")+pd.to_timedelta([0,0,29,30,31],unit="m")
    frame = pd.DataFrame({"time":t, "A alert":[True,True,True,True,False],
                          "record":range(5),"fail":[0,1,0,1,1]})
    rows, queue = batches(frame,"A",30)
    assert queue.Alerts.tolist() == [3,1]
    assert queue.Failures.sum() == 2
    assert rows.record.tolist() == [0,1,2,3]


def test_patterns_no_lookahead():
    x,m = load()
    events, centers, limit = patterns(x,m)
    x.iloc[-20:] *= 100
    m.fail = 1-m.fail
    other, changed, bound = patterns(x,m)
    assert bound == limit
    pd.testing.assert_frame_equal(centers,changed)
    pd.testing.assert_series_equal(events.Pattern.iloc[:-20],other.Pattern.iloc[:-20])


def test_simulation_repeatability():
    a=simulate(2.,runs=10)
    pd.testing.assert_frame_equal(a,simulate(2.,runs=10))
    assert (a.Early+a.Eligible==10).all()
    assert (a.Eligible>=a.Detected).all()
    lo,hi=interval(14,17)
    assert lo < .82 < hi


def test_policy_ignores_final_labels():
    x,m = load()
    test = partitions(m.time)[2]
    m.loc[test,"fail"] = 1-m.loc[test,"fail"]
    dev, results, records, policy, _, _ = benchmark(x,m)
    folder=ROOT/"reports"/"phase3"
    pd.testing.assert_frame_equal(dev,pd.read_csv(folder/"development.csv",index_col=0))
    assert policy=="Phase 2"
    expected=pd.read_csv(folder/"records.csv", index_col=0)
    np.testing.assert_array_equal(records.filter(like=" alert"),expected.filter(like=" alert"))
    assert results.loc[policy,"TP"] == 158
    assert expected.loc[expected.fail.eq(1),policy+" alert"].mean() >= .82
