import numpy as np
import pandas as pd
import pytest

from fabsignal.comparison import reference, individuals, choose


def test_common_screen_and_adjacent_ranges():
    train = pd.DataFrame({"A":[1,3,np.nan,11],"B":[3]*4,
                          "C":[1,np.nan,np.nan,np.nan],"D":[2,np.nan,3,np.nan]})
    _,_,_,table = reference(train)
    assert list(table.index) == ["A"]
    assert table.loc["A","Sigma"] == pytest.approx(2/1.128)
    scores = individuals(table,pd.DataFrame({"A":[7.]}))
    assert scores.Individuals[0] == pytest.approx(1.128)
    with pytest.raises(ValueError,match="Unscorable"):
        individuals(table,pd.DataFrame({"A":[np.nan]}))


def test_inclusive_cutoff_and_ties():
    y = pd.Series([1]*6+[0]*2)
    s = pd.Series([9,8,7,6,4,2,4,1])
    t = choose(y,s)
    assert t == 4 and (s>=t).sum() == 6
    assert y[s>t].sum()/y.sum()<.82
    with pytest.raises(ValueError):
        choose(y*0,s)


def test_future_changes_do_not_fit_pipeline():
    from fabsignal.comparison import compare
    rng=np.random.default_rng(21)
    x=pd.DataFrame(rng.normal(size=(300,8)),columns=list("ABCDEFGH"))
    m=pd.DataFrame({"time":pd.date_range("2020-01-01",periods=300,freq="h"),
                    "record":np.arange(300),"fail":(np.arange(300)%6==0).astype(int)})
    x["I"]=0.
    first=compare(x,m)
    x.loc[299,:]=1000
    m.loc[240:,"fail"]=1-m.loc[240:,"fail"]
    second=compare(x,m)
    for key in ["validation","training_signals","validation_rows"]:
        pd.testing.assert_frame_equal(first[key],second[key])
    assert "I" not in second["training_signals"].index
    pd.testing.assert_frame_equal(first["predictions"].iloc[:-1].drop(columns="fail"),
                                   second["predictions"].iloc[:-1].drop(columns="fail"))


def test_reproducible_files(monkeypatch,tmp_path):
    from fabsignal import comparison
    x=pd.DataFrame(np.random.default_rng(85).normal(size=(200,6)))
    x.columns=[f"S{i:03}" for i in range(1,7)]
    m=pd.DataFrame({"record":range(1,201),"fail":np.tile([0,0,0,1],50),
                    "time":pd.date_range("2021-01-01",periods=200,freq="h")})
    monkeypatch.setattr(comparison,"load",lambda:(x,m))
    comparison.save(tmp_path/"a")
    comparison.save(tmp_path/"b")
    for path in (tmp_path/"a").iterdir():
        assert path.read_bytes()==(tmp_path/"b"/path.name).read_bytes()
    assert len(pd.read_csv(tmp_path/"a"/"predictions.csv"))==40
    assert len(pd.read_csv(tmp_path/"a"/"holdout.csv"))==3
