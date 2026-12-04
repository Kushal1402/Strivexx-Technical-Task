"""Application settings: one object, read from environment variables or the repo-root .env file.

Invalid configuration stops the app at import time (fail fast) instead of failing on first use.
"""

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import NonNegativeInt, PositiveInt, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# app/core/config.py -> apps/api -> repo root.
API_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = API_DIR.parent.parent / ".env"

MIN_JWT_SECRET_LENGTH = 32

# Every route except /healthz lives under this prefix.
API_PREFIX = "/api/v1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        extra="ignore",
        hide_input_in_errors=True,
    )

    APP_ENV: Literal["development", "test", "production"] = "development"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    DATABASE_URL: str = "postgresql+psycopg://auth:auth@localhost:5433/auth"
    TEST_DATABASE_URL: str = "postgresql+psycopg://auth:auth@localhost:5433/auth_test"

    JWT_SECRET: SecretStr
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_TTL_MINUTES: PositiveInt = 15
    REFRESH_TOKEN_TTL_DAYS: PositiveInt = 7
    SESSION_MAX_AGE_DAYS: PositiveInt = 30
    REFRESH_REUSE_GRACE_SECONDS: NonNegativeInt = 10

    COOKIE_SECURE: bool = False
    FRONTEND_URL: str = "http://localhost:3000"
    ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:8000",
    ]

    EMAIL_BACKEND: Literal["console", "smtp"] = "console"
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: PositiveInt = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: SecretStr = SecretStr("")
    SMTP_STARTTLS: bool = False
    EMAIL_FROM: str = "Auth App <no-reply@auth.local>"
    EMAIL_VERIFICATION_TTL_HOURS: PositiveInt = 24
    PASSWORD_RESET_TTL_MINUTES: PositiveInt = 30
    EMAIL_RESEND_COOLDOWN_SECONDS: NonNegativeInt = 60

    LOGIN_MAX_FAILURES_PER_EMAIL: PositiveInt = 5
    LOGIN_MAX_FAILURES_PER_IP: PositiveInt = 20
    LOGIN_WINDOW_MINUTES: PositiveInt = 15

    ADMIN_NAME: str = "Admin"
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: SecretStr = SecretStr("")

    FORWARDED_ALLOW_IPS: str = "*"

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def split_comma_separated(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("JWT_SECRET")
    @classmethod
    def secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(
                f"JWT_SECRET must be at least {MIN_JWT_SECRET_LENGTH} characters "
                "(run `make setup` to generate one)"
            )
        return value

    @model_validator(mode="after")
    def production_is_safe(self) -> Self:
        if self.APP_ENV != "production":
            return self
        problems = []
        if not self.COOKIE_SECURE:
            problems.append("COOKIE_SECURE must be true")
        if "change-me" in self.JWT_SECRET.get_secret_value():
            problems.append("JWT_SECRET is still the placeholder")
        if self.EMAIL_BACKEND == "console":
            problems.append("EMAIL_BACKEND must not be console")
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self


settings = Settings()
