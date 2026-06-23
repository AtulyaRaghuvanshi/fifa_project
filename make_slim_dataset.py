"""
Create a smaller FIFA CSV containing only the columns used by the app.

Run:
    python make_slim_dataset.py
"""

import os

import pandas as pd

from data_loader import HELPER_COLS, REQUIRED_COLS


DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
SOURCE_PATH = os.path.join(DATA_DIR, "players.csv")
OUTPUT_PATH = os.path.join(DATA_DIR, "players_slim.csv")
TEMP_OUTPUT_PATH = os.path.join(DATA_DIR, "players_slim.csv.tmp")


def find_latest_fifa_version():
    reader = pd.read_csv(
        SOURCE_PATH,
        usecols=lambda col: col == "fifa_version",
        chunksize=50_000,
        low_memory=False,
    )
    latest = None
    for chunk in reader:
        if "fifa_version" not in chunk.columns:
            return None
        chunk_latest = pd.to_numeric(chunk["fifa_version"], errors="coerce").max()
        if pd.notna(chunk_latest):
            latest = chunk_latest if latest is None else max(latest, chunk_latest)
    return latest


def main():
    if not os.path.exists(SOURCE_PATH):
        raise FileNotFoundError(f"Source CSV not found: {SOURCE_PATH}")

    latest_version = find_latest_fifa_version()
    load_cols = set(REQUIRED_COLS + HELPER_COLS)
    if os.path.exists(TEMP_OUTPUT_PATH):
        os.remove(TEMP_OUTPUT_PATH)

    chunks = pd.read_csv(
        SOURCE_PATH,
        usecols=lambda col: col in load_cols,
        low_memory=False,
        chunksize=50_000,
    )
    for index, chunk in enumerate(chunks):
        if latest_version is not None and "fifa_version" in chunk.columns:
            versions = pd.to_numeric(chunk["fifa_version"], errors="coerce")
            chunk = chunk[versions == latest_version]
        chunk.to_csv(
            TEMP_OUTPUT_PATH,
            index=False,
            mode="w" if index == 0 else "a",
            header=index == 0,
        )

    os.replace(TEMP_OUTPUT_PATH, OUTPUT_PATH)

    source_mb = os.path.getsize(SOURCE_PATH) / (1024 * 1024)
    output_mb = os.path.getsize(OUTPUT_PATH) / (1024 * 1024)
    print(f"Created {OUTPUT_PATH}")
    if latest_version is not None:
        print(f"Kept FIFA version: {latest_version:g}")
    print(f"Original: {source_mb:,.1f} MB")
    print(f"Slim:     {output_mb:,.1f} MB")


if __name__ == "__main__":
    main()
