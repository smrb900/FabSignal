import math

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from fabsignal.doe import BLOCKED, LEVELS, schedules


def test_workshop():
    a,b=schedules()
    assert (a.changes,b.changes)==(4,13)
    assert (a.stabilization,b.stabilization)==(120,390)
    assert a.coverage==[2,3,2] and b.coverage==[5,5,5]
    assert not b.runs.Change.iloc[10]
    assert b.runs.Change.iloc[5]
    assert a.minutes is None and math.isnan(a.cost)


@pytest.mark.parametrize("seed",[0,42,87,3231])
def test_balance_and_cost(seed):
    a,b=schedules(30,10,100,seed)
    assert a.minutes==270 and a.cost==pytest.approx(450)
    assert b.cost-a.cost==pytest.approx((b.changes-a.changes)*50)
    pd.testing.assert_frame_equal(b.runs,schedules(30,10,100,seed)[1].runs)
    for plan in (a,b):
        assert plan.runs.Wafer.nunique()==15
        assert plan.runs["Temperature °C"].value_counts().eq(3).all()
        assert plan.runs.Change.iloc[0]==False
    for _,group in b.runs.groupby("Period"):
        assert sorted(group["Temperature °C"])==list(LEVELS)
    cols=["Wafer","Temperature °C","Replicate"]
    pd.testing.assert_frame_equal(a.runs[cols],b.runs[cols].sort_values("Wafer").reset_index(drop=True))


def test_no_cost_assumptions():
    assert math.isnan(schedules(rate=110)[0].cost)
    assert math.isnan(schedules(cycle=20)[1].cost)
    assert schedules(0,10,0)[1].cost==0
    for invalid in [-1,float("nan"),float("inf")]:
        with pytest.raises(ValueError):
            schedules(rate=invalid)


def test_planner_flow():
    ui=AppTest.from_file("../app.py",default_timeout=60)
    ui.query_params["view"]="doe"
    ui.run()
    assert not ui.exception
    assert len(ui.get("plotly_chart"))==2
    assert ui.radio[0].value is None
    ui.number_input[1].set_value(10.)
    ui.number_input[2].set_value(100.).run()
    assert not ui.exception
    assert ui.metric[2].value=="$450.00" and ui.metric[5].value=="$900.00"
    ui.radio[0].set_value(BLOCKED).run()
    assert len(ui.dataframe[0].value)==15
    ui.selectbox[0].set_value("Seeded shuffle").run()
    assert not ui.exception and ui.radio[0].value is None


@pytest.mark.parametrize("rate,ceil,expected,remaining",[
    (500,False,3850,1150),(500,True,4000,1000),
    (600,False,4620,380),(600,True,4800,200)])
def test_time_reserve_is_charged_once(rate,ceil,expected,remaining):
    from fabsignal.doe import booking
    seq,block=schedules(30,20,rate)
    quote=booking(seq,5000,10,ceil)
    assert quote.base_hours==7 and quote.reserve_hours==.7
    assert quote.booked_hours==(8 if ceil else 7.7)
    assert quote.booked_cost==expected and quote.balance==remaining
    assert booking(block,5000,10,ceil).balance<0


def test_budget_boundaries():
    from fabsignal.doe import booking
    assert booking(schedules(rate=100)[0]).booked_hours is None
    assert booking(schedules(cycle=20)[0],5000).balance is None
    assert booking(schedules(30,20,600)[0],4200,0,True).balance==0
    assert booking(schedules(30,20,600)[0],0,0,True).booked_hours==7
    assert booking(schedules(30,20,0)[0],0,10,True).balance==0
    with pytest.raises(ValueError):
        booking(schedules()[0],100,-1)


def test_workshop_rate_switch():
    ui=AppTest.from_file("../app.py",default_timeout=60)
    ui.query_params["view"]="doe"
    ui.run()
    ui.button[1].click().run()
    assert not ui.exception and "4,800.00" in ui.success[0].value
    assert "2,800.00 over" in ui.warning[0].value
    ui.checkbox[0].uncheck().run()
    assert "4,620.00" in ui.success[0].value
    ui.button[0].click().run()
    assert "4,000.00" in ui.success[0].value
