# Új játékos hős – összefoglaló a többi sessionnek (2026-12-09)

A `humanoid_base.glb` új, procedurálisan generált hőst kapott. A Warrior, a Ranger és a Cleric ugyanezt a modellt használja. A `git pull` után ezt kell tudni.

## Commitok a mainen

| Commit | Tartalom |
|---|---|
| `515b300` | Az új hős: generátor, GLB, review renderek, jelentés |
| `0dec1b6` | Páncél-újraillesztés az új hőshöz (páncélos session); fit check 22/22 |
| `e89e4c7` | Determinisztikus build (bármilyen szálszámon bájtazonos GLB), új eszközök, újraépített GLB |

## Ami NEM változott (az interfész)

- 26 csont, a nevek azonosak. A kliens a test zónáit a csontsúlyokból számolja, és a páncélok is csontnévre vannak kötve.
- A 4 socket (`Socket_WeaponR`, `Socket_ShieldL`, `Socket_Helmet`, `Socket_Back`) azonos pozícióval.
- A 30 animációs klip azonos névvel és képkocka-tartománnyal.
- 1 anyag, 3 db 1024²-es textúra (albedo, ORM, normal).
- Szerver, `shared/` adat és kliens kód: nem változott.

## Ami változott

- **Két mesh egy csontvázon:** `Body` és `Hair`. A kliens a pontosan `Hair` nevű node-ot elrejti, ha sisak van a karakteren.
- **Háromszögszám:** 6 888 helyett 11 985 (Body 10 085, Hair 1 900). A keret 10–12 ezer volt.
- **Csonthatás:** csúcspontonként legfeljebb 4 (korábban 2), normalizált súlyokkal.
- **Méretek:** a magasság 1,872 m, a talp alja z = 0 (korábban −0,008). A lábfej kb. 0,293 m (korábban 0,384). A lábak a csizmaperem alatt, z = 0,18-nál vannak levágva. A csizmaszár teteje 0,44/0,49.
- **Kinézet:** férfi, a 30-as évei közepén, borostás, sötétbarna, hátrafésült hullámos hajjal, mogyoróbarna szemmel. Kék tunika (#2F5D8A), barna bőr nadrág, öv csattal, tasak a jobb csípőn, formázott bőrcsizma.

## Generátor és eszközök

- **Build:** `tools/blender/characters/humanoid_base.py`. A hős saját moduljai a `tools/blender/hae/hero_*.py` fájlok (body, head, hair, hands, cloth, boots, paint, decimate).
- **Közös kód:** a `human_parts.py` csak egy `shaft` kapcsolót kapott, amely az NPC-k kimenetén nem változtat. A `humanoid.py` nem változott.
- **Determinizmus:** a build bármilyen Blender-szálszámon (`-t`) ugyanazt a GLB-t adja. A decimálás egy 1 szálon futó Blender-alfolyamatban történik.
- **Eszközök a `tools/blender/reference/` alatt:**

| Eszköz | Mire való |
|---|---|
| `hero_validate.py` | GLB-ellenőrzés, opcionálisan egy baseline GLB-hez képest; keretsértésnél hibával áll le |
| `hero_review.py` | review renderek; `--equip` páncél és fegyver felrakására, `--pose clip:frame` pózhoz; sisaknál elrejti a hajat |
| `hero_classes.py` | a Warrior, a Ranger és a Cleric T1/T2 előnézetei |
| `hero_sheets.py` | összesítő lapok |
| `hero_build.sh` | build és render egy lépésben |

- **Részletek:** a [REPORT.md](REPORT.md) fájlban, a renderek ebben a mappában vannak WebP formátumban.

## Teendők, figyelmeztetések

- **Godot:** a GLB Godotban nincs külön tesztelve. A kicsomagolt `humanoid_base_Body_*` textúrák az új GLB-vel együtt kerültek a repóba.
- **CPU:** a Blender-buildeket alacsony prioritással, `-t 4`-gyel, egyszerre csak egy példányban futtassátok. A laptop korábban összeomlott a túlterheléstől.
- **Régi előnézetek:** a `08_classes/` osztály-előnézetei és a `validation.json` még az `515b300`-as buildből készültek. A különbség csak a Body hálóban van.
- **Apró hibák:** a haj szélén enyhe lépcsőzés, a szemhéj körül néhány lágy élű lap, a szíj széle egyes szögekből lépcsős, és a pajzs egyes nézetekben eltávolodik a karaktertől.
- **Páncél:** az `e89e4c7` ellen a fit check 21/22. Csak a `chest_lich_shroud` bukik, kis mértékben: futás közben (run:14) a köpeny alja 8,7 mm-re átszúródik a combnál. Ez követő feladatként szerepel a `PROJECT_STATE.md`-ben (ARM-001).
- **NPC-k:** a repóban lévő NPC GLB-k (2026-12-04) nem egyeznek a friss buildekkel. Ez már a hős előtt is így volt.
