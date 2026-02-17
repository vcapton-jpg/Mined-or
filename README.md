# Mined'or — Système de prédiction tennis multi-marchés

Système de prédiction de paris tennis orienté **rendement/risque**, avec tickets classés SAFE / FUN / SUPER FUN, basé sur **données autorisées** (pas de scraping bookmakers).

## Contraintes légales / CGU

- **Pas de scraping** Betclic, Winamax ou tout site dont les CGU l’interdisent.
- **Sources utilisées** :
  - **Odds** : The Odds API (API officielle, clé requise) — [the-odds-api.com](https://the-odds-api.com)
  - **Historique matchs** : jeux de données publics (ex. Jeff Sackmann ATP/WTA sur GitHub, usage conforme à la licence)
  - **Fixtures à venir** : The Odds API (événements à venir) ou tout fournisseur autorisé
  - **News/signaux** : agrégation RSS / APIs publiques en respectant `robots.txt`
- En cas de doute sur une source, une alternative est documentée dans `docs/SOURCES.md`.

## Architecture du repo

```
Mined'or/
├── config/                 # Configuration (env, constantes)
├── data/                   # Données brutes / cache (gitignore)
├── docs/                   # Documentation (sources, schéma, hypothèses)
├── src/
│   ├── data/               # Pipeline données (ingestion, tables)
│   ├── features/           # Feature engineering tennis
│   ├── models/             # Modèles set-level, dérivation scores
│   ├── decision/           # EV, risk, Kelly, génération tickets
│   ├── backtest/           # Backtest temporel, métriques
│   ├── api/                # FastAPI
│   └── dashboard/          # Streamlit
├── tests/
├── scripts/                # Scripts one-shot (download data, train, backtest)
├── requirements.txt
└── README.md
```

## Objectif produit

- **Tickets** en 3 niveaux de cote cible :
  - **SAFE** : cote ~2.0 (±0.3)
  - **FUN** : cote ~5.0 (±1.0)
  - **SUPER FUN** : cote > 8–9
- Picks choisis selon le **meilleur ratio rendement/risque**, pas uniquement “qui va gagner”.
- **Multi-marchés** : moneyline, “au moins 1 set”, score exact (2-0, 2-1…), “gagne set 1 puis perd le match”, O/U jeux, handicaps, tie-break si dispo.

## Approche de modélisation

1. **Modèle set-level** : P(gagner un set) conditionnelle aux features (serve/return, surface, fatigue, matchup…).
2. **Dérivation** : à partir de P(set) et format Bo3/Bo5 → P(victoire), P(score exact), P(au moins 1 set).
3. **1er set vs reste** : modèle(s) séparés ou séquentiel pour P(set1), P(set après set1) → scénarios “gagne set 1, perd match”, etc.

## Quick start

Depuis la racine du projet (`Mined'or`) :

```bash
python -m venv .venv && source .venv/bin/activate  # ou Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp config/.env.example config/.env   # renseigner THE_ODDS_API_KEY si utilisé
# Données (au moins un des deux pour avoir des matchs)
python scripts/download_atp_data.py  # optional: CSV Sackmann
python scripts/ingest_atp_csv.py    # charge les CSV en base
python scripts/ingest_odds.py       # optional: snapshots The Odds API
# Modèle et backtest
python scripts/train_models.py
python scripts/run_backtest.py --train_end 2023-06-01 --test_start 2023-06-02 --test_end 2024-01-01
# API et dashboard (depuis la racine du projet)
uvicorn src.api.main:app --reload
streamlit run src/dashboard/app.py
```

## API (FastAPI)

- `GET /predict_markets?match_id=...` — prédictions par marché pour un match.
- `GET /picks?target=safe|fun|superfun` — picks/tickets pour la cible choisie.

## Livrables

1. **Architecture repo** : ce README + arborescence.
2. **Schéma SQL** : `docs/SCHEMA.sql`.
3. **Code MVP** : ingestion, features, training, backtest, API, dashboard.
4. **Générateur de tickets** multi-marchés incluant scénarios “set1 win then match lose”.

Hypothèses et sources détaillées : `docs/SOURCES.md` et `docs/ASSUMPTIONS.md`.
