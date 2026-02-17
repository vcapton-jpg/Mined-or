#!/usr/bin/env python3
"""
Télécharge les CSV ATP (Jeff Sackmann) depuis GitHub.
Usage conforme à la licence : pas de scraping, téléchargement direct des fichiers.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import urllib.request

DATA_DIR = ROOT / "data" / "atp"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Fichiers CSV principaux (exemples - adapter les URLs si la structure GitHub change)
BASE = "https://raw.githubusercontent.com/JeffSackmann/tennis_atp/master"
FILES = ["atp_matches_2023.csv", "atp_matches_2022.csv", "atp_matches_2024.csv"]

def main():
    for f in FILES:
        url = f"{BASE}/{f}"
        dest = DATA_DIR / f
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"Downloaded {f}")
        except Exception as e:
            print(f"Skip {f}: {e}")
    print("Done. Run: python scripts/ingest_atp_csv.py to load into DB.")

if __name__ == "__main__":
    main()
