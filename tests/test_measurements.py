from io import BytesIO

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from fabsignal import measurements as lab
from fabsignal.doe import schedules, BLOCKED


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "DB", tmp_path / "doe.sqlite")


def test_frozen_order_and_revisions():
    plan = schedules(seed=85)[1]
    study = lab.create_study("Trial", plan)
    other = lab.create_study("Second", schedules()[0])
    with pytest.raises(ValueError):
        lab.create_study(" trial ", plan)
    wafer = plan.runs.Wafer.iloc[0]
    values = dict.fromkeys(lab.FIELDS)
    values[lab.STRESS] = -20.
    lab.save(study, wafer, 0, values, "first")
    values[lab.TEMPERATURE] = 0.
    lab.save(study, wafer, 1, values, "=test")
    with pytest.raises(ValueError, match="Another session"):
        lab.save(study, wafer, 1, values, "stale")
    with pytest.raises(ValueError, match="belong"):
        lab.save(study, "W99", 0, values, "")
    rows = lab.results(study)
    assert [r["Wafer"] for r in rows] == plan.runs.Wafer.tolist()
    assert rows[0]["Seed"] == 85 and rows[0]["Revision"] == 2
    assert all(r["Status"] == "Pending" for r in lab.results(other))
    assert lab.results(study, True)[1]["Notes"] == "first"
    csv = pd.read_csv(BytesIO(lab.export("Trial", rows)))
    assert len(csv) == 15 and csv.iloc[0]["Notes"] == "'=test"
    assert csv.iloc[0][lab.TEMPERATURE] == 0 and csv[lab.TEMPERATURE].count() == 1


@pytest.mark.parametrize("field,value", [(lab.TEMPERATURE, -274), (lab.STRESS, float("inf")),
                                          (lab.POSITIVE[0], 0.), (lab.STRESS, None)])
def test_invalid(field, value):
    study = lab.create_study("Trial", schedules()[0])
    with pytest.raises(ValueError):
        lab.save(study, "W01", 0, {**dict.fromkeys(lab.FIELDS), field: value}, "")
    assert lab.results(study)[0]["Revision"] == 0


def dashboard():
    ui = AppTest.from_file("../app.py", default_timeout=60)
    ui.query_params["view"] = "doe"
    return ui.run()


def test_entry_reopen():
    ui = dashboard()
    ui.radio[0].set_value(BLOCKED).run()
    ui.text_input[0].set_value("Pilot")
    ui.button[-1].click().run()
    assert not ui.exception and not ui.error
    ui.number_input[-1].set_value(-1.5)
    ui.text_area[0].set_value("check")
    ui.button[-1].click().run()
    assert not ui.exception and not ui.error
    reopened = dashboard()
    assert reopened.number_input[-1].value == -1.5
    assert reopened.text_area[0].value == "check"
    reopened.selectbox(key="wafer-1").set_value("W01").run()
    assert reopened.number_input[-1].value is None
