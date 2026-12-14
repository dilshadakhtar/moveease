from functools import lru_cache
from pathlib import Path
from typing import Any, Dict
import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./moveease.db"
    encryption_key: str = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
    ollama_base_url: str = "http://localhost:11434"
    ollama_reasoning_model: str = "qwen2.5:14b"
    ollama_vision_model: str = "llama3.2-vision"
    ollama_embed_model: str = "nomic-embed-text"
    community_config_dir: str = "./config/communities"
    upload_dir: str = "./uploads"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    return settings


def load_community_config(community_id: str = "comm_peb_01") -> Dict[str, Any]:
    settings = get_settings()
    config_dir = Path(settings.community_config_dir)
    if not config_dir.exists():
        config_dir = Path(__file__).resolve().parents[2] / "config" / "communities"

    for yaml_file in config_dir.glob("*.yaml"):
        with open(yaml_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if data and data.get("community_id") == community_id:
                return data
    raise FileNotFoundError(f"Community config not found for {community_id}")
