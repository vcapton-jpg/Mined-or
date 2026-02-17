-- Schéma SQL pour le système de prédiction tennis multi-marchés
-- Compatible SQLite / PostgreSQL (types génériques)

-- Joueurs (dénormalisation minimale pour requêtes rapides)
CREATE TABLE IF NOT EXISTS players (
    player_id    TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    atp_id       INTEGER,  -- id Sackmann / ATP
    country      TEXT,
    hand         TEXT,     -- L/R
    birth_date   DATE,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Matchs (historique + fixtures)
CREATE TABLE IF NOT EXISTS matches (
    match_id       TEXT PRIMARY KEY,
    player_a_id    TEXT NOT NULL REFERENCES players(player_id),
    player_b_id    TEXT NOT NULL REFERENCES players(player_id),
    tournament     TEXT,
    surface        TEXT,   -- hard, clay, grass, carpet
    indoor         BOOLEAN,
    best_of        INTEGER NOT NULL DEFAULT 3,  -- 3 ou 5
    match_date     DATE,
    scheduled_at   TIMESTAMP,  -- pour fixtures
    status         TEXT DEFAULT 'scheduled',  -- scheduled, live, completed, cancelled
    winner_id      TEXT REFERENCES players(player_id),
    score          TEXT,   -- ex. "6-4 6-3" ou "6-4 3-6 7-5"
    sets_a         INTEGER,
    sets_b         INTEGER,
    games_a        INTEGER,
    games_b        INTEGER,
    external_id    TEXT,   -- id fournisseur (Odds API, etc.)
    source         TEXT,   -- atp_csv, odds_api, ...
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_matches_date ON matches(match_date);
CREATE INDEX IF NOT EXISTS idx_matches_players ON matches(player_a_id, player_b_id);
CREATE INDEX IF NOT EXISTS idx_matches_status ON matches(status);

-- Snapshots de cotes (multi-sportsbook, multi-marchés)
CREATE TABLE IF NOT EXISTS odds_snapshots (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id       TEXT NOT NULL REFERENCES matches(match_id),
    timestamp      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sportsbook     TEXT NOT NULL,   -- provider name (the_odds_api key or custom)
    market_type    TEXT NOT NULL,   -- h2h, spreads, totals, sets, exact_score, ...
    selection      TEXT NOT NULL,   -- nom de la sélection (player name, Over 22.5, etc.)
    selection_id   TEXT,            -- identifiant stable (player_id ou market_key)
    odds           REAL NOT NULL,
    line           REAL,            -- pour spreads/totals (ex. -2.5, 22.5)
    live_flag      BOOLEAN DEFAULT FALSE,
    raw_json       TEXT,            -- optional: réponse brute pour debug
    UNIQUE(match_id, timestamp, sportsbook, market_type, selection)
);

CREATE INDEX IF NOT EXISTS idx_odds_match ON odds_snapshots(match_id);
CREATE INDEX IF NOT EXISTS idx_odds_ts ON odds_snapshots(timestamp);

-- Référentiel des types de marchés supportés
CREATE TABLE IF NOT EXISTS markets (
    market_key     TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    outcome_type   TEXT,   -- binary, multinomial, continuous
    description    TEXT
);

-- Signaux news / NLP (résumé pour features)
CREATE TABLE IF NOT EXISTS news_signals (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id       TEXT REFERENCES matches(match_id),
    player_id      TEXT REFERENCES players(player_id),
    signal_type    TEXT,   -- injury, fatigue, confidence, withdrawal_rumor
    score          REAL,   -- -1 à 1 ou 0 à 1 selon type
    raw_text       TEXT,
    source_url     TEXT,
    fetched_at     TIMESTAMP NOT NULL,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_news_match ON news_signals(match_id);
CREATE INDEX IF NOT EXISTS idx_news_player ON news_signals(player_id);
CREATE INDEX IF NOT EXISTS idx_news_fetched ON news_signals(fetched_at);

-- Tables dérivées (optionnel : pour cache features / prédictions)
CREATE TABLE IF NOT EXISTS match_features (
    match_id       TEXT PRIMARY KEY REFERENCES matches(match_id),
    computed_at    TIMESTAMP NOT NULL,
    features_json  TEXT NOT NULL   -- JSON des features pour joueur A vs B
);

CREATE TABLE IF NOT EXISTS predictions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id       TEXT NOT NULL REFERENCES matches(match_id),
    model_version  TEXT NOT NULL,
    computed_at    TIMESTAMP NOT NULL,
    market_type    TEXT NOT NULL,
    selection      TEXT NOT NULL,
    proba          REAL NOT NULL,
    fair_odds      REAL NOT NULL,
    ev             REAL,
    risk_score     REAL
);

CREATE INDEX IF NOT EXISTS idx_predictions_match ON predictions(match_id);
