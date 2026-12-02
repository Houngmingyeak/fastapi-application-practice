from functools import lru_cache
from pathlib import Path

from pydantic import EmailStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application and SMTP mail configuration loaded from environment variables."""

    APP_NAME: str = "Email Service API"
    APP_VERSION: str = "1.0.0"

    MAIL_USERNAME: str = "test@example.com"
    MAIL_PASSWORD: str = "secret"
    MAIL_FROM: EmailStr = "noreply@example.com"
    MAIL_FROM_NAME: str = "FastAPI Email Service"
    MAIL_PORT: int = 1025
    MAIL_SERVER: str = "localhost"
    MAIL_STARTTLS: bool = False
    MAIL_SSL_TLS: bool = False
    USE_CREDENTIALS: bool = False
    VALIDATE_CERTS: bool = False
    SUPPRESS_SEND: bool = False

    MAX_ATTACHMENT_SIZE_MB: int = 5
    TEMPLATE_FOLDER: Path = Path(__file__).resolve().parent / "templates" / "email"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
