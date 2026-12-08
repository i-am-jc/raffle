CREATE TABLE IF NOT EXISTS users (
    email TEXT PRIMARY KEY,
    name TEXT,
    picture TEXT,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    last_login TEXT
);

CREATE TABLE IF NOT EXISTS raffles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    code TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    animation_seconds REAL NOT NULL DEFAULT 5,
    theme TEXT NOT NULL DEFAULT 'classic',
    created_by TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS raffles_open_code ON raffles(code) WHERE status = 'open';

CREATE TABLE IF NOT EXISTS entrants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raffle_id INTEGER NOT NULL REFERENCES raffles(id) ON DELETE CASCADE,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    source TEXT NOT NULL DEFAULT 'self' CHECK (source IN ('self', 'admin')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    won_round INTEGER
);
CREATE INDEX IF NOT EXISTS entrants_raffle ON entrants(raffle_id);

CREATE TABLE IF NOT EXISTS draws (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raffle_id INTEGER NOT NULL REFERENCES raffles(id) ON DELETE CASCADE,
    entrant_id INTEGER NOT NULL REFERENCES entrants(id) ON DELETE CASCADE,
    round INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'shown' CHECK (status IN ('shown', 'confirmed', 'discarded')),
    picked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
