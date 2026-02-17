#!/usr/bin/env python3
"""Entraîne le modèle set-level sur les matchs en base et le sauvegarde."""
import sys
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import text
import pandas as pd

from src.data.db import get_engine, init_db
from src.features.builder import build_match_features, get_feature_names
from src.models.set_level import SetLevelModel

def main():
    init_db()
    engine = get_engine()
    # Charger tous les matchs complétés avec score
    q = text("""
        SELECT match_id, player_a_id, player_b_id, winner_id, surface, best_of, match_date, sets_a, sets_b
        FROM matches WHERE status = 'completed' AND sets_a IS NOT NULL AND sets_b IS NOT NULL
        ORDER BY match_date
    """)
    df = pd.read_sql(q, engine)
    if df.empty:
        print("No completed matches in DB. Load ATP data first (scripts/ingest_atp_csv.py).")
        return

    # Une ligne par set, côté joueur A. On double avec (pb, pa, 1-won_set) pour équilibrer l’ordre.
    long_sets = []
    for _, m in df.iterrows():
        pa, pb = m["player_a_id"], m["player_b_id"]
        sets_a = int(m["sets_a"] or 0)
        sets_b = int(m["sets_b"] or 0)
        if sets_a + sets_b == 0:
            continue
        first = True
        for _ in range(sets_a):
            long_sets.append({"player_a_id": pa, "player_b_id": pb, "won_set": 1, "surface": m["surface"], "best_of": m["best_of"], "match_date": m["match_date"], "is_first_set": 1 if first else 0})
            first = False
        for _ in range(sets_b):
            long_sets.append({"player_a_id": pa, "player_b_id": pb, "won_set": 0, "surface": m["surface"], "best_of": m["best_of"], "match_date": m["match_date"], "is_first_set": 1 if first else 0})
            first = False
        # Même match vu de l’autre côté (évite biais “player_a = winner”)
        first = True
        for _ in range(sets_b):
            long_sets.append({"player_a_id": pb, "player_b_id": pa, "won_set": 1, "surface": m["surface"], "best_of": m["best_of"], "match_date": m["match_date"], "is_first_set": 1 if first else 0})
            first = False
        for _ in range(sets_a):
            long_sets.append({"player_a_id": pb, "player_b_id": pa, "won_set": 0, "surface": m["surface"], "best_of": m["best_of"], "match_date": m["match_date"], "is_first_set": 1 if first else 0})
            first = False
    long_df = pd.DataFrame(long_sets)
    if long_df.empty:
        print("No set-level rows.")
        return

    feat_cols = get_feature_names()
    feats_list = []
    for _, row in long_df.iterrows():
        f = build_match_features(
            row["player_a_id"], row["player_b_id"],
            surface=row["surface"] or "hard",
            best_of=int(row["best_of"] or 3),
            match_date=row["match_date"],
        )
        feats_list.append([f.get(k, 0) for k in feat_cols])
    for i, k in enumerate(feat_cols):
        long_df[k] = [x[i] for x in feats_list]

    X = long_df[feat_cols].fillna(0).values
    y = long_df["won_set"].values.reshape(-1, 1)
    is_first = long_df["is_first_set"].values.reshape(-1, 1)

    model = SetLevelModel()
    model.feature_names = feat_cols
    model.fit(X, y, is_first_set=is_first)
    out_dir = ROOT / "data" / "models"
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save(out_dir / "set_model.joblib")
    print(f"Model saved to {out_dir / 'set_model.joblib'}")

if __name__ == "__main__":
    main()
