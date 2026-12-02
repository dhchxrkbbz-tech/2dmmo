# PROJECT_STATE

Mindkét session csak a saját szakaszát írja. A backlog sorrendje egyben a prioritás. Állapotjelölők: `[ ]` nyitott, `[~]` folyamatban, `[x]` kész.

## Blokkolók
- –

## A — szerver (main ág)
**Folyamatban:** –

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
- [ ] C-006 Adatszinkron bővítése: `items.json`, `loot.json`, `sets.json` a `client/data/` alá; az `inventory` üzenet és az `inv`, `gold`, `stats`, `xp`, `level`, `enhance` események fogadása a kliens állapotában.
- [ ] C-007 Karakterpanel: attribútumok, származtatott statok, szabad pontok kiosztása (`alloc_points`), `respec` a városban, XP-sáv a HUD-on, szintlépés-effekt.
- [ ] C-008 Inventory és felszerelés UI: 30 helyes táska, 7 slot, drag-and-drop (`equip`, `unequip`, `move_item`), eldobás, tooltip (alap- és bónuszstatok, ritkaságszín, enhance-szint, set-állapot), pénz kijelzése.
- [ ] C-009 Ground loot: `kind:"loot"` entitások megjelenítése ritkaságszínű fénnyel, felvétel kattintással vagy gombbal (`pickup`), hibaüzenetek (`TOO_FAR`, `BAG_FULL`).
- [ ] C-010 Városi NPC-funkciók ideiglenes panelen: eladás (`sell`), salvage, enhance, eredményeffekt.
- [ ] C-011 Felszerelés megjelenítése: az EntState `eq` mezője alapján a modellek socketre csatolása (saját karakteren és másokon is).
- [ ] ART-005 Felszerelésmodellek: `weapon_{sword,mace,staff,bow}_t2`, `offhand_{shield,quiver,tome}_t1/_t2` (ami hiányzik), `{helmet,chest,gloves,boots}_t{1,2}_{a,b}` (páncélrészek a humanoid rigre), item-ikonok az inventoryhoz.
- [ ] ART-006 Loot és anyagok: földön fekvő zsák/láda modell, arany-kupac, `material_enhance_shard`, `material_arcane_dust`.

**Backlog (M0–M1):**
- [x] ART-004 M1 asset-csomag: `humanoid_base` testesebb (6372 tri); `mobs/mob_skeleton_warrior` (5312 tri, humanoid rig + 7 anim); `weapons/` sword 452, mace 604, shield 572, bow 480 tri (origó = fogás, él/arc +Z Blenderben = Godot +Y = socket +Y; pajzs előlapja +Y, íj húrja Godot -Z); `props/` tree_oak 1376 (törzs r 0,6), ruin_wall 432 (6×1 m), rock_large 320 (r 1,5); `terrain/terrain_grass_01` 4×4 m csempe. Az animációk közös forrása: `hae/humanoid.py` `animate()`.

**Kész:**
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
