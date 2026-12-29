from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which LLM answers: "ollama" (local, free, slower) or "groq" (hosted, free tier, fast)
    llm_provider: Literal["ollama", "groq"] = "ollama"

    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen3:8b"
    embed_model: str = "nomic-embed-text"

    groq_api_key: SecretStr | None = None
    groq_model: str = "qwen/qwen3.8-27b"
    groq_requests_per_minute: int = 5  # paced below the free tier (10 requests and 8K tokens per minute)

    warehouse_snapshot: Path = Path("data/snapshot.duckdb")


settings = Settings()
