"""Fetch the reviewed, immutable prototype dataset without overwriting raw files."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

DATASET = "sumeetgpt_indian_transaction_categorization_synthetic"
REVISION = "8c1257ed776f74f83871a182ac06548efd8c1308"
FILES = ("synthetic_indian_transactions.csv", "README.md", "synthetic_indian_generator.py")
SHA256 = {
    "synthetic_indian_transactions.csv": "b05043a303e4e5ef83d0140c884d9dffd15cac8dddab084a31d3a5a9d3abf589",
    "README.md": "b9393fd6863fdbe1af0b12c702895a7517a7f789bff632c82094f11c90d128c8",
    "synthetic_indian_generator.py": "7f18b351734e9b7367cc92aa7d53c6ca11c47096f9b0fe5b6deb56258dd83391",
}

def fetch() -> Path:
    root = Path(__file__).resolve().parent / "raw" / DATASET / REVISION
    root.mkdir(parents=True, exist_ok=True)
    base = f"https://huggingface.co/datasets/Sumeetgpt/indian-transaction-categorization-synthetic/resolve/{REVISION}/"
    for name in FILES:
        target=root/name
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest()!=SHA256[name]:raise ValueError(f"Existing raw file has unexpected contents and will not be overwritten: {target}")
            continue
        with urlopen(base + name, timeout=30) as response:
            content=response.read()
        actual=hashlib.sha256(content).hexdigest()
        if actual!=SHA256[name]:raise ValueError(f"Pinned file checksum mismatch for {name}; downloaded bytes were not saved")
        with target.open("xb") as output:
            output.write(content)
    print(f"Fetched pinned dataset revision {REVISION} to {root}")
    return root

if __name__ == "__main__":
    fetch()
