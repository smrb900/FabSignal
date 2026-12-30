"""Build a portable, network-independent FabSignal dashboard from public results."""
import argparse
import json
from pathlib import Path
import sys

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from fabsignal.core import load, limits, partitions
from fabsignal.doe import schedules


def dataset():
    x, meta = load()
    train, validation, test = partitions(meta.time)
    assert tuple(len(meta.iloc[s]) for s in (train, validation, test)) == (940, 313, 314)
    def read(path):
        return pd.read_csv(ROOT / (path + ".csv"))

    e = "experiments/E01/"
    pred = read(e + "predictions")
    assert list(pred.record) == list(meta.iloc[test].record)
    refs = {}
    for name in read(e + "training_signals").Signal:
        try:
            low, mean, high = limits(x[name].iloc[train])
        except ValueError:
            continue
        refs[name] = [mean, (high - mean) / 3, json.loads(x[name].iloc[940:].to_json(orient="values"))]
    daily = meta.groupby(meta.time.dt.strftime("%Y-%m-%d")).fail.agg(["size","sum"]).reset_index()
    return dict(daily=daily.values.tolist(), signals=refs,
                times=meta.iloc[940:].time.astype(str).tolist(),
                records=meta.iloc[940:].record.tolist(),
                hold=read(e+"holdout").to_dict("records"), pred=pred.to_dict("records"),
                phases=read("reports/phase5/summary").to_dict("records"),
                alarms=read("reports/phase3/alarms").to_dict("records"),
                cost=read("reports/phase4/records").to_dict("records"),
                plans=[p.runs[["Run","Period","Wafer","Temperature °C"]].values.tolist()
                       for p in schedules()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    dest = parser.parse_args().output
    payload = json.dumps(dataset(), allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    html = (HERE / "template.html").read_text().replace("/*DATA*/", payload)
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_text(html.replace("/*APP*/", (HERE / "app.js").read_text()))

