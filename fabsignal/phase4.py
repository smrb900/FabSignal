"""Retrospective calibration and decision analysis. No online policy updates."""
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from threadpoolctl import threadpool_limits

from .core import load, partitions, preprocess, metrics, ROOT
from .phase2 import TARGET
from .phase3 import interval

COST = 20
BUDGET = .80
LIMIT = .95


def prune(a, names, limit=LIMIT):
    """Greedy absolute Pearson filter. Preserve source order and audit every removal."""
    r = np.corrcoef(a, rowvar=False)
    keep, removed = [], []
    for j, name in enumerate(names):
        if keep:
            i = keep[np.argmax(abs(r[keep, j]))]
            if abs(r[i, j]) >= limit:
                removed.append((name, names[i], r[i,j]))
                continue
        keep.append(j)
    return keep, pd.DataFrame(removed, columns=["Excluded","Representative","Correlation"])


def fold(x, y, future):
    cols, pipe = preprocess(x)
    a, b = pipe.transform(x[cols]), pipe.transform(future[cols])
    indices, audit = prune(a, pipe.get_feature_names_out())
    out = {}
    for name, select in [("Incumbent",slice(None)),("Pruned",indices)]:
        model = LogisticRegression(alpha=1000, class_weight="balanced", max_iter=2000)
        model.fit(a[:,select], y)
        out[name] = model.decision_function(b[:,select])
    return pd.DataFrame(out,index=future.index), audit


def forward(x,m):
    bounds = [int(m.time.searchsorted(m.time.iloc[int(len(m)*q)])) for q in (.4,.5,.6,.7,.8)]
    blocks = [fold(x.iloc[:a],m.fail.iloc[:a],x.iloc[a:b])[0] for a,b in zip(bounds,bounds[1:])]
    return pd.concat(blocks)


def frontier(y, score):
    """One operating point per distinct score, ties enter together."""
    if y.sum() == 0 or not score.index.equals(y.index) or not np.isfinite(score).all():
        raise ValueError("Need aligned finite scores with failures")
    counts = y.groupby(score).agg(["sum","size"]).sort_index(ascending=False).cumsum()
    counts.index.name = "Threshold"
    return pd.DataFrame(dict(TP=counts["sum"], FP=counts["size"]-counts["sum"],
                  FN=y.sum()-counts["sum"], Recall=counts["sum"]/y.sum(),
                  Load=counts["size"]/len(y))).reset_index()


def select(points, cost=COST, budget=BUDGET):
    if cost <= 0 or not 0 < budget <= 1:
        raise ValueError("Invalid review budget or miss cost")
    feasible = points.loc[(points.Recall>=TARGET) & (points.Load<=budget)].copy()
    if feasible.empty:
        return None
    feasible["Cost"] = feasible.FP + cost*feasible.FN
    return feasible.sort_values(["Cost","FN","FP"]).iloc[0]


def sigmoid(score, y):
    # Platt-style regularized logistic recalibration of forward margins only.
    model = LogisticRegression(alpha=1, tol=1e-9).fit(score.to_numpy()[:,None], y)
    return float(model.intercept_[0]), float(model.coef_[0,0])


def design(oof,y):
    """Define a second check using only the earlier out-of-fold predictions."""
    ranking = frontier(y,oof.Incumbent)
    base = ranking.loc[ranking.Recall>=TARGET,"Threshold"].iloc[0]
    caught = y.eq(1) & oof.Incumbent.ge(base)
    guard = oof.Pruned[caught].min()
    return base, guard


def margins(raw, cuts):
    # Positive means both checks passed. Slide both offsets together for cost scenarios.
    return np.minimum(raw.Incumbent-cuts[0],raw.Pruned-cuts[1])


def experiment(x,m):
    test = partitions(m.time)[2]
    oof = forward(x,m)
    y = m.fail.loc[oof.index]
    cuts = design(oof,y)
    points = frontier(y,margins(oof,cuts))
    calibration = sigmoid(oof.Incumbent,y)
    final, audit = fold(x.iloc[:test.start],m.fail.iloc[:test.start],x.iloc[test])
    rows = m.iloc[test].copy()
    rows["Margin"] = margins(final,cuts)
    rows["Baseline"] = final.Incumbent.ge(cuts[0])
    rows["Baseline margin"] = final.Incumbent-cuts[0]
    rows["Raw"] = expit(final.Incumbent)
    rows["Calibrated"] = expit(calibration[0]+calibration[1]*final.Incumbent)
    rows["Constant"] = y.mean()
    rows["Pruned margin"] = final.Pruned
    return rows, points, audit, cuts, calibration


def compare(rows, points, cost=COST, budget=BUDGET):
    rule = select(points,cost,budget)
    cases = {"Phase 2": (rows["Baseline margin"], 0.)}
    if rule is not None:
        cases["Dual check"] = (rows.Margin,rule.Threshold)
    out = {}
    for name,(score, threshold) in cases.items():
        r = metrics(rows.fail,score,threshold)
        r.update(FPR=r["FP"]/(r["FP"]+r["TN"]), Cost=r["FP"]+cost*r["FN"],
                 Alerts=r["TP"]+r["FP"])
        out[name]=r
    return pd.DataFrame(out).T, rule


def calibration_table(rows):
    result = {}
    for col in ["Raw","Constant","Calibrated"]:
        p = rows[col]
        result[col] = {"Mean estimate":p.mean(), "Observed":rows.fail.mean(),
                       "Brier":brier_score_loss(rows.fail,p), "Log loss":log_loss(rows.fail,p)}
    return pd.DataFrame(result).T


def reliability(rows):
    bins = pd.qcut(rows.Calibrated, 5, duplicates="drop")
    summary = rows.groupby(bins,observed=True).agg(Estimate=("Calibrated","mean"),
        Failures=("fail","sum"), Records=("fail","size")).reset_index(drop=True)
    summary["Observed"]=summary.Failures/summary.Records
    summary[["Lower","Upper"]] = [interval(k,n) for k,n in zip(summary.Failures,summary.Records)]
    summary.index = [f"Q{i+1}" for i in range(len(summary))]
    return summary


def contributions(x,m):
    """Additive Q residuals and signed T² terms on the Phase 2 reference."""
    train = partitions(m.time)[0]
    cols, pipe = preprocess(x.iloc[train])
    names = pipe.get_feature_names_out()
    z = pipe.transform(x[cols])
    with threadpool_limits(limits=1):
        pca = PCA(n_components=.8,svd_solver="full").fit(z[train])
    scores = pca.transform(z)
    q = (z-pca.inverse_transform(scores))**2
    t = (z-pca.mean_)*((scores/pca.explained_variance_) @ pca.components_)
    np.testing.assert_allclose(t.sum(axis=1),(scores**2/pca.explained_variance_).sum(axis=1),rtol=1e-7)
    frames = {"Q":pd.DataFrame(q,columns=names), "T²":pd.DataFrame(t,columns=names)}
    limits = {key:frame.iloc[train].sum(axis=1).quantile(.99) for key,frame in frames.items()}
    return frames, limits


def virtual(amplitude=2., seed=42, n=500):
    """Stylized deposition cell. Latent factors and injections are in arbitrary units."""
    if amplitude < 0 or n < 1:
        raise ValueError("Invalid simulated fault or sample size")
    channels = ["Heater","Chuck","Pressure","Flow","Power","Bias","Thickness","Stress"]
    # Columns are thermal, gas delivery, and plasma factors.
    loadings = np.array([[1,0,0],[.9,0,0],[0,1,0],[0,.85,0],[0,0,1],[0,0,.9],
                         [.2,.6,.5],[-.55,.1,.6]])
    rng = np.random.default_rng(seed)
    def sample(size):
        return rng.normal(size=(size,3))@loadings.T + rng.normal(0,.2,(size,8))
    reference = sample(1500)
    model = PCA(n_components=3,svd_solver="full").fit(reference)
    def residuals(data):
        return (data-model.inverse_transform(model.transform(data)))**2
    limit = np.quantile(residuals(sample(1000)).sum(axis=1),.99)
    control = sample(n)
    rows, shares = [], {}
    for label,delta in [("Normal",np.zeros(8)),("Pressure offset",np.eye(8)[2]),
                        ("Flow restriction",np.array([0,0,-.3,-1,0,0,-.4,0])),
                        ("Thermal drift",np.linspace(0,1,n)[:,None]*np.array([1,.65,0,0,0,0,0,-.3]))]:
        errors = residuals(control+amplitude*delta)
        hit = errors.sum(axis=1)>limit
        shares[label]=errors.mean(axis=0)
        rows.append({"Scenario":label,"Trials":n,"Flags":int(hit.sum()),"Flag rate":hit.mean(),
                     "Peak residual":channels[np.argmax(shares[label])]})
    return pd.DataFrame(rows).set_index("Scenario"), pd.DataFrame(shares,index=channels),limit


def export():
    from .brief import build
    folder = ROOT/"reports"/"phase4"
    folder.mkdir(exist_ok=True, parents=True)
    x,m=load()
    rows, points, audit, cuts, params = experiment(x,m)
    comparison, rule = compare(rows,points)
    rows["Dual alert"] = rows.Margin >= rule.Threshold
    frames, limits = contributions(x,m)
    for key,frame in frames.items():
        subset = frame.loc[rows.index]
        rows[key] = subset.sum(axis=1)
        rows[key+" driver"] = subset.abs().idxmax(axis=1)
        rows[key+" signal"] = rows[key] > limits[key]
    simulation, profile, qlimit = virtual()
    spec=pd.Series({"Baseline cutoff":cuts[0],"Pruned cutoff":cuts[1],"Offset":rule.Threshold,
                    "Calibration intercept":params[0],"Calibration slope":params[1],
                    "Miss cost":COST,"Development budget":BUDGET,"Virtual limit":qlimit,
                    "Q limit":limits["Q"],"T2 limit":limits["T²"]})
    for name,table in {"comparison":comparison,"records":rows,"calibration":calibration_table(rows),
                       "reliability":reliability(rows),"development":points,"correlations":audit,
                       "virtual":simulation,"residuals":profile,"parameters":spec}.items():
        table.to_csv(folder/f"{name}.csv")
    (folder/"FabSignal.pdf").write_bytes(build(rows,points,audit,simulation))
    print(comparison.to_string())


if __name__ == "__main__":
    export()
