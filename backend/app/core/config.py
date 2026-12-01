from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET_PLACEHOLDER = "change_me_local_dev_secret_key_32bytes"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_name: str = "ARTH Project Management Platform"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = False
    database_url: str = "postgresql+psycopg://arth_user:change_me_local_only@localhost:5432/arth_db"
    jwt_secret_key: str = Field(
        default=_DEV_JWT_SECRET_PLACEHOLDER,
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Reject placeholder or weak JWT secrets when running in production."""
        if self.app_env == "production":
            stripped = self.jwt_secret_key.strip()
            if (
                stripped == _DEV_JWT_SECRET_PLACEHOLDER
                or stripped.lower().startswith("change_me")
                or len(stripped) < 32
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong non-placeholder secret "
                    "(at least 32 characters) in production."
                )
        return self


settings = Settings()
