# Future Oracle — объяснимый движок прогнозов для рынков предсказаний

> Учебный прототип. Не является финансовой рекомендацией. Реальные деньги и торговые операции
> в проекте не используются. Проект демонстрирует архитектуру и объяснимую логику, а не обещает доходность.

## Что это

Future Oracle берёт **активные рынки предсказаний Polymarket** (Gamma API), тянет историю цен с
**CLOB API**, связывает с ними **новости** (GDELT с RSS-фолбэком) и раз в час считает по прозрачной
формуле вероятность исхода каждого рынка. Каждый прогноз хранит **снапшот признаков и объяснение**:
любую цифру можно воспроизвести из данных, существовавших на момент расчёта.

- **Рынки** — карточки с рыночной вероятностью, прогнозом модели и сдвигом в п.п.
- **Карточка рынка** — история цены, разбор сигналов (вклад каждого в прогноз), факторы риска,
  компоненты уверенности, релевантные новости.
- **Эффективность** — accuracy, Brier Score, Log Loss, калибровка (10 корзин) и сравнение с
  baseline (сам рыночный prior) для **бэктеста** по закрытым рынкам и **живых** resolved-прогнозов.

Модель детерминирована: одни и те же признаки всегда дают один и тот же прогноз (никакого LLM в
арифметике прогноза). Confidence — это не вероятность исхода, а отдельная оценка надёжности
сигналов (качество данных + ликвидность + согласованность сигналов + свежесть данных).

## Как запустить

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .\.venv\Scripts\activate   |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Схема БД (`schema.sql`) применяется автоматически при старте. Чтобы сразу наполнить БД и получить
прогнозы, не дожидаясь часового планировщика:

```bash
curl -X POST http://localhost:8000/admin/sync       # активные рынки + прогнозы
curl -X POST http://localhost:8000/admin/backtest   # бэктест по закрытым рынкам (T−24h)
```

Тесты (модель, признаки, resolve, статистика, API — без сети):

```bash
cd backend
python -m pytest -q
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

UI на http://localhost:5173, API на http://localhost:8000.

## Скриншоты

| Дашборд | Список рынков |
|---|---|
| ![Дашборд](docs/screenshots/1_dashboard.png) | ![Рынки](docs/screenshots/2_markets.png) |

| Карточка рынка (прогноз, сигналы, риск, новости) | Эффективность: бэктест, калибровка, baseline |
|---|---|
| ![Карточка рынка](docs/screenshots/3_market_detail.png) | ![Эффективность](docs/screenshots/4_performance.png) |

Числа в карточке рынка (прогноз 0.0205, уверенность 67.6, риск 32.4) совпадают с сохранёнными в БД — сходимость проверяется разделом «Какие цифры должны сходиться».

## Источники данных

| Источник | Что берём | Ключ? | Примечание |
|---|---|---|---|
| Polymarket Gamma `/markets` | активные и resolved рынки: вопрос, исходы, цены, объём, ликвидность, спред, даты | нет | категория выводится эвристикой (в API `category: null`) |
| Polymarket CLOB `/prices-history` | история цены исхода (`fidelity=3600`, `interval=max`) | нет | параметр `market` = **token_id исхода**, не conditionId |
| GDELT DOC API | новости по ключевым словам рынка, tone | нет | жёсткий rate-limit 1/5с; после 3 подряд 429 circuit breaker на 5 минут |
| RSS-фолбэк: CoinTelegraph, CoinDesk, Decrypt, The Guardian | заголовки, где есть ключевое слово | нет | лексический сентимент (`services/sentiment.py`), фиды кэшируются 15 минут |

## Путь данных

```
Polymarket Gamma/CLOB + GDELT/RSS
  │
  ▼
markets + market_outcomes + market_snapshots + price_history   (services/polydata.py)
  │
  ▼
news_articles + market_news (relevance + sentiment)            (services/news.py)
  │
  ▼
features (без look-ahead: только данные до момента расчёта)     (services/features.py)
  │
  ▼
predictions (p, outcome, confidence, risk, features_snapshot,
             explanation JSON)                                  (services/predict.py)
  │
  ▼
prediction_results / backtest_results (resolve + бэктест)       (services/resolve.py, backtest.py)
  │
  ▼
statistics: accuracy, Brier, Log Loss, калибровка, baseline     (services/statistics.py)
```

Полная схема — `backend/schema.sql`. Сырые ответы API сохраняются в `raw_records` со ссылкой на
`sources` (можно перепроверить любой расчёт по исходному payload).

## Алгоритм

Веса живут в `backend/config/model.json` (в коде не хардкодятся):

```
logit_market   = logit(p_market)                 # рынок — главный prior
adjustment     = w_news·news + w_momentum·momentum + w_growth·growth_signal
logit_pred     = logit_market + adjustment
p_pred         = sigmoid(logit_pred)
outcome        = first_outcome, если p_pred ≥ 0.5, иначе second_outcome
```

| Сигнал | Вес | Нормировка |
|---|---|---|
| `news_sentiment` (GDELT tone или лексика) | 0.20 | клип [-1, 1] |
| `price_momentum` (изменение цены за 24ч) | 0.15 | `change_24h / 0.2`, клип |
| `news_growth` (число статей: текущее к предыдущим 24ч) | 0.05 | `/ 3.0`, клип |

Confidence (0–100) = 40% качество данных + 25% ликвидность + 20% согласованность сигналов +
15% свежесть данных. Risk = 100 − confidence (low < 25, medium < 50, иначе high).

Особенности, зафиксированные при разработке:

1. **Исходы не всегда Yes/No** (Over/Under, кандидат A/B). Вероятность модели — это вероятность
   **первого** исхода рынка; прогнозный исход сравнивается с резолюцией рынка без учёта регистра.
   Accuracy/Brier считаются корректно для любых бинарных рынков.
2. **Защита от look-ahead** в бэктесте: признаки считаются на момент T−24h только по данным
   с `timestamp/published_at ≤ T−24h`; новости, опубликованные «в будущем», игнорируются.
3. **Baseline** — рыночный prior как «прогноз» (там, где он сохранён в бэктест-записи): видно,
   даёт ли модель прибавку к рынку.
4. **Бэктест** берёт closed+resolved рынки Polymarket, восстанавливает состояние на T−24h и гоняет
   ту же модель; результат — `backtest_results` (skipped: не хватает истории цен до T−24h или
   резолюция ещё не известна).

## Какие цифры должны сходиться

Пример из живых данных (market id 1, 2026-08-13): рыночная вероятность ~0.4%, новостной сигнал
позитивный, модель сдвинула вероятность до ~2% (NO). В карточке рынка видно `delta_pp` и вклад
каждого сигнала в п.п. Чтобы проверить вручную: открыть `predictions.explanation` в SQLite и
подставить `market_prior`, `signals[].value` и веса из `config/model.json` в формулу
`sigmoid(logit(prior) + Σ wᵢ·сигналᵢ)` — расхождений быть не должно.

## Самопроверка и калибровка

- `services/resolve.py` — когда рынок закрылся и известна резолюция, берёт последний прогноз,
  созданный до закрытия, и считает `is_correct`, Brier Score, Log Loss и market Brier (для baseline).
- `services/statistics.py` — агрегирует accuracy, Brier, Log Loss по 10 корзинам калибровки;
  сравнивает accuracy/Brier модели с baseline по тем же прогнозам.
- Калибровка показывается на экранах «Дашборд» и «Эффективность».

## Известные ограничения / что не сделано

- **GDELT** с этого IP стабильно отдаёт 429 — работает RSS-фолбэк; исторические новости для бэктеста
  сейчас недоступны (сигнал новостей в бэктесте = 0, модель опирается на prior + momentum).
- Простая rule-based logit-модель: на длинных горизонтах качество слабое — это демонстрация подхода.
- SQLite в один поток: при реальном пилоте — PostgreSQL.
- Нет автосамокалибровки весов `model.json` (осознанно, границы MVP).
- Разрешение закрытых рынков тянется по факту синка; `umaResolutionStatus` не фильтруется жёстко —
  возможны рынки без резолюции (пропускаются).
- Кнопки «запустить pipeline» из UI нет — только `POST /admin/sync` / `/admin/backtest`
  (эндпоинты служебные).

## Структура репозитория

```
backend/
  app/
    main.py                 # FastAPI + APScheduler (run_full_pipeline)
    config.py, config/model.json
    database.py, utils.py
    models/tables.py
    routers/                # markets, predictions, statistics, admin
    services/               # polydata, news, sentiment, features, predict,
                            # resolve, statistics, backtest, pipeline
  schema.sql, requirements.txt, .env.example
  tests/                    # helpers, conftest, test_{predict,features,resolve,statistics,api}
frontend/
  src/
    api/client.ts           # типы + запросы
    hooks/useApi.ts         # поллинг, refresh, lastUpdatedAt
    components/             # Shell, ProbabilityBar, SignalsPanel, CalibrationChart, ...
    pages/                  # Dashboard, Markets, MarketDetail, Performance
```
