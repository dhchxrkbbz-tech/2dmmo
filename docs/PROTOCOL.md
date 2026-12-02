# Hálózati protokoll – v0 (M1)

Tulajdonos: A session. Módosítást a B session a `PROJECT_STATE.md` → Requests pontban kér. Ami ebben a dokumentumban nincs leírva, azt egyik fél se használja.

## Szállítás
- WebSocket, szöveges keretek, UTF-8 JSON. Alapértelmezett cím: `ws://localhost:7777`.
- Minden üzenet ugyanabba a burokba kerül: `{"t": "<type>", "d": {...}}`. A kéréseknél opcionális egy `"rid"` mező; ha van, a szerver válasza ugyanazt a `rid`-et adja vissza.
- Hiba esetén a szerver ezt küldi: `{"t":"error","rid":?, "d":{"code":"<CODE>","msg":"..."}}`.
- Koordináták: Godot-tengelyek. A talajsík az X–Z, méterben. A forgatás/célzás (`yaw`) radiánban értendő, Y-tengely körül.
- Szerver tick: 20 Hz. A `tick` egész szám, és a szerver indulásakor nulláról kezdődik.

## Kapcsolat és auth
| Irány | t | d |
|---|---|---|
| C→S | `hello` | `{"proto": 0, "client": "haelion/0.1"}` |
| S→C | `hello_ok` | `{"proto": 0, "tick_rate": 20}`, vagy hibakód: `PROTO_MISMATCH` |
| C→S | `register` | `{"user": str, "pass": str}` |
| C→S | `login` | `{"user": str, "pass": str}` |
| S→C | `login_ok` | `{"account_id": int, "token": str}` (válasz a register és a login kérésre is) |
| C→S | `char_list` | `{}` |
| S→C | `char_list_ok` | `{"chars": [{"id", "name", "class", "level"}]}` |
| C→S | `char_create` | `{"name": str, "class": "warrior"|"ranger"|"cleric"}` |
| C→S | `enter_world` | `{"char_id": int}` |
| S→C | `world_enter` | `{"you": <entity_id>, "region": str, "tick": int, "self": <CharState>}` |

## Játékmenet
| Irány | t | d |
|---|---|---|
| C→S | `input` | `{"seq": int, "move": [x, z], "yaw": float, "act": null | "attack" | "dodge" | "ab1".."ab5", "target": [x, z] | null}` |
| S→C | `snap` | `{"tick": int, "ack": <legutóbb feldolgozott input seq>, "ents": [<EntState>], "gone": [entity_id]}` |
| S→C | `ev` | `{"tick": int, "list": [<Event>]}` |

- A `move` legfeljebb 1 hosszú vektor; a szerver normalizálja és levágja. A kliens legfeljebb tickenként egy inputot küld, a felesleget a szerver eldobja.
- A szerver az aktuális AOI-ra küld delta snapshotot (~40 m-es sugár); az entitás akkor kerül a `gone` listába, ha kilép az AOI-ból.
- **EntState:** `{"id", "kind": "player"|"mob", "proto": str, "pos": [x, z], "yaw", "hp", "hp_max", "state": "idle"|"move"|"attack"|"cast"|"dodge"|"dead"}`. Delta snapshotban a `kind` és a `proto` csak az első megjelenéskor szerepel.
- **Event:** `{"k": "dmg", "src", "dst", "amt", "crit": bool}` · `{"k": "cast", "src", "ab", "target": [x, z]}` · `{"k": "death", "id"}` · `{"k": "respawn", "id", "pos"}` · `{"k": "cd", "ab", "ready_tick"}` (csak a saját játékosnak).
- A sebzést, a cooldownt és a találatot kizárólag a szerver számolja; a kliens csak megjeleníti.

## Verziózás
A `proto` szám törő változásnál nő. A változásokat ebben a fájlban, a változásnapló alatt kell rögzíteni.

### Változásnapló
- v0 (2026-12-02): első vázlat.
