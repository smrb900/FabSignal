import numpy as np
import pandas as pd
import pytest
from fabsignal.phase2 import trace, choose, pca_monitor, screen, ROOT, load, partitions

ref = pd.Series([-.564, .564])


def test_ewma_pause_and_startup():
    t = trace(ref, pd.Series([2., np.nan, 2.]), "EWMA", .5)
    assert t.Statistic.iloc[0] == 1
    assert t.Statistic.iloc[2] == 1.5
    assert t.UCL.iloc[2] == pytest.approx(3*np.sqrt(.3125))
    assert not t.Alarm.iloc[1]


def test_cusum_reset_and_direction():
    t = trace(ref, pd.Series([2., 2., np.nan, -2., -2.]), "CUSUM", h=2)
    assert t.Alarm.tolist() == [False, True, False, False, True]
    assert t.Statistic.iloc[1] == 3
    assert t["Lower sum"].iloc[-1] == -3


@pytest.mark.parametrize("method", ["EWMA","CUSUM"])
def test_sustained_shift(method):
    readings = pd.Series([0.]*30+[1.5]*15)
    t = trace(ref, readings, method)
    assert not t.Alarm.iloc[:30].any()
    assert t.Alarm.iloc[30:].any()
    assert not trace(ref, readings, "Individuals").Alarm.any()


def test_constraint_with_ties():
    choice = choose(pd.Series([1,1,0,0]),pd.DataFrame({"a":[.8,.5,.5,.3],"b":[.7,.6,.3,.2]}))
    assert choice.index[0] == "b"
    assert choice.loc["a","FP"] == 1
    assert choice.loc["b","Cutoff"] == .6


def test_pca_future_independence():
    x = pd.DataFrame(np.random.default_rng(0).normal(size=(40, 6)))
    first = pca_monitor(x, slice(0,30))
    x.iloc[30:] *= 100
    second = pca_monitor(x, slice(0,30))
    pd.testing.assert_series_equal(first[1], second[1])


def test_final_labels_excluded():
    x, m = load()
    test = partitions(m.time)[2]
    m.loc[test, "fail"] = 1-m.loc[test, "fail"]
    comparison, folds, held, *_ = screen(x, m)
    original = pd.read_csv(ROOT/"reports/candidates.csv", index_col=0)
    pd.testing.assert_frame_equal(comparison, original)
    assert folds.N.sum() == 627
    assert held["FP"] == 14 and held["TP"] == 158
