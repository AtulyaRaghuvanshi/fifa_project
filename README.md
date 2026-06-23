A lightweight, fully local FIFA analysis app that lets you ask natural-language questions about players and teams without using any external API. The project combines a rule-based intent parser, a pandas-powered query engine, and a Streamlit interface so you can explore player data interactively from the comfort of your browser.

## What this project does

1. A CSV dataset is loaded and cleaned.
2. User questions are interpreted into a structured intent.
3. The intent is routed to a query engine that performs filtering, ranking, and aggregation.
4. Results are displayed in a polished Streamlit UI.

The main advantage is that it is simple, transparent, and works fully offline once the dataset is available locally.

## Core features

- Natural-language questions over FIFA player data
- Rule-based parsing for intents such as ranking, comparison, filtering, team analysis, value analysis, and player search
- Support for positional filters like striker, defender, goalkeeper, and midfield roles
- Statistical filters such as pace, shooting, passing, dribbling, defending, and physical
- Player comparison tables with highlighted differences
- Team-level analysis based on average ratings and player count
- Value-for-money analysis using overall rating relative to market value
- Fully local operation with no LLM API calls or cloud dependencies

## High-level architecture

The application is intentionally modular so each layer has a clear responsibility:

```text
User question (plain English)
        ↓
intent_parser.py   → parses text into structured intent + parameters
        ↓
query_engine.py    → performs pandas-based filtering, ranking, and aggregation
        ↓
app.py             → renders the results in a Streamlit interface
```

### Design philosophy

- The parser is lightweight and rule-based rather than machine-learning-based.
- The business logic is kept separate from the UI.
- The data layer is isolated so the app can be extended easily.
- The project is intentionally simple to make it easy to learn and modify.

## How the app works internally

### 1. Data loading

The app reads FIFA 23 player data from a local CSV file and normalizes it into a pandas DataFrame. The loading step:

- selects only the columns needed by the app,
- cleans up inconsistent values,
- converts numeric fields to appropriate types,
- creates derived fields like potential growth and value ratio,
- removes duplicate entries when multiple versions of the same player appear.

### 2. Intent parsing

When a user types a question, the parser looks for patterns such as:

- ranking phrases like "top", "best", "highest"
- comparison phrases like "compare", "vs", "versus"
- age-based phrases like "young", "under 23"
- position cues like "striker", "defender", "goalkeeper"
- stat cues like "pace", "shooting", "passing", "physical"
- threshold phrases like "above 85", "under 70", "at least 90"

It translates the question into a structured intent dictionary that the query engine can understand.

### 3. Query execution

The query engine routes the parsed intent to a specialized function. Examples include:

- top_n for ranking by a chosen attribute
- young_players for age-based potential filtering
- compare_players for pairwise comparison
- filter_by_stat for threshold-based filtering
- team_ranking for club-level aggregation
- value_analysis for value-for-money insights
- search_player for name-based lookup

### 4. UI rendering

The Streamlit frontend displays the results as:

- markdown summaries,
- data tables,
- player profile cards,
- comparison tables with highlighted winners,
- value analysis sections with multiple tables.

## Project structure

```text
fifa_assistant/
├── app.py                  # Streamlit UI and chat-style interaction layer
├── data_loader.py          # Loads and cleans the FIFA dataset
├── intent_parser.py        # Converts English questions to structured intents
├── query_engine.py         # Implements ranking, filtering, comparison, and search logic
├── make_slim_dataset.py    # Creates a smaller CSV with only the required columns
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
└── data/
    ├── players.csv         # Full FIFA dataset (you add this)
    └── players_slim.csv    # Optional smaller dataset generated locally
```

## Installation and setup

### 1. Create a Python environment

It is recommended to use a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate      # macOS/Linux
.\.venv\Scripts\activate       # Windows PowerShell
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Download the FIFA dataset

This project expects a FIFA 23 dataset in CSV format.

1. Visit the Kaggle dataset:
   https://www.kaggle.com/datasets/stefanoleone992/fifa-23-complete-player-dataset
2. Download the main player CSV, typically named something like `male_players.csv`
3. Place it in the project data folder as:

```text
fifa_assistant/
└── data/
    └── players.csv
```

If you prefer, you can rename the downloaded file to `players.csv` and place it in the data folder.

### 4. Run the app

```bash
streamlit run app.py
```

The app will open in your browser and let you ask questions interactively.

## Optional: create a smaller dataset

The original FIFA CSV can be quite large. The app only needs a subset of columns, so you can create a smaller local dataset with:

```bash
python make_slim_dataset.py
```

This produces a lighter file at:

```text
data/players_slim.csv
```

If that file exists, the loader will use it automatically instead of the full dataset.

## Supported question types

The assistant currently supports the following categories of questions:

| Intent | Example |
|---|---|
| Top N ranking | "Show me the top 10 players by overall rating" |
| Young players | "Find the best young players under 23" |
| Player comparison | "Compare Messi and Ronaldo" |
| Filter by stat | "Best strikers with pace above 85" |
| Team ranking | "Which teams have the highest average rating?" |
| Value analysis | "Give me the best value players" |
| Player search | "Find Mbappe" |

## Example interactions

Here are several example queries you can try:

```text
Show me the top 10 players by overall rating
Find the best young players under 23
Compare Messi and Ronaldo
Best strikers with pace above 85
Who are the best defenders with physical above 80?
Which teams have the highest average player rating?
Give me a short analysis of the best value players
Show me the best goalkeepers
```

## Dependencies

The project is intentionally lightweight and uses:

- Streamlit for the web UI
- pandas for data loading and analysis
- Python standard library modules for text normalization and matching

Dependencies are listed in [requirements.txt](requirements.txt).

## Extending the project

The codebase is organized in a way that makes it straightforward to extend.

### Add a new intent

To support a new question type:

1. Add a new parsing branch in [intent_parser.py](intent_parser.py)
2. Add a corresponding handler in [query_engine.py](query_engine.py)
3. Wire the new handler into the dispatch logic in the query engine

### Add a new stat keyword

The parser contains a mapping of common terms to dataset columns. You can add new terms by updating the stat keyword table in [intent_parser.py](intent_parser.py).

### Add a new position keyword

Position-based matching is handled by a position keyword dictionary in [intent_parser.py](intent_parser.py). New roles or aliases can be added there.

### Add new metrics or derived columns

If you want richer analysis, you can:

- add new columns during dataset loading in [data_loader.py](data_loader.py),
- create new derived fields such as aggression, shooting efficiency, or market value ratio,
- expose them through query logic in [query_engine.py](query_engine.py).

## Data assumptions and limitations

This project is intentionally simple and has a few constraints:

- It is rule-based rather than AI-driven.
- It depends on a local CSV dataset, not a live API.
- It uses short-name matching and fuzzy matching for player names, which may occasionally be imperfect.
- The parser is designed for common, straightforward phrasing rather than highly complex natural language.

These limitations are part of the project’s charm: it remains easy to understand, modify, and run locally.

## Troubleshooting

### Dataset not found

If you see an error saying the dataset is missing, confirm that:

- the file exists at [data/players.csv](data/players.csv),
- the filename is correct,
- the file is not empty.

### Missing columns

If you use a slightly different FIFA dataset version, some columns may differ. The loader is designed to be tolerant, but you may need to adjust the required columns in [data_loader.py](data_loader.py).

### Questions are not recognized

If the app does not understand a question:

- try wording it more directly,
- use common terms like "top", "best", "compare", or "under",
- add new parsing rules in [intent_parser.py](intent_parser.py) if you want broader coverage.

## Summary

This project is a compact example of a domain-specific assistant built around structured sports data. It shows how to combine:

- data cleaning,
- lightweight natural language parsing,
- query-based analytics,
- and a simple interactive UI

into a functional, fully local application.

