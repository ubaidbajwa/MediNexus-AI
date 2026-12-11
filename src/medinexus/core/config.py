"""Centralized and validated application configuration."""

from functools import lru_cache
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from medinexus.core.resource_config import ResourceLimits


class Settings(BaseSettings, ResourceLimits):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    # Application configuration
    app_name: str = "MediNexus AI"
    app_env: Literal["development", "staging", "production"] = "development"
    app_debug: bool = False
    app_version: str = "0.1.0"

    # API configuration
    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)
    api_v1_prefix: str = "/api/v1"

    # Logging configuration
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Cost governance
    allow_paid_services: bool = False

    # Network security
    trusted_hosts: tuple[str, ...] = (
        "localhost",
        "127.0.0.1",
    )

    cors_allowed_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )

    cors_allowed_methods: tuple[str, ...] = (
        "GET",
        "POST",
    )

    cors_allowed_headers: tuple[str, ...] = (
        "Content-Type",
        "Authorization",
    )

    cors_allow_credentials: bool = False

    @model_validator(mode="after")
    def validate_security_policy(self) -> Self:
        """Reject unsafe application configuration."""

        if self.app_env != "development" and self.app_debug:
            raise ValueError("Debug mode is prohibited outside development.")

        if self.app_env == "development":
            if self.app_host not in {"127.0.0.1", "localhost", "::1"}:
                raise ValueError("Development server must use a loopback address.")

        if self.allow_paid_services:
            raise ValueError("Paid services are disabled during MVP development.")

        if not self.trusted_hosts:
            raise ValueError("At least one trusted host is required.")

        for host in self.trusted_hosts:
            if (
                not host
                or "*" in host
                or any(char.isspace() for char in host)
                or any(char in host for char in "/:@?#")
            ):
                raise ValueError("Invalid trusted host configuration.")

        if self.app_env != "development":
            if any(
                host.lower() in {"localhost", "127.0.0.1"}
                for host in self.trusted_hosts
            ):
                raise ValueError("Explicit deployment hostnames are required.")

        for origin in self.cors_allowed_origins:
            if "*" in origin:
                raise ValueError("Wildcard CORS origins are prohibited.")

            parsed = urlsplit(origin)

            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
                or any(char.isspace() for char in origin)
            ):
                raise ValueError("Invalid CORS origin configuration.")

            # Accessing port also validates its numeric range.
            _ = parsed.port

            if self.app_env != "development" and parsed.scheme != "https":
                raise ValueError("HTTPS origins are required outside development.")

        for values in (
            self.cors_allowed_methods,
            self.cors_allowed_headers,
        ):
            if any(not value or "*" in value for value in values):
                raise ValueError("Invalid or wildcard CORS permissions.")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached and validated settings instance."""
    return Settings()
