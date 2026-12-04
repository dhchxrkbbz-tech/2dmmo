-- W-007c: the regions haelion_city, greenvale and ember_wastes are one seamless world, 'haelion' (D-35/D-36).
-- Characters move to the mapped spot of the world (city -> player_spawn, greenvale -> greenvale_gate, ember_wastes ->
-- wastes_arrival, positions of shared/world/haelion/features.json); instances and 'sample' stay as they are.
UPDATE characters SET region = 'haelion', pos_x = 748, pos_z = 1327 WHERE region IN ('haelion_city', 'start');
UPDATE characters SET region = 'haelion', pos_x = 700, pos_z = 1134 WHERE region = 'greenvale';
UPDATE characters SET region = 'haelion', pos_x = 1330, pos_z = 484 WHERE region = 'ember_wastes';
UPDATE characters SET last_city = 'haelion';
-- discovered waypoints: only ids that exist in the world stay
UPDATE characters SET waypoints = (
    SELECT COALESCE(json_group_array(value), '[]') FROM json_each(characters.waypoints)
    WHERE value IN ('haelion_plaza', 'east_bank', 'lake_shore', 'greenvale_gate', 'greenvale_crossroads',
                    'greenvale_ruins', 'wastes_arrival'));
