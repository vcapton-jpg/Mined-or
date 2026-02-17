"""
FastAPI : /predict_markets et /picks.
"""
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.models.predictor import MatchPredictor
from src.decision.ev_risk import ev_risk_score
from src.decision.tickets import build_tickets
from src.data.db import get_session
from sqlalchemy import text

app = FastAPI(title="Mined'or Tennis Prediction", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"])

# Charge le modèle au démarrage si présent
MODEL_PATH = Path(__file__).resolve().parents[2] / "data" / "models" / "set_model.joblib"
predictor = None
if MODEL_PATH.exists():
    try:
        predictor = MatchPredictor(model_path=MODEL_PATH)
    except Exception:
        predictor = MatchPredictor()


class PredictMarketsResponse(BaseModel):
    match: dict
    p_set: float
    markets: dict


@app.get("/predict_markets")
def predict_markets(
    match_id: Optional[str] = Query(None, description="ID du match"),
    player_a_id: Optional[str] = Query(None),
    player_b_id: Optional[str] = Query(None),
    surface: str = Query("hard"),
    best_of: int = Query(3),
):
    """
    Prédictions par marché pour un match.
    Soit match_id (on récupère joueurs/surface/best_of en base), soit player_a_id + player_b_id.
    """
    if match_id:
        session = get_session()
        try:
            row = session.execute(
                text("SELECT player_a_id, player_b_id, surface, best_of FROM matches WHERE match_id = :mid"),
                {"mid": match_id},
            ).fetchone()
            if not row:
                return {"error": "Match not found"}
            player_a_id, player_b_id = row[0], row[1]
            surface = row[2] or "hard"
            best_of = int(row[3] or 3)
        finally:
            session.close()
    if not player_a_id or not player_b_id:
        return {"error": "Provide match_id or player_a_id and player_b_id"}
    result = predictor.predict_markets(player_a_id, player_b_id, surface=surface, best_of=best_of)
    return PredictMarketsResponse(
        match=result["match"],
        p_set=result["p_set"],
        markets=result["markets"],
    )


@app.get("/picks")
def picks(
    target: str = Query("safe", description="safe | fun | superfun"),
    limit: int = Query(20),
):
    """
    Picks / tickets pour la cible choisie (SAFE / FUN / SUPER FUN).
    Construit des candidats à partir des matchs à venir avec odds, puis build_tickets.
    """
    session = get_session()
    try:
        rows = session.execute(
            text("""
                SELECT m.match_id, m.player_a_id, m.player_b_id, m.surface, m.best_of,
                       (SELECT AVG(o.odds) FROM odds_snapshots o WHERE o.match_id = m.match_id AND o.market_type = 'h2h' AND o.selection = m.player_a_id) AS odds_a,
                       (SELECT AVG(o.odds) FROM odds_snapshots o WHERE o.match_id = m.match_id AND o.market_type = 'h2h' AND o.selection = m.player_b_id) AS odds_b
                FROM matches m
                WHERE m.status = 'scheduled' AND m.match_id IN (SELECT DISTINCT match_id FROM odds_snapshots)
                LIMIT 100
            """)
        ).fetchall()
    finally:
        session.close()

    if not rows:
        return {"tickets": [], "message": "No upcoming matches with odds"}

    candidates = []
    for r in rows:
        match_id, pa, pb, surface, best_of, odds_a, odds_b = r[0], r[1], r[2], r[3] or "hard", r[4] or 3, r[5], r[6]
        if not odds_a or not odds_b:
            continue
        out = predictor.predict_markets(pa, pb, surface=surface, best_of=best_of, odds_a=odds_a, odds_b=odds_b)
        for market_key, data in out["markets"].items():
            if market_key.endswith("_b") and "h2h" in market_key:
                continue
            proba = data.get("proba", 0)
            fair = data.get("fair_odds", 0)
            odds = odds_a if data.get("selection") == pa else (odds_b if data.get("selection") == pb else fair)
            ev = data.get("ev")
            if ev is None and odds and odds > 0:
                ev = proba * odds - 1.0
            rs = ev_risk_score(proba, odds or fair, risk_weight=0.5)
            candidates.append({
                "match_id": match_id,
                "market_type": market_key,
                "selection": data.get("selection"),
                "proba": proba,
                "odds": odds,
                "fair_odds": fair,
                "ev": ev,
                "risk": rs["risk"],
                "score": rs["score"],
            })
    tickets = build_tickets(candidates, target_tier=target, min_ev=-0.2)
    return {"tickets": tickets[:limit], "target": target}


@app.get("/health")
def health():
    return {"status": "ok"}
