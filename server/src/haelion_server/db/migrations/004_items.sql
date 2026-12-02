ALTER TABLE characters ADD COLUMN gold INTEGER NOT NULL DEFAULT 0;

CREATE TABLE items (
    uid        INTEGER PRIMARY KEY,
    char_id    INTEGER NOT NULL REFERENCES characters(id),
    base       TEXT NOT NULL,
    rarity     TEXT NOT NULL,
    ilvl       INTEGER NOT NULL,
    affixes    TEXT NOT NULL DEFAULT '[]',
    enhance    INTEGER NOT NULL DEFAULT 0,
    bound      INTEGER NOT NULL DEFAULT 0,
    bag_idx    INTEGER,
    equip_slot TEXT
);

CREATE UNIQUE INDEX idx_items_bag ON items(char_id, bag_idx);
CREATE UNIQUE INDEX idx_items_equip ON items(char_id, equip_slot);
