## What I built

This project is a lightweight, fully local FIFA 23 assistant that lets you ask natural-language questions about players and teams. It uses a simple rule-based parser to understand your question, then runs queries over a local FIFA dataset and displays the results in a Streamlit web app.

## How to run it

1. Create and activate a Python environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Download the FIFA dataset and place it at:
   ```text
   data/players.csv
   ```
4. Start the app:
   ```bash
   streamlit run app.py
   ```

## Dataset used

The app uses FIFA 23 player data from Kaggle:
https://www.kaggle.com/datasets/stefanoleone992/fifa-23-complete-player-dataset

The project expects the main player CSV (usually named `male_players.csv`) to be renamed and placed in the `data` folder as `players.csv`.

## Where AI / LLMs were used

This project does not use an LLM API or any external AI service. The "intelligence" is rule-based and built with:
- keyword and regex-based intent parsing,
- fuzzy matching for player names,
- pandas-based filtering and ranking.

So the app is fully offline once the dataset is available locally.

## Known limitations

- It is rule-based, not a true conversational AI system.
- It works best with straightforward questions and common phrasing.
- Player name matching can sometimes be imperfect, especially with misspellings or partial names.
- It depends on a local CSV dataset and does not pull live football data.

## Extra Information :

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