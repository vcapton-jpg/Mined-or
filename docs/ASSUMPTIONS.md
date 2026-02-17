# Hypothèses du MVP

## Données

- **Odds** : on suppose que l’utilisateur dispose d’une clé The Odds API (ou peut brancher un autre provider dans `src/data/odds_providers.py`). En backtest, on utilise des odds historiques si dispo, sinon des odds simulées à partir du modèle (fair odds).
- **Historique** : les CSV Jeff Sackmann (ATP, optionnellement WTA) sont téléchargés une fois et chargés en base / Parquet. Format des fichiers supposé : colonnes type `winner_id`, `loser_id`, `score`, `surface`, `date`, etc.
- **Fixtures** : les matchs à venir sont récupérés via The Odds API (sport keys tennis) ou chargés depuis un fichier fourni.

## Modélisation

- **Set-level** : un seul modèle (ex. régression logistique ou petit MLP) prédit P(joueur A gagne le set) à partir des features. Hypothèse : même distribution set à set pour simplifier le MVP (on peut ensuite différencier set 1 vs set 2+).
- **Set 1 vs reste** : pour le MVP, on peut utiliser le même modèle avec des features “is_first_set” ou entraîner deux modèles (p_set1, p_set_after). Les deux approches sont prévues dans le code.
- **Indépendance des sets** : on suppose l’indépendance des sets pour dériver P(match), P(score exact). On ignore volontairement le momentum (à affiner en v2).

## Marchés

- **Moneyline, score exact, “au moins 1 set”, “gagne set 1 puis perd match”** : tous dérivés de P(set) et format (Bo3/Bo5).
- **Over/Under jeux, handicaps** : si on n’a pas de données jeux par set, on approxime via une loi (ex. binomiale négative) paramétrée par P(set) et nombre moyen de jeux (estimé par surface). Sinon, modèle dédié si données dispo.
- **Tie-break** : inclus si une feature “tiebreak_freq” ou un modèle binaire est alimenté ; sinon désactivé dans les tickets.

## Risque et sizing

- **λ (risk penalty)** : paramètre configurable (ex. 0.5). Risk = combinaison variance, corrélation, drawdown simulé.
- **Kelly** : fraction capée à 0.1 (10 % Kelly) par défaut pour le backtest.
- **Devig** : méthode proportionnelle (Shin ou power) documentée dans le code ; Shin par défaut si pas de préférence.

## Backtest

- **Split temporel** : train jusqu’à T, test après T (pas de shuffle aléatoire).
- **Pas de leakage** : les odds utilisées sont celles connues au moment de la décision (snapshot à T ou avant), jamais les cotes post-match.

## Devigging

- **Méthode Shin** : implémentée dans `src/decision/ev_risk.py` (`devig_shin`). On résout la contrainte que la somme des probabilités implicites dévigées vaut 1 en introduisant un paramètre z (biais des parieurs). Référence : Shin (1992), « Prices of state contingent claims with insider traders ».
