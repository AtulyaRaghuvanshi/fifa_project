# ⚽ FIFA 23 Data Assistant

A rule-based NLP assistant that lets you query FIFA 23 player data using plain English.

---

## Architecture

```
User question (text)
       ↓
intent_parser.py   — keyword/regex NLP → intent + params
       ↓
query_engine.py    — Pandas filter / sort / aggregate
       ↓
app.py             — Streamlit renders tables, comparisons, summaries
```

No LLM API. No external calls. Fully offline once data is in place.

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Download the dataset

1. Go to: https://www.kaggle.com/datasets/stefanoleone992/fifa-23-complete-player-dataset
2. Download `male_players.csv` (the main file, ~40 MB)
3. Place it at:

```
fifa_assistant/
└── data/
    └── players.csv      ← rename to this
```

### 3. Run the app

```bash
streamlit run app.py
```

---

## Supported question types

| Intent | Example |
|---|---|
| Top N ranking | "Show me the top 10 players by overall rating" |
| Young players | "Find the best young players under 23" |
| Player comparison | "Compare Messi and Ronaldo" |
| Filter by stat | "Best strikers with pace above 85" |
| Team ranking | "Which teams have the highest average rating?" |
| Value analysis | "Give me the best value players" |
| Player search | "Find Mbappe" |

---

## File structure

```
fifa_assistant/
├── app.py              # Streamlit UI (no data logic)
├── data_loader.py      # Load + clean CSV
├── intent_parser.py    # Natural language → intent dict
├── query_engine.py     # All data operations
├── requirements.txt
├── README.md
└── data/
    └── players.csv     # ← you add this
```

---

## Extending the assistant

- **Add a new intent**: add a block in `intent_parser.py` → `parse_intent()`, then add a handler in `query_engine.py` → `run_query()`.
- **Add a new stat filter**: the `STAT_KEYWORDS` dict in `intent_parser.py` maps words to column names — just add entries.
- **Add a new position**: the `POSITION_KEYWORDS` dict maps words to FIFA position codes.
