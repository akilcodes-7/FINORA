from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: str = "development"  # development, local, test, staging, production
    database_url: str = "sqlite:///./finora.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000"
    max_upload_bytes: int = 5 * 1024 * 1024
    anomaly_spike_pct: str = "25"
    secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days
    dev_auth_bypass_enabled: bool = False
    shadow_mode_enabled: bool = True
    shadow_model_version: str = "transaction_classifier_v1"
    shadow_high_confidence_threshold: float = 0.85
    shadow_v2_enabled: bool = True
    shadow_v2_model_version: str = "transaction_classifier_v2"
    shadow_v2_high_confidence_threshold: float = 0.85
    finora_ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    grok_api_key: str = ""
    grok_model: str = "grok-3-mini"
    ai_enabled: bool = True
    ai_timeout_seconds: float = 10.0
    ai_max_retries: int = 2
    ai_rate_limit_rpm: int = 30
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production_like(self) -> bool:
        return self.environment.strip().lower() in ("production", "prod", "staging")

    @property
    def is_local_dev(self) -> bool:
        return self.environment.strip().lower() in ("development", "dev", "local")

    def validate_security_settings(self) -> None:
        """Fail startup if production/staging lacks a strong secret or attempts auth bypass."""
        if self.is_production_like:
            if self.dev_auth_bypass_enabled:
                raise RuntimeError(
                    "Security violation: DEV_AUTH_BYPASS_ENABLED cannot be enabled in production or staging."
                )
            key = (self.secret_key or "").strip()
            if not key or len(key) < 32 or "replace_with" in key.lower() or "changeme" in key.lower():
                raise RuntimeError(
                    "Security violation: SECRET_KEY must be explicitly configured with at least 32 characters in production or staging."
                )


settings = Settings()
