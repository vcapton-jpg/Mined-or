#!/usr/bin/env python3
"""Charge les CSV ATP (data/atp/*.csv) en base après download."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.db import init_db, get_session
from src.data.ingest_atp import load_atp_matches_from_csv

def main():
    init_db()
    data_dir = ROOT / "data" / "atp"
    if not data_dir.exists():
        print("No data/atp. Run scripts/download_atp_data.py first.")
        return
    total = 0
    for f in sorted(data_dir.glob("atp_matches_*.csv")):
        # Colonnes Sackmann
        try:
            n = load_atp_matches_from_csv(
                f,
                date_col="tourney_date",
                winner_id_col="winner_id",
                loser_id_col="loser_id",
                winner_name_col="winner_name",
                loser_name_col="loser_name",
                score_col="score",
                surface_col="surface",
                best_of_col="best_of",
            )
            total += n
            print(f"{f.name}: {n} matches")
        except Exception as e:
            print(f"{f.name}: {e}")
    print(f"Total: {total} matches")

if __name__ == "__main__":
    main()
