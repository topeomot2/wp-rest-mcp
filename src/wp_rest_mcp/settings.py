"""Configuration loaded from environment variables (or a local .env file)."""

from functools import lru_cache

from pydantic import AnyHttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """WordPress connection settings.

    Read from ``WP_URL``, ``WP_USERNAME`` and ``WP_APP_PASSWORD``.
    """

    model_config = SettingsConfigDict(
        env_prefix="WP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    url: AnyHttpUrl
    username: str
    app_password: SecretStr
    timeout: float = 30.0


@lru_cache
def get_settings() -> Settings:
    """Return settings, loaded once from the environment."""
    return Settings()  # pyright: ignore[reportCallIssue]
