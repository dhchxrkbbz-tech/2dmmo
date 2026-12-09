# Haelion – Art Guide (v0.1)

Kötelező konvenciók minden generált assetre (`tools/blender/` → `client/assets/generated/`). Stílus: D-30 (Torchlight/WoW-szerű, túlzó arányok, telt meleg színek, vastag formák). A kamera fix izometrikus 3/4 (D-01), ezért a sziluett és a felülnézeti olvashatóság fontosabb a részleteknél.

## 0. Szabvány-pipeline (felhasználói döntés, 2026-12-09)

Minden új vagy átdolgozott asset a 2026-12-07–09 között készült generátorokkal és eszközökkel készül; ezek a minőségi mérce:
- hős: `hae/hero_*.py`, `characters/humanoid_base.py`;
- páncél: `hae/armor_fit.py`, `armor_kit.py`, `armor_sets.py` és a refit/fit-check/review eszközök;
- fegyver: `hae/weapon_models.py`, `hae/weapon_anims.py` (BowRig);
- természet: `hae/nature_v2.py` (külön `_leaves` mesh), `nature_ground.py`, `nature_rocks.py`;
- dungeon/portál/loot/off-hand: `hae/dungeon.py`, `dungeon_portals.py`, `loot.py`, `offhand_models.py`;
- ellenőrzés: `tools/blender/reference/` review/validate eszközei; build: `tools/blender/blender_low.bat` (egyszerre egy példány, alacsony prioritás, 4 szál).

A régi pipeline-nal készült asseteket (NPC-k, mobok, régebbi propok/kitek) érintéskor ugyanezekkel a technikákkal kell újraépíteni (organikus SDF testek, külön levél-mesh, fit → review → validate ciklus), nem a régi generátorokkal.

## 1. Mértékegység és tengelyek
- 1 Blender unit = 1 méter = 1 Godot unit. A Scene Unit Scale értéke 1.0.
- Blenderben Z-felfelé, előre a −Y irány. A glTF exporter Godotba Y-felfelé, előre −Z irányba konvertál (`export_yup=True`).
- Az origó a talpak között, a talaj szintjén (Z=0) van. Fegyvernél és kelléknél az origó a fogási vagy csatolási pont.
- Exportálás előtt minden transzformációt alkalmazni kell (location 0, rotation 0, scale 1).

## 2. Méretek
| Asset | Méret |
|---|---|
| Humanoid (játékos/NPC) | 1,85 m magas, heroikus ~7–7,5 fej magas arány (fej 0,25 m), széles váll (vállcsukló x ±0,215 m, z 1,455), keskeny derék (~0,30 m), kar 0,71 m, terpesztett láb (comb–térd–boka x = 0,11/0,155/0,20), nagy kéz és lábfej |
| Kis mob | 0,6–1,2 m |
| Közepes mob | 1,2–2,2 m |
| Elit | a mob alapméretének 1,25×-ese |
| Boss | 3–6 m |
| Egykezes kard | 1,0 m |
| Buzogány | 0,8 m |
| Íj | 1,3 m |
| Pajzs | 0,7 m átmérő |
| Ajtó | 1,2 × 2,6 m |
| Terepcsempe | 4 × 4 m, a kellékek ehhez a rácshoz igazodnak |

Ütközőformák: humanoid kapszula, r = 0,4 m, h = 1,85 m. Az ütközés a szerveren dől el, a kliensoldali kapszula csak vizuális segédlet.

## 3. Paletta
Telt, meleg, enyhén deszaturált árnyalatok. Tiszta fekete és tiszta fehér nem használható (a legsötétebb `#1E1A22`, a legvilágosabb `#F4EAD5`).

| Szerep | Szín |
|---|---|
| Bőr (3 árnyalat) | `#F1C8A0`, `#C98E63`, `#7A4E35` |
| Fém (vas/acél) | `#8A8F99`, árnyék `#4B4F5C` |
| Arany díszítés | `#D9A441` |
| Bőranyag | `#7B4A2A` |
| Szövet, alap | `#A6402F` (vörös), `#2F5D8A` (kék), `#4E7A3A` (zöld) |
| Fa | `#8B5A2B` |
| Kő | `#9C9182` |
| Fű és terep | `#6E9A3D`, `#A7B54A` |
| Warrior akcentus | `#B33A2E` |
| Ranger akcentus | `#3F7D3A` |
| Cleric akcentus | `#E0C060` |

Ritkasági színkód (UI és item-ragyogás): Common `#C8C8C8`, Rare `#3D7EDB`, Epic `#9B4FD6`, Legendary `#E08A1E`.

## 4. Anyagok és textúrák
- Kézzel festett hatás: a textúra hordozza a fényt. Albedóba sütött ambient occlusion és felülről érkező meleg fény, finom gradiens felfelé világosodva.
- Shader: Principled BSDF, Roughness 0,8–1,0, Metallic 0 (a fém is festett, nem PBR-fém). Normal map nincs. Godotban unshaded helyett a standard shader fut, az erős albedo dominál.
- Textúrák procedurálisan készülnek Blenderben, majd egy 2048-as atlaszba sütjük őket karakterenként vagy kellékcsoportonként. Méret: karakter 1024², fegyver 512², kellék 512–1024², terep 1024² csempézhető.
- Egy mesh egy anyagot használ (atlasz), a cél egy draw call / asset.
- A textúrák PNG-k, beágyazva a GLB-be.
- Opcionális körvonal: Godot oldali inverted-hull pass, Blenderben nem modellezzük.

## 4a. Minőségi szabályok (D-30, review 2026-12-02)
- **Nincs látható facettálás:** a kerek formák (sisakkupola, végtag, törzs) legalább 12–16 szegmensből állnak, auto smooth-szal. A kemény élek kis bevelt kapnak. A flat shading csak a szándékosan szögletes formákon (kő, fa él) maradhat.
- **Kézzel festett hatás a sütött albedóban:** a lapos szín és a sávos gradiens nem elég. A sütéskor rétegzve kerül bele:
  - ambient occlusion;
  - felülről érkező meleg fénygradiens;
  - élkiemelés és kopás a kiálló éleken;
  - üregsötétítés (cavity).
- **Stilizált arányok:** a végtagok elvékonyodnak (a tövüknél vastagabbak, nem egyenes csövek). A kéz és a váll nagy, a láb hosszú (lágyék z 0,82). A csizma és a vállvért erőteljes, de nem zömök; a páncélhéjak a `hae/humanoid.py` profiljait követik.
- **Nincs átlógás:** az alaptest és az ing egyik pózban sem látszhat át a páncélon. A takart testrészt el kell rejteni, vagy a páncélt kellő eltolással kell felfújni. Idle, run és attack pózban is ellenőrizni kell.
- **Az alsótest a szetthez tartozik:** nincs külön lábslot, ezért a mellvért szoknyát vagy tasseteket kap, és a nadrág színe a szetthez illeszkedik.
- **Validálás a játékbeli kamerával:** izometrikus nézetben, 12 és 30 m közötti távolságból kell képernyőképet készíteni. Ebből a távolságból a sziluett és a színfoltok számítanak, nem az arc részletei.

## 4b. Festett sütés és használtság (art upgrade P1, `hae/common.py`)
A `bake_albedo` egyetlen helyen adja minden asset festését; az asset csak a `wear` profilt választja (`WEAR`, `wear_profile`).
- **Fény:** az árnyék hideg és telített (csatornánként eltérő kitevő: R sötétedik leggyorsabban, B leglassabban), a felülnézeti fény meleg. Sima szürkítés tilos.
- **Elemenkénti variáció:** a mesh-sziget (Random Per Island) ±2% hue, ±9% saturation, ±8% value eltolást kap; ezért a kő, deszka és lemez minden darabja kicsit más.
- **Ecsetzaj:** nyújtott, alacsony kontrasztú zaj (alapérték: ±7% value); pixelzaj nincs. A zajok objektumtérben készülnek, ezért az UV-varratokon is folytonosak.
- **Élkiemelés:** keményél-maszkra (bevel normál) szűrt; fémen és aranyon erősebb, hideg-fehér felé tolódik. A pointiness-alapú cavity és élkiemelés csak keményél közelében él, így a tube-pólusokon nincs sötét folt.
- **Talaj-kontakt:** az alsó 18% (max. 0,7 m) sötétebb és koszos (`contact`).
- **Anyagtípus:** puha maszkok az alap albedóból (fém, arany, ásvány/vakolat/csont, barna szerves, szövet). Aki rozsdának, mohának vagy kifakulásnak jelenik meg, azt ez dönti el, ezért a paletta-színek (fém: kékes, alacsony telítettség) számítanak.
- **Rétegek** (sorrend: fade, stain, chips, rust, scratch, moss, dirt): maszk (AO, cavity, él, felfelé nézés, magasság) × alacsony frekvenciás zaj, küszöbölve (`patch`), lágy szélekkel. A rozsda csak fémen, az élekről és üregekből, függőleges csíkokkal; a karcolás csak sík fémen; a moha felfelé néző kövön és fán.
- **Profilok:** `t1` erős (dirt .6, rust .5, chips .6), `t2` közepes (.3/.2/.3), `unique` (variant `u`) szinte tiszta, `city` (közepes kosz, vízfolyás, korom, kevés moha), `ruin` (erős, moha .7), `wild` (fa, szikla), `loot`, `body` (humanoid), `bone` (csontváz). Felülírás: `("t1", {"contact": 0.5})`.
- **Hangolás:** a használtság a felület ~30–40%-át módosítsa; 18 m-ről a kopás foltként, nem zajként látszik. Új assetnél a `finish_static(..., wear=...)` vagy `bake_albedo(..., wear=...)` paramétert kell választani.
- **Terep:** a csempék periodikus zaja 8–12 hullámból áll (egy irányú sík hullám csíkot ad), a fűben csak izotróp, lágy foltok (`terrain.soft_dabs`) vannak, irányított vonás nincs.

## 5. Poligonkeret (háromszög)
| Asset | Keret |
|---|---|
| Humanoid alaptest | 6 000–8 000 |
| Páncél- és sisakmodul | ≤ 1 500 / db |
| Fegyver, pajzs | 300–800 |
| Mob | 3 000–6 000 |
| Boss | ≤ 15 000 |
| Kellék | 50–1 500 |
| Terepcsempe | ≤ 500 |

LOD az MVP-ben nincs. Shading: alapból flat, a lekerekített formáknál auto smooth 40°-kal.

## 6. Rig-konvenció
- Egy közös humanoid armature, a neve `Armature`. A mesh-ek bone weighttel kötődnek, vertexenként legfeljebb 4 influence-szel.
- Csontnevek (Godot SkeletonProfileHumanoid-kompatibilis): `Hips`, `Spine`, `Chest`, `UpperChest`, `Neck`, `Head`, `LeftShoulder`, `LeftUpperArm`, `LeftLowerArm`, `LeftHand`, `RightShoulder`, `RightUpperArm`, `RightLowerArm`, `RightHand`, `LeftUpperLeg`, `LeftLowerLeg`, `LeftFoot`, `LeftToes`, `RightUpperLeg`, `RightLowerLeg`, `RightFoot`, `RightToes`. Az ujjak az MVP-ben nincsenek riggelve.
- Rest pose: A-póz (karok 45°-ban lefelé).
- Csatolási pontok csontként, deform nélkül: `Socket_WeaponR` (jobb kéz, fegyver), `Socket_ShieldL` (bal alkar, pajzs vagy off-hand), `Socket_Helmet` (fej), `Socket_Back` (hát, elrakott fegyver). Godotban `BoneAttachment3D` csatlakozik rájuk.
- A páncél- és sisakmodulok ugyanarra az `Armature`-ra súlyozva, külön GLB-ben készülnek, csontváz nélkül. Betöltéskor az alap skeletonhoz kötjük őket.
- Animációk: 30 fps, NLA action-önként, exportnál külön animációként. Kötelező nevek: `idle`, `run`, `attack`, `cast`, `roll`, `hit`, `death`. A loopolók (`idle`, `run`) első és utolsó frame-je megegyezik. Root motion nincs, a mozgást a szerver adja. Hossz: `roll` 0,5 s (a sérthetetlenség 0,3 s, D-17), `attack` 0,6 s, `hit` 0,3 s.
- V-002 bővített készlet (humanoid): `walk`, `backpedal`, `strafe_left/right`, `turn_left/right`, `idle_2`, `attack_1/2/3`, `shoot`, `block`, `hit_2`, `hit_heavy`, `dodge_left/right/back`, `death_2/3`, `revive`, `sit`, `emote_wave`, `emote_cheer`; kvadruped: `walk`, `bite`, `pounce`, `howl`. Loop: walk, backpedal, strafe, idle_2, block, sit, emote. A régi nevek megmaradnak. A kliens `EntityAnim` fát épít, ha `idle`+`walk`+`run` megvan.
- Mobok saját armature-t kapnak, de ugyanazokkal az animációnevekkel (`cast` opcionális).

## 7. Fájlnevek és mappák
- Forrás: `tools/blender/<kategória>/<név>.py`, egy script egy assetet épít a közös modulra támaszkodva.
- Kimenet: `client/assets/generated/<kategória>/<név>.glb`. A kimenet build-termék, kézzel nem szerkesztjük.
- Kategóriák: `characters`, `armor`, `weapons`, `mobs`, `props`, `terrain`.
- Név: `snake_case`, angolul, a típus elöl: `humanoid_base`, `weapon_sword_iron`, `armor_chest_leather`, `helmet_plate_basic`, `mob_boar`, `prop_crate`, `terrain_grass_01`.
- Az objektumok és az anyagok neve a fájlnevet követi (`weapon_sword_iron`, `mat_weapon_sword_iron`).
- A textúravariáció utótagot kap: `_v01`, `_v02`.
- Blender cache-t és `.blend1`-et nem commitolunk.

## 4c. Finom használtság (humanoid, `hae/common.py`)
- A kopás finom, sok apró elem (karcok, élkopás, `rings`), nem nagy foltok; a test és a páncél ugyanazt a `WEAR` rendszert használja, a `u` (unique) tiszta marad.
- A glow paletta-kulcsok (`glow_*`) csak kis felületen, jelzésként használhatók.

## 8. Referenciák
- `tools/blender/reference/`: humanoid referencialap és 14 környezeti referencialap (arány- és hangulat-útmutató).
- `python tools/blender/reference/fit_check.py --n 1 --out <mappa>` (opció: `--glb`, `--sheet`, `--arms`) összeveti a `humanoid_base` sziluettjét a referencialappal (arány-ellenőrzés a humanoid módosítása után). A páncélok, a mob és a rig változtatás után újraépítendők (`build.py`).

## 4d. ART-013 szabályok (UV, méret, kő)
- UV: `common.smart_uv` csomagol (`average_islands_scale` + `pack_islands`, FRACTION margó); a build kiírja az `uv_islands=` számot. Új asset ne kerülje meg.
- Fegyver/off-hand: a builder után egységes `SCALE` (1,25–1,4×) a markolat origója körül; a pajzs vastag, külön peremmel, deszkákkal, szegecsekkel (≤ 800 tri).
- Kőfal: `architecture.courses()` (szabálytalan, eltolt sorok); egyforma magas, függőleges kőcsík tilos. Sziklák: alacsony felosztás (`sub` 1–2), facettált.
- Csontváz: a bordák ívelt csőszegmensek, nem korongok. Ground-loot: 1,3–1,6×, halomszerű forma.
- Pontszámok és hiányok: `docs/ART_UPGRADE_GUIDE.md` 1a.

## 4e. Festett + PBR hibrid (V-006, D-47; felülírja a 4. szakasz "nincs normal map / metallic 0" szabályát)
- **Pipeline:** `common.bake_albedo(..., pbr=)`, `finish_static(..., pbr=, wind=)`. `pbr="full"`: albedo + tangent-space normal (OpenGL, +Y fel) + ORM, mind `size` felbontáson; `pbr="lite"` (lomb): csak ORM, `size/2`, normal nincs; `None`: régi, teljesen festett.
- **Csomagolás:** ORM = R occlusion, G roughness, B metallic; a GLB-ben egy kép (occlusionTexture = metallicRoughnessTexture). A textúrák WebP-ként (`EXT_texture_webp`) kerülnek a GLB-be (Godot 4.7 importálja), így a 2K is ~1 MB nagyságrendű.
- **Felbontás:** fal/kapu/torony/híd/szikla-fal 2048; kő, szikla, ford, boulder 1024; fa 1024 lite; bokor/páfrány 512 lite; fű 256 (csak albedo, a shader színez); apró kellék 512–1024. Karakter/mob/fegyver egyelőre marad festett (2. fázis).
- **Festett vs. fény egyensúly:** a sütött fény a régi érték ~50%-a (`bk`=0,5): AO-erő, felülnézeti meleg-fény, hideg-árnyék kitevő és a cavity fele; a hue/érték-variáció, élkiemelés és a használtság teljes erejű. Az AO külön térképen is van (SDFGI/ambient). Cél: a valós fény (nap, SDFGI) formál, az albedó marad "festett", nem lapos.
- **Normal a magasságból:** anyagonként súlyozott procedurális height (kő: durva+finom zaj; fa: rost; szövet: szövés), mínusz cavity/élek/kopás-törések/karc, plusz moha; erősség `strength` = 4 (`bake_albedo`). Roughness: kő 0,88, fa 0,78, szövet 0,92, fém 0,42, arany 0,32; + kosz/moha/rozsda/fakulás, - kopott él és karc. Metallic: fém/arany maszk, rozsdán és koszon csökken.
- **Használtság** (tégla/fa kopás, moha, karc) egyszerre változtatja az albedót, a roughnesst és a normalt (`mk` maszkok).
- **Szél-vertex-color** (`mb.to_object(wind=(power, base_z))`, `finish_static(wind=...)`): egyetlen attribútum "Wind" -> glTF `COLOR_0` (RGBA, A=1); a "Col" nem exportálódik. R = lengési súly, `((z-base)/(zmax-base))**power` (fa power 1,6 base 0,4; bokor 1,0-1,2; fű 1,0 a penge magassága mentén); G = lobogási fázis (elemenként véletlen 0..1, a `mb.tag=(leaf, phase)` állítja, `blob/cone/tuft/frond/blade` automatikusan); B = lomb-maszk (1 lomb/levél/fű, 0 törzs/ág). A Godotban a StandardMaterial3D nem használja az albedóként (vertex_color_use_as_albedo false marad); a V-003 shader `COLOR`-ból olvassa.
- **Mintaterület-készlet (D-52), id-k:** `prop_city_wall` (4 m szakasz, 2K), `prop_city_gate` (12 m, 2K), `prop_tower_round` (2K), `prop_bridge_stone`, `prop_bridge_wood` (4 m, 2K), `prop_cliff_wall`, `prop_cliff_wall_b` (4 m, kb. 4,5 m magas, front -Y), `prop_cliff_corner`, `prop_boulder_river`, `prop_ford_stones` (4 m X mentén, gázló), `prop_rock_*`, fák/bokrok szél-colorral, `prop_grass_clump` (rövid), `prop_grass_tall` (magas). A W-002 id-i nem voltak publikálva, ezek a javasolt id-k.

## 4f. Shaderek (V-003, `client/shaders/`)
- Globális uniformok (`project.godot` `[shader_globals]`): `wind_dir` (vec2), `wind_strength` (float), `fx_quality` (int 0..2); állítás: `Wind.set_wind/set_quality`.
- **Terep (A-nak):** `terrain.gdshader` sima `ShaderMaterial` a heightfield meshre (Terrain3D addon nincs a repóban). Bemenet: `control_a` = `splat.png` (grass, dirt, rock, path), `control_b` = `splat2.png` (sand, snow); `terrain_origin`/`terrain_size` = `meta.json` `origin_m`/`size_m`; `layer_albedo/normal/orm` = 6 rétegű Texture2DArray (sorrend: grass, dirt, rock, path, sand, snow); `rock_*` triplanár a meredek lejtőn (a lejtőt a mesh normálisából veszi, ezért a mesh normálja legyen a heightmapből számolt); `layer_scale_a/b` (m/csempe).
- **Víz (A-nak):** `WaterMaterial.make(flow_dir)` a `water.json` folyó/tó mesh felszínére (felszín = terep + `water.png` mélység); a mélységet/habot a jelenet mélységtextúrájából számolja, nem a `water.png`-ből. Folyásirány: `flow_dir` folyónként, vagy `use_flow_map` + `flow_map`. Átlátszó pass, ezért az SSR nem tükröz rá (V-004 dönt).
- **Fű:** `GrassMaterial.make()` + MultiMesh (`use_custom_data`), pozíció: `GrassMaterial.positions_from_density(grass.png, ...)` + `scatter`; taposás: `set_interactors(mat, [játékos, mobok...])` (max 8).
- **Fák/bokrok:** `FoliageMaterial.apply(glb_root)` cseréli az anyagokat (textúrák megmaradnak); `FoliageMaterial.shake(node)` a rezgő bokorhoz. Effektek: `fx/world_fx.gd` (`WorldFx`: footprint/step/dust/splash/leaves).
