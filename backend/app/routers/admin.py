"""
Админ-эндпоинты: ручной запуск пайплайна, бэктеста, проверки прогнозов.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import resolve
from app.services.backtest import run_backtest
from app.services.pipeline import run_full_pipeline

router = APIRouter()


@router.post("/admin/sync")
def admin_sync(db: Session = Depends(get_db)):
    """Полный цикл: рынки -> цены -> новости -> прогнозы -> проверка."""
    result = run_full_pipeline()
    return {"status": "sync executed", **result}


@router.post("/admin/backtest")
def admin_backtest(limit: int | None = None, db: Session = Depends(get_db)):
    result = run_backtest(db, limit)
    return {"status": "backtest executed", **result}


@router.post("/admin/resolve")
def admin_resolve(db: Session = Depends(get_db)):
    resolved = resolve.resolve_markets(db)
    return {"status": "resolve executed", "resolved": resolved}
