"""Validate synthetic QLoRA JSONL records before using GPU resources."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

QUALIFICATION_REQUIRED = {
    "prompt",
    "completion",
    "score",
    "category",
    "reasoning",
    "next_best_action",
}
CALL_REQUIRED = {
    "prompt",
    "completion",
    "call_summary",
    "objections",
    "sentiment",
    "follow_up_recommendation",
}


def validate_records(path: str | Path, required_fields: set[str]) -> list[str]:
    errors: list[str] = []
    for line_number, line in enumerate(
        Path(path).read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            errors.append(f"line {line_number}: blank lines are not allowed")
            continue
        try:
            record: dict[str, Any] = json.loads(line)
        except json.JSONDecodeError as error:
            errors.append(f"line {line_number}: invalid JSON ({error.msg})")
            continue
        missing = required_fields - record.keys()
        if missing:
            errors.append(f"line {line_number}: missing {', '.join(sorted(missing))}")
            continue
        if not isinstance(record["prompt"], str) or not isinstance(
            record["completion"], str
        ):
            errors.append(f"line {line_number}: prompt and completion must be strings")
            continue
        try:
            completion = json.loads(record["completion"])
        except json.JSONDecodeError:
            errors.append(f"line {line_number}: completion must be valid JSON")
            continue
        if not isinstance(completion, dict):
            errors.append(f"line {line_number}: completion must be a JSON object")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate synthetic LeadOps QLoRA datasets."
    )
    parser.add_argument("dataset", type=Path)
    parser.add_argument(
        "--kind", choices=("qualification", "call-summary"), required=True
    )
    args = parser.parse_args()
    required = QUALIFICATION_REQUIRED if args.kind == "qualification" else CALL_REQUIRED
    errors = validate_records(args.dataset, required)
    if errors:
        raise SystemExit("Dataset validation failed:\n- " + "\n- ".join(errors))
    print(f"Dataset valid: {args.dataset}")


if __name__ == "__main__":
    main()
