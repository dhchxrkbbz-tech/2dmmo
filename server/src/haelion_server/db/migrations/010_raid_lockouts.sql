CREATE TABLE raid_lockouts (
    char_id INTEGER NOT NULL REFERENCES characters(id),
    raid    TEXT NOT NULL,
    until   INTEGER NOT NULL,
    PRIMARY KEY (char_id, raid)
);
