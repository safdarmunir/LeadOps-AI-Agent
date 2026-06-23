"""Optional 4-bit QLoRA training for synthetic LeadOps formatting tasks.

Run only in a GPU environment after installing requirements-gpu.txt. This script is
not imported by the backend and never changes the production LLM provider setting.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from scripts.config import load_training_config
from scripts.validate_dataset import (
    CALL_REQUIRED,
    QUALIFICATION_REQUIRED,
    validate_records,
)


def require_cuda() -> None:
    try:
        import torch
    except ImportError as error:
        raise SystemExit(
            "Install requirements-gpu.txt in a CUDA-enabled environment first."
        ) from error
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA-compatible hardware is required for QLoRA. No CUDA device was detected; "
            "do not attempt CPU 4-bit training."
        )
    major, minor = torch.cuda.get_device_capability(0)
    if major < 6:
        raise SystemExit(
            f"CUDA compute capability {major}.{minor} is too old for supported 4-bit training."
        )
    print(
        f"Using GPU: {torch.cuda.get_device_name(0)} (compute capability {major}.{minor})"
    )


def load_examples(paths: list[Path]) -> list[dict[str, str]]:
    examples: list[dict[str, str]] = []
    for path in paths:
        required = CALL_REQUIRED if "call" in path.name else QUALIFICATION_REQUIRED
        errors = validate_records(path, required)
        if errors:
            raise SystemExit(
                f"Refusing to train on invalid data in {path}:\n- "
                + "\n- ".join(errors)
            )
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            examples.append(
                {
                    "text": (
                        "### Instruction\nReturn only a valid JSON object for the synthetic lead-operations task.\n\n"
                        f"### Input\n{record['prompt']}\n\n### JSON\n{record['completion']}"
                    )
                }
            )
    return examples


def train(config: dict[str, Any], datasets: list[Path]) -> None:
    require_cuda()
    try:
        import torch
        from datasets import Dataset
        from peft import LoraConfig, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        from trl import SFTConfig, SFTTrainer
    except ImportError as error:
        raise SystemExit(
            "Install every package in requirements-gpu.txt before training."
        ) from error

    base_model_id = os.getenv("BASE_MODEL_ID") or config["base_model_id"]
    if not base_model_id or base_model_id == "${BASE_MODEL_ID}":
        raise SystemExit(
            "Set BASE_MODEL_ID or provide a concrete base_model_id in the local training config."
        )
    tokenizer = AutoTokenizer.from_pretrained(base_model_id)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16
        if torch.cuda.is_bf16_supported()
        else torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        base_model_id,
        quantization_config=quantization,
        device_map="auto",
    )
    model = prepare_model_for_kbit_training(model)
    lora = config["lora"]
    peft_config = LoraConfig(
        r=int(lora["r"]),
        lora_alpha=int(lora["lora_alpha"]),
        lora_dropout=float(lora["lora_dropout"]),
        target_modules=list(lora["target_modules"]),
        bias="none",
        task_type="CAUSAL_LM",
    )
    training_args = SFTConfig(
        output_dir=config["output_dir"],
        num_train_epochs=float(config["num_train_epochs"]),
        learning_rate=float(config["learning_rate"]),
        per_device_train_batch_size=int(config["per_device_train_batch_size"]),
        gradient_accumulation_steps=int(config["gradient_accumulation_steps"]),
        logging_steps=int(config.get("logging_steps", 5)),
        save_steps=int(config.get("save_steps", 50)),
        max_seq_length=int(config["max_seq_length"]),
        report_to="none",
    )
    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=Dataset.from_list(load_examples(datasets)),
        processing_class=tokenizer,
        peft_config=peft_config,
    )
    trainer.train()
    trainer.save_model(config["output_dir"])
    tokenizer.save_pretrained(config["output_dir"])
    print(f"Saved LoRA adapter to {config['output_dir']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train an optional synthetic-data LeadOps QLoRA adapter."
    )
    parser.add_argument(
        "--config", type=Path, default=Path("ml/configs/qlora_training.yaml")
    )
    parser.add_argument(
        "--datasets",
        type=Path,
        nargs="+",
        default=[
            Path("ml/datasets/synthetic_lead_qualification.jsonl"),
            Path("ml/datasets/synthetic_call_summaries.jsonl"),
        ],
    )
    args = parser.parse_args()
    train(load_training_config(args.config), args.datasets)


if __name__ == "__main__":
    main()
