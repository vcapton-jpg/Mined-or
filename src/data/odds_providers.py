"""
Provider d'odds autorisé : The Odds API.
Pas de scraping ; utilisation exclusive de l'API officielle.
"""
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from sqlalchemy import text

from .db import get_engine, get_session

load_dotenv(Path(__file__).resolve().parents[2] / "config" / ".env")

ODDS_API_BASE = "https://api.the-odds-api.com/v4"
def get_sport_keys(api_key: str, prefix: str) -> list[str]:
    """
    Récupère les sport keys disponibles via /v4/sports et filtre par préfixe.
    Ex: prefix='tennis_atp_' ou 'tennis_wta_'.
    """
    url = f"{ODDS_API_BASE}/sports"
    with httpx.Client(timeout=30.0) as client:
        r = client.get(url, params={"apiKey": api_key})
        r.raise_for_status()
        sports = r.json()

    keys = [s.get("key", "") for s in sports]
    keys = [k for k in keys if k.startswith(prefix)]
    return keys


class OddsApiProvider:
    """Client pour The Odds API (tennis)."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("THE_ODDS_API_KEY")
        if not self.api_key:
            raise ValueError("THE_ODDS_API_KEY is required for OddsApiProvider")

    def list_sports(self) -> list[dict]:
        """Liste les sport_key disponibles (ex. tennis_atp_*)."""
        with httpx.Client() as client:
            r = client.get(f"{ODDS_API_BASE}/sports", params={"apiKey": self.api_key})
            r.raise_for_status()
            return r.json()

    def get_odds(self, sport_key: str, regions: str = "eu", markets: str = "h2h") -> list[dict]:
        """
        Récupère les cotes pour un sport.
        sport_key: ex. tennis_atp_aus_open_singles
        regions: eu, uk, us, au
        markets: h2h, spreads, totals (selon disponibilité)
        """
        with httpx.Client() as client:
            r = client.get(
                f"{ODDS_API_BASE}/sports/{sport_key}/odds",
                params={"apiKey": self.api_key, "regions": regions, "markets": markets},
            )
            r.raise_for_status()
            return r.json()

    def get_events(self, sport_key: str) -> list[dict]:
        """Liste les événements (fixtures) à venir."""
        with httpx.Client() as client:
            r = client.get(
                f"{ODDS_API_BASE}/sports/{sport_key}/events",
                params={"apiKey": self.api_key},
            )
            r.raise_for_status()
            return r.json()


def _match_id_from_event(ev: dict) -> str:
    """Génère un match_id stable à partir de l'événement Odds API."""
    home = ev.get("home_team") or ev.get("competitors", [{}])[0].get("name", "A")
    away = ev.get("away_team") or (ev.get("competitors", [{}])[1].get("name", "B") if len(ev.get("competitors", [])) > 1 else "B")
    return f"odds_api_{ev.get('id', '')}_{home}_{away}".replace(" ", "_")[:128]


def _ensure_match_and_players(session, ev: dict, match_id: str):
    """Crée ou met à jour match + joueurs à partir d'un événement."""
    home = ev.get("home_team") or "Unknown"
    away = ev.get("away_team") or "Unknown"
    # IDs simplifiés pour l'API (noms normalisés)
    pa_id = "odds_" + home.replace(" ", "_")[:32]
    pb_id = "odds_" + away.replace(" ", "_")[:32]
    for pid, name in [(pa_id, home), (pb_id, away)]:
        session.execute(
    text("""
    INSERT OR REPLACE INTO odds_snapshots
    (match_id, timestamp, sportsbook, market_type,
     selection, selection_id, odds, line, live_flag, raw_json)
    VALUES (:match_id, :ts, :sportsbook, :market_type,
            :selection, :selection_id, :odds, :line, 0, :raw_json)
    """),
    {
        "match_id": match_id,
        "ts": ts,
        "sportsbook": sportsbook,
        "market_type": market_type,
        "selection": name,
        "selection_id": name,
        "odds": odds,
        "line": point,
        "raw_json": str(ev),
    }
)


    ts = datetime.utcnow().isoformat()
    count = 0
    try:
        for ev in events:
            match_id = ev.get("id") or _match_id_from_event(ev)
            _ensure_match_and_players(session, ev, match_id)
            for bookmaker in ev.get("bookmakers", []):
                sportsbook = bookmaker.get("key", "unknown")
                for market in bookmaker.get("markets", []):
                    market_type = market.get("key", "h2h")
                    for outcome in market.get("outcomes", []):
                        name = outcome.get("name", "")
                        odds = float(outcome.get("price", 0))
                        point = outcome.get("point")
                        try:
                            session.execute(
                                text("""
                                    INSERT OR REPLACE INTO odds_snapshots
                                    (match_id, timestamp, sportsbook, market_type, selection, odds, line, live_flag)
                                    VALUES (:match_id, :ts, :sportsbook, :market_type, :selection, :odds, :line, 0)
                                """),
                                {
                                    "match_id": match_id,
                                    "ts": ts,
                                    "sportsbook": sportsbook,
                                    "market_type": market_type,
                                    "selection": name,
                                    "odds": odds,
                                    "line": point,
                                },
                            )
                            count += 1
                        except Exception as e:
                            print("INSERT ERROR:", e)
        session.commit()
    finally:
        session.close()
    return count
def fetch_and_store_odds(
    sport_key: str = "tennis_atp_qatar_open",
    regions: str = "eu",
    markets: str = "h2h",
) -> int:
    """
    Appelle The Odds API, crée les matchs/joueurs si besoin,
    puis insère les cotes dans odds_snapshots.
    Retourne le nombre de lignes insérées.
    """

    provider = OddsApiProvider()
    events = provider.get_odds(sport_key, regions=regions, markets=markets)

    engine = get_engine()
    session = get_session()

    ts = datetime.utcnow().isoformat()
    count = 0

    try:
        for ev in events:
            match_id = _match_id_from_event(ev)

            # crée match + joueurs
            _ensure_match_and_players(session, ev, match_id)

            # boucle bookmakers → markets → outcomes
            for bookmaker in ev.get("bookmakers", []):
                sportsbook = bookmaker.get("key", "unknown")

                for market in bookmaker.get("markets", []):
                    market_type = market.get("key", "h2h")

                    for outcome in market.get("outcomes", []):
                        name = outcome.get("name", "")
                        odds = float(outcome.get("price", 0))
                        point = outcome.get("point")

                        session.execute(
                            text("""
                            INSERT OR REPLACE INTO odds_snapshots
                            (match_id, timestamp, sportsbook, market_type, selection, odds, line, live_flag)
                            VALUES (:match_id, :ts, :sportsbook, :market_type, :selection, :odds, :line, 0)
                            """),
                            {
                                "match_id": match_id,
                                "ts": ts,
                                "sportsbook": sportsbook,
                                "market_type": market_type,
                                "selection": name,
                                "odds": odds,
                                "line": point,
                            },
                        )

                        count += 1

        session.commit()

    finally:
        session.close()

    return count

