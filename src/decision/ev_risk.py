"""
Decision layer : EV, risque, devig (Shin), score risk-adjusted, Kelly.
"""
from typing import Any, Optional

import numpy as np


def devig_shin(odds_list: list[float]) -> list[float]:
    """
    Devigging par méthode Shin (implied probabilités sous contrainte z).
    odds_list : cotes européennes (decimal) pour chaque outcome.
    Retourne les probabilités implicites dévigées (somme <= 1).
    """
    if not odds_list or all(o <= 0 for o in odds_list):
        n = len(odds_list)
        return [1.0 / n] * n if n else []
    implied = np.array([1.0 / o for o in odds_list])
    z = _shin_z(implied)
    return (np.sqrt(z**2 + 4 * (1 - z) * implied / implied.sum()) - z) / (2 * (1 - z))


def _shin_z(implied: np.ndarray, tol: float = 1e-6, max_iter: int = 100) -> float:
    """Résout la contrainte sum(probs) = 1 pour le modèle Shin."""
    n = len(implied)
    if n == 0:
        return 0.0
    s = implied.sum()
    if s <= 1:
        return 0.0
    z_lo, z_hi = 0.0, 1.0
    for _ in range(max_iter):
        z = (z_lo + z_hi) / 2
        denom = 2 * (1 - z)
        probs = (np.sqrt(z**2 + 4 * (1 - z) * implied / s) - z) / denom
        total = probs.sum()
        if abs(total - 1.0) < tol:
            return z
        if total > 1:
            z_lo = z
        else:
            z_hi = z
    return (z_lo + z_hi) / 2


def ev_risk_score(
    proba: float,
    odds: float,
    risk_weight: float = 0.5,
    variance_proxy: Optional[float] = None,
    correlation_penalty: float = 0.0,
) -> dict[str, float]:
    """
    Calcule EV, fair_odds, et score = EV - λ * risk.
    risk : variance proxy (proba * (1-proba)) + correlation_penalty.
    """
    if proba <= 0 or proba >= 1:
        return {"ev": 0.0, "fair_odds": 0.0, "risk": 1.0, "score": -1.0}
    fair_odds = 1.0 / proba
    ev = proba * odds - 1.0
    var_proxy = variance_proxy if variance_proxy is not None else (proba * (1 - proba))
    risk = var_proxy + correlation_penalty
    score = ev - risk_weight * risk
    return {"ev": ev, "fair_odds": fair_odds, "risk": risk, "score": score}


def kelly_fraction(proba: float, odds: float, cap: float = 0.1) -> float:
    """Fraction Kelly : f = (p*odds - 1) / (odds - 1), capée à cap."""
    if odds <= 1:
        return 0.0
    b = odds - 1
    q = 1 - proba
    f = (proba * odds - 1) / b if b > 0 else 0.0
    return max(0.0, min(cap, f))
