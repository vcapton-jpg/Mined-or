"""
Métriques backtest : calibration (logloss, Brier, ECE) et betting (ROI, yield, drawdown, hit rate).
"""
from typing import Optional

import numpy as np


def log_loss(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-15) -> float:
    y_pred = np.clip(y_pred, eps, 1 - eps)
    return -np.mean(y_true * np.log(y_pred) + (1 - y_true) * np.log(1 - y_pred))


def brier_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return np.mean((y_pred - y_true) ** 2)


def ece(y_true: np.ndarray, y_pred: np.ndarray, n_bins: int = 10) -> float:
    """Expected Calibration Error."""
    bins = np.linspace(0, 1, n_bins + 1)
    ece_val = 0.0
    for i in range(n_bins):
        mask = (y_pred >= bins[i]) & (y_pred < bins[i + 1])
        if mask.sum() == 0:
            continue
        acc = y_true[mask].mean()
        conf = y_pred[mask].mean()
        ece_val += mask.sum() * abs(acc - conf)
    return ece_val / len(y_true) if len(y_true) else 0.0


def compute_calibration_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> dict[str, float]:
    return {
        "logloss": log_loss(y_true, y_pred),
        "brier": brier_score(y_true, y_pred),
        "ece": ece(y_true, y_pred),
    }


def compute_betting_metrics(
    stakes: np.ndarray,
    returns: np.ndarray,
    probs: Optional[np.ndarray] = None,
) -> dict[str, float]:
    """
    stakes : mise par bet (ex. 1 unit)
    returns : gain net par bet (profit ou -stake)
    """
    total_stake = stakes.sum()
    total_return = returns.sum()
    roi = (total_return / total_stake * 100) if total_stake > 0 else 0.0
    yield_ = (total_return / len(stakes)) if len(stakes) else 0.0
    hits = (returns > 0).sum()
    hit_rate = hits / len(returns) if len(returns) else 0.0
    wins = returns[returns > 0].sum()
    losses = abs(returns[returns < 0].sum())
    profit_factor = wins / losses if losses > 0 else (wins if wins > 0 else 0.0)
    # Drawdown
    cum = np.cumsum(returns)
    running_max = np.maximum.accumulate(cum)
    drawdown = running_max - cum
    max_drawdown = drawdown.max() if len(drawdown) else 0.0
    return {
        "roi_pct": roi,
        "yield_per_bet": yield_,
        "hit_rate": hit_rate,
        "profit_factor": profit_factor,
        "max_drawdown": max_drawdown,
        "total_bets": len(stakes),
    }
