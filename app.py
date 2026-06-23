"""
app.py  –  FIFA 23 Data Assistant
Streamlit entry point. UI only – no data logic lives here.

Run with:
    streamlit run app.py
"""

import streamlit as st
import pandas as pd

from data_loader import load_data
from intent_parser import parse_intent
from query_engine import run_query

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="FIFA Assistant",
    page_icon="⚽",
    layout="wide",
)

# ── Load data (cached so it only runs once) ───────────────────────────────────

@st.cache_data(show_spinner="Loading FIFA dataset…")
def get_data():
    return load_data()


try:
    df = get_data()
    data_ok = True
except FileNotFoundError as e:
    st.error(str(e))
    st.stop()
except Exception as e:
    st.error(f"Unexpected error loading data: {e}")
    st.stop()

# Pre-compute known player names for the intent parser.
# Higher-rated players come first so fuzzy ties prefer likely user intent.
known_names = (
    df.sort_values("overall", ascending=False)["short_name"]
    .dropna()
    .drop_duplicates()
    .tolist()
)

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("⚽ FIFA Assistant")
    st.markdown(f"**{len(df):,} players** loaded")
    st.markdown("---")
    st.markdown("**Example questions**")
    examples = [
        "Show me the top 10 players by overall rating",
        "Find the best young players under 23",
        "Best strikers with pace above 85",
        "Which teams have the highest average player rating?",
        "Give me a short analysis of the best value players",
        "Top 5 players by passing",
        "Show me the best goalkeepers",
        "Who are the best defenders with physical above 80?",
    ]
    for ex in examples:
        if st.button(ex, width="stretch"):
            st.session_state["pending_question"] = ex

    st.markdown("---")
    st.caption("Data: FIFA 23 via Kaggle (stefanoleone992)")

# ── Chat history ──────────────────────────────────────────────────────────────

if "history" not in st.session_state:
    st.session_state["history"] = []

# ── Main area ─────────────────────────────────────────────────────────────────

st.markdown("## ⚽ FIFA 23 Data Assistant")
st.markdown("Ask me anything about players or teams.")

# Input — handle sidebar button presses via pending_question
prefill = st.session_state.pop("pending_question", "")
question = st.chat_input("Ask a question…", )

# Sidebar button fills the chat input via rerun trick
if prefill and not question:
    question = prefill

# ── Process question ──────────────────────────────────────────────────────────

if question:
    st.session_state["history"].append({"role": "user", "text": question})

    intent = parse_intent(question, known_names=known_names)
    result = run_query(df, intent)

    st.session_state["history"].append({"role": "assistant", "result": result,
                                        "question": question})

# ── Render history ────────────────────────────────────────────────────────────

for entry in st.session_state["history"]:
    if entry["role"] == "user":
        with st.chat_message("user"):
            st.write(entry["text"])
    else:
        with st.chat_message("assistant"):
            result = entry["result"]
            rtype = result.get("type")

            # ── Message / heading ────────────────────────────────────────────
            if result.get("message") and rtype != "error":
                st.markdown(result["message"])

            # ── Error ────────────────────────────────────────────────────────
            if rtype == "error":
                st.warning(result["message"])

            # Player profile
            elif rtype == "profile":
                data = result.get("data")
                if data is not None and not data.empty:
                    with st.expander("View as table"):
                        st.dataframe(
                            data,
                            width="stretch",
                            hide_index=True,
                        )

            # ── Table ────────────────────────────────────────────────────────
            elif rtype == "table":
                data = result.get("data")
                if data is not None and not data.empty:
                    st.dataframe(
                        data,
                        width="stretch",
                        hide_index=True,
                    )
                else:
                    st.info("No results found.")

            # ── Comparison ───────────────────────────────────────────────────
            elif rtype == "comparison":
                data = result.get("data")
                if data is not None:
                    players = result.get("players", [])

                    # Colour the Better column
                    def highlight_winner(row):
                        styles = [""] * len(row)
                        better_idx = data.columns.get_loc("Better")
                        if row["Better"] == players[0]:
                            styles[better_idx] = "background-color: #d4edda; color: #155724"
                        elif row["Better"] == players[1]:
                            styles[better_idx] = "background-color: #cce5ff; color: #004085"
                        return styles

                    styled = data.style.apply(highlight_winner, axis=1)
                    st.dataframe(styled, width="stretch", hide_index=True)

            # ── Value analysis (two tables + summary) ────────────────────────
            elif rtype == "value":
                st.markdown(result.get("summary", ""))
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown("#### 💰 Best value players (OVR per €1M)")
                    bv = result.get("best_value")
                    if bv is not None and not bv.empty:
                        st.dataframe(bv, width="stretch", hide_index=True)
                with col2:
                    st.markdown("#### 🌱 Highest growth potential (U24)")
                    bg = result.get("best_growth")
                    if bg is not None and not bg.empty:
                        st.dataframe(bg, width="stretch", hide_index=True)

# ── Empty state ───────────────────────────────────────────────────────────────

if not st.session_state["history"]:
    st.info("👈 Try one of the example questions in the sidebar, or type your own below.")
