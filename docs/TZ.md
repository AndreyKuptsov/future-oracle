# ТЗ: Future Oracle — прототип предсказателя цены криптовалют

## 0. Контекст задания

Это один из вариантов тестового задания "Future Oracle" — предсказатель будущего на выбранную тему.
Выбранная тема — **направление цены криптовалют (up/down) на горизонте 24 часа**.

Формат оценки: не идеальный production-продукт, а понятный подход — откуда данные, как считается прогноз,
как проверяется результат, как используется AI.

Деньги, ставки, торговые сигналы "покупай/продавай" — не используются. Это учебный прогноз направления,
без обещаний доходности. Явно указать это в UI и README.

Активы для MVP: **BTC, ETH, SOL**.

---

## 1. Источники данных

| # | Источник | Тип | Что берём | Ключ нужен? |
|---|----------|-----|-----------|-------------|
| 1 | CoinGecko API | Цены/рынок | текущая цена, изменение за 1ч/24ч/7д, объём торгов, market cap | нет |
| 2 | RSS: CoinTelegraph, CoinDesk, Decrypt | Новости | заголовки + краткое содержание за последние 24ч | нет |
| 3 | alternative.me Fear & Greed Index | Индекс настроений рынка | значение индекса 0–100 | нет |

Три независимых источника — с запасом закрывает требование "минимум 2 реальных источника".
Все — без API-ключей, чтобы не зависеть от чужих квот на этапе тестового.

---

## 2. Схема базы данных

```sql
-- источники данных
CREATE TABLE sources (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,             -- 'CoinGecko', 'CoinTelegraph RSS', 'Fear & Greed Index'
  type TEXT NOT NULL,             -- price_api / news_rss / index
  url TEXT,
  last_fetched_at TIMESTAMP
);

-- сырые записи как есть, без обработки
CREATE TABLE raw_records (
  id INTEGER PRIMARY KEY,
  source_id INTEGER REFERENCES sources(id),
  fetched_at TIMESTAMP NOT NULL,
  payload_json TEXT NOT NULL      -- полный ответ API/RSS-элемент как есть
);

-- нормализованные показатели, посчитанные из raw_records
CREATE TABLE normalized_metrics (
  id INTEGER PRIMARY KEY,
  asset TEXT NOT NULL,                    -- BTC / ETH / SOL
  metric_type TEXT NOT NULL,              -- price_change_24h, volume_change_24h,
                                            -- news_sentiment, fear_greed_norm
  value REAL NOT NULL,                     -- приведено к диапазону -1..1
  source_record_id INTEGER REFERENCES raw_records(id),
  computed_at TIMESTAMP NOT NULL
);

-- сами прогнозы
CREATE TABLE predictions (
  id INTEGER PRIMARY KEY,
  asset TEXT NOT NULL,
  direction TEXT NOT NULL,                -- up / down
  confidence REAL NOT NULL,               -- 0-100
  risk_level TEXT NOT NULL,               -- low / medium / high
  risk_reason TEXT NOT NULL,
  arguments_json TEXT NOT NULL,           -- [{metric, value, weight, contribution, comment}]
  created_at TIMESTAMP NOT NULL,
  target_datetime TIMESTAMP NOT NULL
);

-- проверка сбывшихся/несбывшихся прогнозов
CREATE TABLE prediction_history (
  id INTEGER PRIMARY KEY,
  prediction_id INTEGER REFERENCES predictions(id),
  status TEXT NOT NULL,                   -- pending / correct / wrong
  actual_price_change REAL,
  resolved_at TIMESTAMP,
  error_note TEXT
);
```

Правило: таблица `predictions` заполняется **только** сервисной функцией `predict.calculate_prediction(asset)`,
которая читает `normalized_metrics`. Ручных вставок прогнозов в API нет — соответствующего эндпоинта не существует
по дизайну.

---

## 3. Алгоритм прогнозирования

### 3.1 Формула score

```
score = w1 * price_momentum
      + w2 * volume_signal
      + w3 * news_sentiment
      + w4 * fear_greed_norm

w1 = 0.35   -- моментум цены (изменение за 24ч, отчасти за 7д)
w2 = 0.15   -- сигнал по объёму торгов
w3 = 0.35   -- новостной сентимент
w4 = 0.15   -- индекс страха/жадности

score ∈ [-1, 1]
```

Веса лежат в `backend/config/weights.json`, не хардкодятся в коде — чтобы формула была видна и легко
объяснима без чтения исходников.

### 3.2 Перевод score в вероятность

```
probability_up = sigmoid(score * k), k = 3
direction = 'up' если probability_up >= 0.5, иначе 'down'
confidence = probability_up * 100,       если direction = up
confidence = (1 - probability_up) * 100, если direction = down
```

### 3.3 Уровень риска

```
если |score| < 0.15                        → risk = high, "сигналы слабые/противоречивые"
если цена и новости разнонаправлены         → risk = high, "цена и новости конфликтуют"
если |score| >= 0.4 и все сигналы согласны  → risk = low
иначе                                       → risk = medium
```

### 3.4 Новостной sentiment (единственное место с AI)

Для каждого заголовка за последние 24ч — запрос к LLM (GLM-5.2 / groq / любая доступная бесплатная модель):

> "Оцени тональность заголовка для актива {asset} от -1 до 1, дай одну фразу-объяснение по-русски."

Средняя тональность по всем заголовкам актива за период → `news_sentiment`.
Фразы-объяснения от LLM сохраняются и идут в `arguments_json` карточки прогноза как готовый человекочитаемый
аргумент — не просто число, а объяснение.

Проверка руками: перед сдачей нужно вручную сверить 3-5 сгенерированных оценок тональности с реальными
заголовками — совпадает ли оценка с интуитивным прочтением. Несовпадения — задокументировать в README
как известное ограничение.

---

## 4. Механика самопроверки ("как система понимает, что ошиблась")

1. Фоновая задача (APScheduler) раз в час проверяет `predictions`, у которых `target_datetime` уже наступил
   и статус ещё `pending` в `prediction_history`.
2. Дёргает CoinGecko ещё раз, сравнивает фактическое изменение цены с предсказанным направлением.
3. Пишет результат в `prediction_history` (`correct` / `wrong`).
4. Если `wrong` — генерирует `error_note`: какой из сигналов "соврал", например: "новости были позитивны,
   но цена упала — возможно, рынок уже отыграл новость раньше".
5. Экран "История точности": rolling accuracy за последние N прогнозов, простой Brier score.

---

## 5. API-эндпоинты

```
GET  /health
GET  /assets                          -- список активов с текущим кратким прогнозом
GET  /assets/{asset}/prediction       -- детальная карточка: direction, confidence, risk, arguments, sources
GET  /assets/{asset}/history          -- история прогнозов + accuracy по активу
POST /internal/run-pipeline           -- ручной запуск полного цикла (fetch → normalize → predict), для дебага/демо
```

---

## 6. Экраны интерфейса

1. **Список активов** — карточки BTC/ETH/SOL: направление, %, риск, время обновления.
2. **Карточка прогноза** (детальная) — направление, confidence, risk + причина, список аргументов с весами
   и вкладом каждого, ссылки/цитаты на использованные новости, время актуальности прогноза.
3. **История точности** — таблица прошлых прогнозов, статус (correct/wrong), rolling accuracy, Brier score.

---

## 7. Стек

- Backend: **FastAPI (Python) + SQLAlchemy + SQLite**
- Планировщик: **APScheduler**
- Frontend: **React + TypeScript + Tailwind (Vite)**
- LLM для sentiment: **GLM-5.2 (z.ai)** или другой бесплатный сервис — конфигурируется через `.env`

---

## 8. Что сдаём

1. Ссылка на Git-репозиторий с осмысленной историей коммитов.
2. Скриншоты всех четырёх экранов (`docs/screenshots/`).
3. README.md по шаблону `docs/README_TEMPLATE.md`, включающий:
   - как запустить локально (env, миграции/инициализация БД, сидинг данных)
   - какая тема выбрана и почему
   - какие источники данных использованы и как часто обновляются
   - структура БД и путь данных raw → normalized → prediction
   - формула алгоритма и веса, с примером расчёта одного реального прогноза "от и до"
   - какие именно цифры должны сходиться (конкретный пример: показать значения в БД → результат в карточке)
   - что использовано из AI (только sentiment-анализ новостей, явно указать модель и как проверялся результат)
   - явная оговорка: прогноз учебный, не финансовая рекомендация, реальные деньги не используются

---

## 9. Границы MVP (осознанно не делаем)

- Реальную торговлю / интеграцию с биржами.
- Сложную ML-модель — формула должна объясняться на пальцах за 2 минуты.
- Полный рынок крипты — 3 актива достаточно для демонстрации подхода.
- Автоматическую самокалибровку весов — можно упомянуть как "дальнейшее развитие" в README, не реализовывать.
