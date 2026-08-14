"""
Статистика и калибровка модели.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.statistics import all_statistics

router = APIRouter()


@router.get("/statistics")
def get_statistics(db: Session = Depends(get_db)):
    return all_statistics(db)


@router.get("/statistics/calibration")
def get_calibration(db: Session = Depends(get_db)):
    stats = all_statistics(db)
    return {
        "live": stats["live"]["calibration"],
        "backtest": stats["backtest"]["calibration"],
    }
