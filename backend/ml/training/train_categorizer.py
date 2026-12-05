"""Train and compare word, character, and combined TF-IDF logistic baselines."""
import csv
import hashlib
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import FeatureUnion, Pipeline

from ml.data.prepare_dataset import prepare

ROOT=Path(__file__).resolve().parents[1]
FEATURES={
 "word":lambda: TfidfVectorizer(analyzer="word",ngram_range=(1,2),min_df=1,sublinear_tf=True,strip_accents="unicode",lowercase=True),
 "char":lambda: TfidfVectorizer(analyzer="char_wb",ngram_range=(2,5),min_df=1,sublinear_tf=True,strip_accents="unicode",lowercase=True,max_features=100000),
 "word_char":lambda: FeatureUnion([("word",FEATURES["word"]()),("char",FEATURES["char"]())]),
}

def load_rows(path:Path):
    with (path/"transactions.csv").open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))

def grouped_split(rows, test_size, seed, groups_already=None, tries=200):
    groups=[f"{r['group_type']}:{r['group']}" for r in rows]
    classes={r["category"] for r in rows}
    best=None;best_score=-1
    for random_state in range(seed,seed+tries):
        splitter=GroupShuffleSplit(n_splits=1,test_size=test_size,random_state=random_state)
        left,right=next(splitter.split(rows,[r["category"] for r in rows],groups))
        left_classes={rows[i]["category"] for i in left};right_classes={rows[i]["category"] for i in right}
        # Prefer classes represented on BOTH sides; summing the two coverages
        # alone can choose a split that puts an entire class on one side only.
        score=len(left_classes & right_classes & classes)
        if score>best_score:
            best=(left,right,random_state);best_score=score
        if score==len(classes):break
    if best is None:raise RuntimeError("Unable to create a merchant-grouped split")
    left,right,state=best
    if {groups[i] for i in left} & {groups[i] for i in right}:raise AssertionError("group leakage")
    return left,right,state

def make_pipeline(feature_name):
    return Pipeline([("features",FEATURES[feature_name]()),("classifier",LogisticRegression(max_iter=3000,class_weight="balanced",random_state=42))])

def current_rules_baseline(text):
    """Map current backend rules into this dataset's label vocabulary."""
    from app.services import categorize
    mapped={"Income":"Income & Deposits","Groceries":"Groceries","Dining":"Eating Out","Transport":"Transportation & Gas","Utilities":"Utilities","Shopping":"Shopping & Clothing","Uncategorized":"__unclassified__"}
    return mapped[categorize(text,"expense")]

def baseline_metrics(rows,indices,labels):
    return baseline_metrics_with_train(rows,indices,indices,labels)

def baseline_metrics_with_train(rows,indices,train_indices,labels):
    y=[rows[i]["category"] for i in indices]
    label_counts=Counter(rows[i]["category"] for i in train_indices)
    majority_label=label_counts.most_common(1)[0][0]
    rule_predictions=[current_rules_baseline(rows[i]["text"]) for i in indices]
    return {
      "majority_class": {"accuracy":accuracy_score(y,[majority_label]*len(y)),"macro_f1":f1_score(y,[majority_label]*len(y),labels=labels,average="macro",zero_division=0),"weighted_f1":f1_score(y,[majority_label]*len(y),labels=labels,average="weighted",zero_division=0),"prediction":majority_label},
      "current_backend_rules": {"accuracy":accuracy_score(y,rule_predictions),"macro_f1":f1_score(y,rule_predictions,labels=labels,average="macro",zero_division=0),"weighted_f1":f1_score(y,rule_predictions,labels=labels,average="weighted",zero_division=0)}
    }

def evaluate(model,rows,indices,labels):
    X=[rows[i]["text"] for i in indices];y=[rows[i]["category"] for i in indices]
    pred=model.predict(X);probs=model.predict_proba(X)
    # Multiclass Brier score and top-label expected calibration error are reported,
    # not used to imply that a threshold is safe for production.
    label_index={label:i for i,label in enumerate(model.classes_)}
    brier=sum(sum((probs[n,label_index[label]]-(1 if label==y[n] else 0))**2 for label in model.classes_) for n in range(len(y)))/max(1,len(y))
    conf=probs.max(axis=1);correct=[int(p==actual) for p,actual in zip(pred,y)];ece=0.0
    for lo,hi in zip([i/10 for i in range(10)],[i/10 for i in range(1,11)]):
        bucket=[i for i,c in enumerate(conf) if lo<=c<(hi if hi<1 else hi+1e-9)]
        if bucket:ece+=len(bucket)/len(conf)*abs(sum(correct[i] for i in bucket)/len(bucket)-sum(conf[i] for i in bucket)/len(bucket))
    return {"accuracy":accuracy_score(y,pred),"macro_f1":f1_score(y,pred,labels=labels,average="macro",zero_division=0),"weighted_f1":f1_score(y,pred,labels=labels,average="weighted",zero_division=0),"multiclass_brier_unscaled":brier,"top_label_ece_10_bins_unscaled":ece,"support":len(y),"per_category":classification_report(y,pred,labels=labels,output_dict=True,zero_division=0),"confusion":confusion_matrix(y,pred,labels=labels).tolist(),"labels":labels,"predictions":pred,"truth":y,"confidence":conf.tolist()}

def train():
    processed=prepare();rows=load_rows(processed);labels=sorted({r["category"] for r in rows})
    pool,test,seed1=grouped_split(rows,.20,42)
    pool_rows=[rows[i] for i in pool]
    pool_local,val_local,seed2=grouped_split(pool_rows,.20,900)
    train_idx=[pool[i] for i in pool_local];val_idx=[pool[i] for i in val_local]
    pool_groups={f"{rows[i]['group_type']}:{rows[i]['group']}" for i in train_idx};val_groups={f"{rows[i]['group_type']}:{rows[i]['group']}" for i in val_idx};test_groups={f"{rows[i]['group_type']}:{rows[i]['group']}" for i in test}
    if pool_groups&val_groups or pool_groups&test_groups or val_groups&test_groups:raise AssertionError("group leakage across splits")
    splits={"train":train_idx,"validation":val_idx,"test":test}
    split_path=ROOT/"data"/"splits"/processed.name;split_path.mkdir(parents=True,exist_ok=True)
    split_ids={k:[int(i) for i in v] for k,v in splits.items()}
    split_payload=json.dumps({"processed_dataset":str(processed.relative_to(ROOT)),"seed_test_search":seed1,"seed_validation_search":seed2,"groups":{"train":len(pool_groups),"validation":len(val_groups),"test":len(test_groups)},"row_ids":split_ids},indent=2)
    split_file=split_path/"split_v3.json"
    if split_file.exists() and split_file.read_text(encoding="utf-8")!=split_payload:raise FileExistsError(f"Split manifest already exists and differs: {split_file}")
    if not split_file.exists():split_file.write_text(split_payload,encoding="utf-8")
    comparisons={};trained={}
    validation_baselines=baseline_metrics_with_train(rows,val_idx,train_idx,labels)
    for name in ("word","char","word_char"):
        model=make_pipeline(name);model.fit([rows[i]["text"] for i in train_idx],[rows[i]["category"] for i in train_idx]);metric=evaluate(model,rows,val_idx,labels)
        comparisons[name]={k:metric[k] for k in ("accuracy","macro_f1","weighted_f1","multiclass_brier_unscaled","top_label_ece_10_bins_unscaled","support","per_category")};trained[name]=model
    selected=max(comparisons,key=lambda name:comparisons[name]["macro_f1"])
    base=trained[selected]
    # Probability calibration is measured, not silently assumed. This small grouped
    # validation set is not suitable for a stable 21-class calibrator.
    final=evaluate(base,rows,test,labels)
    model_version=f"tfidf_logreg_{selected}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    artifact_dir=ROOT/"artifacts"/"transaction_categorizer"/model_version;artifact_dir.mkdir(parents=True,exist_ok=False)
    model_path=artifact_dir/"model.joblib";joblib.dump(base,model_path)
    test_baselines=baseline_metrics_with_train(rows,test,train_idx+val_idx,labels)
    report={"model_name":"transaction_categorizer","version":model_version,"trained_at":datetime.now(timezone.utc).isoformat(),"dataset":"Sumeetgpt/indian-transaction-categorization-synthetic","dataset_revision":"8c1257ed776f74f83871a182ac06548efd8c1308","processed_manifest":str((processed/"audit.json").relative_to(ROOT)),"feature_schema":["transaction_description"],"selected_features":selected,"hyperparameters":{"classifier":"LogisticRegression","max_iter":3000,"class_weight":"balanced","probability_calibration":"not applied; raw probabilities evaluated with Brier and top-label ECE"},"split_groups":{"train":len(pool_groups),"validation":len(val_groups),"test":len(test_groups)},"comparison_validation":comparisons,"validation_baselines":validation_baselines,"test_baselines":test_baselines,"test_metrics":{k:v for k,v in final.items() if k not in {"predictions","truth","confidence","confusion","labels"}},"test_confusion_labels":labels,"test_confusion_matrix":final["confusion"],"test_support_per_category":{k:v["support"] for k,v in final["per_category"].items() if k in labels},"deployment_status":"research_only_synthetic_data_not_approved_for_production","limitations":["Test split groups by known generated merchant aliases and anonymized repeated templates; this is not an independent real-bank test.","Raw multiclass Brier/ECE describe synthetic test calibration only and raw probabilities are not calibrated.","Low-support category estimates are unstable; no production confidence threshold is established.","Model uses description only; production input has additional fields not used here."],"environment":{"python":platform.python_version(),"scikit_learn":sklearn.__version__}}
    report["artifact_sha256"]=hashlib.sha256(model_path.read_bytes()).hexdigest()
    report["training_code_sha256"]={"trainer":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"preprocessor":hashlib.sha256((ROOT/"data"/"prepare_dataset.py").read_bytes()).hexdigest()}
    (artifact_dir/"model_card.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    comparison_path=ROOT/"evaluation"/"reports"/model_version/"validation";test_path=ROOT/"evaluation"/"reports"/model_version/"test";comparison_path.mkdir(parents=True,exist_ok=False);test_path.mkdir(parents=True,exist_ok=False)
    (comparison_path/"metrics.json").write_text(json.dumps(comparisons,indent=2,ensure_ascii=False),encoding="utf-8")
    (test_path/"metrics.json").write_text(json.dumps({k:v for k,v in final.items() if k not in {"predictions","truth","confidence"}},indent=2,ensure_ascii=False),encoding="utf-8")
    with (test_path/"predictions.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["row_id","group_type","group","text","true_category","predicted_category","confidence"]);writer.writeheader()
        for i,true,pred,conf in zip(test,final["truth"],final["predictions"],final["confidence"]):writer.writerow({"row_id":i,"group_type":rows[i]["group_type"],"group":rows[i]["group"],"text":rows[i]["text"],"true_category":true,"predicted_category":pred,"confidence":round(conf,6)})
    registry_path=ROOT/"models"/"registry.json";registry_path.parent.mkdir(parents=True,exist_ok=True)
    registry=json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {"schema_version":1,"production_active_version":None,"versions":{}}
    if model_version in registry["versions"]:raise FileExistsError(f"Model version already registered: {model_version}")
    registry["versions"][model_version]={"model_name":"transaction_categorizer","artifact":str(model_path.relative_to(ROOT)),"artifact_sha256":report["artifact_sha256"],"model_card":str((artifact_dir/"model_card.json").relative_to(ROOT)),"dataset_revision":report["dataset_revision"],"status":"research_only","test_macro_f1":final["macro_f1"],"test_accuracy":final["accuracy"],"created_at":report["trained_at"]}
    temp=registry_path.with_suffix(".json.tmp");temp.write_text(json.dumps(registry,indent=2),encoding="utf-8");temp.replace(registry_path)
    print(json.dumps({"version":model_version,"selected":selected,"validation_macro_f1":comparisons[selected]["macro_f1"],"test_accuracy":final["accuracy"],"test_macro_f1":final["macro_f1"],"test_weighted_f1":final["weighted_f1"],"artifact":str(model_path.relative_to(ROOT)),"report":str((artifact_dir/"model_card.json").relative_to(ROOT)),"status":report["deployment_status"]},indent=2))
    return artifact_dir

if __name__=="__main__":train()
