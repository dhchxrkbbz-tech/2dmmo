# Terep-rétegek forrásai (C-055, 2026-12-09)

A `client/assets/generated/terrain/layers_{albedo,normal,orm}.webp` a `tools/blender/terrain_layers_cc0.py` kimenete:
2048 px rétegenként, a nature_v2 színeihez hangolva (csatornánkénti átlag-erősítés, enyhe telítettség-csökkentés,
a nagy léptékű fényátmenetek kisimítása). A nyers letöltések nincsenek a repóban; újragyártáshoz a lenti
csomagokat egy repón kívüli mappába kell letölteni és kicsomagolni.

| Réteg | Forrás | Csomag | Licenc |
|---|---|---|---|
| 0 grass | ambientCG `Grass004` | `Grass004_2K-JPG.zip` | CC0 1.0 |
| 1 dirt | ambientCG `Ground112` | `Ground112_2K-JPG.zip` | CC0 1.0 |
| 2 rock | ambientCG `Rock051` | `Rock051_2K-JPG.zip` | CC0 1.0 |
| 3 path | ambientCG `Ground079S` | `Ground079S_2K-JPG.zip` | CC0 1.0 |
| 4 sand | ambientCG `Ground054` | `Ground054_2K-JPG.zip` | CC0 1.0 |
| 5 snow | ambientCG `Snow014` | `Snow014_2K-JPG.zip` | CC0 1.0 |

Letöltés: `https://ambientcg.com/get?file=<csomag>`; licenc: https://docs.ambientcg.com/license/ (CC0 1.0 Universal,
forrásmegjelölés nem kötelező). Felhasznált térképek: Color, NormalGL, Roughness, AmbientOcclusion, Displacement.
A `terrain_macro.png` (csempézhető zaj a `macro_tex`-hez) generált, nem letöltött.
