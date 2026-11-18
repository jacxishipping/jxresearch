"""Application settings loaded from environment variables and YAML configs."""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for JX Research Engine."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: str = Field(default="development")
    app_name: str = Field(default="jx-research-engine")
    log_level: str = Field(default="INFO")
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    cors_origins: str = Field(default="http://localhost:3000")

    # Database & Cache
    database_url: str = Field(default="sqlite+aiosqlite:///./data/jx_research.db")
    database_sync_url: str = Field(default="sqlite:///./data/jx_research.db")
    redis_url: str = Field(default="redis://localhost:6379/0")

    # Auth (OIDC/OAuth2 + Hashed Service API Keys)
    oidc_issuer_url: str = Field(default="https://auth.example.com/realms/jx")
    oidc_audience: str = Field(default="jx-research-engine")
    oidc_jwks_url: str = Field(default="https://auth.example.com/realms/jx/protocol/openid-connect/certs")
    oidc_client_id: str = Field(default="jx-dashboard")
    api_key_pepper: str = Field(default="dev-only-change-in-production")

    # Hybrid AI Model Router
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-pro")
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="qwen2.5:14b")
    vllm_base_url: str = Field(default="")
    vllm_model: str = Field(default="")
    embedding_provider: str = Field(default="gemini")
    embedding_model: str = Field(default="text-embedding-004")
    embedding_dimensions: int = Field(default=768)

    # Temporal Orchestration
    temporal_address: str = Field(default="localhost:7233")
    temporal_namespace: str = Field(default="default")
    temporal_task_queue: str = Field(default="jx-research-queue")
    orchestrator_mode: str = Field(default="local")  # "temporal" or "local"

    # Source Collectors
    firecrawl_api_key: str = Field(default="")
    github_token: str = Field(default="")
    playwright_enabled: bool = Field(default=False)
    user_agent: str = Field(default="JXResearchEngine/1.0 (+https://jxai.example.com/bot)")

    # Object Storage (S3 / Local fallback)
    aws_region: str = Field(default="us-east-2")
    aws_access_key_id: str = Field(default="")
    aws_secret_access_key: str = Field(default="")
    s3_bucket: str = Field(default="")
    s3_endpoint_url: str = Field(default="")
    local_storage_path: str = Field(default="./data/storage")

    # Monitoring
    langfuse_public_key: str = Field(default="")
    langfuse_secret_key: str = Field(default="")
    langfuse_host: str = Field(default="https://cloud.langfuse.com")
    prometheus_enabled: bool = Field(default=True)

    # Security & Sandbox
    sandbox_docker_enabled: bool = Field(default=False)
    sandbox_docker_image: str = Field(default="python:3.12-slim")
    sandbox_timeout_seconds: int = Field(default=15)
    sandbox_memory_limit: str = Field(default="256m")
    max_crawl_pages_per_hour: int = Field(default=200)

    # Config paths
    config_dir: Path = Field(default=Path("configs"))

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def load_yaml_config(filename: str, config_dir: Path | None = None) -> dict[str, Any]:
    """Load a YAML configuration file from the configs directory."""
    base = config_dir or get_settings().config_dir
    path = base / filename
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data if isinstance(data, dict) else {}
