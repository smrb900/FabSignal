"""Chronological process monitoring and recall-constrained screening."""
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from scipy.special import expit
from .core import limits, metrics, partitions, preprocess, ROOT, load, analyze

TARGET = .82


def trace(reference, readings, kind, smoothing=.2, k=.5, h=5.):
    """State starts at the end of training. Missing rows do not update it."""
    if not 0 < smoothing <= 1 or k < 0 or h <= 0:
        raise ValueError("Invalid monitoring parameters")
    if kind not in ("Individuals", "EWMA", "CUSUM"):
        raise ValueError(kind)
    _, mu, upper = limits(reference)
    sigma = (upper - mu)/3
    state = mu
    pos = neg = count = 0
    rows = []
    for value in readings:
        if pd.isna(value):
            rows.append([np.nan]*4 + [False])
            continue
        count += 1
        if kind == "CUSUM":
            z = (value-mu)/sigma
            pos = max(0, pos+z-k)
            neg = min(0, neg+z+k)
            alarm = pos > h or neg < -h
            rows.append([pos, neg, -h, h, alarm])
            if alarm:
                pos = neg = 0
        else:
            weight = smoothing if kind == "EWMA" else 1.
            state = weight*value + (1-weight)*state
            width = 3*sigma*np.sqrt(weight/(2-weight)*(1-(1-weight)**(2*count)))
            rows.append([state, np.nan, mu-width, mu+width, abs(state-mu)>width])
    return pd.DataFrame(rows, index=readings.index,
                        columns=["Statistic","Lower sum","LCL","UCL","Alarm"])


def pca_monitor(x, train):
    cols, pipe = preprocess(x.iloc[train])
    z = pipe.transform(x[cols])
    pca = PCA(n_components=.8, svd_solver="full").fit(z[train])
    t = pca.transform(z)
    values = pd.DataFrame({"T²": (t**2/pca.explained_variance_).sum(axis=1),
                           "Q": ((z-pca.inverse_transform(t))**2).sum(axis=1)})
    return values, values.iloc[train].quantile(.99), pca.n_components_


def fit_window(history, labels, future):
    cols, pipe = preprocess(history)
    a, b = pipe.transform(history[cols]), pipe.transform(future[cols])
    forest = RandomForestClassifier(n_estimators=300, min_samples_leaf=3,
                                    class_weight="balanced_subsample", random_state=42)
    f = forest.fit(a, labels).predict_proba(b)[:, 1]
    model = LogisticRegression(alpha=1000, class_weight="balanced", max_iter=2000)
    model.fit(a, labels)
    l = model.predict_proba(b)[:, 1]
    # Exact interventional linear SHAP in log odds with empirical training background.
    contributions = pd.DataFrame((b-a.mean(axis=0))*model.coef_[0],
                                 columns=pipe.get_feature_names_out(), index=future.index)
    base = float(model.decision_function(a).mean())
    np.testing.assert_allclose(expit(base + contributions.sum(axis=1)), l, atol=1e-9)
    # Combine on log-odds scale with prior correction for balanced logistic.
    prior = labels.mean()
    odds = l/(1-l)*prior/(1-prior)
    return pd.DataFrame({"Shrinkage": l, "Forest": f, "Blend": (odds/(1+odds)+f)/2},
                        index=future.index), contributions, base


def choose(y, scores, target=TARGET):
    """Largest feasible threshold for each model minimizes FP under a recall constraint."""
    if not 0 < target <= 1 or not y.sum():
        raise ValueError("Need failures and a valid recall floor")
    rows = []
    for name, s in scores.items():
        cutoff = np.sort(s[y.eq(1)])[::-1][int(np.ceil(target*y.sum()))-1]
        rows.append(dict(Model=name, Cutoff=cutoff, **metrics(y, s, cutoff)))
    return pd.DataFrame(rows).set_index("Model").sort_values(["FP","TP"], ascending=[True, False])


def screen(x, m):
    train, valid, test = partitions(m.time)
    bounds = [int(m.time.searchsorted(m.time.iloc[int(len(m)*q)]))
              for q in (.4,.5,.6,.7,.8)]
    blocks, ranks, fold_rows = [], [], []
    for start, stop in zip(bounds, bounds[1:]):
        block, phi, _ = fit_window(x.iloc[:start], m.fail.iloc[:start], x.iloc[start:stop])
        blocks.append(block)
        ranks.append(phi.abs().mean().rank(ascending=False))
    oof = pd.concat(blocks)
    comparison = choose(m.fail.loc[oof.index], oof)
    winner = comparison.index[0]
    cutoff = comparison.iloc[0].Cutoff
    for block in blocks:
        labels = m.fail.loc[block.index]
        fold_rows.append(dict(Start=m.time.loc[block.index[0]], N=len(block),
                              Failures=int(labels.sum()), **metrics(labels, block[winner], cutoff)))
    # Most recent fold trained on 70%, so refit through the validation endpoint.
    final, phi, base = fit_window(x.iloc[:test.start], m.fail.iloc[:test.start], x.iloc[test])
    held = metrics(m.fail.iloc[test], final[winner], cutoff)
    rank = pd.concat(ranks, axis=1)
    stability = pd.DataFrame({"Top 10 folds": (rank<=10).sum(axis=1),
                              "Folds available": rank.count(axis=1), "Median rank": rank.median(axis=1)})
    stability = stability.sort_values(["Top 10 folds","Median rank"], ascending=[False,True])
    return comparison, pd.DataFrame(fold_rows), held, final[winner], phi, base, stability


def evaluation(baseline, result):
    old = baseline.loc["Logistic", list(result)].to_dict()
    table = pd.DataFrame([old, result], index=["Original", "Rolling selection"])
    table["FPR"] = table.FP / (table.FP + table.TN)
    for col in ("TP", "FP", "FN", "TN"):
        table[col] = table[col].astype(int)
    return table


def summary(baseline, analysis, pca, x, m):
    comparison, folds, held, _, _, _, stability = analysis
    values, bounds, components = pca
    train, valid, test = partitions(m.time)
    table = evaluation(baseline, held)
    old, new = table.iloc[0], table.iloc[1]
    def block(frame):
        return "\n```\n" + frame.to_string(float_format=lambda v: f"{v:.5f}") + "\n```\n"
    alarms = {kind:int(trace(x.S001.iloc[train], x.S001.iloc[valid.start:], kind)
                       .loc[test.start:, "Alarm"].sum()) for kind in ("Individuals","EWMA","CUSUM")}
    return "\n".join([
        "# FabSignal · Engineering shift review", "",
        f"Selected {comparison.index[0]} at {comparison.iloc[0].Cutoff:.8f} with a pooled recall floor of {TARGET:.0%}.",
        f"\nFalse alarms changed by {new.FP-old.FP:+.0f} and misses by {new.FN-old.FN:+.0f}. "
        f"False-positive rate moved from {old.FPR:.2%} to {new.FPR:.2%} of passing tests.",
        "\n## Previously reviewed final period", block(table),
        "AP is average precision. The baseline used 940 training records and the new fit used 1,253. "
        "This comparison includes both training and policy changes. Only 17 failures were available. "
        "Revalidate on new lots before considering deployment.",
        "\n## Development comparison", block(comparison),
        "Four expanding time windows. The cutoff was chosen on pooled earlier predictions. "
        "Individual windows can fall below the target. These are tuning diagnostics.", block(folds),
        "## Monitoring on final records",
        f"S001 flagged readings with default settings — {alarms['Individuals']} individuals, "
        f"{alarms['EWMA']} EWMA, {alarms['CUSUM']} CUSUM. "
        f"PCA retained {components} components. T² exceeded its limit on "
        f"{int((values['T²'].iloc[test]>bounds['T²']).sum())} records and Q on "
        f"{int((values.Q.iloc[test]>bounds.Q).sum())}. "
        "No process-shift ground truth is available. These counts do not measure classifier false alarms.",
        "\n## Logistic attribution stability", block(stability.head(10)),
        "Ranks use mean absolute interventional linear SHAP on each forward block. "
        "Correlated signals may exchange rank. No causal conclusions follow.",
        "\n[UCI SECOM](https://doi.org/10.24432/C54305) · McCann and Johnston · CC BY 4.0\n"])


if __name__ == "__main__":
    x, m = load()
    baseline, _, _ = analyze(x, m)
    analysis = screen(x, m)
    pca = pca_monitor(x, partitions(m.time)[0])
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    for name, frame in {"comparison": evaluation(baseline, analysis[2]), "rolling": analysis[1],
                        "candidates": analysis[0], "stability": analysis[-1]}.items():
        frame.to_csv(out / f"{name}.csv")
    (out / "engineering.md").write_text(summary(baseline, analysis, pca, x, m))
