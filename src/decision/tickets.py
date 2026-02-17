"""
Génération de tickets (simple ou combiné) classés SAFE / FUN / SUPER FUN.
Contraintes : cible de cote, corrélation limitée, diversification marchés/matchs.
"""
from itertools import combinations
from typing import Any, Optional

from config.constants import TICKET_TIERS


def _total_odds(selections: list[dict]) -> float:
    """Cote combinée (accumulée) pour une liste de sélections."""
    o = 1.0
    for s in selections:
        o *= s.get("odds", 0) or 0
    return o


def _selection_correlation(s1: dict, s2: dict) -> float:
    """
    Pénalité de corrélation : 1 si même match + marché redondant (ex moneyline + handicap proche), 0 sinon.
    Simplifié : même match + même type de marché = haute corrélation.
    """
    if s1.get("match_id") != s2.get("match_id"):
        return 0.0
    if s1.get("market_type") == s2.get("market_type"):
        return 1.0
    # moneyline + "au moins 1 set" pour le même joueur = corrélés
    if {"h2h", "player_wins_at_least_one_set"} <= {s1.get("market_type"), s2.get("market_type")}:
        if s1.get("selection") == s2.get("selection"):
            return 0.8
    return 0.2


def build_tickets(
    candidates: list[dict],
    target_tier: str = "safe",
    max_legs: Optional[int] = None,
    risk_lambda: float = 0.5,
    min_ev: float = 0.0,
) -> list[dict]:
    """
    Construit des tickets (singles + combinés) pour atteindre la cible de cote du tier.
    candidates : liste de dicts avec au minimum market_type, selection, proba, odds, ev, risk_score, match_id.
    Retourne une liste de tickets avec total_odds, proba_combined, ev_combined, risk_score, legs, justification.
    """
    tier_config = TICKET_TIERS.get(target_tier, TICKET_TIERS["safe"])
    target = tier_config["target_odds"]
    tolerance = tier_config["tolerance"]
    max_l = max_legs or tier_config["max_legs"]
    min_odds = tier_config.get("min_odds")

    # Filtrer par EV minimal
    cand = [c for c in candidates if c.get("ev") is not None and c.get("ev", -1) >= min_ev]
    if not cand:
        cand = candidates

    out = []
    # Singles
    for c in cand:
        odds = c.get("odds") or c.get("fair_odds")
        if not odds or odds <= 0:
            continue
        if target_tier == "superfun" and min_odds and odds < min_odds:
            continue
        if abs(odds - target) <= tolerance or (target_tier == "superfun" and odds >= min_odds):
            out.append({
                "tier": target_tier,
                "legs": [c],
                "total_odds": odds,
                "proba_combined": c.get("proba", 0),
                "ev_combined": c.get("ev", 0),
                "risk_score": c.get("risk", 0),
                "score_adjusted": c.get("score", 0),
                "justification": _short_justification([c]),
            })

    # Combinés 2 à max_legs
    for r in range(2, max_l + 1):
        for combo in combinations(cand, r):
            # Limiter corrélation : pas deux legs trop corrélés
            corr = 0.0
            for i, a in enumerate(combo):
                for b in combo[i + 1 :]:
                    corr += _selection_correlation(a, b)
            if corr > 0.5:
                continue
            total_o = _total_odds([{"odds": c.get("odds") or c.get("fair_odds")} for c in combo])
            proba_c = 1.0
            for c in combo:
                proba_c *= c.get("proba", 0)
            ev_c = total_o * proba_c - 1.0 if total_o > 0 else -1.0
            risk_c = sum(c.get("risk", 0.5) for c in combo) / len(combo) + 0.1 * corr
            score_c = ev_c - risk_lambda * risk_c
            if target_tier == "superfun" and min_odds and total_o < min_odds:
                continue
            if abs(total_o - target) <= tolerance or (target_tier == "superfun" and total_o >= min_odds):
                out.append({
                    "tier": target_tier,
                    "legs": list(combo),
                    "total_odds": total_o,
                    "proba_combined": proba_c,
                    "ev_combined": ev_c,
                    "risk_score": risk_c,
                    "score_adjusted": score_c,
                    "justification": _short_justification(combo),
                })

    # Trier par score ajusté décroissant
    out.sort(key=lambda x: x.get("score_adjusted", -999), reverse=True)
    return out[:50]


def _short_justification(legs: list[dict]) -> str:
    """Justification courte : top features / marchés."""
    parts = []
    for leg in legs:
        mt = leg.get("market_type", "")
        sel = leg.get("selection", "")
        ev = leg.get("ev")
        parts.append(f"{mt}({sel})" + (f" EV={ev:.2%}" if ev is not None else ""))
    return " | ".join(parts[:3])
