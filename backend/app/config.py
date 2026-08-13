"""
Настройки приложения. Читаются из .env (см. .env.example).
"""
import json
from pathlib import Path
from pydantic_settings import BaseSettings

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class Settings(BaseSettings):
    database_url: str = "sqlite:///./future_oracle.db"

    llm_api_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "glm-5.2"

    fetch_interval_minutes: int = 60

    class Config:
        env_file = ".env"


settings = Settings()


def load_weights() -> dict:
    """Загружает конфиг весов алгоритма. Формула нигде не хардкодится в коде."""
    with open(CONFIG_DIR / "weights.json", "r", encoding="utf-8") as f:
        return json.load(f)
