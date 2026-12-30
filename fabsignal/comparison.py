"""E01. Paired chronological comparison of process and failure screening."""
import argparse
import json
import platform
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from .core import ROOT, SHA, load, metrics, partitions, preprocess
from .phase2 import TARGET


def reference(train):
    cols, pipe = preprocess(train)
    observed = train[pipe.get_feature_names_out()]
    # No imputed readings or pairs spanning missing observations in the chart.
    table = pd.DataFrame({"Mean": observed.mean(), "Sigma": observed.diff().abs().mean()/1.128,
                          "Coverage": observed.notna().mean(), "Median": observed.median()})
    table = table.loc[np.isfinite(table.Sigma) & table.Sigma.gt(0)]
    if table.empty:
        raise ValueError("No signals have usable adjacent variation")
    indices = pd.Index(pipe.get_feature_names_out()).get_indexer(table.index)
    return cols, pipe, indices, table


def individuals(table, x):
    raw = x[table.index]
    z = ((raw-table.Mean)/table.Sigma).abs()
    if not np.isfinite(z.max(axis=1)).all():
        raise ValueError("Unscorable record. Review missing or invalid readings.")
    return pd.DataFrame({"Individuals":z.max(axis=1), "Signal":z.idxmax(axis=1),
                         "Observed":raw.count(axis=1)},index=x.index)


def choose(y, scores):
    """Highest inclusive cutoff retaining ceil(0.82 * failures), including ties."""
    if not y.index.equals(scores.index) or not y.eq(1).any() or not np.isfinite(scores).all():
        raise ValueError("Need aligned finite scores and at least one validation failure")
    positive = scores[y.eq(1)].sort_values(ascending=False)
    return float(positive.iloc[int(np.ceil(TARGET*len(positive)))-1])


def audit(y, scores, cutoffs):
    results = {}
    for name, cutoff in cutoffs.items():
        r = metrics(y, scores[name], cutoff)
        results[name] = dict(Cutoff=cutoff, **r, Alerts=r["TP"]+r["FP"],
                             FPR=r["FP"]/max(r["TN"]+r["FP"],1),
                             MeetsFloor=r["Recall"]>=TARGET)
    return pd.DataFrame(results).T.infer_objects()


def fit_methods(train,y):
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.utils.class_weight import compute_sample_weight
    cols,pipe,idx,table = reference(train)
    def transform(x):
        return pipe.transform(x[cols])[:,idx]
    a = transform(train)
    linear = LogisticRegression(alpha=1000,class_weight="balanced",max_iter=2000).fit(a,y)
    tree = GradientBoostingClassifier(n_estimators=100,max_depth=2,learning_rate=.04,
                  min_samples_leaf=20,max_features="sqrt",random_state=42)
    tree.fit(a,y,sample_weight=compute_sample_weight("balanced",y))
    def score(x):
        b = transform(x)
        result = individuals(table,x)
        result["Logistic"] = linear.predict_proba(b)[:,1]
        result["Boosting"] = tree.predict_proba(b)[:,1]
        return result
    return table, score


def compare(x,m):
    if not x.index.equals(m.index):
        raise ValueError("Misaligned records")
    train,valid,test = partitions(m.time)
    table, score = fit_methods(x.iloc[train],m.fail.iloc[train])
    validation = score(x.iloc[valid])
    cuts = {name:choose(m.fail.iloc[valid],validation[name])
            for name in ("Individuals","Logistic","Boosting")}
    development = audit(m.fail.iloc[valid],validation,cuts)
    def review(meta, frame):
        result = meta.join(frame)
        for name,t in cuts.items():
            result[name+" alert"] = result[name].ge(t)
        result["Above 3 sigma"] = result.Individuals.gt(3)
        return result
    # Only after thresholds are fixed may the final period be scored.
    final = score(x.iloc[test])
    evaluated = audit(m.fail.iloc[test],final,cuts)
    conventional = audit(m.fail.iloc[test],final,{"Individuals":np.nextafter(3.,np.inf)})
    conventional.index = ["Fixed 3 sigma (strict)"]
    return {"training_signals":table, "validation":development, "holdout":evaluated,
            "chart_reference":conventional, "validation_rows":review(m.iloc[valid],validation),
            "predictions":review(m.iloc[test],final)}


def save(folder):
    x,m = load()
    with threadpool_limits(limits=1):
        tables = compare(x,m)
    info = dict(dataset_sha256=SHA,python=platform.python_version(),sklearn=sklearn.__version__,
                pandas=pd.__version__,numpy=np.__version__,seed=42,recall_floor=TARGET,
                code={f:sha256(Path(__file__).with_name(f).read_bytes()).hexdigest()
                      for f in ["comparison.py","core.py","phase2.py"]},
                splits=[dict(n=len(m.iloc[s]),begin=str(m.time.iloc[s].min()),
                             end=str(m.time.iloc[s].max())) for s in partitions(m.time)])
    folder.mkdir(parents=True,exist_ok=False)
    for key,frame in tables.items():
        frame.to_csv(folder/f"{key}.csv",index_label="Signal" if key=="training_signals" else "Method",
                     index="record" not in frame)
    (folder/"manifest.json").write_text(json.dumps(info,indent=2)+"\n")
    print(tables["holdout"].to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True,help="New directory for this run")
    save(parser.parse_args().out)
