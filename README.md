# Future Oracle

**Explainable prediction engine for Polymarket markets**

A deterministic prediction system built on Polymarket market data with rigorous backtesting and full reproducibility.

> Educational prototype. Not financial advice. No real money or trading is involved.

## What it does

Future Oracle takes active Polymarket markets (Gamma API), historical prices (CLOB API), and news (GDELT + RSS fallback), then calculates an explainable probability for each market every hour.

Every prediction stores a full feature snapshot and explanation so any number can be reproduced from data that existed at prediction time.

## Key Features

- Integration with Polymarket Gamma & CLOB APIs
- News integration (GDELT + RSS fallback)
- Feature extraction using only information available at prediction time
- Strict protection against look-ahead bias in backtesting
- Evaluation metrics: Brier Score, Log Loss, calibration, accuracy
- Comparison against market prior baseline
- REST API + React dashboard
- Full test coverage (prediction logic, features, resolution, statistics, API)

## Tech Stack

- Backend: Python, FastAPI, PostgreSQL/SQLite
- Frontend: React, TypeScript
- Data: Polymarket APIs, GDELT, RSS
- Evaluation: Brier Score, Log Loss, calibration
- Testing: pytest

## Quick Start

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

To populate data immediately:

```bash
curl -X POST http://localhost:8000/admin/sync
curl -X POST http://localhost:8000/admin/backtest
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

- UI: http://localhost:5173
- API: http://localhost:8000

## Tests

```bash
cd backend
python -m pytest -q
```

## License

MIT