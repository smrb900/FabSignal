import numpy as np
import pandas as pd
import pytest
from scipy.stats import f_oneway, t
from streamlit.testing.v1 import AppTest

from fabsignal import measurements as lab
from fabsignal.doe import schedules
from fabsignal.doe_analysis import TEMP, analyze
from fabsignal.doe_view import response_plot

FIELD = lab.FIELDS[1]
VALUES = [15., 12., 13., 16., 11., 14., 15., 13., 16., 19., 20., 18., 16., 17., 19.]


def example(blocked=False):
    data = schedules(seed=11)[int(blocked)].runs.copy()
    data[FIELD] = VALUES
    return data


def test_one_way():
    data = example()
    result = analyze(data, FIELD)
    groups = np.array(VALUES).reshape(5, 3)
    ref = f_oneway(*groups)
    assert result.anova.df.tolist() == [4, 10, 14]
    assert result.anova.F[0] == pytest.approx(ref.statistic)
    assert result.anova.p[0] == pytest.approx(ref.pvalue)
    np.testing.assert_allclose(result.summary.SD, groups.std(axis=1, ddof=1))
    width = t.ppf(.975, 10) * np.sqrt(groups.var(axis=1, ddof=1).mean()/3)
    np.testing.assert_allclose(result.summary["95% lower"], groups.mean(axis=1)-width)
    np.testing.assert_allclose(result.summary["95% upper"], groups.mean(axis=1)+width)


def test_blocked_matches_nested_regression():
    data = example(True)
    y = np.array(VALUES)
    def sse(columns):
        x = pd.get_dummies(data[columns].astype(str), drop_first=True, dtype=float)
        x["constant"] = 1.
        return np.linalg.lstsq(x, y, rcond=None)[1][0]
    full = sse([TEMP, "Period"])
    result = analyze(data, FIELD)
    assert result.anova.df.tolist() == [4, 2, 8, 14]
    assert result.anova.F[0] == pytest.approx(((sse(["Period"])-full)/4)/(full/8))
    assert result.anova.F[1] == pytest.approx(((sse([TEMP])-full)/2)/(full/8))
    assert result.anova.SS[:3].sum() == pytest.approx(result.anova.SS[3])
    np.testing.assert_allclose(result.summary["95% upper"] - result.summary.Mean,
                               t.ppf(.975, 8)*np.sqrt(full/24))
    data[FIELD] += 100 * data.Period
    assert analyze(data, FIELD).anova.F[0] == pytest.approx(result.anova.F[0])


def test_incomplete_and_no_variation():
    data = example()
    data.loc[:4, FIELD] = np.nan
    result = analyze(data, FIELD)
    assert result.anova is None and result.summary.n.tolist() == [0, 1, 3, 3, 3]
    assert result.summary.SD.iloc[:2].isna().all()
    assert result.summary.Range.iloc[:2].isna().all()
    assert response_plot(data, FIELD, result.summary).data[-1].error_y.array is None
    data[FIELD] = 2.
    assert analyze(data, FIELD).anova is None
    blocked = example(True)
    blocked[FIELD] = blocked[TEMP] + blocked.Period
    assert analyze(blocked, FIELD).anova is None
    blocked.loc[0, "Period"] = 2
    with pytest.raises(ValueError, match="block"):
        analyze(blocked, FIELD)


def test_dashboard_saved_revisions_and_study_switch(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "DB", tmp_path / "test.sqlite")
    empty = lab.create_study("Empty", schedules()[0])
    full = lab.create_study("Blocked", schedules()[1])
    values = dict.fromkeys(lab.FIELDS)
    for i, v in enumerate(VALUES, 1):
        lab.save(full, f"W{i:02}", 0, {**values, FIELD:v}, "")
    lab.save(full, "W01", 1, {**values, FIELD:21.}, "")
    ui = AppTest.from_file("../app.py", default_timeout=60)
    ui.query_params["view"] = "doe"
    ui.run()
    assert not ui.exception
    assert ui.dataframe[-2].value.n.sum() == 15
    assert ui.dataframe[-2].value.Mean.iloc[0] == pytest.approx((21+12+13)/3)
    assert ui.dataframe[-1].value.df.tolist() == [4, 2, 8, 14]
    ui.selectbox(key="analysis_study").set_value(empty).run()
    assert not ui.exception and ui.selectbox(key="active_study").value == empty
    assert len(ui.get("plotly_chart")) == 2
    ui.selectbox(key="active_study").set_value(full).run()
    assert not ui.exception and ui.selectbox(key="analysis_study").value == full
