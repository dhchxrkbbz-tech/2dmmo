# Haelion

Izometrikus, high fantasy, szerver-hitelesített MMORPG. Kliens: Godot 4.7 (GDScript), szerver: Python 3.12, assetek: Blender 4.5 + Python.

- Játékterv és döntések: [docs/GAME_PLAN.md](docs/GAME_PLAN.md)
- Hálózati protokoll (v1): [docs/PROTOCOL.md](docs/PROTOCOL.md)
- MVP-átvétel: [docs/MVP_ACCEPTANCE.md](docs/MVP_ACCEPTANCE.md)
- Változások: [CHANGELOG.md](CHANGELOG.md)

## Játék (kiadott kliens)

1. Csomagold ki a `haelion-client-0.1.0-win64.zip`-et.
2. Indítsd: `start_haelion.bat [ws://host:port]`. A szervercím sorrendben: az első argumentum, a `HAELION_URL` környezeti változó, végül az alapértelmezett `ws://127.0.0.1:7777`. A `Haelion.exe` közvetlenül is indítható (alapcím vagy `HAELION_URL`).

**Billentyűk:**

| Billentyű | Funkció |
|---|---|
| WASD | mozgás |
| egér | célzás |
| bal gomb | támadás |
| jobb gomb, Q, E, R, F | képességek |
| Space | dodge |
| C | karakterpanel |
| I | inventory |
| L | questnapló |
| M | térkép |
| O | barátok |
| K | aréna |
| G | belépés vagy kilépés a dungeonba egy portálnál |
| T | beszélgetés NPC-vel (kattintással is) |
| Z | loot felvétele (kattintással is) |
| Alt | loot-nevek mutatása |
| Enter | chat |
| Esc | beállítások, illetve a legfelső panel bezárása |
| F1 | az összes billentyű listája |

Jobb klikk egy játékoson, vagy kattintás egy névre a chatben: játékos-menü (trade, barát, whisper, party-meghívás).

## Szerver

### Dockerrel (ajánlott)

```powershell
docker compose up -d --build
```

- Port: 7777 (`HAELION_PUBLISH_PORT`), adat: a `haelion-data` volume.
- Beállítások: másold a `.env.example`-t `.env`-be (admin token, kapcsolatlimitek, logformátum). A `.env` nincs a repóban.
- Leállítás: `docker compose down` (a volume megmarad; `-v` törli az adatbázist).
- Állapot: `docker compose ps` (a healthcheck `healthy`-t mutat).

### Pythonnal (fejlesztéshez)

A repó gyökeréből futtatandó, mert az adatfájlokat a `shared/data` alól olvassa:

```powershell
python -m venv server\.venv
server\.venv\Scripts\pip install -e "server[dev]"
server\.venv\Scripts\python -m haelion_server
```

- Adatbázis: `data/runtime/haelion.db` (`HAELION_DB_PATH`).
- Fejlesztői parancsok (szintállítás, teleport, boss-HP): `HAELION_DEV_CHEATS=1`. Élesben mindig kikapcsolva.
- Tesztek: `server\.venv\Scripts\python -m pytest server/tests -q` (lassú tesztek: `-m slow`).

### Üzemeltetés

- Admin (csak a szerver gépéről, `HAELION_ADMIN_TOKEN` kell): `python -m haelion_server.admin who | kick <név> | ban <fiók|név> [--hours N] | unban | mute <név> --minutes N | unmute | announce <szöveg> | health`. Dockerben: `docker compose exec server python -m haelion_server.admin ...`.
- Mentés: `python -m haelion_server.admin backup <fájl>` (futó szerver mellett is biztonságos); visszaállítás leállított szerveren: `restore <fájl>`.
- Terheléses teszt: `python -m haelion_server.bot --scenario mixed --count 50 --duration 120 --url ws://127.0.0.1:7777` (dev-csalásokkal futó szerver kell).

## Fejlesztés

- Kliens a forrásból: `start_client.bat` (az első indítás importálja a Godot-projektet; a `GODOT` változóval felülírható a Godot útvonala).
- Assetek: `python tools/blender/build.py` (Blender 4.5), hangok: `python tools/audio/build.py` (saját venv, lásd `tools/audio/README.md`).
- Két session dolgozik a repón, a szabályok és a mappa-tulajdonlás a [CLAUDE.md](CLAUDE.md)-ben, az aktuális állapot a [PROJECT_STATE.md](PROJECT_STATE.md)-ben van.
