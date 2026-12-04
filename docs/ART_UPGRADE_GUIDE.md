# Haelion – Art Upgrade Guide (v1.0)

Az A session készítette a felhasználó kérésére (2026-12-02). Tulajdonos: B session; ezt a fájlt B vezeti tovább, és ami véglegessé válik belőle, átvezeti a `docs/ART_GUIDE.md` szabályai közé.

**Cél:** a WoW-hoz mérhető, kézzel festett, stilizált minőség a játékbeli izometrikus kamerából nézve. Ez a minőségi léc, nem másolás: Blizzard-designokat, -sziluetteket és -textúrákat nem utánzunk, a stílus a sajátunk (D-30).

**Reális plafon:** kódból generált assetekkel a „WoW Classic / Warcraft III-szerű” kinézet érhető el 12–30 m-ről. A mai WoW kézzel szobrászott, közeli részletességét nem célozzuk.

## 1. Értékelés (2026-12-02, a `main` 3bbd5d8 állapota)

Mind a 61 GLB-t Blenderben előnézeti lapra rendereltük (lásd az A függeléket).

| Kategória | Pont (10-ből, WoW = 10) | Erősség | Fő hiány |
|---|---|---|---|
| Épületek, városkészlet | 6,5 | Egységes, vaskos, jól olvasható; a kapu, a torony, a kút és a stand hangulatos | A kövek egyforma téglarácsot alkotnak; minden él tökéletesen egyenes; a tető egyszínű, cserépsorok nélkül |
| Fegyverek, off-hand | 5,5 | Tiszta sziluett, látszik a tier-fejlődés (arany díszítés, kristály) | Valósághű, vékony arányok; a pajzs lapos lencse perem és deszkák nélkül; a pengék díszítetlenek |
| Kellékek, loot, anyagok | 5 | Olvasható formák | Kicsik és részletszegények, nincs bennük festett mélység |
| Mob (csontváz) | 4,5 | Jó, karakteres koponya | A bordák lapos korongok; a végtagok egyenes pálcák |
| Terep | 4,5 | A macskakő jó | A fűben irányított csíkok vannak (csempézve moaré lesz belőle); a földút zajos; minden csempe túl kontrasztos |
| Alap humanoid | 3,5 | Már sima árnyalású, a váll és a mellkas jó irányba indult | Cső-végtagok, tömb kéz, sapka-haj, pont szem; a kék ing átfolyik a bőrbe; „játékfigura”, nem hős |

**Összkép:** az épületek kategóriája áll a legközelebb a célhoz. A legnagyobb rés a karaktereknél és a textúrafestésnél van. Mivel a karakter látszik a képernyőn a legtöbbet, ez a legfontosabb.

### 1a. Újrapontozás (ART-013, 2026-12-04, saját pontozás Blender-lapról)

| Kategória | Előtte | Utána | Megjegyzés |
|---|---|---|---|
| Épületek | 6,5 | 7 | kőfal/kapu kész; tető, favázas fal, torony még nem |
| Fegyverek, off-hand | 5,5 | 6,5 | méret és pajzs jobb; penge-díszítés (vércsatorna) még minimális |
| Kellékek, loot | 5 | 6 | 1,3–1,6× méret, halmok; a tálca-alap még lapos |
| Csontváz/mob | 4,5 | 6 | ívelt bordák; farkas és többi mob érintetlen |
| Terep és növényzet | 4,5 | 5,5 | sziklák facettáltak; lomb/terep nem változott |
| Humanoid/NPC/páncél | 3,5 | 5,5 | UV-csomagolás sokat javít; az arc/haj módszere (kódból) plafonos |
| Dungeon-készletek | – | 6 (nem módosítva) | |

**Nem érte el mindenhol a 7-et:** a hiányzó pontokhoz más módszer kell (kézi szobrászat/festés, vagy sokkal több geometria), nem paraméteres finomítás.

## 2. A hét pillér

### 2.1 Formanyelv: túlzás és ritmus
- **Nagy–közepes–kicsi:** minden asset egy domináns formából, 2–3 közepes formából és apró részletekből áll. Nem lehet sok egyforma méretű elem.
- **Túlzó arányok:**
  - a fegyver és a kellék a valósághű méret 1,3–1,6-szorosa;
  - a vállvért és a kesztyű 1,5-szöröse;
  - a pajzs pereme és a penge vastagsága 2-szerese.
- **Nincs tökéletesen egyenes vonal:** a gerendák enyhén görbék, a falak minimálisan dőlnek, a kőfal teteje hullámzik. Az élek véletlenszerű torzítást kapnak, 1–3%-os amplitúdóval.
- **Kúposodás:** minden hosszú forma vastagabb az egyik végén (végtag, fatörzs, nyél, oszlop). Egyenes cső nem lehet.

### 2.2 Karakterarányok (hős)
- Magasság 1,85 m; a fej kb. a magasság 1/6,5-e, kicsit nagyobb a valósághűnél. A váll szélessége 2,6 fejnyi.
- A kéz akkora, mint az arc, ujjcsoportokkal: hüvelykujj és egy tömb a négy ujjnak, nem egy gömb. A lábfej hosszú és vaskos.
- A felkar és a comb erősen kúposodik. A térd és a könyök kis kidudorodással jelölt.
- A haj külön tincsekből álló tömeg (3–6 nagy tincs), nem sapka. Az arcon szemöldökív, orr, áll és fül kell. A szem festett, nem fekete pont.
- **Sziluett-teszt:** a karakter fekete kitöltéssel, 64 px magasan is legyen felismerhető, és a három osztály kezdőszettje legyen megkülönböztethető.

### 2.3 Organikus modellezés kódból
A primitív hengerekből összerakott test sosem lesz organikus. A javasolt eljárás:
1. **Alapforma:** `metaball`-ok vagy `Skin` modifier egy csont-gráfon (a vastagságot csúcsonként kell megadni).
2. **Egybeolvasztás:** `Remesh` (voxel, 0,01–0,02 m), utána `Smooth` / `Corrective Smooth`.
3. **Formázás:** `Displace` / sculpt-szerű lépések (hasizom, mellkas, térd), utána `Decimate` a háromszögkeretre (6–8k).
4. **Részletek:** a magas felbontású verzióból a részlet (ráncok, varratok, izmok) **az albedóba sül** AO-ként és cavityként, ahogy az `ART_GUIDE` 4. pontja előírja. Normal map továbbra sincs.
5. **Rig:** a meglévő 22 csontos rigre automatikus súlyozás (`ARMATURE_AUTO`), utána a rest pose-ban ellenőrizni kell a deformációt.

Kemény felületnél (páncél, fegyver) a `Subdivision Surface` + élkeményítés (crease) és a `Bevel` (2–3 szegmens) működik, a sarkokon egyenletes lekerekítéssel.

### 2.4 Textúrafestés (a legtöbbet adó pillér)
A meglévő `bake_albedo` (AO, kopás, cavity) jó alap. Ezekkel kell kiegészíteni, ebben a sorrendben:
- **Színárnyalat-eltolás a valőr helyett:**
  - az árnyék hidegebb és telítettebb (a kék-lila felé, +15–25° hue);
  - a fény melegebb (a sárga felé).

  A sötétítés soha ne csak „szürkébb” változat legyen. Ez a festett hatás kulcsa.
- **Elemenkénti variáció:** minden kő, deszka, cserép és szegecs ±5–10% hue, saturation és value szórást kap (objektum- vagy sziget-ID alapján).
- **Ecsetvonás-zaj:** nyújtott (anizotróp) zaj az UV-irány mentén (fán a szál irányában, szöveten a szövésirányban), alacsony frekvenciával és alacsony kontraszttal. Magas frekvenciájú pixelzaj nem lehet.
- **Élkiemelés:** 1–2 px-es világos vonal a kiálló éleken (a meglévő kopásréteg erősítése), a fémen erősebben.
- **Talaj-kontakt:** az alsó 10–20%-ban sötétítés és koszréteg (falak, ládák, csizmák).
- **Fény-gradiens:** felülről világosabb, ez már megvan. Karakteren a fej és a váll legyen a legvilágosabb.
- **Textúrasűrűség (texel density):** karakteren, fegyveren és páncélon ~256 px/m, kelléken és épületen ~128 px/m, terepen ~128 px/m. Ellenőrzésként egy közös sakktábla-textúrán ne látszódjon méretugrás.

### 2.4a Használtság: kosz, rozsda, kopás (a felhasználó kérése)
A tárgyak „használtnak” hassanak. Ez ad történetet és mélységet. A stílus festett, nem fotórealisztikus: nagy, határozott foltok kellenek, nem finom zaj.

**Rétegek** (a `bake_albedo` után, maszkokkal, külön paraméterezhetően):

| Réteg | Hol jelenik meg (maszk) | Kinézet |
|---|---|---|
| Kosz, por | üregekben, alsó 20%-ban, a talajhoz közeli részeken (AO × magasság-gradiens) | meleg barna, `#6B5238`, 20–40% fedés, lágy szél |
| Rozsda (csak fémen) | éleken és üregekben, szegecsek körül, csepegésnyomokban lefelé (függőleges nyújtott zaj) | narancs → sötét vörösesbarna (`#A4532A` → `#5A2E1C`), foltos, élesebb szél |
| Kopott él, lepattant festék | kiálló éleken (bevel/curvature maszk) | festett felületen az alapanyag (fa, fém) jön elő; fémen fényes csík |
| Karcolások | nagy, sík fémfelületen (penge, pajzs, mellvért) | 3–8 rövid, világos vonás véletlen szögben, csak a legnagyobb felületeken |
| Vízfolyás, korom | épületen az ablak és a tető alatt; kéményen, lámpáson, fáklyán | függőleges sötét csíkok, illetve felül fekete-barna korom |
| Moha, zuzmó | kő és fa felülete, felfelé néző részeken (normál.z > 0,6) és a talaj közelében | `#5E7A34` foltok, csak romokon, kripta- és vadoni kellékeken |
| Elszíneződés | szöveten és bőrön | kifakult felső rész (napfény), sötétebb kopásfoltok a hajlatokban |

**Technika Blenderben** (a meglévő sütési láncba illesztve):
- **Maszkok:** az AO pass, a curvature (a meglévő bevel-normál különbség), a magasság (objektumtérbeli Z normalizálva) és a felfelé nézés (normál.z) mind maszkként használható. Ezek szorzatából és különbségéből készülnek a rétegmaszkok.
- **Foltosság:** a maszkot alacsony frekvenciájú Voronoi- vagy Noise-textúrával kell megszorozni, és egy `ColorRamp` küszöböl rajta. Így határozott szélű, festett hatású foltok lesznek, nem egyenletes szürkeség.
- **Csepegés:** Z irányban nyújtott zaj (scale például (1, 1, 8)), a rozsda és a vízfolyás maszkjában.
- **Paraméterezés:** minden asset-scriptben `wear = {"dirt": 0–1, "rust": 0–1, "chips": 0–1, "moss": 0–1}`, anyagtípus szerinti alapértékkel. A `common.py` adja a rétegfüggvényeket, az asset csak az intenzitást állítja.
- **Sütés:** minden réteg az albedóba sül, egyetlen textúrába, ahogy az `ART_GUIDE` 4. pontja előírja.

**Mértéktartás és rangsor:**

| Kategória | Használtság |
|---|---|
| Tier 1 és common felszerelés | erős (kosz 0,6, rozsda 0,5, lepattanás 0,6) |
| Tier 2 és rare | közepes |
| Epic | enyhe |
| Legendary és boss-unique | szinte tiszta, ápolt; a kopás helyett díszítés és ragyogás hordozza az értéket |
| Városi épületek | közepes kosz, vízfolyás, korom |
| Romok és kripta | erős kosz, moha, repedés |
| Mobok | a csontváz koszos-sárgás csont, földes alsó résszel; a bandita koszos, foltozott ruhában |

- **Felismerhetőség:** a domináns szín maradjon felismerhető. A használtság legfeljebb a felület 30–40%-át módosítsa, különben sárszínű lesz az egész.
- **Ellenőrzés:** szürkeárnyalatban és 30 m-ről a fő tömegek ugyanúgy váljanak el, mint használtság nélkül.

### 2.5 Szín és valőr
- Minden assetnek legyen egy **domináns színe**, egy **másodlagos színe** és egy kis **akcentusa** (arany, kristály, posztó).
- **Valőr-teszt:** szürkeárnyalatban is szét kell válniuk a fő tömegeknek. Ha a kép szürkén egybefolyik, a valőrök túl közel vannak.
- **Rangsor:** a játékos és az elit legyen a legkontrasztosabb a képen, a terep a legkevésbé. A terep telítettsége a kellékekénél 20–30%-kal kisebb.

### 2.6 Részletsűrűség és lépték
- A részlet ott legyen, ahová a szem néz: fegyverfej, mellkas, váll, sisak és épületbejárat. A sík falfelület nyugodt maradhat.
- **Iso-teszt:** 30 m-ről minden fő elem legyen legalább 6–8 px vastag. Ami ennél kisebb, az csak festett lehet, nem geometria.

### 2.7 Megjelenítés Godotban (B kliensoldala)
A WoW-hatás fele a fényen múlik:
- **Fény:** meleg directional fény (`#FFE6C0`), hideg ambient (`#5A6A8A`, gyenge), filmic vagy ACES tonemap, enyhe SSAO.
- **Mélység:** régiónként színezett mélységköd (a Greenvale-ben zöldes-kék).
- **Felület:** a standard shaderben a specular legyen alacsony (az albedo dominál). Opcionális vékony körvonal az entitásokra (inverted hull), a terepre nem.
- **Ellenőrzés:** az assetet mindig a játék fényében kell megnézni. A Blender-előnézet csak a formát mutatja.

## 3. Kategóriánkénti teendők

**Humanoid alaptest:**
- Újraépíteni a 2.3 szerint (metaball/skin → remesh → decimate), a 2.2-es arányokkal.
- Tincses hajtömeg, festett arc, ujjcsoportos kéz.
- Az ing és a bőr határa éles varrat legyen, ne átfolyás.
- Három bőrárnyalat-variáció és két hajstílus.

**Páncélszettek:**
- Rétegezés: alapszövet → bőr → fémlemez. Minden rétegnek látható pereme és vastagsága legyen.
- A vállvért legyen a sziluett legnagyobb eleme: 1,5×-es méret, kétlemezes.
- Szoknya vagy tasset legyen, ahogy az `ART_GUIDE` 4a pontja előírja.
- A tier 2 szett 1–2 „ikonikus” elemet kap: tüske, tollforgó vagy köpenyszegély.

**Fegyverek:**
- **Penge:** vércsatorna, bevelt él, széles keresztvas, vaskos markolatgomb.
- **Íj:** vastag szarvak, markolat-tekercselés.
- **Bot:** fej-szerkezet (gyökér, kristály, foglalat), a nyélen tekercs vagy gyűrűk.
- **Pajzs:** legalább 8 cm vastag, külön fémperem, deszkák vagy lemezek, középen dudor, festett címer. Lencse alakú lap nem lehet.
- **Méret:** az egész a 2.1 szerinti 1,3–1,6×-es méretben.

**Mobok:**
- **Csontváz:** a bordák ívelt csövek legyenek (a gerincből induló, görbülő hengerek), ne korongok. A csontok vége vastagodjon.
- **Alap:** az új mobok a 2.3-as organikus eljárással készülnek. A négylábú rig (farkas) vaskos marjú és nagy fejű legyen.

**Épületek:**
- **Kőfal:** kövenként véletlenszerű méret, eltolás és enyhe forgatás, bevel, kövenkénti színszórás. A fal teteje egyenetlen.
- **Tető:** cserép- vagy zsindelysorok geometriaként, vagy erős festett sorokként. Az eresz túlnyúlik, a gerinc enyhén belóg.
- **Favázas fal:** enyhén görbe gerendák, látható csapolások. A vakolat foltos, és alul koszos.

**Növényzet:**
- **Fa:** a törzs kiszélesedő gyökértövet kap. A lombkorona 5–9 nagy, lapított csomóból áll, festett belső árnyékkal és szélvilágítással (fenn világosabb, kifelé sárgább).
- **Bokor és fűcsomó:** kis kártyás vagy csomós elemekként kerülnek a pálya szélére, a sűrűség érzetéért.

**Terep:**
- Alacsony kontraszt, nagy léptékű foltosság (2–8 m-es foltok). Irányított csík nem lehet.
- 3×3-as csempézésnél ne látszódjon ismétlődés.
- Az átmeneteket (fű–föld–kő) Godotban vertex colorral vagy splatmappal kell keverni, ez kliensoldali feladat.

## 4. Munkamenet és átvétel
1. **Referenciatábla:** saját, szöveges stílusleírás és színminták (`ART_GUIDE` 3. pont). Más játék assetjét nem használjuk mintaként.
2. **Kategóriánként iterálunk.** Minden kör után:
   - előnézeti lap (lásd az A függeléket), 3/4-es és izometrikus nézetből;
   - játékbeli izometrikus screenshot 12 és 30 m-ről;
   - szürkeárnyalatos és 64 px-es sziluett-teszt.
3. **Átvételi feltétel:** az 1. pont táblázatának pontszáma kategóriánként legalább 7 legyen. A pontozást az A session vagy a felhasználó végzi a screenshot alapján.
4. **Prioritás:**
   - P1 (KÉSZ, 2026-12-02; szabályai az `ART_GUIDE` 4b pontjában): a `common.py` textúrafestés-bővítése (a 2.4 pont) és a használtsági rétegek (a 2.4a pont), mert ez minden assetet egyszerre emel;
   - P2 (KÉSZ, 2026-12-02): heroikus humanoid a referencialaphoz igazítva (6888 tri, `hae/human_parts.py`, finom használtság); a páncélok, a csontvázmob és a fegyverek újraépítve. Ismert hiányok: az arc és a haj még durva, az UV töredezett;
   - P3 (RÉSZBEN, ART-013): fegyverek 1,25–1,4×, vaskos peremes pajzs deszkákkal és szegecsekkel, szélesebb penge/nyél;
   - P4 (RÉSZBEN, ART-013): `architecture.courses()` szabálytalan, eltolt kősorok (városfal, kapu); a tető és a favázas fal még nincs átdolgozva;
   - P5 (RÉSZBEN, ART-013): facettált sziklák; a lombkorona és a terep változatlan;
   - P6 (RÉSZBEN, ART-013): a csontváz bordái ívelt csövek; a farkas és a többi mob változatlan;
   - UV (KÉSZ, ART-013): `common.smart_uv` = smart_project + average_islands_scale + pack_islands(FRACTION, CONCAVE); a humanoid lapja sűrűn, nagy szigetekkel telik (a régi rács-konfetti megszűnt).

   Minden P-lépés után újra kell buildelni az összes assetet (`python tools/blender/build.py`).
5. **Keret:** az `ART_GUIDE` 5. pontjának poligonkerete marad. Ha egy javításhoz több kell, előbb a festésből kell kihozni a hatást, és csak utána a geometriából.

## A függelék – előnézeti lap

Az értékeléshez használt Blender-script. B vegye át `tools/blender/review_sheet.py` néven.

Futtatás:
```
blender -b -P tools/blender/review_sheet.py -- <out.png> <oszlopok> <emelkedés_fok> <glb ...>
```

- 8–15°: közeli nézet;
- 30°: izometrikus nézet.

```python
import bpy, sys, os, math, glob
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out, cols, elev, files = argv[0], int(argv[1]), float(argv[2]), argv[3:]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.render.film_transparent = False
world = bpy.data.worlds.new("w"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.65, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6

x = 0.0; row_z = 0.0; row_h = 0.0; i = 0; spans = []
for f in files:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == "ARMATURE":
            o.data.pose_position = "REST"
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    if not pts:
        continue
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = mx - mn
    roots = [o for o in new if o.parent is None]
    if i % cols == 0 and i:
        row_z -= row_h * 1.35 + 0.3; x = 0.0; row_h = 0.0
    off = Vector((x - mn.x, -(mn.y + size.y / 2), row_z - mn.z))
    for r in roots:
        r.location += off
    x += size.x * 1.25 + 0.3
    row_h = max(row_h, size.z)
    i += 1

bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == "MESH" for c in o.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
c = (mn + mx) / 2

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)

cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"
cam = bpy.data.objects.new("cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
az, el = math.radians(-30), math.radians(elev)
d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
cam.location = c + d * 100
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
span = max(mx.x - mn.x, (mx.z - mn.z) * 1.6) * 1.08
cam_d.ortho_scale = span
cam_d.clip_end = 500
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
```
