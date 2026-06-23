# Optional QLoRA fine-tuning

This module is optional. The normal FastAPI, Celery, RAG, and Streamlit stack does not install GPU dependencies and starts with `LLM_MODE=base` plus the deterministic mock provider. The datasets in `ml/datasets/` are synthetic examples only; they contain no real contacts, patient data, PHI, or customer calls.

## When to use each technique

- **Prompt engineering** changes instructions and examples at inference time. It is the lowest-risk first choice for wording, policies, and structured-output constraints.
- **Prompt tuning** learns a small set of virtual prompt vectors. It can adapt style efficiently but still needs model-serving support.
- **Full fine-tuning** changes all model weights. It is expensive, operationally heavy, and normally unnecessary for this narrow formatting task.
- **LoRA** trains small low-rank adapter matrices while the base model stays frozen. It is much cheaper than full fine-tuning and adapters can be stored separately.
- **QLoRA** runs the frozen base model in 4-bit quantization while training LoRA adapters. It reduces GPU memory use but still needs CUDA-compatible hardware.
- **RAG** retrieves current source material at inference time. Use it for facts, policies, and citations. Fine-tuning changes behavior/style; it should not be used as a knowledge-store replacement.

## Synthetic-data limitations

Synthetic examples validate the pipeline and encourage consistent JSON formatting. They do not prove real-world lead-scoring accuracy, fairness, sales effectiveness, clinical safety, or regulatory suitability. Never train this module on PHI, protected healthcare data, private emails, recordings, or production outreach without a separate approved governance process.

## GPU requirements

Use a CUDA-compatible NVIDIA GPU. The scripts fail clearly when CUDA is missing or too old. A 12 GB+ GPU is a practical starting point for the example 1.5B model, but memory needs depend on the base model, sequence length, batch size, and driver stack. Install GPU packages separately:

```bash
python -m pip install -r requirements-gpu.txt
```

Set a model identifier only in your shell/environment; no provider or token is hardcoded:

```powershell
$env:BASE_MODEL_ID = "your-compatible-base-model-id"
```

## Reproducible commands

```bash
python ml/scripts/validate_dataset.py ml/datasets/synthetic_lead_qualification.jsonl --kind qualification
python ml/scripts/validate_dataset.py ml/datasets/synthetic_call_summaries.jsonl --kind call-summary
python ml/train_qlora.py --config ml/configs/qlora_training.yaml
python ml/evaluate_adapter.py --adapter-path ml/artifacts/leadops-qlora-adapter
python ml/adapter_inference.py --adapter-path ml/artifacts/leadops-qlora-adapter --prompt "Qualify this synthetic 80-person billing lead with a demo request."
```

The evaluation compares base-model and adapter output on the synthetic qualification records and reports classification accuracy, JSON validity, and structured-field exact match. Do not treat the small training dataset as a valid holdout for production performance claims; use a separately generated synthetic holdout before comparing models.

## Backend selection

The default remains safe and unchanged:

```env
LLM_MODE=base
LLM_PROVIDER=mock
```

External API mode uses the existing OpenAI-compatible path:

```env
LLM_MODE=external
LLM_PROVIDER=openai
OPENAI_API_KEY=provided-at-runtime
```

Local adapter mode must be selected deliberately and requires the GPU-only dependencies plus a local adapter directory:

```env
LLM_MODE=local_lora
LLM_MODEL=your-base-model-id
LOCAL_LORA_ADAPTER_PATH=ml/artifacts/leadops-qlora-adapter
```

Selecting local mode does not alter the agent policy: server-side RBAC, tool allowlists, DNC, approval gates, audit logging, and fake-email defaults still apply.
