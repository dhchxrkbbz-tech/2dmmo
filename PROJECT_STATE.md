# PROJECT_STATE

Mindkét session csak a saját szakaszát írja. A backlog sorrendje egyben a prioritás. Állapotjelölők: `[ ]` nyitott, `[~]` folyamatban, `[x]` kész.

## Blokkolók
- **B:** a Godot 4.x nincs telepítve a gépen. A felhasználó telepíti, vagy a B session tölti le (godotengine.org, standard build).

## A — szerver (main ág)
**Folyamatban:** S-002

**Backlog (M0–M1):**
- [x] S-001 Szervervázat összerakni: `server/` csomag, asyncio WS szerver, 20 Hz-es tick loop, config, Dockerfile és `docker-compose.yml`, pytest.
- [~] S-002 SQLite séma és migrációk (accounts, characters), repository réteg.
- [ ] S-003 Auth: register és login (argon2id), session token, karakterlista és -létrehozás.
- [ ] S-004 `shared/data` v0: classes, abilities (M1-hez), mobs. JSON-séma és betöltő-validátor.
- [ ] S-005 Világszimuláció: input feldolgozása, mozgásvalidálás, snapshotok, AOI, enter/leave world.
- [ ] S-006 Harc: alaptámadás, képességek, cooldown, dodge i-frame, sebzésformula (D-28), halál és respawn (D-18).
- [ ] S-007 Mob AI: idle, aggro, chase, attack, leash, respawn.
- [ ] S-008 Karakterállapot mentése (pozíció, HP; periodikusan és kilépéskor).
- [ ] S-009 Headless bot-kliens a teszteléshez.

**Kész:** –

## B — kliens + asset (`client` ág)
**Folyamatban:** –

**Backlog (M0–M1):**
- [ ] ART-001 `docs/ART_GUIDE.md`: méretek, mértékegység, paletta, anyagok, poligonkeret, rig-konvenció, fájlnevek.
- [ ] C-001 Godot projektváz a `client/` alatt, mappastruktúra, `start_client.bat`.
- [ ] ART-002 Headless Blender pipeline: `tools/blender/`, közös modul (anyag, UV, textúra, GLB export), egy parancsos build.
- [ ] C-002 Hálózati kliens: WebSocketPeer, JSON codec, üzenet-dispatcher a `docs/PROTOCOL.md` szerint.
- [ ] C-003 Login, regisztráció, karakterválasztás és -létrehozás UI.
- [ ] ART-003 Alap humanoid: mesh, rig, animációk (idle, run, attack, cast, roll, hit, death), csatlakozási pontok (fegyver, pajzs, sisak).
- [ ] C-004 Izometrikus kamera, WASD, egérrel célzás, predikció és korrekció, más entitások interpolációja.
- [ ] ART-004 M1-es tartalom: 1 mob (rigged, animált), kard, pajzs, íj, buzogány, alap terep és kellékek.
- [ ] C-005 Harci UI és input: hotbar (LMB/RMB/QERF), dodge, HP-sávok, sebzésszámok, alap VFX.

**Kész:** –

## Requests (B → A)
- –
