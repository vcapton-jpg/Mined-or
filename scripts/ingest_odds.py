#!/usr/bin/env python3
"""Récupère les odds via The Odds API et les enregistre (snapshots)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / "config" / ".env")

if not os.getenv("THE_ODDS_API_KEY"):
    print("Set THE_ODDS_API_KEY in config/.env")
    sys.exit(1)

from src.data.db import init_db
from src.data.odds_providers import fetch_and_store_odds

def main():
    init_db()
    # Sport key dépend des tournois disponibles (voir API docs)
    sport_key = os.getenv("ODDS_SPORT_KEY", "tennis_atp_aus_open_singles")
    n = fetch_and_store_odds(sport_key=sport_key, regions="eu", markets="h2h")
    print(f"Stored {n} odds snapshots")

if __name__ == "__main__":
    main()
