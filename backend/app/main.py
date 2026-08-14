"""
Точка входа приложения. Запуск: uvicorn app.main:app --reload

При старте:
1. Применяет schema.sql (создаёт таблицы, если их ещё нет).
2. Запускает APScheduler — раз в FETCH_INTERVAL_MINUTES гоняет пайплайн:
   синхронизация рынков Polymarket -> история цен -> новости -> признаки ->
   прогнозы -> проверка закрытых рынков.
"""
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routers import admin, markets, predictions, statistics
from app.services.pipeline import run_full_pipeline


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

app.include_router(markets.router)
app.include_router(predictions.router)
app.include_router(statistics.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/internal/run-pipeline")
def trigger_pipeline():
    """Ручной запуск пайплайна — для демонстрации без ожидания часа."""
    return run_full_pipeline()
