from time import sleep
from typing import Any

import httpx

from app.core.config import get_settings


class N8nWebhookClient:
    def emit(self, event: str, payload: dict[str, Any]) -> None:
        settings = get_settings()
        if not settings.n8n_webhook_url:
            return
        for attempt in range(settings.n8n_max_retries + 1):
            try:
                httpx.post(
                    settings.n8n_webhook_url,
                    json={"event": event, "payload": payload},
                    timeout=httpx.Timeout(settings.n8n_timeout_seconds),
                ).raise_for_status()
                return
            except httpx.HTTPError:
                if attempt == settings.n8n_max_retries:
                    return
                sleep(settings.n8n_retry_base_seconds * (2**attempt))
