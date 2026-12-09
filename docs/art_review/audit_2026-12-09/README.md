# Haelion művészeti audit – 2026-12-09

Ez a dokumentum felsorolja, mely assetek és animációk néznek ki még rosszul a hős-pipeline minőségéhez (új hős, `nature_v2` fák, településkit, `weapon_models`, `armor_sets`) képest. A cél, hogy a művészeti session (B) ebből dolgozhasson. Csak olvasás történt: kód és asset nem módosult, commit nem készült.

## Módszer

- Leltár: `client/assets/generated/` mind a 198 GLB-je; a generátor a `tools/blender/<kategória>/<név>.py` és az általa importált `tools/blender/hae/*.py` modul alapján, a dátum a GLB utolsó git-commitja.
- Besorolás: az **új** generátor a hős-pipeline (`hero_*`, `armor_sets`, `weapon_models`, `offhand_models`, `nature_v2`, `nature_ground`, `nature_rocks`, `dungeon*`, `loot`, `settlement_*`); a **régi** a `nature.py`, `npc.py`, `humanoid.py`, `quadruped.py`, `weapons.py`, `terrain.py` és társaik. A `capital.py` és a `needs.py` gyártmányait a kinézet alapján értékeltem (jó minőségű, a településkithez közeli).
- Használat: `shared/world/haelion/objects.json` (40 487 objektum), `shared/data/mobs.json`, `shared/data/npcs.json`, `shared/data/regions/haelion.json`; a kliens oldali tartalék-klipek: `client/entities/entity_view.gd`, `client/entities/entity_anim.gd`.
- Képek: egy Blender-folyamat (`blender_low.bat`, 4 szál, EEVEE, 256 px ill. 320-400 px csempék, ortografikus 3/4 nézet, nyugalmi póz); animációkhoz 7 képkocka oldalnézetből klipenként. A renderelő szkript a session scratch-mappájában van, nem a repóban.
- Besorolás: **OK** (a mércéhez közeli), **Gyenge** (használható, de elmarad), **Rossz** (azonnal újraépítendő).

## Összegzés

- Statikus assetek (198): **OK 159**, **Gyenge 38**, **Rossz 1**.
- Animációs tételek (csoportosítva, 27 sor): **OK 5**, **Gyenge 16**, **Rossz 4**, nem értékelt 2. Hiányzó, de használt klip: 3 Rossz/Gyenge (`swim`, harcos `pounce`, íj-hordás).
- A **PLAYTEST #7 (tölgy és bokor) már kész**: a `prop_tree_oak`, `prop_tree_oak_02`, `prop_bush_green`, `prop_bush_green_02` a 35554c2 committól `nature_v2`/`nature_ground` alapú (12-09). A kinézetük OK, a tónusuk kissé sötét és hideg.
- Az összes páncél, fegyver (a `offhand_shield_t1` kivételével), dungeon-prop, településkit és szikla az új pipeline-ból jön és OK. A fennmaradó rossz nagy része **karakter (NPC, mob, boss)**, **mozgás (séta, futás, kitérés, íj)**, **talaj-csempe** és néhány **mező/lávarepedés** modul.
- A hős teste új, de a **klipjei a régi, szinuszos pózkészlet** (azonos névvel és időzítéssel megtartva a VALTOZASOK.md szerint); ezért a legrosszabb látható elem most a hős mozgása.

### Szúrópróbás ellenőrzés (A session)

A `sheet_07_mobok_bossok_nagy.jpg`, a `anim_hero_locomotion.jpg` és a `sheet_02_nature_novenyzet.jpg` kép ellenőrzése után három eltérés van az alábbi értékelésektől:

- **Mobok és bossok:** a teljes humanoid mob- és bosskészlet (bandita, kultista, csontváz, grave knight, ashen cinder, drowned warlord, whisper lich) a régi, szögletes bábutestre épül, és az új hőshöz mérve Rossz. Nem csak az `boss_ashen_colossus` érintett. A 7., 9. és 10. tételt egy csomagban érdemes újraépíteni a hero_* testtel.
- **Séta és futás:** a `walk` közben a karok alig mozdulnak, a `run` lépéshossza túlzott, és nincs repülési fázis. Ez megerősíti a Rossz minősítést.
- **Fűcsomók:** a `prop_grass_clump` és a `prop_grass_tall` bíbor és rózsaszín tónusú. Ha a jövőben elhelyezésre kerülnek, színkorrekció kell.

## Prioritási lista (láthatóság × rosszaság)

| # | Tétel | Miért ez a sorrend | Újraépítési út |
|---|---|---|---|
| 1 | hős `walk` + `run` klipek | minden játékos minden pillanatban; Rossz | CC0 mocap retarget (PLAYTEST #2) |
| 2 | `swim` klip hiánya (futás ×0,7 tartalék) | minden vízi átkelés; Rossz | CC0 úszás-mocap |
| 3 | `shoot` klip + íj-tartás | minden ranger támadás; Rossz | weapon_anims.py + hordási póz (PLAYTEST #3) |
| 4 | `roll` és `dodge_*`, harcos `pounce` hiánya | minden kitérés; Rossz | osztályonkénti kitérés (PLAYTEST #11) |
| 5 | `prop_field_wheat` (2183) és `prop_field_cabbage` (1924) | a legnagyobb darabszámú Gyenge prop; a farmok mindenhol | nature_ground mező-modul |
| 6 | `terrain_grass_01/02`, `terrain_dirt*`, `terrain_path_01` | az egész világ talaja; homályos 1024 px (PLAYTEST #6) | terrain_layers.py, 2048 px, nature_v2-höz illő |
| 7 | `mob_bandit_cutthroat` + humanoid mob-testek (`npc.py`/`mob_outfits.py`) | a leggyakoribb ellenfél; bábuszerű | hero_* test + hero_cloth/armor_kit |
| 8 | `mob_forest_wolf` + quadruped járás/futás | farkas-tábor, éjjeli falkák; Gyenge | animal_parts + új járásciklus |
| 9 | `boss_ashen_colossus` | boss; formátlan gömb-vállak; Rossz | hero_body arányú óriás |
| 10 | 5 NPC modell (`npc.py`) | a városok lakói, naponta látott; T-póz bábu | hero_* alapú testek + ruha |
| 11 | `prop_lava_crack_01/02` (237 példány) | vulkáni zóna, lapos négyzet látszik | nature_rocks decal/alfa-szél |
| 12 | `prop_rock_mossy_cluster` (107) | régi neonzöld; zónákban sok | nature_rocks mohás sziklák |
| 13 | `prop_tree_pine_snow_01/02` (132) | lila-kék tónus, korong, hó nélküli talaj (PLAYTEST #9) | nature_v2 fenyő, színek, korong nélkül |
| 14 | `backpedal`, `strafe_*`, `attack*` klipek | harc közben mindig; Gyenge | mocap/weapon_anims.py |
| 15 | `mob_animal_boar/rabbit`, quad `death/howl/pounce` klipek | élő világ, vadállatok; Gyenge | animal_parts + állatonkénti klipek |
| 16 | `material_raw_hide`, `material_wolf_pelt`, `offhand_shield_t1` | loot-ikonok és viselt pajzs; Gyenge | loot.py, offhand_models.py |
| 17 | `prop_statue_fountain`, `prop_bollard`, `prop_bastion_water`, `prop_ash_pile` | kevés példány; Gyenge | settlement_kit, dungeon.py, nature_rocks |
| 18 | `prop_grass_clump`, `prop_grass_tall` | nincs elhelyezve a világban (0 példány); alacsony | nature_ground fű |

## Animációk

A hős (`humanoid_base.glb`), a mobok, a bossok és az NPC-k mind ugyanazt a 30-31 klipet használják (azonos hossz, 78 csatorna); a négylábúak (farkas, vaddisznó, szarvas, nyúl) ugyanazt a 9 klipet. Egyik klipnél sincs valódi gyökérmozgás: csak a `Hips` csont mozog (legfeljebb 0,8 m a `pounce` és a halál alatt), a kliens mozgatja a testet. A generátor: `tools/blender/hae/humanoid.py` (alapklipek), `anim_extra.py` (30 klipes kiegészítés), `quadruped.py` (négylábúak), `weapon_anims.py` (fegyverklip-könyvtár).

| Klip | Váz | Generátor | Hossz | Root | Értékelés | Ok | Javítási út | Kép |
|---|---|---|---|---|---|---|---|---|
| walk | hős/humanoid | anim_extra.py `walk` (16 kulcs, szinusz) | 1,07 s | Hips ±0,04 m | Rossz | merev térd, alig lendülő kar, nincs sarok-talp átgördülés; robotszerű (PLAYTEST #2) | CC0 mocap retarget a hős 26 csontjára; vagy `weapon_anims.py` stílusú kézi kulcsolás | [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg) |
| run | hős/humanoid | humanoid.py `run` | 0,80 s | Hips ±0,08 m | Rossz | ollószerű lépés, nincs repülő fázis, a kar alig mozog, az irány-döntés hiányzik; a sprint is ez (8 m/s) | CC0 mocap futás retarget | [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg) |
| backpedal | hős | anim_extra.py (walk fordítva) | 1,07 s | Hips ±0,04 m | Gyenge | a séta tükörképe, a lábfej nem követi a mozgásirányt | mocap hátrafelé séta | [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg) |
| strafe_left / strafe_right | hős | anim_extra.py `strafe` | 1,07 s | Hips ±0,02 m | Gyenge | csak az egyik láb dolgozik, csoszogás, felsőtest mozdulatlan | mocap oldalazás | [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg) |
| turn_left / turn_right | hős | anim_extra.py | 0,80 s | nincs | Gyenge | alig látható lábcsere | mocap helybeni fordulás | [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg) |
| idle / idle_2 | hős | humanoid.py / anim_extra.py `look` | 2,0 / 4,0 s | Hips ±0,03 m | OK | finom légzés, elfogadható; kevés változatosság | - | [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg) |
| attack / attack_1 | hős | humanoid.py | 0,60 s | Hips ±0,14 m | Gyenge | egyenes kar-csapás, a test nem követi, a láb kilépése merev | weapon_anims.py szintű fegyveres kulcsolás | [anim_hero_combat.jpg](anim_hero_combat.jpg) |
| attack_2 / attack_3 | hős | anim_extra.py | 0,70 / 0,90 s | Hips ±0,12 / 0,20 m | Gyenge | a hátraütés és a lecsapás pózai olvashatók, de az átmenet szögletes | weapon_anims.py | [anim_hero_combat.jpg](anim_hero_combat.jpg) |
| shoot | hős | anim_extra.py | 1,00 s | Hips ±0,03 m | Rossz | az egyik kar egyenesen kinyújtva, nincs húzás és ellenkar; a fegyver-markolat nem illik (PLAYTEST #3) | `weapon_anims.py` bow_draw/hold/release + saját tartás- és lövésklip | [anim_hero_combat.jpg](anim_hero_combat.jpg) |
| cast | hős | humanoid.py | 0,80 s | Hips ±0,08 m | Gyenge | karemelés, de nincs lendület és nincs lábmunka | weapon_anims.py `cast_staff` mintájára | [anim_hero_combat.jpg](anim_hero_combat.jpg) |
| block | hős | anim_extra.py | 2,0 s | nincs | Gyenge | az egyik kar az arc elé merev, a pajzs nem vesz részt | weapon_anims.py `shield_bash` családból | [anim_hero_combat.jpg](anim_hero_combat.jpg) |
| hit / hit_2 / hit_heavy | hős | humanoid.py / anim_extra.py | 0,3 / 0,3 / 0,7 s | Hips 0,07-0,20 m | OK | rövid, olvasható hátrarándulás; a hit_heavy jó | - | [anim_hero_combat.jpg](anim_hero_combat.jpg) |
| roll | hős | humanoid.py `roll` | 0,50 s | Hips ±0,38 m | Rossz | helyben pörgő labda, nincs előre haladás, akad (PLAYTEST #4, #11) | mocap bukfenc vagy kulcsolt roll root-eltolással | [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg) |
| dodge_left / dodge_right / dodge_back | hős | anim_extra.py | 0,50 s | Hips ±0,26 m | Gyenge | guggoló helybeni ugrás, az irány nem látszik | mocap kitérés | [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg) |
| death / death_2 / death_3 | hős | humanoid.py / anim_extra.py | 1,2-1,6 s | Hips ±0,80 m | Gyenge | deszkamerev elesés, nincs súlyérzet; a death_3 furcsán összegörnyed | mocap vagy ragdoll-szerű kulcsolás | [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg) |
| revive | hős | anim_extra.py | 1,27 s | Hips ±0,80 m | OK | fordított halál, használható | - | [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg) |
| sit | hős | anim_extra.py | 2,0 s | nincs | OK | olvasható ülés | - | [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg) |
| emote_wave / emote_cheer | hős | anim_extra.py | 2,0 s | nincs / ±0,05 | Gyenge | egyenes, merev kar felfelé | mocap emote | [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg) |
| humanoid mob/NPC klipkészlet (30-31 klip) | mob humanoidok, bossok, NPC | ugyanaz a `humanoid.animate` + `anim_extra`; azonos hosszak és csatornák | mint a hős | mint a hős | Gyenge | a hős klipjei másolva, egyedi mozgás (csoszogó csontváz, nehéz boss) nincs; a `talk` klip csak a mobokon és NPC-ken van | mob-specifikus járás/támadás-variáns a hero-klipekből | [anim_mob_skeleton.jpg](anim_mob_skeleton.jpg), [anim_mob_bandit.jpg](anim_mob_bandit.jpg), [anim_npc_guard.jpg](anim_npc_guard.jpg), [anim_boss_colossus.jpg](anim_boss_colossus.jpg) |
| anims_weapons (attack_sword, attack_mace, attack_bow, cast_staff, shield_bash, cleave, piercing_shot, arrow_rain, smite, heal_circle) | hős (animáció-könyvtár) | weapon_anims.py, kulcsolt pózok | 0,5-1,1 s | Hips ±0,03-0,18 m | Nem értékelt | a GLB csak animáció, mesh nélkül; a hős-csontvázra kell húzni, a felvétel nem készült | - | nincs |
| quadruped idle | farkas, vaddisznó, szarvas, nyúl | quadruped.py `animate` | 2,0 s | nincs | OK | finom lélegzés | - | [anim_quad_wolf.jpg](anim_quad_wolf.jpg) |
| quadruped walk / run | ugyanaz | quadruped.py | 1,07 / 0,80 s | Hips ±0,03 / ±0,09 m | Gyenge | ollózó, ízületi törésekkel; a futás alig különbözik a sétától, nincs repülő fázis | animal_parts-hoz hangolt, valódi négylábú járásciklus | [anim_quad_wolf.jpg](anim_quad_wolf.jpg) |
| quadruped attack / bite | ugyanaz | quadruped.py | 0,60 s | Hips ±0,40 m | Gyenge | a fej lecsap, de a harapás nem olvasható | - | [anim_quad_wolf.jpg](anim_quad_wolf.jpg) |
| quadruped pounce | ugyanaz | quadruped.py | 0,90 s | Hips ±0,80 m | Gyenge | 0,8 m-es gyökér-ugrás, a test kisebb az átmeneteknél; szarvasnál és nyúlnál értelmetlen | csak farkasnak, a többinek külön | [anim_quad_wolf.jpg](anim_quad_wolf.jpg) |
| quadruped howl | ugyanaz | quadruped.py | 2,0 s | Hips ±0,03 m | Gyenge | a szarvas, nyúl és vaddisznó is üvölt (ugyanaz a klip) | állatonkénti tartalék-klip | [anim_quad_wolf.jpg](anim_quad_wolf.jpg) |
| quadruped hit / death | ugyanaz | quadruped.py | 0,3 / 1,2 s | Hips ±0,12 / ±0,43 m | Gyenge | a hit OK; a death hanyatt-homlok átfordul, szőnyegszerű | kulcsolt oldalra dőlés | [anim_quad_wolf.jpg](anim_quad_wolf.jpg) |
| bow_draw / bow_hold / bow_release | íj (fegyver GLB) | weapon_models.py | 0,6 / 1,0 / 0,4 s | csak húr | Nem értékelt | csak a húrt animálja; a testi lövésklip (`shoot`) Rossz | a hős felsőtest-klipjével együtt kell újraépíteni | [anim_bow_t1.jpg](anim_bow_t1.jpg) |

### Hiányzó klipek, amelyeket a kliens használ

| Klip | Állapot és tartalék | Értékelés | Javítási út |
|---|---|---|---|
| swim | nincs; a kliens `run` ×0,7-et játszik (`client/entities/entity_view.gd:538`, a swim-állapotban a fegyver el van rejtve) | Rossz | CC0 mocap úszás |
| sprint | külön klip nincs, a `run` a sprint (`entity_anim.gd:8` RUN_SPEED 8 m/s) | Gyenge | külön sprint-klip a futáshoz képest |
| pounce (humanoid) | a harcos kitérése `pounce` (`entity_anim.gd:111`), de a hős-GLB-ben nincs; helyette `roll` | Rossz | harcos ugrás-kitérés klip |
| blink/teleport (cleric dodge) | a kitérés `cast` (`entity_anim.gd:111`), nincs blink klip | Gyenge | blink klip + részecske |
| bow_carry (íj hordása) | nincs hordási póz; a `GRIP_FOR_TYPE.bow` csak a teljes húzásra van hangolva (`entity_view.gd:30`) | Gyenge | külön hordási transzform és tartás |
| talk (hős) | humanoid_base-ben nincs, a mobokban és NPC-ken van | OK | - |
| jump / land, harvest, mount, interact | nincs klip, még nem használt | OK | később |

Megjegyzés: a `deer`, `boar`, `rabbit` klipkészletét ugyanaz a `quadruped.py` adja, mint a farkasét; ezek csíkjai elkészültek (`anim_quad_deer.jpg`, `anim_quad_boar.jpg`, `anim_quad_rabbit.jpg`), de részletesen csak a farkasét néztem át, a többire a farkas megállapításait vetítettem.

## Képek

Contact sheetek (3/4 nézet, nyugalmi póz): [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg), [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg), [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg), [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg), [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg), [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg), [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg), [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg), [sheet_07b_allatok_nagy.jpg](sheet_07b_allatok_nagy.jpg), [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg), [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg), [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg), [sheet_12_pancel.jpg](sheet_12_pancel.jpg), [sheet_13_terep.jpg](sheet_13_terep.jpg).

Animáció-csíkok (oldalnézet, 7 kocka): [anim_hero_locomotion.jpg](anim_hero_locomotion.jpg), [anim_hero_combat.jpg](anim_hero_combat.jpg), [anim_hero_dodge_death_misc.jpg](anim_hero_dodge_death_misc.jpg), [anim_mob_skeleton.jpg](anim_mob_skeleton.jpg), [anim_mob_bandit.jpg](anim_mob_bandit.jpg), [anim_npc_guard.jpg](anim_npc_guard.jpg), [anim_boss_colossus.jpg](anim_boss_colossus.jpg), [anim_quad_wolf.jpg](anim_quad_wolf.jpg), [anim_quad_boar.jpg](anim_quad_boar.jpg), [anim_quad_deer.jpg](anim_quad_deer.jpg), [anim_quad_rabbit.jpg](anim_quad_rabbit.jpg), [anim_bow_t1.jpg](anim_bow_t1.jpg).

A `sheet_06_npc.jpg`, `sheet_07_mobok_bossok.jpg` és `sheet_07b_allatok.jpg` a kis (256 px) változat; a `_nagy` változatok jobban olvashatók.

## Statikus assetek (mind a 198)

Oszlopok: asset, kategória, generátor (új/régi), GLB dátuma, használat (példányszám az `objects.json`-ban, ill. mob/NPC/tárgy), értékelés, ok, javítási út, kép. A generátor-modul az importált `hae/` modulokból következik. Az üres ok azt jelenti: a mércéhez közeli, nincs észrevétel.

| Asset | Kat. | Gen. | Dátum | Használat | Ért. | Ok | Újraépítés | Kép |
|---|---|---|---|---|---|---|---|---|
| mobs/boss_ashen_colossus | mobs | régi (boss_outfits,npc) | 2026-12-04 | boss (1 példány) | Rossz | formátlan gömb-vállak, nincs sziluett, kicsi fej; a boss, a legnagyobb figyelem | hero_body arányú óriás + armor_kit/boss kit | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| props/prop_field_wheat | props | régi (capital) | 2026-12-09 | 2183 példány | Gyenge | fekete alaplap, ritka vékony szálak, a 2183 példány tömegben is üres | nature_ground gabonamező, talajszínű alap | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_field_cabbage | props | régi (capital) | 2026-12-09 | 1924 példány | Gyenge | lapos zöld korongok barna lapon, nem káposzta | nature_ground növényes mező-modul (káposztafej, levelek) | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_lava_crack_01 | props | régi (nature_rocks as n) | 2026-12-08 | 124 példány | Gyenge | lapos négyzet piros-narancs háttérrel, a négyzet széle látszik | nature_rocks lávarepedés decal-szerű, alfa széllel | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_lava_crack_02 | props | régi (nature_rocks as n) | 2026-12-08 | 113 példány | Gyenge | lapos négyzet piros-narancs háttérrel, a négyzet széle látszik | nature_rocks lávarepedés decal-szerű, alfa széllel | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_rock_mossy_cluster | props | régi (nature as n) | 2026-12-04 | 107 példány | Gyenge | régi nature.py: neonzöld moha, lapos árnyalás, nem illik a nature_rocks kövekhez | nature_rocks mohás szikla-variáns | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_tree_pine_snow_02 | props | régi (nature_v2 as n) | 2026-12-08 | 69 példány | Gyenge | lila-kék színtónus, sötét lapos talpkorong, a hó nem olvasható hónak; hó nélküli talajra is kerül (PLAYTEST #9) | nature_v2 fenyő hó-paraméterrel, színek újrahangolása, korong nélkül | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_pine_snow_01 | props | régi (nature_v2 as n) | 2026-12-08 | 63 példány | Gyenge | lila-kék színtónus, sötét lapos talpkorong, a hó nem olvasható hónak; hó nélküli talajra is kerül (PLAYTEST #9) | nature_v2 fenyő hó-paraméterrel, színek újrahangolása, korong nélkül | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_ash_pile | props | régi (nature_rocks as n) | 2026-12-08 | 59 példány | Gyenge | lapos, sima korong izzó pöttyökkel, nincs szilárd forma | nature_rocks hamu/salak halom | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_bollard | props | régi (capital) | 2026-12-09 | 7 példány | Gyenge | túlméretezett, gumiszerű test, a stílus nem illik a települési kithez | settlement_town / settlement_kit közlekedő-oszlop | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| mobs/mob_forest_wolf | mobs | régi (common as c,quadruped as q) | 2026-12-04 | 5 mob-típus alap (farkas), tábor-sablonok | Gyenge | régi quadruped.py: tüskés sörény-kocka, gömbízületes láb, torz fej | animal_parts alapú farkas | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| props/prop_statue_fountain | props | régi (needs) | 2026-12-09 | 1 példány | Gyenge | a szobor nyers tömb, nincs arc és redő; a medence sima | settlement_kit szoborkészlet és kút | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| mobs/boss_drowned_warlord | mobs | régi (boss_outfits,npc) | 2026-12-04 | boss (1 példány) | Gyenge | gömb-váll, babaszerű arányok, T-póz | hero_* alapú test + armor_kit | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/boss_whisper_lich | mobs | régi (boss_outfits,npc) | 2026-12-04 | boss (1 példány) | Gyenge | merev köpeny-test, T-póz, babaarc | hero_* test + hero_cloth köpeny | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/mob_animal_boar | mobs | közbülső (animal_parts, 12-09) (animal_parts as ap,common as c) | 2026-12-09 | mobs.json | Gyenge | blokkos test, rövid merev lábak, az animáció a farkasé | animal_parts + saját quadruped-klipek | [sheet_07b_allatok_nagy.jpg](sheet_07b_allatok_nagy.jpg) |
| mobs/mob_animal_rabbit | mobs | közbülső (animal_parts, 12-09) (animal_parts as ap,common as c) | 2026-12-09 | mobs.json | Gyenge | apró, lapos tónus, merev lábak, az animáció a farkasé | animal_parts + saját ugró klip | [sheet_07b_allatok_nagy.jpg](sheet_07b_allatok_nagy.jpg) |
| mobs/mob_ashen_cinder | mobs | régi (mob_outfits,npc) | 2026-12-04 | mobs.json | Gyenge | sima fekete bábu, kevés részlet | hero_* test + égő mintázat (hero_paint) | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/mob_bandit_chieftain | mobs | régi (mob_outfits,npc) | 2026-12-04 | mobs.json | Gyenge | gömb-váll tüskékkel, műanyagos anyag, T-póz | hero_* test + armor_kit | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/mob_bandit_cutthroat | mobs | régi (mob_outfits,npc) | 2026-12-04 | mobok közt a leggyakoribb (6 mobs.json bejegyzés) | Gyenge | bábuarány, műanyagos anyag, kis fej; a leggyakoribb humanoid mob | hero_body/hero_head + hero_cloth ruha | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/mob_cultist_acolyte | mobs | régi (mob_outfits,npc) | 2026-12-04 | mobs.json | Gyenge | merev ruhatest, babaarc | hero_* test + hero_cloth csuha | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/mob_grave_knight | mobs | régi (mob_outfits,npc) | 2026-12-04 | mobs.json | Gyenge | gömb-váll és sisak, műanyagos fém | hero_* test + armor_sets nehézpáncél | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| mobs/mob_skeleton_warrior | mobs | régi (common as c,humanoid as h) | 2026-12-04 | mob + tábor | Gyenge | vastag, sima csontok, tárgyszerű kezek; az animáció a hős merev klipje | hero_body csontváz-változat (koponya, bordák) | [sheet_07_mobok_bossok_nagy.jpg](sheet_07_mobok_bossok_nagy.jpg) |
| npcs/npc_blacksmith | npcs | régi (npc) | 2026-12-04 | NPC (7 bejegyzés, 5 modell) | Gyenge | régi npc.py bábutest: T-póz, műanyag arc és kéz, nincs hajlat; a hős új testéhez képest elmarad | hero_body/head/hair/hands + hero_cloth ruha, saját arc-variáció | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| npcs/npc_elder | npcs | régi (npc) | 2026-12-04 | NPC (7 bejegyzés, 5 modell) | Gyenge | régi npc.py bábutest: T-póz, műanyag arc és kéz, nincs hajlat; a hős új testéhez képest elmarad | hero_body/head/hair/hands + hero_cloth ruha, saját arc-variáció | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| npcs/npc_guard | npcs | régi (npc) | 2026-12-04 | NPC (7 bejegyzés, 5 modell) | Gyenge | régi npc.py: bábutest, T-póz, de a páncél olvasható | hero_* test + armor_sets őrpáncél | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| npcs/npc_mage | npcs | régi (npc) | 2026-12-04 | NPC (7 bejegyzés, 5 modell) | Gyenge | régi npc.py bábutest: T-póz, műanyag arc és kéz, nincs hajlat; a hős új testéhez képest elmarad | hero_body/head/hair/hands + hero_cloth ruha, saját arc-variáció | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| npcs/npc_merchant | npcs | régi (npc) | 2026-12-04 | NPC (7 bejegyzés, 5 modell) | Gyenge | régi npc.py bábutest: T-póz, műanyag arc és kéz, nincs hajlat; a hős új testéhez képest elmarad | hero_body/head/hair/hands + hero_cloth ruha, saját arc-variáció | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| props/material_raw_hide | props | új (loot) | 2026-12-09 | loot / ikon | Gyenge | teknősszerű lapos forma, nem olvasható prémnek | loot.py prém/bőr minta redőkkel | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/material_wolf_pelt | props | új (loot) | 2026-12-08 | loot / ikon | Gyenge | teknősszerű lapos forma, nem olvasható prémnek | loot.py prém/bőr minta redőkkel | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/prop_bastion_water | props | régi (dungeon as d) | 2026-12-08 |  | Gyenge | lapos kék ellipszis, nincs mélység és part | dungeon.py víz-medence parti kövekkel | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_grass_clump | props | régi (nature_ground as n) | 2026-12-08 |  | Gyenge | kevés, sima pengék, bordó-zöld átmenet, a nature_v2 gyephez képest üres | nature_ground fűcsomó/gyep kártyás generátora | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_grass_tall | props | régi (nature_ground as n) | 2026-12-08 |  | Gyenge | kevés, sima pengék, bordó-zöld átmenet, a nature_v2 gyephez képest üres | nature_ground fűcsomó/gyep kártyás generátora | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| terrain/terrain_arena_sand_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | Gyenge | régi terrain.py 1024 px csempe: homályos, kevés részlet (PLAYTEST #6) | terrain_layers.py / nature_ground-hoz illő 2048 px rétegek | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_dirt_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | Gyenge | régi terrain.py 1024 px csempe: homályos, kevés részlet (PLAYTEST #6) | terrain_layers.py / nature_ground-hoz illő 2048 px rétegek | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_dirt_road_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | Gyenge | régi terrain.py 1024 px csempe: homályos, kevés részlet (PLAYTEST #6) | terrain_layers.py / nature_ground-hoz illő 2048 px rétegek | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_grass_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | Gyenge | régi terrain.py 1024 px csempe: homályos, kevés részlet (PLAYTEST #6) | terrain_layers.py / nature_ground-hoz illő 2048 px rétegek | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_grass_02 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | Gyenge | régi terrain.py 1024 px csempe: homályos, kevés részlet (PLAYTEST #6) | terrain_layers.py / nature_ground-hoz illő 2048 px rétegek | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_path_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | Gyenge | régi terrain.py 1024 px csempe: homályos, kevés részlet (PLAYTEST #6) | terrain_layers.py / nature_ground-hoz illő 2048 px rétegek | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| weapons/offhand_shield_t1 | weapons | régi (weapons) | 2026-12-04 | viselet (tárgy) | Gyenge | régi weapons.py: lapos korong, nincs kidolgozás; a t2 már offhand_models | offhand_models.py t1 pajzs | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| props/prop_fern | props | régi (nature_ground as n) | 2026-12-08 | 4790 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_tree_pine_02 | props | régi (nature_v2 as n) | 2026-12-08 | 2883 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_pine_01 | props | régi (nature_v2 as n) | 2026-12-08 | 2851 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_bush_green | props | régi (nature_ground as n) | 2026-12-09 | 2502 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_tree_oak | props | régi (nature_v2 as n) | 2026-12-09 | 2208 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_birch_02 | props | régi (nature_v2 as n) | 2026-12-08 | 2101 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_birch_01 | props | régi (nature_v2 as n) | 2026-12-08 | 2045 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_oak_02 | props | régi (nature_v2 as n) | 2026-12-09 | 2013 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_fence_field | props | régi (capital) | 2026-12-09 | 1873 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_cliff_wall_b | props | régi (nature_rocks as n) | 2026-12-08 | 1568 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_cliff_wall | props | régi (nature_rocks as n) | 2026-12-08 | 1439 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_flowers_white | props | régi (nature_ground as n) | 2026-12-08 | 947 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_flowers_yellow | props | régi (nature_ground as n) | 2026-12-08 | 941 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_bush_green_02 | props | régi (nature_ground as n) | 2026-12-09 | 843 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_bush_berry | props | régi (nature_ground as n) | 2026-12-08 | 790 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_rock_medium | props | régi (nature_rocks as n) | 2026-12-08 | 693 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_rock_large | props | régi (nature_rocks as n) | 2026-12-08 | 669 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_flowers_purple | props | régi (nature_ground as n) | 2026-12-08 | 527 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_rock_spire | props | régi (nature_rocks as n) | 2026-12-08 | 468 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_rock_small | props | régi (nature_rocks as n) | 2026-12-08 | 400 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_mushroom_brown | props | régi (nature_ground as n) | 2026-12-08 | 367 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_mushroom_red | props | régi (nature_ground as n) | 2026-12-08 | 341 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_rock_volcanic_large | props | régi (nature_rocks as n) | 2026-12-08 | 336 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_rock_volcanic_small | props | régi (nature_rocks as n) | 2026-12-08 | 311 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_rock_volcanic_spire | props | régi (nature_rocks as n) | 2026-12-08 | 240 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_reeds_02 | props | régi (nature_ground as n) | 2026-12-08 | 195 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_city_wall | props | új (settlement_defence) | 2026-12-09 | 171 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_tree_willow_01 | props | régi (nature_v2 as n) | 2026-12-08 | 170 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_reeds_01 | props | régi (nature_ground as n) | 2026-12-08 | 169 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_bush_flowering | props | régi (nature_ground as n) | 2026-12-08 | 151 példány | OK |  | - | [sheet_02_nature_novenyzet.jpg](sheet_02_nature_novenyzet.jpg) |
| props/prop_retaining_wall_straight | props | régi (capital) | 2026-12-09 | 109 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_tree_autumn_01 | props | régi (nature_v2 as n) | 2026-12-08 | 71 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_rock_snow_small | props | régi (nature_rocks as n) | 2026-12-08 | 60 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_tree_burnt_01 | props | régi (nature_v2 as n) | 2026-12-08 | 55 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_boulder_river | props | régi (nature_rocks as n) | 2026-12-08 | 49 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_tree_dead_01 | props | régi (nature_v2 as n) | 2026-12-08 | 47 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_burnt_02 | props | régi (nature_v2 as n) | 2026-12-08 | 46 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_roof_gable | props | régi (settlement_town as t) | 2026-12-09 | 44 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_tree_dead_02 | props | régi (nature_v2 as n) | 2026-12-08 | 44 példány | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_wall_gable | props | régi (settlement_town as t) | 2026-12-09 | 44 példány | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_lake_shore_rocks | props | régi (nature_rocks as n) | 2026-12-08 | 40 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_rock_snow_large | props | régi (nature_rocks as n) | 2026-12-08 | 40 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_haystack | props | régi (capital) | 2026-12-09 | 37 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_tower_round | props | új (settlement_defence) | 2026-12-09 | 25 példány | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_quay_straight | props | régi (capital) | 2026-12-09 | 24 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_lantern_post | props | régi (settlement_town as t) | 2026-12-09 | 11 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_ruin_wall | props | régi (common as c,settlement_kit as K) | 2026-12-09 | 11 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_scarecrow | props | régi (needs) | 2026-12-09 | 10 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_ember_obelisk | props | régi (dungeon as d) | 2026-12-08 | 8 példány | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_camp_tent | props | régi (needs) | 2026-12-09 | 6 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_ruin_pillar | props | régi (needs) | 2026-12-09 | 5 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_market_stall | props | régi (settlement_town as t) | 2026-12-09 | 4 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_retaining_wall_stairs | props | régi (capital) | 2026-12-09 | 4 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_boat_rowing | props | régi (needs) | 2026-12-09 | 3 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_campfire | props | régi (needs) | 2026-12-09 | 3 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_gate_lower | props | régi (capital) | 2026-12-09 | 3 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_barrel | props | régi (settlement_town as t) | 2026-12-09 | 2 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_crate | props | régi (settlement_town as t) | 2026-12-09 | 2 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_dock_pier | props | régi (needs) | 2026-12-09 | 2 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_ember_brazier | props | régi (dungeon as d) | 2026-12-08 | 2 példány | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_farm_house | props | régi (needs) | 2026-12-09 | 2 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_mill | props | régi (capital) | 2026-12-09 | 2 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_quay_corner | props | régi (capital) | 2026-12-09 | 2 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_quay_stairs | props | régi (capital) | 2026-12-09 | 2 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_signpost | props | régi (needs) | 2026-12-09 | 2 példány | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_bastion_portal | props | új (dungeon_portals) | 2026-12-08 | 1 példány | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_bridge_stone_large | props | új (settlement_bridges) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_bridge_wood | props | új (settlement_bridges) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_castle_keep | props | régi (needs) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_crypt_portal | props | új (dungeon_portals) | 2026-12-08 | 1 példány | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_ember_gate | props | régi (dungeon as d) | 2026-12-08 | 1 példány | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_ford_stones | props | régi (nature_rocks as n) | 2026-12-08 | 1 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_gate_upper | props | régi (capital) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_sanctum_portal | props | új (dungeon_portals) | 2026-12-08 | 1 példány | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_stairs_stone_wide | props | régi (capital) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_watchtower_wood | props | régi (needs) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_waterfall | props | régi (nature_rocks as n) | 2026-12-08 | 1 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_waterfall_pool | props | régi (nature_rocks as n) | 2026-12-08 | 1 példány | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_well | props | régi (settlement_town as t) | 2026-12-09 | 1 példány | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| armor/boots_t1_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/boots_t1_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/boots_t2_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/boots_t2_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/boots_tidewalker_greaves | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/chest_cinder_cuirass | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/chest_lich_shroud | armor | új (armor_sets) | 2026-12-09 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/chest_t1_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/chest_t1_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/chest_t2_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/chest_t2_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/gloves_t1_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/gloves_t1_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/gloves_t2_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/gloves_t2_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/gloves_warlord_gauntlets | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/helmet_colossus_visage | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/helmet_t1_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/helmet_t1_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/helmet_t2_a | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/helmet_t2_b | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| armor/helmet_whisper_cowl | armor | új (armor_sets) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_12_pancel.jpg](sheet_12_pancel.jpg) |
| characters/anims_weapons | characters | új (common as c,humanoid as h,weapon_anims as wa) | 2026-12-07 | játékos, minden osztály | OK |  | - | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| characters/humanoid_base | characters | új (common as c,hero_body as hb,hero_boots as hboot,hero_cloth as hcloth,hero_hair as hhair,hero_hands as hhand,hero_head as hh,hero_paint as hpaint,human_parts as hp,humanoid as h) | 2026-12-09 | játékos, minden osztály | OK | az új hős teste, haja, ruhája a mérce; a klipjei viszont Rosszak (lásd animációk) | - | [sheet_06_npc_hos_nagy.jpg](sheet_06_npc_hos_nagy.jpg) |
| mobs/mob_animal_deer | mobs | közbülső (animal_parts, 12-09) (animal_parts as ap,common as c) | 2026-12-09 | mobs.json | OK |  | - | [sheet_07b_allatok_nagy.jpg](sheet_07b_allatok_nagy.jpg) |
| projectiles/projectile_arrow | projectiles | régi (projectiles) | 2026-12-07 |  | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| props/material_arcane_dust | props | új (loot) | 2026-12-08 | loot / ikon | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/material_bandit_cloth | props | új (loot) | 2026-12-08 | loot / ikon | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/material_boar_tusk | props | új (loot) | 2026-12-09 | loot / ikon | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/material_bone_dust | props | új (loot) | 2026-12-08 | loot / ikon | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/material_enhance_shard | props | új (loot) | 2026-12-08 | loot / ikon | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/prop_arena_pillar | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_arena_wall | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_bastion_gate | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_bastion_pillar | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_bastion_wall | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_bridge_stone | props | új (settlement_bridges) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_city_gate | props | új (settlement_defence) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_cliff_corner | props | régi (nature_rocks as n) | 2026-12-08 |  | OK |  | - | [sheet_03_nature_sziklak_vizesek.jpg](sheet_03_nature_sziklak_vizesek.jpg) |
| props/prop_crypt_brazier | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_crypt_pillar | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_crypt_sarcophagus | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_crypt_wall | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_fence_post | props | régi (settlement_town as t) | 2026-12-09 |  | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_fence_rope | props | régi (settlement_town as t) | 2026-12-09 |  | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_fence_wood | props | régi (settlement_town as t) | 2026-12-09 |  | OK |  | - | [sheet_04_telepules_kellekek.jpg](sheet_04_telepules_kellekek.jpg) |
| props/prop_gold_pile | props | új (loot) | 2026-12-08 |  | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/prop_house_hill_a | props | régi (capital) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_house_hill_b | props | régi (capital) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_house_hill_c | props | régi (capital) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_loot_bag | props | új (loot) | 2026-12-08 |  | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| props/prop_ramp_stone | props | régi (capital) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_retaining_wall_corner | props | régi (capital) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_1.jpg](sheet_05_telepules_epuletek_1.jpg) |
| props/prop_sanctum_pillar | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_sanctum_wall | props | régi (dungeon as d) | 2026-12-08 |  | OK |  | - | [sheet_08_dungeon.jpg](sheet_08_dungeon.jpg) |
| props/prop_stairs_stone_straight | props | régi (capital) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_tree_autumn_02 | props | régi (nature_v2 as n) | 2026-12-08 |  | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_tree_blossom_01 | props | régi (nature_v2 as n) | 2026-12-08 |  | OK | nature_v2 lombkártyák, olvasható törzs | - | [sheet_01_nature_fak.jpg](sheet_01_nature_fak.jpg) |
| props/prop_wall_door | props | régi (settlement_town as t) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_wall_plaster | props | régi (settlement_town as t) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/prop_wall_window | props | régi (settlement_town as t) | 2026-12-09 |  | OK |  | - | [sheet_05_telepules_epuletek_2.jpg](sheet_05_telepules_epuletek_2.jpg) |
| props/quest_skeleton_charm | props | új (loot) | 2026-12-08 | loot / ikon | OK |  | - | [sheet_11_targyak_loot.jpg](sheet_11_targyak_loot.jpg) |
| terrain/terrain_bastion_floor_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | OK |  | - | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_cobble_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | OK |  | - | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_crypt_floor_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | OK |  | - | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_ember_ground_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | OK |  | - | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| terrain/terrain_sanctum_floor_01 | terrain | régi (common as c,terrain as t) | 2026-12-02 | talaj-réteg | OK |  | - | [sheet_13_terep.jpg](sheet_13_terep.jpg) |
| weapons/offhand_quiver_t1 | weapons | új (offhand_models) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/offhand_quiver_t2 | weapons | új (offhand_models) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/offhand_shield_t2 | weapons | új (offhand_models) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/offhand_tome_t1 | weapons | új (offhand_models) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/offhand_tome_t2 | weapons | új (offhand_models) | 2026-12-08 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_bow_t1 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_bow_t2 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_mace_t1 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_mace_t2 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_staff_t1 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_staff_t2 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_sword_t1 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |
| weapons/weapon_sword_t2 | weapons | új (weapon_models) | 2026-12-07 | viselet (tárgy) | OK |  | - | [sheet_09_fegyverek.jpg](sheet_09_fegyverek.jpg) |

## Nem sikerült vagy nem történt meg

- Az `anims_weapons.glb` mesh nélküli animáció-könyvtár, ezért a 10 klipje nem renderelhető önmagában; hős-csontvázra húzva kell felvenni.
- Nem történt játékon belüli (iso-kamerás) felvétel, nem néztem poligonszámot, textúra-felbontást és LOD-ot; a bírálat a nyugalmi pózú és oldalnézetes Blender-renderekből készült.
- A játékbeli íjtartást (`GRIP_FOR_TYPE.bow`) nem rendereltem fegyverrel a kézben; a `shoot` klip állapota az üres kézzel készült csíkból látszik.
- A Blender futása alatt egy másik Godot-folyamat (PID 13432, 14:07 óta) már fut, üresjáratban (a CPU-ideje nem nőtt); ezt nem vártam be, a Blender az alacsony prioritású `blender_low.bat`-tal futott. Más Blender-folyamat nem volt.
