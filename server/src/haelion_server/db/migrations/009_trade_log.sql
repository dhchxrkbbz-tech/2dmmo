CREATE TABLE trade_log (
    id      INTEGER PRIMARY KEY,
    ts      INTEGER NOT NULL,
    char_a  INTEGER NOT NULL REFERENCES characters(id),
    char_b  INTEGER NOT NULL REFERENCES characters(id),
    items_a TEXT NOT NULL,
    items_b TEXT NOT NULL,
    gold_a  INTEGER NOT NULL,
    gold_b  INTEGER NOT NULL
);

CREATE INDEX idx_trade_log_a ON trade_log(char_a);
CREATE INDEX idx_trade_log_b ON trade_log(char_b);
