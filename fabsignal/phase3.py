"""Fault patterns, incident review and chronological screening experiments."""
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.cluster import KMeans
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from threadpoolctl import threadpool_limits

from .core import ROOT, load, metrics, partitions, preprocess
from .phase2 import TARGET, choose, trace


def patterns(x, m):
    """Fit a detector and a pattern vocabulary on the first 60% only."""
    train, valid, _ = partitions(m.time)
    cols, pipe = preprocess(x.iloc[train])
    raw = pipe.transform(x[cols])
    z = raw.clip(-8, 8)
    names = pipe.get_feature_names_out()
    magnitude = np.abs(z)
    top = np.argsort(-np.abs(raw), axis=1, kind="stable")[:, :5]
    strength = np.take_along_axis(magnitude, top, axis=1).mean(axis=1)
    limit = np.quantile(strength[train], .95)
    alarm = strength > limit
    features = pd.DataFrame({"Peak": magnitude.max(axis=1), "Top five": strength,
                             "RMS": np.sqrt((z*z).mean(axis=1)),
                             "Beyond 3σ": (magnitude > 3).sum(axis=1),
                             "Mean z": z.mean(axis=1)})
    ref = features.iloc[train].loc[alarm[train]]
    scale = StandardScaler().fit(ref)
    with threadpool_limits(limits=1):
        model = KMeans(n_clusters=3, random_state=42, n_init=30).fit(scale.transform(ref))
        labels = model.predict(scale.transform(features))
    centers = pd.DataFrame(scale.inverse_transform(model.cluster_centers_), columns=features.columns)
    centers["Reference count"] = np.bincount(model.labels_, minlength=3)
    centers.index = [f"P{i+1}" for i in centers.index]
    events = m.copy()
    events["Strength"] = strength
    events["Pattern"] = np.where(alarm, centers.index.to_numpy()[labels], "Below limit")
    events["Signals"] = [", ".join(names[row]) for row in top]
    return events.iloc[valid.start:].copy(), centers, limit


def consolidate(events, gap=60):
    """Online assignment, independent clocks by pattern, retain original row IDs."""
    if gap < 0 or not events.time.is_monotonic_increasing:
        raise ValueError("Need ordered events and nonnegative gap")
    clocks, codes = {}, []
    seq = 0
    for row in events.itertuples():
        key, now = row.Pattern, row.time
        if key not in clocks or now-clocks[key][1] > pd.Timedelta(minutes=gap) or (
                now-clocks[key][0] >= pd.Timedelta(hours=4)):
            seq += 1
            clocks[key] = (now, now, f"I{seq:03}")
        start, _, code = clocks[key]
        clocks[key] = (start, now, code)
        codes.append(code)
    detail = events.assign(Incident=codes)
    summary = detail.groupby("Incident").agg(Pattern=("Pattern","first"), Start=("time","min"),
        End=("time","max"), Readings=("record","size"), Failures=("fail","sum"),
        Peak=("Strength","max"), Records=("record",lambda v: ", ".join(map(str,v))))
    return detail, summary


def interval(k, n):
    """Wilson 95% interval, descriptive under independence."""
    z = norm.ppf(.975)
    p = k/n
    center = p+z*z/(2*n)
    radius = z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))
    return (0. if k == 0 else (center-radius)/(1+z*z/n),
            1. if k == n else (center+radius)/(1+z*z/n))


def loss_table(events):
    rows = []
    for name, group in events.groupby("Pattern"):
        n, k = len(group), int(group.fail.sum())
        lo, hi = interval(k, n)
        signals = group.Signals.str.split(", ").explode().value_counts().head(3)
        rows.append(dict(Pattern=name, Records=n, Failures=k, Rate=k/n, Low=lo, High=hi,
                         Frequent=", ".join(f"{s} ({c})" for s,c in signals.items())))
    return pd.DataFrame(rows).set_index("Pattern").sort_values("Failures", ascending=False)


def predict_block(x, y, future):
    keep, pipe = preprocess(x)
    a, b = pipe.transform(x[keep]), pipe.transform(future[keep])

    def logistic(u, v, alpha=1000):
        model = LogisticRegression(alpha=alpha, class_weight="balanced", max_iter=2000)
        return model.fit(u, y).predict_proba(v)[:, 1]

    base = logistic(a, b)
    u, v = a.clip(-4,4), b.clip(-4,4)
    curved = logistic(np.c_[u, abs(u)], np.c_[v, abs(v)])
    boost = GradientBoostingClassifier(max_depth=2, n_estimators=100, learning_rate=.04,
                                       min_samples_leaf=20, max_features="sqrt", random_state=42)
    boost.fit(a, y, sample_weight=compute_sample_weight("balanced", y))
    tree = boost.predict_proba(b)[:, 1]
    scores = {"Phase 2":base, "Deviation":curved, "Boosting":tree, "Mixed": .5*base+.5*tree}
    # Columns are standardized with training statistics, so this ranks absolute
    # point-biserial correlations up to the same constant for all columns.
    order = np.argsort(-np.abs(a.T @ y.to_numpy()))
    for count in (20, 60, 150, 500):
        for alpha in (100, 1000, 5000):
            if count == 500 and alpha == 1000:
                continue
            pick = order[:count]
            scores[f"Top {count} · α {alpha}"] = logistic(a[:,pick], b[:,pick], alpha)
    return pd.DataFrame(scores, index=future.index)


def develop(x, m, boundaries):
    blocks = [predict_block(x.iloc[:a], m.fail.iloc[:a], x.iloc[a:b])
              for a,b in zip(boundaries,boundaries[1:])]
    scores = pd.concat(blocks)
    return choose(m.fail.loc[scores.index], scores, TARGET), scores


def benchmark(x, m):
    test = partitions(m.time)[2]
    bounds = [int(m.time.searchsorted(m.time.iloc[int(len(m)*q)])) for q in (.4,.5,.6,.7,.8)]
    development, oof = develop(x.iloc[:test.start], m.iloc[:test.start], bounds)
    candidate = development.drop("Phase 2").index[0]
    final = predict_block(x.iloc[:test.start], m.fail.iloc[:test.start], x.iloc[test])
    results = {}
    records = m.iloc[test].copy()
    for name in ["Phase 2", candidate]:
        cutoff = development.loc[name,"Cutoff"]
        results[name] = metrics(records.fail, final[name], cutoff)
        records[name] = final[name]
        records[name+" alert"] = final[name] >= cutoff
    results = pd.DataFrame(results).T
    results["FPR"] = results.FP/(results.FP+results.TN)
    policy = "Phase 2"  # Frozen incumbent. Evaluation labels never select a model.
    diagnostics = []
    for n in (64, 128):
        ranks = oof.iloc[:, :4].rolling(n, min_periods=1).rank(pct=True)
        ranks["Consensus"] = ranks.mean(axis=1)
        diagnostics.append(choose(m.fail.loc[oof.index], ranks).add_prefix(f"{n} · ", axis="index"))
    # Retain all baseline true positives in development, with a half-score
    # safety margin below the weakest confirmed boosted score.
    base_cut = development.loc["Phase 2", "Cutoff"]
    caught = (oof["Phase 2"] >= base_cut) & m.fail.loc[oof.index].eq(1)
    veto = .5 * oof.loc[caught, "Boosting"].min()
    def gate(frame):
        return np.minimum(frame["Phase 2"]/base_cut, frame["Boosting"]/veto)
    dev = metrics(m.fail.loc[oof.index], gate(oof), 1.)
    development.loc["Two-stage"] = {"Cutoff": 1., **dev}
    records["Two-stage"] = gate(final)
    records["Two-stage alert"] = records["Two-stage"] >= 1.
    check = metrics(records.fail, records["Two-stage"], 1.)
    results.loc["Two-stage"] = {**check, "FPR": check["FP"]/(check["FP"]+check["TN"])}
    return development, results, records, policy, pd.concat(diagnostics), veto


def batches(records, policy, minutes=30):
    """Queue grouping only. Each alert joins immediately, even at tied timestamps."""
    if minutes <= 0 or not records.time.is_monotonic_increasing:
        raise ValueError("Need positive duration and ordered times")
    rows = records.loc[records[policy+" alert"]].copy()
    codes, start, seq = [], None, 0
    for now in rows.time:
        if start is None or now-start >= pd.Timedelta(minutes=minutes):
            start, seq = now, seq+1
        codes.append(f"B{seq:03}")
    rows["Batch"] = codes
    queue = rows.groupby("Batch").agg(Start=("time","min"), End=("time","max"),
         Alerts=("record","size"), Failures=("fail","sum"),
         Records=("record",lambda v: ", ".join(map(str,v))))
    return rows, queue


def simulate(shift=1., runs=250, seed=42):
    """Paired, seeded runs with exactly unit reference sigma and zero center."""
    reference = pd.Series([-.564,.564])
    noise = np.random.default_rng(seed).normal(size=(runs,80))
    rows = []
    for kind in ("Individuals","EWMA","CUSUM"):
        for scenario, delta in [("Step", np.full(50,shift)),("Ramp", np.linspace(0,shift,50))]:
            delays, early = [], 0
            for trial in noise:
                y = trial.copy()
                y[30:] += delta
                flags = trace(reference,pd.Series(y),kind).Alarm.to_numpy()
                if flags[:30].any():
                    early += 1
                    continue
                hits = np.flatnonzero(flags[30:])
                if len(hits):
                    delays.append(hits[0]+1)
            rows.append(dict(Chart=kind, Shift=scenario, Early=early, Eligible=runs-early,
                             Detected=len(delays), Detection=len(delays)/max(1,runs-early),
                             Median=float(np.median(delays)) if delays else np.nan))
    return pd.DataFrame(rows)


def export():
    x,m = load()
    events, centers, limit = patterns(x,m)
    detail, incidents = consolidate(events[events.Pattern!="Below limit"])
    loss = loss_table(events)
    dev, results, records, policy, ranks, veto = benchmark(x,m)
    rows, queue = batches(records, policy)
    drift = simulate()
    folder = ROOT/"reports"/"phase3"
    folder.mkdir(exist_ok=True, parents=True)
    for name, frame in {"patterns":centers, "alarms":detail, "incidents":incidents,
                         "yield":loss, "development":dev, "screening":results,
                         "records":records, "rank_checks":ranks, "batches":queue,
                         "members":rows, "drift":drift}.items():
        frame.to_csv(folder/f"{name}.csv")
    def block(frame):
        return "\n```\n"+frame.to_string(float_format=lambda v:f"{v:.5f}")+"\n```\n"
    score = results.loc[policy]
    low, high = interval(score.TP, score.TP+score.FN)
    report = [
        "# FabSignal · Fault patterns and alert workload",
        f"\nRetained {policy}. It flagged {len(rows)} of {len(records)} final records, "
        f"including {score.TP:.0f} of {score.TP+score.FN:.0f} failures. "
        f"Recall {score.Recall:.2%} (descriptive Wilson 95% interval {low:.1%}–{high:.1%}).",
        f"\n{score.FP:.0f} passing records were flagged. The 30-minute queue contains "
        f"{len(queue)} batches, {queue.Failures.eq(0).sum()} with only passing records. "
        "Every member still needs review. Batching never changes a classification.",
        "\n## Previously reviewed final period", block(results),
        "AP is average precision. Thresholds came from four earlier windows. "
        f"The second-stage boosted cutoff was {veto:.6f}. "
        "These exploratory comparisons reuse the final period. Future performance remains unknown.",
        "\n## Process monitoring across validation and test",
        f"{len(events)} records, {len(detail)} readings above {limit:.4f}, {len(incidents)} incidents. "
        "Same-pattern events group within 60 minutes with a four-hour maximum duration. "
        "Cluster names describe statistical patterns only.",block(centers),block(loss),
        "Low and High are descriptive Wilson 95% limits for failure rates. Frequent signals "
        "are the most common top-five absolute deviations. Groups can be small and serially dependent.",
        "\n## Synthetic detection benchmark",block(drift),
        "250 runs per scenario with 30 independent standard normal readings followed by 50 "
        "readings with a +1σ step or linear ramp to +1σ. Early signals exclude a run. "
        "Median counts post-change readings among detected runs only.",
        "\n[UCI SECOM](https://doi.org/10.24432/C54305) · McCann and Johnston · CC BY 4.0"]
    (folder/"review.md").write_text("\n".join(report)+"\n")


if __name__ == "__main__":
    export()
