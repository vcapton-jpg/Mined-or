"""
Backtest temporel : split train/test par date, pas de leakage, devig documenté.
"""
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from sqlalchemy import text

from src.data.db import get_engine, get_session
from src.features.builder import build_match_features, build_player_rolling_stats, get_feature_names
from src.models.set_level import SetLevelModel
from src.models.derived import derive_match_and_score_probs
from src.decision.ev_risk import devig_shin, kelly_fraction
from src.backtest.metrics import compute_calibration_metrics, compute_betting_metrics


def run_backtest(
    train_end_date: str,
    test_start_date: Optional[str] = None,
    test_end_date: Optional[str] = None,
    kelly_cap: float = 0.1,
    min_ev: float = 0.0,
) -> dict[str, Any]:
    """
    Split temporel : train sur matchs avant train_end_date, test sur [test_start_date, test_end_date].
    Pas d'utilisation d'odds post-match : on suppose que odds_snapshots a un timestamp avant le match.
    Retourne métriques calibration + betting et détails des paris simulés.
    """
    engine = get_engine()
    session = get_session()

    try:
        # Charger matchs d'entraînement (avec score pour construire les sets)
        q_train = text("""
            SELECT match_id, player_a_id, player_b_id, winner_id, surface, best_of, match_date, sets_a, sets_b
            FROM matches WHERE status = 'completed' AND match_date < :end
            ORDER BY match_date
        """)
        train_df = pd.read_sql(q_train, engine, params={"end": train_end_date})
    finally:
        session.close()

    if train_df.empty:
        return {"error": "No training data", "calibration": {}, "betting": {}}

    # Construire long format par set (côté joueur A = premier joueur du match)
    long_sets = []
    for _, m in train_df.iterrows():
        pa, pb = m["player_a_id"], m["player_b_id"]
        sets_a, sets_b = int(m["sets_a"] or 0), int(m["sets_b"] or 0)
        if sets_a + sets_b == 0:
            continue
        first = True
        for i in range(sets_a):
            long_sets.append({"player_a_id": pa, "player_b_id": pb, "won_set": 1, "surface": m["surface"], "best_of": m["best_of"], "match_date": m["match_date"], "is_first_set": 1 if first else 0})
            first = False
        for i in range(sets_b):
            long_sets.append({"player_a_id": pa, "player_b_id": pb, "won_set": 0, "surface": m["surface"], "best_of": m["best_of"], "match_date": m["match_date"], "is_first_set": 1 if first else 0})
            first = False
    if not long_sets:
        return {"error": "No set-level data", "calibration": {}, "betting": {}}

    long_df = pd.DataFrame(long_sets)
    feat_cols = get_feature_names()
    # Construire les features pour chaque ligne (match)
    feats_list = []
    for _, row in long_df.iterrows():
        f = build_match_features(row["player_a_id"], row["player_b_id"], surface=row["surface"] or "hard", best_of=int(row["best_of"] or 3), match_date=row["match_date"])
        feats_list.append([f.get(k, 0) for k in feat_cols])
    for i, k in enumerate(feat_cols):
        long_df[k] = [x[i] for x in feats_list]
    X = long_df[feat_cols].fillna(0).values
    y = long_df["won_set"].values.reshape(-1, 1)
    is_first = long_df["is_first_set"].values.reshape(-1, 1)

    model = SetLevelModel()
    model.feature_names = feat_cols
    model.fit(X, y, is_first_set=is_first)

    # Période de test
    t_start = test_start_date or train_end_date
    t_end = test_end_date or (pd.to_datetime(t_start) + timedelta(days=365)).strftime("%Y-%m-%d")
    q_test = text("""
        SELECT m.match_id, m.player_a_id, m.player_b_id, m.winner_id, m.surface, m.best_of, m.match_date, m.sets_a, m.sets_b,
               (SELECT AVG(o.odds) FROM odds_snapshots o WHERE o.match_id = m.match_id AND o.market_type = 'h2h' AND o.selection = m.player_a_id LIMIT 1) AS odds_a,
               (SELECT AVG(o.odds) FROM odds_snapshots o WHERE o.match_id = m.match_id AND o.market_type = 'h2h' AND o.selection = m.player_b_id LIMIT 1) AS odds_b
        FROM matches m
        WHERE m.status = 'completed' AND m.match_date >= :start AND m.match_date <= :end
        ORDER BY m.match_date
    """)
    test_df = pd.read_sql(q_test, engine, params={"start": t_start, "end": t_end})
    session.close()

    if test_df.empty:
        return {"calibration": {}, "betting": {}, "bets": [], "message": "No test matches"}

    y_true_list = []
    y_pred_list = []
    bets = []
    for _, row in test_df.iterrows():
        features = build_match_features(
            row["player_a_id"], row["player_b_id"],
            surface=row["surface"] or "hard",
            best_of=int(row["best_of"] or 3),
            match_date=row["match_date"],
            odds_a=row.get("odds_a"),
            odds_b=row.get("odds_b"),
        )
        p_set = (model.predict_proba_set1(features) + model.predict_proba_set_after(features)) / 2.0
        derived = derive_match_and_score_probs(p_set, int(row["best_of"] or 3))
        p_win = derived["match_win"]
        y_true_list.append(1 if row["winner_id"] == row["player_a_id"] else 0)
        y_pred_list.append(p_win)

        odds_a = row.get("odds_a")
        odds_b = row.get("odds_b")
        if odds_a and odds_b and odds_a > 0 and odds_b > 0:
            probs = devig_shin([odds_a, odds_b])
            fair_a = 1.0 / p_win if p_win > 0 else 999
            ev_a = p_win * odds_a - 1.0
            if ev_a >= min_ev:
                kelly = kelly_fraction(p_win, odds_a, cap=kelly_cap)
                stake = kelly
                ret = (odds_a * stake - stake) if row["winner_id"] == row["player_a_id"] else -stake
                bets.append({"match_id": row["match_id"], "stake": stake, "return": ret, "proba": p_win, "odds": odds_a, "ev": ev_a})

    y_true = np.array(y_true_list)
    y_pred = np.array(y_pred_list)
    calibration = compute_calibration_metrics(y_true, y_pred)
    if bets:
        stakes = np.array([b["stake"] for b in bets])
        returns = np.array([b["return"] for b in bets])
        betting = compute_betting_metrics(stakes, returns)
    else:
        betting = {"roi_pct": 0, "yield_per_bet": 0, "hit_rate": 0, "profit_factor": 0, "max_drawdown": 0, "total_bets": 0}

    return {
        "train_end_date": train_end_date,
        "test_start_date": t_start,
        "test_end_date": t_end,
        "calibration": calibration,
        "betting": betting,
        "bets_sample": bets[:20],
        "n_test_matches": len(test_df),
    }
