CREATE TABLE quests (
    char_id      INTEGER NOT NULL REFERENCES characters(id),
    quest        TEXT NOT NULL,
    status       TEXT NOT NULL,
    progress     TEXT NOT NULL DEFAULT '[]',
    completed_at INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (char_id, quest)
);
