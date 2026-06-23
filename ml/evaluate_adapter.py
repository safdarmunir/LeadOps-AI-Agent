"""Compare base-model and adapter JSON behavior on synthetic holdout records."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


def require_cuda() -> None:
    try:
        import torch
    except ImportError as error:
        raise SystemExit(
            "Install requirements-gpu.txt before adapter evaluation."
        ) from error
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA-compatible hardware is required for 4-bit adapter evaluation."
        )


def load_generator(base_model_id: str, adapter_path: str | None):
    require_cuda()
    try:
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    except ImportError as error:
        raise SystemExit(
            "Install requirements-gpu.txt before adapter evaluation."
        ) from error
    tokenizer = AutoTokenizer.from_pretrained(base_model_id)
    model = AutoModelForCausalLM.from_pretrained(
        base_model_id,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True),
        device_map="auto",
    )
    if adapter_path:
        model = PeftModel.from_pretrained(model, adapter_path)

    def generate(prompt: str) -> str:
        formatted = f"### Instruction\nReturn only valid JSON.\n\n### Input\n{prompt}\n\n### JSON\n"
        encoded = tokenizer(formatted, return_tensors="pt").to(model.device)
        output = model.generate(**encoded, max_new_tokens=400, do_sample=False)
        return tokenizer.decode(
            output[0][encoded.input_ids.shape[1] :], skip_special_tokens=True
        ).strip()

    return generate


def parse_json(output: str) -> dict[str, Any] | None:
    start, end = output.find("{"), output.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(output[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def measure(records: list[dict[str, Any]], generate) -> dict[str, float]:
    valid = correct_category = exact_fields = 0
    fields = ("score", "category", "reasoning", "next_best_action")
    for record in records:
        result = parse_json(generate(record["prompt"]))
        if result is None:
            continue
        valid += 1
        expected = json.loads(record["completion"])
        correct_category += int(result.get("category") == expected.get("category"))
        exact_fields += int(
            all(
                result.get(field) == expected.get(field)
                for field in fields
                if field in expected
            )
        )
    total = len(records) or 1
    return {
        "classification_accuracy": correct_category / total,
        "json_validity": valid / total,
        "structured_field_exact_match": exact_fields / total,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare base and QLoRA-adapter synthetic task metrics."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("ml/datasets/synthetic_lead_qualification.jsonl"),
    )
    parser.add_argument("--adapter-path", required=True)
    parser.add_argument("--base-model-id", default=os.getenv("BASE_MODEL_ID"))
    args = parser.parse_args()
    if not args.base_model_id:
        raise SystemExit("Set BASE_MODEL_ID or pass --base-model-id.")
    records = [
        json.loads(line)
        for line in args.dataset.read_text(encoding="utf-8").splitlines()
        if line
    ]
    report = {
        "base_model": measure(records, load_generator(args.base_model_id, None)),
        "adapter": measure(
            records, load_generator(args.base_model_id, args.adapter_path)
        ),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
