"""
Dérivation des probabilités de résultat match et score exact à partir de P(set).
Formats Bo3 et Bo5.
"""
from typing import Optional

import numpy as np


def _binom(n: int, k: int) -> float:
    from math import factorial
    if k < 0 or k > n:
        return 0.0
    return factorial(n) / (factorial(k) * factorial(n - k))


def prob_match_given_pset(p_set: float, best_of: int = 3) -> float:
    """
    P(joueur A gagne le match) avec indépendance des sets.
    Bo3 : 2 sets gagnés ; Bo5 : 3 sets gagnés.
    """
    n_sets_to_win = 2 if best_of == 3 else 3
    # P(victoire) = sum sur k de C(n_sets_to_win-1+k, k) * p^(n_sets_to_win) * (1-p)^k pour k = 0 .. n_sets_to_win-1
    # Équivalent : P(A gagne 2 avant B en Bo3) = p^2 + 2*p^2*(1-p) pour Bo3
    if best_of == 3:
        return p_set ** 2 + 2 * (p_set ** 2) * (1 - p_set)
    # Bo5: 3-0, 3-1, 3-2
    return (
        p_set ** 3
        + 3 * (p_set ** 3) * (1 - p_set)
        + 6 * (p_set ** 3) * (1 - p_set) ** 2
    )


def prob_exact_score_bo3(p_set: float, sets_a: int, sets_b: int) -> float:
    """P(score exact sets_a - sets_b) en Bo3. Ex: (2,0), (2,1), (0,2), (1,2)."""
    if sets_a == 2 and sets_b == 0:
        return p_set ** 2
    if sets_a == 2 and sets_b == 1:
        return 2 * (p_set ** 2) * (1 - p_set)
    if sets_a == 0 and sets_b == 2:
        return (1 - p_set) ** 2
    if sets_a == 1 and sets_b == 2:
        return 2 * p_set * (1 - p_set) ** 2
    return 0.0


def prob_exact_score_bo5(p_set: float, sets_a: int, sets_b: int) -> float:
    """P(score exact en Bo5)."""
    if sets_a == 3 and sets_b == 0:
        return p_set ** 3
    if sets_a == 3 and sets_b == 1:
        return 3 * (p_set ** 3) * (1 - p_set)
    if sets_a == 3 and sets_b == 2:
        return 6 * (p_set ** 3) * (1 - p_set) ** 2
    if sets_a == 0 and sets_b == 3:
        return (1 - p_set) ** 3
    if sets_a == 1 and sets_b == 3:
        return 3 * p_set * (1 - p_set) ** 3
    if sets_a == 2 and sets_b == 3:
        return 6 * (p_set ** 2) * (1 - p_set) ** 3
    return 0.0


def prob_at_least_one_set(p_set: float, best_of: int = 3) -> float:
    """P(joueur A gagne au moins 1 set)."""
    if best_of == 3:
        # 1 - P(0-2) = 1 - (1-p)^2
        return 1.0 - (1 - p_set) ** 2
    return 1.0 - (1 - p_set) ** 3


def prob_match_goes_3_sets_bo3(p_set: float) -> float:
    """P(match en 3 sets) en Bo3 = 2-1 ou 1-2."""
    return 2 * (p_set ** 2) * (1 - p_set) + 2 * p_set * (1 - p_set) ** 2


def prob_match_goes_4_or_5_sets_bo5(p_set: float) -> float:
    """P(match en 4 ou 5 sets) en Bo5."""
    p4 = 3 * (p_set ** 3) * (1 - p_set) + 3 * p_set * (1 - p_set) ** 3
    p5 = 6 * (p_set ** 3) * (1 - p_set) ** 2 + 6 * (p_set ** 2) * (1 - p_set) ** 3
    return p4 + p5


def prob_player_wins_set1_loses_match(
    p_set1: float,
    p_set_after: float,
    best_of: int = 3,
) -> float:
    """P(joueur A gagne le set 1 puis perd le match)."""
    if best_of == 3:
        # A gagne set1, B gagne set2 et set3
        return p_set1 * (1 - p_set_after) ** 2
    # Bo5: A gagne set1, B gagne 3 parmi sets 2,3,4,5
    # P(B gagne 3 sets après set1) = (1-p_after)^3 + 3*(1-p_after)^3*p_after + 6*(1-p_after)^3*p_after^2
    p_b_wins = (1 - p_set_after) ** 3 + 3 * (1 - p_set_after) ** 3 * p_set_after + 6 * (1 - p_set_after) ** 3 * (p_set_after ** 2)
    return p_set1 * p_b_wins


def prob_player_loses_set1_wins_match(
    p_set1: float,
    p_set_after: float,
    best_of: int = 3,
) -> float:
    """P(joueur A perd le set 1 puis gagne le match)."""
    if best_of == 3:
        return (1 - p_set1) * (p_set_after ** 2)
    p_a_wins = p_set_after ** 3 + 3 * (p_set_after ** 3) * (1 - p_set_after) + 6 * (p_set_after ** 3) * (1 - p_set_after) ** 2
    return (1 - p_set1) * p_a_wins


def derive_match_and_score_probs(
    p_set: float,
    best_of: int = 3,
) -> dict[str, float]:
    """
    Retourne un dictionnaire des probas dérivées : match_win, exact scores, at_least_one_set, match_goes_3_sets.
    Côté joueur A (celui pour qui p_set est la proba de gagner un set).
    """
    out = {
        "match_win": prob_match_given_pset(p_set, best_of),
        "at_least_one_set": prob_at_least_one_set(p_set, best_of),
    }
    if best_of == 3:
        out["match_goes_3_sets"] = prob_match_goes_3_sets_bo3(p_set)
        out["exact_2_0"] = prob_exact_score_bo3(p_set, 2, 0)
        out["exact_2_1"] = prob_exact_score_bo3(p_set, 2, 1)
        out["exact_0_2"] = prob_exact_score_bo3(p_set, 0, 2)
        out["exact_1_2"] = prob_exact_score_bo3(p_set, 1, 2)
    else:
        out["match_goes_4_or_5_sets"] = prob_match_goes_4_or_5_sets_bo5(p_set)
        for sa, sb in [(3, 0), (3, 1), (3, 2), (0, 3), (1, 3), (2, 3)]:
            out[f"exact_{sa}_{sb}"] = prob_exact_score_bo5(p_set, sa, sb)
    return out


def derive_set1_scenarios(
    p_set1: float,
    p_set_after: float,
    best_of: int = 3,
) -> dict[str, float]:
    """Probas des scénarios set1 vs reste : wins_set1_loses_match, loses_set1_wins_match."""
    return {
        "player_wins_set1_loses_match": prob_player_wins_set1_loses_match(p_set1, p_set_after, best_of),
        "player_loses_set1_wins_match": prob_player_loses_set1_wins_match(p_set1, p_set_after, best_of),
    }
