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
| D-08 | 3 osztály, csak emberi faj: **Warrior** (tank, kard+pajzs), **Ranger** (DPS, íj), **Mage** (mágus, varázspálca+könyv vagy kétkezes bot; korábban Cleric). |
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

### Világ és látvány (2026-12-04, a „Világ és látvány” kör döntései; a D-30-at és a D-01–D-02 régiókra vonatkozó részét pontosítják)
| ID | Döntés |
|---|---|
| D-31 | Irány: a karakter (játékos, NPC, mob) arra néz, amerre mozog. Támadásnál és castnál a cél felé fordul. Strafe mód: amíg a támadógomb nyomva van, a kurzor felé néz, és oldalazó vagy hátráló animációval mozog. |
| D-32 | Támadás indításakor rövid megállás (~150–250 ms) és fordulás a cél felé, utána a mozgás folytatható. |
| D-33 | Animációkészlet: mozgás-család (idle-variációk, séta, futás, indulás és megállás, fordulás, lejtő, úszás), harci család (fegyvertípusonként 3 ütéses kombó, képességenként saját cast vagy channel, találat-reakció, halál, újraéledés), élet-animációk (NPC-munka, ülés, emote-ok), mob-specifikus animációk. |
| D-34 | Animáció-technika: kulcsképkockák Blender-scriptből, Godotban procedurális réteggel: IK lábtámasztás a terepen, dőlés kanyarban, légzés, másodlagos mozgás, blend-tree. |
| D-35 | Folyamatos világ: egy ~1,5 × 1,5 km-es, áttöltés nélküli térkép. A főváros, a Greenvale és az Ember Wastes ennek része. |
| D-36 | Instance csak a dungeon, a raid és az aréna. |
| D-37 | A főváros fallal körülvett, nagyobb, többszintű város a világban: dombra épül, van alsó és felső városa, hídja és kapui. Belül safe zone. |
| D-38 | Szerver: egy világszimuláció chunk-ráccsal (a mostani AOI-rács bővítése). |
| D-39 | Domborzat: saját chunk-háló LOD-dal (távolságfüggő részletesség), a generátor adataiból, B terep-shaderével. A Terrain3D-t elvetettük: hivatalosan csak a Godot 4.6-ig támogatott, mi 4.7-et használunk (2026-12-04). A magasságtérképet a szerver is ismeri (mozgás, ütközés, lejtő). |
| D-40 | Víz: a sekély víz gázolható és lassít, a mély vízben úszni lehet, harc nélkül. Van híd és gázló. |
| D-41 | Lejtők: ~40°-ig járható terep, a meredekebb szikla fal. A hegyekre szerpentin ösvények vezetnek. |
| D-42 | A térkép procedurális alapból (zaj, erózió, folyómeder, utak) és kézi irányításból (leíró fájl: város, folyó, hegylánc, bejáratok) készül, Python-generátorral. |
| D-43 | Növényzet: instancolt fű széllel, ami a karakter körül elhajlik; fák és bokrok szélmozgása; interakció (rezgő bokor, hulló levél, lábnyom, por, víz-csobbanás). A lombszín régiónként a fix évszakhoz igazodik (D-45). |
| D-44 | Ütközés: minden nagyobb tárgy szilárd (fatörzs, szikla, épület, kerítés, híd, láda, hordó), a bokor lassít, a fű és a virág nem. A kliens és a szerver ugyanabból az adatból dolgozik. Testek: játékosok és mobok is blokkolnak. A kis tárgyak fizikája csak kozmetikus, a kliensen fut. |
| D-45 | Napciklus: 2 óra valós idő (~1,5 óra nappal, ~30 perc éjszaka). Az éjszaka hangulatos, de játszható: holdfény, fénykör a karakter körül, fáklyák és ablakok. Évszakok régiónként fixen. Az időjárás (eső, vihar, köd, hó, szél) csak látvány, és a szerver szinkronizálja. |
| D-46 | Célhardver: csúcsminőség, RTX 2060-tól. Globális megvilágítás (SDFGI), volumetrikus köd és fénysugarak, árnyékoló pontfények, utófeldolgozás (bloom, SSAO, napszakos színkorrekció, mélységélesség, SSR a vízen). Alacsonyabb minőségi szintek is lesznek. |
| D-47 | Anyagok: festett és PBR hibrid. Normal-, roughness- és AO-map is van, magasabb felbontással (karakter és terep 2K). Átmenetek: magasság alapú textúra-keverés, triplanár sziklafal, a domborzatba vágott, lágy szélű utak, a tárgyak tövénél dekálok és fű. Ez felülírja az `ART_GUIDE` „nincs normal map” szabályát. |
| D-48 | Tónus: középút a D-30 és a Drakensang között. Stilizált, olvasható formák, több részlet, mélyebb árnyékok, kopottság; nappal barátságos, dungeonban és éjjel komor. Inspiráció a Drakensang Online minőségi szintje (sűrű környezet, festett és normal mappelt textúrák, erős pontfények), de saját designnal, másolás nélkül. |
| D-49 | Kamera: fix izometrikus szög és zoom, ami követi a domborzatot. Ha fal takarja a karaktert, a kamera átlát rajta. |
| D-50 | Biómok az első térképen: folyóvölgy és mezők (főváros), erdős dombvidék (Greenvale, kripta), hegyvidék és tó (észak). Az Ember Wastes a térkép egyik szélén van, látható határral. |
| D-51 | A minitérkép a kör végén, a valódi terep felülnézeti renderjéből készül újra. |
| D-52 | Folyamat: előbb egy ~200 × 200 m-es mintaterület készül teljes minőségben: folyó híddal és gázlóval, domb sziklás lejtővel és szerpentinnel, városfal-részlet kapuval, fű, szél, fény, napszak, időjárás és animációk. A felhasználó jóváhagyása után ezzel a színvonallal készül a teljes térkép. A 0.1.0 ennek a körnek a végén jelenik meg (addig `v0.1.0-rc1`). |

### Kezdő sziget: óriáserdő (2026-12-14, a felhasználó 40 kérdéses körének döntései; részletek és munkamegosztás: `docs/TERV_2026-12-14.md`)
| ID | Döntés |
|---|---|
| D-53 | A ~1,5 × 1,5 km-es térkép a kezdő sziget (1–10. szint); később további szigetek követik. A D-35-öt felülírja: a főváros, a Greenvale és az Ember Wastes nem része a kezdő szigetnek. |
| D-54 | A szigeten egyetlen biom van: mérsékelt övi óriáserdő, 3 zónával (1–4, 4–7, 7–10. szint), zónánként egy kis előőrssel. Ami nem illik bele (vulkáni PvP-zóna, havas csúcsok, a hozzájuk tartozó mobok, bosszok és questek), az adatokban megmarad egy későbbi szigetnek. A D-50-et felülírja. |
| D-55 | A főváros egy 80–120 m magas fő fára épített házakból, platformokból és függőhidakból áll: talajszint és több platformszint, valódi többszintű járással (spirális rámpa, hidak egymás fölött). A kőfalas város és a házai lekerülnek a szigetről, de a repóban maradnak. A D-37-et felülírja. |
| D-56 | Erdőkép: 60–100 m-es óriásfák 6–15 m-es törzzsel, 40–80 m-enként, többnyire záródó lombbal, tisztásokkal. Kisebb fák nincsenek; a középszintet kiálló gyökerek és kidőlt rönkök adják, amelyek hídként és rámpaként járhatók. Néhány más óriásfán is van platform (őrhely, tábor, kilátó). Az óriásfák miatt a fő fa nem látszik mindenhonnan. |
| D-57 | Az aljnövényzet bokától térdig ér, nem takarja a játékost a mobok elől, és semmi sem lassít. Mértékkel világító fantasy-elemek: gombák a gyökereknél, világító virágok, néhány óriásgomba. Szélmozgás nincs. A D-43-at felülírja. |
| D-58 | Hangulat: sötétebb stílus, állandó félhomály a lombok alatt. Nincs napszak-váltás, nincs időjárás, nincs fénysugár és talajpára. Fáklyák és lámpások a városban, az utak mentén és a táborokban; a vadonban csak a világító növények adnak fényt. A D-45-öt felülírja. |
| D-59 | Új domborzat: hullámzó erdőtalaj néhány szakadékkal, sziklafalakkal és 1–2 magaslattal; patakok, egy tó és egy vízesés; körben meredek sziklafal a sziget pereme; kanyargós földutak útjelzőkkel és lámpásokkal. |
| D-60 | Tartalom: csak a meglévő állatok (megölhetők maradnak) és a meglévő, erdőbe illő mobok zónánként, táborokkal és elitekkel; egy boss a 7–10-es zónában, 10. szintre hangolva. A questek újraosztása és a környezeti hangok egy későbbi körben jönnek. |
| D-61 | Folyamat: előbb 5–6 koncept-render egyszerűsített várossal és fákkal, jóváhagyás után a város és környéke mint mintaterület, majd jóváhagyás után a sziget többi része. A látvány az első, az optimalizálás utána. A D-52-t felülírja. |
| D-63 | Harc: kijelöléses, fix fókuszú (2026-12-14). Kattintással a képernyő közepén lévő célkereszt alatti ellenfelet jelölöd ki (Tab-váltás nincs, az egér a kamerát forgatja); amíg van kijelölt célpont, a test a kamera irányába néz (oldalazás, hátrálás), és az automatikus alaptámadás a fegyver tempójában indul, amíg a célpont hatótávon belül, rálátásban és a karakter előtt van (elölről kell lennie, nem fordul magától). A képességek a kijelölt célpontra mennek, a lövedékek követik; a területi képességek a kijelölt célpont körül hatnak. Találat vagy miss: statisztika alapú, a védekező kitérése dönt (játékosnak és mobnak is van), fejleszthető, legfeljebb 30%. A dupla irányú kitérő mozdulat és minden kiléphető jelzett támadás (telegraph), a bossoké is, megszűnik. A D-31/D-32 célzási részét és a 3rd person akció-célzást (S-051–S-053, S-050 kitérés, S-055 telegraph) felülírja; a 3rd person kamera és az ugrás marad. |
| D-62 | Eredetiség: a WoW csak általános stílusirány (nagyléptékű, stilizált természet). Meglévő játék helyszínei, épületei és látványa nem másolhatók. |
| D-64 | Változatosabb sziget (2026-12-15, a D-59-et bővíti). Hangulati referencia egy erdős MMO-kezdőzóna általános jellege (D-62 szerint csak irány, elrendezés és látvány nem másolható). Erősen tagolt belső: sok domb és gerinc, 1–2 nagyobb hegy (60–100 m) sziklafalakkal, völgyek, teraszok, kilátópontok; az utak kanyarognak köztük. Vegyes erdő: völgyekben zárt lombkorona, gerinceken és sziklafalaknál nyitottabb, kilátással. Sok díszítőelem: mohás sziklák és kőtömbök, zöld-türkiz, mérsékelten világító kristálycsoportok, bokrok és kisebb növények (nem fák). Barlangok: egy tábor barlangba kerül, 1–2 kisebb kristálybarlang felfedezésre. Több kis vízesés és tavacska; egy mocsaras rész Deepwoodban (7–10), köd nélkül (D-58). |
| D-65 | Átállás és questek (2026-12-15). A végleges állapotban mindenki az óriáserdős szigeten kezd, a régi `haelion` világ visszavonásra kerül. Az eddigi karakterek csak tesztkarakterek: nem kerülnek át, a régi térképpel együtt törölhetők (nincs migráció). A sziget questjei később készülnek, sokkal kidolgozottabban a megszokottnál: a questlánc vezeti végig a játékost a térképen (zónáról zónára, helyszínről helyszínre, összefüggő történettel), nem elszórt, véletlenszerű feladatok. A régi 21 quest nem kerül át. |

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
