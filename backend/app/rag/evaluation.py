import argparse
import json
from pathlib import Path


def precision_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    return len(set(retrieved[:k]) & relevant) / k


def recall_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(retrieved[:k]) & relevant) / len(relevant)


def hit_rate(retrieved: list[str], relevant: set[str], k: int) -> float:
    return float(bool(set(retrieved[:k]) & relevant))


def reciprocal_rank(retrieved: list[str], relevant: set[str], k: int) -> float:
    for rank, chunk_id in enumerate(retrieved[:k], start=1):
        if chunk_id in relevant:
            return 1.0 / rank
    return 0.0


def evaluate(records: list[dict[str, object]], k: int) -> dict[str, float]:
    if not records:
        return {"precision_at_k": 0.0, "recall_at_k": 0.0, "hit_rate": 0.0, "mrr": 0.0}
    scores = {"precision_at_k": [], "recall_at_k": [], "hit_rate": [], "mrr": []}
    for record in records:
        retrieved = list(record["retrieved_chunk_ids"])
        relevant = set(record["relevant_chunk_ids"])
        scores["precision_at_k"].append(precision_at_k(retrieved, relevant, k))
        scores["recall_at_k"].append(recall_at_k(retrieved, relevant, k))
        scores["hit_rate"].append(hit_rate(retrieved, relevant, k))
        scores["mrr"].append(reciprocal_rank(retrieved, relevant, k))
    return {name: round(sum(values) / len(values), 4) for name, values in scores.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate RAG retrieval records.")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    lines = args.dataset.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line]
    print(json.dumps(evaluate(records, args.top_k), indent=2))


if __name__ == "__main__":
    main()
