"""Re-evaluate a version on the saved unseen-group test set."""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
from ml.training.train_categorizer import ROOT, evaluate, load_rows

def run(version: str):
    registry=json.loads((ROOT/"models"/"registry.json").read_text(encoding="utf-8"))
    entry=registry["versions"].get(version)
    if not entry:raise KeyError(f"Unknown categorizer version: {version}")
    artifact=(ROOT/entry["artifact"]).resolve()
    if ROOT.resolve() not in artifact.parents:raise ValueError("Model artifact path escapes the ML workspace")
    model=joblib.load(artifact)
    card=json.loads((ROOT/entry["model_card"]).read_text(encoding="utf-8"))
    manifest=ROOT/Path(card["processed_manifest"])
    audit=json.loads(manifest.read_text(encoding="utf-8"))
    processed=manifest.parent
    rows=load_rows(processed)
    split=json.loads((ROOT/"data"/"splits"/Path(processed).name/"split_v3.json").read_text(encoding="utf-8"))
    labels=sorted({r["category"] for r in rows});metrics=evaluate(model,rows,split["row_ids"]["test"],labels)
    report={k:v for k,v in metrics.items() if k not in {"predictions","truth","confidence"}}
    report.update({"version":version,"evaluation_time":datetime.now(timezone.utc).isoformat(),"dataset_revision":card["dataset_revision"],"processed_sha256":audit["processed_sha256"],"purpose":"reproducibility check on the fixed unseen-group test split; synthetic-only"})
    output=ROOT/"evaluation"/"reports"/version/"reruns"/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ");output.mkdir(parents=True,exist_ok=False)
    (output/"metrics.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({"version":version,"accuracy":report["accuracy"],"macro_f1":report["macro_f1"],"weighted_f1":report["weighted_f1"],"support":report["support"],"report":str((output/"metrics.json").relative_to(ROOT))},indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--version",required=True);run(parser.parse_args().version)
