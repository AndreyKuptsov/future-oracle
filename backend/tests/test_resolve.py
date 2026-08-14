"""Тесты разрешения прогнозов (Brier Score, Log Loss, is_correct)."""
from datetime import timedelta

import pytest

from app.services.resolve import resolve_markets
from app.utils import utcnow
from tests.helpers import add_market, add_prediction


def test_resolve_correct_yes(db):
    market = add_market(
        db, status="closed",
        end_at=utcnow() - timedelta(hours=1),
        resolution="YES",
    )
    add_prediction(db, market, probability=0.9, outcome="YES", created_at=utcnow() - timedelta(days=2))

    assert resolve_markets(db) == 1
    p = market.predictions[0]
    assert p.result is not None
    assert p.result.is_correct == 1
    assert p.result.actual_outcome == "YES"
    assert p.result.brier_score == 0.01  # (0.9 - 1)^2
    assert p.result.market_brier is not None


def test_resolve_wrong_with_brier(db):
    market = add_market(
        db, status="closed",
        end_at=utcnow() - timedelta(hours=1),
        resolution="NO",
    )
    add_prediction(db, market, probability=0.8, outcome="YES", created_at=utcnow() - timedelta(days=2))

    assert resolve_markets(db) == 1
    p = market.predictions[0]
    assert p.result.is_correct == 0
    assert p.result.brier_score == pytest.approx(0.64)  # (0.8 - 0)^2
    assert p.result.log_loss > 0


def test_resolve_ignores_prediction_after_close(db):
    market = add_market(
        db, status="closed",
        end_at=utcnow() - timedelta(hours=1),
        resolution="YES",
    )
    add_prediction(db, market, probability=0.9, outcome="YES", created_at=utcnow())  # после закрытия

    assert resolve_markets(db) == 0


def test_resolve_active_market_skipped(db):
    market = add_market(db, status="active", resolution=None)
    add_prediction(db, market, probability=0.6, outcome="YES")
    assert resolve_markets(db) == 0


def test_resolve_idempotent(db):
    market = add_market(
        db, status="closed",
        end_at=utcnow() - timedelta(hours=1),
        resolution="YES",
    )
    add_prediction(db, market, probability=0.7, outcome="YES", created_at=utcnow() - timedelta(days=2))
    assert resolve_markets(db) == 1
    assert resolve_markets(db) == 0
