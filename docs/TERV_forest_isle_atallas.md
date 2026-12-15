# Terv: átállás a forest_isle kezdőrégióra

Állapot: javaslat, semmi nincs implementálva. Az átállás addig nem történik meg, amíg a felhasználó nem látta a várost.

## Kiindulási állapot

- A `forest_isle` régió már betöltődik a `Realm`-ben (`worlds`: `haelion`, `sample`, `forest_isle`), a szerveren tehát már most létezik; az átállás csak azt dönti el, hová kerül egy új karakter, és mi lesz a meglévőkkel.
- Az új karakter (`entered = 0`) kezdőrégiója be van égetve: `Realm._enter` a `CITY = "haelion"` konstansra esik vissza (`world/world.py`, `world/realm.py`), a pozíciót a régió `spawn` értéke adja. Ismeretlen vagy hiányzó régiónál ugyanez történik.
- A halál utáni újraéledés régiónkénti: `Region.respawn` (`combat/system.py`, `World.enter` 0 HP-nál). A `forest_isle` `spawn` / `respawn` értéke a `player_spawn` / `respawn_capital` POI, mindkettő biztonsági zónában.
- A mentett állapot a `characters` táblában: `region`, `pos_x`, `pos_z`, `pos_fy` (015-ös migráció), `yaw`, `entered`, `waypoints` (JSON-lista), `last_city`. A `last_city` jelenleg csak írt érték (a `Player.last_city` konstans `haelion`), újraéledésre nem hat.
- A pihenőpontok azonosítói globálisak (`Realm.waypoints`, `World._wp_ids` az összes régióból), ezért a mentett `waypoints` lista bármelyik régió azonosítóját megtartja.
- Precedens: a `013_world.sql` migráció a régióátnevezést `UPDATE characters SET region/pos_x/pos_z` utasításokkal, a pihenőpont-lista szűrésével oldotta meg.

## Új karakterek indítása

Javasolt megvalósítás (kicsi, adatvezérelt):

1. Új kulcs a játékadatban: `start_region` (például `shared/data/balance.json` `realm` blokkjában, értéke `forest_isle`), betöltéskor ellenőrizve: a régió létezik, és van `spawn` / `respawn` értéke.
2. `Realm._enter`: a `rid = CITY` helyett `rid = data.start_region` az `entered = 0` ágon és az ismeretlen régióra való visszaesésnél. A `World.enter` nem változik: a `region.spawn` már a régió saját értéke.
3. Az `Player.last_city` marad változatlan, mert semmire nem hat; az újraéledés régiónként a `Region.respawn` szerint történik, ez a `forest_capital` körzet.
4. A `forest_capital` pihenőpont (`player_spawn` + eltolás, sugár 6 m) a születési pontnál automatikusan felfedeződik (`World._travel`), tehát az új karakter az első tickben már rendelkezik pihenőponttal.
5. Visszagörgetés: a `start_region` értékét `haelion`-ra kell állítani, adatmigráció nem kell.

Ellenőrizendő az implementáció előtt (nem vizsgált terület): a kezdő küldetések és NPC-k régiókötése (`npcs.json`, `quests.json`), a kliens karakterválasztó és tutorial feltételezései a `haelion` kezdőpontról.

## Meglévő, haelionban mentett karakterek

| Változat | Leírás | Előny | Hátrány |
|---|---|---|---|
| A. Maradnak | Semmi nem változik: a mentett `region = haelion` marad, a karakter a mentett pozícióban lép be | nincs migráció, nincs adatvesztés, nincs szint-/felszerelésütközés | a régi karakterek soha nem látják a szigetet, kivéve pihenőponton át |
| B. Áthelyezés | Egyszeri SQL-migráció (016): `region = forest_isle`, `pos_x/pos_z` = `player_spawn`, `pos_fy = NULL`, a `waypoints` szűrése | egységes világ | a magas szintű karakterek az 1-10. szintű szigetre kerülnének, az `xp_mult` 0,78 és a mobszintek értelmetlenek; elveszik a haelioni pozíció, lehet, hogy dungeon-példányban álló karakter is érintett |
| C. Egyszeri teleport belépéskor | Új jelző (`migrated_isle`) és belépéskor áthelyezés a `forest_isle` kapuhoz | kontrollált, szint szerint szűrhető | új oszlop és logika a `Realm._enter`-ben, a visszaút kérdése nyitva marad |

Javaslat: **A változat**, kiegészítve azzal, hogy a `forest_isle` pihenőpontjai (`forest_capital`, `rootway_post`, `ravine_post`, `deepwood_post`) a meglévő `teleport` útvonalon is elérhetők, amint egy karakter felfedezte őket. A meglévő karakterek így önként látogathatják a szigetet; ehhez nincs migráció és nincs adatvesztés. Szint szerinti áthelyezés (B/C) csak külön döntés után jöhet szóba, kizárólag az 1-4. szintű karakterekre.

Migrációs igény A változatnál: nincs. B/C változatnál: `016_*.sql`, a `013` mintájára, `pos_fy` nullázásával (a `World._restore_deck` `fy = None` esetén a talajra teszi a karaktert), és tesztekkel (`test_persist`, `test_realm`).

## Pihenőpontok, utazás, dungeonok, aréna

- **Pihenőpontok:** a `teleport` (`Realm.teleport`) csak felfedezett pihenőpontra enged, és csak akkor, ha a karakter pihenőponton vagy biztonsági zónában áll, harcon kívül. Régióhatár átlépése a `_relocate` útján megy; a két régió között ma nincs külön kapu vagy hajó. Ha a két sziget között utazás kell, azt külön pihenőpont-párral vagy NPC-vel kell megoldani (nyitott döntés, nem része az átállásnak).
- **Dungeonok:** a három haelioni dungeon belépője a `haelion` régióban marad; az `isle_crypt` belépője a `forest_isle` `crypt_entrance` pontján áll. A `Realm._enter` a dungeonban mentett karaktert a saját régiójának portáljához teszi, ez az átállástól független.
- **Aréna:** az `arena_ring` régió független a kezdőrégiótól, az átállás nem érinti.
- **Visszagörgetés:** új karakterekre a `start_region` visszaállítása elég. A közben a szigeten létrehozott karakterek `region = forest_isle` állapota érvényes marad (a régió betöltve marad), tehát nem veszik el.

## Bevezetés sorrendje

1. A kliens-munkamenet jóváhagyja a várost (felhasználói döntés).
2. A `start_region` kulcs és a `Realm._enter` módosítása, tesztekkel: új karakter a `forest_isle` `spawn` pontján jelenik meg, `haelion`-ban mentett karakter változatlanul `haelion`-ba lép be, `start_region` `haelion`-ra állítva a régi viselkedés tér vissza.
3. Teljes tesztsorozat, majd élesítés; az A változat miatt adatmigráció nincs.

## Implementáció (2026-12-15)

- A kulcs: `shared/data/balance.json` `world.start_region` (alapérték és jelenlegi érték: `haelion`). `GameData.start_region` olvassa; `Realm._enter` az `entered = 0` ágon és az ismeretlen régióra való visszaesésnél ezt használja a `CITY` helyett. A `World.enter`, a `Region.respawn` és a pihenőpont-felfedezés változatlan: ezek régiónként a régió saját adatából dolgoznak.
- Betöltéskor ellenőrzött (`_check_start_region`): a régió betöltött, nem példány és nem `dev`, van `spawn` / `respawn` értéke. Ha a `requires_world` kapu miatt kimaradt (hiányzó `shared/world/<terrain>`), a betöltés `DataError`-ral áll meg, nincs csendes visszaesés.
- Bekapcsolás: `"start_region": "forest_isle"`; visszagörgetés: `"haelion"`. Adatmigráció nincs, a meglévő karakterek mentett régiója marad (A változat). Tesztek: `server/tests/test_start_region.py`.
- Nyitott pontok, megállapítások: (1) mind a 21 küldetés `haelion`-beli NPC-nél (`elder_maren`, `scout_tavian`, `warden_corvin`, `sister_aldara`) kezdődik, a szigeten nincs `quest_giver` NPC: a szigeti kezdőnek nincs küldetése, amíg a szigetre nem készül tartalom. (2) A `shared/data/tips.json` tippjei régiófüggetlenek, a kezdő tippek a kezelést írják le, nem a várost. (3) Oktató van a szigeten (`isle_trainer_capital`), kereskedő és kovács is. (4) A két sziget között nincs utazás: a pihenőpont-teleport csak felfedezett pontra működik, a szigeti starter haelion pontot nem ismer, és fordítva. (5) A `last_city` továbbra is konstans `haelion`, semmire nem hat.
