ALTER TABLE characters ADD COLUMN waypoints TEXT NOT NULL DEFAULT '[]';
UPDATE characters SET region = 'greenvale' WHERE region = 'start';
UPDATE characters SET last_city = 'haelion_city' WHERE last_city = 'start';
