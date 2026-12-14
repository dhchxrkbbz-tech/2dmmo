# A forest_isle talajrétegek forrásai (C-071, 2026-12-14)

A `client/assets/generated/terrain/forest_layers_{albedo,normal,orm}.webp` a `tools/blender/terrain_layers_cc0.py`
`forest` készletének kimenete (`python -I tools/blender/terrain_layers_cc0.py <src> client/assets/generated/terrain forest`):
2048 px rétegenként, a nature_v2 palettához hangolva. A nyers letöltések repón kívüli ideiglenes mappában voltak
(nem megbízható adat, csak képként olvasva); újragyártáshoz a csomagokat egy repón kívüli mappába kell tenni.

| Réteg (splat-csatorna) | Forrás | Csomag | Licenc |
|---|---|---|---|
| 0 moha | ambientCG `Moss001` | `Moss001_2K-JPG.zip` | CC0 1.0 |
| 1 avar | ambientCG `ScatteredLeaves009` | `ScatteredLeaves009_2K-JPG.zip` | CC0 1.0 |
| 2 szikla | ambientCG `Rock051` | `Rock051_2K-JPG.zip` | CC0 1.0 |
| 3 földút | ambientCG `Ground086` | `Ground086_2K-JPG.zip` | CC0 1.0 |
| 4 nedves kavics | ambientCG `Ground078` | `Ground078_2K-JPG.zip` | CC0 1.0 |
| 5 gyökeres föld | ambientCG `Ground076` | `Ground076_2K-JPG.zip` | CC0 1.0 |

Letöltés: `https://ambientcg.com/get?file=<csomag>`; licenc: https://docs.ambientcg.com/license/ (CC0 1.0 Universal).
Térképek: Color, NormalGL, Roughness, AmbientOcclusion, Displacement. Kipróbált és elvetett: `Rock064` (téglaszerű
falmintázat, a meredek lejtőkön rossz).
