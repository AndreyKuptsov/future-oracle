"""
Статистика качества модели: accuracy, Brier Score, Log Loss, калибровка,
сравнение с baseline (сам рыночный prior). Считается из prediction_results
(живые прогнозы) и backtest_results (бэктест по закрытым рынкам).
"""
from sqlalchemy.orm import Session

from app.models.tables import BacktestResult, Prediction, PredictionResult


def _live_rows(db: Session) -> list[dict]:
    rows = db.query(PredictionResult, Prediction).join(Prediction).all()
    out = []
    for res, pred in rows:
        out.append({
            "predicted_probability": pred.predicted_probability,
            "actual_outcome": res.actual_outcome,
            "is_correct": res.is_correct,
            "brier_score": res.brier_score,
            "log_loss": res.log_loss,
        })
    return out


def _backtest_rows(db: Session) -> list[dict]:
    out = []
    for r in db.query(BacktestResult).all():
        out.append({
            "predicted_probability": r.predicted_probability,
            "actual_outcome": r.actual_outcome,
            "is_correct": r.is_correct,
            "brier_score": r.brier_score,
            "log_loss": getattr(r, "log_loss", None),
            "prior": r.market_prior,
        })
    return out


def _aggregate(rows: list[dict]) -> dict:
    if not rows:
        return {"count": 0}
    correct = sum(1 for r in rows if r["is_correct"])
    briers = [r["brier_score"] for r in rows]
    logs = [r["log_loss"] for r in rows if r["log_loss"] is not None]
    return {
        "count": len(rows),
        "accuracy_pct": round(correct / len(rows) * 100.0, 1),
        "brier_score": round(sum(briers) / len(briers), 4),
        "log_loss": round(sum(logs) / len(logs), 4) if logs else None,
    }


def _baseline(rows: list[dict]) -> dict | None:
    """Базовая линия: рыночный prior как «прогноз» (там, где prior сохранён)."""
    with_prior = [r for r in rows if "prior" in r]
    if not with_prior:
        return None
    acc = 0.0
    briers = []
    for r in with_prior:
        p = max(0.0001, min(0.9999, r["prior"]))
        predicted_yes = p >= 0.5
        actual_yes = r["actual_outcome"] == "YES"
        acc += int(predicted_yes == actual_yes)
        briers.append((p - (1.0 if actual_yes else 0.0)) ** 2)
    return {
        "count": len(with_prior),
        "accuracy_pct": round(acc / len(with_prior) * 100.0, 1),
        "brier_score": round(sum(briers) / len(briers), 4),
    }


def _calibration(rows: list[dict]) -> list[dict]:
    bins = {}
    for r in rows:
        p = r["predicted_probability"]
        bucket = min(int(p * 10), 9)
        bins.setdefault(bucket, []).append(r["is_correct"])
    out = []
    for bucket in sorted(bins):
        hits = bins[bucket]
        out.append({
            "bin": bucket,
            "range": f"{bucket / 10:.1f}–{min(bucket / 10 + 0.1, 1.0):.1f}",
            "count": len(hits),
            "mean_probability": round((bucket + 0.5) / 10.0, 2),
            "actual_frequency": round(sum(hits) / len(hits), 3),
        })
    return out


def live_statistics(db: Session) -> dict:
    rows = _live_rows(db)
    return {
        "type": "live",
        **_aggregate(rows),
        "calibration": _calibration(rows),
        "baseline": _baseline(rows),
    }


def backtest_statistics(db: Session) -> dict:
    rows = _backtest_rows(db)
    return {
        "type": "backtest",
        **_aggregate(rows),
        "calibration": _calibration(rows),
        "baseline": _baseline(rows),
    }


def all_statistics(db: Session) -> dict:
    return {
        "live": live_statistics(db),
        "backtest": backtest_statistics(db),
    }
