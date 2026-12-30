"""Interactive, read-only Phase 4 comparisons."""
import plotly.graph_objects as go
import streamlit as st
from .phase4 import (experiment, calibration_table, reliability, contributions,
                     compare, virtual, COST, BUDGET, TARGET)
from .brief import build


@st.cache_data(show_spinner="Checking four chronological windows…")
def fit(x, m):
    return experiment(x,m)


@st.cache_data(show_spinner="Decomposing multivariate signals…")
def drivers(x,m):
    return contributions(x,m)


def show(x, m, chart, cards):
    teal, navy, gold = "#007d76", "#17384e", "#a45708"
    rows, points, audit, cuts, params = fit(x,m)
    view = st.radio("Phase 4",["Review budget","Calibration","Contributions","Virtual cell"],
                    horizontal=True, label_visibility="collapsed")
    if view == "Review budget":
        st.subheader("Record-level screening")
        a,b=st.columns(2)
        cost=a.number_input("Cost of a miss in false-alarm units",1,500,COST)
        budget=b.slider("Development review budget (%)",10,100,int(BUDGET*100))/100
        summary, rule=compare(rows,points,cost,budget)
        if rule is None:
            minimum=points.loc[points.Recall>=TARGET,"Load"].min()
            st.warning(f"No cutoff meets the 82% recall floor at this budget. The smallest feasible development load is {minimum:.2%}.")
        else:
            base, new = summary.iloc[0], summary.iloc[1]
            cards([("False positives",f"{base.FP:.0f} → {new.FP:.0f}"),("Recall",f"{new.Recall:.2%}"),
                   ("Precision",f"{new.Precision:.2%}"),("Cost units",f"{new.Cost:.0f}")])
            st.caption(f"Selected on 627 earlier records · {rule.Load:.2%} flagged · {rule.Recall:.2%} recall. Cards and table show the previously reviewed 314 final records.")
            if new.Recall<TARGET or new.Alerts/len(rows)>budget:
                st.warning("The final period missed a development constraint. Keep this scenario exploratory.")
            st.dataframe(summary)
            fig=go.Figure(go.Scatter(x=points.Load,y=points.Recall,mode="lines",name="Development",line_color=teal))
            fig.add_hline(y=TARGET,line_color=gold,line_dash="dot",annotation_text="82% floor",annotation_position="bottom left")
            fig.add_vline(x=budget,line_dash="dot",line_color=navy)
            fig.add_scatter(x=[rule.Load],y=[rule.Recall],name="Minimum cost",mode="markers",marker=dict(size=12,color=gold))
            fig.update_xaxes(tickformat=".0%",title="Development records flagged")
            fig.update_yaxes(tickformat=".0%",title="Failure recall")
            chart(fig,265)
            marked=rows.assign(Alert=rows.Margin.ge(rule.Threshold))
            st.caption("Both logistic models must clear their thresholds. The second fit excludes highly correlated inputs. Margin is the smaller distance above the two default cutoffs.")
            with st.expander("Changed decisions"):
                st.dataframe(marked[marked.Alert.ne(marked.Baseline)],hide_index=True)
            st.download_button("Export scenario records",marked.to_csv(index=False),"decisions.csv")
    elif view == "Calibration":
        st.subheader("Probability reliability")
        st.dataframe(calibration_table(rows).round(6), column_config={k:st.column_config.NumberColumn(format="%.6f") for k in ["Brier","Log loss"]})
        data=reliability(rows)
        fig=go.Figure(go.Scatter(x=data.index,y=data.Observed,name="Observed failure rate",mode="markers",
             marker=dict(size=10,color=teal),error_y=dict(type="data",symmetric=False,
             array=data.Upper-data.Observed,arrayminus=data.Observed-data.Lower)))
        fig.add_scatter(x=data.index,y=data.Estimate,name="Mean estimated risk",line_color=gold)
        fig.update_xaxes(title="Final records by rising estimated risk")
        fig.update_yaxes(tickformat=".0%",rangemode="tozero")
        chart(fig,315)
        st.caption("Wilson intervals assume independent records. Sigmoid calibration uses only earlier forward scores from the incumbent. Brier and log loss barely improve over constant risk. The screening rule uses margins.")
        st.dataframe(data)
    elif view == "Contributions":
        st.subheader("Multivariate signal contributions")
        frames,limits=drivers(x,m)
        a,b=st.columns(2)
        kind=a.selectbox("PCA statistic",["Q","T²"])
        frame=frames[kind].loc[rows.index]
        totals=frame.sum(axis=1)
        ids=rows.loc[totals.sort_values(ascending=False).index,"record"]
        number=b.selectbox("Source record · highest statistic first",ids.tolist())
        i=ids[ids.eq(number)].index[0]
        top=frame.loc[i].sort_values(key=abs,ascending=False).head(12).iloc[::-1]
        st.write(f"**{kind} {totals[i]:,.2f}** · Training p99 {limits[kind]:,.2f} · Test outcome {'Fail' if rows.fail[i] else 'Pass'}")
        chart(go.Figure(go.Bar(x=top,y=top.index,orientation="h",
              marker_color=[gold if v<0 else teal for v in top])),355)
        st.caption("Twelve largest absolute terms. Q sums squared residuals. Signed T² terms may offset each other. Contributions depend on correlated, imputed readings and do not identify causes.")
        with st.expander(f"Correlation audit · {len(audit)} inputs excluded from the second classifier"):
            st.dataframe(audit,hide_index=True)
            st.download_button("Export correlation pairs", audit.to_csv(index=False),"pairs.csv")
    else:
        st.subheader("Virtual deposition cell")
        amplitude=st.slider("Injected disturbance in simulation units",0.,4.,2.,.25)
        simulation, values, threshold=virtual(amplitude)
        st.dataframe(simulation)
        fig=go.Figure(go.Heatmap(z=values.to_numpy(),x=values.columns,y=values.index,
                      colorscale=["#edf6f5","#44ae9d","#16374e"],colorbar=dict(title="Mean Q term")))
        chart(fig,330)
        st.caption(f"Paired synthetic trials with a normal-reference Q limit of {threshold:.3f}. Named sensors belong only to this simulation. The drift ramps from zero to the selected amplitude.")
    st.download_button("Download default Phase 4 brief",build(rows,points,audit,virtual()[0]),
                       "FabSignal.pdf","application/pdf")
