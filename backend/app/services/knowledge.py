"""Local agricultural RAG knowledge retrieval for cultivation, fertilizer and pest questions."""

import json
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "agriculture_knowledge_kn.json"


@lru_cache
def load_knowledge() -> dict:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def retrieve(crop: str | None, topic: str) -> dict | None:
    data = load_knowledge()
    entry = data.get("crops", {}).get(crop or "", data.get("general", {}))
    item = entry.get(topic)
    if not item:
        return None
    return {**item, "source_name": data["source_name"], "source_url": data["source_url"],
            "last_checked": data["last_checked"]}


def template_answer(row: dict, topic: str, lang: str) -> str:
    text = row.get(f"{topic}_{lang}")
    if not text:
        return row.get(f"{topic}_en", "")
    return text
