# PROJECT_STATE

Mindkét session csak a saját szakaszát írja. A backlog sorrendje egyben a prioritás. Állapotjelölők: `[ ]` nyitott, `[~]` folyamatban, `[x]` kész.

## Blokkolók
- –

## A — szerver (main ág)
**Folyamatban:** –

**Backlog (M4 – multiplayer tartalom):**
- [x] S-026 Chat: `say` (közelség), `party`, `global` és `whisper` csatorna. Rate limit, hossz-korlát, alap szűrés (vezérlőkarakterek). Rendszerüzenetek. K→S `chat {ch:"say"|"party"|"global"|"whisper", text, to?}` (text 1–200 karakter trim és vezérlőkarakter-szűrés után, 5 üzenet / 5 s), S→K `chat {ch, from, from_id, text, to?}` (whisper: a küldő visszhangot kap `to`-val), rendszerüzenet `chat {ch:"system", text}`. Hibák: `NOT_IN_WORLD`, `INVALID_INPUT`, `RATE_LIMITED`, `PLAYER_OFFLINE`, `NOT_IN_PARTY`. Konstansok: `balance.json` `chat`. Protokoll-doksi frissítendő.
- [x] S-027 Party (3 fő): meghívás, elfogadás, kilépés, kirúgás, vezetőváltás. A tagok HP-ja és pozíciója a party-ban. XP-megosztás közelségre, quest-kill kredit a közeli tagoknak, személyes loot marad (D-19). Offline tag kezelése. K→S `party_invite {name}`, `party_accept {party}`, `party_decline {party}`, `party_leave {}`, `party_kick {char_id}`, `party_promote {char_id}`. S→K `party_invite {party, from}` (meghívott), `party {id, leader, members:[{char_id,name,class,level,online,hp,hp_max,region,pos?}]}` teljes állapot minden változáskor (`pos` csak azonos régió/instance esetén), `party {id:null}` ha a címzett kikerült/a party megszűnt, `party_update {id, members:[{char_id,hp,hp_max,region,pos?}]}` 2 Hz-en (csak online tagok), rendszerüzenetek `chat {ch:"system"}`. Hibák: `PLAYER_OFFLINE`, `ALREADY_IN_PARTY`, `PARTY_FULL`, `NOT_LEADER`, `NOT_IN_PARTY`, `INVITE_EXPIRED`, `INVALID_INPUT`. A party memóriában él (nem perzisztens); meghíváskor jön létre (1 fős, meghívás nélkül megszűnik), 2 fő alatt feloszlik; a lecsatlakozott tag 5 percig offline-ként marad, utána kikerül; a vezető kilépésekor az első online tag lesz a vezető. Megosztott kredit (csak szabadtéren, instance-ben marad a szólószabály): a threat-map játékosok party-tagjai, akik életben vannak, azonos világban és a kredites tagtól ≤ 50 m-re vannak, szintén kapnak XP-t (mob XP × (1 + 0,1·(n−1)) / n), quest-kill kreditet és saját loot-gurítást. Party-tagok nem sebezhetik egymást. Konstansok: `balance.json` `party`. Protokoll-doksi frissítendő.
- [ ] S-028 Barátlista: hozzáadás, elfogadás, törlés, online-státusz, perzisztencia.
- [ ] S-029 Trade (D-15): közvetlen trade ablak két játékos között (ajánlat, zárolás, megerősítés), atomikus csere, a kötött itemek tiltása, távolság-ellenőrzés, naplózás.
- [ ] S-030 Csoportos dungeon: az instance-rendszer party-ra bővítése (egy instance a partynak, belépés csak tagoknak), új dungeon 15–20. szintre bossszal, a boss skálázása a létszámmal.
- [ ] S-031 Raid (5–10 fő): raid-csoport (a party bővítése), raid-instance, egy raid encounter többfázisú bossszal és csapatmechanikákkal (szétválás, összeállás, célpont-kijelölés), heti lockout.
- [ ] S-032 PvP aréna (D-22): 1v1 és 3v3 sorba állás, matchmaking rating alapján, aréna-instance, normalizált statok, kör-szabályok (visszaszámlálás, időkorlát, győzelem), Elo-szerű rating, perzisztencia.
- [ ] S-033 Nyílt PvP zóna (D-22): flagelt zóna a Greenvale-ben vagy külön régióban, saját felszereléssel, PvP-sebzés a játékosok között, safe zone szabályok, halál ugyanúgy D-18 szerint.
- [ ] S-034 M4 terhelés és integráció: bot-forgatókönyvek partyval, dungeonnal és arénával; 50 egyidejű játékos teszt; hibajavítás.

**Backlog (M3 – világ és PvE):**
- [x] S-017 Több régió: régiónként külön szimuláció, régióváltás kijárati zónán át (`region_change`). Új régiók: főváros (`haelion_city`, safe zone, ahol nincs harc) és `greenvale` (1–20. szint, a mostani `start` régió helyett).
- [x] S-018 Teleportpontok (D-21): felfedezés közelségre, `teleport` üzenet a felfedezett pontok között (városból és pontról), perzisztencia.
- [x] S-019 NPC-k: adatvezérelt NPC-k (`npcs.json`) szerepekkel (vendor, crafter, enhancer, trainer/respec, quest giver), interakció közelségre. A városzóna-szabályt (sell, enhance, respec) NPC-közelség váltja fel. Vásárlás vendortól.
- [x] S-020 Questrendszer: `quests.json`, céltípusok (kill, collect, talk, explore, dungeon clear), fő-, mellék- és ismételhető (napi reset) questek, előfeltételek, jutalmak (XP, arany, item), perzisztencia, üzenetek.
- [x] S-021 Crafting (D-23): `recipes.json` (10 recept), `craft {recipe, qty?}` a crafter NPC-nél (atomikus; hibák: `NOT_ENOUGH_MATERIALS`, `NOT_ENOUGH_GOLD`, `BAG_FULL`, `LEVEL_TOO_LOW`, `NOT_NEAR_NPC`, `INVALID_INPUT`), `ev {"k":"craft","recipe","uids":[...]}` + `inv`/`gold`; a crafter `npc_dialog` kap `recipes:[id]`-t; új anyagok: `bone_dust`, `wolf_pelt`, `bandit_cloth` (mobdrop, `loot.json` `materials` lista). Protokoll-doksi (`docs/PROTOCOL.md`) frissítendő.
- [x] S-022 Mobtartalom: `skeleton_warrior`(3), `bandit_cutthroat`(6), `forest_wolf`(8, falka-aggro), `cultist_acolyte`(10, távolsági), elit `grave_knight`(14), `bandit_chieftain`(18); `mobs.json` `model`/`rig`/`rank`/`abilities`/`elite{hp_mult,dmg_mult,xp_mult,loot_mult}`; mob-képességek az `abilities.json`-ban (`owner:"mob"`, `circle|cone|line` `telegraph_s`-sel, vagy `projectile`); új esemény `{"k":"telegraph",...}` (lásd a jelentést); greenvale 45 mob, szint a kaputól távolodva nő. Modell-id-k az ART-010-hez: `mob_bandit_cutthroat`, `mob_forest_wolf` (quadruped), `mob_cultist_acolyte`, `mob_grave_knight` (scale 1.3), `mob_bandit_chieftain` (scale 1.25), `mob_skeleton_warrior`; anyag-modellek: `material_bone_dust`, `material_wolf_pelt`, `material_bandit_cloth`. Protokoll-doksi frissítendő.
- [x] S-023 Instance-rendszer: `dungeons.json` + instance-sablon régió (`regions/crypt_of_whispers.json`, `instance: true`); belépés `dungeon_enter {id}` a portálzónában (greenvale `[-34,-44]`, r 4, szint ≥ 8), kilépés `dungeon_leave {}` vagy kijárati zóna; játékosonként saját instance (`crypt_of_whispers#<n>`), 5 perc üresjárat után törlődik (tisztán ürítve és kiléptetve azonnal), a halott a bejáratnál éled újra (D-18), a mobok nem respawnolnak. `region_change`/`world_enter` új mezője `instance` (csak instance-ben), hibák: `LEVEL_TOO_LOW`, `NOT_AT_ENTRANCE`, `IN_COMBAT`, `INVALID_INPUT`; esemény `{"k":"dungeon","id","status":"cleared"}` + `on_dungeon_clear` quest-hook. Új mob `crypt_skeleton` (modell: meglévő `mob_skeleton_warrior`). Új prop-id-k (ART-011): `crypt_wall` (box, méret = collision), `crypt_pillar`, `crypt_sarcophagus`, `crypt_brazier`, `crypt_portal` (greenvale). Protokoll-doksi frissítendő.
- [x] S-024 Boss-mechanika: `bosses.json` (fázisok HP-küszöbbel: képesség-lista, `speed_mult`/`dmg_mult`/`cooldown_mult`, `adds{mob,count,positions}`; `enrage_s`, `enrage_dmg_mult`), a boss egy `rank:"boss"` mob (`mobs.json`) + `boss_spawn` az instance-sablonban; nincs leash, wipe/kilépés/disconnect esetén reset (teljes HP, addok eltűnnek). Első boss `whisper_lich` (modell `boss_whisper_lich`, 3 fázis, a 2. fázisban 2 `crypt_skeleton` add, 180 s után ×3 sebzés), a `crypt_of_whispers` cleare = boss halála. Esemény `{"k":"boss","id":<entitás>,"phase":1..3|0,"enrage_tick"}` (pull, fázisváltás; `phase:0` = reset); EntState első megjelenéskor `boss: true`. Loot (`loot.json` `whisper_lich`): személyes, garantált rare/epic gear + `unique` adatchance 3 kötött legendary base-ből: `ring_whisper_phylactery`, `helmet_whisper_cowl`, `chest_lich_shroud` (új modell-id-k azonos névvel). Új mob-képességek `lich_cone|lich_circle|lich_beam`. Protokoll-doksi frissítendő.
- [x] S-025 M3 tartalom és hangolás: 10 tagú lineáris főquest-lánc (Maren → Tavian → új `warden_corvin` (5,3) és `sister_aldara` (-28,-45) greenvale-i NPC-k; crypt clear_dungeon, 2 grave_knight, végén bandit_chieftain, Maren leadás; min_level 1→16), 7 mellék- és 2 napi quest, 3 új quest-item base (`wolf_fang`, `bandit_signet`, `cult_sigil`, meglévő modell-id-kat használnak), 3 új mob a greenvale északi sávjába (`dire_wolf` 12, `cultist_zealot` 14, `bandit_marauder` 17; meglévő modellek). Új modell-id nincs. Hangolás: `balance.xp.base` 100 → 1000 (a görbe alakja változatlan), mob xp/hp/attack újrahangolva, quest-xp a szinthez skálázva. Offline pacing-szimulátor: `server/tools/pacing.py` (`python server/tools/pacing.py`; feltételezések a modul docstringjében), teszt: `server/tests/test_pacing.py` (cél: 10. szint ~2–3,5 óra, 20. szint ~9–14 óra, TTK normál 3–8 s, elit 20–42 s, boss 2–3 perc az enrage alatt). Eredmény (osztályátlag): 10. szint 2,7 h, 20. szint 10,5 h (előtte 0,2 / 0,4 h). Élő 50 bot / 60 s: tick-költség átlag 5–7,5 ms, max ~10,7 ms (50 ms keretből), 0 hiba. A `docs/` frissítése (D-29 xp.base, új NPC-k) a docs-tulajdonos dolga.

**Backlog (M2):**
- [x] S-010 XP és szintlépés: XP mobölésért, a D-29 görbe, automatikus attribútumnövekedés, szabad pontok, perzisztencia.
- [x] S-011 Attribútumpont-kiosztás, respec csak a városzónában (D-11).
- [x] S-012 Item-adatmodell: 7 slot (D-12), 4 ritkaság (D-13), fix alapstatok és random bónuszstatok, item tierek; `shared/data/items.json`.
- [x] S-013 Inventory és felszerelés (DB, üzenetek), a statok újraszámolása.
- [x] S-014 Loot: droptáblák, személyes drop (D-19), felvétel, pénz.
- [x] S-015 Enhancement +10-ig törés nélkül (D-14), salvage (D-23).
- [x] S-016 Set bónuszok.

**Kész (M0–M1):**
- [x] S-001 Szervervázat összerakni: `server/` csomag, asyncio WS szerver, 20 Hz-es tick loop, config, Dockerfile és `docker-compose.yml`, pytest.
- [x] S-002 SQLite séma és migrációk (accounts, characters), repository réteg.
- [x] S-003 Auth: register és login (argon2id), session token, karakterlista és -létrehozás.
- [x] S-004 `shared/data` v0: classes, abilities (M1-hez), mobs. JSON-séma és betöltő-validátor.
- [x] S-005 Világszimuláció: input feldolgozása, mozgásvalidálás, snapshotok, AOI, enter/leave world.
- [x] S-006 Harc: alaptámadás, képességek, cooldown, dodge i-frame, sebzésformula (D-28), halál és respawn (D-18).
- [x] S-007 Mob AI: idle, aggro, chase, attack, leash, respawn.
- [x] S-008 Karakterállapot mentése (pozíció, HP; periodikusan és kilépéskor).
- [x] S-009 Headless bot-kliens a teszteléshez.

**Kész:** –

## B — kliens + asset (`client` ág)
**Folyamatban:** –

**Backlog (M2)** (a felhasználó jóváhagyásával az A session írta; a protokoll a `docs/PROTOCOL.md` „Progression” és „Itemek és inventory” szakasza):
- [ ] ART-006 Loot és anyagok: földön fekvő zsák/láda modell, arany-kupac, `material_enhance_shard`, `material_arcane_dust`.

**Backlog (M3)** (a felhasználó kérésére az A session írta; az M2 után következik; a protokoll-részletek az S-017–S-024 szerveroldali elkészülte után kerülnek a `docs/PROTOCOL.md`-be, addig a vázlat elég):
- [ ] ART-007 Főváros-készlet (`haelion_city`): moduláris épületek (fal, tető, ajtó, torony), piactér-kellékek (stand, hordó, láda, lámpás), kövezett és földút-csempe, kút, városkapu.
- [ ] ART-008 Greenvale-bővítés: további fák és bokrok, sziklák, kerítés, híd, romok, és 2–3 terepcsempe-variáció (fű, föld, ösvény).
- [ ] ART-009 NPC-k: a humanoid alapra öltözetvariációk (kereskedő, kovács, mágus, őr, questadó), idle és beszélő animáció.
- [ ] ART-010 Új mobok: 4 mobtípus és 2 elit az 1–20. szinthez. Ahol lehet, humanoid rig (bandita, kultista); emellett egy négylábú rig (farkas) és egy nagy lény. A modelleket és az id-ket az S-022 rögzíti.
- [ ] ART-011 Dungeon-készlet és boss: kripta-moduláris falak, padló, oszlopok, ajtók, fáklyák, sarkófág, kincsesláda, a dungeon belépőportálja, egy boss-modell egyedi animációkkal.
- [ ] C-012 Régióváltás és teleport a kliensben: régió betöltése és cseréje (`region_change`), safe-zone jelzés, waypoint-felfedezés jelzése, teleport-térkép UI.
- [ ] C-013 NPC-interakció: NPC-k megjelenítése, interakció közelségre (gomb vagy kattintás), dialógus-ablak, vendor vásárlás és eladás, crafter, enhancer, trainer panel (a C-010 ideiglenes panelje helyett).
- [ ] C-014 Questrendszer UI: quest-elfogadás és -leadás a dialógusból, questnapló, követő HUD (célok és haladás), questjelölők NPC-k felett és a világban.
- [ ] C-015 Crafting UI: receptlista, anyagszükséglet, craftolás.
- [ ] C-016 Telegrafált támadások és boss UI: AoE-előjelzés a talajon, boss HP-sáv és fázisjelzés, enrage-jelzés, dungeon belépés és kilépés.
- [ ] C-017 Minimap és világtérkép: régió-elrendezés, waypointok, questcélok, saját pozíció.

**Backlog (M4)** (a felhasználó kérésére az A session írta; az M3 után következik; a protokoll az S-026–S-033 elkészültével kerül a `docs/PROTOCOL.md`-be):
- [ ] C-018 Chat UI: csatornák, whisper, rendszerüzenetek, buborék a fej felett (`say`).
- [ ] C-019 Party UI: meghívás (jobb klikk a játékosra vagy név alapján), party-keretek (HP, név), vezetői funkciók, tagok jelölése a minimapon.
- [ ] C-020 Barátlista és trade ablak (két oldal, zárolás, megerősítés).
- [ ] C-021 Csoportos dungeon és raid UI: belépés party-val, raid-keretek (5–10 fő), csapatmechanikák jelzése (célpont-jelölő, szétválás vagy összeállás jelzés), lockout-kijelzés.
- [ ] C-022 PvP: aréna sorba állás, visszaszámlálás, eredményképernyő, rating; PvP-zóna jelzése és ellenséges játékosok megkülönböztetése.
- [ ] ART-012 Csoportos dungeon- és raid-assetek: új tileset, csoportos dungeon-boss, raid-boss, aréna-pálya, PvP-zóna kellékek.

**Backlog (M0–M1):**
- [x] ART-004 M1 asset-csomag: `humanoid_base` testesebb (6372 tri); `mobs/mob_skeleton_warrior` (5312 tri, humanoid rig + 7 anim); `weapons/` sword 452, mace 604, shield 572, bow 480 tri (origó = fogás, él/arc +Z Blenderben = Godot +Y = socket +Y; pajzs előlapja +Y, íj húrja Godot -Z); `props/` tree_oak 1376 (törzs r 0,6), ruin_wall 432 (6×1 m), rock_large 320 (r 1,5); `terrain/terrain_grass_01` 4×4 m csempe. Az animációk közös forrása: `hae/humanoid.py` `animate()`.

**Kész:**
- [x] C-011 Felszerelés megjelenítése (`entities/entity_view.gd` `set_equipment`, `world.gd`): az EntState `eq` alapján páncél MeshInstance3D a Skeleton3D-re (`skeleton=".."`), fegyver/off-hand BoneAttachment3D a `Socket_WeaponR/ShieldL/Back` csontra (típus az `items.json` `bases.type`-ból); delta-snapnél csere/eltávolítás, PackedScene cache; régi `weapon_*_iron/_wood` GLB-k és szkriptek törölve. Tesztek: `equipment_test`, `equipment_smoke`.
- [x] ART-005 Felszerelés: 18 fegyver/off-hand GLB (`hae/weapons.py`, `weapons/`: `weapon_{sword,mace,staff,bow}_t1/_t2`, `offhand_{shield,quiver,tome}_t1/_t2`, 128–668 tri; a régi `weapon_*_iron/wood` ugyanaz, mint a t1: C-011 váltson, majd törölhetők), 18 páncélmodul (`hae/armor.py`, `armor/`: `{helmet,chest,gloves,boots}_t{1,2}_{a,b}` + `helmet_whisper_cowl`, `chest_lich_shroud`, 264–1292 tri), a `humanoid_base` armatúrára skinelve (azonos 26 csont; Godotban a MeshInstance3D-t a karakter Skeleton3D-jére kell áthelyezni, `skeleton = ".."`), 43 ikon `icons/<base>.png` 128² (`python tools/blender/make_icons.py`).
- [x] C-010 NPC-funkciók ideiglenes panelen (`ui/npc_panel.gd`, `world/npc_dialog.gd`): `kind:"npc"` entitások (GLB `assets/generated/npcs/<model>.glb` ha van, különben színezett humanoid_base) névcímkével; kattintás (nem támad) vagy T → `npc_interact` → `npc_dialog`; a panel a role-okból (`vendor`→buy/sell, `enhancer`→enhance, `crafter`→salvage, `trainer`→respec) építi a szolgáltatásokat; item húzással vagy dupla kattintással a táskából; enhance-eredmény a panelen és lebegő szöveggel. A karakterpanel Respec gombja és a `city_zone`/`NOT_IN_CITY` logika kikerült, `NOT_NEAR_NPC` szöveg bekerült. `Net.request_errors` (rid-korrelált, TTL-es hibacsatorna) váltja a 2 s-os hiba-időablakot (karakter- és inventory-panel). `npcs.json` szinkron. Tesztek: `tests/npc_test.gd`, `tests/npc_smoke.gd` (szerverrel; a teszt-DB-n arany-trigger kell, lásd a fájl fejlécét). `combat_smoke` flaky: a `snap` (hp-esés) és az azonos tickű `ev` külön üzenet, a teszt a ciklus után azonnal számolt; most vár 0,3 s-ot.
- [x] C-009 Ground loot (`entities/loot_view.gd`, `world/loot_pick.gd`): `kind:"loot"` entitás ritkaságszínű sugárral/fénnyel (prop GLB ha van, különben primitív zsák/érme), név hover/Alt hatására, felvétel LMB-vel (nem támad) vagy Z-vel (`pickup`), `TOO_FAR`/`BAG_FULL` stb. a HUD-on (`Hud.show_message`), `gone` kezelése. Mellette: `region_change` (entitások törlése, új régió betöltése, `Predictor.reset`), régiófájlok szinkronja (`greenvale`, `haelion_city`), itemnév az items.json `name` mezőjéből. Tesztek: `tests/loot_test.gd`, `tests/loot_smoke.gd` (szerverrel; `tests/mob_walk.gd` a városból a greenvale-i skeleton-spawnhoz sétál).
- [x] C-008 Inventory és felszerelés UI (`ui/inventory_panel.gd`, `ui/item_slot.gd`, `ui/item_info.gd`, I-gomb): 30 helyes táska, 7 slot, drag-and-drop (`move_item`/`equip`/`unequip`), dupla katt equip/unequip, megsemmisítés megerősítéssel (`drop_item`, csak táskából), tooltip (alap- és bónuszstat, ritkaságszín, enhance, set-állapot), arany; ikon: `assets/generated/icons/<base>.png` ha létezik, különben típus-glifa. Az `alloc_points`/`respec` már `send` (hiba: `error` üzenet időablakkal). `PlayerState.find_item` float uid-t is kezel. Tesztek: `tests/inventory_test.gd`, `tests/inventory_smoke.gd` (szerverrel).
- [x] C-007 Karakterpanel (`ui/character_panel.gd`, C-gomb): attribútumok, származtatott statok, +/- pontkiosztás és Apply (`alloc_points`), Respec (csak a `city_zone`-ban aktív, `RegionData.in_city`), olvasható hibaszövegek (`error_text.gd`); XP-sáv a HUD-on (`Hud.set_xp`), szintlépés-effekt (`Vfx.level_up`). Tesztek: `tests/player_state_test.gd`, `tests/progression_smoke.gd` (szerverrel; gyors futáshoz az új karakterek xp-je 100-ról induljon, pl. DB trigger a teszt-DB-n).
- [x] C-006 Adatszinkron bővítve (`items`, `loot`, `sets`; a drift-teszt a `tests/player_state_test.gd`-ben). `world/player_state.gd` (`PlayerState`): `world_enter.self`, `inventory`, és az `inv`/`gold`/`stats`/`xp`/`level`/`enhance` események feldolgozása, signalokkal (`stats_changed`, `xp_changed`, `level_changed`, `inventory_changed`, `gold_changed`, `enhance_done`); `attach(net)` köti a `Net`-re. Unit teszt: `tests/player_state_test.gd`.
- [x] C-005 Harci UI és input (LMB/RMB/QERF/Space, 1 act/input puffer, cd/dodge-töltés kijelzés `cd` eseményből, HUD, HP-sávok, sebzésszámok, flash/cast/halál VFX), asset-bekötés (mob GLB, osztályfegyverek socketen, csempézett fű). Dodge mozgását nem predikáljuk (szerver mozgat, korrekció). Tesztek: `tests/combat_test.gd`, `tests/combat_smoke.gd` (szerverrel). `sync_data.bat` csak abilities/balance/classes/mobs/regions-t másol.
- [x] C-004 Izometrikus kamera (50°, 45°, zoom 12–30 m), WASD kamerához képest, egér-célzás, predikció+korrekció (`world/move_step.gd` = a szerver lépésének 64 bites portja, `predictor.gd`), 100 ms interpoláció (`entity_interp.gd`), 20 Hz input; a régió/balance adat a `client/data/` másolatból olvasódik (`client/sync_data.bat` a `shared/data`-ból; a teszt jelzi az eltérést). Tesztek: `tests/move_step_test.gd`, `tests/world_smoke.gd` (szerverrel).
- [x] ART-003 `characters/humanoid_base.glb`: 6372 tri, 1 anyag + 1 kép (1024²), 22 csont + 4 socket, 7 animáció (30 fps; idle 2 s, run 0,8, attack 0,6, cast 0,8, roll 0,5, hit 0,3, death 1,2); rig/póz-szótár: `tools/blender/hae/humanoid.py`, mesh/klip-segédek: `hae/common.py`. A socket csontok helyi +Y tengelye: fegyver előre, pajzs kifelé, sisak/hát felfelé.
- [x] C-003 Login/regisztráció/karakterválasztó UI (`client/ui/`, folyamat: `main.gd` Login→CharSelect→World; a `world/world.tscn` helyőrző a C-004-ig); hibakódok olvasható szövege: `ui/error_text.gd`. Teszt: `client/tests/flow_smoke.gd` (szerverrel).
- [x] C-002 Hálózati kliens: autoload `Net` (`client/net/`), hello/rid/dispatch; füstteszt: `client/tests/net_smoke.gd` (szerverrel: hello→register→login→char→enter_world→snap). `localhost` helyett `127.0.0.1` (Godot IPv6-ra oldja fel, a szerver IPv4).
- [x] ART-001 `docs/ART_GUIDE.md` v0.1 (mértékegység, méretek, paletta, anyagok, poligonkeret, rig, fájlnevek).
- [x] C-001 Godot-váz a `client/` alatt + `start_client.bat`. Rögzített verzió (D-04): **Godot 4.7.2 stable, standard build** (winget `GodotEngine.GodotEngine`; a `GODOT` env változóval felülírható).
- [x] ART-002 Blender pipeline: `python tools/blender/build.py [szűrő]` → `client/assets/generated/`; közös modul `tools/blender/hae/common.py`; minta: `prop_rock_large`.

## Requests (B → A)
- –
