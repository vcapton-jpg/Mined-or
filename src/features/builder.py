"""
Construction des features pour un match (joueur A vs joueur B) à partir des tables matches/players/odds.
"""
from datetime import datetime, timedelta
from typing import Any, Optional

import numpy as np
import pandas as pd
from sqlalchemy import text

from src.data.db import get_session
from src.features.tennis import (
    compute_surface_elo,
    form_recent,
    hold_break_rates,
    fatigue_features,
)
from config.constants import FORM_WINDOWS, SURFACES


def _matches_to_long_df(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Transforme une table matches (une ligne par match, winner/loser) en long (une ligne par joueur par match)."""
    rows = []
    for _, m in matches_df.iterrows():
        # winner = player_a si winner_id == player_a_id
        pa = m.get("player_a_id") or m.get("player_a")
        pb = m.get("player_b_id") or m.get("player_b")
        w_id = m.get("winner_id")
        surface = m.get("surface", "hard")
        best_of = m.get("best_of", 3)
        date = m.get("match_date") or m.get("match_date")
        score = m.get("score", "")
        sets_a = m.get("sets_a")
        sets_b = m.get("sets_b")
        games_a = m.get("games_a")
        games_b = m.get("games_b")
        if pa and pb:
            rows.append({
                "player_id": pa,
                "opponent_id": pb,
                "won": 1 if w_id == pa else 0,
                "surface": surface,
                "best_of": best_of,
                "match_date": date,
                "sets_w": sets_a or 0,
                "sets_l": sets_b or 0,
                "games_served": games_a or 0,
                "games_return": games_b or 0,
                "holds": int((games_a or 0) * 0.65),
                "breaks": int((games_b or 0) * 0.35),
            })
            rows.append({
                "player_id": pb,
                "opponent_id": pa,
                "won": 1 if w_id == pb else 0,
                "surface": surface,
                "best_of": best_of,
                "match_date": date,
                "sets_w": sets_b or 0,
                "sets_l": sets_a or 0,
                "games_served": games_b or 0,
                "games_return": games_a or 0,
                "holds": int((games_b or 0) * 0.65),
                "breaks": int((games_a or 0) * 0.35),
            })
    return pd.DataFrame(rows)


def build_player_rolling_stats(
    match_date: datetime | str,
    lookback_days: int = 365,
) -> pd.DataFrame:
    """
    Construit les stats rolling par joueur (ELO surface, hold/break, forme) à une date donnée.
    Retourne un DataFrame avec player_id, surface, elo, hold_rate, break_rate, win_rate_7d, win_rate_14d, win_rate_30d, rest_days.
    """
    session = get_session()
    try:
        if isinstance(match_date, str):
            match_date = pd.to_datetime(match_date)
        end = match_date
        start = end - timedelta(days=lookback_days)
        q = text("""
            SELECT match_id, player_a_id AS player_a, player_b_id AS player_b, winner_id,
                   surface, best_of, match_date, sets_a, sets_b, games_a, games_b, score
            FROM matches
            WHERE match_date >= :start AND match_date <= :end AND status = 'completed'
        """)
        df = pd.read_sql(q, session.get_bind(), params={"start": start.date(), "end": end.date()})
    finally:
        session.close()

    if df.empty:
        return pd.DataFrame()

    # Long format
    long = []
    for _, m in df.iterrows():
        pa, pb = m["player_a"], m["player_b"]
        w_id = m["winner_id"]
        for pid, oid, sets_w, sets_l, gs, gr in [
            (pa, pb, m["sets_a"] or 0, m["sets_b"] or 0, m["games_a"] or 0, m["games_b"] or 0),
            (pb, pa, m["sets_b"] or 0, m["sets_a"] or 0, m["games_b"] or 0, m["games_a"] or 0),
        ]:
            long.append({
                "player_id": pid,
                "opponent_id": oid,
                "won": 1 if w_id == pid else 0,
                "surface": m["surface"] or "hard",
                "best_of": m["best_of"] or 3,
                "match_date": m["match_date"],
                "sets_w": sets_w,
                "sets_l": sets_l,
                "games_served": gs,
                "games_return": gr,
                "holds": int(gs * 0.65),
                "breaks": int(gr * 0.35),
            })
    long_df = pd.DataFrame(long)
    long_df["match_date"] = pd.to_datetime(long_df["match_date"])

    long_df = compute_surface_elo(long_df, won_col="won")
    long_df = form_recent(long_df, won_col="won", windows=FORM_WINDOWS)
    long_df = fatigue_features(long_df)

    # Dernière valeur par (player_id, surface)
    agg = long_df.groupby(["player_id", "surface"]).agg({
        "elo": "last",
        "win_rate_7d": "last",
        "win_rate_14d": "last",
        "win_rate_30d": "last",
        "n_matches_7d": "last",
        "rest_days": "last",
    }).reset_index()
    hb = hold_break_rates(long_df)
    hb_agg = hb.groupby("player_id").agg({"hold_rate": "mean", "break_rate": "mean"}).reset_index()
    agg = agg.merge(hb_agg, on="player_id", how="left")
    agg["hold_rate"] = agg["hold_rate"].fillna(0.65)
    agg["break_rate"] = agg["break_rate"].fillna(0.35)
    return agg


def build_match_features(
    player_a_id: str,
    player_b_id: str,
    surface: str = "hard",
    best_of: int = 3,
    match_date: Optional[datetime | str] = None,
    odds_a: Optional[float] = None,
    odds_b: Optional[float] = None,
) -> dict[str, Any]:
    """
    Construit le vecteur de features pour le modèle set-level (côté joueur A).
    Inclut : elo_a, elo_b, hold_a, break_a, hold_b, break_b, form_7d_a, form_7d_b, rest_days_a, rest_days_b,
             surface (one-hot ou index), best_of, is_first_set, odds_implied_a, odds_implied_b, devig.
    """
    match_date = match_date or datetime.utcnow()
    if isinstance(match_date, str):
        match_date = pd.to_datetime(match_date)
    stats = build_player_rolling_stats(match_date)
    if stats.empty:
        stats = pd.DataFrame(columns=["player_id", "surface", "elo", "hold_rate", "break_rate", "win_rate_7d", "win_rate_14d", "win_rate_30d", "rest_days"])

    def get_row(pid: str, sur: str) -> dict:
        r = stats[(stats["player_id"] == pid) & (stats["surface"] == sur)]
        if r.empty:
            r = stats[stats["player_id"] == pid]
        if r.empty:
            return {"elo": 1500, "hold_rate": 0.65, "break_rate": 0.35, "win_rate_7d": 0.5, "win_rate_14d": 0.5, "win_rate_30d": 0.5, "rest_days": 7}
        return r.iloc[-1].to_dict()

    ra = get_row(player_a_id, surface)
    rb = get_row(player_b_id, surface)

    # Implied odds (devig simple : proportional)
    if odds_a and odds_b and odds_a > 0 and odds_b > 0:
        imp_a = 1.0 / odds_a
        imp_b = 1.0 / odds_b
        overround = imp_a + imp_b
        prob_a = imp_a / overround
        prob_b = imp_b / overround
    else:
        prob_a = prob_b = 0.5

    features = {
        "elo_a": ra["elo"],
        "elo_b": rb["elo"],
        "elo_diff": ra["elo"] - rb["elo"],
        "hold_a": ra["hold_rate"],
        "hold_b": rb["hold_rate"],
        "break_a": ra["break_rate"],
        "break_b": rb["break_rate"],
        "form_7d_a": ra["win_rate_7d"],
        "form_7d_b": rb["win_rate_7d"],
        "form_14d_a": ra["win_rate_14d"],
        "form_14d_b": rb["win_rate_14d"],
        "form_30d_a": ra["win_rate_30d"],
        "form_30d_b": rb["win_rate_30d"],
        "rest_days_a": ra.get("rest_days", 7),
        "rest_days_b": rb.get("rest_days", 7),
        "surface_hard": 1.0 if surface == "hard" else 0.0,
        "surface_clay": 1.0 if surface == "clay" else 0.0,
        "surface_grass": 1.0 if surface == "grass" else 0.0,
        "best_of": best_of,
        "odds_implied_a": prob_a,
        "odds_implied_b": prob_b,
    }
    return features


def get_feature_names() -> list[str]:
    """Liste des noms de features utilisés par le modèle (ordre fixe)."""
    return [
        "elo_diff",
        "hold_a",
        "hold_b",
        "break_a",
        "break_b",
        "form_7d_a",
        "form_7d_b",
        "form_14d_a",
        "form_14d_b",
        "form_30d_a",
        "form_30d_b",
        "rest_days_a",
        "rest_days_b",
        "surface_hard",
        "surface_clay",
        "surface_grass",
        "best_of",
        "odds_implied_a",
        "odds_implied_b",
    ]
