# Mocap-források és licenc

A hős mocap-klipjei (`client/assets/generated/characters/anims_mocap.glb`) a CMU Graphics Lab Motion Capture Database felvételeiből készültek, átültetve (retarget) a 26 csontos hős-rigre (`tools/blender/hae/humanoid.py`).

## Forrás

- Eredeti adatbázis: CMU Graphics Lab Motion Capture Database, `http://mocap.cs.cmu.edu` (ASF/AMC formátum).
- Használt BVH-konverzió: Bruce Hahne 2010-es, MotionBuilder-barát „cgspeed” kiadása (READMEFIRST v1.1, 2010-06-26), 120 fps, első frame-je hozzáadott T-póz.
- Letöltési tükör: `https://github.com/una-dinosauria/cmu-mocap` (`data/<alany>/<alany>_<felvétel>.bvh`), letöltve 2026-12-09-én.
- A letöltött fájlok helye: `tools/blender/mocap/source_cache/` (gitignore-olva, nincs commitolva). Csak a belőlük számolt, a hős rigre átültetett kulcsok vannak a repóban: `tools/blender/mocap/data/hero_clips.json`.

## Licenc

A konverzió READMEFIRST fájlja szerint a CMU nem korlátozza az eredeti adatok használatát, és a konverzió szerzője sem tesz hozzá további korlátozást. A CMU-tól idézett szöveg:

> Use this data! This data is free for use in research and commercial projects worldwide. If you publish results obtained using this data, we would appreciate it if you would send the citation to your published paper to jkh+mocap@cs.cmu.edu, and also would add this text to your acknowledgments section: "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."

A CMU oldal GYIK-ját ebből a környezetből nem lehetett közvetlenül letölteni (TLS-tanúsítványhiba). Másodlagos források (pl. a Papers with Code adatlapja) egy további kitételt is idéznek: az adat kereskedelmi termékben felhasználható, de közvetlenül, akár konvertált formában sem árusítható tovább. A játékban animációként használjuk, nem árusítjuk nyers adatként, ezért ez a kitétel nem akadály. Kiadás előtt érdemes a `mocap.cs.cmu.edu` GYIK-ot böngészőből ellenőrizni.

A projekt CC0-szabályához (`docs/HANDOFF_2026-12-09.md`) képest: a CMU-adat nem formálisan CC0, de gyakorlatilag korlátozás nélküli (közvetlen újraárusítás nélkül). A Bandai Namco-készlet CC BY-NC, ezért nem használjuk.

**Köszönetnyilvánítás (stáblista):** „The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.”

## Használt felvételek

| Klip | CMU felvétel | Leírás (CMU index) | Forrás-szakasz (s) | Hossz a játékban |
|---|---|---|---|---|
| `idle` | 82_08 | stand still; casual walk forward | 0,5–8,0 közül keresett ciklus | 2,60 s, loop |
| `walk` | 35_01 | walk | 0,3–2,9 közül keresett ciklus | 0,90 s, loop, 1,6 m/s |
| `run` | 16_46 | run/jog | 0,05–1,1 közül keresett ciklus | 0,57 s, loop, 5,0 m/s |
| `sprint` | 143_01 | Run | 0,05–0,8 közül keresett ciklus | 0,60 s, loop, 8,0 m/s |
| `run_start` | 143_03 | Start to Run | 0,9–1,75 | 0,83 s |
| `run_stop` | 143_02 | Run to Stop | 0,3–1,1 | 0,80 s |
| `jump` | 13_39 | jump | 1,15–2,2 (repülés 0,6 s-ra igazítva, ív nélkül) | 1,13 s |
| `roll` | 127_23 | Run Dive Over Roll Run | 1,0–2,1 + átvezetés a 0,45 s-os pózból | 0,80 s |
| `dodge_left` | 143_07 | Jumping Sideways | 2,62–3,35 (két oldalra szökkenés) | 0,50 s |
| `dodge_right` | 143_07 | Jumping Sideways | 0,72–1,45 | 0,50 s |
| `hit_2` | 77_09 | duck to avoid flying object | 1,75–2,05, oda-vissza lejátszva | 0,40 s |
| `death` | 90_18 | RugPullFall | 0,55–1,9 (hanyatt esés, a gyökérmozgás megmarad, a test a talajon nyugszik) | 1,33 s |
| `death_2` | 77_09 + 90_16 | duck + fall on face (fekvő póz a 4,8 s-nál) | 1,85–2,3, majd 0,6 s átvezetés hasra | 1,43 s |
| `swim` | 126_10 | Free Style (fekve rögzítve) | 2,5–8,0 közül keresett ciklus, a csípő a vízvonalnál | loop |
| `leap` | 49_04 | run, leap | 1,2–2,1 | 0,60 s |
| `bow_draw`, `bow_hold`, `bow_release` | 79_86 | shooting bow and arrow | 2,35–4,9 (egy klip, három részre vágva) | 1,10 / 0,30 (loop) / 1,13 s |
| `attack_bow`, `piercing_shot`, `arrow_rain` | 79_86 | shooting bow and arrow | 2,35–4,6, időtorzítással a kilövési pillanatra (0,567 / 0,4 / 0,6 s), íjász-vonal IK-val (WPN-002) | 0,87 / 0,80 / 1,10 s |

Megnézett, de nem használt felvételek: 90_16 (csak a fekvő pózt használjuk; az esés maga akrobatikus vetődés), 85_15 (a fej hátracsuklik a retargetben), 90_18 mint `hit` (a lábak előrecsúsznak), 22_12, 91_59, 104_13 (botlás), 78_22/23, 102_20/21, 78_26/27 (kosárlabda-cselek), 125_01, 126_03 (úszás), 141_05 (a korábbi kis oldalszökkenés), 77_02 (lefelé néző fej), 127_03–08, 09_01–05, 16_35, 16_45, 16_48, 35_17, 141_01–03, 141_34, 02_03 (futás-jelöltek), 127_05, 104_06, 104_09, 127_04 (indulás/megállás), 143_06, 118_01, 141_04 (ugrás), 128_09–11 (gurulás), 127_13–14, 83_01, 83_19 (oldallépés), 77_03, 141_20, 40_10 (idle).

## Újragenerálás

1. A BVH-k letöltése a fenti tükörből a `tools/blender/mocap/source_cache/cmu/` mappába (a felvétel-számok a `tools/blender/mocap/clips.py`-ban).
2. `python -I tools/blender/mocap/retarget.py build --src tools/blender/mocap/source_cache/cmu --out tools/blender/mocap/data/hero_clips.json`
3. `python tools/blender/build.py anims_mocap` (alacsony CPU-val: `BLENDER=tools/blender/blender_low.bat`, `BLENDER_THREADS=4`).
4. Áttekintő képek: `tools/blender/characters/anims_mocap.py -- --out x.glb --review docs/art_review/anims --body client/assets/generated/characters/humanoid_base.glb`.
