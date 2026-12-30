"""Display the local simulator without exposing records ahead of the collector."""
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .core import ROOT,load
from .feed import Replay


@st.cache_resource(on_release=lambda service: service.close(),show_spinner="Connecting to the simulator…")
def service():
    return Replay(ROOT/"data"/"replay", *load())


def stamp(t):
    return "—" if t is None else pd.Timestamp(t,unit="s",tz="UTC").strftime("%Y-%m-%d %H:%M:%S")


@st.fragment(run_every=5)
def live(chart,cards):
    feed=service()
    health,recent=feed.reader.snapshot(feed.total)
    left,right=st.columns([4,1])
    left.subheader("Simulated fab intake")
    paused=feed.paused.is_set()
    if right.button("Resume source" if paused else "Pause source",width="stretch"):
        if paused:
            feed.paused.clear()
        else:
            feed.paused.set()
        st.rerun(scope="app")
    st.caption("SECOM replay · Five records on first launch, then one per minute. The reader checks every 60 seconds. All viewers share this simulator.")
    if paused:
        st.info("Simulator paused. The reader keeps checking and can still collect a pending record.")
    if feed.source_error:
        st.error("Simulator write failed. Check the local replay directory.")
    if health["state"]=="Check failed":
        st.error("Source check failed or overdue. Showing the last successful snapshot.")
    elif health["state"]=="Stale feed":
        st.warning("Stale feed · No records received for two minutes, even though the reader is checking.")
    elif health["state"]=="Replay complete":
        st.info("Replay complete. All historical records have been received.")
    cards([("Feed status",health["state"]),("Records received",f"{health['count']:,}"),
           ("New at last check",health["added"]),("Last good poll · UTC",stamp(health["success"])[-8:])])
    from .incidents import banner
    banner(feed.reader.local)
    if recent.empty:
        st.info("Waiting for the first record.")
        return
    last=recent.iloc[0]
    st.markdown(f"**Latest record {last.record}** &nbsp; · &nbsp; Test {last.test_time} &nbsp; · &nbsp; Picked up {stamp(last.picked)} UTC")
    st.caption("Test times come from the 2008 archive, with unknown timezone. Pickup delay measures simulated availability to collection. Neither timestamp identifies when an underlying fault began.")
    data=pd.DataFrame([json.loads(v) for v in recent.measurements])
    a,b=st.columns([3,1])
    a.markdown("**Recent measured values**")
    name=b.selectbox("Measurement",data.columns,label_visibility="collapsed")
    fig=go.Figure()
    ordered=recent.iloc[::-1]
    fig.add_scatter(x=ordered.seq,y=data[name].iloc[::-1],mode="lines+markers",
                    line_color="#007971",marker_size=8,customdata=ordered[["record","test_time"]],
                    hovertemplate="Record %{customdata[0]} · %{customdata[1]}<br>%{y}<extra></extra>")
    fig.update_xaxes(title="Arrival sequence",tickformat="d",dtick=1 if len(recent)<15 else None)
    fig.update_yaxes(title=name)
    chart(fig,240)
    table=pd.DataFrame({"Record":recent.record,"Test time":recent.test_time,
                        "Available · UTC":recent.available.map(stamp),
                        "Picked up · UTC":recent.picked.map(stamp),
                        "Delay (s)":(recent.picked-recent.available).round(1),
                        "Outcome":recent.failed.map({0:"Pass",1:"Fail"}),name:data[name]})
    st.dataframe(table,hide_index=True,height=250)
    st.caption(f"Showing latest {len(table)} records · Last successful check {stamp(health['success'])} UTC · Display refreshes every five seconds.")
    st.download_button("Export displayed readings",table.to_csv(index=False),"replay.csv")
