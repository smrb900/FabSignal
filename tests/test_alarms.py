import pandas as pd
import pytest

from fabsignal import alarms as a
from fabsignal.feed import Simulator,Collector


@pytest.mark.parametrize("pattern",list(a.PATTERNS))
def test_lifecycle(tmp_path,pattern):
    path=tmp_path/"demo.db"
    series=a.PATTERNS[pattern]
    a.practice(path,series[:1])
    assert a.snapshot(path)[3]["Temperature"]["phase"]=="Warning"
    a.practice(path,series[1:])
    row=a.snapshot(path)[4].iloc[0]
    assert row.phase=="Critical" and row.pattern==pattern and row.opened==3
    a.act(path,1,1,"Acknowledge","Demo")
    with pytest.raises(ValueError,match="recovery"):
        a.act(path,1,2,"Close","Demo","premature")
    a.practice(path,[394,406])
    assert a.snapshot(path)[4].iloc[0].phase=="Critical"
    a.practice(path,[400])
    assert a.snapshot(path)[4].iloc[0].phase=="Recovered"
    with pytest.raises(ValueError,match="changed"):
        a.act(path,1,2,"Close","Demo","stale")
    with pytest.raises(ValueError,match="Document"):
        a.act(path,1,3,"Close","Demo"," ")
    a.act(path,1,3,"Add note","Demo","Inspected readings")
    a.act(path,1,4,"Close","Demo","Practice complete")
    _,_,_,state,cases,history=a.snapshot(path)
    assert history.action.tolist()==["Close","Add note","Recovered","Acknowledge","Critical","Warning"]
    assert state["Temperature"]["phase"]=="Normal" and cases.phase.tolist()==["Closed"]
    with pytest.raises(ValueError):
        a.act(path,1,5,"Add note","Demo","late")
    a.practice(path,[410,410])
    assert a.snapshot(path)[4].phase.tolist()==["Critical","Closed"]


def test_recurrence_before_closure(tmp_path):
    path=tmp_path/"demo.db"
    a.practice(path,[407,407,408,400,400,400])
    with pytest.raises(ValueError,match="acknowledgment"):
        a.act(path,1,2,"Close","Demo","no ack")
    a.act(path,1,2,"Acknowledge","Demo")
    a.practice(path,[392])
    row=a.snapshot(path)[4].iloc[0]
    assert row.phase=="Warning" and row.acknowledged is None
    a.practice(path,[401,390])
    cases=a.snapshot(path)[4]
    assert len(cases)==1 and cases.iloc[0].pattern=="Lower"
    assert cases.iloc[0].phase=="Critical"


def test_gap_and_warning_expiry(tmp_path):
    path=tmp_path/"demo.db"
    a.practice(path,[407,400,400,408,None,409])
    assert a.snapshot(path)[4].empty
    a.practice(path,[400,400,400])
    assert a.snapshot(path)[3]["Temperature"]["phase"]=="Normal"
    a.practice(path,[410,410,399,400,None,400])
    assert a.snapshot(path)[4].iloc[0].phase=="Critical"


def test_live_transaction_and_restart(tmp_path):
    x=pd.DataFrame({"A":[0,1]*15+[7,0,8,9,1,0,1],
                    "B":[0,1]*15+[0,9,1,0,1,0,1],"C":1.})
    m=pd.DataFrame({"time":pd.date_range("2008-01-01",periods=len(x),freq="min"),
                    "record":range(len(x)),"fail":0})
    src=Simulator(tmp_path/"source.db",x,m)
    local=tmp_path/"collector.db"
    reader=Collector(src.path,local)
    src.publish(29,now=10)
    assert reader.poll(now=20)==29
    assert a.snapshot(local)[1]==0
    src.publish(4,now=50)
    reader.poll(now=60)
    _,cursor,limits,state,cases,history=a.snapshot(local)
    assert cursor==33 and set(limits)=={"A","B"} and len(cases)==1
    assert state["A"]["phase"]=="Critical" and state["B"]["phase"]=="Warning"
    assert cases.iloc[0].picked==60
    assert a.readings(local,"A",31,33).value.tolist()==[7.,0.,8.]
    reader=Collector(src.path,local)
    assert reader.poll(now=90)==0 and len(a.snapshot(local)[5])==len(history)
    src.publish(4,now=100)
    reader.poll(now=120)
    assert a.snapshot(local)[4].phase.tolist()==["Recovered"]
    assert a.snapshot(local)[2]==limits


def test_practice_form(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    from fabsignal import incidents as ui
    monkeypatch.setattr(ui,"ROOT",tmp_path)
    (tmp_path/"data").mkdir()
    app=AppTest.from_file("../app.py",default_timeout=90)
    app.query_params["view"]="incidents"
    # Live service is replaced with a temporary simulator while switching sources.
    from types import SimpleNamespace
    x=pd.DataFrame({"A":[1,2,3]})
    m=pd.DataFrame({"record":[1,2,3],"time":pd.date_range("2008-01-01",periods=3),"fail":0})
    src=Simulator(tmp_path/"test.db",x,m)
    reader=Collector(src.path,tmp_path/"monitor.db")
    reader.poll()
    monkeypatch.setattr(ui,"service",lambda:SimpleNamespace(reader=reader,total=3))
    app.run()
    app.radio[0].set_value("Practice chamber").run()
    def click(label):
        next(b for b in app.button if b.label==label).click().run()
        assert not app.exception
    click("Play example")
    app.text_input[0].set_value("Demo")
    click("Save review")
    click("Add 3 normal readings")
    app.text_input[0].set_value("Demo")
    app.text_area[0].set_value("Simulated inspection complete")
    next(s for s in app.radio if s.label=="Action").set_value("Close")
    click("Save review")
    assert a.snapshot(tmp_path/"data"/"practice.sqlite")[4].phase.tolist()==["Closed"]
    click("Play example")
    assert "Acknowledge" in next(s for s in app.radio if s.label=="Action").options
    app.text_input[0].set_value("Another reviewer")
    click("Save review")
    assert a.snapshot(tmp_path/"data"/"practice.sqlite")[4].iloc[0].acknowledged=="Another reviewer"
