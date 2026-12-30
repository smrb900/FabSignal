"""Incident views. Keep investigation forms stable while collection continues."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import alarms
from .core import ROOT
from .live import service, stamp

TEAL, RED, AMBER = "#007971","#be3f32","#a55a08"


def banner(path):
    total,cursor,limits,channels,cases,_=alarms.snapshot(path,with_history=False)
    if not cursor:
        st.info(f"Learning reference limits · {total} of {alarms.WARMUP} records. Open Incidents to try a practice chamber.")
        return
    warning=sum(v["phase"]=="Warning" for v in channels.values())
    critical=int(cases.phase.eq("Critical").sum())
    awaiting=int(cases.phase.eq("Recovered").sum())
    message=f"**{critical} critical** · {warning} warnings · {awaiting} recovered pending review · {len(limits)} monitored signals. Open Incidents for details."
    if critical:
        st.error(message)
    elif warning:
        st.warning(message)
    else:
        st.info(message)


def plot_window(chart,path,signal,limits,start,end,trigger=None):
    frame=alarms.readings(path,signal,start,end)
    if frame.empty:
        return
    mu,sigma=limits[signal]
    lower,upper=mu-3*sigma,mu+3*sigma
    flag=(frame.value<lower)|(frame.value>upper)
    fig=go.Figure()
    fig.add_hrect(y0=lower,y1=upper,fillcolor="#e8f5f2",line_width=0,layer="below")
    fig.add_scatter(x=frame.seq,y=frame.value,mode="lines+markers",line_color=TEAL,
                    marker=dict(size=9,color=[RED if v else TEAL for v in flag]),
                    customdata=frame[["record","test_time"]],
                    hovertemplate="%{customdata[1]} · Record %{customdata[0]}<br>%{y}<extra></extra>")
    for label,value in [("UCL",upper),("Mean",mu),("LCL",lower)]:
        fig.add_hline(y=value,line_dash="dot",line_color=TEAL if label=="Mean" else AMBER,
                      annotation_text=f"{label} {value:.5g}",annotation_position="top left")
    if trigger:
        fig.add_vline(x=trigger,line_dash="dash",line_color=RED)
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title="Reading sequence",dtick=1 if len(frame)<18 else None)
    fig.update_yaxes(title="Temperature (°C)" if signal=="Temperature" else signal,
                     range=[min(lower,frame.value.min())-sigma,max(upper,frame.value.max())+sigma])
    chart(fig,255)
    with st.expander("Inspect source readings"):
        frame["Pickup UTC"]=frame.picked.map(stamp)
        st.dataframe(frame.drop(columns="picked"),hide_index=True)


def simulate(path):
    alarms.practice(path)
    st.caption("Synthetic temperature · Center 400°C · σ 2°C · In limits from 394°C through 406°C. These records stay separate from SECOM.")
    a,b,c,d=st.columns([1.4,1,1.4,1])
    reading=a.number_input("Next reading (°C)",value=407.,step=1.,key="temperature")
    pattern=c.selectbox("Three-reading example",list(alarms.PATTERNS))
    if b.button("Add reading",width="stretch"):
        alarms.practice(path,[reading])
    if d.button("Play example",width="stretch"):
        alarms.practice(path,alarms.PATTERNS[pattern])
    left,right=st.columns([3,1])
    left.caption(f"Example readings · {' → '.join(str(int(n)) for n in alarms.PATTERNS[pattern])} °C. Examples append to the current sequence.")
    if right.button("Add 3 normal readings",width="stretch"):
        alarms.practice(path,[400.,401.,399.])


def case_form(path,row,history,kind):
    case=int(row.id)
    if row.phase!="Closed":
        ack=pd.notna(row.acknowledged) and bool(row.acknowledged)
        actions=([] if ack else ["Acknowledge"])+["Add note"]
        if ack and row.phase=="Recovered":
            actions.append("Close")
        st.markdown("**Engineer review**")
        st.caption("Closure needs three consecutive normal readings, acknowledgment and written findings. Names are self-reported.")
        # Bind the form to the revision the engineer saw, including across full reruns.
        key=f"{kind}-{case}-{int(row.version)}"
        with st.form(key,clear_on_submit=False):
            a,b=st.columns(2)
            who=a.text_input("Engineer",key="author-"+key)
            action=b.radio("Action",actions,horizontal=True,key="action-"+key)
            note=st.text_area("Investigation findings",key="note-"+key,
                              placeholder="Observations, checks performed, remaining uncertainty and disposition")
            if st.form_submit_button("Save review",type="primary"):
                try:
                    alarms.act(path,case,int(row.version),action,who,note)
                except ValueError as error:
                    st.error(str(error))
                else:
                    st.session_state["saved_review"]=f"Incident {case} · {action} saved"
                    st.rerun()
    st.markdown("**Incident history**")
    entries=history[history.incident.eq(case)].copy()
    entries["Logged UTC"]=entries["at"].map(stamp)
    st.dataframe(entries[["Logged UTC","seq","action","actor","note"]],hide_index=True)


def workspace(chart,cards):
    st.subheader("Alarm and incident management")
    source=st.radio("Source",["Live replay","Practice chamber"],horizontal=True,label_visibility="collapsed")
    demo=source=="Practice chamber"
    if demo:
        path=ROOT/"data"/"practice.sqlite"
        path.parent.mkdir(exist_ok=True)
        simulate(path)
    else:
        feed=service()
        path=feed.reader.local
        health,_=feed.reader.snapshot(feed.total)
        if health["state"] in ("Stale feed","Check failed"):
            st.warning(f"{health['state']} · Showing last recorded conditions. Check the Live feed view.")
        a,b=st.columns([4,1])
        a.caption("Collection continues while you investigate. Refresh the snapshot before acting. Refreshing clears unsubmitted edits.")
        b.button("Refresh snapshot",width="stretch")
    if "saved_review" in st.session_state:
        st.success(st.session_state.pop("saved_review"))
    total,cursor,limits,channels,cases,history=alarms.snapshot(path)
    if not demo and not cursor:
        st.progress(total/alarms.WARMUP,text=f"Learning provisional limits · {total} of {alarms.WARMUP} records")
        st.info("Live alerts start after the reference period. Try Practice chamber to exercise the workflow now.")
        return
    if not demo:
        st.caption(f"Snapshot through reading {cursor} · {len(limits)} eligible signals · Frozen limits from the first {alarms.WARMUP} records. No test labels enter the alarm rules.")
    warning=[k for k,v in channels.items() if v["phase"]=="Warning"]
    cards([("Warnings",len(warning)),("Critical",int(cases.phase.eq("Critical").sum())),
           ("Recovered · open",int(cases.phase.eq("Recovered").sum())),
           ("Closed",int(cases.phase.eq("Closed").sum()))])
    if demo:
        state=channels.get("Temperature",{})
        st.write(f"**Temperature · {state.get('phase','Ready')}**  /  {state.get('streak',0)} consecutive in-limit readings (up to 3)")
        if not total:
            st.info("Start with Add reading to raise a warning. Add another 407°C reading to open an upper excursion.")
    if warning:
        name=st.selectbox("Warning signal",warning)
        plot_window(chart,path,name,limits,max(1,cursor-12),cursor)
    if cases.empty:
        if demo and total and not warning:
            plot_window(chart,path,"Temperature",limits,max(1,cursor-12),cursor)
        st.caption("No incident has reached two violations within three readings.")
    else:
        filt=st.radio("Incident list",["Open","Closed","All"],horizontal=True,
                      index=0 if cases.closed.isna().any() else 1,key=f"filter-{source}-{int(cases.closed.isna().any())}")
        view=cases if filt=="All" else cases[cases.closed.isna() if filt=="Open" else cases.closed.notna()]
        if view.empty:
            st.caption("No matching incidents. Select All to view the history.")
        else:
            if len(view)>1:
                st.dataframe(view[["id","signal","phase","pattern","test_time","acknowledged"]],hide_index=True,height=155)
            labels={r.id:f"#{r.id} · {r.signal} · Opening record {r.record}" for r in view.itertuples()}
            selected=st.selectbox("Inspect incident",list(labels),format_func=labels.get,key=f"case-{source}-{filt}")
            row=view[view.id.eq(selected)].iloc[0]
            st.markdown(f"**{row.phase} · {row.pattern} excursion**")
            ack=row.acknowledged if pd.notna(row.acknowledged) else "Pending"
            st.text(f"Opened at {row.test_time} · Recorded {stamp(row.picked)} UTC · Acknowledgment: {ack}")
            if row.phase in ("Critical","Warning"):
                streak=channels[row.signal]["streak"]
                st.caption(f"Recovery progress · {streak} of 3 consecutive in-limit readings. The dashed red line marks the opening reading.")
            if row.phase=="Recovered":
                st.info("Statistically recovered. Review the evidence before closing the incident.")
            start=max(1,int(row.opened)-5)
            end=cursor
            if row.phase=="Closed":
                end=int(history.loc[history.incident.eq(selected),"seq"].max())
            plot_window(chart,path,row.signal,limits,start,end,int(row.opened))
            case_form(path,row,history,source)
    with st.expander("All transitions and engineering actions"):
        log=history.copy()
        log["UTC"]=log["at"].map(stamp)
        st.dataframe(log[["UTC","signal","seq","record","action","incident","actor","note"]],hide_index=True)
        st.download_button("Export audit history",log.to_json(orient="records",indent=2),
                           "incident-history.json","application/json")
