
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _list(v: str | None) -> list[str]:
    return [x.strip() for x in (v or "").split(",") if x.strip()]


@dataclass
class Settings:
    supabase_url: str | None = field(
        default_factory=lambda: os.getenv("SUPABASE_URL")
    )
    supabase_key: str | None = field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    )

    # Existing Vapi configuration — unchanged
    vapi_public_key: str | None = field(
        default_factory=lambda: os.getenv("VAPI_PUBLIC_KEY")
    )
    vapi_private_key: str | None = field(
        default_factory=lambda: os.getenv("VAPI_PRIVATE_KEY")
    )
    vapi_assistant_id: str | None = field(
        default_factory=lambda: os.getenv("VAPI_PRIMARY_ASSISTANT_ID")
    )
    vapi_webhook_secret: str | None = field(
        default_factory=lambda: os.getenv("VAPI_WEBHOOK_SECRET")
    )

    # Gemini LLM configuration
    gemini_api_key: str | None = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY")
    )
    gemini_model: str = field(
        default_factory=lambda: os.getenv(
            "GEMINI_MODEL", "gemini-2.5-flash"
        )
    )

    cors_origins: list[str] = field(
        default_factory=lambda: _list(
            os.getenv("CORS_ORIGINS", "http://localhost:3000")
        )
    )
    admin_token: str | None = field(
        default_factory=lambda: os.getenv("DASHBOARD_TOKEN")
    )


settings = Settings()
