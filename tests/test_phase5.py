import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits
from fabsignal.phase5 import (OUT, POLICIES, freeze, predict, reproduce,
                              split, cutoff, summarize)
from fabsignal.prospective import score, assess, restore
from fabsignal.core import load, partitions, ROOT


def test_reproduce_and_frozen_scores():
    x,m=load()
    with threadpool_limits(limits=1):
        actual,_=reproduce(x,m)
    old=pd.read_csv(ROOT/"reports/phase4/records.csv")
    np.testing.assert_array_equal(actual.Reference>=0,old["Dual alert"])
    np.testing.assert_allclose(actual.Reference,old.Margin,atol=1e-8)
    test=partitions(m.time)[2]
    saved,_=restore()
    np.testing.assert_allclose(predict(saved,x.iloc[test]),actual[list(POLICIES)],atol=1e-8)


def test_walk_forward_ties_and_gap():
    t=pd.Series(pd.to_datetime(["2020-01-01","2020-01-02","2020-01-02","2020-01-03"]))
    assert split(t,[.5])==[1,4]
    assert cutoff(t,3,24)==1


def test_replay_integrity():
    rows=pd.read_csv(OUT/"predictions.csv",parse_dates=["time","TrainEnd"])
    for hours,block in rows.groupby("Gap"):
        assert block.record.is_unique
        assert len(block)==784
        assert ((block.time-block.TrainEnd)>pd.Timedelta(hours=hours)).all()
    computed,windows=summarize(rows)
    pd.testing.assert_frame_equal(computed,pd.read_csv(OUT/"summary.csv"))
    assert len(windows)==30
    assert not ((computed.Recall>=.82)&(computed.FPdelta<0)).any()


def test_outer_fold_labels_excluded():
    x,m=load()
    rows=pd.read_csv(OUT/"predictions.csv").query("Gap==24 and Window==1")
    end=rows.TrainN.iloc[0]
    m.loc[end:,"fail"]=1-m.loc[end:,"fail"]
    with threadpool_limits(limits=1):
        model=freeze(x.iloc[:end],m.iloc[:end],24)
    test=x.loc[m.record.isin(rows.record)]
    np.testing.assert_allclose(predict(model,test),rows[list(POLICIES)],atol=1e-8)


def cohort(tmp_path):
    x,_=load()
    sample=x.iloc[:6].copy()
    sample.iloc[:,0]+=np.arange(1,7)*.017
    sample.insert(0,"time",pd.date_range("2009-01-01",periods=6,freq="h"))
    sample.insert(0,"lot",["A","B","C"]*2)
    sample.insert(0,"record",list("abcdef"))
    path=tmp_path/"observations.csv"
    sample.to_csv(path,index=False)
    outcome=tmp_path/"labels.csv"
    pd.DataFrame({"record":list("fedcba"),"fail":[0,1,0,0,0,1]}).to_csv(outcome,index=False)
    return path,outcome,sample


def test_blinded_lifecycle(tmp_path):
    path,outcome,_=cohort(tmp_path)
    folder=tmp_path/"run"
    score(path,folder)
    assert "fail" not in pd.read_csv(folder/"scores.csv").columns
    with pytest.raises(FileExistsError):
        score(path,folder)
    assert (assess(outcome,folder).Failures==2).all()
    with pytest.raises(FileExistsError):
        assess(outcome,folder)
    with (folder/"scores.csv").open("a") as f:
        f.write(" ")
    with pytest.raises(ValueError,match="changed"):
        assess(outcome,folder)


def test_reject_leakage_and_duplicates(tmp_path):
    path,outcome,batch=cohort(tmp_path)
    folder=tmp_path/"run"
    batch.assign(fail=0).to_csv(path,index=False)
    with pytest.raises(ValueError,match="template"):
        score(path,folder)
    batch.assign(time="2008-01-01 00:00:00").to_csv(path,index=False)
    with pytest.raises(ValueError,match="postdate"):
        score(path,folder)
    batch.iloc[0,3:]=load()[0].iloc[0].values
    batch.to_csv(path,index=False)
    with pytest.raises(ValueError,match="Repeated"):
        score(path,folder)
