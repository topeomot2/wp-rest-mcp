"""Configuration loaded from environment variables (or a local .env file)."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """WordPress connection settings.

    Read from ``WP_URL``, ``WP_USERNAME`` and ``WP_APP_PASSWORD``, plus the optional
    ``WP_TIMEOUT``, ``WP_UPLOAD_TIMEOUT``, ``WP_MAX_UPLOAD_MB`` and ``WP_UPLOAD_DIRS``.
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
    upload_timeout: float = Field(default=300.0, gt=0)
    max_upload_mb: float = Field(default=50.0, gt=0)
    upload_dirs: Annotated[list[Path], NoDecode] = Field(
        default_factory=list[Path],
        description=(
            "Folders that media uploads may read from, separated like PATH. "
            "Empty allows any folder that passes the other upload checks."
        ),
    )

    @field_validator("upload_dirs", mode="before")
    @classmethod
    def _split_upload_dirs(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(os.pathsep) if part.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return settings, loaded once from the environment."""
    return Settings()  # pyright: ignore[reportCallIssue]
