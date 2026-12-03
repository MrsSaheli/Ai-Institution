from __future__ import annotations

import os
from dataclasses import dataclass, field


def _list(v: str | None) -> list[str]:
    return [x.strip() for x in (v or "").split(",") if x.strip()]


@dataclass
class Settings:
    supabase_url: str | None = field(default_factory=lambda: os.getenv("SUPABASE_URL"))
    supabase_key: str | None = field(default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY"))
    vapi_public_key: str | None = field(default_factory=lambda: os.getenv("VAPI_PUBLIC_KEY"))
    vapi_private_key: str | None = field(default_factory=lambda: os.getenv("VAPI_PRIVATE_KEY"))
    vapi_assistant_id: str | None = field(default_factory=lambda: os.getenv("VAPI_PRIMARY_ASSISTANT_ID"))
    vapi_webhook_secret: str | None = field(default_factory=lambda: os.getenv("VAPI_WEBHOOK_SECRET"))
    openai_api_key: str | None = field(default_factory=lambda: os.getenv("OPENAI_API_KEY"))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    cors_origins: list[str] = field(default_factory=lambda: _list(os.getenv("CORS_ORIGINS", "http://localhost:3000")))
    admin_token: str | None = field(default_factory=lambda: os.getenv("DASHBOARD_TOKEN"))


settings = Settings()
