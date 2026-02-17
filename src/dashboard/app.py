"""
Streamlit dashboard : suivi des prédictions et des tickets.
"""
import streamlit as st
from pathlib import Path
import sys

# Ajouter la racine du projet au path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import httpx

API_BASE = "http://localhost:8000"  # À adapter si besoin


st.set_page_config(page_title="Mined'or Tennis", layout="wide")
st.title("Mined'or — Prédictions Tennis")

tab1, tab2, tab3 = st.tabs(["Prédictions match", "Picks / Tickets", "Backtest"])

with tab1:
    st.subheader("Prédictions par marché")
    col1, col2 = st.columns(2)
    with col1:
        match_id = st.text_input("Match ID (optionnel)")
    with col2:
        player_a = st.text_input("Joueur A ID")
        player_b = st.text_input("Joueur B ID")
    surface = st.selectbox("Surface", ["hard", "clay", "grass"], index=0)
    best_of = st.radio("Format", [3, 5], index=0)
    if st.button("Prédire"):
        try:
            params = {"surface": surface, "best_of": best_of}
            if match_id:
                params["match_id"] = match_id
            else:
                params["player_a_id"] = player_a
                params["player_b_id"] = player_b
            r = httpx.get(f"{API_BASE}/predict_markets", params=params, timeout=10.0)
            if r.status_code != 200:
                st.error(r.text)
            else:
                data = r.json()
                st.write("**P(set)**:", round(data.get("p_set", 0), 3))
                st.write("**Marchés**:")
                for k, v in data.get("markets", {}).items():
                    st.write(f"- {k}: proba={v.get('proba', 0):.3f}, fair_odds={v.get('fair_odds', 0):.2f}" + (f", EV={v.get('ev', 0):.2%}" if v.get("ev") is not None else ""))
        except Exception as e:
            st.error(str(e))

with tab2:
    st.subheader("Tickets SAFE / FUN / SUPER FUN")
    target = st.selectbox("Cible", ["safe", "fun", "superfun"], index=0)
    if st.button("Charger les picks"):
        try:
            r = httpx.get(f"{API_BASE}/picks", params={"target": target, "limit": 30}, timeout=10.0)
            if r.status_code != 200:
                st.error(r.text)
            else:
                data = r.json()
                tickets = data.get("tickets", [])
                if not tickets:
                    st.info(data.get("message", "Aucun ticket"))
                else:
                    for i, t in enumerate(tickets):
                        with st.expander(f"Ticket {i+1} — cote {t.get('total_odds', 0):.2f} — score {t.get('score_adjusted', 0):.3f}"):
                            st.write("Proba combinée:", round(t.get("proba_combined", 0), 3))
                            st.write("EV combiné:", round(t.get("ev_combined", 0), 3))
                            st.write("Justification:", t.get("justification", ""))
                            for leg in t.get("legs", []):
                                st.write(f"  - {leg.get('market_type')} ({leg.get('selection')}) @ {leg.get('odds', 0):.2f}")
        except Exception as e:
            st.error(str(e))

with tab3:
    st.subheader("Backtest (métriques)")
    train_end = st.text_input("Date fin train (YYYY-MM-DD)", value="2023-06-01")
    test_start = st.text_input("Date début test", value="2023-06-02")
    test_end = st.text_input("Date fin test", value="2024-01-01")
    if st.button("Lancer backtest"):
        st.info("Lancer le backtest via: python scripts/run_backtest.py")
        st.code(f"python scripts/run_backtest.py --train_end {train_end} --test_start {test_start} --test_end {test_end}")
