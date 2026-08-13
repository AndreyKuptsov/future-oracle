"""
Единственное место в проекте, где вызывается LLM.
Оценивает тональность новостного заголовка для конкретного актива: от -1 (негатив) до 1 (позитив).

Используется GLM-5.2 (z.ai) по умолчанию, но любой OpenAI-совместимый chat-completions
эндпоинт подойдёт — поменяй LLM_API_URL/LLM_MODEL в .env.

Если LLM_API_KEY не задан (или LLM недоступен) — срабатывает лексический fallback:
простой счётчик позитивных/негативных слов. Результат помечается used_llm=False,
чтобы в UI было видно, что оценка получена БЕЗ AI. Это соответствует ТЗ:
AI используется только для sentiment, и его отсутствие не должно ломать пайплайн.

ВАЖНО для README: перед сдачей вручную сверить 3-5 оценок с реальными заголовками —
совпадает ли тональность с интуитивным прочтением. Это и есть "проверка AI-результата руками".
"""
import json
import re

import httpx

from app.config import settings

PROMPT_TEMPLATE = (
    "Оцени тональность заголовка для актива {asset} по шкале от -1 (очень негативно) "
    "до 1 (очень позитивно). Ответь строго в формате JSON без markdown: "
    '{{"score": <число от -1 до 1>, "comment": "<одна короткая фраза-объяснение по-русски>"}}.\n\n'
    "Заголовок: {headline}"
)

POSITIVE_WORDS = {
    "surge", "surges", "surged", "surge", "rally", "rallies", "gain", "gains", "bullish",
    "bull", "soar", "soars", "jump", "jumps", "jumped", "upgrade", "upgrades", "approval",
    "approves", "adoption", "adopt", "launch", "launches", "launched", "partnership",
    "partners", "inflow", "inflows", "record", "breakthrough", "boom", "optimism", "positive",
    "grows", "growth", "milestone", "all-time", "green", "beats", "beat", "wins", "rise",
    "rises", "rose", "high", "higher", "strong", "stronger",
}

NEGATIVE_WORDS = {
    "crash", "crashes", "crashed", "dip", "dips", "drop", "drops", "dropped", "dump", "dumped",
    "fall", "falls", "fell", "falling", "bearish", "bear", "plunge", "plunges", "plunged",
    "decline", "declines", "loss", "losses", "hack", "hacked", "ban", "bans", "banned",
    "fraud", "lawsuit", "sue", "sues", "sued", "fine", "fined", "selloff", "sell-off",
    "slump", "warning", "warns", "exit", "exits", "red", "fear", "fears", "arrest", "seizes",
    "seizure", "rug", "scam", "exploit", "downgrade", "freeze", "freezes", "frozen", "lower",
    "low", "weak", "weaker", "bubble", "outflow", "outflows", "vulnerable", "plummets",
}


def _lexical_score(headline: str) -> dict:
    """Fallback-сентимент: (позитивные - негативные слова) / (все сигнальные слова)."""
    tokens = re.findall(r"[a-zа-яё]+", headline.lower())
    pos = [t for t in tokens if t in POSITIVE_WORDS]
    neg = [t for t in tokens if t in NEGATIVE_WORDS]
    if not pos and not neg:
        return {"score": 0.0, "used_llm": False,
                "comment": "Лексический fallback: сигнальных слов не найдено — оценка нейтральная"}
    score = (len(pos) - len(neg)) / (len(pos) + len(neg))
    comment = (
        f"Лексический fallback (БЕЗ AI): позитивные слова {pos}, негативные {neg}."
        if pos or neg else "Лексический fallback: нейтрально"
    )
    return {"score": score, "used_llm": False, "comment": comment}


def score_headline(headline: str, asset: str) -> dict:
    """
    Возвращает {"score": float, "comment": str, "used_llm": bool}.
    При ошибке сети/парсинга — лексический fallback, чтобы пайплайн не падал целиком.
    """
    if not settings.llm_api_key:
        result = _lexical_score(headline)
        result["comment"] = f"{result['comment']} (LLM_API_KEY не задан)"
        return result

    prompt = PROMPT_TEMPLATE.format(asset=asset, headline=headline)
    try:
        response = httpx.post(
            settings.llm_api_url,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        content = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(content)
        score = max(-1.0, min(1.0, float(parsed["score"])))
        return {"score": score, "comment": parsed.get("comment", ""), "used_llm": True}
    except Exception as e:
        result = _lexical_score(headline)
        result["comment"] = f"{result['comment']} (ошибка LLM: {e})"
        return result
