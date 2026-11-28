"""Environment-driven settings. Never log secret values."""
import os
from dataclasses import dataclass

APP_VERSION = "0.1.0"


@dataclass(frozen=True)
class Settings:
    app_env: str
    ai_base_url: str
    ai_key: str
    ai_model: str
    enable_cloud_ai: bool
    ingest_token: str = ""

    @property
    def cloud_ai_configured(self) -> bool:
        return self.enable_cloud_ai and bool(self.ai_base_url) and bool(self.ai_key)


def get_settings() -> Settings:
    return Settings(
        app_env=os.environ.get("APP_ENV", "development"),
        ai_base_url=os.environ.get("HACKATHON_AI_BASE_URL", ""),
        ai_key=os.environ.get("HACKATHON_AI_KEY", ""),
        ai_model=os.environ.get("HACKATHON_AI_MODEL", "claude-sonnet"),
        enable_cloud_ai=os.environ.get("ENABLE_CLOUD_AI", "false").lower() == "true",
        ingest_token=os.environ.get("INGEST_TOKEN", ""),
    )
