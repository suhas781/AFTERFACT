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

    @field_validator("app_port")
    @classmethod
    def validate_port(cls, value: int) -> int:
        if not 1 <= value <= 65535:
            msg = "APP_PORT must be between 1 and 65535"
            raise ValueError(msg)
        return value

    @property
    def sqlalchemy_database_uri(self) -> str:
        return str(self.database_url)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
