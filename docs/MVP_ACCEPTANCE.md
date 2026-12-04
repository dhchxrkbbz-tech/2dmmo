# Haelion MVP-átvételi checklist (S-041)

Forrás: `docs/GAME_PLAN.md` 3. pont (MVP tartalom) és az M0–M4 mérföldkövek rendszerei. Szerver-verzió: 0.1.0-rc1 (`server/pyproject.toml`: `0.1.0rc1`).

Jelmagyarázat. Felelős: **A** = szerver (A session), **B** = kliens (B session), **közös** = ablakos játék, amihez mindkét oldal kell. Státusz: `[ ]` nyitva, `[x]` teljesítve. Az **A** és az automatával lefedett sorok `[x]`-szel indulnak, ha az automata zöld; a **B** és **közös** sorok az ablakos végigjátszás után zárhatók. "Ablakos játék" = a valódi Godot-kliens, legalább 2 klienspéldánnyal egy szerveren (`docker compose up` vagy `python -m haelion_server`, `HAELION_DEV_CHEATS=1` csak a gyorsításhoz).

Az automata: `server/tests/test_acceptance.py` (`pytest server/tests/test_acceptance.py -q`, jelölés: `acceptance`, kb. 45 s, az alapértelmezett futásban benne van). Valódi WebSocket-kliensekkel járja végig az MVP-kört; minden váratlan hibakeret a tesztet buktatja. A sorok "Automata" oszlopa a lefedő tesztet nevezi meg; ahol az acceptance-teszt nem fedi le, a kapcsolódó meglévő tesztfájl áll.

## Infrastruktúra és fiók

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-01 | [x] | Kézfogás és protokollverzió | bot | `hello` → `hello_ok {proto:1, tick_rate:20}`; rossz `proto` → `PROTO_MISMATCH` | A | automata: test_acceptance::test_account_and_three_characters |
| ACC-02 | [x] | Regisztráció, belépés, hibák | bot | `register`/`login` siker; foglalt név `NAME_TAKEN`, rossz jelszó `BAD_CREDENTIALS`, hitelesítés nélkül `NOT_AUTHENTICATED` | A | automata: test_acceptance::test_account_and_three_characters; test_auth.py |
| ACC-03 | [x] | Három karakter, osztályonként egy | bot | `char_create` warrior/ranger/cleric, `char_list` mind a hármat adja, kezdőfelszerelés felvéve (a harcosnál kard és pajzs) | A | automata: test_acceptance::test_account_and_three_characters; test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence |
| ACC-04 | [ ] | Bejelentkező és karakterválasztó képernyő | ablakos játék | regisztráció, belépés, karakterlétrehozás (3 osztály), hibaüzenetek érthetők, karakterválasztás után a világba lép | B | |
| ACC-05 | [ ] | Két kliens egy világban | ablakos játék, 2 kliens | mindkét játékos látja a másikat a városban (modell, név, mozgás), kilépéskor eltűnik | közös | |

## Mozgás és harc

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-06 | [ ] | WASD-mozgás, predikció | ablakos játék, 2 kliens | sima mozgás, nincs látható visszahúzás, a másik kliensen is folyamatos | közös | |
| ACC-07 | [ ] | Célzás egérrel, alaptámadás, `ab1`–`ab5`, dodge | ablakos játék | mindhárom osztály támadása és képességei működnek, a cooldown a HUD-on látszik, a dodge i-frame-je védi a telegraphelt támadás ellen | B | |
| ACC-08 | [x] | Szerveroldali sebzés, mob-AI | bot | a játékos valódi inputtal megöl 5 mobot; a szerver számolja a sebzést, az AI üldöz és támad | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_combat.py, test_ai.py |
| ACC-09 | [ ] | Halál és újraéledés | ablakos játék | a halott játékos 5 s múlva a város pontján éled; a halott mob eltűnik, majd újraszületik | közös | |
| ACC-10 | [ ] | Telegraph-ok és találati visszajelzés | ablakos játék | körök, kúpok és vonalak a szerver `telegraph` eseményével egyeznek, sebzésszámok és crit jelzés látszik | B | |

## Progression és itemek

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-11 | [ ] | XP, szintlépés, attribútum-kiosztás, respec | ablakos játék | szintlépéskor teli HP és +2 pont, `alloc_points` és `respec` a kliensen működik, a statok frissülnek | közös | automata: test_progression.py (szerveroldal) |
| ACC-12 | [x] | Loot-dobás és felvétel | bot | mobölés után a loot a játékosnál jelenik meg, `pickup` 3 m-en belül működik | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_loot.py |
| ACC-13 | [x] | Felszerelés felvétele | bot | `equip` után a slot és a statok frissülnek (`inv`, `stats` esemény) | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence |
| ACC-14 | [ ] | Inventory-felület | ablakos játék | táska (30 hely), felszerelés-slotok, tooltip az affixekkel, ritkaság-színek, áthelyezés és eldobás | B | |
| ACC-15 | [x] | Enhance | bot | +0 → +1 sikerül (100%), arany és shard fogy, az item `enhance` értéke nő | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_enhance.py |
| ACC-16 | [x] | Salvage és szettek | automata | a salvage anyagot ad, a szettbónuszok a `stats` eseményben jelennek meg | A | automata: test_sets.py, test_items.py |
| ACC-17 | [x] | Vendor: vásárlás és eladás | bot | `buy` (anyag `qty`-vel, rossz index `INVALID_INPUT`), `sell` aranyat ad | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence |
| ACC-18 | [x] | Gazdaság és tempó | szimuláció | szóló szintezés 1–20 a tervezett sávban, a boss-TTK sávban, a bevétel/nyelő arány kiegyensúlyozott | A | automata: test_pacing.py, test_economy.py, test_groupsim.py |

## Világ és PvE

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-19 | [ ] | Főváros: NPC-k és szolgáltatások | ablakos játék | vendor, kovács (crafting, enhance), trainer, questadók látszanak és megszólíthatók, az NPC-ablak (dialógus, készlet, receptek) működik | közös | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence (szerveroldal); test_npcs.py |
| ACC-20 | [ ] | Greenvale: mobtípusok, elitek, régióváltás a városból | ablakos játék | a kijáraton át a Greenvale-be lép, 3–4 mobtípus és 2 elit látható és harcolható | közös | automata: test_mobs.py, test_world.py |
| ACC-21 | [ ] | Waypoint-felfedezés és teleport | ablakos játék | az első felfedezéskor esemény, a város teleportja a felfedezett pontokra visz, harc közben `IN_COMBAT` | közös | automata: test_travel.py |
| ACC-22 | [x] | Quest: talk és kill célok, jutalom | bot | a `main_road_warning` és a `main_bones_in_the_grass` elfogadható, teljesíthető, leadható; a második előfeltétele ellenőrzött (`QUEST_UNAVAILABLE`) | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_quests.py |
| ACC-23 | [ ] | A teljes főquest-lánc (10 quest) végigjátszva | ablakos játék | minden quest elfogadható és leadható sorrendben, a kripta-quest a dungeon teljesítésére zár, a jutalmak megjönnek | közös | |
| ACC-24 | [ ] | Side és napi questek, quest-napló felület | ablakos játék | a side és a napi quest teljesíthető, a napi másnapig nem ismétlődik, a napló és a követés a kliensen látszik | közös | automata: test_quests.py (szerveroldal) |
| ACC-25 | [x] | Crafting | bot | `steel_sword` anyag nélkül `NOT_ENOUGH_MATERIALS`, `bone_to_dust` anyaggal elkészül, a termék a táskába kerül | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_crafting.py |
| ACC-26 | [x] | Szóló dungeon (Crypt of Whispers): belépés és kilépés | bot | `dungeon_enter` a portálnál saját instance-ot ad (`crypt_of_whispers#N`), `dungeon_leave` a Greenvale-be vezet vissza | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_dungeon.py |
| ACC-27 | [ ] | Kripta-boss legyőzése | ablakos játék | a fázisok (100/60/30%), az addok és a telegraphek működnek, a boss legendary lootot ad, a `cleared` esemény megjön | közös | automata: test_boss.py (szerveroldal) |

## Multiplayer

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-28 | [x] | Chat: say, global, whisper, party | bot | a `say` a közelieknek, a `global` mindenkinek, a `whisper` a címzettnek jön, partyn kívül `NOT_IN_PARTY` | A | automata: test_acceptance::test_social_chat_friends_trade; test_acceptance::test_party_group_dungeon_and_raid; test_chat.py |
| ACC-29 | [ ] | Chat-ablak | ablakos játék, 2 kliens | csatornaváltás, üzenetek színezve, rendszerüzenet, hosszkorlát és rate limit hibája érthető | B | |
| ACC-30 | [x] | Barátlista | bot | `friend_add` → a másik `pending_in` → `friend_accept` → mindkét oldalon `accepted` | A | automata: test_acceptance::test_social_chat_friends_trade; test_friends.py |
| ACC-31 | [ ] | Barátlista-felület | ablakos játék, 2 kliens | hozzáadás, elfogadás, online-jelzés, törlés | B | |
| ACC-32 | [x] | Party: meghívás, elfogadás, tele party | bot | 3 tag, a 4. meghívás `PARTY_FULL`, lejárt meghívás `INVITE_EXPIRED` | A | automata: test_acceptance::test_party_group_dungeon_and_raid; test_party.py |
| ACC-33 | [ ] | Party-HUD | ablakos játék, 3 kliens | a tagok HP-sávja és helyzete frissül, meghívó-ablak, kilépés és kirúgás | B | |
| ACC-34 | [x] | Csoportos dungeon (Sunken Bastion): belépés és kilépés | bot, 3 kliens | csak party-tag léphet be, mindhárom ugyanabba az instance-ba kerül, `dungeon_leave` visszavisz | A | automata: test_acceptance::test_party_group_dungeon_and_raid; test_group_dungeon.py |
| ACC-35 | [ ] | Csoportos dungeon végigjátszva (trash, elit, boss, loot) | ablakos játék, 3 kliens | a csoport 20–40 s alatt legyőz egy csapatot, a boss legyőzhető, mindenki saját lootot kap | közös | automata: test_groupsim.py (tempó) |
| ACC-36 | [x] | Raid: raid_convert és belépés 5 fővel | bot, 5 kliens | a vezető raiddá alakítja a partyt, 2 további tag csatlakozik, mind az 5 ugyanabba az `ashen_sanctum` instance-ba lép, kilépés | A | automata: test_acceptance::test_party_group_dungeon_and_raid; test_raid.py |
| ACC-37 | [ ] | Raid encounter végigjátszva (spread, stack, fixate) | ablakos játék, 5 kliens | a `mark` jelzések láthatók és feloldhatók, a boss legyőzhető, heti lockout lép életbe | közös | automata: test_raid.py (szerveroldal) |
| ACC-38 | [x] | Trade: tárgy és arany csere | bot | kérés, elfogadás, ajánlat, zárolás, megerősítés: `completed`, a tárgy és az arany átkerül | A | automata: test_acceptance::test_social_chat_friends_trade; test_trade.py |
| ACC-39 | [ ] | Trade-ablak | ablakos játék, 2 kliens | ajánlat látszik mindkét oldalon, a módosítás oldja a zárolást, megszakítás (távolság, halál) érthető | B | |

## PvP

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-40 | [x] | Aréna 1v1: sor, meccs, vége | bot, 2 kliens | `arena_queue` → `arena_found` → `arena_accept` → countdown → fight → `ended` rating-változással, utána visszatér a kiindulóhelyre | A | automata: test_acceptance::test_arena_1v1_match_to_the_end; test_arena.py |
| ACC-41 | [ ] | Aréna 3v3 | ablakos játék, 6 kliens | két 3 fős party egy meccsbe kerül, a csapatjelzők látszanak, a normalizált statok érvényesek | közös | automata: test_arena.py (szerveroldal) |
| ACC-42 | [ ] | Aréna-felület | ablakos játék, 2 kliens | sorba állás, elfogadó ablak, visszaszámlálás, eredmény és rating | B | |
| ACC-43 | [x] | Ember Wastes: nyílt PvP és jutalom | bot, 2 kliens | a PvP-zónába lépéskor `pvp_zone`, a játékos megöl egy másikat, `pvp_kill` jutalommal, az áldozat a városban éled | A | automata: test_acceptance::test_ember_wastes_pvp_kill; test_arena.py |
| ACC-44 | [ ] | PvP-jelzések a kliensen | ablakos játék, 2 kliens | a zónába lépés figyelmeztet, az ellenséges játékos megkülönböztethető, a biztonságos zónában nincs sebzés | B | |

## Megbízhatóság

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-45 | [x] | Kijelentkezés és visszalépés: az állapot megmarad | bot | szint, quest-napló, felszerelés és enhance-szint a visszalépés után ugyanaz | A | automata: test_acceptance::test_solo_loop_city_greenvale_quest_craft_crypt_persistence; test_persist.py |
| ACC-46 | [x] | Mentés a szerverfolyamat kilövése után | automata | véletlenszerű kilövések után az adatbázis konzisztens, a kész tranzakciók megmaradnak | A | automata: test_crash.py::test_hard_kill_keeps_state_consistent |
| ACC-47 | [ ] | Újracsatlakozás a kliensben | ablakos játék | hálózat megszakadása és szerverújraindítás után a kliens visszajelez, újra beléphet, a karakter az utolsó mentett állapotban van | közös | |
| ACC-48 | [x] | Hibás és túlméretes bemenet | automata | a szerver stabil marad, a hibás keretre hibakód jön, az árvíz bontást kap | A | automata: test_fuzz.py, test_security.py |
| ACC-49 | [x] | Az MVP-körben nincs váratlan hibakeret | bot | a 6 acceptance-teszt egyetlen kliense sem kapott olyan `error` keretet, amit a teszt ne várt volna | A | automata: test_acceptance::* (minden teszt a végén ellenőrzi) |

## Teljesítmény

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-50 | [x] | 50 játékos, legrosszabb eset (egy ponton) | bot | a tick átlaga a 20 ms-os cél alatt, p95 és max a tickkereten belül | A | automata: test_perf_brawl.py; `server/tools/bench_live.py`, `docs/perf/m5.md` |
| ACC-51 | [x] | 50 botos vegyes terhelés valódi szerver ellen | bot | 50 bot `mixed` forgatókönyvvel, 0 hiba, a rate limitek nem aktiválódnak | A | automata: `python -m haelion_server.bot` (kézi parancs, `docs/perf/m5.md`) |
| ACC-52 | [ ] | Kliens-teljesítmény sűrű jelenetben | ablakos játék | 50 játékos és mob egy képernyőn is elfogadható FPS, nincs memóriaszivárgás 30 perc alatt | B | |

## Üzemeltetés

| ID | Státusz | Ellenőrzés | Hogyan | Elvárt eredmény | Felelős | Automata |
|---|---|---|---|---|---|---|
| ACC-53 | [x] | Docker: `docker compose up` | kézi | a szerver felmegy, a healthcheck `healthy`, a kliens csatlakozik a `ws://host:7777` címre; `.env` nélkül dev-módban is indul | A | 2026-12-04: `.env` nélkül build + up, `healthy`, a `hello` (proto 1) → `hello_ok` |
| ACC-54 | [x] | Admin-csatorna: who, kick, ban, mute, announce | bot | a parancsok hatnak, a loopbackre kötött csatorna tokenhez kötött, az admin-műveletek naplózódnak | A | automata: test_admin_ops.py |
| ACC-55 | [x] | Biztonsági mentés és visszaállítás | automata | futó szerver mellett is konzisztens mentés, visszaállítás csak leállított szerveren, sérült fájlt elutasít | A | automata: test_backup_migration.py |
| ACC-56 | [x] | Séma-migráció régi adatbázisról | automata | a v1 adatbázis betöltődik és migrálódik | A | automata: test_backup_migration.py::test_v1_database_migrates_and_loads |
| ACC-57 | [x] | Éles beállítás: dev-csalások kikapcsolva | automata | `HAELION_DEV_CHEATS` nélkül a `dev_*` üzenetekre `UNKNOWN_TYPE` jön | A | automata: test_dev.py |
| ACC-58 | [x] | Strukturált napló | automata | soronként egy JSON, jelszó és token nem kerül a naplóba | A | automata: test_admin_ops.py::test_structured_json_logs_carry_context_and_no_secrets |

## Ismert korlátok

Szándékosan az MVP-n kívül (nem hiba, ha hiányzik):

- Aukciósház és játékosok közötti piac (csak a közvetlen trade van).
- Mountok és gyors utazás járművel (a teleport waypointról vagy városból megy).
- PostgreSQL: a tárolás SQLite (WAL); az áttérés a repository-rétegen át később lehetséges.
- A 20. szint feletti tartalom (régiók 60-ig, új dungeonok és raidek: M6+); a szintplafon a motorban 60.
- A specializációs fák és a lore (a `GAME_PLAN.md` 6. pontja szerint nyitott).
- Több szerverfolyamat vagy régiók szétbontása; egy szerveren 20–50 egyidejű játékos a cél, a tartalék kb. 60 játékos egy ponton (`docs/perf/m5.md`).
- A `hello_ok` nem hordoz szerververziót: a protokoll nem engedi az extra mezőt, a verzió csak a csomagmetaadatban és a Docker-címkében van.

## Kiadás 0.1.0

| Lépés | Felelős | Státusz |
|---|---|---|
| Az összes `[ ]` sor zárása vagy a hibák szétosztása A és B között (`PROJECT_STATE.md` Requests) | közös | [ ] |
| Teljes szerver-teszt zölden: `server/.venv/Scripts/python -m pytest server/tests -q` | A | [ ] |
| Szerververzió emelése: `server/pyproject.toml` `0.1.0rc1` → `0.1.0` | A | [ ] |
| Kiadási jegyzet (changelog): új tartalom, ismert korlátok, protokoll v1 változatlan | közös | [ ] |
| Docker image építése és címkézése: `docker build -t haelion-server:0.1.0 -t haelion-server:latest server` (a `docker-compose.yml` `image` mezője egyezik) | A | [ ] |
| Git-címke: `v0.1.0` a lezárt `main` commiton | A | [ ] |
| Kliensverzió emelése 0.1.0-ra (Godot projektbeállítás / export-előbeállítás) | B | [ ] |
| Kliens-build: Windows-export a Godotban a 0.1.0 címkéről | B | [ ] |
| Kliens-zip: `haelion-client-0.1.0.zip` (exe, pck, indító `.bat`, rövid útmutató a szervercímről) | B | [ ] |
| Füstteszt tiszta gépen: a zipből indított kliens csatlakozik a Docker-szerverhez, a regisztrációtól a kriptáig végigjátszható | közös | [ ] |
