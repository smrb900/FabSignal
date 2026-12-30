"""Nested temporal validation. All fitted parameters come from past rows only."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits

from .core import load, partitions, preprocess, ROOT
from .phase2 import TARGET
from .phase4 import design, margins, prune

OUT = ROOT / "reports/phase5"
POLICIES = ("Reference", "Challenger", "Recall first")


def fit(x, y):
    cols, pipe = preprocess(x)
    z = pipe.transform(x[cols])
    names = pipe.get_feature_names_out()
    selected, _ = prune(z, names)
    # Cap outlier leverage. Penalize unstable signals without looking at future batches.
    clipped = np.clip(z, -3., 3.)
    means = np.stack([block.mean(axis=0) for block in np.array_split(clipped,4)])
    scale = 1 / np.sqrt(1 + 16 * means.var(axis=0))
    def train(a):
        model = LogisticRegression(alpha=1000, class_weight="balanced", max_iter=2000)
        model.fit(a, y)
        return model.coef_[0], model.intercept_[0]
    a, ia = train(z)
    b, ib = train(z[:,selected])
    c, ic = train(clipped*scale)
    full = np.zeros_like(a)
    full[selected] = b
    medians = pd.Series(pipe[0].statistics_,index=cols).loc[names].to_numpy()
    return dict(names=np.asarray(names,dtype=str), medians=medians,
                center=pipe[-1].mean_, spread=pipe[-1].scale_, a=a, b=full, c=c*scale,
                intercept=np.array([ia,ib,ic]))


def raw(model, x):
    v = x[model["names"]].to_numpy(dtype=float)
    z = (np.where(np.isnan(v), model["medians"], v)-model["center"])/model["spread"]
    scores = np.column_stack([z@model["a"], z@model["b"], np.clip(z,-3.,3.)@model["c"]])
    return pd.DataFrame(scores+model["intercept"],index=x.index,
                        columns=["Incumbent","Pruned","Stable"])


def split(times, ratios):
    if times.isna().any() or not times.is_monotonic_increasing:
        raise ValueError("Test times must be ordered")
    return [int(times.searchsorted(times.iloc[int(len(times)*r)])) for r in ratios]+[len(times)]


def cutoff(times,start,hours):
    if hours<0:
        raise ValueError("Negative gap")
    return int(times.searchsorted(times.iloc[start]-pd.Timedelta(hours=hours)))


def freeze(x,m,hours=0):
    if not x.index.equals(m.index):
        raise ValueError("Misaligned measurements and labels")
    bounds=split(m.time,[.5,.625,.75,.875])
    blocks=[]
    for left,right in zip(bounds,bounds[1:]):
        stop=cutoff(m.time,left,hours)
        model=fit(x.iloc[:stop],m.fail.iloc[:stop])
        blocks.append(raw(model,x.iloc[left:right]))
    oof=pd.concat(blocks)
    y=m.fail.loc[oof.index]
    cuts=design(oof,y)
    caught=(margins(oof,cuts)>=0)&y.eq(1)
    guard=oof.Stable[caught].min()
    failures=np.sort(oof.mean(axis=1)[y.eq(1)])
    safe=failures[max(1,(len(failures)+1)//10)-1]
    return dict(**fit(x,m.fail), cuts=np.array([*cuts,guard,safe]))


def predict(model,x):
    scores=raw(model,x)
    base=margins(scores,model["cuts"][:2])
    candidate=np.minimum(base,scores.Stable-model["cuts"][2])
    return pd.DataFrame({"Reference":base,"Challenger":candidate,
                         "Recall first":scores.mean(axis=1)-model["cuts"][3]},index=x.index)


def evaluate(records):
    y=records.fail
    rows=[]
    for name in POLICIES:
        score=records[name]
        hit=score.ge(0)
        tp=int(y[hit].sum())
        fp=int(hit.sum()-tp)
        n=int(y.sum())
        rows.append(dict(Policy=name,Records=len(y),Failures=n,TP=tp,FP=fp,FN=n-tp,
                         TN=len(y)-n-fp,Recall=tp/n if n else np.nan,
                         Precision=tp/hit.sum() if hit.any() else np.nan,
                         FPR=fp/(len(y)-n) if len(y)>n else np.nan,
                         AP=average_precision_score(y,score) if n else np.nan))
    return pd.DataFrame(rows).set_index("Policy")


def replay(x,m,hours=0):
    bounds=split(m.time,[.5,.6,.7,.8,.9])
    results=[]
    for i,(left,right) in enumerate(zip(bounds,bounds[1:]),1):
        end=cutoff(m.time,left,hours)
        model=freeze(x.iloc[:end],m.iloc[:end],hours)
        test=m.iloc[left:right].copy()
        scores=predict(model,x.iloc[left:right])
        results.append(test.join(scores).assign(Window=i,Gap=hours,
                       TrainEnd=m.time.iloc[end-1],TrainN=end))
    return pd.concat(results)


def reproduce(x,m):
    test=partitions(m.time)[2]
    model=freeze(x.iloc[:test.start],m.iloc[:test.start])
    return m.iloc[test].join(predict(model,x.iloc[test])), model


def uncertainty(records,groups,draws=3000):
    """Resample independent units in pairs, retaining all their records."""
    codes,units=pd.factorize(groups)
    if len(units)<2 or (codes<0).any():
        raise ValueError("Need at least two groups")
    rng=np.random.default_rng(42)
    weights=rng.multinomial(len(units),np.ones(len(units))/len(units),size=draws)
    y=records.fail.to_numpy()
    def resample(values):
        return weights @ np.bincount(codes, weights=values)
    failures=resample(y)
    valid=(failures>0)
    result=[]
    for name in POLICIES:
        flags=(records[name]>=0).to_numpy().astype(int)
        delta=flags-(records.Reference>=0).to_numpy().astype(int)
        recall=resample(flags*y)[valid]/failures[valid]
        fp_change=resample(delta*(1-y))
        def ci(v):
            return np.quantile(v,[.025,.975]) if len(v) else [np.nan]*2
        lo,hi=ci(recall)
        flo,fhi=ci(fp_change)
        result.append(dict(Policy=name,RecallLow=lo,RecallHigh=hi,FPdelta=int(delta@(1-y)),
                           DeltaLow=flo,DeltaHigh=fhi,Groups=len(units),ValidDraws=int(valid.sum())))
    return pd.DataFrame(result).set_index("Policy")


def summarize(replay_rows):
    stats,windows=[],[]
    for hours,records in replay_rows.groupby("Gap"):
        table=evaluate(records).join(uncertainty(records,records.time.dt.date))
        stats.append(table.assign(Gap=hours))
        for w,block in records.groupby("Window"):
            windows.append(evaluate(block).assign(Window=w,Gap=hours,TrainN=block.TrainN.iloc[0],
                           TrainEnd=block.TrainEnd.iloc[0],Start=block.time.min(),End=block.time.max()))
    return pd.concat(stats).reset_index(),pd.concat(windows).reset_index()


def export():
    from .prospective import save_model
    x,m=load()
    with threadpool_limits(limits=1):
        rows=pd.concat([replay(x,m,h) for h in [0,24]])
        historical,model=reproduce(x,m)
    summary,windows=summarize(rows)
    OUT.mkdir(exist_ok=True,parents=True)
    for name,data in [("summary",summary),("windows",windows),("predictions",rows),
                      ("historical",evaluate(historical).reset_index())]:
        data.to_csv(OUT/f"{name}.csv",index=False)
    save_model(model,x,m,OUT)
    print(summary[["Policy","Gap","TP","FP","FN","Recall","RecallLow","RecallHigh"]].to_string(index=False))


if __name__=="__main__":
    export()
