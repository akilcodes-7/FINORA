from types import SimpleNamespace
import numpy as np
import pytest
from ml.data.prepare_dataset import group_for, normalize_text
from ml.inference.categorizer import predict
from ml.training.train_categorizer import grouped_split

def test_normalization_and_merchant_grouping():
    assert normalize_text("  UPI/Swiggy\u00a0Instamart  ")=="UPI/Swiggy Instamart"
    merchant_list=["Swiggy Instamart","Swiggy"]
    assert group_for("UPI/SWIGGY INSTAMART/id/Payment", "Groceries", merchant_list)==("merchant","swiggy instamart")
    assert group_for("UPI/SWIGGY/id/Payment", "Eating Out", merchant_list)==("merchant","swiggy")

def test_grouped_split_keeps_groups_disjoint_and_classes_on_both_sides():
    rows=[]
    for label in ("A","B","C"):
        for group in range(8):
            rows.append({"category":label,"group_type":"merchant","group":f"{label}-{group}","text":f"{label} merchant {group}"})
    train,test,seed=grouped_split(rows,.25,42)
    train_groups={f"{rows[i]['group_type']}:{rows[i]['group']}" for i in train}
    test_groups={f"{rows[i]['group_type']}:{rows[i]['group']}" for i in test}
    assert not train_groups & test_groups
    assert {rows[i]["category"] for i in train}=={"A","B","C"}
    assert {rows[i]["category"] for i in test}=={"A","B","C"}

class FakeClassifier:
    classes_=np.array(["Groceries","Travel"])
    def predict_proba(self, rows):return np.array([[0.54,0.46]])

def test_inference_abstains_when_confidence_is_below_review_gate():
    result=predict(FakeClassifier(),"transaction narration",minimum_confidence=.75,model_version="test")
    assert result["category"]=="Uncategorized"
    assert result["candidate_category"]=="Groceries"
    assert result["abstained"] is True and result["confidence_is_calibrated"] is False
    assert result["model_version"]=="test"
    with pytest.raises(ValueError):predict(FakeClassifier(),"x",minimum_confidence=1.1)
