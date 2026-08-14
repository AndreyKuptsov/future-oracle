"""
Детерминированный лексический сентимент заголовка: -1..1.
Используется как фолбэк, когда GDELT недоступен (тоны новостей тогда берутся
не из API, а из позитивных/негативных слов). Никакого LLM здесь нет — признак
всегда воспроизводим из текста.
"""
import re

POSITIVE_WORDS = {
    "surge", "surges", "surged", "rally", "rallies", "gain", "gains", "bullish",
    "bull", "soar", "soars", "jump", "jumps", "jumped", "upgrade", "upgrades",
    "approval", "approves", "adoption", "adopt", "launch", "launches", "launched",
    "partnership", "partners", "inflow", "inflows", "record", "breakthrough", "boom",
    "optimism", "positive", "grows", "growth", "milestone", "all-time", "beats",
    "beat", "wins", "rise", "rises", "rose", "high", "higher", "strong", "stronger",
    "win", "winner", "victory", "passes", "pass", "agreement", "deal", "approves",
    "increase", "boost", "boosts", "progress", "advances", "breakout", "tops",
    "exceeds", "best", "hope", "hopes",
}

NEGATIVE_WORDS = {
    "crash", "crashes", "crashed", "dip", "dips", "drop", "drops", "dropped",
    "dump", "dumped", "fall", "falls", "fell", "falling", "bearish", "bear",
    "plunge", "plunges", "plunged", "decline", "declines", "loss", "losses",
    "hack", "hacked", "ban", "bans", "banned", "fraud", "lawsuit", "sue", "sues",
    "sued", "fine", "fined", "selloff", "sell-off", "slump", "warning", "warns",
    "exit", "exits", "red", "fear", "fears", "arrest", "seizes", "seizure", "rug",
    "scam", "exploit", "downgrade", "freeze", "freezes", "frozen", "lower", "low",
    "weak", "weaker", "bubble", "outflow", "outflows", "vulnerable", "plummets",
    "fails", "fail", "defeat", "loses", "lost", "lose", "reject", "rejects",
    "rejected", "opposes", "blocked", "blocks", "stall", "stalls", "turmoil",
    "crisis", "war", "collapse", "collapses", "delays", "delay",
}


def _tokens(title: str) -> list[str]:
    return re.findall(r"[a-zа-яё]+", title.lower())


def score(title: str) -> dict:
    """Лексический сентимент: (позитивные - негативные) / (сигнальные слова)."""
    tokens = _tokens(title)
    pos = [t for t in tokens if t in POSITIVE_WORDS]
    neg = [t for t in tokens if t in NEGATIVE_WORDS]
    if not pos and not neg:
        return {"score": 0.0, "pos": pos, "neg": neg}
    score_value = (len(pos) - len(neg)) / (len(pos) + len(neg))
    return {"score": max(-1.0, min(1.0, score_value)), "pos": pos, "neg": neg}
