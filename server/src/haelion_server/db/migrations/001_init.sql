CREATE TABLE accounts (
    id         INTEGER PRIMARY KEY,
    username   TEXT NOT NULL UNIQUE COLLATE NOCASE,
    pass_hash  TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE TABLE characters (
    id         INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    name       TEXT NOT NULL UNIQUE COLLATE NOCASE,
    class      TEXT NOT NULL,
    level      INTEGER NOT NULL DEFAULT 1,
    xp         INTEGER NOT NULL DEFAULT 0,
    region     TEXT NOT NULL DEFAULT 'start',
    pos_x      REAL NOT NULL DEFAULT 0,
    pos_z      REAL NOT NULL DEFAULT 0,
    yaw        REAL NOT NULL DEFAULT 0,
    hp         INTEGER NOT NULL DEFAULT 100,
    last_city  TEXT NOT NULL DEFAULT 'start',
    created_at INTEGER NOT NULL
);

CREATE INDEX idx_characters_account ON characters(account_id);
