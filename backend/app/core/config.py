from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://leadops:change-me-local-only@postgres:5432/leadops"
    database_pool_size: int = 5
    database_max_overflow: int = 10
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    auth_rate_limit_attempts: int = 5
    auth_rate_limit_window_seconds: int = 60
    trust_proxy_headers: bool = False
    llm_provider: str = "mock"
    llm_mode: str = "base"
    llm_model: str = "leadops-deterministic-mock"
    openai_api_key: str | None = None
    llm_base_url: str | None = None
    llm_temperature: float = 0.0
    llm_timeout_seconds: float = 20.0
    llm_max_retries: int = 2
    local_lora_adapter_path: str | None = None
    local_lora_max_new_tokens: int = 500
    embedding_provider: str = "mock"
    embedding_model: str = "leadops-deterministic-128"
    embedding_dimensions: int = 128
    knowledge_chunk_size: int = 800
    knowledge_chunk_overlap: int = 120
    knowledge_storage_dir: str = "data/uploads"
    knowledge_max_upload_bytes: int = 10_000_000
    knowledge_exact_search_threshold: int = 1_000
    outreach_daily_limit: int = 50
    outreach_per_lead_limit: int = 3
    dry_run_mode: bool = True
    fake_email_simulate_failure: bool = False
    n8n_webhook_url: str | None = None
    n8n_timeout_seconds: float = 5.0
    n8n_max_retries: int = 2
    n8n_retry_base_seconds: float = 0.25

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def reject_insecure_production_defaults(self) -> "Settings":
        if self.app_env.lower() in {"production", "prod"} and (
            len(self.jwt_secret_key) < 32 or self.jwt_secret_key.startswith("replace-with-")
        ):
            raise ValueError(
                "Production requires a unique JWT_SECRET_KEY of at least 32 characters."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
