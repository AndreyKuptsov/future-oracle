"""Тесты статистики: accuracy, brier, log loss, калибровка, baseline."""
from app.services.statistics import live_statistics, backtest_statistics
from tests.helpers import (
    add_backtest,
    add_market,
    add_prediction,
    add_result,
)


def test_live_statistics(db):
    m1 = add_market(db, external_id="1", status="closed", resolution="YES")
    m2 = add_market(db, external_id="2", status="closed", resolution="NO")
    p1 = add_prediction(db, m1, probability=0.8, outcome="YES")
    p2 = add_prediction(db, m2, probability=0.9, outcome="YES")  # ошибка
    add_result(db, p1, actual_outcome="YES")
    add_result(db, p2, actual_outcome="NO")

    stats = live_statistics(db)
    assert stats["count"] == 2
    assert stats["accuracy_pct"] == 50.0
    assert 0 < stats["brier_score"] < 1
    assert stats["log_loss"] > 0
    assert len(stats["calibration"]) == 2


def test_live_statistics_empty(db):
    stats = live_statistics(db)
    assert stats["count"] == 0


def test_calibration_buckets(db):
    markets = []
    for i in range(4):
        m = add_market(db, external_id=str(i), status="closed", resolution="YES")
        p = add_prediction(db, m, probability=0.25, outcome="NO")
        add_result(db, p, actual_outcome="YES")  # в корзину [0.2,0.3) — ошибка
        markets.append(m)
    stats = live_statistics(db)
    bucket = stats["calibration"][0]
    assert bucket["range"] == "0.2–0.3"
    assert bucket["count"] == 4
    assert bucket["actual_frequency"] == 0.0


def test_backtest_statistics_with_baseline(db):
    m1 = add_market(db, external_id="1", status="closed", resolution="YES")
    m2 = add_market(db, external_id="2", status="closed", resolution="NO")
    add_backtest(db, m1, probability=0.7, actual_outcome="YES", prior=0.6)
    add_backtest(db, m2, probability=0.6, actual_outcome="NO", prior=0.3)  # модель ошиблась

    stats = backtest_statistics(db)
    assert stats["count"] == 2
    assert stats["accuracy_pct"] == 50.0
    assert stats["baseline"]["count"] == 2
    assert stats["baseline"]["accuracy_pct"] == 100.0  # prior 0.6 и 0.3 оба угадали
