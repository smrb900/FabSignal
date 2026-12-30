"""Phase 3 Streamlit workspace."""
import plotly.graph_objects as go
import streamlit as st

from .phase3 import (patterns, consolidate, loss_table, benchmark, batches,
                     simulate, interval)


@st.cache_data(show_spinner="Learning reference patterns…")
def reference(x, m):
    return patterns(x, m)


@st.cache_data(show_spinner="Comparing forward screening windows…")
def compare(x, m):
    return benchmark(x, m)


@st.cache_data(show_spinner="Running paired drift simulations…")
def scenarios(shift):
    return simulate(shift)


def render(x, m, chart, cards):
    views = ["Fault patterns", "Screening queue", "Yield loss", "Drift simulation"]
    view = st.radio("Investigation", views, horizontal=True, label_visibility="collapsed")
    colors = ["#007d76", "#ab6200", "#8057a3", "#557182"]
    if view in ("Fault patterns","Yield loss"):
        events, centers, limit = reference(x,m)
        alarms = events[events.Pattern.ne("Below limit")]
    if view == "Fault patterns":
        title, control = st.columns([2,1])
        title.subheader("Process incidents")
        gap = control.selectbox("Maximum gap in minutes", [15,30,60,120], index=2)
        detail, incidents = consolidate(alarms, gap)
        cards([("Monitored",len(events)),("Flagged readings",len(detail)),
               ("Incidents",len(incidents)),("Grouped repeats",len(detail)-len(incidents))])
        fig = go.Figure()
        for name, color in zip([*centers.index,"Below limit"], colors):
            group = events[events.Pattern.eq(name)]
            fig.add_scatter(x=group.time, y=group.Strength, name=name, mode="markers",
                            marker=dict(color=color, size=5 if name=="Below limit" else 10,
                                        opacity=.4 if name=="Below limit" else .95),
                            customdata=group[["record","Signals"]],
                            hovertemplate="Record %{customdata[0]} · %{y:.2f}<br>%{customdata[1]}<extra></extra>")
        fig.add_hline(y=limit, line_dash="dot", annotation_text=f"Reference p95 · {limit:.2f}")
        fig.update_yaxes(title="Mean of five largest |z|, capped at 8")
        chart(fig,320)
        st.caption("Validation + test · Patterns group similar deviation profiles. Same-pattern alarms join for up to four hours. Missing tool IDs limit incident attribution.")
        with st.expander("Reference pattern profiles"):
            st.dataframe(centers)
            st.caption("K-means centers summarize 46 reference alarms. Beyond 3σ counts extreme measurements. Patterns describe statistical similarity only.")
        st.dataframe(incidents)
        selected = st.selectbox("Inspect incident",incidents.index.tolist(),
                                index=int(incidents.Readings.argmax()))
        st.dataframe(detail[detail.Incident.eq(selected)],hide_index=True)
        st.download_button("Export incident members",detail.to_csv(index=False),"incidents.csv")
    elif view == "Screening queue":
        dev, results, records, policy, ranks, veto = compare(x,m)
        title, control = st.columns([2,1])
        title.subheader("Failure screening workload")
        minutes = control.selectbox("Batch duration in minutes", [15,30,60,120], index=1)
        rows, queue = batches(records,policy,minutes)
        active = results.loc[policy]
        lo, hi = interval(active.TP,active.TP+active.FN)
        cards([("Flagged records",len(rows)),("Queue entries",len(queue)),
               ("False positives",int(active.FP)),("Recall",f"{active.Recall:.2%}")])
        st.write(f"**{policy} retained** · {queue.Failures.eq(0).sum()} batches contain only passes. "
                 f"Review all {len(rows)} flagged records. Grouping affects notifications only.")
        fig = go.Figure()
        for label, series, color in [("Alerts",rows.time,colors[0]),("Batches opened",queue.Start,colors[1])]:
            counts = series.dt.normalize().value_counts().sort_index()
            fig.add_bar(x=counts.index,y=counts,name=label, marker_color=color)
        chart(fig,260)
        st.caption(f"Previously reviewed final period · 14 of 17 failures caught. Descriptive 95% recall interval {lo:.1%}–{hi:.1%}. No guarantee on future lots.")
        st.dataframe(results, column_config={"_index": st.column_config.TextColumn(width="medium")})
        with st.expander("Development results and decision rules"):
            st.write(f"Minimum pooled recall 82%. The two-stage rule also requires a boosted score ≥ {veto:.5f}. The candidate with the fewest development false positives raised more false alarms on the final period.")
            st.dataframe(dev)
            st.write("Exploratory rolling percentile checks")
            st.dataframe(ranks)
        st.dataframe(queue)
        batch = st.selectbox("Inspect batch",queue.index.tolist(), index=int(queue.Alerts.argmax()))
        st.dataframe(rows.loc[rows.Batch.eq(batch),["Batch","record","time","fail",policy]], hide_index=True)
        st.download_button("Export all batch members",rows.to_csv(index=False),"queue.csv")
    elif view == "Yield loss":
        st.subheader("Failures by deviation pattern")
        loss = loss_table(events)
        rates = loss.Rate
        fig = go.Figure(go.Scatter(x=loss.index,y=rates,mode="markers",marker_size=12,
                                  marker_color=colors[0],error_y=dict(type="data",symmetric=False,
                                  array=loss.High-rates,arrayminus=rates-loss.Low)))
        fig.update_yaxes(tickformat=".0%", title="Observed failure rate",rangemode="tozero")
        chart(fig,290)
        st.dataframe(loss, column_config={c: st.column_config.NumberColumn(format="%.4f") for c in ("Rate","Low","High")})
        st.caption("95% Wilson intervals assume independent records. Frequent lists the signals most often among the five largest deviations, with counts. Small groups and correlated records limit inference.")
        st.info(f"{events.fail.sum()-alarms.fail.sum()} of {events.fail.sum()} failures were below the process detection limit. Keep failure screening independent of these patterns.")
        st.download_button("Export yield analysis", loss.to_csv(),"yield.csv")
    else:
        st.subheader("How quickly does each chart signal?")
        shift = st.slider("Final shift in standard deviations",.5,3.,1.,.5)
        trial = scenarios(shift)
        fig = go.Figure()
        for scenario, color in zip(["Step","Ramp"],colors):
            data = trial[trial.Shift.eq(scenario)]
            fig.add_bar(x=data.Chart, y=data.Detection, name=scenario,marker_color=color)
        fig.update_yaxes(tickformat=".0%", range=[0,1.05],title="Detected within 50 readings")
        chart(fig,280)
        st.dataframe(trial,hide_index=True)
        st.caption("250 paired simulations per scenario · Independent Gaussian noise. Runs with alarms during the 30-reading warmup are excluded. Median delay counts readings after onset, among detections only.")
        st.download_button("Export simulation",trial.to_csv(index=False),"drift.csv")
