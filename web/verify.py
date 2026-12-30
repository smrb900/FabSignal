"""Check the JS calculations against the full Python engine. Requires Node.js."""
import subprocess
import numpy as np
from build import dataset, HERE, pd, json, load
from fabsignal.doe_analysis import analyze
from fabsignal.phase2 import trace

data = dataset()
source = (HERE / "app.js").read_text()
script = source[source.index("const sum="):source.index("function overview")]+source[source.index("function trace"):source.index("function spc")]+source[source.index("function analyze"):source.index("function doe")]
values = [15,12,13,16,11,14,15,13,16,19,20,18,16,17,19]
script += """
const d=JSON.parse(require('fs').readFileSync(0,'utf8')), D=d.data;
console.log(JSON.stringify([D.plans.map((p,i)=>analyze(p,d.values,i)),
  [0,1,2].map(i=>trace('S001',i)),
  D.hold.map(m=>D.pred.filter(r=>r[m.Method]>=m.Cutoff).map(r=>r.record))]))
"""
plans,traces,alerts=json.loads(subprocess.check_output(["node","-e",script],input=json.dumps(dict(data=data,values=values)).encode()))
for i, p in enumerate(plans):
    from fabsignal.doe import schedules
    df=schedules()[i].runs.assign(measure=values)
    result=analyze(df,"measure")
    np.testing.assert_allclose([p["F"],p["p"],p["half"]],[result.anova.F[0],result.anova.p[0],result.summary["95% upper"].iloc[0]-result.summary.Mean.iloc[0]])
s=load()[0].S001
for records,method in zip(traces,["Individuals","EWMA","CUSUM"]):
    ref=trace(s.iloc[:940],s.iloc[940:],method)
    for row,expected in zip(records,ref.values):
        if row is None:
            assert pd.isna(expected[0])
        else:
            np.testing.assert_allclose([row["state"],row["low"],row["high"]],expected[[0,2,3]].astype(float))
            assert row["alarm"]==expected[4]
for m,ids in zip(data["hold"],alerts):
    assert ids==[r["record"] for r in data["pred"] if r[m["Method"]+" alert"]]
assert all(r["Signal"] in data["signals"] for r in data["pred"])
print("Verified both DOE designs, three control charts and all three holdout alert lists.")

