"""
Application configuration using Pydantic Settings.
All values are read from environment variables or .env file.
No secrets are hard-coded.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from sqlalchemy.engine import URL, make_url
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """LLM / LiteLLM configuration."""

    model: str = Field(default="gemini/gemini-3.8-flash", alias="LITELLM_MODEL")
    fallback_model: str = Field(
        default="gemini/gemini-3.5-flash-lite", alias="LITELLM_FALLBACK_MODEL"
    )
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_model: str = Field(default="groq/openai/gpt-oss-120b", alias="GROQ_MODEL")
    max_tokens: int = Field(default=4096, alias="LITELLM_MAX_TOKENS")
    temperature: float = Field(default=0.0, alias="LITELLM_TEMPERATURE")
    timeout: int = Field(default=60, alias="LITELLM_TIMEOUT")
    max_retries: int = Field(default=3, alias="LITELLM_MAX_RETRIES")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def has_valid_google_key(self) -> bool:
        key = (self.google_api_key or "").strip()
        return bool(key and key not in {"your_google_api_key_here", "test_key", "replace_me"})

    @property
    def has_valid_groq_key(self) -> bool:
        key = (self.groq_api_key or "").strip()
        return bool(key and key not in {"your_groq_api_key_here", "test_key", "replace_me"})


class DatabaseSettings(BaseSettings):
    """PostgreSQL / SQLAlchemy configuration."""

    host: str = Field(default="localhost", alias="POSTGRES_HOST")
    port: int = Field(default=5432, alias="POSTGRES_PORT")
    name: str = Field(default="sales_ai", alias="POSTGRES_DB")
    user: str = Field(default="postgres", alias="POSTGRES_USER")
    password: str = Field(default="replace_me", alias="POSTGRES_PASSWORD", repr=False)
    url: str = Field(default="", alias="DATABASE_URL")
    sqlite_path: str = Field(default="data/sales_ai.db", alias="SQLITE_DATABASE_PATH")
    pool_size: int = Field(default=10, alias="DATABASE_POOL_SIZE")
    max_overflow: int = Field(default=20, alias="DATABASE_MAX_OVERFLOW")
    echo: bool = Field(default=False, alias="DATABASE_ECHO")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def sqlalchemy_url(self) -> URL:
        """Build a safely escaped psycopg 3 async URL, unless DATABASE_URL overrides it."""
        raw = self.url.strip()
        if raw:
            parsed = make_url(raw)
            if parsed.drivername in {
                "postgres",
                "postgresql",
                "postgresql+asyncpg",
                "postgresql+psycopg2",
            }:
                parsed = parsed.set(drivername="postgresql+psycopg")
            return parsed
        return URL.create("sqlite", database=self.sqlite_path)


class RAGSettings(BaseSettings):
    """RAG pipeline configuration."""

    chunk_size: int = Field(default=512, alias="RAG_CHUNK_SIZE")
    chunk_overlap: int = Field(default=64, alias="RAG_CHUNK_OVERLAP")
    top_k: int = Field(default=10, alias="RAG_TOP_K")
    rerank_top_k: int = Field(default=5, alias="RAG_RERANK_TOP_K")
    rrf_k: int = Field(default=60, alias="RAG_RRF_K")
    embedding_model: str = Field(default="models/gemini-embedding-001", alias="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(default=768, alias="EMBEDDING_DIMENSIONS")
    storage_backend: Literal["postgres", "memory"] = Field(
        default="memory", alias="RAG_STORAGE_BACKEND"
    )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class ObservabilitySettings(BaseSettings):
    """Observability configuration."""

    langsmith_api_key: str = Field(default="", alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(default="sales-ai-agents", alias="LANGSMITH_PROJECT")
    langchain_tracing_v2: bool = Field(default=False, alias="LANGCHAIN_TRACING_V2")

    otel_endpoint: str = Field(default="http://localhost:4317", alias="OTEL_EXPORTER_OTLP_ENDPOINT")
    otel_service_name: str = Field(default="sales-ai-agents", alias="OTEL_SERVICE_NAME")
    otel_enabled: bool = Field(default=False, alias="OTEL_ENABLED")

    prometheus_port: int = Field(default=9090, alias="PROMETHEUS_PORT")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class MCPSettings(BaseSettings):
    """MCP gateway configuration."""

    timeout_seconds: int = Field(default=30, alias="MCP_TIMEOUT_SECONDS")
    use_mock: bool = Field(default=True, alias="MCP_USE_MOCK")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class AppSettings(BaseSettings):
    """Top-level application settings."""

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", alias="LOG_LEVEL"
    )
    log_format: Literal["json", "console"] = Field(default="console", alias="LOG_FORMAT")
    environment: Literal["development", "staging", "production"] = Field(
        default="development", alias="ENVIRONMENT"
    )
    debug: bool = Field(default=False, alias="DEBUG")
    secret_key: str = Field(default="change_this_in_production", alias="SECRET_KEY")
    brand_name: str = Field(default="SalesPilot AI", alias="BRAND_NAME")
    access_token_expire_minutes: int = Field(default=15, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_days: int = Field(default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    storage_backend: Literal["local", "s3"] = Field(default="local", alias="STORAGE_BACKEND")
    upload_dir: str = Field(default="data/uploads", alias="UPLOAD_DIR")
    max_upload_size_mb: int = Field(default=10, alias="MAX_UPLOAD_SIZE_MB")
    s3_bucket: str = Field(default="", alias="S3_BUCKET")

    approval_required: bool = Field(default=True, alias="APPROVAL_REQUIRED")
    approval_timeout_seconds: int = Field(default=3600, alias="APPROVAL_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class EmailSettings(BaseSettings):
    """Outbound SMTP / email dispatch configuration."""

    backend: Literal["mock", "smtp"] = Field(default="mock", alias="EMAIL_BACKEND")
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD", repr=False)
    smtp_use_tls: bool = Field(default=True, alias="SMTP_USE_TLS")
    smtp_use_ssl: bool = Field(default=False, alias="SMTP_USE_SSL")
    smtp_timeout_seconds: int = Field(default=15, alias="SMTP_TIMEOUT_SECONDS")
    from_address: str = Field(default="", alias="EMAIL_FROM_ADDRESS")
    from_name: str = Field(default="SalesPilot AI", alias="EMAIL_FROM_NAME")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class ReminderSettings(BaseSettings):
    """Reminder scheduler, timezone, locking, and rate-limiting settings."""

    redis_url: str = Field(default="", alias="REDIS_URL")
    scheduler_enabled: bool = Field(default=True, alias="REMINDER_SCHEDULER_ENABLED")
    tick_seconds: int = Field(default=60, alias="REMINDER_TICK_SECONDS")
    batch_size: int = Field(default=100, alias="REMINDER_BATCH_SIZE")
    default_timezone: str = Field(default="Asia/Kolkata", alias="REMINDER_DEFAULT_TIMEZONE")
    max_retries: int = Field(default=3, alias="REMINDER_MAX_RETRIES")
    rate_limit_per_minute: int = Field(default=20, alias="REMINDER_RATE_LIMIT_PER_MINUTE")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class Settings:
    """Aggregated settings object — single point of truth."""

    def __init__(self) -> None:
        self.app = AppSettings()
        self.llm = LLMSettings()
        self.database = DatabaseSettings()
        self.rag = RAGSettings()
        self.observability = ObservabilitySettings()
        self.mcp = MCPSettings()
        self.email = EmailSettings()
        self.reminders = ReminderSettings()

    @property
    def is_production(self) -> bool:
        return self.app.environment == "production"

    @property
    def is_development(self) -> bool:
        return self.app.environment == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached Settings singleton."""
    return Settings()
