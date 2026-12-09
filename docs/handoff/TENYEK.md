# Haelion átadási dokumentum – tényszerű vázlat

Állapot: vázlat, a `main` 7723f33 commitjáról készült (2026-12-09). Minden állítás mellett a forrásfájl szerepel; ahol nincs forrás, a szöveg jelzi. A repó: https://github.com/dhchxrkbbz-tech/2dmmo (a helyi mappa neve `jatek2`).

## 1. Telepítés új Windows gépen

### 1.1 Előfeltételek

| Eszköz | Verzió | Forrás |
|---|---|---|
| Python | 3.12 vagy újabb | `server/pyproject.toml` (`requires-python = ">=3.12"`) |
| Godot | 4.7.2 stable, standard build (nem .NET) | `CLAUDE.md`, `PROJECT_STATE.md` C-001, `start_client.bat` |
| Blender | 4.5 (csak asset-építéshez) | `tools/blender/build.py` (`DEFAULT_BLENDER`) |
| Git | tetszőleges | (nincs forrás) |
| Docker | csak éles szerverfuttatáshoz | `README.md`, `docker-compose.yml` |

- Godot telepítése: `winget install --id GodotEngine.GodotEngine -e`. A `start_client.bat` az alapértelmezett winget-útvonalat használja (`%LOCALAPPDATA%\Microsoft\WinGet\Packages\GodotEngine.GodotEngine_Microsoft.Winget.Source_8wekyb3d8bbwe\Godot_v4.7.2-stable_win64.exe`); a `GODOT` környezeti változóval felülírható.
- Blender útvonala: alapértelmezés `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`; a `BLENDER` környezeti változóval felülírható (`tools/blender/build.py`).
- A munkafák sorai a munkamásolatban CRLF végűek (megfigyelés: `file CLAUDE.md`); `.gitattributes` nincs a repóban.

### 1.2 Szerver

A repó gyökeréből futtatandó, mert az adatot a `shared/data` alól olvassa (`README.md`):

```powershell
python -m venv server\.venv
server\.venv\Scripts\pip install -e "server[dev]"
server\.venv\Scripts\python -m haelion_server
```

- Függőségek: `websockets>=13`, `argon2-cffi>=23`; dev: `pytest`, `pytest-asyncio` (`server/pyproject.toml`).
- Környezeti változók (`server/src/haelion_server/config.py`):

| Változó | Alapérték | Jelentés |
|---|---|---|
| `HAELION_HOST`, `HAELION_PORT` | host alapértéke nem ellenőrzött, port 7777 | WebSocket-cím; a kliens alapcíme `ws://127.0.0.1:7777` |
| `HAELION_DB_PATH` | `data/runtime/haelion.db` | SQLite-fájl (gitignore-olt) |
| `HAELION_DATA_DIR` | `shared/data` | játékadatok |
| `HAELION_DEV_CHEATS` | ki; `1` kapcsolja be | dev-üzenetek (`dev_goto`, `dev_set_level`, `dev_time`, `dev_weather`, `dev_boss_hp`, `dev_warp`, `dev_spawn`, `dev_loot`, `dev_stats`; `docs/PROTOCOL.md` Függelék A). Élesben mindig kikapcsolva |
| `HAELION_LIVING_WORLD` | be; `0` kikapcsolja | táborok, elitek, vadállatok, éjszakai réteg |
| `HAELION_ADMIN_TOKEN` | üres | admin csatorna titka; `HAELION_ADMIN_HOST` 127.0.0.1, `HAELION_ADMIN_PORT` 7778 |
| `HAELION_TICK_RATE` | 20 | tick-ráta |
| `HAELION_MAX_CONNECTIONS` (200), `HAELION_MAX_CONN_PER_IP` (8), `HAELION_IP_LIMIT_LOOPBACK`, `HAELION_HANDSHAKE_TIMEOUT_S` (10), `HAELION_MAX_MESSAGE_BYTES` (65536), `HAELION_LOG_FORMAT` (`text`) | lásd a sort | kapcsolatlimitek, naplózás |

- Docker: `docker compose up -d --build`, port 7777 (`HAELION_PUBLISH_PORT`), adat a `haelion-data` volume-ban; beállítások `.env`-ben (nincs a repóban; példa: `.env.example`, jelenléte nem ellenőrizve).
- Admin parancsok és mentés/visszaállítás: `README.md` „Üzemeltetés”.

### 1.3 Kliens

- Indítás: `start_client.bat` (a gyökérben). A Godot-projekt a `client/`.
- Első futás: a `client\.godot` mappa gitignore-olt; ha nincs `client\.godot\global_script_class_cache.cfg`, a script egyszer `--headless --import`-ot futtat, hogy a `class_name` szkriptek feloldódjanak.
- A kliens szervercíme: első argumentum, `HAELION_URL`, végül `ws://127.0.0.1:7777`. A `localhost` helyett `127.0.0.1` kell (a Godot IPv6-ra oldja, a szerver IPv4; `PROJECT_STATE.md` C-002).
- Adatszinkron: `client\sync_data.bat` másolja a `shared/data/*.json`, `shared/data/regions` és a `shared/world/{sample,haelion}` rasztereit a `client/data` alá (a `client/data` verziókezelt; a kliens drift-tesztje jelzi az eltérést). Futtatni kell, ha az A oldal adatot vagy világot változtat.
- Demó: `start_demo.bat [ws://host:port]` (V-009 jóváhagyó demó; `HAELION_DEMO=1`, `--demo`). Dev-csalásos szerver kell (`dev_goto` a mintaterületre). Eszköztár: `client/demo/`.
- Kiadási build: `client/release/build_release.ps1` (`$env:GODOT` a konzolos exe; export template 4.7.2 kell); kimenet `dist/haelion-client-0.1.0-win64.zip` (`PROJECT_STATE.md` C-027).

### 1.4 Tesztek

- Szerver: `server\.venv\Scripts\python -m pytest server/tests -q`; célzott: `-k <név>`; lassú: `-m slow`; MVP-átvétel (valódi WS-kliensek, kb. 45 s): `-m acceptance` (`server/pyproject.toml`, `PROJECT_STATE.md` S-041).
- A `test_worldgen.py::test_deterministic_regeneration` kimarad, ha nincs `tools/worldgen/.venv` (`PROJECT_STATE.md` H-004).
- Kliens, headless egységteszt: `godot --headless --path client -s res://tests/<név>_test.gd` (minden `*_test.gd` fejlécében). Élő (szerveres) füstteszt: `HAELION_URL=ws://127.0.0.1:<port> godot --headless --path client -s res://tests/<név>_smoke.gd` (dev-csalásos szerverrel). A teljes futtatás szkriptje nincs a repóban (nincs forrás).
- Terheléses teszt: `python -m haelion_server.bot --scenario mixed --count 50 --duration 120 --url ws://127.0.0.1:7777` (`README.md`).

### 1.5 Worldgen (terep)

`tools/worldgen/README.md` szerint, saját venv-vel (numpy>=1.26, Pillow>=10.0):

```powershell
python -m venv tools\worldgen\.venv
tools\worldgen\.venv\Scripts\python -m pip install -r tools\worldgen\requirements.txt
tools\worldgen\.venv\Scripts\python tools\worldgen\build.py sample      # ~2 s
tools\worldgen\.venv\Scripts\python tools\worldgen\design_haelion.py    # layout.json előállítása
tools\worldgen\.venv\Scripts\python tools\worldgen\build.py haelion     # ~90 s, ~1 GB RAM
```

- Gyors iteráció: `build.py haelion --res 4 --out DIR --no-preview` (~7 s). A kimenet a `shared/world/<map>/` (formátum: `shared/world/README.md`). Térképképek: `tools/worldgen/map_render.py`. A sziget-partvonal: `tools/worldgen/island.py`.
- Újragenerálás után: `client\sync_data.bat`, és a splat `.import` fájlok BC7-beállítását meg kell tartani (`PROJECT_STATE.md` H-002).

### 1.5a Hangok

`tools/audio/` saját venv-vel; `build.py [szűrő]`, `check.py` (`tools/audio/README.md`). Kimenet: `client/assets/audio/` + `manifest.json`.

### 1.6 Blender asset-építés

- Minden asset: `python tools/blender/build.py [névszűrő ...]` → `client/assets/generated/<kategória>/<név>.glb` (kategóriák: characters, npcs, armor, weapons, mobs, props, terrain, projectiles; `tools/blender/build.py`).
- Alacsony terhelésű futtatás: `tools/blender/blender_low.bat` (below-normal prioritás, 4 szál). Használat: `set BLENDER=<repó>\tools\blender\blender_low.bat` és `set BLENDER_THREADS=4`, majd `build.py`. A `.bat` a Blender 4.5 alapútvonalát feltételezi.
- Hős-építés és review: `bash tools/blender/reference/hero_build.sh <out.glb> <render-dir> [nézetek]` (Git Bash; `BLENDER` env; `nice -n 10`, 4 szál). Egyéb eszközök a `tools/blender/reference/` alatt: `hero_review.py`, `hero_validate.py`, `armor_refit.py [--review]`, `armor_fit_check.py`, `armor_icons.py`, `weapon_review.py`.
- Páncél-refit a hős GLB-jén: `HERO_GLB` env → `tools/blender/out_tmp/humanoid_base.glb` → a commitolt GLB.
- Ikonok: `tools/blender/icons/render_icons.py`; terep-rétegek: `tools/blender/terrain_layers.py`.
- Új GLB-textúrák után: `python tools/set_texture_compression.py [--check]` (VRAM Compressed/BPTC import, mipmap; 698 `.import` fájl), majd egyszeri újraimport a Godotban.
- A Blender-építés kimenete (`client/assets/generated/`) verziókezelt; a generátorok determinisztikusak (hős: `e89e4c7`).

## 2. Architektúra

### 2.1 Szerver (`server/src/haelion_server/`)

- Moduláris monolit, Python asyncio, 20 Hz (`docs/GAME_PLAN.md` 4. fejezet; D-05, D-06).
- `net/`: WebSocket (`server.py`), `codec.py`, `dispatcher.py`, `session.py`, `auth.py` (argon2), `handlers.py`, `world_handlers.py`, `social_handlers.py`, `friends.py`, `trade.py`, `ratelimit.py`, `errors.py`, `dev.py` (dev-üzenetek), `admin_server.py`.
- `world/`: `world.py` (régió/tick), `realm.py`, `region.py`, `terrain.py` (járhatóság, `can_step`, `walk_bounds`), `spatial.py` (AOI), `snapshot.py`, `entities.py`, `mechanics.py`, `stats.py`, `progression.py`, `inventory.py`, `loot.py`, `enhance.py`, `crafting.py`, `npcs.py`, `quests.py`, `party.py`, `social.py`, `trade.py`, `boss.py`, `raid.py`, `arena.py`, `pvp.py`, `zones.py`, `environment.py` (napszak, időjárás), `camps.py` (élő világ).
- `combat/` (`damage.py`, `system.py`), `ai/system.py` (mob-AI), `db/` (`repository.py`, `lock.py`, `migrations/*.sql`; SQLite, később PostgreSQL), `data/` (JSON-betöltés), `game_loop.py`, `persist.py`, `items.py`, `config.py`, `admin.py`, `bot.py`, `protocol_dump.py`.
- Eszközök: `server/tools/` (`bench_brawl.py`, `bench_live.py`, `economy.py`, `groupsim.py`, `pacing.py`); `server/protocol_inventory.json`.

### 2.2 Protokoll (`docs/PROTOCOL.md`, proto 1)

- WebSocket, UTF-8 JSON, burok `{"t","d","rid"?}`; hibakeret `t:"error"` kóddal; koordináták Godot-tengelyek, pozíció `[x, z]` méterben.
- Kapcsolat: `hello`/`hello_ok` (tartalmazza a `tick_rate`-et és a protokollverziót), regisztráció/login, karakter, `enter_world`, majd `snap` (delta, AOI ~40 m). Dokumentált fejezetek: 1 szállítás, 2 kapcsolat és auth, 3 világ, 4 input és harc, 5 események, 6 rendszerek (progression, inventory, loot, NPC, crafting, enhance, quest, utazás, dungeon, raid, chat, party, barátok, trade, aréna, PvP, napszak/időjárás), 7 adatfájlok, 8 hibakódok, 9 korlátok, Függelék A dev-üzenetek.
- Kulcsüzenet: `input` 50 ms-onként `{seq, move, yaw, act, target, strafe?, sprint?}`; `ev` események (`dmg`, `heal`, `cast`, `death`, `respawn`, `cd`, `dodge`, `telegraph`, `mark`, `zone`, `waypoint`…); `snap` (EntState: `pos`, `yaw`, `hp`, `state`, `eq`, `elite`, `name`, `night`, `stamina`).
- Az A oldal változtatja; az interfészváltozást a `PROJECT_STATE.md` „Requests” szakaszában előre jelezni kell. Változásnapló: `docs/PROTOCOL.md` vége (2026-12-09: PT-A1..A4).
- `proto` továbbra is 1; a nem törő változások (új opcionális mezők) nem emelik.

### 2.3 Adatok

- `shared/data/*.json` (A tulajdona): `abilities`, `balance`, `bosses`, `camps`, `classes`, `dungeons`, `items`, `loot`, `mobs`, `npcs`, `quests`, `recipes`, `sets`, `tips`, `weather`, `regions/`. A cél: minden tartalom adatvezérelt (`CLAUDE.md`).
- `shared/world/<map>/` (B tulajdona 2026-12-04 óta): `sample` (~200×200 m mintaterület) és `haelion` (~1,5×1,5 km sziget): `height.r16`, `water.r16`, `slope.r8`, `grass.r8`, `splat*.png`, `objects.json`, `objects_chunks.json`, `features.json` (POI-k, `walk_bounds`), `meta.json` (sha256), `layout.json` (a worldgen bemenete), `map_2048.png`, `map_4096.webp`.

### 2.4 Kliens (`client/`, Godot 4.7.2, GDScript)

- `main.tscn`/`main.gd`: Login → CharSelect → World. Autoloadok: `Net` (`net/net_client.gd`), `GameSettings`, `AudioManager` (`project.godot`).
- `world/world.gd` (+ `world.tscn`): a világ fő vezérlője; a világ-állapotosztályok: `player_state`, `predictor` + `move_step` (a szerver léptetésének portja), `entity_interp`/`snap_buffer`, `facing_rule`, `iso_camera`, `occluder_fade`, `day_cycle`/`sky_rig`/`weather_*`, `quality`, `level_builder`, `region_data`, `zone_state`, `quest_state` stb.
- `entities/entity_view.gd`: entitásmegjelenítés (modell, felszerelés, fogás-táblák `GRIP_FOR_TYPE`, `BOW_CARRY_GRIP`, mob-jelzők); `entity_anim.gd` (blend-tree, `DODGE_BY_CLASS`), `procedural_pose.gd` (láb-IK), `body_zones.gd`, `cloak_rig.gd`, `loot_view.gd`.
- `world/terrain/`: `terrain_world.gd`, `terrain_chunks.gd`, `chunk_ring.gd`, `stream_budget.gd`, `terrain_colliders.gd`, `terrain_data.gd`, `terrain_props.gd` (tárgyak, MultiMesh), `terrain_grass.gd`, `terrain_water.gd`, `environment_state.gd`, `mill_sails.gd`, `png_raw.gd`.
- `ui/` (HUD, panelek: inventory, karakter, quest, NPC-ablak, térkép/minitérkép, beállítások, chat, party, aréna…), `combat/` (VFX, telegráf, nyíl), `shaders/`, `demo/` (DemoDirector, dev-parancsok), `audio/`, `tests/`, `release/`.

### 2.5 Asset-pipeline

- Generátorok: `tools/blender/<kategória>/<név>.py` (vékony szkriptek) + `tools/blender/hae/*.py` (43 modul, a logika).
- Szabvány (új) pipeline, felhasználói döntés 2026-12-09 (`docs/ART_GUIDE.md` 0. fejezet): hős `hae/hero_*.py` + `characters/humanoid_base.py`; páncél `armor_fit.py`, `armor_kit.py`, `armor_sets.py`; fegyver `weapon_models.py`, `weapon_anims.py` (BowRig), `offhand_models.py`; természet `nature_v2.py` (külön `_leaves` mesh), `nature_ground.py`, `nature_rocks.py`; `dungeon.py`, `dungeon_portals.py`, `loot.py`, `settlement_*`.
- Régi pipeline (érintéskor újraépítendő a szabvánnyal): `nature.py`, `npc.py`, `humanoid.py`, `human_parts.py`, `quadruped.py`, `weapons.py`, `terrain.py`, `armor.py` (az API-ja a mob/NPC ruhákhoz megmaradt), `mob_outfits.py`; a `capital.py`/`needs.py` gyártmányai a településkithez közeliek (`docs/art_review/audit_2026-12-09/README.md` Módszer).
- Szabályok: `docs/ART_GUIDE.md` (mértékegység, méretek, paletta, anyag, poligonkeret, rig, 4e festett+PBR hibrid); `docs/ART_UPGRADE_GUIDE.md` (minőség-pillérek, használtság).
- Review-eszközök: `tools/blender/reference/` (hős, páncél, fegyver); képek: `docs/art_review/`.

## 3. Munkaszabályok (`CLAUDE.md`)

- Olvasandó először: `docs/GAME_PLAN.md` (a D-xx döntések kötelezőek) és `PROJECT_STATE.md`.
- Nyelv: kód, azonosítók, UI-szöveg angol; docs és `PROJECT_STATE.md` magyar.
- Tulajdonlás (a másik session fájljait nem szabad módosítani):

| Session | Tulajdon |
|---|---|
| A (Claude Code desktop) | `server/`, `shared/` (a `shared/data/tips.json` is), `docs/PROTOCOL.md`, `docker-compose.yml`, gyökér `CLAUDE.md`, `docs/GAME_PLAN.md`, `tools/audio/`, `client/assets/audio/` |
| B (Visual Studio) | `client/` (az audio mappa kivételével, benne `client/shaders/`, `client/world/terrain/`), `tools/worldgen/`, `shared/world/`, `tools/blender/`, `docs/ART_GUIDE.md`, `docs/ART_UPGRADE_GUIDE.md` |
| Mindkettő | `PROJECT_STATE.md`, mindegyik csak a saját szakaszát írja |

  A `tools/worldgen/`, `shared/world/`, `client/world/terrain/` 2026-12-04-én átkerült B-hez.
- `shared/` és `docs/PROTOCOL.md` A-é; B kérése a `PROJECT_STATE.md` „Requests (B → A)” szakaszába kerül. Csak a saját oszlop backlogjának tételei számítanak kiosztottnak, sorrendben; nem kiosztott munka nem kezdhető.
- Git: A a `jatek2` mappában a `main`-en dolgozik; B a `jatek2-client` munkafában a `client` ágon. A sessionek maguk commitolnak és pusholnak (felhasználói döntés); egy commit egy kész feladat; előtag `server:` / `client:` / `art:` / `docs:`.
  - A: `git pull --rebase origin main` → `git push origin main`.
  - B: `git fetch origin && git rebase origin/main` → `git push origin client:main` (és `git push origin client`).
  - Soha nincs force-push a `main`-re; titok, `.env`, DB-fájl, Blender-cache nem kerül commitba. Új függőséghez egysoros indoklás a commit-üzenetben.
  - Felhasználói memóriajegyzetek (nem repó-forrás): `git add <fájlok>`, nem `-A`; párhuzamos író agent csak külön worktree-ben.
- Blender: a 12 magos laptopon egyszerre csak egy Blender fusson, alacsony prioritáson (`tools/blender/blender_low.bat`; `PROJECT_STATE.md` B szakasz „Segédeszköz”, `docs/ART_GUIDE.md` 0. fejezet).
- Fejlesztési szabályok: meglévő kód megnézése szerkesztés előtt; a szerver mindenben hiteles (kliensérték nem megbízható); adatvezérelt tartalom; nincs TODO/FIXME és nincs kikommentelt kód (a teendő a `PROJECT_STATE.md`-be megy); teszt csak a releváns részre, és sikert csak futtatás után lehet állítani.
- Modellválasztás: OPUS architektúra/komplex hibakeresés, SONNET fő implementáció, HAIKU mechanikus részfeladat; a legolcsóbb alkalmas modell. Feladatzáró jelentés: 1) változás, 2) módosított fájlok, 3) tesztek, 4) blokkolók; utána a `PROJECT_STATE.md` saját szakasza.

## 4. Aktuális állapot

Forrás: `PROJECT_STATE.md` (Blokkolók: nincs). A worktree a `main` 7723f33 állapotán van; a `docs/perf/phase1.md`, amelyet más (nem ezt a repót érintő) üzenetek említhetnek, itt nem létezik.

### 4.1 A (szerver) nyitott tételek

- S-041 (`[~]`) MVP-átvétel: a szerveroldal kész (`docs/MVP_ACCEPTANCE.md`, `server/tests/test_acceptance.py`, szerververzió `0.1.0rc1`); hátra: ablakos végigjátszás (B + felhasználó), talált hibák szétosztása, kiadási jegyzet, 0.1.0 címke.
- Az A szakasz további tételei `[x]` állapotúak (playtest 2026-12-09 szerveroldal: PT-A1 futás/stamina, PT-A2 action-root, PT-A3 osztályonkénti dodge, PT-A4 járhatóság és világperem; élő világ: táborok, elitek, vadállatok, éjszakai réteg).
- Nyitott „Requests (B → A)”: ACC-05, ACC-44/41, ACC-10/27/37, Dev (`dev_set_level` események), ACC-47 – a bejegyzések a 2026-12-04-es átvizsgálásból származnak; a szövegük szerint részben már KÉSZ, a `[ ]` jelölés elavult lehet (nem ellenőriztem egyenként).

### 4.2 B (kliens + asset) nyitott tételek

Folyamatban: íjász-regressziók (tartás, lövés, mozgás, gurulás) – szünetel, a user playtest-visszajelzésére vár. Backlog sorrendben (forrás: playtest 1209 + art-audit):

1. Mocap-kör (CC0/CMU, licenc dokumentálva): hős walk/run, swim (#10), íj-lövés és tartás, roll/dodge_*/harcos leap, jobb idle.
2. Humanoid mob- és bosskészlet + 5 NPC újraépítése a `hero_*` testre (audit #7), egy csomagban.
3. Négylábú járás + farkas (audit #8); a nyúl lába túl hosszú, `material_raw_hide`/`boar_tusk` túl lapos.
4. `prop_field_wheat`/`prop_field_cabbage` nature_v2-re (audit #5).
5. Terep-realizmus, csempék (#6, audit #6).
6. Eső-rework, a vihar nem csökkentheti a látótávot.
7. Apróságok (audit #9): `lava_crack`, `rock_mossy_cluster` (az utolsó régi `nature.py` id), havas fenyő színe; HUD bal-alsó levágás 1280×720-on.

További nyitott tételek: V-009 (mintaterület kompozíció + jóváhagyó demó, a B-oldali eszköztár kész, ablakos demó és felhasználói jóváhagyás hátra), H-004 (`[~]`, 1. rész kész headless: szerver 818 passed / 1 skipped, ablakos ellenőrzés hátra), AUD-001 (`[ ]`, a hangok generátora és beállítás-menü kész; a lista elavult lehet), ART-013 (`[ ]`, az art-fejlesztés lezárása, átvételi feltétel kategóriánként ≥7 pont). Nyitott kérés B → A: ART-015 / mill (`[ ]`, a malom-forgatás a H-003-ban már `MillSails`-szel megvalósult).

### 4.3 Playtest 2026-12-09 – a 12 tétel állapota

Forrás: `docs/PLAYTEST_2026-12-09.md` (hibák táblázata) és a `PROJECT_STATE.md` kész-bejegyzései.

| # | Hiba | Állapot |
|---|---|---|
| 1 | minimap nyíl iránya | kész (`_facing.body_yaw`) |
| 2 | séta/futás | részben: Shift-sprint + stamina kész (PT-A1/PT-B1), a mocap-alapú walk/run nyitott (B backlog 1) |
| 3 | íj tartása/húzása | részben kész (külön hordási fogás, `BOW_CARRY_GRIP`, 2. kör); a jobb kar/húr pózja és az íjász-regressziók nyitottak |
| 4 | mozgás közbeni támadás akadása | kész (action-root, blend simított sebességből, IK-fade 0,15 s); szerver: `action_root_ms` 200 |
| 5 | láb-IK pólus | kész (rögzített előre-pólus, ≥2,5 cm hibánál fut) |
| 6 | talaj low quality | nyitott (B backlog 5) |
| 7 | fa/bokor régi minőség | kész (`nature_v2`, `tree_oak*`, `bush_green*`) |
| 8 | sok fánál laggol | kész: VRAM Compressed textúraimport (`28e9d19`), szálas GLB-előtöltés eltávolítva (`b46c748`), távoli árnyék/látótáv korlát (C-024-ben); a „stabil futás ezen a laptopon” ablakos igazolása nem látható a forrásban |
| 9 | havas fenyő hó nélkül | kész (`snow_rel`, `snow_height-2`-től) |
| 10 | nincs úszás-animáció | nyitott (B backlog 1) |
| 11 | dodge ütés közben | kész (UpperAnim abort, szerver eldobja a dodge alatti `act`-ot, `dodge_style`); a roll/dodge_* mocap-klipek nyitottak |
| 12 | kisétálás a világból | kész (ISL-001 sziget, `walk_bounds`, `can_step`, tömör szikla-ütközés) |

A 24 kérdés döntései és a két session ötletei a dokumentumban vannak; végrehajtási sorrend: kliens-hibák (1, 9, 5, 3, 11, 4, 8; majd 7, 2, 10, 6), szerver-hibák, végül az élő világ (táborok, elitek, vadállatok, éjszakai réteg kész; karavánok, rejtett kincsek, mini-dungeonok, világ-esemény, fogadó/market nyitott).

### 4.4 Art-audit legfontosabb tételei

Forrás: `docs/art_review/audit_2026-12-09/README.md`. Összegzés: 198 statikus GLB: OK 159, Gyenge 38, Rossz 1; animációs sorok: OK 5, Gyenge 16, Rossz 4. A legrosszabb látható elem a hős mozgása (a klipek a régi, szinuszos készletből).

| # | Tétel | Út |
|---|---|---|
| 1 | hős `walk` + `run` | CC0 mocap retarget (Rossz) |
| 2 | `swim` klip hiánya | CC0 úszás-mocap |
| 3 | `shoot` klip + íj-tartás | `weapon_anims.py` + hordási póz |
| 4 | `roll`/`dodge_*`, harcos `pounce` hiánya | osztályonkénti kitérés |
| 5 | `prop_field_wheat`, `prop_field_cabbage` | nature_ground mező-modul |
| 6 | `terrain_grass/dirt/path` csempék | `terrain_layers.py`, 2048 px |
| 7 | `mob_bandit_cutthroat` + humanoid mob-testek | `hero_*` test + `hero_cloth`/`armor_kit` |
| 8 | `mob_forest_wolf` + négylábú járás | `animal_parts` + új járásciklus |
| 9 | `boss_ashen_colossus` | `hero_body` arányú óriás |
| 10 | 5 NPC modell | `hero_*` alapú testek |
| 11–18 | `lava_crack`, `rock_mossy_cluster`, havas fenyők, `backpedal/strafe/attack*` klipek, állat-klipek, `raw_hide`/`wolf_pelt`/`offhand_shield_t1`, kis települési propok, `grass_clump/tall` | lásd a dokumentum prioritási táblája |

A tölgy/bokor (PLAYTEST #7) már kész. A `prop_grass_clump`/`grass_tall` bíbor tónusú: elhelyezés előtt színkorrekció kell.

## 5. Dokumentumok jegyzéke

| Fájl | Cél |
|---|---|
| `README.md` | futtatás: kiadott kliens, szerver (Docker/Python), üzemeltetés, fejlesztés |
| `CLAUDE.md` | session-szerepek, tulajdonlás, git-folyamat, fejlesztési szabályok |
| `PROJECT_STATE.md` | backlog és állapot A/B bontásban, Requests B → A |
| `CHANGELOG.md` | 0.1.0 változások mérföldkövenként |
| `docs/GAME_PLAN.md` | játékterv, kötelező döntések D-01..D-52, MVP-tartalom, architektúra, mérföldkövek |
| `docs/PROTOCOL.md` | hálózati protokoll v1 (üzenetek, események, hibakódok, adatfájlok, korlátok, dev-üzenetek, változásnapló) |
| `docs/ART_GUIDE.md` | kötelező asset-konvenciók, szabvány-pipeline, festett+PBR hibrid, shaderek |
| `docs/ART_UPGRADE_GUIDE.md` | art-minőség emelése: értékelés, hét pillér, használtság, kategóriánkénti teendők |
| `docs/MVP_ACCEPTANCE.md` | ACC-01..58 átvételi checklist, ismert korlátok, kiadási lépések |
| `docs/PLAYTEST_2026-12-09.md` | a playtest 12 hibája, 24 döntés, ötletek, végrehajtási sorrend, mocap-licenc |
| `docs/RELEASE_NOTES_0.1.0.md` | 0.1.0 kiadási jegyzet (kiadás előtti állapot) |
| `docs/perf/m5.md` | M5 teljesítmény: 50 játékos legrosszabb eset (S-040) |
| `docs/art_review/audit_2026-12-09/` | art-audit (README + összehasonlító lapok, animációs képek) |
| `docs/art_review/{armor,weapons,props,hero_human,playtest_1209}/` | review-képek (páncél, fegyver, propok, hős, playtest előtte–utána) |
| `shared/world/README.md` | világ-adatformátumok, kódolás, ütközési alakzatok |
| `tools/worldgen/README.md` | worldgen futtatása, pipeline, `layout.json` kulcsok |
| `tools/audio/README.md` | procedurális hang- és zenegenerálás |

### 5.1 Döntési napló (`docs/GAME_PLAN.md`, csak címek)

- Technika: D-01 fix izometrikus kamera; D-02 valódi 3D, Blender → GLB → Godot; D-03 A/B felelősség; D-04 Godot 4.x GDScript; D-05 WebSocket + JSON; D-06 20 Hz tick, predikció + interpoláció; D-07 szöveg angolul; D-20 felhasználónév/jelszó (argon2id), token; D-27 Docker.
- Karakter és harc: D-08 3 osztály (Warrior, Ranger, Cleric); D-09 specializációk; D-10 max. szint 60; D-11 attribútumok; D-16 irányítás; D-17 dodge; D-28 sebzésképlet; D-18 halál (nincs vesztés).
- Item és gazdaság: D-12 7 slot; D-13 ritkaságok; D-14 enhancement +10; D-15 trade, nincs aukciósház; D-19 személyes loot; D-23 crafting és salvage.
- Világ és tartalom: D-21 teleportpontok; D-22 PvP aréna + nyílt PvP; D-24 név: Haelion; D-29 XP-görbe; D-30 művészeti stílus.
- Folyamat: D-25 M1 = többjátékos mozgás és harc; D-26 generált modellek az M1-től.
- Világ és látvány (2026-12-04): D-31 irány mozgás szerint; D-32 támadáskori megállás; D-33 animációkészlet; D-34 animáció-technika; D-35 folyamatos világ; D-36 instance csak dungeon/raid/aréna; D-37 fallal körülvett főváros; D-38 egy világszimuláció chunk-ráccsal; D-39 saját chunk-háló LOD-dal; D-40 víz; D-41 lejtők; D-42 procedurális térkép; D-43 növényzet; D-44 ütközés; D-45 napciklus; D-46 célhardver és utófeldolgozás; D-47 festett+PBR anyagok; D-48 tónus; D-49 kamera követi a domborzatot; D-50 biómok; D-51 minitérkép a terep renderjéből; D-52 mintaterület először.
- Megjegyzés: a D-01..D-52 fenti címei saját rövidítések; a szó szerinti szöveg a `docs/GAME_PLAN.md` 2. fejezetében van. A D-53 és későbbi döntések nem szerepelnek a fájlban.

## 6. Ismert buktatók

- **Szálas GLB-előtöltés holtpont:** a `TerrainProps` szálas prop-GLB előtöltése az ablakos haelion-belépéskor holtpontra futott a párhuzamos textúra-betöltésekben; az előtöltést eltávolították (`b46c748`, `client/world/terrain/terrain_props.gd`). Új szálas `ResourceLoader` előtöltést nem szabad visszahozni ellenőrzés nélkül.
- **Irány-konvenció:** `yaw = atan2(dx, dz)`; `yaw` 0-nál a modell eleje a világban +z felé néz (`docs/PROTOCOL.md` 1. fejezet). A haelion_city iránytől függő propjaihoz egyszer π-t adtak (190 prop, `cd182e8`). A két dokumentum nem mond ellent egymásnak. Az ART_GUIDE a glTF-export saját tengelyeiről szól, a protokoll a játékvilágról. A modell eleje Blenderben −Y, ez a játékvilágban yaw 0-nál +z (`docs/PROTOCOL.md` 1. fejezet).
- **`class_name` hibák friss checkoutnál:** a `client/.godot` gitignore-olt, ezért az első `--import` előtt a `class_name` szkriptek nem oldódnak fel; a `start_client.bat` ezt egyszer lefuttatja. Közvetlenül `godot --headless -s ...` teszt friss checkout után ugyanezt a hibát adja, amíg nem történt import (`start_client.bat` megjegyzés).
- **LF/CRLF:** a munkamásolat fájljai CRLF végűek, `.gitattributes` nincs; a Python-szkriptek „mechanikus” tömeges szerkesztését és a diff-zajt ez befolyásolhatja. Dokumentált konkrét incidens a docs-ban nem található.
- **24 m-es peremmargó:** ha a térképnek nincs `walk_bounds` mezője, a szerver a régió téglalapját `balance.terrain.edge_margin_m` (24 m) értékkel húzza beljebb (`docs/PROTOCOL.md` 4. fejezet, `PROJECT_STATE.md` PT-A4). Szerver-tesztekben a sziget tengerében nem szabad játékost elhelyezni (`3d8a69e`: lapos régió/`sample` kell az AOI- és loot-tesztekhez).
- **`walk_bounds`:** a `features.json` mezője (poligon `[[x,z],…]` vagy `{"circle":[cx,cz,r]}`); a haelion-nál 120 csúcs, part + 25 m, a térképtéglalapra vágva. Újragenerálásnál a worldgen adja; a peremen kívül mentett pozíció belépéskor a spawnra kerül.
- **BC7 / VRAM import:** a haelion splat-térképek `.import` fájljai BC7 + mipmap beállításúak (`aceceb1`); a `client/data/world/haelion` újraszinkronizálásakor (`sync_data.bat`) ezeket nem szabad elveszíteni (`PROJECT_STATE.md` H-002). A generált 3D-textúrák BPTC import-beállítását a `tools/set_texture_compression.py` állítja; új asset után újra kell futtatni. Terep-rétegek és UI-ikonok lossless maradnak.
- **Blender terhelés:** egyszerre egy Blender, `blender_low.bat`-tal; a teljes `build.py` hosszú futású (ne egyszerre a teszttel).
- **Tesztek és világ:** a worldgen determinisztikus ugyanazon a gépen (`meta.json` sha256); másik gépen a bájtazonosság nem garantált (`tools/worldgen/README.md`), ezért a `test_worldgen.py` regenerálás-összehasonlítása gépfüggő lehet.
- **Hőspipeline determinizmus:** a páncél-fit a hős GLB-jén múlik; hősváltozás után `armor_refit.py` és `armor_fit_check.py` kell (22/22 volt a utolsó eredmény).
- **Dev-csalás:** éles szerveren `HAELION_DEV_CHEATS` sosem lehet bekapcsolva.

## 7. Nem ellenőrzött pontok

- A `HAELION_HOST` alapértéke, az `.env.example` megléte, a `server/tests` aktuális eredménye, a kliens-tesztek teljes futtatási módja.
- A playtest #8 teljesítmény-célja ablakosan; a `PROJECT_STATE.md` néhány `[ ]` tételének (AUD-001, Requests) aktualitása.
- Futtatás nem történt (Blender, Godot, teljes tesztkészlet kihagyva).
