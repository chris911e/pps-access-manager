from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables or a `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "PPS Access Manager"
    app_version: str = "0.1.0"

    # DEBUG also shows successful health checks.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # No default on purpose: anyone who knows the secret can sign in as anyone.
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    registration_key_expire_days: int = 7
    session_expire_hours: int = 12

    # Browsers send Secure cookies only over HTTPS. Turn this off only for local development.
    cookie_secure: bool = True

    # SQLite for development. The Docker image has no default, so that forgetting to set it can't
    # lead to data that disappears with the container.
    database_url: str = Field(default="sqlite:///./auth.db", min_length=1)
    # The built frontend. The default fits a checkout of this repository.
    frontend_dir: Path = Path(__file__).parents[3] / "frontend" / "dist"

    # Admin account created at startup; skipped unless both email and password are set.
    # The account with this email always gets the admin role.
    admin_email: str | None = None
    admin_password: str | None = None

    # Optional test account with the normal user role, created the same way. Not for production.
    test_user_email: str | None = None
    test_user_password: str | None = None

    @property
    def session_cookie_name(self) -> str:
        # Browsers accept the __Host- prefix only on Secure cookies set by this exact host.
        return "__Host-session" if self.cookie_secure else "session"


@lru_cache
def get_settings() -> Settings:
    return Settings()
