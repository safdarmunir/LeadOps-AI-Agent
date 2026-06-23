from app.core.config import get_settings
from app.llm.client import LocalLoraLLMClient, MockLLMClient, get_llm_client


def test_base_mode_keeps_deterministic_mock_default(monkeypatch) -> None:
    monkeypatch.setenv("LLM_MODE", "base")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    get_settings.cache_clear()
    assert isinstance(get_llm_client(), MockLLMClient)
    get_settings.cache_clear()


def test_local_lora_mode_is_explicit_and_does_not_load_gpu_at_startup(monkeypatch) -> None:
    monkeypatch.setenv("LLM_MODE", "local_lora")
    monkeypatch.setenv("LLM_MODEL", "synthetic-base-model")
    monkeypatch.setenv("LOCAL_LORA_ADAPTER_PATH", "ml/artifacts/test-adapter")
    get_settings.cache_clear()
    client = get_llm_client()
    assert isinstance(client, LocalLoraLLMClient)
    assert client.adapter_path.endswith("test-adapter")
    get_settings.cache_clear()
