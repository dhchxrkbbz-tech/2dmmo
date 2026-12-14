-- S-062a: floor height of a character standing on a deck (NULL: on the ground)
ALTER TABLE characters ADD COLUMN pos_fy REAL;
