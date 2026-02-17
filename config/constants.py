# Constantes métier pour tickets et marchés

# Cibles de cote par tier
TICKET_TIERS = {
    "safe": {"target_odds": 2.0, "tolerance": 0.3, "max_legs": 2},
    "fun": {"target_odds": 5.0, "tolerance": 1.0, "max_legs": 4},
    "superfun": {"target_odds": 9.0, "tolerance": 2.0, "min_odds": 8.0, "max_legs": 6},
}

# Types de marchés supportés (alignés avec odds_snapshots.market_type)
MARKET_TYPES = [
    "h2h",                    # moneyline
    "player_wins_at_least_one_set",
    "match_goes_to_3_sets",   # Bo3
    "match_goes_to_4_or_5_sets",
    "exact_score_2_0",
    "exact_score_2_1",
    "exact_score_0_2",
    "exact_score_1_2",
    "exact_score_3_0",
    "exact_score_3_1",
    "exact_score_3_2",
    "exact_score_0_3",
    "exact_score_1_3",
    "exact_score_2_3",
    "player_wins_set1_loses_match",
    "player_loses_set1_wins_match",
    "over_under_games",
    "handicap_games",
    "tiebreak_in_match",
    "tiebreak_in_set",
]

# Surfaces
SURFACES = ("hard", "clay", "grass", "carpet")

# Périodes de forme (jours)
FORM_WINDOWS = (7, 14, 30)
