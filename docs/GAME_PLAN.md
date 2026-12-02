# Haelion – Game Design & Technical Plan (v0.2)

Izometrikus, high fantasy, szerver-hitelesített MMORPG. A v0.1 alapterv (felhasználó) + 30 tervezési döntés (2026-12-02). A **D-xx döntések kötelezőek**; módosítani csak a felhasználó jóváhagyásával lehet, ezt a fájlt az A session vezeti.

## 1. Alapelv
- **System-complete, content-limited MVP:** minden alaprendszer működik, a tartalom korlátozott. A későbbi fejlesztés főleg tartalombővítés.
- Fő motiváció: a karakter és a felszerelés folyamatos fejlesztése.
- A kliens és a szerver külön alkalmazás. A kliens soha nem hiteles forrás.
- Adatvezérelt működés: itemek, mobok, képességek, questek, osztályok a `shared/data/*.json` fájlokban vannak.
- Minden fontos rendszerhez tesztelési stratégia tartozik.

## 2. Döntések

### Technika
| ID | Döntés |
|---|---|
| D-01 | Fix izometrikus 3/4 kamera (korlátozott zoom). |
| D-02 | Valódi 3D: Blender 4.5 Python → GLB → Godot 3D. A páncél és a fegyver csontra csatolt, cserélhető modulként készül. |
| D-03 | Az A session viszi a szervert, az adatbázist, a protokollt és a `shared/` adatokat; a B session a Godot klienst, a UI-t, a Blender pipeline-t és az asseteket. |
| D-04 | Godot 4.x (standard build), GDScript. A pontos verziót a B session rögzíti telepítéskor. |
| D-05 | WebSocket + JSON. A codec cserélhető (később MessagePack). |
| D-06 | 20 Hz-es szerver tick. A kliens inputot küld, a saját mozgását előrejelzi és a szerver alapján korrigálja; a többi entitást ~100 ms-os késleltetéssel interpolálja. |
| D-07 | A játék szövegei csak angolul. A kód angol, a dokumentáció magyar. |
| D-20 | Bejelentkezés felhasználónévvel és jelszóval (argon2id hash), session tokennel. Egy fiókhoz több karakter tartozhat. |
| D-27 | A szerver Dockerben fut (`docker compose`), a SQLite fájl volume-on van. |

### Karakter és harc
| ID | Döntés |
|---|---|
| D-08 | 3 osztály, csak emberi faj: **Warrior** (tank, kard+pajzs), **Ranger** (DPS, íj), **Cleric** (healer, buzogány/bot). |
| D-09 | Osztályonként 2 specializáció, 10-es szinten kell választani; áganként ~8 passzív vagy módosító pont. |
| D-10 | Maximális szint: 60. |
| D-11 | Alapattribútumok: STR, DEX, INT, VIT. Szintenként automatikusan nőnek, emellett kiosztható pontok is járnak. Származtatott értékek: Attack, Defense, Crit, AtkSpeed, HP, Resist. A build újraosztása csak a fővárosban lehetséges. |
| D-16 | Irányítás: WASD; egér a célzáshoz. LMB = alaptámadás, RMB + Q/E/R/F = 5 aktív képesség (osztályonként ~8-ból választható), Space = dodge. Nincs mana/stamina, a képességek cooldown alapúak. |
| D-17 | Dodge: gurulás a mozgás irányába, ~0,3 s sérthetetlenséggel; 2 töltés, töltésenként ~4 s visszatöltés. |
| D-28 | Sebzés: `dmg = ATK × skill% × (1 − DEF/(DEF + K·lvl)) × crit × variancia`. Az értékek a JSON-ban hangolhatók. |
| D-18 | Halál: nincs XP- vagy itemvesztés, és nincs felélesztés. Dungeonban a bejáratnál, kint az utoljára meglátogatott városban éledsz újra. |

### Item és gazdaság
| ID | Döntés |
|---|---|
| D-12 | 7 slot: Weapon, Off-hand, Helmet, Chest, Gloves, Boots, Ring. *(Alapértelmezett, nem megerősített.)* |
| D-13 | Ritkasági szintek: Common, Rare, Epic és Legendary, rendre 0, 1, 2 és 3 véletlen bónuszstattal. *(Alapértelmezett, nem megerősített.)* |
| D-14 | Enhancement +10-ig, szintenként csökkenő eséllyel. Sikertelenségnél csak az anyag vész el, az item nem törik. *(Alapértelmezett, nem megerősített.)* |
| D-15 | Közvetlen, szerver-hitelesített trade ablak. A boss-unique itemek kötöttek. Nincs aukciósház. *(Alapértelmezett, nem megerősített.)* |
| D-19 | Személyes loot: mindenki a saját, külön gurított dropját látja. |
| D-23 | Crafting: receptek a fővárosban, plusz salvage (a felesleges itemből enhance-anyag lesz). Nincsenek szakmák. |
| — | Item setek bónuszokkal, folyamatosan növekvő item tierek, NPC kereskedők, egyszerű pénzrendszer. |

### Világ és tartalom
| ID | Döntés |
|---|---|
| D-21 | Az MVP-ben vannak teleportpontok (felfedezés után használhatók); hátas csak az MVP után. |
| D-22 | PvP aréna 1v1 és 3v3 módban, normalizált statokkal és ratinggel. Opcionális nyílt PvP zóna saját felszereléssel. |
| D-24 | A játék neve: **Haelion**. |
| D-29 | Exponenciális XP-görbe, ~100+ óra a 60-as szintig. `xp(n) = round(base · g^n)`, a JSON-ban hangolva. |
| D-30 | Művészeti stílus: Torchlight/WoW-szerű. Túlzó arányok, telt meleg színek, vastag formák. Részletek: `docs/ART_GUIDE.md` (B). |
| — | Party: 3 fő. Raid: 5–10 fő. A fő-, mellék- és ismételhető questek mind adatvezéreltek. |

### Folyamat
| ID | Döntés |
|---|---|
| D-25 | M1 = többjátékos mozgás és harc. |
| D-26 | Az M1-től generált modellek vannak, nem placeholderek. |

## 3. MVP tartalom
- Egy főváros (kereskedők, crafting, respec, teleport).
- Egy kezdő régió (1–20. szint), amely később több régióra bővül 60-ig.
- 3–4 mobtípus, 2 elit és legalább 1 boss.
- Egy solo és egy csoportos dungeon, egy raid encounter.
- Egy PvP aréna és egy PvP zóna.
- Minimális közösségi funkciók: chat (say/party/global), barátlista, party.

## 4. Architektúra
- **Szerver** (`server/`): moduláris monolit, Python asyncio. Modulok: `net` (WS, codec, session), `auth`, `db` (repository réteg, SQLite → PostgreSQL), `world` (régiók, AOI, tick), `combat`, `ai`, `items`, `progression`, `quests`, `party`, `pvp`, `data` (JSON betöltés és validálás). A régiók később külön folyamatokba bonthatók.
- **Kliens** (`client/`): Godot 4, GDScript. Szerkezet: `net/`, `ui/`, `world/`, `entities/`, `combat/`, `assets/generated/`.
- **Assetek** (`tools/blender/`): headless futtatás (`blender -b -P script.py`) → `client/assets/generated/*.glb`. Moduláris rendszer: egy alap humanoid rig, amelyre csatolható páncél, fegyver és sisak kerül, textúravariációkkal.
- **Protokoll:** `docs/PROTOCOL.md` (A tulajdona).
- **Kapacitás:** 20–50 egyidejű játékos szerverenként. Terheléses teszt headless bot-kliensekkel.

## 5. Mérföldkövek
| M | Tartalom |
|---|---|
| M0 | Infrastruktúra: repó, Docker, szerver- és Godot-váz, Blender pipeline-váz, protokoll v0. |
| M1 | Login, karakterlétrehozás, legalább két kliens egy pályán. WASD, egérrel célzás, alaptámadás, 1–2 képesség, dodge, 1 mobtípus AI-jal, szerveroldali sebzés, mentés. Generált humanoid és mob modell. |
| M2 | Progression és item: XP, szintlépés, attribútumok, inventory, felszerelés, loot, ritkaság, random statok, enhancement, setek. |
| M3 | Világ és PvE: főváros, kezdő régió, NPC-k, questek, crafting, solo dungeon, boss, teleport. |
| M4 | Multiplayer tartalom: party, csoportos dungeon, raid, PvP aréna és zóna, chat, barátlista, trade. |
| M5 | MVP lezárás: integráció, mentési tesztek, 50 botos terheléses teszt, optimalizálás, játszható build. |
| M6+ | Tartalombővítés: régiók 60-ig, új dungeonok, raidek és tierek. |

## 6. Nyitott pontok (nem blokkolók)
- Lore.
- A specializációs fák tartalma.
- A konkrét képességlisták.
- A régiótérkép.
- A dungeon- és bosslista.
- Az XP- és sebzési konstansok értékei.
- Az adatbázis-séma részletei.
