"""
Настройки приложения. Читаются из .env (см. .env.example) + конфиг модели
в config/model.json (единственное место, где живут веса/пороги алгоритма).
"""
import json
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "sqlite:///./future_oracle.db"

    polymarket_gamma_url: str = "https://gamma-api.polymarket.com"
    polymarket_clob_url: str = "https://clob.polymarket.com"
    gdelt_url: str = "https://api.gdeltproject.org/api/v2/doc/doc"

    # Сколько активных рынков тянем за один sync (сортируем по объёму)
    active_markets_limit: int = 60
    # Сколько resolved-рынков тянем для бэктеста
    backtest_markets_limit: int = 25
    # Частота фонового пайплайна, минуты
    fetch_interval_minutes: int = 60
    # Пауза между запросами к GDELT (лимит — 1 запрос в 5 секунд)
    gdelt_sleep_seconds: float = 5.5
    # Ширина снапшотов истории цен (минуты между точками CLOB)
    price_fidelity_minutes: int = 3600


settings = Settings()


def load_model_config() -> dict:
    """Загружает конфиг модели. Формула нигде не хардкодится в коде."""
    with open(CONFIG_DIR / "model.json", "r", encoding="utf-8") as f:
        return json.load(f)
