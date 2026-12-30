"""Local, read-only engineering review."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.metrics import precision_recall_curve

from fabsignal.planner import planner
from fabsignal.live import live
from fabsignal.incidents import workspace
from fabsignal.validation import render_validation
from fabsignal.decisions import show
from fabsignal.review import render
from fabsignal.phase2 import TARGET, evaluation, pca_monitor, screen, summary, trace
from fabsignal.core import analyze, load, partitions, profile, report

st.set_page_config(page_title="FabSignal · Process review", layout="wide")
teal, navy, red, gold = "#007d76", "#17384e", "#cb463d", "#ab6200"
header = """<style>
.block-container{max-width:1360px;padding-top:3.7rem}
[data-testid=stMetric]{background:white;border:1px solid #dbe5eb;border-radius:12px;padding:15px 20px}
[data-testid=stMetricValue]{font-weight:620;letter-spacing:-1px}
[data-testid=stPlotlyChart]{background:white;border-radius:12px;overflow:hidden}
</style>
<div style="background:#102d40;color:white;padding:22px 26px;border-radius:14px">
<div style="color:#69ded0;font:600 12px monospace;letter-spacing:2px">▥ &nbsp; FABSIGNAL &nbsp; / &nbsp; SECOM</div>
<div style="font-size:31px;font-weight:650;letter-spacing:-1px">Process intelligence</div>
<div style="color:#bdd1dc;font-size:14px">Historical test review &nbsp; · &nbsp; July – October 2008 &nbsp; · &nbsp; UCI semiconductor data</div></div>"""


@st.cache_data(show_spinner="Fitting reference models…")
def snapshot():
    x, meta = load()
    return x, meta, profile(x), *analyze(x, meta)


def chart(fig, height=350):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=20,r=25,t=24,b=24),
                      legend=dict(orientation="h", y=1.03, yanchor="bottom"),
                      font=dict(color=navy), hovermode="closest")
    fig.update_yaxes(gridcolor="#e6edf2")
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})


def cards(items):
    for col, (title, value) in zip(st.columns(len(items)), items):
        col.metric(title, value)


banner = st.empty()
page = st.segmented_control("Workspace", ["Overview", "DOE planner", "Live feed", "Incidents", "Validation", "Decisions", "Investigate", "Control chart", "Alert review", "Failure screening", "Signals"],
                            default={"doe":"DOE planner","live":"Live feed","incidents":"Incidents"}.get(st.query_params.get("view"),"Overview"), selection_mode="single", label_visibility="collapsed")
if page == "DOE planner":
    banner.html(header.replace("SECOM","PVD").replace("Process intelligence","Experimental design")
                .replace("Historical test review &nbsp; · &nbsp; July – October 2008 &nbsp; · &nbsp; UCI semiconductor data",
                         "Hypothetical copper deposition study &nbsp; · &nbsp; Run sheets and wafer results"))
    planner(chart)
    st.stop()
banner.html(header)
if page in ("Live feed","Incidents"):
    if page == "Live feed":
        live(chart,cards)
    else:
        workspace(chart,cards)
    st.caption("Source · [McCann & Johnston, UCI SECOM](https://doi.org/10.24432/C54305) · CC BY 4.0")
    st.stop()

x, m, stats, results, scores, weights = snapshot()
train, valid, test = partitions(m.time)
cards([("Tested records", f"{len(m):,}"), ("Observed yield", f"{1-m.fail.mean():.2%}"),
       ("Failures", int(m.fail.sum())), ("Missing readings", f"{x.isna().mean().mean():.2%}")])


@st.cache_data(show_spinner="Computing the reference subspace…")
def monitor():
    return pca_monitor(x, train)


@st.cache_data(show_spinner="Fitting four chronological windows and the final model…")
def screening():
    return screen(x, m)


if page in (None, "Overview"):
    left, right = st.columns([2, 1])
    daily = m.groupby(m.time.dt.normalize()).fail.agg(["sum", "size"])
    with left:
        st.subheader("Daily test outcomes")
        fig = go.Figure()
        for label, values, color in [("Pass", daily["size"]-daily["sum"], teal),
                                     ("Fail", daily["sum"], red)]:
            fig.add_bar(x=daily.index, y=values, name=label, marker_color=color)
        fig.update_layout(barmode="stack", yaxis_title="Records")
        chart(fig)
        st.caption("Dates without records are gaps in coverage. Counts reflect test volume.")
    with right:
        st.subheader("Failure rate by period")
        fig = go.Figure()
        for label, sl, color in zip(["Train","Validation","Test"], [train, valid, test], [navy,teal,gold]):
            rate = m.fail.iloc[sl].mean()
            fig.add_bar(x=[label], y=[rate], marker_color=color, text=[f"{rate:.2%}"],
                        textposition="outside", showlegend=False)
        fig.update_yaxes(tickformat=".0%", range=[0,.105])
        chart(fig)
        st.caption("Changing failure rates make historical thresholds harder to transfer.")
    st.info("Only 17 failures appear in the final 314 records. A single additional miss changes recall by 5.9 percentage points.")
elif page == "Validation":
    render_validation(chart, cards)
elif page == "Decisions":
    show(x, m, chart, cards)
elif page == "Investigate":
    render(x, m, chart, cards)
elif page == "Control chart":
    kind = st.radio("Chart", ["Individuals", "EWMA", "CUSUM", "PCA"], horizontal=True)
    st.subheader(f"{kind} chart")
    window, channel, settings = st.columns([1,1,2])
    period = window.selectbox("Monitoring window", ["Validation + test", "Validation", "Test"])
    sl = {"Validation + test": slice(valid.start, None), "Validation": valid, "Test": test}[period]
    if kind == "PCA":
        values, bounds, components = monitor()
        stat = settings.radio("Multivariate statistic", ["T²", "Q"], horizontal=True)
        observed = values[stat].iloc[sl]
        frame = pd.DataFrame({"Statistic": observed, "UCL": bounds[stat], "Alarm": observed > bounds[stat]})
        st.caption(f"{components} components retain at least 80% of training variance. T² measures distance within the learned subspace. Q measures residual energy. Limits use separate training 99th percentiles.")
    else:
        name = channel.selectbox("Measurement · one-based column", x.columns)
        params = {}
        if kind == "EWMA":
            params["smoothing"] = settings.slider("Weight on newest reading (λ)", .05, 1., .2, .05)
            st.caption("Smaller weights emphasize sustained shifts. Three-sigma limits widen from startup.")
        if kind == "CUSUM":
            a, b = settings.columns(2)
            params["k"] = a.slider("Allowance k (σ)", .1, 2., .5, .1)
            params["h"] = b.slider("Decision interval h (σ)", 2., 10., 5., .5)
            st.caption("Upper and lower sums accumulate standardized deviations. Both restart after each signal.")
        try:
            frame = trace(x[name].iloc[train], x[name].iloc[valid.start:], kind, **params)
            frame = frame.loc[m.iloc[sl].index].copy()
            frame["Reading"] = x[name]
        except ValueError:
            st.warning("Insufficient adjacent variation to estimate limits. Choose another signal.")
            st.stop()
        st.caption("Reference uses the first 940 records and adjacent moving ranges. Missing readings pause updates. Test views preserve validation history.")
    flag = frame.Alarm
    fig = go.Figure()
    for field, color in [("Statistic",teal),("Lower sum",navy),("UCL",gold),("LCL",gold)]:
        if field in frame and frame[field].notna().any():
            limit = field in ("UCL","LCL")
            fig.add_scatter(x=m.time.iloc[sl], y=frame[field], mode="lines" if limit else "lines+markers",
                            marker_size=3, line=dict(width=1.5,color=color,dash="dot" if limit else "solid"),
                            name="Upper sum" if kind=="CUSUM" and field=="Statistic" else field)
    if kind in ("Individuals","EWMA"):
        fig.add_hline(y=x[name].iloc[train].mean(), line_dash="dash", line_color=navy)
    points = frame.Statistic.copy()
    if kind == "CUSUM":
        points = points.where(frame["Lower sum"] >= frame.LCL, frame["Lower sum"])
    fig.add_scatter(x=m.time.loc[frame.index[flag]], y=points[flag], mode="markers",
                    marker=dict(size=8,color=red), name="Signal")
    chart(fig, 350)
    cards([("Observed", frame.Statistic.count()), ("Flagged readings", int(flag.sum())),
           ("Missing", int(frame.Statistic.isna().sum()))])

    st.caption("Provisional control limits assume a stable reference. A process signal can occur on a passing record. Confirm metrology and tool history before acting.")
    review = m.iloc[sl].join(frame[flag], how="inner")
    st.dataframe(review.dropna(axis=1,how="all") if len(review) else review, hide_index=True)
    st.download_button("Export monitoring window", m.iloc[sl].join(frame).to_csv(index=False), f"{kind}.csv")
elif page == "Alert review":
    comparison, folds, held, risk, phi, base, stability = screening()
    winner = comparison.index[0]
    cutoff = comparison.iloc[0].Cutoff
    table = evaluation(results, held)
    old, new = table.iloc[0], table.iloc[1]
    st.subheader("False alarms and missed failures")
    st.write(f"{winner} · {cutoff:.6f} cutoff · pooled development recall target ≥ {TARGET:.0%}")
    cards([("False alarms", f"{old.FP:.0f} → {new.FP:.0f}"), ("False-positive rate", f"{new.FPR:.1%}"),
           ("Recall", f"{new.Recall:.1%}"), ("Missed failures", int(new.FN))])
    st.dataframe(table)
    st.caption("FPR is the fraction of passing records flagged. AP is average precision. The new fit uses 313 more records. This previously reviewed test period contains just 17 failures.")
    a,b = st.columns(2)
    with a:
        st.markdown("**Review cost sensitivity**")
        cost = st.number_input("Cost of one miss in false-alarm units", 1, 10000, 20)
        st.write(f"Original {int(old.FP+cost*old.FN)} units · Selected {int(new.FP+cost*new.FN)} units")
        st.caption("Illustrative costs only. This setting leaves the frozen decision rule unchanged.")
    with b:
        st.markdown("**Rolling development windows**")
        st.dataframe(folds[["Failures","TP","FP","Recall"]], hide_index=True)
    with st.expander("Compare candidate models"):
        st.dataframe(comparison)
        st.caption("Minimize false positives subject to pooled recall. These forward windows were used for selection.")
    records = m.iloc[test].assign(score=risk, alert=risk>=cutoff, original=scores.Logistic>=results.loc["Logistic","Cutoff"])
    review = st.radio("Record review", ["Misses","False alarms","Changed decisions","All"], horizontal=True)
    mask = {"Misses": ~records.alert & records.fail.eq(1), "False alarms": records.alert & records.fail.eq(0),
            "Changed decisions": records.alert.ne(records.original), "All": records.score.notna()}[review]
    visible = records[mask].sort_values("score", ascending=False)
    st.dataframe(visible, hide_index=True)
    if len(visible) and winner == "Shrinkage":
        record = st.selectbox("Explain record", visible.record.tolist())
        row = visible.index[visible.record.eq(record)][0]
        local = phi.loc[row].sort_values(key=abs, ascending=False).head(10).iloc[::-1]
        chart(go.Figure(go.Bar(y=local.index, x=local, orientation="h",
                               marker_color=[teal if v<0 else gold for v in local])), 310)
        st.caption(f"Top ten linear SHAP contributions in log odds. Baseline {base:.3f} plus all contributions gives {base+phi.loc[row].sum():.3f}. Scores are uncalibrated. Associations do not establish causes.")
    with st.expander("Signal rank stability across four windows"):
        st.write("Ranks use average absolute linear SHAP values on each forward window.")
        st.dataframe(stability)
    st.download_button("Download engineering report", summary(results, screening(), monitor(), x, m), "engineering.md")
elif page == "Failure screening":
    st.subheader("Held-out screening results")
    st.caption("Failure = positive. AP measures area under the precision–recall curve using stepwise weighting. Only validation AP uses the middle period.")
    table = results.copy()
    for col in ["TP","FP","FN","TN"]:
        table[col] = table[col].astype(int)
    st.dataframe(table, column_config={"Cutoff": st.column_config.NumberColumn(format="%.7f")})
    method = st.selectbox("Review method", ["Logistic","Forest","Isolation"])
    s = scores[method].iloc[test]
    y = m.fail.iloc[test]
    row = results.loc[method]
    alert = s >= row.Cutoff
    cards([("Alerts", int(alert.sum())), ("False alarms", int(row.FP)),
           ("Precision", f"{row.Precision:.1%}"), ("Recall", f"{row.Recall:.1%}")])
    p, r, _ = precision_recall_curve(y, s)
    fig = go.Figure(go.Scatter(x=r, y=p, mode="lines", line=dict(color=teal,shape="vh"), name=method))
    fig.add_hline(y=y.mean(), line_dash="dot", annotation_text="Failure prevalence")
    fig.add_scatter(x=[row.Recall], y=[row.Precision], mode="markers", marker=dict(size=12,color=red), name="Frozen cutoff")
    fig.update_layout(xaxis_title="Recall", yaxis_title="Precision")
    chart(fig)
    st.caption("Supervised thresholds maximize validation F2. Isolation flags the training upper 5% tail. Scores are uncalibrated. Prevalence flags every record.")
    view = st.radio("Inspect records", ["Alerts","Missed failures","All test records"], horizontal=True)
    records = m.iloc[test].assign(score=s, alert=alert)
    if view == "Alerts":
        records = records[alert]
    elif view == "Missed failures":
        records = records[(~alert) & y.eq(1)]
    st.dataframe(records.sort_values("score", ascending=False), hide_index=True)
else:
    st.subheader("Logistic model associations")
    n = st.slider("Top signals by absolute coefficient", 5, 25, 12)
    top = weights.head(n).iloc[::-1]
    chart(go.Figure(go.Bar(y=top.index, x=top, orientation="h",
                           marker_color=[teal if v < 0 else gold for v in top])), 130+22*n)
    st.caption("Positive coefficients increase fitted failure log odds per training standard deviation, holding other inputs fixed. Correlated measurements can shift rankings. These associations do not establish causality.")
    st.subheader("Measurement inventory")
    st.write(f"{len(stats)} anonymous signals · {sum(stats.Distinct <= 1)} constant or empty across all records · {len(weights)} training inputs")
    st.dataframe(stats.sort_values("Missing %", ascending=False))
    st.download_button("Export inventory", stats.to_csv(index_label="Signal"), "signals.csv")
st.divider()
st.download_button("Download baseline report", report(x, m, results, weights), "fabsignal.md")
st.caption("Source · [McCann & Johnston, UCI SECOM](https://doi.org/10.24432/C54305) · CC BY 4.0 · Retrospective analysis only")
