"""
intent_parser.py
Rule-based NLP: maps a user's free-text question to a structured intent dict.

Supported intents:
  top_n          – top N players by a stat
  young_players  – best players under a given age
  compare        – compare two named players
  filter_stat    – filter by position + a numeric stat threshold
  team_ranking   – best clubs by average rating
  value_analysis – best value / highest potential players
  search_player  – look up a single player
  unknown        – could not determine intent
"""

import re

# ── helpers ────────────────────────────────────────────────────────────────────

POSITION_KEYWORDS = {
    "striker": ["ST", "CF"],
    "forward": ["ST", "CF", "LW", "RW"],
    "winger": ["LW", "RW", "LM", "RM"],
    "midfielder": ["CM", "CAM", "CDM", "LM", "RM"],
    "defender": ["CB", "LB", "RB", "LWB", "RWB"],
    "goalkeeper": ["GK"],
    "gk": ["GK"],
    "cb": ["CB"],
    "lb": ["LB"],
    "rb": ["RB"],
    "cm": ["CM"],
    "cam": ["CAM"],
    "cdm": ["CDM"],
    "st": ["ST"],
    "cf": ["CF"],
    "lw": ["LW"],
    "rw": ["RW"],
}

STAT_KEYWORDS = {
    "pace": "pace",
    "speed": "pace",
    "fast": "pace",
    "shooting": "shooting",
    "shot": "shooting",
    "passing": "passing",
    "pass": "passing",
    "dribbling": "dribbling",
    "dribble": "dribbling",
    "defending": "defending",
    "defense": "defending",
    "defence": "defending",
    "physical": "physic",
    "physic": "physic",
    "strength": "physic",
    "overall": "overall",
    "rating": "overall",
    "potential": "potential",
    "value": "value_eur",
    "wage": "wage_eur",
    "salary": "wage_eur",
}


def _extract_number(text: str, default: int = 10) -> int:
    """Pull first integer from text, e.g. 'top 5 players' → 5."""
    match = re.search(r"\b(\d+)\b", text)
    return int(match.group(1)) if match else default


def _extract_position(text: str):
    """Return list of FIFA position codes mentioned in text, or None."""
    text_lower = text.lower()
    for keyword, codes in POSITION_KEYWORDS.items():
        if keyword in text_lower:
            return codes
    return None


def _extract_stat(text: str):
    """Return the column name for a stat mentioned in text, or None."""
    text_lower = text.lower()
    for keyword, col in STAT_KEYWORDS.items():
        if keyword in text_lower:
            return col
    return None


def _extract_threshold(text: str):
    """
    Find a numeric threshold from phrases like 'above 85', 'over 90',
    'greater than 80', 'at least 75'.
    Returns (operator, value) or (None, None).
    """
    patterns = [
        (r"(?:above|over|greater than|more than|higher than|>)\s*(\d+)", ">="),
        (r"(?:below|under|less than|lower than|<)\s*(\d+)", "<="),
        (r"(?:at least)\s*(\d+)", ">="),
        (r"(?:at most)\s*(\d+)", "<="),
    ]
    for pattern, op in patterns:
        m = re.search(pattern, text.lower())
        if m:
            return op, int(m.group(1))
    return None, None


def _extract_player_names(text: str, known_names):
    """
    Find up to two player names in the text by matching against known short names.
    Tries exact match first, then checks if any word in the query is a
    substantial part of a known name (handles 'Messi' matching 'L. Messi').
    """
    text_lower = text.lower()
    found = []

    # Pass 1: exact substring match (e.g. "L. Messi" literally in text)
    for name in known_names:
        if name.lower() in text_lower and name not in found:
            found.append(name)
        if len(found) == 2:
            return found

    # Pass 2: word-level partial match (e.g. "Messi" matches "L. Messi")
    words = re.findall(r"[a-záéíóúàèìòùâêîôûäëïöü']+", text_lower)
    for name in known_names:
        if name in found:
            continue
        name_parts = re.findall(r"[a-záéíóúàèìòùâêîôûäëïöü']+", name.lower())
        # Match if any word in query matches the surname part (longest part)
        surname = max(name_parts, key=len) if name_parts else ""
        if surname and len(surname) >= 4 and surname in words:
            found.append(name)
        if len(found) == 2:
            break
    return found


# ── public API ─────────────────────────────────────────────────────────────────

def parse_intent(question: str, known_names=None) -> dict:
    """
    Convert a free-text question into a structured intent dict.

    Returns a dict with at minimum:
      { "intent": <str>, ...extra params... }
    """
    q = question.strip()
    q_lower = q.lower()

    # ── 1. COMPARE two players ──────────────────────────────────────────────
    compare_triggers = ["compare", "vs", "versus", "difference between", "better"]
    if any(t in q_lower for t in compare_triggers):
        names = _extract_player_names(q, known_names or []) if known_names else []
        return {
            "intent": "compare",
            "names": names,
            "raw": q,
        }

    # ── 2. TEAM ranking  (must come before young_players to avoid
    #       'highest average rating' matching 'age' trigger) ────────────────
    team_triggers = ["team", "club", "squad", "best club", "highest average", "top team"]
    if any(t in q_lower for t in team_triggers):
        n = _extract_number(q, default=10)
        return {
            "intent": "team_ranking",
            "n": n,
            "raw": q,
        }

    # ── 3. YOUNG players ────────────────────────────────────────────────────
    young_triggers = ["young", "under 2", "age ", "prospect", "wonderkid"]
    if any(t in q_lower for t in young_triggers):
        age_match = re.search(r"(?:under|below|less than|age)\s*(\d+)", q_lower)
        max_age = int(age_match.group(1)) if age_match else 23
        n = _extract_number(q, default=10)
        return {
            "intent": "young_players",
            "max_age": max_age,
            "n": n,
            "raw": q,
        }

    # ── 4. VALUE / potential analysis ───────────────────────────────────────
    value_triggers = [
        "value", "bargain", "cheap", "undervalued", "best deal",
        "potential", "highest potential", "growth", "best value",
    ]
    if any(t in q_lower for t in value_triggers):
        n = _extract_number(q, default=10)
        return {
            "intent": "value_analysis",
            "n": n,
            "raw": q,
        }

    # ── 5. FILTER by position + stat threshold ───────────────────────────────
    positions = _extract_position(q)
    stat = _extract_stat(q)
    op, threshold = _extract_threshold(q)
    if positions or (stat and threshold):
        n = _extract_number(q, default=10)
        return {
            "intent": "filter_stat",
            "positions": positions,
            "stat": stat or "overall",
            "operator": op or ">=",
            "threshold": threshold or 0,
            "n": n,
            "raw": q,
        }

    # ── 6. TOP N ranking ────────────────────────────────────────────────────
    top_triggers = ["top", "best", "highest", "greatest", "rank"]
    if any(t in q_lower for t in top_triggers):
        n = _extract_number(q, default=10)
        stat = _extract_stat(q) or "overall"
        positions = _extract_position(q)
        return {
            "intent": "top_n",
            "n": n,
            "stat": stat,
            "positions": positions,
            "raw": q,
        }

    # ── 7. SEARCH single player ─────────────────────────────────────────────
    search_triggers = ["show me", "find", "who is", "info on", "tell me about", "details"]
    if any(t in q_lower for t in search_triggers):
        return {
            "intent": "search_player",
            "query": q,
            "raw": q,
        }

    # ── 8. Fallback ─────────────────────────────────────────────────────────
    return {
        "intent": "unknown",
        "raw": q,
    }
