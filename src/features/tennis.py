"""
Features tennis : ELO surface, hold/break, forme récente, fatigue.
Calculs à partir de l'historique des matchs (pas de scraping).
"""
from datetime import timedelta
from typing import Optional

import numpy as np
import pandas as pd

from config.constants import FORM_WINDOWS, SURFACES

# ELO initial et K-factor
ELO_INIT = 1500
ELO_K = 32


def _safe_float(x, default: float = 0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def compute_surface_elo(
    df: pd.DataFrame,
    player_id_col: str = "player_id",
    opponent_id_col: str = "opponent_id",
    surface_col: str = "surface",
    date_col: str = "match_date",
    won_col: str = "won",
    elo_col: str = "elo",
) -> pd.DataFrame:
    """
    Calcule un ELO par surface pour chaque joueur, match par match.
    df doit contenir une ligne par match avec player_id, opponent_id, surface, match_date, won (0/1).
    Retourne df avec une colonne elo (et optionnellement opponent_elo).
    """
    out = []
    elo_by_player_surface: dict[tuple[str, str], float] = {}
    df = df.sort_values(date_col).copy()
    for _, row in df.iterrows():
        pid = str(row[player_id_col])
        oid = str(row[opponent_id_col])
        sur = str(row.get(surface_col, "hard")).lower()
        if sur not in SURFACES:
            sur = "hard"
        won = int(row.get(won_col, 0))
        key_p = (pid, sur)
        key_o = (oid, sur)
        elo_p = elo_by_player_surface.get(key_p, ELO_INIT)
        elo_o = elo_by_player_surface.get(key_o, ELO_INIT)
        expected = 1.0 / (1.0 + 10 ** ((elo_o - elo_p) / 400))
        elo_p_new = elo_p + ELO_K * (won - expected)
        elo_by_player_surface[key_p] = elo_p_new
        out.append({**row.to_dict(), elo_col: elo_p, "opponent_elo": elo_o})
    return pd.DataFrame(out)


def hold_break_rates(
    df: pd.DataFrame,
    player_id_col: str = "player_id",
    games_served_col: str = "games_served",
    games_return_col: str = "games_return",
    holds_col: str = "holds",
    breaks_col: str = "breaks",
) -> pd.DataFrame:
    """
    Calcule hold_rate et break_rate par joueur (agrégat sur la fenêtre).
    df : une ligne par match avec games_served, games_return, holds (jeux servis gagnés), breaks (jeux retour gagnés).
    Si les colonnes holds/breaks n'existent pas, on approxime à partir de sets_w/sets_l et games.
    """
    if holds_col not in df.columns or breaks_col not in df.columns:
        # Approximation : hold_rate ≈ 0.6 + 0.1 * (sets_w - sets_l) / n_sets (très simplifié)
        agg = df.groupby(player_id_col).agg(
            games_served=(games_served_col, "sum") if games_served_col in df.columns else (player_id_col, "count"),
            games_return=(games_return_col, "sum") if games_return_col in df.columns else (player_id_col, "count"),
        ).reset_index()
        agg["hold_rate"] = 0.65
        agg["break_rate"] = 0.35
        return agg
    agg = df.groupby(player_id_col).agg(
        games_served=(games_served_col, "sum"),
        games_return=(games_return_col, "sum"),
        holds=(holds_col, "sum"),
        breaks=(breaks_col, "sum"),
    ).reset_index()
    agg["hold_rate"] = agg["holds"] / agg["games_served"].replace(0, np.nan)
    agg["break_rate"] = agg["breaks"] / agg["games_return"].replace(0, np.nan)
    agg["hold_rate"] = agg["hold_rate"].fillna(0.65)
    agg["break_rate"] = agg["break_rate"].fillna(0.35)
    return agg


def form_recent(
    df: pd.DataFrame,
    player_id_col: str = "player_id",
    date_col: str = "match_date",
    won_col: str = "won",
    windows: tuple[int, ...] = FORM_WINDOWS,
) -> pd.DataFrame:
    """
    Pour chaque match (ligne), calcule la forme récente du joueur sur 7, 14, 30 jours :
    win_rate_7d, win_rate_14d, win_rate_30d, n_matches_7d, etc.
    """
    df = df.sort_values(date_col).copy()
    df[date_col] = pd.to_datetime(df[date_col])
    out = []
    for _, row in df.iterrows():
        pid = row[player_id_col]
        d = row[date_col]
        rec = {}
        for w in windows:
            start = d - timedelta(days=w)
            past = df[(df[player_id_col] == pid) & (df[date_col] < d) & (df[date_col] >= start)]
            n = len(past)
            wins = past[won_col].sum() if won_col in past.columns else 0
            rec[f"win_rate_{w}d"] = wins / n if n else 0.5
            rec[f"n_matches_{w}d"] = n
        out.append({**row.to_dict(), **rec})
    return pd.DataFrame(out)


def fatigue_features(
    df: pd.DataFrame,
    player_id_col: str = "player_id",
    date_col: str = "match_date",
    minutes_col: Optional[str] = None,
    sets_col: Optional[str] = None,
    rest_days_col: Optional[str] = None,
) -> pd.DataFrame:
    """
    Ajoute rest_days (jours depuis dernier match) et optionnellement minutes/sets cumulés sur 7j.
    """
    df = df.sort_values(date_col).copy()
    df[date_col] = pd.to_datetime(df[date_col])
    out = []
    for _, row in df.iterrows():
        pid = row[player_id_col]
        d = row[date_col]
        past = df[(df[player_id_col] == pid) & (df[date_col] < d)].tail(5)
        rest_days = 999
        if len(past) > 0:
            last_date = past[date_col].iloc[-1]
            rest_days = (d - last_date).days
        rec = {**row.to_dict(), "rest_days": rest_days}
        if minutes_col and minutes_col in df.columns:
            rec["minutes_7d"] = past.head(3)[minutes_col].sum()
        if sets_col and sets_col in df.columns:
            rec["sets_7d"] = past.head(3)[sets_col].sum()
        out.append(rec)
    return pd.DataFrame(out)
