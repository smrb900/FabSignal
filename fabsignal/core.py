"""Reproducible retrospective screening on the fixed UCI SECOM release."""
import hashlib
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
URL = "https://archive.ics.uci.edu/static/public/179/secom.zip"
SHA = "eea568baf3c2229096d7d294cf0b096b5502bd96d92c0b80a65b84714059be8e"


def load(path=ROOT / "data/secom.zip"):
    if path.exists():
        raw = path.read_bytes()
    else:
        with urlopen(URL, timeout=45) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Unexpected SECOM checksum. Verify UCI release before proceeding.")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    with ZipFile(BytesIO(raw)) as archive:
        x = pd.read_csv(archive.open("secom.data"), header=None, sep=" ", dtype=float)
        meta = pd.read_csv(archive.open("secom_labels.data"), sep=" ", names=["fail", "time"])
    if x.shape != (1567, 590) or len(meta) != len(x) or set(meta.fail) != {-1, 1}:
        raise ValueError("Unexpected SECOM schema")
    x.columns = [f"S{i:03}" for i in range(1, 591)]
    meta["time"] = pd.to_datetime(meta.time, format="%d/%m/%Y %H:%M:%S")
    meta["fail"] = (meta.fail == 1).astype(int)
    meta["record"] = meta.index + 1
    meta = meta.sort_values("time", kind="stable")
    return x.loc[meta.index].reset_index(drop=True), meta.reset_index(drop=True)


def partitions(times):
    if times.isna().any() or not times.is_monotonic_increasing:
        raise ValueError("Expected ordered test times")
    a, b = [int(times.searchsorted(times.iloc[int(len(times)*q)])) for q in (.6, .8)]
    if not 0 < a < b < len(times):
        raise ValueError("Insufficient distinct time groups")
    return slice(0, a), slice(a, b), slice(b, len(times))


def limits(series):
    center = series.mean()
    sigma = series.diff().abs().mean() / 1.128
    if not np.isfinite(sigma) or sigma <= 0:
        raise ValueError("No usable adjacent variation")
    return center - 3*sigma, center, center + 3*sigma


def threshold(y, scores):
    precision, recall, candidates = precision_recall_curve(y, scores)
    f2 = 5*precision*recall / np.maximum(4*precision + recall, 1e-15)
    return float(candidates[np.argmax(f2[:-1])])


def metrics(y, scores, cutoff):
    tn, fp, fn, tp = confusion_matrix(y, scores >= cutoff, labels=[0, 1]).ravel()
    return dict(AP=average_precision_score(y, scores), Precision=tp/max(tp+fp, 1),
                Recall=tp/max(tp+fn, 1), TP=tp, FP=fp, FN=fn, TN=tn)


def preprocess(train):
    keep = train.columns[train.isna().mean() <= .5]
    pipe = make_pipeline(SimpleImputer(strategy="median"), VarianceThreshold(), StandardScaler())
    return keep, pipe.fit(train[keep])


def analyze(x, meta):
    train, valid, test = partitions(meta.time)
    y = meta.fail
    keep, pipe = preprocess(x.iloc[train])
    z = pipe.transform(x[keep])
    names = pipe.get_feature_names_out()
    linear = LogisticRegression(alpha=10, max_iter=2000, class_weight="balanced")
    forest = RandomForestClassifier(n_estimators=300, min_samples_leaf=3,
                                    class_weight="balanced_subsample", random_state=42)
    scores = {"Prevalence": np.full(len(x), y.iloc[train].mean())}
    for name, model in [("Logistic", linear), ("Forest", forest)]:
        model.fit(z[train], y.iloc[train])
        scores[name] = model.predict_proba(z)[:, 1]
    iso = IsolationForest(n_estimators=200, random_state=42).fit(z[train])
    scores["Isolation"] = -iso.score_samples(z)
    rows = {}
    for name, s in scores.items():
        # A fixed novelty budget for Isolation, all-positive reference for prevalence.
        cutoff = (np.quantile(s[train], .95) if name == "Isolation" else
                  0.0 if name == "Prevalence" else threshold(y.iloc[valid], s[valid]))
        rows[name] = {"Validation AP": average_precision_score(y.iloc[valid], s[valid]),
                      "Cutoff": cutoff, **metrics(y.iloc[test], s[test], cutoff)}
    weights = pd.Series(linear.coef_[0], index=names, name="Coefficient")
    return pd.DataFrame(rows).T, pd.DataFrame(scores), weights.sort_values(key=abs, ascending=False)


def profile(x):
    return pd.DataFrame({"Missing %": x.isna().mean()*100, "Distinct": x.nunique(),
                         "Mean": x.mean(), "SD": x.std(), "Min": x.min(), "Max": x.max()})


def report(x, meta, results, weights):
    parts = partitions(meta.time)
    lines = ["# FabSignal / SECOM screening audit", "",
             f"{len(x)} records · {x.shape[1]} signals · {meta.fail.sum()} failures · "
             f"{1-meta.fail.mean():.2%} observed pass rate",
             f"\n{x.isna().sum().sum()} missing readings · {sum(x.nunique() <= 1)} constant or empty signals · "
             f"{x.duplicated().sum()} repeated measurement vectors · {len(weights)} model inputs",
             "\n## Chronological partitions\n"]
    for label, sl in zip(["Train", "Validation", "Test"], parts):
        group = meta.iloc[sl]
        lines.append(f"- {label} ({group.time.min()} to {group.time.max()}) "
                     f"— {group.fail.sum()} failures / {len(group)} ({group.fail.mean():.2%})")
    lines += ["\n## Held-out performance\n", "AP is non-interpolated PR-AUC (average precision). "
              "Only validation AP refers to earlier data. Supervised cutoffs maximize validation F2.",
              "\n```", results.to_string(float_format=lambda n: f"{n:.5f}"), "```",
              "\n## Largest absolute standardized logistic coefficients\n",
              "```", weights.head(10).round(4).to_string(), "```",
              "\nAssociations depend on correlated inputs and missingness. No physical causes are identified. "
              "Measurement availability before test and lot independence are unknown. "
              "Isolation flags use a training 95th percentile. Scores are uncalibrated.",
              f"\n[McCann & Johnston, UCI SECOM](https://doi.org/10.24432/C54305) · CC BY 4.0 · SHA-256 {SHA}"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    x, meta = load()
    results, scores, weights = analyze(x, meta)
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    profile(x).to_csv(out / "signals.csv", index_label="Signal")
    results.to_csv(out / "metrics.csv", index_label="Method")
    summary = report(x, meta, results, weights)
    (out / "audit.md").write_text(summary)
    print(summary)
