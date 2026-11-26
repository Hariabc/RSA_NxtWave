"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the stateless RSA Studio API (Groq primary, OpenAI compatible)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Groq configuration (primary)
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_base_url: str = Field(
        default="https://api.groq.com/openai/v1",
        alias="GROQ_BASE_URL",
    )
    groq_transcription_model: str = Field(
        default="whisper-large-v3-turbo",
        alias="GROQ_TRANSCRIPTION_MODEL",
    )
    groq_text_model: str = Field(
        default="openai/gpt-oss-120b",
        alias="GROQ_TEXT_MODEL",
    )

    # Optional OpenAI fallback configuration
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_transcription_model: str = Field(
        default="gpt-4o-mini-transcribe",
        alias="OPENAI_TRANSCRIPTION_MODEL",
    )
    openai_text_model: str = Field(
        default="gpt-4o-mini",
        alias="OPENAI_TEXT_MODEL",
    )

    frontend_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="FRONTEND_ORIGINS",
    )
    max_upload_mb: int = Field(default=24, ge=1, le=25, alias="MAX_UPLOAD_MB")
    rate_limit_per_minute: int = Field(default=30, ge=0, alias="RATE_LIMIT_PER_MINUTE")
    access_passcode: str = Field(default="", alias="ACCESS_PASSCODE")
    google_client_id: str = Field(default="", alias="GOOGLE_CLIENT_ID")
    static_dir: str = Field(default="static", alias="STATIC_DIR")

    @staticmethod
    def _is_valid_key(key: str) -> bool:
        cleaned = (key or "").strip()
        return bool(
            cleaned
            and not cleaned.startswith("gsk_your-")
            and not cleaned.startswith("sk-your-")
        )

    @property
    def active_provider(self) -> str:
        if self._is_valid_key(self.groq_api_key):
            return "groq"
        if self._is_valid_key(self.openai_api_key):
            return "openai"
        return "groq"

    @property
    def ai_configured(self) -> bool:
        return self._is_valid_key(self.groq_api_key) or self._is_valid_key(self.openai_api_key)

    @property
    def active_transcription_model(self) -> str:
        if self.active_provider == "openai":
            return self.openai_transcription_model
        return self.groq_transcription_model

    @property
    def active_text_model(self) -> str:
        if self.active_provider == "openai":
            return self.openai_text_model
        return self.groq_text_model

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def allowed_origins(self) -> list[str]:
        origins = [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
