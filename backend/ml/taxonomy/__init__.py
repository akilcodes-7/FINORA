import json
from pathlib import Path
from functools import lru_cache

TAXONOMY_PATH = Path(__file__).parent / "taxonomy_v1.json"

@lru_cache(maxsize=1)
def load_taxonomy() -> dict:
    with open(TAXONOMY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def get_categories() -> list[str]:
    data = load_taxonomy()
    return [c["name"] for c in data["categories"]]

def get_category_metadata(name: str) -> dict | None:
    data = load_taxonomy()
    for c in data["categories"]:
        if c["name"].lower() == name.lower():
            return c
    return None

TAXONOMY = load_taxonomy()
CATEGORIES = get_categories()
