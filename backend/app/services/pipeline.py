"""
Полный цикл: синхронизация рынков -> история цен -> новости -> признаки ->
прогнозы -> проверка закрытых. Запускается по расписанию и вручную через
POST /api/admin/sync.
"""
from app.database import SessionLocal
from app.services import news as news_service
from app.services import polydata
from app.services import resolve
from app.services.predict import calculate_prediction


def run_full_pipeline() -> dict:
    db = SessionLocal()
    try:
        markets = polydata.sync_active_markets(db)
        if not markets:
            print("[pipeline] нет активных рынков")
            return {"markets": 0, "news": 0, "predictions": 0, "resolved": 0}

        price_ok = 0
        for market in markets:
            try:
                polydata.fetch_price_history(db, market)
                price_ok += 1
            except Exception as e:
                print(f"[pipeline] price history skip {market.slug}: {e}")

        news_linked = 0
        for market in markets:
            if news_service.has_fresh_news(db, market):
                continue
            try:
                news_linked += news_service.fetch_news_for_market(db, market)
            except Exception as e:
                print(f"[pipeline] news skip {market.slug}: {e}")

        predictions = 0
        for market in markets:
            try:
                calculate_prediction(db, market)
                predictions += 1
            except ValueError as e:
                print(f"[pipeline] predict skip {market.slug}: {e}")

        resolved = resolve.resolve_markets(db)
        print(f"[pipeline] markets={len(markets)} prices={price_ok} "
              f"news={news_linked} predictions={predictions} resolved={resolved}")
        return {
            "markets": len(markets),
            "price_history": price_ok,
            "news_linked": news_linked,
            "predictions": predictions,
            "resolved": resolved,
        }
    finally:
        db.close()
