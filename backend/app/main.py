"""
Точка входа приложения. Запуск: uvicorn app.main:app --reload

При старте:
1. Применяет schema.sql (создаёт таблицы, если их ещё нет).
2. Запускает APScheduler — раз в FETCH_INTERVAL_MINUTES гоняет полный пайплайн:
   fetch -> normalize -> predict -> resolve (для всех активов из config/weights.json).
"""
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings, load_weights
from app.database import init_db, SessionLocal
from app.routers import assets
from app.services.normalize import normalize_all
from app.services.predict import calculate_prediction
from app.services.resolve import resolve_due_predictions

# скрипты сбора данных лежат вне app/, импортируем их fetch()-функции напрямую
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.fetch_prices import fetch as fetch_prices
from scripts.fetch_news import fetch as fetch_news
from scripts.fetch_fear_greed import fetch as fetch_fear_greed


def run_full_pipeline():
    """Полный цикл: собрать данные -> нормализовать -> посчитать прогноз -> проверить старые."""
    print("[pipeline] start")
    fetch_prices()
    fetch_news()
    fetch_fear_greed()

    db = SessionLocal()
    try:
        for asset in load_weights()["assets"]:
            normalize_all(db, asset)
            try:
                calculate_prediction(db, asset)
            except ValueError as e:
                print(f"[pipeline] skip {asset}: {e}")
        resolve_due_predictions(db)
    finally:
        db.close()
    print("[pipeline] finished")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler = BackgroundScheduler()
    scheduler.add_job(run_full_pipeline, "interval", minutes=settings.fetch_interval_minutes)
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="Future Oracle API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # для тестового ок, в проде сузить
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(assets.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/internal/run-pipeline")
def trigger_pipeline():
    """Ручной запуск пайплайна — для демонстрации проверяющему без ожидания часа."""
    run_full_pipeline()
    return {"status": "pipeline executed"}
