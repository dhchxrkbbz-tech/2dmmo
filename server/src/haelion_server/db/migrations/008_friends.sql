CREATE TABLE friends (
    char_id        INTEGER NOT NULL REFERENCES characters(id),
    friend_char_id INTEGER NOT NULL REFERENCES characters(id),
    status         TEXT NOT NULL CHECK (status IN ('pending', 'accepted')),
    PRIMARY KEY (char_id, friend_char_id)
);

CREATE INDEX idx_friends_friend ON friends(friend_char_id);
