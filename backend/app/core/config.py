from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    upload_dir: str = "data/uploads"
    output_dir: str = "data/outputs"

    # OpenAI-compatible API（本地可接 Ollama / 云端 LLM）
    llm_api_key: str = "ollama"
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_model: str = "qwen2.5:7b"
    llm_enabled: bool = False  # 无模型时走规则 Agent，便于先调试

    project_root: Path = Path(__file__).resolve().parents[2]


settings = Settings()
