CREATE TABLE bans (
    account_id INTEGER PRIMARY KEY REFERENCES accounts(id),
    until INTEGER,
    reason TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL
);
