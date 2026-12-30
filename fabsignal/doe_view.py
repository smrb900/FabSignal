"""Results workspace for the deposition planner."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import measurements as lab
from .doe import BLOCKED, LEVELS
from .doe_analysis import TEMP, analyze


def response_plot(data, field, stats):
    fig = go.Figure()
    for rep, color, symbol in zip((1, 2, 3), ("#1461a0", "#ba5c13", "#794996"),
                                  ("circle", "square", "triangle-up")):
        subset = data[data.Replicate == rep].dropna(subset=[field])
        if subset.empty:
            continue
        fig.add_scatter(x=subset[TEMP] + (rep - 2) * 1.2, y=subset[field],
                        name=f"Replicate {rep}", mode="markers",
                        marker=dict(color=color, size=9, symbol=symbol),
                        customdata=subset[["Wafer", "Run", "Period", TEMP]],
                        hovertemplate=("%{customdata[0]} · Run %{customdata[1]} · Period %{customdata[2]}"
                                       "<br>%{customdata[3]} °C · %{y:.6g}<extra></extra>"))
    ci = "95% upper" in stats
    fig.add_scatter(x=stats.index, y=stats.Mean, name="Mean ± 95% CI" if ci else "Mean",
                    mode="lines+markers", line=dict(color="#007971", width=2),
                    marker=dict(size=10, symbol="diamond"),
                    error_y=dict(type="data", array=stats["95% upper"] - stats.Mean,
                                 thickness=1.6, width=6) if ci else None,
                    hovertemplate="%{x} °C · Mean %{y:.6g}<extra></extra>")
    fig.update_xaxes(title="Planned setpoint (°C)", tickvals=list(LEVELS),
                     range=[min(LEVELS)-5, max(LEVELS)+5])
    fig.update_yaxes(title=field)
    return fig


def sync_study(source, target):
    st.session_state[target] = st.session_state[source]


def render(chart):
    st.subheader("Temperature response")
    studies = lab.studies()
    if not studies:
        st.info("Create a study in Schedules, then save readings in Wafer results.")
        return
    left, right = st.columns(2)
    study = left.selectbox("Study to analyze", list(studies), format_func=studies.get,
                           key="analysis_study", on_change=sync_study,
                           args=("analysis_study", "active_study"))
    data = pd.DataFrame(lab.results(study))
    fields = sorted(lab.FIELDS, key=lambda k: -data[k].count())
    field = right.selectbox("Response", fields, key=f"response-{study}",
                            format_func=lambda k: f"{k} · {data[k].count()}/{len(data)}")
    design = data.Design.iloc[0]
    blocked = design == BLOCKED
    st.caption(f"{design} · Latest saved revision per wafer · Grouped by planned setpoint")
    if not data[field].count():
        st.info("No readings for this response. Select another response or enter measurements in Wafer results.")
        return
    try:
        result = analyze(data, field)
    except ValueError as exc:
        st.error(str(exc))
        return
    stats = result.summary
    chart(response_plot(data, field, stats), 365)
    st.caption("Replicate markers are offset horizontally for visibility. The line joins observed means. "
               "Hover for wafer ID, run and period.")
    st.markdown("#### Replicate variability")
    st.dataframe(stats.rename_axis("Setpoint °C").reset_index(), hide_index=True, width="stretch")
    st.caption("SD is the sample standard deviation within each setpoint. SD and range need at least two wafers. "
               "All response statistics use the selected measurement units.")
    st.markdown("#### ANOVA · " + ("Setpoint and period" if blocked else "Setpoint"))
    if blocked:
        st.caption("Period is a fixed block. The model assumes additive effects. With one wafer per cell, "
                   "period × setpoint interaction cannot be separated from error.")
    else:
        st.warning("Setpoint increases with run order. Chamber drift could explain a difference between means.")
    if result.message:
        st.info(result.message)
        missing = data.loc[data[field].isna(), "Wafer"]
        if len(missing):
            st.caption("Missing wafers · " + ", ".join(missing))
    else:
        table = result.anova
        p = table.iloc[0]["p"]
        evidence = ("Evidence of a difference among setpoint means" if p < .05
                    else "Insufficient evidence of a difference among setpoint means")
        st.write(f"**{evidence}** · p = {p:.4g} · α = 0.05")
        st.dataframe(table.map(lambda v: "" if pd.isna(v) else
                     f"{v:.6g}" if isinstance(v, float) else v), hide_index=True, width="stretch")
        st.caption("Pointwise 95% confidence intervals use pooled residual variance and Student’s t. "
                   "They estimate means, not individual wafer limits. The F-test assumes independent, "
                   "approximately normal errors with common variance. It cannot identify a specific pair "
                   "or establish causality. Screening multiple responses is exploratory.")
