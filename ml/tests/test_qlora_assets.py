from pathlib import Path

from ml.scripts.config import load_training_config
from ml.scripts.validate_dataset import (
    CALL_REQUIRED,
    QUALIFICATION_REQUIRED,
    validate_records,
)


ROOT = Path(__file__).resolve().parents[2]


def test_synthetic_datasets_match_required_schema() -> None:
    assert not validate_records(
        ROOT / "ml/datasets/synthetic_lead_qualification.jsonl", QUALIFICATION_REQUIRED
    )
    assert not validate_records(
        ROOT / "ml/datasets/synthetic_call_summaries.jsonl", CALL_REQUIRED
    )


def test_training_configuration_parses() -> None:
    config = load_training_config(ROOT / "ml/configs/qlora_training.yaml")
    assert config["lora"]["r"] > 0
    assert config["max_seq_length"] >= 512
