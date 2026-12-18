"""Petit modèle ML supervisé (pas un LLM fine-tuné)."""
import json
from pathlib import Path
from collections import Counter
import re
import math
from generate_dataset import dataset_rows

ROOT = Path(__file__).parent

def words(text):
    return re.findall(r"[a-z0-9_]+", text.lower())

def read_rows(split):
    path = ROOT / "data" / f"{split}.jsonl"
    if not path.is_file():
        return dataset_rows()[split]
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

def train(save=True):
    counts = {}
    descriptions = {}
    for row in read_rows("train"):
        category = row["category"]
        counts.setdefault(category, Counter()).update(words(row["log"]))
        descriptions[category] = {key: row[key] for key in ("cause", "solution", "action")}
    vocabulary = sorted(set().union(*(set(c) for c in counts.values())))
    model = {"counts": counts, "descriptions": descriptions, "vocabulary": vocabulary}
    if save:
        (ROOT / "model").mkdir(exist_ok=True)
        (ROOT / "model" / "baseline.json").write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
    return model

def predict(log, model):
    tokens = [token for token in words(log) if token in model["vocabulary"]]
    if not tokens:
        category = "unknown"
    else:
        scores = {}
        # Les mots rares et spécifiques (ex: ETIMEDOUT) sont plus utiles.
        weights = {token: (1 + math.log(len(model["counts"]) / sum(token in c for c in model["counts"].values()))) ** 2 for token in set(tokens)}
        for category, counts in model["counts"].items():
            total = sum(counts.values()) + len(model["vocabulary"])
            scores[category] = sum(weights[token] * math.log((counts.get(token, 0) + 1) / total) for token in tokens)
        ranking = sorted(scores, key=scores.get, reverse=True)
        category = ranking[0] if scores[ranking[0]] - scores[ranking[1]] >= 0.45 else "unknown"
    return {"category": category, **model["descriptions"][category]}

if __name__ == "__main__":
    model = train()
    rows = read_rows("test")
    correct = sum(predict(row["log"], model)["category"] == row["category"] for row in rows)
    print(f"Baseline: {correct}/{len(rows)} synthetic test examples")
