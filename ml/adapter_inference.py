"""Run an optional local LoRA adapter without changing backend configuration."""

from __future__ import annotations

import argparse
import json
import os


def require_cuda() -> None:
    try:
        import torch
    except ImportError as error:
        raise SystemExit(
            "Install requirements-gpu.txt before adapter inference."
        ) from error
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA-compatible hardware is required for local 4-bit adapter inference."
        )


def generate(base_model_id: str, adapter_path: str, prompt: str) -> str:
    require_cuda()
    try:
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    except ImportError as error:
        raise SystemExit(
            "Install requirements-gpu.txt before adapter inference."
        ) from error
    tokenizer = AutoTokenizer.from_pretrained(base_model_id)
    model = AutoModelForCausalLM.from_pretrained(
        base_model_id,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True),
        device_map="auto",
    )
    model = PeftModel.from_pretrained(model, adapter_path)
    input_text = (
        f"### Instruction\nReturn only valid JSON.\n\n### Input\n{prompt}\n\n### JSON\n"
    )
    encoded = tokenizer(input_text, return_tensors="pt").to(model.device)
    generated = model.generate(**encoded, max_new_tokens=400, do_sample=False)
    return tokenizer.decode(
        generated[0][encoded.input_ids.shape[1] :], skip_special_tokens=True
    ).strip()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a locally stored LeadOps QLoRA adapter."
    )
    parser.add_argument("--adapter-path", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--base-model-id", default=os.getenv("BASE_MODEL_ID"))
    args = parser.parse_args()
    if not args.base_model_id:
        raise SystemExit("Set BASE_MODEL_ID or pass --base-model-id.")
    output = generate(args.base_model_id, args.adapter_path, args.prompt)
    try:
        print(json.dumps(json.loads(output), indent=2))
    except json.JSONDecodeError:
        print(output)


if __name__ == "__main__":
    main()
