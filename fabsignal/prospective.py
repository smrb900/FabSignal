"""Local prospective scoring, with measurements and outcomes kept separate."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json

import numpy as np
import pandas as pd

from .core import load, SHA
from .phase5 import OUT, POLICIES, evaluate, predict, uncertainty


def digest(data):
    return sha256(data).hexdigest()


def save_model(model,x,m,folder):
    path=folder/"frozen.npz"
    np.savez_compressed(path,**model)
    spec=dict(schema=list(x.columns),data_sha256=SHA,latest=str(m.time.max()),
              model_sha256=digest(path.read_bytes()),policies=list(POLICIES),version=1)
    (folder/"manifest.json").write_text(json.dumps(spec,indent=2)+"\n")
    pd.DataFrame(columns=["record","lot","time",*x.columns]).to_csv(folder/"measurements-template.csv",index=False)
    pd.DataFrame(columns=["record","fail"]).to_csv(folder/"outcomes-template.csv",index=False)


def restore(folder=OUT):
    spec=json.loads((folder/"manifest.json").read_text())
    data=(folder/"frozen.npz").read_bytes()
    if (digest(data)!=spec["model_sha256"] or spec["data_sha256"]!=SHA or
            spec["version"]!=1 or spec["policies"]!=list(POLICIES)):
        raise ValueError("Frozen model or version mismatch")
    with np.load(BytesIO(data),allow_pickle=False) as file:
        model=dict(file)
    return model,spec


def read(data,columns):
    df=pd.read_csv(BytesIO(data),dtype={"record":str,"lot":str})
    if df.empty or list(df.columns)!=columns:
        raise ValueError("Expected nonempty data in exact template order")
    if df.record.fillna("").str.strip().eq("").any() or df.record.duplicated().any():
        raise ValueError("Need distinct record IDs")
    return df


def validate(batch,x,latest):
    if batch.lot.fillna("").str.strip().eq("").any() or batch.lot.nunique()<2:
        raise ValueError("Provide at least two identified lots")
    times=pd.to_datetime(batch.time,format="%Y-%m-%d %H:%M:%S")
    if times.isna().any() or not times.is_monotonic_increasing or times.min()<=pd.Timestamp(latest):
        raise ValueError("Records must be ordered and postdate the SECOM archive")
    v=batch[x.columns].astype(float)
    if np.isinf(v.to_numpy()).any() or v.isna().all(axis=1).any():
        raise ValueError("Infinite or entirely missing observation")
    # Compare measurement vectors independently of source IDs, times and labels.
    combined=pd.concat([x,v],ignore_index=True)
    if combined.duplicated().iloc[len(x):].any():
        raise ValueError("Repeated measurement vector in archive or batch")
    return v


def score(path,folder,model_dir=OUT):
    model,spec=restore(model_dir)
    data=path.read_bytes()
    batch=read(data,["record","lot","time",*spec["schema"]])
    x,m=load()
    if spec["schema"]!=list(x.columns) or spec["latest"]!=str(m.time.max()):
        raise ValueError("Incompatible manifest")
    signals=validate(batch,x,spec["latest"])
    if signals[model["names"]].isna().all(axis=1).any():
        raise ValueError("All model inputs missing")
    result=batch[["record","lot","time"]].join(predict(model,signals))
    encoded=result.to_csv(index=False).encode()
    receipt=dict(input_sha256=digest(data),predictions_sha256=digest(encoded),
                 model_sha256=spec["model_sha256"],scored_utc=pd.Timestamp.now(tz="UTC").isoformat())
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"scores.csv").write_bytes(encoded)
    (folder/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")


def assess(path,folder,model_dir=OUT):
    _,spec=restore(model_dir)
    receipt=json.loads((folder/"receipt.json").read_text())
    data=(folder/"scores.csv").read_bytes()
    if receipt["model_sha256"]!=spec["model_sha256"] or digest(data)!=receipt["predictions_sha256"]:
        raise ValueError("Scores or model changed after prediction")
    rows=read(data,["record","lot","time",*POLICIES])
    outcome=read(path.read_bytes(),["record","fail"])
    if set(outcome.fail)!={0,1} or set(rows.record)!=set(outcome.record):
        raise ValueError("Need both classes and exactly matching outcome IDs")
    joined=rows.merge(outcome,on="record",validate="one_to_one")
    result=evaluate(joined).join(uncertainty(joined,joined.lot))
    result["Meets observed targets"]=(result.Recall>=.82)&(result.FPdelta<0)
    result.to_csv(folder/"evaluation.csv",mode="x")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["score","assess"])
    parser.add_argument("csv",type=Path)
    parser.add_argument("run",type=Path)
    args=parser.parse_args()
    if args.action=="score":
        score(args.csv,args.run)
    else:
        print(assess(args.csv,args.run).to_string())
