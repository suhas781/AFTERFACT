"""Typed application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the AFTERFACT API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    postgres_db: str = Field(default="afterfact", alias="POSTGRES_DB")
    postgres_user: str = Field(default="afterfact", alias="POSTGRES_USER")
    postgres_password: str = Field(default="replace_with_local_password", alias="POSTGRES_PASSWORD")

    database_url: PostgresDsn = Field(
        default=(
            "postgresql+psycopg://afterfact:replace_with_local_password@127.0.0.1:15432/afterfact"
        ),
        alias="DATABASE_URL",
    )

    source_storage_root: str = Field(default="/data/sources", alias="SOURCE_STORAGE_ROOT")
    max_upload_bytes: int = Field(default=15 * 1024 * 1024, alias="MAX_UPLOAD_BYTES")
    max_pdf_pages: int = Field(default=100, alias="MAX_PDF_PAGES")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    llm_provider_mode: str = Field(default="openai", alias="LLM_PROVIDER_MODE")
    llm_input_cost_per_1m_usd: float | None = Field(default=None, alias="LLM_INPUT_COST_PER_1M_USD")
    llm_output_cost_per_1m_usd: float | None = Field(
        default=None, alias="LLM_OUTPUT_COST_PER_1M_USD"
    )
    llm_max_input_chars: int = Field(default=200_000, alias="LLM_MAX_INPUT_CHARS")
    llm_timeout_seconds: float = Field(default=60.0, alias="LLM_TIMEOUT_SECONDS")

    # Comma-separated browser origins for the React app (local Vite default included).
    cors_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173",
        alias="CORS_ORIGINS",
    )

    @field_validator("app_port")
    @classmethod
    def validate_port(cls, value: int) -> int:
        if not 1 <= value <= 65535:
            msg = "APP_PORT must be between 1 and 65535"
            raise ValueError(msg)
        return value

    @field_validator("max_upload_bytes")
    @classmethod
    def validate_max_upload(cls, value: int) -> int:
        if value < 1:
            msg = "MAX_UPLOAD_BYTES must be positive"
            raise ValueError(msg)
        return value

    @property
    def sqlalchemy_database_uri(self) -> str:
        return str(self.database_url)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
