#!/usr/bin/env python3
"""Lance le backtest temporel et affiche les métriques."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.db import init_db
from src.backtest.runner import run_backtest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train_end", default="2023-06-01", help="Date fin entraînement (YYYY-MM-DD)")
    parser.add_argument("--test_start", default="2023-06-02")
    parser.add_argument("--test_end", default="2024-01-01")
    parser.add_argument("--kelly_cap", type=float, default=0.1)
    parser.add_argument("--min_ev", type=float, default=0.0)
    args = parser.parse_args()
    init_db()
    result = run_backtest(
        train_end_date=args.train_end,
        test_start_date=args.test_start,
        test_end_date=args.test_end,
        kelly_cap=args.kelly_cap,
        min_ev=args.min_ev,
    )
    if result.get("error"):
        print("Error:", result["error"])
        return
    print("Calibration:", result.get("calibration", {}))
    print("Betting:", result.get("betting", {}))
    print("Test matches:", result.get("n_test_matches", 0))

if __name__ == "__main__":
    main()
