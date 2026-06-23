"""
intent_parser.py

Lightweight NLP for mapping a free-text question to a structured intent dict.
It combines keyword rules, regex extraction, and fuzzy player-name matching.
"""

import difflib
import re
import unicodedata


POSITION_KEYWORDS = {
    "striker": ["ST", "CF"],
    "strikers": ["ST", "CF"],
    "forward": ["ST", "CF", "LW", "RW"],
    "forwards": ["ST", "CF", "LW", "RW"],
    "winger": ["LW", "RW", "LM", "RM"],
    "wingers": ["LW", "RW", "LM", "RM"],
    "midfielder": ["CM", "CAM", "CDM", "LM", "RM"],
    "midfielders": ["CM", "CAM", "CDM", "LM", "RM"],
    "defender": ["CB", "LB", "RB", "LWB", "RWB"],
    "defenders": ["CB", "LB", "RB", "LWB", "RWB"],
    "goalkeeper": ["GK"],
    "goalkeepers": ["GK"],
    "keeper": ["GK"],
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
    "quick": "pace",
    "shooting": "shooting",
    "shot": "shooting",
    "finishing": "shooting",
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
    "rated": "overall",
    "potential": "potential",
    "value": "value_eur",
    "price": "value_eur",
    "wage": "wage_eur",
    "salary": "wage_eur",
}

STOPWORDS = {
    "give", "me", "all", "the", "information", "info", "about", "tell",
    "more", "on", "show", "find", "who", "is", "player", "players",
    "profile", "details", "detail", "please",
    "compare", "versus", "vs", "difference", "better",
    "can", "you", "answer", "paragraph", "something", "anything",
}


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _extract_number(text: str, default: int = 10) -> int:
    match = re.search(r"\b(\d+)\b", text)
    return int(match.group(1)) if match else default


def _extract_position(text: str):
    q = _normalize(text)
    for keyword, codes in POSITION_KEYWORDS.items():
        if re.search(rf"\b{re.escape(keyword)}\b", q):
            return codes
    return None


def _extract_stat(text: str):
    q = _normalize(text)
    for keyword, col in STAT_KEYWORDS.items():
        if re.search(rf"\b{re.escape(keyword)}\b", q):
            return col
    return None


def _extract_threshold(text: str):
    q = _normalize(text)
    patterns = [
        (r"(?:above|over|greater than|more than|higher than)\s*(\d+)", ">="),
        (r"(?:below|under|less than|lower than)\s*(\d+)", "<="),
        (r"(?:at least|minimum|min)\s*(\d+)", ">="),
        (r"(?:at most|maximum|max)\s*(\d+)", "<="),
    ]
    for pattern, op in patterns:
        match = re.search(pattern, q)
        if match:
            return op, int(match.group(1))
    return None, None


def _candidate_name_phrases(text: str):
    q = _normalize(text)
    chunks = re.split(r"\b(?:and|vs|versus|with|between|against)\b", q)
    candidates = []

    for chunk in chunks:
        words = [word for word in chunk.split() if word not in STOPWORDS]
        if words:
            candidates.append(" ".join(words))
            candidates.extend(words)

    return [candidate for candidate in candidates if len(candidate) >= 3]


def _content_words(text: str):
    return [word for word in _normalize(text).split() if word not in STOPWORDS]


def _rank_close_matches(candidate: str, choices):
    ranked = []
    for order, choice in enumerate(choices):
        score = difflib.SequenceMatcher(None, candidate, choice).ratio()
        if candidate[:3] and candidate[:3] == choice[:3]:
            score += 0.12
        if candidate[:1] == choice[:1]:
            score += 0.04
        if score >= 0.70:
            ranked.append((score, -order, choice))

    if not ranked:
        return []

    ranked.sort(reverse=True)
    best_score = ranked[0][0]
    close = [item for item in ranked if item[0] >= best_score - 0.12]
    close.sort(key=lambda item: item[1], reverse=True)
    return [choice for _, _, choice in close]


def _extract_player_names(text: str, known_names, allow_fuzzy: bool = True):
    """Find up to two player short names, allowing initials and misspellings."""
    found = []
    normalized_text = _normalize(text)
    name_pairs = [(_normalize(name), name) for name in known_names]
    normalized_names = {norm: name for norm, name in name_pairs}

    for norm, name in name_pairs:
        if norm and re.search(rf"\b{re.escape(norm)}\b", normalized_text):
            found.append(name)
        if len(found) == 2:
            return found

    words = {word for word in normalized_text.split() if word not in STOPWORDS}
    for norm, name in name_pairs:
        if name in found:
            continue
        parts = [part for part in norm.split() if len(part) >= 3]
        surname = parts[-1] if parts else ""
        if surname and surname in words:
            found.append(name)
        if len(found) == 2:
            return found

    if not allow_fuzzy:
        return found

    surname_names = {}
    surname_choices = []
    for norm, name in name_pairs:
        parts = [part for part in norm.split() if len(part) >= 3]
        if parts and parts[-1] not in surname_names:
            surname_names.setdefault(parts[-1], name)
            surname_choices.append(parts[-1])

    for candidate in _candidate_name_phrases(text):
        matches = _rank_close_matches(candidate, surname_choices)
        for match in matches[:1]:
            name = surname_names[match]
            if name not in found:
                found.append(name)
            if len(found) == 2:
                return found

    for candidate in _candidate_name_phrases(text):
        matches = difflib.get_close_matches(
            candidate,
            normalized_names.keys(),
            n=3,
            cutoff=0.72,
        )
        for match in matches[:1]:
            name = normalized_names[match]
            if name not in found:
                found.append(name)
            if len(found) == 2:
                return found

    return found


def parse_intent(question: str, known_names=None, context=None) -> dict:
    q = question.strip()
    q_lower = _normalize(q)
    known_names = known_names or []
    context = context or {}

    paragraph_triggers = ["paragraph", "in paragraph", "answer in a paragraph"]
    if any(trigger in q_lower for trigger in paragraph_triggers) and context.get("last_player"):
        return {
            "intent": "search_player",
            "query": context["last_player"],
            "format": "paragraph",
            "raw": q,
        }

    compare_triggers = ["compare", "vs", "versus", "difference between", "better"]
    if any(trigger in q_lower for trigger in compare_triggers):
        return {
            "intent": "compare",
            "names": _extract_player_names(q, known_names, allow_fuzzy=True),
            "raw": q,
        }

    team_triggers = ["team", "club", "squad", "best club", "highest average", "top team"]
    if any(trigger in q_lower for trigger in team_triggers):
        return {"intent": "team_ranking", "n": _extract_number(q), "raw": q}

    young_triggers = ["young", "under 2", "age", "prospect", "wonderkid", "wonderkids"]
    if any(trigger in q_lower for trigger in young_triggers):
        age_match = re.search(r"(?:under|below|less than|age)\s*(\d+)", q_lower)
        max_age = int(age_match.group(1)) if age_match else 23
        return {
            "intent": "young_players",
            "max_age": max_age,
            "n": _extract_number(q),
            "raw": q,
        }

    value_triggers = [
        "value", "bargain", "cheap", "undervalued", "best deal",
        "potential", "highest potential", "growth", "best value",
    ]
    if any(trigger in q_lower for trigger in value_triggers):
        return {"intent": "value_analysis", "n": _extract_number(q), "raw": q}

    positions = _extract_position(q)
    stat = _extract_stat(q)
    op, threshold = _extract_threshold(q)
    if positions or (stat and threshold):
        return {
            "intent": "filter_stat",
            "positions": positions,
            "stat": stat or "overall",
            "operator": op or ">=",
            "threshold": threshold or 0,
            "n": _extract_number(q),
            "raw": q,
        }

    bottom_triggers = ["bottom", "worst", "lowest", "least rated", "lowest rated"]
    top_triggers = ["top", "best", "highest", "greatest", "rank", "ranking"]
    if any(trigger in q_lower for trigger in top_triggers + bottom_triggers):
        ascending = any(trigger in q_lower for trigger in bottom_triggers)
        return {
            "intent": "top_n",
            "n": _extract_number(q),
            "stat": _extract_stat(q) or "overall",
            "positions": _extract_position(q),
            "ascending": ascending,
            "raw": q,
        }

    search_triggers = [
        "show me", "find", "who is", "info on", "tell me about",
        "tell me more about", "details", "information", "all the information",
        "profile", "more about", "something about",
    ]
    has_search_trigger = any(trigger in q_lower for trigger in search_triggers)
    content_words = _content_words(q)
    allow_bare_name = len(content_words) <= 3
    names = _extract_player_names(
        q,
        known_names,
        allow_fuzzy=has_search_trigger or allow_bare_name,
    )
    if names and not has_search_trigger and not allow_bare_name:
        names = []
    if names or has_search_trigger:
        wants_profile = any(
            trigger in q_lower
            for trigger in ["more", "information", "info", "profile", "details", "something"]
        )
        return {
            "intent": "search_player",
            "query": names[0] if names else q,
            "format": "profile" if wants_profile else "table",
            "raw": q,
        }

    return {"intent": "unknown", "raw": q}
