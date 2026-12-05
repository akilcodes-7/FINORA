"""Confidence-gated local inference; prototype artifacts require explicit research opt-in."""
import hashlib
import json
from pathlib import Path

import joblib

ML_ROOT=Path(__file__).resolve().parents[1]

def load_categorizer(version: str, *, allow_research: bool=False):
    registry=json.loads((ML_ROOT/"models"/"registry.json").read_text(encoding="utf-8"))
    entry=registry["versions"].get(version)
    if not entry:raise KeyError(f"Unknown model version: {version}")
    if entry["status"]!="production" and not allow_research:raise PermissionError("This model is research-only and has not passed production acceptance gates")
    path=(ML_ROOT/entry["artifact"]).resolve()
    if ML_ROOT.resolve() not in path.parents:raise ValueError("Model path escapes the ML workspace")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry["artifact_sha256"]:raise ValueError("Model checksum mismatch")
    return joblib.load(path)

def predict(model, description: str, *, minimum_confidence: float=0.75, model_version: str|None=None) -> dict:
    """Return a candidate and alternatives; score is raw/un-calibrated model probability."""
    if not description.strip():raise ValueError("description must not be empty")
    if not 0<=minimum_confidence<=1:raise ValueError("minimum_confidence must be between zero and one")
    probabilities=model.predict_proba([description])[0]
    order=probabilities.argsort()[::-1]
    best=int(order[0]);score=float(probabilities[best]);category=str(model.classes_[best])
    signals=[]
    if hasattr(model,"named_steps") and "features" in model.named_steps and "classifier" in model.named_steps:
        transformer=model.named_steps["features"];classifier=model.named_steps["classifier"]
        vector=transformer.transform([description]);contributions=vector.multiply(classifier.coef_[best]).tocoo()
        feature_names=transformer.get_feature_names_out()
        strongest=sorted(zip(contributions.col,contributions.data),key=lambda x:x[1],reverse=True)[:5]
        signals=[{"feature":str(feature_names[index]),"positive_weight":float(weight)} for index,weight in strongest if weight>0]
    return {"category":category if score>=minimum_confidence else "Uncategorized","candidate_category":category,"confidence":score,"confidence_is_calibrated":False,"abstained":score<minimum_confidence,"alternatives":[{"category":str(model.classes_[i]),"confidence":float(probabilities[i])} for i in order[1:4]],"signals":signals,"model_version":model_version}
