from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    app_name: str = "AI-Driven Secure Video Interview Assessment"
    environment: str = "development"
    secret_key: str = Field(default="change-me")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/recruitment_ai"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    upload_dir: str = "/tmp/recruitment_uploads"
    frontend_base_url: str = "http://localhost:5173"
    email_from: str = "no-reply@example.com"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    llm_provider: str = "local"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    llama_base_url: str | None = None
    avatar_provider: str = "local"
    azure_speech_key: str | None = None
    azure_speech_region: str | None = None
    elevenlabs_api_key: str | None = None
    heygen_api_key: str | None = None
    did_api_key: str | None = None
    multimodal_model_path: str | None = None
    misuse_behavior_model_path: str | None = "ai_service/artifacts/student_suspicious_behavior.joblib"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
