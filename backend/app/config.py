from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./modelaxis.db"
    redis_url: str = ""
    encryption_key: str = ""
    cookie_secure: bool = False
    frontend_origin: str = "http://localhost:3000"
    ollama_url: str = "http://localhost:11434/v1"
    ollama_models: str = "qwen2.5:0.5b"
    openai_models: str = ""
    rate_limit: int = 60
    environment: str = "development"
    model_catalogue_json: str = "[]"
    custom_provider_endpoints: str = "{}"
    custom_provider_hosts: str = ""
    embedding_model: str = "all-minilm"
    embedding_dimensions: int = 384
    quality_version: str = ""
    quality_key: str = ""
    quality_provider_versions: str = "{}"
    local_qualification: float = 0.0
    provider_timeout: float = 90
    circuit_failures: int = 3
    circuit_cooldown: int = 30
    artifact_signing_key: str = ""
    max_body_bytes: int = 2_000_000
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/auth/google/callback"
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id: str = ""
    metrics_token: str = ""

    def validate_production(self):
        if self.environment == "production":
            if (
                not self.frontend_origin.startswith("https://")
                or not self.cookie_secure
                or not self.redis_url
                or not self.database_url.startswith("postgresql")
                or not self.encryption_key
            ):
                raise RuntimeError(
                    "Production requires an HTTPS origin, PostgreSQL, Redis, secure cookies and an encryption key"
                )


@lru_cache
def settings():
    return Settings()
