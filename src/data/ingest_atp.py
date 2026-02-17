"""
Ingestion des données ATP (style Jeff Sackmann).
Format attendu des CSV : colonnes type winner_id, loser_id, score, surface, best_of, tourney_date.
Téléchargement manuel ou script depuis GitHub (pas de scraping de pages web).
"""
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import get_engine


def parse_atp_score(score_str: str) -> tuple[Optional[int], Optional[int], Optional[int], Optional[int]]:
    """
    Parse un score type "6-4 6-3" ou "6-4 3-6 7-5" ou "6-7(3) 6-4".
    Returns (sets_winner, sets_loser, games_winner, games_loser).
    """
    if not score_str or pd.isna(score_str) or str(score_str).strip() == "":
        return None, None, None, None
    s = str(score_str).strip()
    sets_w, sets_l = 0, 0
    games_w, games_l = 0, 0
    # Retirer les tie-breaks entre parenthèses pour compter les jeux
    clean = re.sub(r"\(\d+\)", "", s)
    for part in clean.split():
        if "-" in part:
            a, b = part.split("-", 1)
            try:
                gw, gl = int(a), int(b)
                games_w += gw
                games_l += gl
                if gw > gl:
                    sets_w += 1
                else:
                    sets_l += 1
            except ValueError:
                continue
    return sets_w, sets_l, games_w, games_l


def _ensure_players(session: Session, winner_id: str, loser_id: str, winner_name: str, loser_name: str):
    for pid, name in [(winner_id, winner_name), (loser_id, loser_name)]:
        session.execute(
            text("""
                INSERT OR IGNORE INTO players (player_id, name, atp_id) VALUES (:id, :name, :atp_id)
            """),
            {"id": str(pid), "name": name or str(pid), "atp_id": int(pid) if str(pid).isdigit() else None},
        )
    session.commit()


def load_atp_matches_from_csv(
    csv_path: str | Path,
    session: Optional[Session] = None,
    source: str = "atp_csv",
    date_col: str = "tourney_date",
    winner_id_col: str = "winner_id",
    loser_id_col: str = "loser_id",
    winner_name_col: str = "winner_name",
    loser_name_col: str = "loser_name",
    score_col: str = "score",
    surface_col: str = "surface",
    best_of_col: str = "best_of",
) -> int:
    """
    Charge les matchs depuis un CSV type Sackmann. Crée les joueurs si besoin.
    Retourne le nombre de matchs insérés/mis à jour.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {path}")
    df = pd.read_csv(path)
    for c in [date_col, winner_id_col, loser_id_col, score_col]:
        if c not in df.columns:
            raise ValueError(f"Missing column: {c}")

    from .db import get_session
    use_session = session if session is not None else get_session()
    committed = 0
    try:
        for _, row in df.iterrows():
            w_id = str(row[winner_id_col]).strip()
            l_id = str(row[loser_id_col]).strip()
            score_str = row.get(score_col, "")
            surface = str(row.get(surface_col, "hard")).strip().lower() if surface_col in df.columns else "hard"
            best_of = int(row.get(best_of_col, 3)) if best_of_col in df.columns else 3
            try:
                tourney_date = row[date_col]
                if isinstance(tourney_date, (int, float)):
                    tourney_date = datetime.strptime(str(int(tourney_date)), "%Y%m%d").date()
                else:
                    tourney_date = pd.to_datetime(tourney_date).date()
            except Exception:
                continue
            sets_w, sets_l, games_w, games_l = parse_atp_score(score_str)
            match_id = f"atp_{w_id}_{l_id}_{tourney_date}"
            w_name = row.get(winner_name_col, w_id)
            l_name = row.get(loser_name_col, l_id)
            _ensure_players(use_session, w_id, l_id, str(w_name), str(l_name))
            use_session.execute(
                text("""
                    INSERT OR REPLACE INTO matches (
                        match_id, player_a_id, player_b_id, tournament, surface, best_of,
                        match_date, status, winner_id, score, sets_a, sets_b, games_a, games_b, source
                    ) VALUES (
                        :match_id, :pa, :pb, :tournament, :surface, :best_of, :match_date,
                        'completed', :winner_id, :score, :sets_a, :sets_b, :games_a, :games_b, :source
                    )
                """),
                {
                    "match_id": match_id,
                    "pa": w_id,
                    "pb": l_id,
                    "tournament": str(row.get("tourney_name", "")),
                    "surface": surface,
                    "best_of": best_of,
                    "match_date": tourney_date,
                    "winner_id": w_id,
                    "score": str(score_str)[:64] if score_str else None,
                    "sets_a": sets_w,
                    "sets_b": sets_l,
                    "games_a": games_w,
                    "games_b": games_l,
                    "source": source,
                },
            )
            committed += 1
        if session is None:
            use_session.commit()
    finally:
        if session is None and use_session is not None:
            try:
                use_session.close()
            except Exception:
                pass
    return committed
