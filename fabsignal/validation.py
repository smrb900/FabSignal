"""Display saved out-of-time results separately from the earlier comparison."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .phase5 import OUT, POLICIES, TARGET


def render_validation(chart,cards):
    st.subheader("Generalization across time")
    st.caption("Internal SECOM replay · Five consecutive test windows · External validation pending")
    gap=st.radio("Separation between training and scoring",["No gap","24 hours"],horizontal=True)
    hours=0 if gap=="No gap" else 24
    stats=pd.read_csv(OUT/"summary.csv").query("Gap == @hours").set_index("Policy")
    blocks=pd.read_csv(OUT/"windows.csv").query("Gap == @hours")
    scores=pd.read_csv(OUT/"predictions.csv").query("Gap == @hours")
    passing=(stats.Recall>=TARGET)&(stats.FPdelta<0)
    first=stats.loc["Reference"]
    cards([("Records scored",int(first.Records)),("Failures",int(first.Failures)),
           ("Reference recall",f"{first.Recall:.2%}"),("Candidates meeting both goals",f"{passing.sum()} / 2")])
    st.write("A candidate must catch at least 82% of failures and flag fewer passing records than the reference.")
    a,b=st.columns([1.4,1])
    recall=go.Figure()
    bars=go.Figure()
    for name,color in zip(POLICIES,["#153951","#ad5c17","#007b74"]):
        frame=blocks[blocks.Policy.eq(name)]
        recall.add_scatter(x=frame.Window,y=frame.Recall,name=name,mode="lines+markers",
                           line_color=color,customdata=frame[["TP","Failures","FP"]],
                           hovertemplate="%{customdata[0]} of %{customdata[1]} caught · %{customdata[2]} FP<extra>%{fullData.name}</extra>")
        bars.add_bar(x=[name],y=[stats.loc[name,"FP"]],marker_color=color,showlegend=False,
                     text=[int(stats.loc[name,"FP"])],textposition="outside")
    recall.add_hline(y=TARGET,line_dash="dot",line_color="#993627",annotation_text="82% target")
    recall.update_yaxes(range=[-.04,1.08],tickformat=".0%")
    recall.update_xaxes(dtick=1,title="Window in test order")
    bars.update_yaxes(range=[0,stats.FP.max()*1.18])
    with a:
        st.markdown("**Recall by window**")
        chart(recall,315)
    with b:
        st.markdown("**False-positive records**")
        chart(bars,315)
    st.dataframe(stats[["TP","FP","FN","Recall","Precision","FPR","AP","RecallLow","RecallHigh","FPdelta"]])
    st.caption("Recall bounds use 3,000 paired calendar-day resamples. FPdelta counts additional false positives relative to the reference. The same 784 records appear in each gap scenario. Do not combine them.")
    st.caption("The challenger adds a stability check. Recall first averages three model scores and uses a more permissive threshold. Both are experimental.")
    with st.expander("Inspect individual decisions"):
        w=st.selectbox("Test window",list(range(1,6)))
        subset=scores[scores.Window.eq(w)].copy()
        for name in POLICIES:
            subset[name]=subset[name]>=0
        st.dataframe(subset[["time","record","fail",*POLICIES]],hide_index=True)
        st.download_button("Export margins for all windows",scores.to_csv(index=False),"margins.csv")
    with st.expander("Original 314-record comparison"):
        st.dataframe(pd.read_csv(OUT/"historical.csv"),hide_index=True)
        st.write("These rows overlap the last two windows. This earlier split uses a single fit and has already been reviewed.")
    with st.expander("Independent cohort protocol"):
        st.write("The frozen models require later lots with verified signal order, units and measurement timing. Score unlabeled records locally, preserve the receipt independently, then join outcomes. See VALIDATION.md.")
        for name in ["measurements","outcomes"]:
            path=OUT/f"{name}-template.csv"
            st.download_button(f"Download {name} template",path.read_bytes(),path.name)
