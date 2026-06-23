"""
query_engine.py
All data operations.  Each function takes a DataFrame + params and returns
a result dict:  { "type": <str>, "data": <DataFrame|dict>, "message": <str> }

Result types:  "table" | "comparison" | "summary" | "error"
"""

import difflib
import re
import unicodedata

import pandas as pd

# Columns shown in most result tables
DEFAULT_DISPLAY_COLS = [
    "short_name", "age", "nationality_name", "club_name",
    "player_positions", "overall", "potential",
    "value_eur", "wage_eur",
    "pace", "shooting", "passing", "dribbling", "defending", "physic",
]

SKILL_COLS = ["pace", "shooting", "passing", "dribbling", "defending", "physic"]


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def _available(df: pd.DataFrame, cols: list) -> list:
    """Return only columns that exist in the DataFrame."""
    return [c for c in cols if c in df.columns]


def _fmt_eur(val):
    """Format a Euro value nicely: 1_500_000 → '€1.5M'."""
    try:
        val = float(val)
        if val >= 1_000_000:
            return f"€{val/1_000_000:.1f}M"
        if val >= 1_000:
            return f"€{val/1_000:.0f}K"
        return f"€{val:.0f}"
    except (TypeError, ValueError):
        return "N/A"


def _fmt_int(val):
    try:
        if pd.isna(val):
            return "N/A"
        return str(int(float(val)))
    except (TypeError, ValueError):
        return "N/A"


def _clean_player_query(query: str) -> str:
    cleaned = _normalize(query)
    prefixes = [
        "give me all the information you have about",
        "tell me more about",
        "tell me about",
        "show me",
        "find",
        "who is",
        "info on",
        "information about",
        "details about",
        "details",
        "search",
        "look up",
        "profile of",
        "profile",
    ]
    for prefix in prefixes:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    return cleaned


def _best_player_matches(df: pd.DataFrame, query: str, limit: int = 5) -> pd.DataFrame:
    cleaned = _clean_player_query(query)
    if not cleaned:
        return df.head(0)

    work = df.copy()
    work["_short_norm"] = work["short_name"].map(_normalize)
    if "long_name" in work.columns:
        work["_long_norm"] = work["long_name"].map(_normalize)
    else:
        work["_long_norm"] = ""

    exact = work[(work["_short_norm"] == cleaned) | (work["_long_norm"] == cleaned)]
    if not exact.empty:
        return exact.head(limit).drop(columns=["_short_norm", "_long_norm"])

    contains = work[
        work["_short_norm"].str.contains(cleaned, na=False, regex=False)
        | work["_long_norm"].str.contains(cleaned, na=False, regex=False)
    ]
    if not contains.empty:
        return contains.nlargest(min(limit, len(contains)), "overall").drop(
            columns=["_short_norm", "_long_norm"]
        )

    surnames = work["_short_norm"].str.split().str[-1].fillna("")
    surname_contains = work[surnames == cleaned]
    if not surname_contains.empty:
        return surname_contains.nlargest(min(limit, len(surname_contains)), "overall").drop(
            columns=["_short_norm", "_long_norm"]
        )

    scored_surnames = []
    for surname in surnames[surnames.str.len() >= 3].unique().tolist():
        score = difflib.SequenceMatcher(None, cleaned, surname).ratio()
        if cleaned[:3] and cleaned[:3] == surname[:3]:
            score += 0.12
        if cleaned[:1] == surname[:1]:
            score += 0.04
        if score >= 0.70:
            top_overall = work.loc[surnames == surname, "overall"].max()
            scored_surnames.append((score, top_overall, surname))
    if scored_surnames:
        scored_surnames.sort(reverse=True)
        best_score = scored_surnames[0][0]
        close = [item for item in scored_surnames if item[0] >= best_score - 0.12]
        close.sort(key=lambda item: item[1], reverse=True)
        matched = work[surnames == close[0][2]]
        return matched.nlargest(min(limit, len(matched)), "overall").drop(
            columns=["_short_norm", "_long_norm"]
        )

    choices = pd.concat([work["_short_norm"], work["_long_norm"]]).dropna().unique().tolist()
    fuzzy = difflib.get_close_matches(cleaned, choices, n=limit, cutoff=0.65)
    if fuzzy:
        matched = work[work["_short_norm"].isin(fuzzy) | work["_long_norm"].isin(fuzzy)]
        return matched.nlargest(min(limit, len(matched)), "overall").drop(
            columns=["_short_norm", "_long_norm"]
        )

    token_matches = []
    for token in cleaned.split():
        if len(token) < 3:
            continue
        token_matches.extend(difflib.get_close_matches(token, choices, n=limit, cutoff=0.78))
    if token_matches:
        matched = work[
            work["_short_norm"].isin(token_matches) | work["_long_norm"].isin(token_matches)
        ]
        return matched.nlargest(min(limit, len(matched)), "overall").drop(
            columns=["_short_norm", "_long_norm"]
        )

    return df.head(0)


def _format_compare_value(attr: str, value) -> str:
    if attr in ["value_eur", "wage_eur"]:
        return _fmt_eur(value)
    if pd.isna(value):
        return "N/A"
    if attr in ["age", "overall", "potential"]:
        return _fmt_int(value)
    if attr in SKILL_COLS:
        try:
            return f"{float(value):.0f}"
        except (TypeError, ValueError):
            return "N/A"
    return str(value)


def _player_profile(row: pd.Series) -> str:
    name = row.get("short_name", "Unknown")
    long_name = row.get("long_name", name)
    growth = row.get("potential_growth")
    growth_text = f"+{_fmt_int(growth)}" if pd.notna(growth) and growth > 0 else _fmt_int(growth)

    lines = [
        f"### {name}",
        f"- **Full name:** {long_name}",
        f"- **Age:** {_fmt_int(row.get('age'))}",
        f"- **Nation:** {row.get('nationality_name', 'N/A')}",
        f"- **Club:** {row.get('club_name', 'N/A')}",
        f"- **League:** {row.get('league_name', 'N/A')}",
        f"- **Positions:** {row.get('player_positions', 'N/A')}",
        f"- **Overall / Potential:** {_fmt_int(row.get('overall'))} / {_fmt_int(row.get('potential'))}",
        f"- **Potential growth:** {growth_text}",
        f"- **Value:** {_fmt_eur(row.get('value_eur'))}",
        f"- **Wage:** {_fmt_eur(row.get('wage_eur'))}",
        f"- **Release clause:** {_fmt_eur(row.get('release_clause_eur'))}",
    ]

    skills = []
    labels = {
        "pace": "Pace",
        "shooting": "Shooting",
        "passing": "Passing",
        "dribbling": "Dribbling",
        "defending": "Defending",
        "physic": "Physical",
    }
    for col in SKILL_COLS:
        if col in row.index and pd.notna(row.get(col)):
            skills.append(f"{labels[col]} {_fmt_int(row.get(col))}")
    if skills:
        lines.append(f"- **Key attributes:** {', '.join(skills)}")

    return "\n".join(lines)


def _display_df(df: pd.DataFrame) -> pd.DataFrame:
    """Return a clean display copy with formatted money columns."""
    cols = _available(df, DEFAULT_DISPLAY_COLS)
    out = df[cols].copy()
    for col in ["value_eur", "wage_eur"]:
        if col in out.columns:
            out[col] = out[col].apply(_fmt_eur)
    out = out.rename(columns={
        "short_name": "Name",
        "nationality_name": "Nation",
        "club_name": "Club",
        "player_positions": "Positions",
        "overall": "OVR",
        "potential": "POT",
        "value_eur": "Value",
        "wage_eur": "Wage",
        "pace": "PAC",
        "shooting": "SHO",
        "passing": "PAS",
        "dribbling": "DRI",
        "defending": "DEF",
        "physic": "PHY",
    })
    return out.reset_index(drop=True)


# ── 1. Top N ──────────────────────────────────────────────────────────────────

def top_n(df: pd.DataFrame, n: int = 10, stat: str = "overall",
          positions: list = None) -> dict:
    """Return the top N players by a given stat, optionally filtered by position."""
    if stat not in df.columns:
        return {
            "type": "error",
            "message": f"Stat '{stat}' not found in dataset.",
        }

    filtered = df.copy()
    if positions:
        mask = filtered["primary_position"].isin(positions)
        filtered = filtered[mask]

    filtered = filtered.dropna(subset=[stat])

    if filtered.empty:
        pos_str = f" at position {positions}" if positions else ""
        return {
            "type": "error",
            "message": f"No players found{pos_str}.",
        }

    result = filtered.nlargest(n, stat)
    return {
        "type": "table",
        "data": _display_df(result),
        "message": f"Top {n} players by **{stat}**"
        + (f" (position: {', '.join(positions)})" if positions else ""),
    }


# ── 2. Young players ──────────────────────────────────────────────────────────

def young_players(df: pd.DataFrame, max_age: int = 23, n: int = 10) -> dict:
    """Best young players under max_age, sorted by potential."""
    if "age" not in df.columns or "potential" not in df.columns:
        return {"type": "error", "message": "Age or potential data missing."}

    young = df[df["age"] < max_age].dropna(subset=["potential"])

    if young.empty:
        return {
            "type": "error",
            "message": f"No players found under age {max_age}.",
        }

    result = young.nlargest(n, "potential")
    # Add growth column for display
    display = _display_df(result)
    if "potential_growth" in result.columns:
        display.insert(display.columns.get_loc("POT") + 1, "Growth",
                       result["potential_growth"].values)
    return {
        "type": "table",
        "data": display,
        "message": f"Best {n} young players under age {max_age} (sorted by potential)",
    }


# ── 3. Compare two players ────────────────────────────────────────────────────

def compare_players(df: pd.DataFrame, names: list) -> dict:
    """Side-by-side comparison of two players."""
    if len(names) < 2:
        return {
            "type": "error",
            "message": (
                "Please name two players to compare, e.g. "
                "'Compare Messi and Ronaldo'."
            ),
        }

    rows = []
    not_found = []
    for name in names[:2]:
        match = _best_player_matches(df, name, limit=1)
        if match.empty:
            not_found.append(name)
        else:
            rows.append(match.iloc[0])

    if not_found:
        return {
            "type": "error",
            "message": f"Player(s) not found: {', '.join(not_found)}. "
                       "Check spelling or try the player's short name.",
        }

    p1, p2 = rows[0], rows[1]
    attrs = _available(df, [
        "age", "nationality_name", "club_name", "player_positions",
        "overall", "potential",
        "value_eur", "wage_eur",
    ] + SKILL_COLS)

    labels = {
        "age": "Age", "nationality_name": "Nation", "club_name": "Club",
        "player_positions": "Positions", "overall": "Overall",
        "potential": "Potential", "value_eur": "Value", "wage_eur": "Wage",
        "pace": "Pace", "shooting": "Shooting", "passing": "Passing",
        "dribbling": "Dribbling", "defending": "Defending", "physic": "Physical",
    }

    cmp_rows = []
    for attr in attrs:
        v1 = _format_compare_value(attr, p1.get(attr, "N/A"))
        v2 = _format_compare_value(attr, p2.get(attr, "N/A"))
        # highlight winner for numeric skills
        winner = None
        try:
            if float(p1[attr]) > float(p2[attr]):
                winner = p1["short_name"]
            elif float(p2[attr]) > float(p1[attr]):
                winner = p2["short_name"]
        except (TypeError, ValueError):
            pass
        cmp_rows.append({
            "Attribute": labels.get(attr, attr),
            p1["short_name"]: v1,
            p2["short_name"]: v2,
            "Better": winner or "-",
        })

    return {
        "type": "comparison",
        "data": pd.DataFrame(cmp_rows),
        "players": [p1["short_name"], p2["short_name"]],
        "message": f"Comparing **{p1['short_name']}** vs **{p2['short_name']}**",
    }


# ── 4. Filter by stat ─────────────────────────────────────────────────────────

def filter_by_stat(df: pd.DataFrame, positions: list = None,
                   stat: str = "pace", operator: str = ">=",
                   threshold: int = 85, n: int = 10) -> dict:
    """Filter players by position and/or a stat threshold, sorted by overall."""
    filtered = df.copy()

    if positions:
        filtered = filtered[filtered["primary_position"].isin(positions)]

    if stat not in filtered.columns:
        return {"type": "error", "message": f"Stat '{stat}' not found in dataset."}

    filtered = filtered.dropna(subset=[stat, "overall"])

    if operator == ">=":
        filtered = filtered[filtered[stat] >= threshold]
    elif operator == "<=":
        filtered = filtered[filtered[stat] <= threshold]
    elif operator == ">":
        filtered = filtered[filtered[stat] > threshold]
    elif operator == "<":
        filtered = filtered[filtered[stat] < threshold]

    if filtered.empty:
        pos_str = f" at position {positions}" if positions else ""
        return {
            "type": "error",
            "message": f"No players found{pos_str} with {stat} {operator} {threshold}.",
        }

    result = filtered.nlargest(n, "overall")
    pos_label = f" ({', '.join(positions)})" if positions else ""
    return {
        "type": "table",
        "data": _display_df(result),
        "message": f"Best {n} players{pos_label} with **{stat} {operator} {threshold}**",
    }


# ── 5. Team ranking ───────────────────────────────────────────────────────────

def team_ranking(df: pd.DataFrame, n: int = 10) -> dict:
    """Clubs ranked by average player overall rating."""
    if "club_name" not in df.columns or "overall" not in df.columns:
        return {"type": "error", "message": "Club or overall rating data missing."}

    valid = df[df["club_name"] != "Unknown"].dropna(subset=["overall", "club_name"])

    agg = (
        valid.groupby("club_name")
        .agg(
            Avg_OVR=("overall", "mean"),
            Max_OVR=("overall", "max"),
            Players=("overall", "count"),
            Avg_Value=("value_eur", "mean"),
        )
        .reset_index()
    )
    agg = agg[agg["Players"] >= 5]  # ignore clubs with fewer than 5 players
    agg = agg.nlargest(n, "Avg_OVR")
    agg["Avg_OVR"] = agg["Avg_OVR"].round(1)
    agg["Avg_Value"] = agg["Avg_Value"].apply(_fmt_eur)
    agg = agg.rename(columns={"club_name": "Club"})
    agg = agg.reset_index(drop=True)

    return {
        "type": "table",
        "data": agg,
        "message": f"Top {n} clubs by average player overall rating",
    }


# ── 6. Value analysis ─────────────────────────────────────────────────────────

def value_analysis(df: pd.DataFrame, n: int = 10) -> dict:
    """
    Best value players: high overall rating relative to market value.
    Also surfaces players with highest potential growth.
    """
    if "value_eur" not in df.columns or "overall" not in df.columns:
        return {"type": "error", "message": "Value or overall data missing."}

    valid = df.dropna(subset=["value_eur", "overall", "potential_growth"]).copy()
    valid = valid[valid["value_eur"] > 0]

    # Best value: high overall, lower value (hidden gems)
    best_value = valid.nlargest(n, "value_ratio")
    # Best potential: highest potential growth (young players)
    best_growth = valid[valid["age"] < 24].nlargest(n, "potential_growth")

    # Build summary text
    top_val = best_value.iloc[0]
    top_grow = best_growth.iloc[0] if not best_growth.empty else None

    summary_lines = [
        f"**Best value:** {top_val['short_name']} "
        f"(OVR {int(top_val['overall'])}, value {_fmt_eur(top_val['value_eur'])}) "
        f"— {top_val['value_ratio']:.1f} OVR per €1M",
    ]
    if top_grow is not None:
        summary_lines.append(
            f"**Highest growth potential (U24):** {top_grow['short_name']} "
            f"(OVR {int(top_grow['overall'])} → POT {int(top_grow['potential'])}, "
            f"+{int(top_grow['potential_growth'])} growth)"
        )

    value_display = _display_df(best_value)
    if "value_ratio" in best_value.columns:
        value_display.insert(
            len(value_display.columns), "OVR/€1M",
            best_value["value_ratio"].values
        )

    return {
        "type": "value",
        "best_value": value_display,
        "best_growth": _display_df(best_growth),
        "summary": "\n\n".join(summary_lines),
        "message": "Best value players analysis",
    }


# ── 7. Search single player ───────────────────────────────────────────────────

def search_player(df: pd.DataFrame, query: str, output_format: str = "table") -> dict:
    """Find a player by name using exact, partial, and fuzzy matching."""
    matches = _best_player_matches(df, query, limit=5)

    if not matches.empty and output_format == "profile":
        player = matches.iloc[0]
        message = _player_profile(player)
        if _normalize(query) not in [_normalize(player.get("short_name")), _normalize(player.get("long_name"))]:
            message = f"Matched your question to **{player['short_name']}**.\n\n{message}"
        return {
            "type": "profile",
            "message": message,
            "data": _display_df(matches.head(1)),
        }

    if not matches.empty:
        first = matches.iloc[0]
        exactish = _normalize(query) in [_normalize(first.get("short_name")), _normalize(first.get("long_name"))]
        label = f"Player profile: **{first['short_name']}**" if exactish else f"Best player matches for '{query}'"
        return {
            "type": "table",
            "data": _display_df(matches),
            "message": label,
        }

    return {
        "type": "error",
        "message": f"No player found matching '{query}'. Try a different spelling.",
    }


# ── Dispatcher ────────────────────────────────────────────────────────────────

def run_query(df: pd.DataFrame, intent: dict) -> dict:
    """Route an intent dict to the correct query function."""
    kind = intent.get("intent")

    if kind == "top_n":
        return top_n(
            df,
            n=intent.get("n", 10),
            stat=intent.get("stat", "overall"),
            positions=intent.get("positions"),
        )

    if kind == "young_players":
        return young_players(
            df,
            max_age=intent.get("max_age", 23),
            n=intent.get("n", 10),
        )

    if kind == "compare":
        return compare_players(df, names=intent.get("names", []))

    if kind == "filter_stat":
        return filter_by_stat(
            df,
            positions=intent.get("positions"),
            stat=intent.get("stat", "overall"),
            operator=intent.get("operator", ">="),
            threshold=intent.get("threshold", 0),
            n=intent.get("n", 10),
        )

    if kind == "team_ranking":
        return team_ranking(df, n=intent.get("n", 10))

    if kind == "value_analysis":
        return value_analysis(df, n=intent.get("n", 10))

    if kind == "search_player":
        return search_player(
            df,
            query=intent.get("query", ""),
            output_format=intent.get("format", "table"),
        )

    return {
        "type": "error",
        "message": (
            "Sorry, I couldn't understand that question.\n\n"
            "Try questions like:\n"
            "- *Show me the top 10 players by overall rating*\n"
            "- *Find the best young players under 23*\n"
            "- *Compare Messi and Ronaldo*\n"
            "- *Best strikers with pace above 85*\n"
            "- *Which teams have the highest average rating?*\n"
            "- *Give me a short analysis of the best value players*"
        ),
    }
