# Haelion játékos hős – technikai jelentés (2026-12-08)

A `humanoid_base.glb` egyetlen, közös emberi hőst ad a Warrior, a Ranger és a Cleric osztálynak. A modell teljesen procedurális: Blender 4.5 alatt Python generálja, és GLB-be exportálja Godot 4 számára. A csontváz, a socketek és mind a 30 animációs klip változatlan maradt.

## Eredmény

| Mérőszám | Régi (baseline) | Új |
|---|---|---|
| Háromszögek | 6 888 | 11 894 (Body 9 994 + Hair 1 900) |
| Mesh | Body | Body + Hair, közös csontvázon |
| Csontok | 26 | 26, a nevek azonosak |
| Socketek | 4 | 4, azonos pozícióval |
| Klipek | 30 | 30, azonos névvel és képkocka-tartománnyal |
| Csonthatás csúcspontonként | max. 2 | max. 4, normalizált súlyokkal |
| Anyag és textúra | 1 anyag, 3 × 1024² | 1 anyag, 3 × 1024² |
| Magasság | 1,858 m | 1,872 m (a talp alja z = 0) |
| GLB mérete | 1,64 MB | 1,61 MB |

A felhasználó a háromszögkeretet 10–12 ezerben engedélyezte, az új modell 11 894-gyel ezen belül marad. A részletes számok a [08_classes/validation.json](08_classes/validation.json) fájlban vannak.

Háromszögek részenként:

| Rész | Háromszög |
|---|---|
| Test | 3 386 |
| Fej | 3 484 |
| Szemek | 456 |
| Haj | 1 900 |
| Kezek | 2 × 640 |
| Csizmák | 652 + 620 |
| Csat | 116 |

## Technika

- **Organikus SDF-modellezés:** minden rész numpy-alapú SDF-mezőből készül, simított uniókkal. A mezőből OpenVDB és Volume to Mesh készít mesht, ezt decimálás követi. A testnél ez a lánc QuadriFlow-val, utána relaxálással és shrinkwrap-pel folytatódik. A fej, a haj, a kezek és a csizma súlyozott decimálást kap, amely részletmegőrző vertex groupot használ.
- **Modulok:** a hős saját moduljai a `tools/blender/hae/` alatt vannak:

| Modul | Tartalom |
|---|---|
| `hero_body.py` | test |
| `hero_head.py` | fej, szemek |
| `hero_hair.py` | haj, 17 tincs |
| `hero_hands.py` | kezek |
| `hero_cloth.py` | ruha, öv, tasak, csat |
| `hero_boots.py` | csizma |
| `hero_paint.py` | texel-térbeli festő |

- **Közös kód:** a közös `human_parts.py` csak egy `shaft` kapcsolót kapott, ennek alapértéke megtartja az NPC-k eddigi viselkedését. A `humanoid.py` nem változott.
- **Festés:** a sütés után texelenként készül el a bőr, az arc (szemöldök, borosta, szempillavonal), az írisz, a haj, a körmök, a varrások és a fűzés. Végül egy egységesítő, kézzel festett hatású menet fut le (`unify`).
- **Rejtett geometria:** a nyak, a csukló, a fejbőr és a csizmában lévő láb rejtett lapjai törlődnek.
- **Haj:** külön, `Hair` nevű skinnelt mesh lett, hogy a kliens sisak alatt elrejthesse.
- **Súlyozás:** Blender automatikus (heat) súlyozás, utána legfeljebb 4 csonthatás csúcspontonként.

## Textúraméret: 1024 vagy 2048

| | 1024 | 2048 |
|---|---|---|
| GLB | 1,61 MB | 2,37 MB |
| 3 térkép, VRAM (BC7, mipmappel) | kb. 4 MB | kb. 21 MB |

Döntés: **1024** marad. Játékkamerából nem látszik különbség, a 2048 csak közelről élesíti a varrásokat. A 2048-as változat a `HAE_TEX=2048` környezeti változóval állítható elő, például portréhoz.

## Ellenőrzés

- **Sziluett (fit_check):** az IoU szemből 0,802, oldalról 0,641, hátulról 0,821. Ez csak tájékoztató érték.
- **Páncél (armor_fit_check):** 22 darabból 20 megfelel. A `boots_t1_b` és a `boots_t2_b` futás közben 25–30 mm-re átszúródik. A páncél-újraillesztést a páncélos session futtatja a közzététel után.
- **Hálóhibák:** nincs nulla területű lap, és a Body-ban nincs fordított lap. A nyitott élek a vágások szándékos peremei (nyak, csukló, csizmaperem), illetve a haj nyitott héja.
- **NPC-k:** az NPC-buildek determinisztikusak, és a `human_parts.py` módosítása nem változtat a kimenetükön: a HEAD és a munkafa ugyanazt a hasht adja. A repóban lévő NPC GLB-k (2026-12-04) azonban már a változtatás előtt sem egyeztek a friss buildekkel, ezért ezekhez nem nyúltunk.

## Ismert hibák

- A haj szélén, a jobb halántéknál enyhe lépcsőzés látszik.
- A jobb felkaron túl erős a redőfény.
- A szemhéj körül maradt néhány lágy élű lap, az írisz közelről enyhén pixeles.
- A szíj széle egyes szögekből lépcsős.
- A Hair mesh-ben van 2 fordított lap, ezt nem vizsgáltuk.
- A pajzs egyes nézetekben eltávolodik a karaktertől. (A review renderer a klienshez hasonlóan elrejti a `Hair` mesht, ha a felszerelésben sisak van.)
- Godotban nincs tesztelve.

## Renderek

| Lépés | Mappa |
|---|---|
| Régi karakter | [baseline/](baseline/) |
| Test | [01_body/](01_body/) |
| Fej | [02_head/](02_head/) |
| Haj | [03_hair/](03_hair/) |
| Szemek | [03b_eyes/](03b_eyes/) |
| Kezek | [04_hands/](04_hands/) |
| Ruha | [05_clothing/](05_clothing/) |
| Csizma | [06_boots/](06_boots/) |
| Anyagok | [07_materials/](07_materials/) |
| Osztály-előnézetek (T1/T2 páncél, fegyver, akciópóz) | [08_classes/](08_classes/) |
| Összesítő lapok | [final/](final/) |

Az összesítő lapok: `before_after.webp`, `contact_sheet.webp`, `progression.webp` és `silhouettes.webp`. A renderek WebP-ként kerültek a repóba (legfeljebb 1000 px, az összesítő lapok legfeljebb 2400 px).

## Újragenerálás

```
blender -b --factory-startup -P tools/blender/characters/humanoid_base.py -- --out <cél.glb>
blender -b --factory-startup -P tools/blender/reference/hero_review.py -- --glb <cél.glb> --out <mappa> [--equip ...] [--pose clip:frame]
```
