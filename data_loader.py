"""
data_loader.py
Loads and cleans the FIFA 23 player CSV.
Expects the file at: data/players.csv
"""

import pandas as pd
import os

# Columns we actually need (subset of the 110 in the dataset)
REQUIRED_COLS = [
    "short_name", "long_name", "age", "nationality_name",
    "club_name", "league_name", "player_positions",
    "overall", "potential",
    "value_eur", "wage_eur", "release_clause_eur",
    "pace", "shooting", "passing", "dribbling", "defending", "physic",
]

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "players.csv")


def load_data(path: str = DATA_PATH) -> pd.DataFrame:
    """
    Load the FIFA 23 dataset, keep only useful columns,
    clean types, and return a ready-to-query DataFrame.
    Raises FileNotFoundError with a helpful message if CSV is missing.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Dataset not found at '{path}'.\n"
            "Please download 'male_players.csv' from:\n"
            "  https://www.kaggle.com/datasets/stefanoleone992/fifa-23-complete-player-dataset\n"
            "and save it as  data/players.csv  inside the project folder."
        )

    df = pd.read_csv(path, low_memory=False)

    # Keep only the latest FIFA version per player to avoid duplicates
    if "fifa_version" in df.columns:
        df = df.sort_values("fifa_version", ascending=False)
        df = df.drop_duplicates(subset="sofifa_id", keep="first")

    # Only keep columns that exist in this file (dataset versions differ slightly)
    cols = [c for c in REQUIRED_COLS if c in df.columns]
    df = df[cols].copy()

    # Clean up primary position (take first listed, e.g. "ST, CF" → "ST")
    if "player_positions" in df.columns:
        df["primary_position"] = (
            df["player_positions"].fillna("Unknown").str.split(",").str[0].str.strip()
        )

    # Numeric coercion — some columns arrive as strings with symbols
    numeric_cols = [
        "age", "overall", "potential",
        "value_eur", "wage_eur", "release_clause_eur",
        "pace", "shooting", "passing", "dribbling", "defending", "physic",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Fill string columns
    for col in ["short_name", "long_name", "nationality_name", "club_name",
                "league_name", "player_positions", "primary_position"]:
        if col in df.columns:
            df[col] = df[col].fillna("Unknown")

    # Derived helper column: potential growth
    if "overall" in df.columns and "potential" in df.columns:
        df["potential_growth"] = df["potential"] - df["overall"]

    # Derived helper column: value-for-money ratio (overall per €1M of value)
    if "overall" in df.columns and "value_eur" in df.columns:
        df["value_ratio"] = df.apply(
            lambda r: round(r["overall"] / (r["value_eur"] / 1_000_000), 2)
            if r["value_eur"] and r["value_eur"] > 0
            else None,
            axis=1,
        )

    df = df.reset_index(drop=True)
    return df
