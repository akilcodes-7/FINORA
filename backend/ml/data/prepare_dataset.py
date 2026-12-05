"""Audit and normalize the pinned synthetic categorization data."""
import ast
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REVISION = "8c1257ed776f74f83871a182ac06548efd8c1308"
DATASET = "sumeetgpt_indian_transaction_categorization_synthetic"
HERE = Path(__file__).resolve().parent
RAW = HERE / "raw" / DATASET / REVISION
CSV_NAME = "synthetic_indian_transactions.csv"
EXPECTED_HASHES={"synthetic_indian_transactions.csv":"b05043a303e4e5ef83d0140c884d9dffd15cac8dddab084a31d3a5a9d3abf589","README.md":"b9393fd6863fdbe1af0b12c702895a7517a7f789bff632c82094f11c90d128c8","synthetic_indian_generator.py":"7f18b351734e9b7367cc92aa7d53c6ca11c47096f9b0fe5b6deb56258dd83391"}

def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def get_merchants(generator: Path) -> list[str]:
    """Read the literal merchant dictionary from AST; never execute downloaded Python."""
    tree = ast.parse(generator.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "MERCHANTS_BY_CATEGORY":
            literal = ast.literal_eval(node.value)
            return sorted({name for names in literal.values() for name in names}, key=len, reverse=True)
    raise ValueError("Generator did not contain a literal MERCHANTS_BY_CATEGORY mapping")

def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()

def group_for(text: str, category: str, merchants: list[str]) -> tuple[str, str]:
    folded = text.casefold()
    for merchant in merchants:
        if merchant.casefold() in folded:
            return "merchant", merchant.casefold()
    # No named merchant: group identical narration templates after masking variable IDs.
    skeleton = re.sub(r"\d+", "<num>", folded)
    skeleton = re.sub(r"[a-z0-9._%+-]+@[a-z0-9.-]+", "<vpa>", skeleton)
    skeleton = re.sub(r"\s+", " ", skeleton).strip()
    return "template", skeleton or category.casefold()

def prepare() -> Path:
    source = RAW / CSV_NAME
    if not source.is_file():
        raise FileNotFoundError(f"Pinned raw CSV missing at {source}; run python -m ml.data.fetch_dataset")
    hashes={name:digest(RAW/name) for name in EXPECTED_HASHES if (RAW/name).is_file()}
    if set(hashes)!=set(EXPECTED_HASHES):raise FileNotFoundError("Pinned CSV, README license card, and generator source are all required for audit")
    for name,expected in EXPECTED_HASHES.items():
        if hashes[name]!=expected:raise ValueError(f"Raw hash mismatch for {name}; expected {expected}, received {hashes[name]}; do not overwrite source data")
    actual=hashes[CSV_NAME]
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or set(rows[0]) != {"text", "category"}:
        raise ValueError("Unexpected source schema; expected exactly text,category")
    merchants = get_merchants(RAW / "synthetic_indian_generator.py")
    prepared=[]; duplicate_texts=Counter(); label_by_text=defaultdict(set)
    for row in rows:
        text=normalize_text(row["text"] or ""); category=normalize_text(row["category"] or "")
        if not text or not category: raise ValueError("Empty narration/category is not permitted")
        duplicate_texts[text.casefold()]+=1; label_by_text[text.casefold()].add(category)
        group_type, group = group_for(text, category, merchants)
        if duplicate_texts[text.casefold()] == 1:
            prepared.append({"text":text,"category":category,"group_type":group_type,"group":group})
    if any(len(labels)>1 for labels in label_by_text.values()):
        raise ValueError("Conflicting labels exist for an identical normalized narration")
    data_hash=hashlib.sha256(json.dumps(prepared,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    output=HERE / "processed" / DATASET / data_hash
    if output.exists():
        audit_path=output / "audit.json"
        csv_path=output / "transactions.csv"
        if not audit_path.is_file() or not csv_path.is_file():
            raise FileExistsError(f"Incomplete processed dataset exists at {output}; inspect it manually")
        prior=json.loads(audit_path.read_text(encoding="utf-8"))
        if prior.get("processed_sha256") != data_hash or prior.get("source_sha256") != actual:
            raise ValueError(f"Existing processed dataset manifest does not match source at {output}")
        if prior.get("source_file_sha256")!=hashes:
            prior["source_file_sha256"]=hashes
            audit_path.write_text(json.dumps(prior,indent=2,ensure_ascii=False),encoding="utf-8")
        return output
    output.mkdir(parents=True,exist_ok=False)
    with (output / "transactions.csv").open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=prepared[0].keys());writer.writeheader();writer.writerows(prepared)
    labels=Counter(r["category"] for r in prepared); groups_by_label=defaultdict(set)
    for r in prepared:groups_by_label[r["category"]].add(r["group"])
    duplicate_rows=sum(n-1 for n in duplicate_texts.values())
    audit={"dataset":DATASET,"revision":REVISION,"source_sha256":actual,"source_file_sha256":hashes,"processed_sha256":data_hash,"processed_at":date.today().isoformat(),"source_row_count":len(rows),"row_count_after_exact_deduplication":len(prepared),"exact_duplicate_rows_removed":duplicate_rows,"conflicting_duplicate_labels":0,"class_counts":dict(sorted(labels.items())),"class_count":len(labels),"group_count":len({r['group'] for r in prepared}),"matched_merchant_rows":sum(r['group_type']=='merchant' for r in prepared),"template_group_rows":sum(r['group_type']=='template' for r in prepared),"unique_groups_per_category":{k:len(v) for k,v in sorted(groups_by_label.items())},"limitations":["All records are synthetic publisher-generated examples.","Merchant/template group splitting reduces direct leakage but does not prove generalization to real bank statements.","Some categories have repeated generic narration templates and limited distinct group support."]}
    (output / "audit.json").write_text(json.dumps(audit,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(audit,indent=2,ensure_ascii=False));return output

if __name__ == "__main__":
    prepare()
