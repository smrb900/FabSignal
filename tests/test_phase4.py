import numpy as np
import pandas as pd
import pytest
from fabsignal.phase4 import (load, partitions, prune, frontier, select, experiment,
                              compare, contributions, calibration_table, virtual, ROOT)
from fabsignal.phase2 import pca_monitor
from fabsignal.brief import build


@pytest.fixture(scope="module")
def data():
    x,m=load()
    return x,m,experiment(x,m)


def test_correlated_and_anticorrelated():
    a=np.array([[1,1,-1,0],[2,2,-2,1],[3,3,-3,0]])
    kept,audit=prune(a,list("ABCD"))
    assert kept==[0,3]
    assert audit.Representative.tolist()==["A","A"]


def test_cost_and_tied_scores():
    y=pd.Series([1]*5+[0]*3+[1])
    s=pd.Series([.8]*5+[.3]*4)
    p=frontier(y,s)
    assert len(p)==2
    assert select(p,1,1).FP==0
    assert select(p,20,1).FN==0
    assert select(p,20,.5) is None


def test_record_level_benchmark(data):
    _,_,(rows,points,audit,*_)=data
    result,rule=compare(rows,points)
    previous=pd.read_csv(ROOT/"reports/phase3/records.csv",index_col=0)
    np.testing.assert_array_equal(previous["Phase 2 alert"],rows.Baseline)
    flags=rows.Margin.ge(rule.Threshold)
    assert (flags!=rows.Baseline).sum()==15
    assert not rows.fail[flags!=rows.Baseline].any()
    assert result.iloc[1].Recall>=.82
    assert result.iloc[1].FP==143
    assert rule.Load<=.80 and rule.Recall>=.82
    assert compare(rows,points,20,.6)[1] is None
    assert calibration_table(rows).loc["Calibrated","Brier"] < calibration_table(rows).loc["Raw","Brier"]
    assert build(rows,points,audit,virtual()[0]).startswith(b"%PDF")


def test_future_labels_and_measurements(data):
    x,m,(rows,p,a,c,k)=data
    other=m.copy()
    test=partitions(m.time)[2]
    other.loc[test,"fail"]=1-m.fail.iloc[test]
    changed=x.copy()
    changed.iloc[-1,:]=0
    after,points,audit,cuts,params=experiment(changed,other)
    pd.testing.assert_frame_equal(p,points)
    pd.testing.assert_frame_equal(a,audit)
    np.testing.assert_allclose(cuts,c)
    np.testing.assert_allclose(params,k)
    np.testing.assert_allclose(after.iloc[:-1][["Margin","Calibrated"]],rows.iloc[:-1][["Margin","Calibrated"]])


def test_additive_statistics(data):
    x,m,_=data
    frames,limits=contributions(x,m)
    values,bounds,_=pca_monitor(x,partitions(m.time)[0])
    for name,frame in frames.items():
        np.testing.assert_allclose(frame.sum(axis=1),values[name],rtol=1e-6,atol=1e-6)
        assert limits[name]==pytest.approx(bounds[name])


def test_virtual_controls():
    table,profile,_=virtual(0)
    assert table.Flags.nunique()==1
    assert virtual()[0].loc["Pressure offset","Peak residual"]=="Pressure"
