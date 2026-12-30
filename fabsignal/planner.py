"""DOE schedule comparison without changing a recipe or executing runs."""
import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import measurements as lab, doe_view
from .doe import LEVELS, schedules, booking


def workshop(rate):
    st.session_state.update(settle=30., cycle=20., hourly=rate, capacity=5000.,
                            reserve=10., round_up=True, order="Workshop example")


def show_booking(estimate):
    if estimate.booked_hours is None:
        return
    message = f"**{estimate.booked_hours:,.2f} h reserved**"
    if estimate.booked_cost is not None:
        message += rf" · \${estimate.booked_cost:,.2f}"
    if estimate.balance is None:
        st.info(message)
    elif estimate.balance < 0:
        st.warning(message + rf" · \${-estimate.balance:,.2f} over budget")
    else:
        st.success(message + rf" · \${estimate.balance:,.2f} remaining")
    rounding = estimate.booked_hours - estimate.base_hours - estimate.reserve_hours
    text = f"{estimate.base_hours:.2f} h scheduled + {estimate.reserve_hours:.2f} h buffer"
    if rounding > 1e-8:
        text += f" + {rounding:.2f} h rounding"
    st.caption(text)


def planner(chart):
    schedules_tab, results_tab, analysis_tab = st.tabs(["Schedules", "Wafer results", "Analysis"])
    try:
        with schedules_tab:
            compare(chart)
        with results_tab:
            wafer_results()
        with analysis_tab:
            doe_view.render(chart)
    except (sqlite3.Error, OSError):
        st.error("Cannot access the local study database. Check data/doe.sqlite and its permissions before retrying.")


def compare(chart):
    st.subheader("Compare deposition schedules")
    st.caption("15 wafers · 5 temperature levels · 3 independent runs per level. Both plans start at their first setpoint.")
    with st.expander("Load a workshop example"):
        st.caption("20 min per wafer · 30 min per change · USD 5,000 budget · 10% time buffer · whole-hour booking")
        left,right = st.columns(2)
        left.button("Original scenario · $500/h",on_click=workshop,args=(500.,),width="stretch")
        right.button("Alternate rate · $600/h",on_click=workshop,args=(600.,),width="stretch")
    a,b,c,d = st.columns(4)
    settle = a.number_input("Stabilization per change (min)",0.,value=30.,step=5.,key="settle")
    cycle = b.number_input("Cycle per wafer (min)",0.,value=None,placeholder="Enter run time",step=1.,key="cycle")
    rate = c.number_input("Equipment rate (USD/h)",0.,value=None,placeholder="Enter hourly rate",step=10.,key="hourly")
    mode = d.selectbox("Block order",["Workshop example","Seeded shuffle"],key="order")
    seed = None
    if mode=="Seeded shuffle":
        seed=st.number_input("Random seed",0,2147483647,42,
            help="Each block contains every level once. Keep the seed fixed before collecting results.")
    seq,blocked=schedules(settle,cycle,rate,seed)
    a,b,c = st.columns([1,1,2],vertical_alignment="bottom")
    budget=a.number_input("Equipment budget (USD)",0.,value=5000.,step=100.,key="capacity")
    reserve=b.number_input("Time buffer (%)",0.,value=10.,step=1.,key="reserve")
    rounded=c.checkbox("Round reserved time up to whole hours",key="round_up",
                       help="Round once after adding the time buffer. Billing uses the same hourly rate.")
    estimates=[booking(p,budget,reserve,rounded) for p in (seq,blocked)]
    for column,plan,color,estimate in zip(st.columns(2),(seq,blocked),("#17384e","#007971"),estimates):
        with column:
            st.markdown(f"#### {plan.design}")
            one,two,three = st.columns(3)
            one.metric("Changes",plan.changes)
            two.metric("Stabilization",f"{plan.stabilization/60:g} h")
            three.metric("Base cost",f"${estimate.base_cost:,.2f}" if estimate.base_cost is not None else "—")
            show_booking(estimate)
            runs=plan.runs
            fig=go.Figure(go.Scatter(x=runs.Run,y=runs["Temperature °C"],
                mode="lines+markers",line=dict(color=color,shape="hv",width=2.5),
                marker=dict(size=8),customdata=runs[["Wafer","Stabilization min"]],
                hovertemplate="Run %{x} · %{customdata[0]} · %{y}°C<br>Stabilization %{customdata[1]} min<extra></extra>"))
            fig.add_vrect(x0=5.5,x1=10.5,fillcolor="#e8f0f3",line_width=0,layer="below")
            for i in range(3):
                fig.add_annotation(x=3+5*i,y=407,text=f"Period {i+1}",showarrow=False,
                                   font=dict(size=11,color="#476173"))
            fig.update_xaxes(dtick=1,title="Run order",range=[.5,15.5])
            fig.update_yaxes(tickvals=list(LEVELS),range=[345,412],title="Setpoint (°C)")
            chart(fig,260)
            coverage=" · ".join(map(str,plan.coverage))
            st.markdown(f"**Levels per period** &nbsp; {coverage}")

            if plan is seq:
                st.caption("Fewer setpoint changes. A time trend could be confused with the temperature effect.")
            else:
                st.caption("Each level appears early, midway and late. Include period in the analysis to account for block differences.")
    if estimates[0].booked_cost is not None:
        delta=estimates[1].booked_cost-estimates[0].booked_cost
        st.write(f"Blocked reservation premium · **${delta:,.2f}**. Each period includes all five levels.")
    summary=pd.DataFrame([{"Design":p.design,"Changes":p.changes,"Stabilization min":p.stabilization,
                          "Cycle min":cycle,"USD per hour":rate,"Budget USD":budget,"Buffer %":reserve,
                          "Round to hour":rounded,"Block order":mode if p is blocked else None,
                          "Seed":seed if p is blocked else None,**e.summary()}
                         for p,e in zip((seq,blocked),estimates)])
    st.download_button("Download budget comparison",summary.to_csv(index=False,float_format="%.10g"),
                       "FabSignal-budget.csv","text/csv")
    if cycle is None or rate is None:
        st.caption("Enter cycle time and hourly rate to estimate total cost. Missing inputs stay blank.")
    st.caption("Cycle time excludes stabilization. Every actual change counts, including across periods. Ramp time, downtime and consumables are excluded unless included in your inputs.")
    st.divider()
    st.markdown("#### Choose a run sheet")
    choice=st.radio("Which schedule would you take forward?",[seq.design,blocked.design],
                    horizontal=True,index=None,key=f"plan-{mode}-{seed}-{cycle}-{rate}-{settle}-{budget}-{reserve}-{rounded}")
    if choice:
        plan=seq if choice==seq.design else blocked
        st.dataframe(plan.runs[["Run","Period","Wafer","Temperature °C","Replicate",
                                "Stabilization min","Finish min","Cost USD"]],hide_index=True)
        st.download_button("Download schedule CSV",plan.runs.to_csv(index=False,float_format="%.8g"),
                           "FabSignal-"+choice.replace(" ","-")+".csv","text/csv")
        st.caption("Create a study to freeze this run order. Record the chamber condition and rationale in the experiment log.")
        with st.form("new_study"):
            name = st.text_input("Study name", max_chars=80, placeholder="e.g. E02 · Chamber A · Trial 1")
            if st.form_submit_button("Create study", type="primary"):
                try:
                    st.session_state["active_study"] = lab.create_study(name, plan)
                    st.session_state["analysis_study"] = st.session_state["active_study"]
                    st.success("Run sheet saved. Open Wafer results at the top to enter measurements.")
                except ValueError as exc:
                    st.error(str(exc))


def submit_readings(study, wafer, revision, prefix):
    values = {field: st.session_state[prefix + field] for field in lab.FIELDS}
    try:
        lab.save(study, wafer, revision, values, st.session_state[prefix + "notes"])
    except ValueError as exc:
        st.session_state["save_error"] = str(exc)
    except (OSError, sqlite3.Error):
        st.session_state["save_error"] = "Save failed. Check local database access and retry."
    else:
        st.session_state["saved_wafer"] = wafer


def wafer_results():
    st.subheader("Wafer results")
    studies = lab.studies()
    if not studies:
        st.info("In Schedules, choose a run sheet and create a study to start recording measurements.")
        return
    left, right = st.columns(2)
    study = left.selectbox("Saved study", list(studies), format_func=studies.get, key="active_study",
                           on_change=doe_view.sync_study, args=("active_study", "analysis_study"))
    rows = lab.results(study)
    by_wafer = {r["Wafer"]: r for r in rows}
    labels = {r["Wafer"]: f'Run {r["Run"]:02} · {r["Wafer"]} · {r["Temperature °C"]:g} °C'
              for r in rows}
    wafer = right.selectbox("Wafer in run order", list(labels), format_func=labels.get,
                            key=f"wafer-{study}")
    row = by_wafer[wafer]
    count = sum(bool(r["Revision"]) for r in rows)
    st.progress(count / len(rows), text=f'{row["Design"]} · {count} of {len(rows)} wafers with readings')
    if "save_error" in st.session_state:
        st.error(st.session_state.pop("save_error"))
    if "saved_wafer" in st.session_state:
        st.success(f'Saved {st.session_state.pop("saved_wafer")} locally.')
    revision = row["Revision"]
    prefix = f"reading-{study}-{wafer}-{revision}-"
    with st.form(prefix):
        st.markdown(f'#### {wafer} · Setpoint {row["Temperature °C"]:g} °C')
        status = f'Revision {revision} · {row["Saved UTC"]}' if revision else "Pending"
        st.caption(f'Run {row["Run"]} · Period {row["Period"]} · Replicate {row["Replicate"]} · {status}')
        cols = st.columns(3)
        for i, field in enumerate(lab.FIELDS):
            cols[i % 3].number_input(field, value=row[field], step=0.01, format="%.10g",
                                     placeholder="Unmeasured", key=prefix + field)
        st.text_area("Notes", value=row["Notes"], key=prefix + "notes",
                     placeholder="Physical wafer ID, instrument, measurement conditions or deviations")
        st.caption("Leave unavailable readings blank. Save before changing wafers or studies. Corrections create a new revision.")
        st.form_submit_button("Save measurements", type="primary", on_click=submit_readings,
                              args=(study, wafer, revision, prefix))
    st.markdown("#### Study record")
    columns = ["Run", "Wafer", "Status", "Temperature °C", *lab.FIELDS, "Notes", "Revision", "Saved UTC"]
    st.dataframe(pd.DataFrame(rows)[columns].rename(columns={"Temperature °C": "Setpoint °C"}),
                 hide_index=True, width="stretch")
    st.download_button("Download results CSV", lab.export(studies[study], rows),
                       f"FabSignal-study-{study}.csv", "text/csv")
    if revision:
        with st.expander(f"{wafer} · Revision history"):
            history = [r for r in lab.results(study, history=True) if r["Wafer"] == wafer]
            st.dataframe(pd.DataFrame(history)[["Revision", "Saved UTC", *lab.FIELDS, "Notes"]],
                         hide_index=True)
