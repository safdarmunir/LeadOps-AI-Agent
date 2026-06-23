import json
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from app.core.config import get_settings
from app.schemas.agent import (
    CallSummaryResult,
    FollowUpSuggestionResult,
    LeadQualificationResult,
    OutreachDraftResult,
)

StructuredResult = TypeVar("StructuredResult", bound=BaseModel)


class LLMUnavailableError(RuntimeError):
    """Raised when an external provider cannot provide a structured response."""


class LLMClient(Protocol):
    model_name: str

    def generate(
        self, schema: type[StructuredResult], context: dict[str, Any]
    ) -> StructuredResult: ...


class MockLLMClient:
    """Deterministic, network-free LLM substitute for tests and safe local development."""

    def __init__(self, model_name: str = "leadops-deterministic-mock") -> None:
        self.model_name = model_name

    def generate(self, schema: type[StructuredResult], context: dict[str, Any]) -> StructuredResult:
        lead = context.get("lead", {})
        lead_id = context.get("lead_id") or lead.get("id")
        company_name = lead.get("company_name", "the company")
        contact_name = lead.get("contact_name", "there")
        if schema is LeadQualificationResult:
            employee_count = int(lead.get("employee_count") or 0)
            score = 82 if employee_count >= 50 else 68
            category = "high" if score >= 80 else "medium"
            return schema.model_validate(
                {
                    "lead_id": lead_id,
                    "score": score,
                    "category": category,
                    "reasoning": f"Synthetic deterministic assessment for {company_name}.",
                    "recommended_next_step": (
                        "Review the lead and prepare an approval-gated outreach draft."
                    ),
                    "model_name": self.model_name,
                    "fallback_used": True,
                }
            )
        if schema is OutreachDraftResult:
            return schema.model_validate(
                {
                    "lead_id": lead_id,
                    "channel": "email",
                    "subject": f"A question about revenue-cycle support for {company_name}",
                    "body": (
                        f"Hello {contact_name},\n\n"
                        "We prepared this synthetic draft for reviewer approval. "
                        "No message has been sent.\n\nRegards,\nLeadOps"
                    ),
                    "status": "pending_approval",
                    "model_name": self.model_name,
                    "fallback_used": True,
                }
            )
        if schema is FollowUpSuggestionResult:
            return schema.model_validate(
                {
                    "lead_id": lead_id,
                    "title": f"Review next step for {company_name}",
                    "description": "Confirm fit and prepare any approved follow-up materials.",
                    "due_at": None,
                    "model_name": self.model_name,
                    "fallback_used": True,
                }
            )
        if schema is CallSummaryResult:
            return schema.model_validate(
                {
                    "summary": (
                        "Synthetic deterministic call summary; "
                        "no external transcript was processed."
                    ),
                    "objections": [],
                    "sentiment": "neutral",
                    "next_step": "Review the account and create a follow-up task if appropriate.",
                    "model_name": self.model_name,
                    "fallback_used": True,
                }
            )
        raise LLMUnavailableError("Unsupported structured result schema.")


class OpenAICompatibleLLMClient:
    def __init__(
        self,
        api_key: str,
        model_name: str,
        base_url: str | None,
        temperature: float,
    ) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url
        self.temperature = temperature

    def generate(self, schema: type[StructuredResult], context: dict[str, Any]) -> StructuredResult:
        try:
            from openai import OpenAI

            settings = get_settings()
            client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=settings.llm_timeout_seconds,
                max_retries=settings.llm_max_retries,
            )
            response = client.chat.completions.create(
                model=self.model_name,
                temperature=self.temperature,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Return only JSON matching the requested structured output schema."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {"schema": schema.model_json_schema(), "context": context}, default=str
                        ),
                    },
                ],
            )
            content = response.choices[0].message.content
            if not content:
                raise LLMUnavailableError("Provider returned an empty response.")
            result = schema.model_validate_json(content)
            return result.model_copy(update={"model_name": self.model_name, "fallback_used": False})
        except Exception as error:
            raise LLMUnavailableError(
                "LLM provider unavailable or returned invalid structured output."
            ) from error


class LocalLoraLLMClient:
    """Optional local adapter client, loaded only when LLM_MODE=local_lora is selected."""

    def __init__(self, model_name: str, adapter_path: str, max_new_tokens: int) -> None:
        self.model_name = model_name
        self.adapter_path = adapter_path
        self.max_new_tokens = max_new_tokens
        self._model = None
        self._tokenizer = None

    def _load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            from peft import PeftModel
            from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

            if not torch.cuda.is_available():
                raise LLMUnavailableError("Local LoRA mode requires a CUDA-compatible GPU.")
            tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                quantization_config=BitsAndBytesConfig(load_in_4bit=True),
                device_map="auto",
            )
            self._tokenizer = tokenizer
            self._model = PeftModel.from_pretrained(model, self.adapter_path)
        except LLMUnavailableError:
            raise
        except Exception as error:
            raise LLMUnavailableError(
                "Local LoRA adapter could not be loaded. Install GPU dependencies and verify the adapter path."
            ) from error

    def generate(self, schema: type[StructuredResult], context: dict[str, Any]) -> StructuredResult:
        self._load()
        prompt = (
            "Return only a JSON object matching this schema.\n"
            f"Schema: {json.dumps(schema.model_json_schema())}\n"
            f"Context: {json.dumps(context, default=str)}\nJSON:"
        )
        try:
            encoded = self._tokenizer(prompt, return_tensors="pt").to(self._model.device)
            generated = self._model.generate(
                **encoded, max_new_tokens=self.max_new_tokens, do_sample=False
            )
            response = self._tokenizer.decode(
                generated[0][encoded.input_ids.shape[1] :], skip_special_tokens=True
            ).strip()
            start, end = response.find("{"), response.rfind("}")
            if start < 0 or end < start:
                raise ValueError("No JSON object in local adapter response.")
            result = schema.model_validate_json(response[start : end + 1])
            return result.model_copy(update={"model_name": self.model_name, "fallback_used": False})
        except Exception as error:
            raise LLMUnavailableError(
                "Local LoRA adapter returned invalid structured output."
            ) from error


def get_llm_client() -> LLMClient:
    settings = get_settings()
    mode = settings.llm_mode.lower()
    if mode == "local_lora":
        if not settings.local_lora_adapter_path:
            raise LLMUnavailableError("LOCAL_LORA_ADAPTER_PATH is required for local_lora mode.")
        return LocalLoraLLMClient(
            model_name=settings.llm_model,
            adapter_path=settings.local_lora_adapter_path,
            max_new_tokens=settings.local_lora_max_new_tokens,
        )
    if mode not in {"base", "external"}:
        raise LLMUnavailableError("LLM_MODE must be base, external, or local_lora.")
    if mode == "base" and settings.llm_provider.lower() == "mock":
        return MockLLMClient(settings.llm_model)
    if not settings.openai_api_key:
        raise LLMUnavailableError("OPENAI_API_KEY is required for a non-mock LLM provider.")
    return OpenAICompatibleLLMClient(
        api_key=settings.openai_api_key,
        model_name=settings.llm_model,
        base_url=settings.llm_base_url,
        temperature=settings.llm_temperature,
    )
