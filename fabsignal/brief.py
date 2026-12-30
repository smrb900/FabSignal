"""Two-page decision brief generated from measured Phase 4 outputs."""
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from .phase4 import compare, calibration_table, interval, COST, BUDGET


def build(rows, points, audit, simulation):
    result, rule = compare(rows,points)
    base, new = result.iloc[0],result.iloc[1]
    stream=BytesIO()
    pdf=Canvas(stream,pagesize=(612,792),invariant=1)
    pdf.setTitle("FabSignal | Screening and process diagnostics")
    ink,teal,grey,pale,orange = "#143348","#00796F","#476173","#EDF4F5","#944312"
    def rect(x,y,w,h,color):
        pdf.setFillColor(HexColor(color))
        pdf.rect(x,792-y-h,w,h,fill=1,stroke=0)
    def text(x,y,value,size=10,color=ink,bold=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica",size)
        pdf.drawString(x,792-y,str(value))
    def para(y,value):
        for i,line in enumerate(simpleSplit(value,"Helvetica",11,524)):
            text(44,y+i*16,line,11,grey)
    def head(page,title):
        rect(0,0,612,101,ink)
        text(44,34,"FABSIGNAL     /     PROCESS ENGINEERING                                     PHASE 04",10,"#80E0D2",True)
        text(44,76,title,25,"#FFFFFF",True)
        rect(44,746,524,1,pale)
        text(44,766,"McCann & Johnston   /   UCI SECOM   /   doi.org/10.24432/C54305   /   CC BY 4.0",9,grey)
        text(537,766,f"{page} / 2",10,teal,True)
    def table(y, positions, headings, data):
        for i,values in enumerate([headings]+data):
            top=y+i*26
            rect(44,top,524,26,ink if not i else pale if i%2 else "#FFFFFF")
            for pos,v in zip(positions,values):
                text(pos,top+17,v,10,"#FFFFFF" if not i else ink,not i)
    head(1,"Failure screening review")
    text(44,134,"FINAL PERIOD    /    02–17 OCT 2008    /    314 RECORDS",10,teal,True)
    for x,label,value in [(44,"False positives",f"{base.FP:.0f} to {new.FP:.0f}"),
                          (222,"Failures detected",f"{new.TP:.0f} of {new.TP+new.FN:.0f}"),
                          (400,"Recall",f"{new.Recall:.2%}")]:
        rect(x,151,168,72,pale)
        text(x+12,172,label,10,grey)
        text(x+12,205,value,21,teal,True)
    para(249,f"The second check removed {base.FP-new.FP:.0f} false positives ({1-new.FP/base.FP:.1%}) while retaining every failure caught by the earlier model. Both policies missed {new.FN:.0f} failures. This comparison counts individual records before grouping.")
    table(300,[55,164,226,291,368,437,505],["Policy","Alerts","FP rate","Precision","Recall","AP","Cost"],
          [[name,int(r.Alerts),f"{r.FPR:.2%}",f"{r.Precision:.2%}",f"{r.Recall:.2%}",f"{r.AP:.3f}",int(r.Cost)]
           for name,r in result.iterrows()])
    text(44,407,"How the decision was made",15,ink,True)
    para(429,f"Four forward windows provided 627 earlier scores. We excluded {len(audit)} redundant inputs from the second fit at an absolute correlation of 0.95 or higher. A record must clear both logistic score thresholds. Average precision (AP) uses the smaller margin above the two cutoffs.")
    para(496,f"The default assigns {COST} units to a miss and one to a false alarm. With an {BUDGET:.0%} review budget and 82% recall floor, the chosen threshold flagged {rule.Load:.1%} of development records and caught {rule.TP:.0f} of 22 failures. These assumptions are illustrative.")
    text(44,572,"Deployment decision",15,orange,True)
    low,high=interval(new.TP,new.TP+new.FN)
    para(596,f"Keep the candidate in historical review. The 95% Wilson interval for recall spans {low:.1%} to {high:.1%} under independence. The final period was already examined in earlier phases. Test the frozen policy on new lots with known measurement availability before using it for disposition.")
    rect(44,678,524,43,pale)
    text(57,704,"Next check    /    Compare both policies prospectively at the same review capacity.",10,teal,True)
    pdf.showPage()
    head(2,"Calibration and fault diagnostics")
    text(44,133,"01    /    PROBABILITY RELIABILITY",10,teal,True)
    cal=calibration_table(rows)
    table(152,[55,166,280,381,471],["Estimate","Mean risk","Observed","Brier","Log loss"],
        [[name,f"{r['Mean estimate']:.2%}",f"{r.Observed:.2%}",f"{r.Brier:.6f}",f"{r['Log loss']:.5f}"]
         for name,r in cal.iterrows()])
    para(285,"The sigmoid maps the incumbent score to risk using earlier predictions. It substantially improves on the raw weighted score, but barely improves on a constant development rate. Its narrow range understates the observed failure rate. Use score margins for the dual decision.")
    text(44,364,"02    /    VIRTUAL DEPOSITION CELL",10,teal,True)
    para(389,"Synthetic sensor responses share thermal, gas and plasma factors. A separate normal sample sets the 99th percentile residual limit. Each scenario reuses the same 500 observations with a different injected disturbance at amplitude 2.")
    table(445,[55,208,279,366,451],["Scenario","Trials","Signals","Flag rate","Peak residual"],
        [[name,int(r.Trials),int(r.Flags),f"{r['Flag rate']:.1%}",r["Peak residual"]] for name,r in simulation.iterrows()])
    text(44,607,"Interpreting the residuals",15,ink,True)
    para(632,"The residual monitor catches a pressure offset more often than a gradual thermal drift. Correlated changes can follow the learned subspace. Review both residual energy (Q) and variation within that subspace (T²). Measured contributions identify investigation leads only. Synthetic channel names have no mapping to the anonymous SECOM signals.")
    pdf.showPage()
    pdf.save()
    return stream.getvalue()
