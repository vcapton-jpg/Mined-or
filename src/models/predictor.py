"""
Prédicteur complet : features + modèle set-level + dérivation de tous les marchés.
"""
from pathlib import Path
from typing import Any, Optional

from src.features.builder import build_match_features, get_feature_names
from src.models.set_level import SetLevelModel
from src.models.derived import derive_match_and_score_probs, derive_set1_scenarios


class MatchPredictor:
    """Prédit les probabilités pour tous les marchés d'un match."""

    def __init__(self, model: Optional[SetLevelModel] = None, model_path: Optional[str | Path] = None):
        if model is not None:
            self.model = model
        elif model_path:
            self.model = SetLevelModel.load(model_path)
        else:
            self.model = SetLevelModel()

    def predict_markets(
        self,
        player_a_id: str,
        player_b_id: str,
        surface: str = "hard",
        best_of: int = 3,
        match_date: Optional[str] = None,
        odds_a: Optional[float] = None,
        odds_b: Optional[float] = None,
    ) -> dict[str, Any]:
        """
        Retourne un dictionnaire par market_type avec proba, fair_odds, et optionnellement ev si odds fournies.
        Côté joueur A (player_a_id).
        """
        features = build_match_features(
            player_a_id, player_b_id,
            surface=surface, best_of=best_of, match_date=match_date,
            odds_a=odds_a, odds_b=odds_b,
        )
        p_set1 = self.model.predict_proba_set1(features)
        p_set_after = self.model.predict_proba_set_after(features)
        p_set = (p_set1 + p_set_after) / 2.0  # MVP: une seule p_set pour dérivations simples

        derived = derive_match_and_score_probs(p_set, best_of)
        set1_scenarios = derive_set1_scenarios(p_set1, p_set_after, best_of)

        out = {}
        # Moneyline
        out["h2h"] = {
            "selection": player_a_id,
            "proba": derived["match_win"],
            "fair_odds": 1.0 / derived["match_win"] if derived["match_win"] > 0 else 999.0,
        }
        out["h2h_b"] = {
            "selection": player_b_id,
            "proba": 1.0 - derived["match_win"],
            "fair_odds": 1.0 / (1.0 - derived["match_win"]) if derived["match_win"] < 1 else 999.0,
        }
        # Au moins 1 set
        out["player_wins_at_least_one_set"] = {
            "selection": player_a_id,
            "proba": derived["at_least_one_set"],
            "fair_odds": 1.0 / derived["at_least_one_set"] if derived["at_least_one_set"] > 0 else 999.0,
        }
        if best_of == 3:
            out["match_goes_to_3_sets"] = {
                "selection": "yes",
                "proba": derived["match_goes_3_sets"],
                "fair_odds": 1.0 / derived["match_goes_3_sets"] if derived["match_goes_3_sets"] > 0 else 999.0,
            }
        else:
            out["match_goes_to_4_or_5_sets"] = {
                "selection": "yes",
                "proba": derived["match_goes_4_or_5_sets"],
                "fair_odds": 1.0 / derived["match_goes_4_or_5_sets"] if derived["match_goes_4_or_5_sets"] > 0 else 999.0,
            }
        # Scores exacts
        for k, v in derived.items():
            if k.startswith("exact_"):
                out[k] = {"selection": k, "proba": v, "fair_odds": 1.0 / v if v > 0 else 999.0}
        # Set1 puis perd / perd set1 puis gagne
        for k, v in set1_scenarios.items():
            out[k] = {"selection": player_a_id, "proba": v, "fair_odds": 1.0 / v if v > 0 else 999.0}

        # EV si odds fournies (on suppose odds_a = cote joueur A pour moneyline)
        if odds_a is not None and odds_b is not None:
            for key in list(out.keys()):
                sel = out[key]["selection"]
                p = out[key]["proba"]
                odds = odds_a if sel == player_a_id else (odds_b if sel == player_b_id else None)
                if odds and odds > 0:
                    out[key]["ev"] = p * odds - 1.0
                else:
                    out[key]["ev"] = None

        return {
            "match": {"player_a_id": player_a_id, "player_b_id": player_b_id, "surface": surface, "best_of": best_of},
            "features": features,
            "p_set": p_set,
            "p_set1": p_set1,
            "p_set_after": p_set_after,
            "markets": out,
        }
