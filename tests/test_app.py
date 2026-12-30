from streamlit.testing.v1 import AppTest


def test_dashboard():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    assert not app.exception
    for page in ["Control chart", "Failure screening", "Signals"]:
        app.segmented_control[0].set_value(page).run()
        assert not app.exception
        assert app.get("plotly_chart")


def test_monitoring_and_review():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.segmented_control[0].set_value("Control chart").run()
    for name in ["EWMA", "CUSUM", "PCA"]:
        app.radio[0].set_value(name).run()
        assert not app.exception
        assert app.get("plotly_chart")
    app.segmented_control[0].set_value("Alert review").run()
    assert not app.exception
    assert app.selectbox[0].label == "Explain record"


def test_investigations():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.segmented_control[0].set_value("Investigate").run()
    assert not app.exception
    for view in ["Screening queue","Yield loss","Drift simulation"]:
        app.radio[0].set_value(view).run()
        assert not app.exception
        assert app.get("plotly_chart")


def test_decision_views():
    app=AppTest.from_file("../app.py",default_timeout=120).run()
    app.segmented_control[0].set_value("Decisions").run()
    assert not app.exception
    app.slider[0].set_value(60).run()
    assert "No cutoff" in app.warning[0].value
    for view in ["Calibration","Contributions","Virtual cell"]:
        app.radio[0].set_value(view).run()
        assert not app.exception
        assert app.get("plotly_chart")


def test_validation():
    app=AppTest.from_file("../app.py",default_timeout=120).run()
    app.segmented_control[0].set_value("Validation").run()
    assert not app.exception
    assert len(app.get("plotly_chart"))==2
    app.radio[0].set_value("24 hours").run()
    assert not app.exception
    assert app.metric[-2].value=="64.86%"
