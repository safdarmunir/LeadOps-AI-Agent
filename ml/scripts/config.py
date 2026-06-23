"""Dependency-light parsing for the optional QLoRA training configuration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REQUIRED_CONFIG_KEYS = {
    "base_model_id",
    "output_dir",
    "max_seq_length",
    "num_train_epochs",
    "learning_rate",
    "per_device_train_batch_size",
    "gradient_accumulation_steps",
    "lora",
}


def load_training_config(path: str | Path) -> dict[str, Any]:
    """Read JSON-compatible YAML without adding PyYAML to normal dependencies."""
    config_path = Path(path)
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        try:
            import yaml
        except ImportError as error:
            raise RuntimeError(
                "Install optional requirements-gpu.txt to parse non-JSON YAML configuration."
            ) from error
        payload = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Training configuration must be a mapping.")
    missing = REQUIRED_CONFIG_KEYS - payload.keys()
    if missing:
        raise ValueError(
            f"Training configuration is missing: {', '.join(sorted(missing))}."
        )
    if not isinstance(payload["lora"], dict):
        raise ValueError("Training configuration lora value must be a mapping.")
    return payload
