# Hálózati protokoll – v2

Tulajdonos: A session (szerver). Módosítást a B session (kliens) a `PROJECT_STATE.md` → Requests pontban kér. Ami ebben a dokumentumban nincs leírva, azt egyik fél se használja.

Gépi forrás: a `server/protocol_inventory.json` (generálja a `server/src/haelion_server/protocol_dump.py`) a szerver által ismert üzenettípusokat, mezőket, hibakódokat és eseményfajtákat listázza; a hibakódok központi listája a `server/src/haelion_server/net/errors.py` (`ALL`). A két fájl és ez a dokumentum együtt változik.

A táblázatokban a `d` oszlop a mezőket adja meg; a `?` utótag opcionális mezőt jelent. Az "Irány" oszlopban C→S a kliens→szerver, S→C a szerver→kliens üzenet.

## 1 Áttekintés és szállítás

- WebSocket, szöveges keretek, UTF-8 JSON. Alapértelmezett cím: `ws://localhost:7777`. Bináris keret `BAD_MESSAGE` hibát kap.
- Minden üzenet ugyanabba a burokba kerül: `{"t": "<type>", "d": {...}, "rid"?: any}`. A `t` nem üres string, a `d` objektum (hiányzása `{}`-nek számít). A kérésben a `rid` opcionális; ha van, a szerver válasza (és hibája) ugyanazt a `rid`-et adja vissza. A kérésre nem válaszoló, szerver által kezdeményezett keretek (`snap`, `ev`, értesítések) `rid` nélkül mennek.
- Hibakeret: `{"t":"error","rid"?:..., "d":{"code":"<CODE>","msg":"..."}}`. A `code` a 8. fejezet táblázatából való; az `msg` ember által olvasható, nem gépi feldolgozásra való. Hiba után a kapcsolat megmarad (kivéve a lent felsorolt bontásokat).
- Hibás keret (nem JSON, nem objektum, hiányzó vagy üres `t`, nem objektum `d`, egyetlen párosítatlan UTF-16 surrogate, például `\ud83d` escape) `BAD_MESSAGE` hibát ad. Ismeretlen `t` esetén `UNKNOWN_TYPE` jön.
- Koordináták: Godot-tengelyek. A talajsík az X–Z, méterben. A pozíció mindig `[x, z]`.
- Irány (`yaw`): radiánban, az Y-tengely körül; `yaw = atan2(dx, dz)`, azaz az előre-vektor az (x, z) síkban `(sin yaw, cos yaw)`. A `yaw` 0 értéknél a modell eleje (Blenderben −Y) a világban +z felé néz. Égtájakat a protokoll nem definiál. A szerver a `yaw`-t ±π közé hozza.
- Szerver tick: 20 Hz (`dt` = 0,05 s). A `tick` egész szám, a szerver indulásakor nulláról kezdődik. A tick-ráta a `hello_ok.tick_rate` mezőből olvasható.
- A kapcsolat bontása a világból való kilépést jelent (a karakter állapota mentésre kerül).

| Irány | t | d |
|---|---|---|
| S→C | `error` | `{"code": str, "msg": str}` (a kérés `rid`-jével) |

**Bontási (close) kódok:**

| Kód | Mikor |
|---|---|
| 1008 | kézfogás időtúllépés (nincs `hello` 10 s-on belül); 10 s alatt 50 elutasított (`RATE_LIMITED`/`BAD_MESSAGE`) üzenet; `input` árvíz (másodpercenként több mint 60); lassú kliens (a kimenő sor megtelt) |
| 1009 | a túl nagy üzenet (lásd 9. fejezet) |
| 1011 | kezeletlen szerverhiba a kapcsolat kezelésében |
| 1013 | túl sok kapcsolat (IP-nkénti vagy összes limit) |
| 4001 | a kapcsolatot egy adminisztrátor kirúgta (kick); a kliens ilyenkor ne csatlakozzon újra automatikusan |

Az admin csatorna nem része a kliensprotokollnak: a szerver folyamatán belül, külön, kizárólag loopbackre kötött végponton fut, közös titokkal védve; a kliens nem használja, és ez a dokumentum nem írja le.

## 2 Kapcsolat és auth

Az első üzenet a `hello` kell legyen; a kézfogás nélküli kapcsolatot a szerver 10 s után bontja (1008). A sikeres `register` és `login` is hitelesíti a kapcsolatot. Egy újabb `login` ugyanazon a kapcsolaton lecseréli a fiókot és a tokent. A válasz mindig visszaküldi a kérés `rid`-jét.

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `hello` | `{"proto": 2, "client": str?}` | a `proto` egész szám, pontosan 2 | `PROTO_MISMATCH` |
| S→C | `hello_ok` | `{"proto": 2, "tick_rate": 20}` | válasz a `hello`-ra | |
| C→S | `register` | `{"user": str, "pass": str}` | felhasználónév 3–20 karakter, `[A-Za-z0-9_]`; jelszó 8–128 karakter; sikeres esetben `login_ok` a válasz | `INVALID_INPUT`, `NAME_TAKEN`, `RATE_LIMITED` |
| C→S | `login` | `{"user": str, "pass": str}` | hibás belépésből legfeljebb 5 lehet felhasználónevenként 60 s alatt; a hitelesítő adatok ellenőrzése után a kitiltott fiók `BANNED`-et kap, az `msg` a kitiltás lejáratát is tartalmazhatja (unix idő) | `BAD_CREDENTIALS`, `BANNED`, `RATE_LIMITED` |
| S→C | `login_ok` | `{"account_id": int, "token": str}` | a `register` és a `login` válasza is | |
| C→S | `char_list` | `{}` | hitelesítés kell | `NOT_AUTHENTICATED` |
| S→C | `char_list_ok` | `{"chars": [{"id","name","class","level"}]}` | | |
| C→S | `char_create` | `{"name": str, "class": "warrior"\|"ranger"\|"mage"}` | karakternév 3–16 karakter, `[A-Za-z][A-Za-z0-9]*`, kis- és nagybetűtől függetlenül egyedi; legfeljebb 4 karakter fiókonként | `NOT_AUTHENTICATED`, `INVALID_INPUT`, `NAME_TAKEN`, `CHAR_LIMIT` |
| S→C | `char_create_ok` | `{"char": {"id","name","class","level"}}` | | |

A `proto` szám törő változásnál nő; a jelenlegi érték 2 (S-063: törő változás, a proto 1 kliens `PROTO_MISMATCH`-et kap). A kitiltás (`BANNED`) csak a bejelentkezésnél ellenőrződik, a már belépett kapcsolatot az admin csatorna kirúgással (4001) zárja le.

## 3 Világ

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `enter_world` | `{"char_id": int}` | ismeretlen vagy más fiókhoz tartozó karakterre `INVALID_INPUT` | `NOT_AUTHENTICATED`, `INVALID_INPUT`, `ALREADY_IN_WORLD`, `RATE_LIMITED` |
| S→C | `world_enter` | `{"you": <entity_id>, "region": str, "tick": int, "self": <CharState>, "instance"?: str}` | válasz az `enter_world`-re (a `rid` visszajön); utána azonnal `inventory`, `quest_log`, `friends` jön | |
| S→C | `region_change` | `{"region": str, "you": <új entity_id>, "self": <CharState>, "instance"?: str, "arena"?: {"mode","team"}}` | lásd lent | |
| S→C | `snap` | `{"tick": int, "ack": int, "ents": [<EntState>], "gone": [entity_id]}` | lásd lent | |

A `you` mező a világbeli entity id, a CharState `id` mezője a karakter id-je; a kettő nem ugyanaz. Az entity id minden régióváltáskor megváltozik, és az összes régióban egyedi.

**`world_enter`:**
- A `self` mentett `pos`, `yaw` és `hp` értékeket tartalmaz. Új karakter, ismeretlen régióban lévő karakter, érvénytelen mentett pozíció vagy 0 HP esetén a spawnponton jelenik meg, teli HP-val (új karakter a `haelion` világ spawnpontján, a főváros piacterén).
- Ha a karakter élő instance-ban volt, oda tér vissza (`instance` mezővel, például `crypt_of_whispers#3`; a `region` ilyenkor a template id-je). Ha az instance már nem létezik, a portálnál jelenik meg.

**`region_change`:**
- Jön dungeon be- és kilépéskor, aréna be- és kilépéskor és `dev_goto`/`dev_warp` régióváltáskor. A játékvilág egyetlen folyamatos régió (`haelion`, D-35/D-36): a helyek között (város, Greenvale, Ember Wastes) nincs kijárat és nincs `region_change`, a halál utáni újraéledés is a világon belül marad (az `ev` `respawn` eseménye állítja a pozíciót). Az aktív régiók: `haelion` (a világ) és a dev `sample`; instance-template: a dungeonok, a raid és az aréna.
- A kliens törli az összes régi entitást, betölti az új régió JSON-ját (instance esetén a `region` template id alapján), és a predikciót a `self.pos` értékre állítja. Utána friss snapshotok jönnek. Az `inventory` nem jön újra.
- Az `instance` mező csak instance-on belül szerepel. Az `arena` mező csak aréna-meccsben (lásd 6.15).
- A `lockouts` a `self`-ben van (lásd 6.10), mint a `world_enter`-ben.

**CharState:**
```
{"id": char_id, "name", "class", "level", "hp", "hp_max", "stamina", "stamina_max", "pos": [x, z], "yaw",
 "attributes": {"str","dex","int","vit"},
 "derived": {"attack","defense","crit","atk_speed","hp","resist","dodge"},
 "abilities": [ability_id] (ab1..ab8, = loadout.bar), "loadout": {"bar": [ability_id]} (1..8 elem), "xp", "xp_next", "free_points",
 "sets": [{"id","count","active":[küszöb]}],
 "waypoints": [waypoint_id],
 "lockouts": [{"raid","until"}],
 "arena": {"1v1": rating, "3v3": rating}}
```
- Az `attributes` már a kiosztott pontokat is tartalmazza. A 60. szinten az `xp_next` értéke 0.
- Az arénában a `derived` a normalizált statokat mutatja (lásd 6.15).
- A `sets` a felszerelt szetteket adja (lásd 6.2).

**Snapshot (`snap`):**
- Csak akkor megy ki, ha változott valami, vagy ha változott az `ack` (az utolsó feldolgozott input `seq`), vagy a saját stamina. A játékos saját entitása is benne van.
- Saját harci állapot: a `snap` felső szintjén `"combat": {"target", "auto", "pause"}`, csak változáskor (az első snapshotban mindig); lásd 4. fejezet, "Saját harci állapot".
- Saját stamina: a `snap` felső szintjén `"stamina": int, "stamina_max": int` (egészre kerekítve), csak akkor, ha a kerekített `stamina` változott az előző snapshot óta (az első snapshotban mindig). Hiánya: nem változott. A kezdőérték a CharState-ben jön.
- A delta snapshotot az AOI-ra (~40 m-es sugár) küldi a szerver. Új entitás első megjelenésekor teljes állapot megy, utána csak a megváltozott mezők a `pos`, `yaw`, `hp`, `hp_max`, `state`, `eq`, `jy` közül. Az AOI-ból kilépő entitás a `gone` listába kerül.
- A `pos` 0,01-re, a `yaw` 0,001-re kerekítve megy. Az EntState `yaw` mindenkinél (játékos, mob, NPC) a test iránya (testtartás), nem a célzás iránya (lásd 4. fejezet, Irány).
- Ha a kliens nem győzi a fogadást, a szerver 1008-as kóddal bontja a kapcsolatot.

**EntState:**
```
{"id", "kind": "player"|"mob"|"npc"|"loot", "proto": str, "pos": [x, z], "yaw",
 "hp", "hp_max", "state": "idle"|"move"|"swim"|"attack"|"cast"|"fall"|"dead", "eq": {slot: model_id},
 "name"?: str, "char_id"?: int, "level"?: int, "boss"?: true, "elite"?: true, "night"?: true, "pvp"?: true, "team"?: int, "rarity"?: str, "jy"?: float, "fy"?: float|null}
```
- `fy` (több szint, S-060): a lábtalaj abszolút y-ja méterben (0,01-re kerekítve), csak akkor van jelen, ha az entitás decken áll vagy esik; a teljes (első) bejegyzésben hiányzik, ha a talajon áll (a magasságot ilyenkor a kliens a terepből mintázza); változáskor delta-ként jön, a talajra visszalépéskor `fy: null`. Esés közben az aktuális zuhanó y. A `jy` továbbra is a lábtalaj fölötti offset (abszolút ugrás-y = `fy` + `jy`, vagy terepmagasság + `jy`). Új `state` érték: `"fall"` (esés a deck nyílt széléről, lásd 3.x „Decks”).
- `jy` (ugrás, S-050): a játékos magassága méterben a talaj fölött (0,01-re kerekítve; offset, nem abszolút y: a talajmagasságot a kliens mintázza a terepből). A teljes (első) bejegyzésben csak akkor van meg, ha > 0 (hiánya: 0); változáskor delta-ként jön, a landoláskor `jy: 0`. Interpolálni kell, mint a `pos`-t (100 ms-os puffer). Csak játékosnál lehet nem nulla.
- A `kind` és a `proto` csak az első megjelenéskor szerepel. A `name`, `boss`, `team` és `rarity` szintén csak az első megjelenéskor. A `pvp` a teljes (első) bejegyzésben csak `true` értékkel van meg (hiánya: `false`), és változáskor delta-ként jön (`pvp: true|false`), mert a zónahatár átlépésével változik.
- `name` és `char_id`: játékosnál (`kind:"player"`) mindig benne van; a karakter neve (névcímkéhez) és id-je (`trade_request`, `party_kick` és hasonló hívásokhoz). A `char_id` nem azonos az entity id-vel.
- `level` (S-064): csak játékosnál (`kind:"player"`); a karakter szintje, a teljes (első) bejegyzésben mindig benne van, szintlépéskor delta-ként jön (`{id, level}`, az AOI `level` eseménnyel együtt). Mobnál nincs ilyen mező: a mob szintje a `proto`-ból ismert (`mobs.json` `level`).
- Barát vagy ellenség: külön mező nincs. A kliens a `party` üzenet tagjaiból (`char_id`, `name`) és az aréna `team` mezőjéből számolja, hogy kit jelöl barátként.
- `proto`: játékosnál az osztály id-je, mobnál a mob id-je (például `skeleton_warrior`), NPC-nél az NPC id-je, lootnál az item base id-je vagy `"gold"`.
- `eq`: `{slot: model_id}` a `weapon`, `offhand`, `helmet`, `chest`, `gloves`, `boots` slotra (a gyűrű nem látszik). Az entitás első megjelenésekor mindig benne van (mobnál, NPC-nél, lootnál és üres felszerelésnél `{}`); ha változik, a teljes dict újra elküldésre kerül.
- `boss: true`: a boss mob (`kind:"mob"`).
- `elite: true` + `name`: a generált elit mob (`kind:"mob"`, élő világ, LW-A2): a tábor vezére, saját névvel (például `"Grikk the Cutpurse"`); a `proto` az alapmob (a `mobs.json` `rank` ettől még `normal`), a kliens aranykeretet és a nevet rajzolja. A `mobs.json` `rank:"elite"` mobokhoz nem jön `elite` mező (azok a `proto`-ból ismertek).
- `night: true`: az éjszakai réteg mobja (`kind:"mob"`): éjjel előhívott vagy megerősített tábor tagja; a megölése éjszakai loot-bónuszt ad (a `death` esemény `night` mezője). A kliens ezzel jelölheti (izzó szem, lila keret).
- Vadállatok (`mobs.json` `wildlife`: `flee` | `retaliate`, például `deer`, `rabbit`, `wild_boar`) külön mezőt nem kapnak: normál `kind:"mob"` entitások, a `proto`-juk adja a modellt (`animal_deer`, `animal_rabbit`, `animal_boar`). A `flee` állatok a játékos közeledtére elfutnak (`state:"move"`), a `retaliate` (vaddisznó) csak sebzés után támad.
- `pvp: true`: játékosnál a PvP-zónában (a safe pontjain kívül) vagy arénában. `team`: arénában a csapat száma.
- `rarity`: csak `kind:"loot"` esetén, az item ritkasága.
- NPC entity (`kind:"npc"`): statikus, nem támadható; `hp`/`hp_max` mindig 1, `state:"idle"`, `eq:{}`: tartalmatlan, a kliens hagyja figyelmen kívül. A modell az `npcs.json` `model` mezője, a név az `npc_dialog`-ban jön.
- Loot entity (`kind:"loot"`): csak a gazdája snapshotjában jelenik meg; a `hp`, `state`, `eq` tartalmatlan; 60 s után eltűnik (`gone`).

### 3.1 Decks (több szintű járófelületek, S-060)

A `shared/world/<map>/decks.json` (opcionális; a kliens és a szerver ugyanazt tölti be, a térbeli indexet mindkettő maga építi) a fa-város szintjeit írja le. Metrikus, y felfelé, 0,01-re kerekített értékek. A `shared/data/deck_vectors.json` közös teszt-vektorokat ad (a `floor`, `step`, `land`, `sight` és `rails` kulcsok), amelyeket mindkét oldal lefuttat a saját implementációján.

```
{"version": 1, "surfaces": [
  {"id": "plat_a", "kind": "poly", "pts": [[x,y,z], ...], "edges": ["rail"|"open"|{"link": id}, ...], "mat"?: str},
  {"id": "ramp_1", "kind": "strip", "pts": [[x,y,z], ...], "width": m, "sides": [e, e], "ends": [e, e], "mat"?: str},
  {"id": "patch", "kind": "mesh", "tris": [[[x,y,z],[x,y,z],[x,y,z]], ...], "open"?: [[tri, edge], ...], "mat"?: str}]}
```
- Azonosító: `[a-z0-9_]+`, egyedi. `mat` (nem kötelező): `wood`\|`stone`\|`rope`\|`bark`\|`moss`; a szerver figyelmen kívül hagyja.
- `poly`: 3..32 csúcs, az xz-vetület egyszerű sokszög, a csúcsok egy síkon (a szerver betöltéskor ellenőrzi, 0,02 m); a magasság a síkból jön (az első három, xz-ben nem egy egyenesbe eső csúcson át). `edges[i]` a `pts[i]` → `pts[i+1]` élet írja le (az utolsó a `pts[n-1]` → `pts[0]`).
- `strip`: legalább 2 középvonal-pont, állandó `width`. A járható terület az illesztett négyszögek uniója: az oldalvonalak a középvonal pontjaiban gérvágottak (mitred): a 0. oldal („bal”) a menetirány `(dx, dz)` vektorának `(-dz, dx)` irányú eltolása, a pontbeli eltolás `width/2 · (n1 + n2) / max(1 + n1·n2, 0,25)` (`n1`, `n2` a szomszédos szakaszok egységnormálisai; a végpontokon a szakasz normálisa), így a kanyarokban nincs rés. A négyszög `i` a `L[i], L[i+1], R[i+1], R[i]` sarkokkal; a magasság a szakaszra vetített pont szerinti lineáris interpoláció (`t` 0..1-re vágva). `sides` = [bal, jobb], `ends` = [kezdet, vég].
- `mesh`: csak ahol kell; a belső élek megosztottak, minden nem megosztott határél `rail`, kivéve az `open` listában megadott `[háromszög, él 0..2]` párokat.
- Él: `"rail"` (fal, mindenkit megállít), `"open"` (le lehet lépni: ott esik a játékos), `{"link": id}` (egy síkban csatlakozik a másik felülethez; a futásidő nem használja, a generátor ellenőrzi az összeérést). A 2,5 m-es fejmagasság és a rámpa-lejtés (`balance.terrain.max_slope_deg` alatt) generátor-ellenőrzés, nem futásidejű szabály.
- **Padlószabály** (mindkét oldalon azonos): a `(x, z)` pont padlója a legmagasabb olyan felület (deck vagy terep), amelynek magassága ≤ `y + 0,5` (`y` az entitás aktuális padlómagassága, `+ 1e-6` tűréssel); egyenlő magasságnál a deck nyer. Egy pont akkor tartozik a felülethez, ha a sokszögön belül van, vagy a határától legfeljebb `EPS` = 0,02 m-re (zárt határ; a vektorok nem tesznek pontosan `EPS`-re eső pontot). Lépés (`step`): a cél padlója `h` ≥ `y − 0,5` esetén járható (`walk`), mélyebb esetén `fall` (nyílt szél), ha minden felület magasabb, mint `y + 0,5`: `block`. Földetérés (`land`): a legmagasabb felület, amely ≤ `y` (lépésfelfelé nélkül). A lejtést nem a futásidő méri: felületi tulajdonság, a generátor ellenőrzi; felületek között csak a `step_up`/`step_down` (0,5 / 0,5 m) számít.
- **Terep a terepen:** ha az entitás a talajon áll, és a lépés célja is terep, a mozgás pontosan a régi (`can_step`, nincs magasságkülönbség, nincs esés, nincs szintsáv). Decken `can_step` nem fut. A mobok szabálya: a talajon született mob soha nem lép deckre; a deck-en született (`mob_spawns[].y`) mob padlója `balance.deck.level_band_m` (2 m) sávban marad a spawn padlója körül, és soha nem lép le nyílt szélen.
- **Korlátok (rail) collider**: minden `rail` élből egy elforgatott doboz, azonos a kliensnél: középpont az él felezőpontja (xz), hosszanti tengely az él mentén, fél hosszúság = él hossza / 2 + 0,1, fél vastagság 0,1 (vastagság 0,2 m), y-tartomány `[min(y_a, y_b), max(y_a, y_b) + 1,1]` (az él két végpontjának y-ja). A sarkokban a dobozok átfednek.
- **Collider magasságtartomány** (`objects.json` `collision`): minden alakzat kaphat `"y0"`, `"y1"` (abszolút y, méter) mezőt; hiányukban a tartomány végtelen, mint eddig (ezért a deck-térképeken az objektumoknak explicit tartomány kell). Egy collider akkor hat egy entitásra, ha tartománya átfedi a testét (`[padló + 0,3, padló + 1,8]`). Kör alakzat kaphat `"profile": [[y, r], ...]` mezőt (növekvő y; a sugár lineárisan változik a minták között, azokon kívül állandó; ilyenkor `r` elhagyható): a lekerekített törzs sugara a test magasságtartományán vett maximum. A régi alakzatok változatlanok.
- **Esés** (a nyílt szélen túl): a játékos `state: "fall"` állapotba kerül (`fy` az aktuális zuhanó y), `balance.fall.gravity` (m/s²) gyorsulással, legfeljebb `terminal_mps` sebességgel esik, vízszintesen `air_control` szorzóval irányítható. Földetéréskor (a legmagasabb felület ≤ aktuális y) egy `fall` esemény jön. Sebzés: ha `drop = from_y − to_y > safe_m`, a levont HP = `hp_max · min(cap_pct, per_m_pct · (drop − safe_m))` (kerekítve), de a HP soha nem megy `min_hp` alá (az esés nem öl), egy sebző földetérés után `immune_s` másodpercig nincs újabb esés-sebzés; vízbe (`wade_depth` alatti terepmélység fölött) érkezéskor nincs sebzés. Esés közben nincs ugrás, a cast megszakad, a támadás-lassítás marad. A mobok nem esnek le.
- **Harc a szintek között** (S-060 hatóköre): a látóvonal (mob-érzékelés, lövés-vonal, közelharci ív fala) akkor is, ha az egyik fél deckre áll vagy esik, a szemmagasságok (`fy + 1,5`) közti egyenesen mintavételez: egy felület, amelynek magassága a mintavételi szakasz y-tartománya `[min − 0,3, max + 0,4]` között van, a látást elvágja (padló, illetve alulnézet). Két, talajon álló entitás között a vonal marad 2D. A testütközés (kilökés) csak azonos szinten hat (a padlómagasságok különbsége legfeljebb 1,5 m, ha deck érintett). A lövedék/körhatás/közelharc magasságküszöbei a célzáskövető harccal (S-063) érkeznek.
- `mob_spawns[].y` (nem kötelező): a spawn padlómagassága; ha egy deck ezen a ponton `y + 0,5`-en belül van, a mob azon születik (`home_fy`).
- Új `balance` kulcsok: `balance.deck.level_band_m`, `balance.fall.{safe_m, per_m_pct, cap_pct, immune_s, min_hp, gravity, terminal_mps, air_control}`.
- A mentett pozíció csak `(x, z)`: bejelentkezéskor a játékos a talajon (terepen) kezd, egy deck fölötti `(x, z)`-n is.

## 4 Input és harc

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `input` | `{"seq": int, "move": [x, z], "yaw": float, "act"?: null\|"ab1".."ab8", "select"?: int\|null, "auto"?: bool, "sprint"?: bool, "jump"?: int}` | lásd lent | `NOT_IN_WORLD`, `INVALID_INPUT` |

A harc célkijelölés-alapú (S-063, D-63, `proto` 2): nincs célkereszt, nincs `target` pont, nincs `strafe`, `dodge_dir`, és megszűnt az `attack`, `attack2` és `dodge` akció. A szerver a saját kijelölt célpontját tartja (`sel`); az alaptámadás (auto-attack) a kijelölt ellenfélre automatikusan megy, a képességek (`ab1`..`ab8`) a kijelölt célpontra vagy önmagukra hatnak. A régi mezőket (`target`, `strafe`, `dodge_dir`) a szerver figyelmen kívül hagyja, a régi `act` értékek (`attack`, `attack2`, `dodge`) `INVALID_INPUT`-ot adnak.

**Ütemezés:**
- Amíg a játékos a világban van, a kliens pontosan 50 ms-onként küld egy inputot (egy tickhez egyet), akkor is, ha `move` = [0, 0]. A szerver tickenként egy inputot dolgoz fel; ha egy tickre nem érkezik input, abban a tickben nincs mozgás, az inputot nem ismétli meg.
- A sorban legfeljebb 3 input várakozhat, a legrégebbi esik ki. Az elavult vagy már feldolgozott `seq` értékeket a szerver figyelmen kívül hagyja.
- Másodpercenként 60-nál több input esetén a szerver 1008-as kóddal bont. Az `input` nincs a közös rate limit alatt.
- A `move` hosszát a szerver legfeljebb 1-re vágja. A kliens predikciója pontosan ezt a lépést szimulálja: `class move_speed × dt`, ütközéssel együtt, ugyanazzal a régió-JSON-nal.
- A `yaw` a kamera iránya, nem a test iránya (kijelölt célpont nélkül a test a mozgás irányába néz, lásd az Irány pontban).
- Az `act` értéke csak `null` (vagy hiányzik) vagy `ab1`..`ab8` lehet (a CharState `loadout.bar` sorrendje; a mező sávja legfeljebb 8 elem); minden más `INVALID_INPUT`.
- A `select` opcionális: egész entitás-id (0..2^62, bool nem), vagy `null`. Hiányzó mező: a kijelölés változatlan (ragadós). `null`: törli a kijelölést. Egy id: a szerver kijelöli, ha az entitás létezik, él, az AOI-ban van, nem a játékos maga, és nem loot; érvénytelen id esetén szó nélkül a régi kijelölés marad. Nem egész, negatív, bool vagy túl nagy érték `INVALID_INPUT`. Ellenséges (támadható) célpont kijelölése az `auto`-t igazra állítja; barát (party-tag, más játékos nem PvP-ben) vagy NPC kijelölése sosem indít auto-attackot (`auto` hamis marad); az NPC-interakció a meglévő üzenetén megy. A kijelölés megszűnik (`combat.target` = `null`), ha a célpont meghal, eltűnik, elhagyja az AOI-t, a játékos meghal, vagy régiót vált (`adopt`).
- Az `auto` opcionális bool (ragadós, alapértéke igaz): az alaptámadás automatikus ismétlése (az 1-es billentyű kapcsolója). Nem bool érték `INVALID_INPUT`. A kapcsoló tartja az értékét kijelölésváltáskor is, kivéve a fent leírt barát/NPC-kijelölést (hamisra állítja) és az ellenséges kijelölést (igazra állítja).
- A `sprint` opcionális (alapértéke `false`): `true`, amíg a futás gombja (Shift) nyomva van; nem bool érték `INVALID_INPUT`.
- A `jump` opcionális, nem negatív egész nyomásszámláló (S-050): a kliens billentyűnyomásonként eggyel növeli. A szerver csak akkor indít ugrást, ha az érték eltér az utoljára látottól (és a játékos a földön van, nincs `balance.jump.cooldown_s` hátra, nem úszik, nem kábult, és nem castol: cast alatt az ugrás megtagadott); ugyanaz az érték többször is küldhető (3 inputban ismételve a sor eldobása ellen), nem indít újabb ugrást. Az ugrás mindig elérhető, harcban is, és `balance.jump.stamina_cost` staminát fogyaszt, de stamina híján sem tagadja meg a szerver (0-ig fogy, a `sprint` tiltását nem váltja ki). Az ugrás csak a `jy` magasságot adja: falon, akadályon, meredek lejtőn és a világ peremén nem visz át, nincs benne i-frame, a sebzés és az akciók változatlanok; az alaptámadás és az azonnali képesség levegőben is használható. Az ív a `balance.jump` szerint determinisztikus: `jy(n) = 4 * height_m * (n/N) * (1 - n/N)`, ahol `N = round(duration_s * 20)` és `n` az ugrás kezdete óta eltelt tickek száma (az indulás ticken `n = 1`). Nem szám, negatív vagy bool érték `INVALID_INPUT`.

**Futás és stamina (PT-A1):**
- Alapból séta (`move_speed_mps`). Ha `sprint` igaz és a `move` nem nulla, a lépés sebessége × `balance.player.sprint_mult` (1,6), és a stamina `balance.stamina.sprint_drain_per_s` (20/s) ütemben fogy. Álló helyzetben a `sprint` nem fogyaszt.
- Nincs futás mélyvízben (`swim`), az azonnali képesség lassító ablakában (lásd lent), hátrálás közben (lásd lent), cast, kábulás és halál alatt (ilyenkor a lépés séta, vagy nincs lépés), és stamina nélkül sem.
- Kimerülés: ha a futás 0-ra viszi a staminát, a futás addig tiltott, amíg a stamina el nem éri a `stamina.sprint_resume` értéket (20); addig a `sprint: true` séta.
- Visszatöltés: az utolsó fogyasztás (futás vagy ugrás) után `stamina.regen_delay_s` (1 s) múlva `stamina.regen_per_s` (15/s), legfeljebb `stamina.max` (100). Újraéledéskor a stamina teli.

**Irány (D-31, D-32):** a szerver tickenként így állítja az entitás `yaw`-ját (az EntState-ben a test iránya):
- Van kijelölt célpont (`combat.target` nem `null`): a test `yaw`-ja az input `yaw`-ja (a kamera iránya), a szerver nem forgatja a célpont felé; a támadás és a képesség a célpont felé néző (lásd Harc, arc-szabály) játékosnál indul. Nincs kijelölés: ha a `move` nem nulla, a test a mozgás irányába néz (`atan2(dx, dz)`); különben a `yaw` nem változik.
- Hátrálás (kijelölt célponttal): ha a mozgás iránya több mint 100°-kal tér el a test `yaw`-jától, a lépés sebessége × `balance.combat.backpedal_mult` (0,6), és nincs futás (a `sprint` nem gyorsít és nem fogyaszt staminát). A 80..100°-os oldalazás teljes sebességű, és a `sprint` megengedett. Kijelölés nélkül nincs hátrálási szorzó.
- Lassítás (S-054, módosítva): az automatikus alaptámadás (auto-attack) lendülete nem lassít és nem rögzít. A cast idő nélküli (azonnali, `cast_time_s` 0 vagy hiányzó) játékos-képesség felkészülése alatt a lépés sebessége × `balance.combat.attack_move_mult` (alapérték 0,5; a képesség opcionális `move_mult` mezője felülírja), és nincs futás; az ablak `balance.combat.action_root_ms` ideig tart (alapérték 200, megengedett 0..1000, ticketre `round(ms / 50)`, `slow_until = indulási tick + ticks + 1`). Víz- és bokorszorzók a lassítással szorzódnak. A cast idővel rendelkező képesség alatt a játékos nem mozoghat (rögzít, lásd lent), és az ugrás megtagadott. A kliens predikciója ugyanígy szimulálja. A mobok a felkészülés (`windup`) alatt állnak (rögzítettek).
- Mob: mozgás közben a `yaw` a mozgás iránya; támadáskor és képességnél a célra fordul, és ugyanúgy rögzítve van. Az NPC áll, a `yaw`-ja nem változik.

**Terep és test (D-39..D-41, D-44):** terepes régióban (`terrain` mező, lásd 7. fejezet) a szerver a következő szabályokat alkalmazza; a pozíció protokollja nem változik (a kliens az Y-t ugyanabból a magasságtérképből számolja):
- Lejtő: az a lépés, amelynek célpontjában a lejtő-raszter (`slope`) értéke, vagy a lépés mentén a magasságkülönbség meredeksége meghaladja a `balance.terrain.max_slope_deg` értéket (40°), nem hajtódik végre, felfelé és lefelé sem (a játékos a járható tengely mentén csúszik tovább). Aki már meredek talajon áll, csak elhagyhatja azt: lefelé, vagy kevésbé meredek cellára léphet.
- Világ pereme: ha a térkép `features.json`-ja tartalmaz `walk_bounds` mezőt (poligon `[[x, z], ...]` vagy `{"circle": [cx, cz, r]}`), azon kívül nem lehet állni; különben a régió `bounds` téglalapja `balance.terrain.edge_margin_m`-rel (24 m) beljebb húzva a határ. A peremen túli lépés a perem mentén csúszik (mint az akadályoknál); a peremen kívül mentett pozíció belépéskor a spawnpontra kerül. Csak terepes régióra vonatkozik.
- Ütközés: a `objects.json` ütközői akadályok (kör, és a tárgy helyi tengelyeiben, `yaw`-nal elforgatott box); a bokor (`solid: false`, `slow`) nem blokkol, a mozgást `slow`-szorzóval lassítja.
- Víz (a vízmélység-térkép szerint; híd fedélzetén nincs víz): `shore_depth_m` alatt nincs hatás; `wade_depth_m`-ig (0,9 m) a sebesség × `wade_mult` (0,6); `wade_depth_m` és `swim_depth_m` (1,2 m) között a szorzó simán `swim_mult`-ra (0,7) megy át; `swim_depth_m` fölött az állapot `swim` (mozgás és tétlenség közben is), sebesség × `swim_mult`. `swim` alatt az `attack`, az `ab1`..`ab5` és a `dodge` akció el van dobva (mintha kábult volna a játékos; a mozgás él). A mélyvízből kiérve az állapot visszatér `move`/`idle`-re. A mobok mélyvízbe nem lépnek.
- Testek: a játékosok és a mobok nem fedhetik egymást (kör, sugár `balance.body.player_radius_m` 0,4 m, mobnál `mob_radius_m` × a mob `scale`-je); az átfedést a szerver tickenként szétlöki (felét-felét; a boss nem mozdul), és az akadályokba nem lökheti bele. A party-tagok is blokkolnak. Dodge közben az entitás áthalad. A kliens predikciója ezt nem szimulálja, a szerver pozíciója a hiteles.

**Harc:**
- Célkijelölés-alapú harc (S-063): a szerver mindent a kijelölt célponttal (`sel`) számol; a kliens nem küld célpontot vagy irányt. A saját állapot a `snap.combat` mezőben (4. fejezet vége) érkezik.
- Alaptámadás (auto-attack): amíg `auto` igaz és van ellenséges kijelölés, a szerver tickenként ellenőrzi a feltételeket, és az `interval_s / atk_speed` ütemben csapást indít. A feltételek ebben a sorrendben, az első meg nem felelő a `combat.pause` értéke és a csapás vár (újra teljesülésnél magától folytatódik, a kijelölés megmarad): `range` (az él-távolság, azaz a 3D középpont-távolság mínusz a célpont sugara, a `range`-nél nagyobb; deckeknél a magasság is számít), `los` (a láthatóságot fal, ütköző vagy deck-padló zárja; deck nélküli, terep-terep szakaszon csak 2D), `facing` (a célpontnak a test `yaw`-ja körüli `balance.combat.front_deg` (180°, azaz ±90°) szögön belül kell lennie, 2D), `target` (a kijelölt már nem támadható). A csapás felkészülése (`windup_s`, hiányában `balance.combat.windup_melee_s` 0,25 vagy lövedéknél `windup_ranged_s` 0,3) alatt `cast` esemény jön; a hatás a felkészülés végén dől el. A hatótáv, a LOS és a szög csak a felkészülés kezdetén számít; a találat tickjén a szerver csak azt nézi, hogy a célpont még létezik és él: ha nem, `miss` esemény (`why: "gone"`) jön, különben a találat vagy `dodge` miatti `miss` dől el. A csapás nem lassít és nem rögzít (a lassítás csak az azonnali képességekre vonatkozik). Ha a játékos castol (cast idős képesség), az alaptámadás időzítője megáll és utána folytatódik (nem nullázódik).
- Képességek (`ab1`..`ab8`): a CharState `loadout.bar` sorrendjét követik (legfeljebb 8). Nincs globális visszatöltés (GCD), csak a képesség saját cooldownja; felkészülés (windup vagy cast, a saját csapásé is) közben új képesség nem indul el, de a gombnyomás sorba kerül (képesség-sor, S-064): játékosonként egyetlen várakozó nyomás van, a legutóbbi felülírja az előzőt (a sor a csapás- és a cast-felkészülés alatt is töltődik). A szerver a felkészülés végét jelentő első tickben futtatja le, az automatikus csapás előtt, a szokásos ellenőrzésekkel (cooldown, kijelölés, `range`, `los`, `facing`) a lefuttatás pillanatában; ha bármelyik nem teljesül, a megszokott `deny` jön ekkor (és nincs cooldown). A sor legfeljebb `balance.combat.ability_queue_s` (1,0 s) ideig vár; ha addig a felkészülés nem ért véget, a nyomás eldobódik és `deny` `busy` jön. Halál, teleport, esés, régióváltás törli a sort; a kábulás megszakítja a felkészülést, ilyenkor a várakozó nyomás a kábulás tickjében fut le, és `deny` `busy` jön (nincs más válasz a sorba állításra). Alakzatok (`abilities.json` `shape`): `target` (egy kijelölt ellenfél, `range`), `projectile` (célkövető lövedék, opcionális `splash` sugárral), `circle` (`centre`: `"target"` a kijelölt célpont körül, `range` távolságon belül, vagy `"self"` a lövő körül, nem kell hozzá kijelölés; `radius`, `max_targets`, alapértéke `balance.combat.circle_max_targets` 8, a legközelebbiek). A gyógyítás (`heal_pct`) a kijelölt barát játékosra, hiányában a lövőre megy, sosem téveszt, és nem kér irányt vagy LOS-t (csak hatótávot). A képesség ellenséges alakzatainál a kijelölt ellenséges célpont kötelező (kivéve a `self` kört): `deny` `target`; a feltételek a `range`, `los`, `facing` okokkal ugyanúgy csak az indításkor számítanak. A `cd` esemény `ab` mezője a képesség azonosítója; az alaptámadás `cast`/`dmg`/`miss` eseményében `ab` = `"attack"`. A mage alaptámadása a viselt fegyver típusától függ (`classes.json` `weapon_basic`).
- Cast idős képesség (`cast_time_s` > 0): a felkészülés alatt a játékos nem mozoghat (a kábulás megszakítja), és az ugrás megtagadott; az azonnali képesség felkészülése alatt a fenti lassítás él. Ha a célpont a felkészülés alatt meghal vagy eltűnik, a hatás helyén `miss` (`why: "gone"`) jön.
- Lövedék (`shape: "projectile"`; játékosnál és mobnál): célkövető. Induláskor `proj` esemény; a lövedék tickenként a célpont aktuális helye felé repül `speed` m/s sebességgel, falakon és deckeken át (a LOS-t csak az indításkor ellenőrzi a szerver), és `PROJECTILE_RADIUS` (0,3 m) + a célpont sugara távolságban `proj_end` (`why: "hit"`) és a találat jön. Ha a célpont eltűnik vagy meghal, `proj_end` `why: "lost"` (nincs sebzés); ha a lövedék a hatótáv 1,5-szeresét megtette, `why: "range"`. A `splash` (opcionális sugár) a becsapódás körül a további ellenségeket is sebzi. Nincs átszúrás (`pierce` megszűnt).
- HP-regeneráció (S-065): a szerver minden élő játékosnak lassan, folyamatosan visszatölt `hp_max` százalékában (`balance.hp_regen`: `in_combat_pct_per_s` 0,5, `out_combat_pct_per_s` 5,0 – kb. 20 s üresről tele –, `out_combat_delay_s` 5,0). „Harcban” van az a játékos, aki az utolsó `out_combat_delay_s` alatt sebzést okozott, sebződött (a `miss` is számít), vagy ellenséges felkészülés (`cast`) célpontja volt. Halottnál, eséskor és aréna-párbajban nincs regeneráció. Új mező nincs: az EntState `hp` (AOI) és a saját állapot a megszokott módon frissül, ezért a `hp` delta gyakrabban jön.
- Dodge-stat (a mozgásos dodge helyett): minden sebző találat előtt a szerver a célponton eldobja a kitérést: `min(cap, base + dex × dex_per_point + a felszerelés dodge-értéke)` (`balance.dodge_stat`: `base` 0,05, `dex_per_point` 0,001, `cap` 0,3) játékosnál; mobnál a `mobs.json` `dodge` mezője, hiányában `balance.dodge_stat.mob_by_rank` (`normal` 0,03, `elite` 0,05, `boss` 0,03; a generált elit tábormob `elite`). A dobás a kritikus és a sebzés előtt van; kitérésnél `miss` (`why: "dodge"`) jön, nincs sebzés, hatás (kábulás, taszítás) és kritikus; a mobnál a támadó +1 fenyegetést kap, és a harc-időzítő frissül. A gyógyítás sosem téveszt; nulla esély esetén nincs dobás. A játékos `dodge` értéke a `stats.derived.dodge` mezőben (törtszám) érkezik.
- Halál, kábulás és cast közben a szerver az inputot nyugtázza (`ack`), de a mozgást, akciót és yaw-t a lock szerint eldobja (a kijelölés és az `auto` kapcsolók ilyenkor is érvényesek). Az akció `deny` eseménye (5. fejezet) a visszautasítás okát adja, maximum okonként 0,5 s-onként egyszer.
- Amikor egy támadás vagy cast lezárul, az állapot `attack`, amíg a következő input `move` vagy `idle` állapotot nem hoz.
- A sebzést, a cooldownt és a találatot kizárólag a szerver számolja; a kliens csak megjeleníti.
- Halál: a halott játékos 5 s múlva éled újra a régió várospontján, teli HP-val. A halott mob 2 s múlva a `gone` listába kerül, és a `respawn_s` letelte után ugyanabban a spawncsoportban jelenik meg újra.
- Safe régióban (`safe: true`) a szerver szó nélkül eldobja a támadást és az `ab1`..`ab8` akciót; mozogni lehet.
- Mob-AI (S-055, S-063; a boss kivételével minden mobra): a mob az üldözésben `balance.ai.chase_speed_mult` (0,9) szorzóval lassabb, az alaptámadás ideje `balance.ai.attack_interval_mult` (1,25) szorzóval hosszabb. A mob a célpontja felé fordul, és azt támadja: az alaptámadás és minden képessége a mob célpontjára megy (nincs irányított alakzat, telegraph vagy kitérés a területből). Az alaptámadás nem azonnali: `ai.attack_windup_s` (0,4 s; mobonként `attack_windup_s`, 0 = azonnali) felkészülés után ér célba, és a felkészülés elején `cast` esemény jön (`ab: "attack"`, `dst` a célpont, `windup_ms`); a találat a felkészülés végén dől el a kitérés-dobással, a mob a felkészülés alatt áll. A mob képességei (`mobs.json` `abilities`, `windup_s` kötelező) ugyanígy `cast` eseménnyel és felkészüléssel mennek; a boss alaptámadása azonnali. A távolsági mob (`keep_range_m`) hátrál, ha egy játékos a távolságának felénél közelebb ér. Aggro: a mob csak olyan játékost vesz észre `aggro_radius_m`-en belül, akit lát (fal vagy akadály közte blokkolja; a boss kivétel); a falka-hívás (`pack_radius_m`) látás nélkül is érvényes. Hang: ha egy célpont nélküli mob `ai.noise_radius_m` (25 m) sugarán belül egy játékos harcol (az elmúlt 1 s-ban sebzett vagy sebződött), `ai.noise_delay_s` (1,5 s) késéssel csatlakozik a harchoz. Lecsatolás: az `ai.leash_min_m` (40 m) alsó korlát a `leash_radius_m`-re (boss és vadállat kivétel), és a `give_up_m` (alapérték `ai.give_up_m` 40 m, mobonként felülírható) távolságnál messzebb lévő játékost a mob elengedi, majd hazatér (invulnerábilis regeneráció).
- A mob találatának időzítése: a `cast` esemény `windup_ms` mezője a felkészülés hossza; a hatás ennek végén, a célponton dől el (ha a célpont még létezik és él, különben `miss` `why: "gone"`). A kábítás megszakítja a mob felkészülését (a mob állapota ilyenkor `"cast"`).
- A raid- és bossmechanikák (`spread`/`stack`/`fixate`, `mark` esemény) megszűntek; a boss fázisai, adds-ai és enrage-e változatlanok.

**Saját harci állapot (`snap.combat`):** az `snap` (3. fejezet) opcionális `combat` mezője a játékos saját állapota: `{"target": int|null, "auto": bool, "pause": null|"range"|"los"|"facing"|"target"}`. Az első snapshotban mindig benne van, utána csak változáskor (külön snapshot is megy, ha csak ez változott). `target` a kijelölt entitás id-je (a szerver törölte, ha érvénytelen lett), `auto` az auto-attack kapcsoló, `pause` az auto-attack éppen várakozásának oka (`null`: nem vár).

## 5 Események (`ev`)

| Irány | t | d |
|---|---|---|
| S→C | `ev` | `{"tick": int, "list": [<Event>]}` (nincs `rid`) |

Az `ev` listában az alábbi eseményfajták (`k`) szerepelnek. A "Címzett" oszlop: **AOI** = az eseményt AOI-n belül látó játékosok; **saját** = csak az érintett játékos.

| `k` | Mezők | Címzett | Megjegyzés |
|---|---|---|---|
| `dmg` | `src`, `dst`, `amt`, `crit` (bool), `ab` | AOI | az `ab` mindig szerepel: `"attack"` az alaptámadásnál, egyébként a képesség id-je |
| `heal` | `src`, `dst`, `amt` | AOI | `amt` a ténylegesen visszakapott HP |
| `cast` | `src`, `ab`, `dst`, `windup_ms` | AOI | a felkészülés kezdetén (játékosnál és mobnál egyaránt); `ab` = `"attack"` az alaptámadásnál, egyébként a képesség id-je; `dst` a célpont entity id-je (önmagára ható köröknél a lövő saját id-je); `windup_ms` a felkészülés hossza ezredmásodpercben (0 = azonnali). A hatás (`dmg`, `heal`, `miss`, `proj`) a felkészülés végén jön |
| `miss` | `src`, `dst`, `ab`, `why`: `dodge`\|`gone` | AOI | a találat elmaradt: `dodge` = a célpont kitért (a dodge-stat dobása, lásd 4. fejezet), `gone` = a célpont a hatás idejére már nem létezik vagy halott |
| `deny` | `ab`, `why`: `target`\|`range`\|`los`\|`facing`\|`cd`\|`busy` | saját | egy `ab1`..`ab8` akció visszautasítása (nincs/érvénytelen kijelölés, hatótáv, láthatóság, irány, cooldown, vagy a sorba állított nyomás lejárt / kábulás alatt ért véget: `busy`, lásd a képesség-sort); okonként legfeljebb 0,5 s-onként egyszer |
| `death` | `id`, `night?` | AOI | `night: true`: az éjszakai réteg mobja halt meg (loot-bónusz) |
| `respawn` | `id`, `pos` | AOI | |
| `cd` | `ab`, `ready_tick` | saját | a `ready_tick` a következő tick, amelyen a képesség használható |
| `proj` | `id`, `src`, `dst`, `ab`, `pos` [x, z], `speed` | AOI | a célkövető lövedék indulásakor (a felkészülés végén); `pos` az indulópont, `speed` m/s; a lövedék tickenként a `dst` entitás aktuális helye felé repül (falakon és deckeken át), a kliens a pozícióját a `dst` követésével számolja |
| `proj_end` | `id`, `pos` [x, z], `why`: `hit`\|`lost`\|`range` | AOI | a lövedék vége: `hit` találat (a `dmg` vagy `miss` esemény ugyanabban az `ev` listában), `lost` a célpont meghalt vagy eltűnt (nincs sebzés), `range` a hatótáv 1,5-szörösét megtette. A gazdája halálakor, kilépésekor eltűnő lövedékhez nem jön `proj_end` |
| `jump` | `src`, `t` | AOI | az ugrás indulásakor; `t` a szerver tickje az indulásnál (fáziskorrekcióhoz); a landolást a `jy` → 0 jelzi |
| `fall` | `src`, `from_y`, `to_y`, `dmg` | AOI | a deckről leeső játékos földet érésekor (S-060): `from_y` a zuhanás legmagasabb y-ja, `to_y` a talaj, amire érkezett, `dmg` a levont HP (0, ha nem járt sebzéssel); a kliens a földetérés-animációt mindig lejátssza |
| `level` | `id`, `level` | AOI | szintlépés |
| `xp` | `amt`, `xp`, `xp_next` | saját | |
| `stats` | `attributes`, `derived`, `hp_max`, `free_points`, `sets` | saját | szintlépés, `alloc_points`, `respec` és felszerelésváltás után |
| `inv` | `bag`: {"<idx>": Item\|null}, `equip`: {"<slot>": Item\|null} | saját | csak a megváltozott elemeket tartalmazza |
| `gold` | `gold` | saját | az új aranyösszeg |
| `enhance` | `uid`, `ok`, `level` | saját | |
| `craft` | `recipe`, `uids`: [uid] | saját | |
| `quest` | `id`, `status`: `active`\|`ready`\|`completed`\|`abandoned`, `progress`: [n,...] | saját | `abandoned` esetén a `progress` üres |
| `waypoint` | `id` | saját | az első felfedezéskor |
| `dungeon` | `id`, `status`: `cleared`\|`expelled`, `in_s`? | saját | `expelled` esetén `in_s`: 30 s a kikerülésig |
| `boss` | `id` (entity id), `phase`: 0..3, `enrage_tick` | az instance játékosai | pullkor és fázisváltáskor; `phase:0` = a boss resetelt |
| `lockout` | `raid`, `until` | saját | a raid-boss megölésekor |
| `friend` | `char_id`, `name`?, `class`?, `level`?, `online`?, `status`? | saját | kérés vagy elfogadás: teljes mezők; törlés: `status:"removed"`; be/kilépés: `online` |
| `arena` | `state`: `countdown`\|`fight`\|`ended`, `until_tick`?, `team`?, `winner`?, `rating`? | saját (a `fight` a meccs minden játékosának) | `ended`: `winner` 0\|1\|null (null = döntetlen), `rating` {"old","new"} |
| `pvp_zone` | `on`: bool | saját | a PvP-zóna biztonságos pontjain kívülre lépéskor `true`, kilépéskor `false` (a zónahatár átlépése után a következő tickben; instance-ba váltáskor közvetlenül a `region_change` előtt) |
| `zone` | `id`: str\|null, `name`: str, `kind`: `safe`\|`pvp`\|`wild`, `level`?: [lo, hi] | saját | belépéskor (a `world_enter` utáni első tickben) és minden zónaváltáskor: a játékos legkisebb körülvevő névvel ellátott területe (`id`, `name`; `null`/`""` a területen kívül), `kind` = `safe` (biztonságos zóna: nincs harc), `pvp` (PvP-zóna) vagy `wild`; `level` az ajánlott szintsáv, ha van. Instance-ban nincs `zone` esemény |
| `pvp_kill` | `id`, `gold`, `kills` | saját | utána egy `gold` esemény |

Az XP, a loot és az egyes események részletes szabályait a 6. fejezet adja.

## 6 Rendszerek

Az `INVALID_INPUT` általános hibakód a hibás vagy hiányzó mezőkre; ahol a táblázat külön nem jelzi, minden kliensüzenet előbb `enter_world`-öt igényel (`NOT_IN_WORLD` nélküle).

### 6.1 Progression

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `alloc_points` | `{"str","dex","int","vit"}` | a hiányzó kulcs 0; nemnegatív egészek; ismeretlen kulcs nem lehet; az összeg legfeljebb `free_points`; siker: `stats` esemény | `INVALID_INPUT`, `NOT_IN_WORLD` |
| C→S | `respec` | `{}` | csak `trainer` NPC interakciós sugarán belül; az összes kiosztott pontot visszaadja; siker: `stats` esemény | `NOT_NEAR_NPC`, `NOT_IN_WORLD` |

- Az XP szabályai: mob halálakor minden játékos, aki sebezte, teljes XP-t kap. Ha a játékos több mint 2 szinttel magasabb a mobnál, minden további szintkülönbség 10%-kal csökkenti az XP-t, legfeljebb 10%-ig. Szintlépéskor a karakter teljes HP-t kap és +2 szabad pontot. A maximális szint 60.
- A `balance.json` `xp.max_level` értéke a határ; ennél a szintnél az `xp_next` 0.

### 6.2 Inventory és itemek

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| S→C | `inventory` | `{"gold", "bag": [Item\|null ×30], "equip": {slot: Item}}` | közvetlenül a `world_enter` után | |
| C→S | `equip` | `{"uid"}` | a táskában lévő itemet felveszi; siker: `inv` és `stats` esemény | `INVALID_INPUT` (ismeretlen uid, már felvett), `LEVEL_TOO_LOW`, `WRONG_CLASS`, `BAG_FULL` |
| C→S | `unequip` | `{"slot"}` | nincs szabad táskahely esetén `BAG_FULL` | `INVALID_INPUT` (hibás vagy üres slot), `BAG_FULL` |
| C→S | `move_item` | `{"uid", "to": 0..29}` | ha a célhelyen item van, a kettő helyet cserél; felvett itemet csak üres helyre lehet áthelyezni | `INVALID_INPUT`, `BAG_FULL` |
| C→S | `drop_item` | `{"uid"}` | az item megsemmisül | `INVALID_INPUT` |

- **Item:** `{"uid","base","rarity","ilvl","affixes":[[stat,value]],"enhance","bound","qty"}`. A `qty` alapértéke 1; az anyagok (`kind:"material"` base itemek) legfeljebb 99 darabot tesznek ki egy helyen, slotjuk nincs, nem vehetők fel. A kliens a `base` alapján az `items.json`-ból olvassa ki a `model` mezőt, az alapstatokat, a slotot és a típust.
- Slotok: `weapon`, `offhand`, `helmet`, `chest`, `gloves`, `boots`, `ring`. A szettek definíciója a `sets.json`-ban van.
- Kezdőfelszerelés (új karakter, felvéve): warrior `sword_t1` + `shield_t1`; ranger `bow_t1` + `quiver_t1`; mage `wand_t1` + `tome_t1` (a `staff_*` kétkezes: felvételekor a másik kéz tárgya a hátizsákba kerül, és fordítva; tele hátizsáknál `BAG_FULL`).

### 6.3 Loot és gazdaság

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `pickup` | `{"id"}` (loot entity id) | csak a saját loot; legfeljebb 3 m-ről | `TOO_FAR`, `BAG_FULL`, `INVALID_INPUT` |
| C→S | `sell` | `{"uid"}` | csak `vendor` NPC közelében; felvett vagy kötött item nem adható el | `NOT_NEAR_NPC`, `INVALID_INPUT`, `ITEM_BOUND` |
| C→S | `salvage` | `{"uid"}` | bárhol, csak táskában lévő itemre; anyagot ad | `INVALID_INPUT`, `ITEM_BOUND`, `BAG_FULL` |

- Egy felvétel vagy salvage két `inv` eseményt is kiválthat; arany változásakor `gold` esemény jön.
- A mob halálakor a sebző (és a jogosult party-tagok) saját lootdobást kapnak (lásd 6.12). A quest-itemek (`quest_item: true`, kötött) személyes ground lootként esnek, és `pickup`-pal vehetők fel.

### 6.4 NPC és vendor

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `npc_interact` | `{"id"}` (NPC entity id) | az NPC interakciós sugarán (alap 3 m) belül; a `talk` quest-célt ez teljesíti | `TOO_FAR`, `INVALID_INPUT` |
| S→C | `npc_dialog` | `{"id","name","roles":[...],"dialog","stock"?:[{"base","rarity","price"}],"recipes"?:[recipe_id],"quests":{"available":[...],"turn_in":[...],"active":[...]}}` | a `stock` csak vendornál, a `recipes` csak crafternél van; a `quests` mindig szerepel | |
| C→S | `buy` | `{"npc","index","qty"?}` | `npc` = entity id, `index` = a `stock` indexe; `qty` (1–99, alap 1) csak anyagnál >1; siker: `gold` és `inv` esemény | `NOT_ENOUGH_GOLD`, `BAG_FULL`, `TOO_FAR`, `NOT_NEAR_NPC`, `INVALID_INPUT` |

- Szerepkörök (`roles`): `vendor`, `trainer`, `enhancer`, `crafter`, valamint questadó/leadó. A modellek az `npcs.json` `model` mezőjéből jönnek (`npc_merchant`, `npc_blacksmith`, `npc_mage`, `npc_guard`, `npc_elder`).

### 6.5 Crafting

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `craft` | `{"recipe", "qty"?: 1..99}` | crafter NPC közelében; 1-nél nagyobb `qty` csak anyag eredménynél; vagy minden lefut, vagy semmi; siker: `inv`, `gold` és `craft` esemény | `NOT_NEAR_NPC`, `LEVEL_TOO_LOW`, `NOT_ENOUGH_GOLD`, `NOT_ENOUGH_MATERIALS`, `BAG_FULL`, `INVALID_INPUT` |

A receptek definíciója a `recipes.json`-ban van; a crafter `npc_dialog` válasza a `recipes` listát adja.

### 6.6 Enhance és salvage

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `enhance` | `{"uid"}` | csak `enhancer` NPC közelében; táskában lévő vagy felvett itemre; siker/kudarc: `enhance`, `inv`, `gold` esemény | `NOT_NEAR_NPC`, `MAX_LEVEL`, `NOT_ENOUGH_GOLD`, `NOT_ENOUGH_MATERIALS`, `INVALID_INPUT` |

- Az enhance szintenként +5%-ot ad az alapstatokhoz (a bónuszstatokhoz nem). A siker esélye +0-n 100%, +9-en 20%; sikertelenség esetén az arany és az anyag elfogy, az item nem sérül. Az értékek a `balance.json`-ban hangolhatók.
- A salvage üzenet a 6.3 fejezet táblázatában van.

### 6.7 Questek

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| S→C | `quest_log` | `{"active":[{"id","progress":[n,...]}],"completed":[id]}` | közvetlenül az `inventory` után jön | |
| C→S | `quest_accept` | `{"quest"}` | a questadó NPC közelében; legfeljebb 20 aktív quest | `NOT_NEAR_NPC`, `QUEST_UNAVAILABLE` (ismeretlen quest, túl alacsony szint, előfeltétel nincs teljesítve, már aktív vagy teljesített, a napit ma már teljesítette), `QUEST_LOG_FULL` |
| C→S | `quest_turn_in` | `{"quest","choice"?}` | a leadó NPC közelében; választható jutalomnál a `choice` index kötelező; jutalom csak akkor jár, ha minden elfér a táskában | `QUEST_NOT_ACTIVE`, `NOT_NEAR_NPC`, `QUEST_INCOMPLETE`, `INVALID_INPUT`, `BAG_FULL` |
| C→S | `quest_abandon` | `{"quest"}` | | `QUEST_NOT_ACTIVE` |

- Céltípusok: `kill` (a mobot sebző játékosok kapják meg, mint az XP-t), `talk` (az `npc_interact` teljesíti), `explore {"zone"}` (a névvel ellátott terület zónájában állva; `zone` = a `features.json` `area` zóna id-je, például `old_ruins`), `collect` (a haladás a táskában lévő darabszám), `clear_dungeon`, `pvp_kill {"zone","count"}` (a megadott zónában, PvP-zónában történt gyilkosság).
- A quest-itemek leadáskor eltűnnek a táskából. A napi questek 00:00 UTC-kor nullázódnak.

### 6.8 Utazás (waypoint, teleport)

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `teleport` | `{"id": waypoint_id}` | csak a pozíció változik (a világ egy régió), `region_change` nem jön | `INVALID_INPUT`, `NOT_AT_WAYPOINT`, `NOT_DISCOVERED`, `IN_COMBAT` |

- A hibákat a szerver ebben a sorrendben ellenőrzi: `INVALID_INPUT` (ismeretlen id, halott karakter), `NOT_AT_WAYPOINT` (a karakter nincs biztonságos zónában, és egy felfedezett waypoint sugarán belül sem), `NOT_DISCOVERED` (a cél nincs felfedezve), `IN_COMBAT` (az elmúlt 5 s-ben sebzést kapott vagy okozott).
- Az első felfedezéskor `waypoint` esemény jön; a CharState `waypoints` mezője a felfedezett id-ket adja. A waypoint id-k globálisan egyediek.
- A waypointok a `haelion` régió `waypoints` listájában vannak (a `features.json` `waypoint` POI-jaiból): `haelion_plaza`, `east_bank`, `lake_shore`, `greenvale_gate`, `greenvale_crossroads`, `greenvale_ruins`, `wastes_arrival`. A korábbi (W-007c előtti) mentések felfedezett waypointjai közül ezek maradnak.

### 6.9 Dungeonök és bossok

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `dungeon_enter` | `{"id"}` | a portál sugarán belül; ha a dungeon `max_players` értéke 1-nél nagyobb, csak party-taggal | `LEVEL_TOO_LOW`, `NOT_AT_ENTRANCE`, `IN_COMBAT`, `NOT_IN_PARTY`, `INVALID_INPUT` (ismeretlen id, halott karakter, már dungeonban van, vagy megtelt az instance) |
| C→S | `dungeon_leave` | `{}` | | `INVALID_INPUT` (nincs dungeonban, vagy halott) |

- Belépéskor `region_change` jön `instance` mezővel (például `crypt_of_whispers#3`); a `region` a template id.
- A dungeon a party közös instance-át hozza létre, vagy ahhoz csatlakoztat. A solo kripta solo marad. Ha valaki bent kilép a partyból, `expelled` `dungeon` eseményt kap, és 30 s múlva kikerül.
- Kilépés: `dungeon_leave` vagy az instance kijárati zónája; mindkét esetben a portál `arrive` pontjára kerül a karakter a világban (`entrance.region` = `haelion`, a portál a `features.json` `dungeon_portal` POI-ja). Halál instance-on belül: a karakter a bejáratnál éled újra, a mobok nem élednek újra.
- Életciklus: az üres instance 300 s múlva megszűnik; a teljesített instance akkor, amikor a játékos kilép. Teljesítéskor `dungeon` `cleared` esemény jön.
- Az instance-on belül is a party szabályai szerint jár a közös XP, a quest-jóváírás és a loot.
- Boss: fázisok 100%, 60% és 30% HP-nál; a 2. fázisban addok jönnek; 180 s után enrage (3× sebzés); nem húzható ki; ha minden játékos meghal vagy kilép, a boss reseteli magát (`boss` `phase:0`). Minden további játékos után a boss +80% HP-t és +20% sebzést kap. Az egyedi boss-loot legendary és kötött, nem adható el.

### 6.10 Raid

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `raid_convert` | `{}` | a party vezetője alakítja raiddé; raidben a `party_invite` legfeljebb 10 főig fogad el tagot | `NOT_IN_PARTY`, `NOT_LEADER`, `ALREADY_RAID` |

- A `party` üzenetben ilyenkor `"raid": true` és tagonként `"group": 1|2` (5 fős csoportok) szerepel.
- Belépés az `ashen_sanctum` raidbe `dungeon_enter`-rel: csak raiddel (`NOT_IN_RAID`); új instance-hoz legalább 5 online tag kell (`NOT_ENOUGH_PLAYERS`); a 20. szint alatt `LEVEL_TOO_LOW`.
- Csapatmechanikák: a `mark` esemény jelzi őket (a kör a megjelölt játékost követi). A feloldás egy `cast` esemény `raid_spread`, `raid_stack` vagy `fixate_blast` `ab`-vel. `spread`: minden megjelölt játékos körül robbanás, ami a közelében álló szövetségeseket is eltalálja; `stack`: a sebzés megoszlik a körben állók között; `fixate`: egy add (`src`) üldözi a célpontot, és érintéskor felrobban; ha a célpont meghal, az add új célpontot választ, és új `mark` jön.
- Heti lockout: szerda 00:00 UTC-ig tart. A boss megölésekor `lockout` esemény jön; a `world_enter.self` és a `region_change.self` `lockouts` mezőt kap. Zárolt karakter beléphet és harcolhat, de boss-lootot nem kap.
- A boss HP-ja és sebzése a pull pillanatában a létszám alapján rögzül.

### 6.11 Chat

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S és S→C | `chat` | C→S: `{"ch":"say"\|"party"\|"global"\|"whisper","text","to"?: karakternév}`; S→C: `{"ch","from","from_id","text","to"?}`, rendszerüzenet: `{"ch":"system","text"}` | a szöveg 1–200 karakter, vezérlőkarakterek nélkül; legfeljebb 5 üzenet 5 s alatt | `MUTED`, `RATE_LIMITED`, `INVALID_INPUT`, `PLAYER_OFFLINE`, `NOT_IN_PARTY` |

- A `say` csatornát a 30 m-en belüli játékosok kapják, ugyanabban a régióban vagy instance-ban. A `whisper` címzettje karakternév (kis- és nagybetűtől függetlenül); a küldő is visszakapja a saját whisperjét `to` mezővel; saját magának nem küldhető. A némított fiók (`MUTED`) nem tud chatelni.

### 6.12 Party

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S és S→C | `party_invite` | C→S: `{"name"}`; S→C: `{"party","from"}` (a meghívottnak) | a party az első meghívással jön létre; a meghívás 60 s után lejár | `PLAYER_OFFLINE`, `ALREADY_IN_PARTY`, `PARTY_FULL`, `NOT_LEADER`, `RATE_LIMITED`, `INVALID_INPUT` |
| C→S | `party_accept` | `{"party"}` | | `INVITE_EXPIRED`, `ALREADY_IN_PARTY`, `PARTY_FULL` |
| C→S | `party_decline` | `{"party"}` | | `INVITE_EXPIRED` |
| C→S | `party_leave` | `{}` | | `NOT_IN_PARTY` |
| C→S | `party_kick` | `{"char_id"}` | csak a vezető | `NOT_IN_PARTY`, `NOT_LEADER`, `INVALID_INPUT` |
| C→S | `party_promote` | `{"char_id"}` | csak a vezető | `NOT_IN_PARTY`, `NOT_LEADER`, `INVALID_INPUT` |
| S→C | `party` | `{"id","leader","members":[{"char_id","name","class","level","online","hp","hp_max","region","pos"?,"group"?}],"raid"?}` | minden változáskor teljes állapot; `{"id": null}`: a címzett kilépett, vagy a party feloszlott | |
| S→C | `party_update` | `{"id","members":[{"char_id","hp","hp_max","region","pos"?}]}` | másodpercenként kétszer, csak az online tagokról; a `pos` csak azonos régióban vagy instance-ban szerepel | |

- A party legfeljebb 3 fős (raidben 10). Feloszlik, ha 2-nél kevesebb tagja marad, és nincs függő meghívás. A kilépett tag 5 percig offline-ként a partyban marad.
- Közös jóváírás (csak nyílt világban): ha egy mob meghal, minden élő tag, aki 50 m-en belül van egy jóváírt (a mobot sebző) tagtól, megkapja az XP-t (`mob_xp × (1 + 0,1·(n−1)) / n`, n a jogosult tagok száma), a quest-ölést és egy saját lootdobást. Party-tagok nem sebezhetik egymást.

### 6.13 Barátok

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S | `friend_add` | `{"name"}` | ha a másik fél már küldött kérést, elfogadja azt | `PLAYER_NOT_FOUND`, `FRIEND_LIST_FULL`, `ALREADY_FRIENDS`, `RATE_LIMITED`, `INVALID_INPUT` |
| C→S | `friend_accept` | `{"char_id"}` | | `PLAYER_NOT_FOUND`, `FRIEND_LIST_FULL`, `INVALID_INPUT` |
| C→S | `friend_remove` | `{"char_id"}` | függő kérésnél elutasítást vagy visszavonást jelent | `PLAYER_NOT_FOUND`, `INVALID_INPUT` |
| S→C | `friends` | `{"list":[{"char_id","name","class","level","online","status"}]}` | a `quest_log` után jön | |

- Legfeljebb 50 barát, a függő kérések is beleszámítanak. A `status`: `accepted`, `pending_out` (te kérted) vagy `pending_in` (ő kérte). A változásokat a `friend` esemény hozza.

### 6.14 Trade

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S és S→C | `trade_request` | C→S: `{"char_id"}`; S→C: `{"from_id","from"}` | a két fél legfeljebb 10 m-re, ugyanabban a régióban vagy instance-ban; a kérés 30 s után lejár | `PLAYER_OFFLINE`, `TOO_FAR`, `BUSY` (a másik épp tradel vagy halott), `IN_COMBAT`, `RATE_LIMITED`, `INVALID_INPUT` |
| C→S | `trade_accept` | `{"from_id"}` | | `INVITE_EXPIRED`, `BUSY` |
| C→S | `trade_decline` | `{"from_id"}` | | `INVITE_EXPIRED` |
| C→S | `trade_offer` | `{"items":[{"uid","qty"?}],"gold"}` | legfeljebb 8 tétel; csak táskában lévő, nem felvett, nem kötött és nem quest-item; bármely módosítás mindkét zárolást feloldja | `NOT_IN_TRADE`, `ITEM_BOUND`, `NOT_ENOUGH_GOLD`, `INVALID_INPUT`, `RATE_LIMITED` |
| C→S | `trade_lock` | `{}` | | `NOT_IN_TRADE` |
| C→S | `trade_confirm` | `{}` | csak ha mindkét fél zárolt | `NOT_IN_TRADE`, `BUSY` |
| C→S | `trade_cancel` | `{}` | | `NOT_IN_TRADE` |
| S→C | `trade` | `{"id","with_id","with","mine":{"items","gold","locked","confirmed"},"theirs":{...}}`; vége: `{"id": null, "reason"}` | a csere egyetlen adatbázis-tranzakcióban történik, a szerver közben mindent újraellenőriz | `INTERNAL_ERROR` |

- A `reason` lehetséges értékei: `completed`, `cancelled`, `distance` (15 m-nél nagyobb távolság), `death`, `region`, `disconnect`, `bag_full`, `invalid`, `error`. Ha valamelyik táska megtelik, a trade `bag_full` okkal megszakad.

### 6.15 Aréna

| Irány | t | d | Megkötés | Hibák |
|---|---|---|---|---|
| C→S és S→C | `arena_queue` | C→S: `{"mode":"1v1"\|"3v3"}`; S→C: `{"mode","state":"queued"\|"left","rating"?}` | 3v3: a pontosan 3 fős party egy csapat; egyedül sorba álló játékosokat a matchmaking rating alapján csoportosítja | `INVALID_INPUT` (hibás mód, halott karakter), `IN_INSTANCE`, `ALREADY_QUEUED`, `NOT_LEADER`, `PARTY_SIZE`, `BUSY` (trade közben), `RATE_LIMITED` |
| C→S | `arena_leave_queue` | `{}` | egy függő meccset is elutasít | `NOT_QUEUED` |
| S→C | `arena_found` | `{"match","mode","accept_s"}` | | |
| C→S | `arena_accept` | `{"match"}` | | `NOT_QUEUED`, `INVALID_INPUT` |
| C→S | `arena_decline` | `{"match"}` | | `NOT_QUEUED`, `INVALID_INPUT` |
| S→C | `arena_cancelled` | `{"match","reason":"declined"\|"timeout"\|"unavailable"}` | a többiek az eredeti várakozási idejükkel kerülnek vissza a sorba | |

- Belépéskor a `region_change` `arena: {"mode","team"}` mezőt kap `instance` mellett. A `fight` állapotig (`arena` `countdown`) a szerver eldobja az inputot.
- Az arénában a `self.derived` a normalizált statokat mutatja: mindenki 20. szintű alapot és közös aréna-gear profilt kap, a saját felszerelés nem számít. Az EntState `pvp:true` és `team` mezőt kap.
- Halál az arénában: nincs újraéledés, a halott játékos a meccs végéig néző. A meccs végén a játékos oda kerül vissza, ahol a meccs kezdetén állt. Meccs közbeni disconnect azonnali vereség.
- Rating: Elo, K = 32; kezdőérték 1500; a CharState `arena` mezője adja.

### 6.16 Nyílt PvP

Nincs saját üzenettípus; a viselkedés a világtérkép zónáin (`shared/world/haelion/features.json` `zones`) és az eseményeken (`pvp_zone`, `zone`) át jelenik meg.

- Zónatípusok: `safe` (a főváros fala, a rakpart és a `wastes_arrival` érkezési kör): ezen belül nincs harc: a játékos nem támadhat és nem használhat képességet (a kitérés megy), és senki nem sebez és nem sebződik, a mobokat is beleértve. `pvp` (`ember_wastes`): ebben a játékosok a safe pontjain kívül egymást sebezhetik. `level`: ajánlott szintsáv (átfedésnél az utolsó érvényes). `area`: névvel ellátott hely (`zone` esemény, `explore`/`pvp_kill` quest-cél); a legkisebb körülvevő számít.
- Az Ember Wastes csak az `ember_gate` hágón át járható, nincs külön régió; a `wastes_arrival` waypoint (a biztonságos érkezési kör közepe) a teleport célja.
- A party- és raidtagok egymásnak barátságosak. A játékosok egymásnak okozott sebzése 0,6-szoros (`balance.json` → `pvp.damage_mult`); a mobokra ez nem vonatkozik. Az EntState `pvp:true` jelöli a PvP-zónában (a safe pontjain kívül) lévő játékosokat.
- Események: `pvp_zone` (be/kilépés), `pvp_kill` (jutalom), utána `gold`. Visszaélés elleni szabály: ugyanazért az áldozatért 600 s-on belül nem jár újra jutalom, 5-nél nagyobb szintkülönbségnél sem jár semmi. Halál: a világ újraéledési pontján (`respawn_haelion`, a fővárosban) éled újra, loot nem esik.

### 6.17 Napszak és időjárás

Mindkettő csak látvány (D-45): a szerver szinkronizálja, játékszabályt nem érint.

| Irány | t | d | Megkötés |
|---|---|---|---|
| S→C | `world_time` | `{"t": 0..1, "day_s": int, "server_ms": int}` | `t` a napszak (0 = éjfél, 0,5 = dél); `day_s` a nap hossza valós másodpercben (`balance.world.day_s`, 7200); `server_ms` a szerver unix ideje ezredmásodpercben a `t` pillanatában. A kliens interpolál: `t(now) = t + (now - server_ms) / 1000 / day_s`. |
| S→C | `weather` | `{"zone": str, "season": "spring"\|"summer"\|"autumn"\|"winter", "kind": "clear"\|"cloudy"\|"rain"\|"storm"\|"fog"\|"snow", "intensity": 0..1, "wind": {"dir": [x, z], "strength": 0..1}, "until_ms": int, "fade_s": number}` | a zóna jelenlegi időjárása; `wind.dir` egységvektor a talajsíkon; `until_ms` a következő váltás ideje (szerver unix idő, ms); `fade_s` az átúszás ideje (a kliens ennyi idő alatt vált az előző állapotról; `balance`-tól független, a `weather.json` `transition_s`-e) |

- `world_time` jön `world_enter` és `region_change` után közvetlenül, utána minden `balance.world.time_sync_s` másodpercben (60) az összes játékosnak. A nap kb. 25%-a éjszaka: a fázishatárok a `balance.world.phases` értékei (a nap `t`-értékei, ahol a fázis kezdődik): `dawn` 0,125, `day` 0,1875, `dusk` 0,8125, `night` 0,875 (az éjszaka az éjfélen át tart: `t` ≥ `night` vagy `t` < `dawn`). Az idő a szerver faliórájából jön (`t = (unix_s mod day_s) / day_s`), újraindítással nem ugrik. Ha a `balance.world.fixed_time` meg van adva, az idő áll: `t` = `fixed_time`, `day_s` = 1 000 000 000, a fázis `fixed_time`-ból számolódik (pl. 0,85 = `dusk`). Ha a `balance.world.weather_enabled` hamis, nem érkezik `weather` üzenet.
- `weather` jön `world_enter` és `region_change` után (a `world_time` után), minden időjárás-zónaváltáskor (a játékos átlépett egy másik zónába: a kliens `fade_s` alatt vált) és a zóna játékosainak minden időjárásváltáskor. Az időjárás-zónák a világ területeihez kötődnek (`weather.json` `regions.<régió>.areas`: a `features.json` névvel ellátott területei → időjárás-zóna; a legkisebb listázott körülvevő terület számít, különben a `default`): `valley` (város, mezők, tavasz), `hills` (Greenvale és a kripta környéke, nyár), `peaks` (Grey Peaks, Mirror Lake: hegyvidék, tél, hó), `wastes` (Ember Wastes, ősz), `sample` (dev). A `weather.zone` az időjárás-zóna id-je (nem régió id). Az évszak zónánként fix. Instance-ban (dungeon, aréna) nincs `weather` üzenet: a kliens a `region_change.instance` mezőből tudja, hogy zárt térben van, és ott időjárást nem mutat.
- Az állapotgép (`shared/data/weather.json`): a szerver az évszak súlyai (és a zóna felülírásai) szerint húzza a következő `kind`-ot, a `kinds.<kind>.duration_s` [min, max] közötti ideig tartja, a `intensity` és a `wind.strength` a kind tartományából jön. A sorozat a szerver indulásától kezdve determinisztikus (seedelt), újraindításkor újraindul.

## 7 Adatfájlok

A kliens a `shared/data` fájljait a `sync_data.bat` segítségével `client/data`-ba másolja, és onnan tölti be (az egyezést a kliens tesztjei ellenőrzik). A szerver ugyanazokat olvassa.

| Fájl | Tartalom |
|---|---|
| `abilities.json` | képességek (id, hatótáv, cooldown, hatás); az `ab1`..`ab8` a CharState `loadout.bar` sorrendjét követi; `shape`: `target`\|`projectile`\|`circle` (`centre`: `target`\|`self`, `splash`, `max_targets`) |
| `balance.json` | hangolható számok: XP, növekedés, enhance, chat, `net.rate_limits`, move_speed stb.; a kliens a predikcióhoz használja. Terep és irány: `combat.{action_root_ms, attack_move_mult, backpedal_mult, front_deg, windup_melee_s, windup_ranged_s, circle_max_targets}`, `dodge_stat.{base, dex_per_point, cap, mob_by_rank}`, `player.sprint_mult`, `stamina.{max, regen_per_s, regen_delay_s, sprint_drain_per_s, sprint_resume}`, `ai.{chase_speed_mult, attack_interval_mult, attack_windup_s, leash_min_m, give_up_m, noise_radius_m, noise_delay_s}`, `jump.{height_m, duration_s, cooldown_s, stamina_cost}`, `terrain.{max_slope_deg, edge_margin_m, shore_depth_m, wade_depth_m, swim_depth_m, wade_mult, swim_mult}`, `body.{player_radius_m, mob_radius_m}`; `world.{day_s, time_sync_s, phases}` |
| `bosses.json` | boss-definíciók (fázisok, enrage; a `mechanics` megszűnt) |
| `classes.json` | osztályok: alapstatok, `move_speed`, `basic_attack`, `loadout.bar` (legfeljebb 8 képesség) |
| `dungeons.json` | dungeonök és raidek: bejárat (`entrance`), `max_players`, szintkorlát |
| `items.json` | item base-ek: `model`, slot, típus (`kind`), alapstatok, `req_level` |
| `camps.json` | élő világ (szerveroldali; a kliens nem igényli): tábor-sablonok, elit-, éjszaka- és aktiválási szabályok |
| `loot.json` | loot-táblák (szerveroldali; a kliens nem igényli a viselkedéshez) |
| `mobs.json` | mobok: `model`, `rig`, `rank` (`normal`\|`elite`), `scale`, `wildlife` (`flee`\|`retaliate`, vadállat), képességek |
| `npcs.json` | NPC-k: `model`, szerepkörök, pozíció, interakciós sugár |
| `quests.json` | questek: célok, jutalmak, előfeltételek |
| `recipes.json` | crafting receptek |
| `sets.json` | item-szettek és küszöbbónuszaik |
| `weather.json` | időjárás-zónák: évszak, súlyok, időtartamok, átúszás (6.17); a kliens nem igényli, de olvashatja |
| `regions/<region>.json` | régiónként a pálya; mezők lent |

**Régió-JSON mezők:**
- `id`, `bounds` (a pálya kiterjedése), `spawn` (belépési pont), `respawn` (újraéledési pont), `instance` (bool: dungeon/aréna template).
- `obstacles`: `[{"prop","shape":"circle"|"box","pos","radius"|"size","yaw","scale","visual"?}]`. A `radius` vagy `size` a méterben megadott ütközési kiterjedés; a `scale` és a `yaw` csak a megjelenítést befolyásolja; a box akadályok tengelyhez igazítottak. `visual: false`: csak ütközés, modell nincs hozzá (például a városkapu két oldala, a modell `decor`-ként szerepel).
- `ground`: a talajcsempe id-je; ha hiányzik, a kliens a saját alapértelmezését használja.
- `roads`: `[{"tile","from":[x,z],"to":[x,z],"width"}]`, csak megjelenítés.
- `decor`: `[{"prop","pos","yaw","scale"}]`, csak megjelenítés, ütközés nélkül.
- `visual`: az akadály opcionális mezője (lásd `obstacles`).
- `terrain`: `"<map>"`, a `shared/world/<map>/` mappa neve (formátum: `shared/world/README.md`): magasság, víz, lejtő és `objects.json` ütközők. A kliens és a szerver ugyanazt olvassa; a szabályok a 4. fejezetben. A régiónak normál (nem instance) régiónak kell lennie; a `bounds` nem lépheti túl a térképet. Terepes régióban az `obstacles` lehet üres; a térkép `features.json` zónái adják a safe/PvP szabályokat, a szint- és névzónákat.
- `dev`: bool (alapérték `false`); fejlesztői régió, `dev_goto`-val érhető el (jelenleg: `sample`). A `haelion` nem dev.
- `zone_names`: `{"<area zóna id>": "megjelenített név"}`: a `zone` esemény `name` mezője.
- `arena`: `{"team_starts": [[[x,z],...],[[x,z],...]]}`, csapatonként a kezdőpozíciók (csak az aréna-régióban).
- `exits`: `[{"id","pos","radius"}]`, csak instance-template-ben: a dungeon kijárata (a világban nincsenek kijáratok).
- `waypoints`: `[{"id","pos","radius"}]`; az id-k globálisan egyediek.
- A W-007c-vel megszűnt a régió-JSON `city`, `safe`, `city_zone`, `pvp`, `safe_zones` és a nem-instance `exits`: a város (safe), a PvP-zóna és a névzónák a térkép zónái. A `last_city` (CharState, mentés) mindig `haelion`.
- Szerveroldali mezők (`mob_spawns`, `boss_spawn`) a kliensnek nem szükségesek.

## 8 Hibakódok

A hiba mindig `error` keretben jön (lásd 1. fejezet). A táblázat pontosan az `errors.ALL` tartalmát adja.

| Kód | Jelentés | Tipikus üzenetek |
|---|---|---|
| `ALREADY_FRIENDS` | már barát | `friend_add` |
| `ALREADY_IN_PARTY` | a játékos már partyban van | `party_invite`, `party_accept` |
| `ALREADY_IN_WORLD` | a kapcsolat már a világban van | `enter_world` |
| `ALREADY_QUEUED` | már sorban áll | `arena_queue` |
| `ALREADY_RAID` | a party már raid | `raid_convert` |
| `BAD_CREDENTIALS` | hibás felhasználónév vagy jelszó | `login` |
| `BAD_MESSAGE` | hibás keret: nem JSON, hibás burok, bináris keret, párosítatlan UTF-16 surrogate | bármely |
| `BAG_FULL` | nincs elég szabad táskahely | `equip`, `unequip`, `move_item`, `pickup`, `salvage`, `buy`, `craft`, `quest_turn_in` |
| `BANNED` | a fiók ki van tiltva (a hitelesítő adatok ellenőrzése után) | `login` |
| `BUSY` | a másik fél vagy a játékos épp foglalt (trade) | `trade_request`, `trade_accept`, `trade_confirm`, `arena_queue` |
| `CHAR_LIMIT` | elérte a fiókonkénti 4 karaktert | `char_create` |
| `FRIEND_LIST_FULL` | betelt a barátlista (50) | `friend_add`, `friend_accept` |
| `INTERNAL_ERROR` | kezeletlen szerverhiba; a kapcsolat megmarad | bármely |
| `INVALID_INPUT` | hibás, hiányzó vagy érvénytelen mező vagy állapot | szinte bármely |
| `INVITE_EXPIRED` | a meghívás lejárt vagy nem létezik | `party_accept`, `party_decline`, `trade_accept`, `trade_decline` |
| `IN_COMBAT` | harc közben nem lehet | `teleport`, `dungeon_enter`, `trade_request` |
| `IN_INSTANCE` | instance-ban vagy meccsben van | `arena_queue` |
| `ITEM_BOUND` | az item kötött, felvett vagy quest-item | `trade_offer`, `sell`, `salvage` |
| `LEVEL_TOO_LOW` | túl alacsony szint | `equip`, `craft`, `dungeon_enter` |
| `MAX_LEVEL` | az item már a legmagasabb enhance szinten van | `enhance` |
| `MUTED` | a fiók némítva van | `chat` |
| `NAME_TAKEN` | a felhasználó- vagy karakternév foglalt | `register`, `char_create` |
| `NOT_AT_ENTRANCE` | nincs a dungeon bejáratánál | `dungeon_enter` |
| `NOT_AT_WAYPOINT` | nincs városban vagy felfedezett waypointnál | `teleport` |
| `NOT_AUTHENTICATED` | előbb be kell jelentkezni | `char_list`, `char_create`, `enter_world` |
| `NOT_DISCOVERED` | a waypoint nincs felfedezve | `teleport` |
| `NOT_ENOUGH_GOLD` | kevés arany | `buy`, `craft`, `enhance`, `trade_offer` |
| `NOT_ENOUGH_MATERIALS` | kevés anyag | `craft`, `enhance` |
| `NOT_ENOUGH_PLAYERS` | raid-instance indításához kevés online tag | `dungeon_enter` |
| `NOT_IN_PARTY` | nincs partyban | `party_leave`, `party_kick`, `party_promote`, `chat`, `dungeon_enter`, `raid_convert` |
| `NOT_IN_RAID` | nem raidben van | `dungeon_enter` |
| `NOT_IN_TRADE` | nincs aktív trade | `trade_offer`, `trade_lock`, `trade_confirm`, `trade_cancel` |
| `NOT_IN_WORLD` | előbb `enter_world` kell | világbeli üzenetek |
| `NOT_LEADER` | csak a party vezetője teheti | `party_invite`, `party_kick`, `party_promote`, `raid_convert`, `arena_queue` |
| `NOT_NEAR_NPC` | nincs a közelben a megfelelő NPC | `sell`, `enhance`, `respec`, `craft`, `buy`, `quest_accept`, `quest_turn_in` |
| `NOT_QUEUED` | nincs sorban, vagy nincs függő meccs | `arena_leave_queue`, `arena_accept`, `arena_decline` |
| `PARTY_FULL` | betelt a party | `party_invite`, `party_accept` |
| `PARTY_SIZE` | nem megfelelő létszámú party a módhoz | `arena_queue` |
| `PLAYER_NOT_FOUND` | nincs ilyen karakter | `friend_add`, `friend_accept`, `friend_remove` |
| `PLAYER_OFFLINE` | a játékos nincs online | `chat`, `party_invite`, `trade_request` |
| `PROTO_MISMATCH` | a kliens `proto` száma nem egyezik | `hello` |
| `QUEST_INCOMPLETE` | a quest még nem teljesült | `quest_turn_in` |
| `QUEST_LOG_FULL` | betelt a questnapló (20) | `quest_accept` |
| `QUEST_NOT_ACTIVE` | a quest nem aktív | `quest_turn_in`, `quest_abandon` |
| `QUEST_UNAVAILABLE` | a quest nem vehető fel | `quest_accept` |
| `RATE_LIMITED` | túl sok üzenet vagy próbálkozás | bármely (lásd 9. fejezet) |
| `TOO_FAR` | túl messze van a célponttól | `pickup`, `npc_interact`, `buy`, `trade_request` |
| `UNKNOWN_TYPE` | ismeretlen üzenettípus (a dev üzenetek is ilyet kapnak, ha a dev kapcsoló ki van) | bármely |
| `WRONG_CLASS` | az item másik osztályé | `equip` |

## 9 Korlátok

- **Kézfogás:** a `hello` a kapcsolódás után 10 s-on belül meg kell érkezzen, különben 1008. A `proto` pontosan 2 kell legyen.
- **Rate limit:** minden üzenettípusnak van korlátja (`balance.json` → `net.rate_limits`, `[darab, ablak_s]` kapcsolatonként, és egy közös `default`). Túllépésre `RATE_LIMITED` jön; 10 s alatt 50 elutasításnál a szerver 1008-cal bont. Az `input` nincs korlátozva (saját árvízvédelme van: másodpercenként > 60 → 1008).

| Típus | Korlát [darab, ablak s] |
|---|---|
| `default` (minden más) | 40 / 1 |
| `hello` | 5 / 10 |
| `register` | 3 / 60 |
| `login` | 10 / 60 |
| `char_list` | 10 / 10 |
| `char_create` | 20 / 10 |
| `enter_world` | 5 / 10 |
| `respec` | 5 / 30 |
| `teleport` | 5 / 10 |
| `dungeon_enter` | 5 / 10 |
| `arena_queue` | 10 / 10 |
| `buy`, `sell`, `salvage` | 20 / 5 |
| `craft`, `enhance` | 10 / 5 |
| `party_invite` | 10 / 10 |
| `friend_add` | 10 / 30 |
| `friend_accept`, `friend_remove` | 20 / 10 |
| `trade_request` | 10 / 10 |
| `trade_offer` | 30 / 10 |
| `input` | nincs (saját árvízvédelem) |

- **Kapcsolatlimit:** IP-nként legfeljebb 8, összesen legfeljebb 200 kapcsolat; túllépéskor 1013. Állítható: `HAELION_MAX_CONN_PER_IP`, `HAELION_MAX_CONNECTIONS`. A loopback alapból kivétel; `HAELION_IP_LIMIT_LOOPBACK=1` mellett beleszámít.
- **Üzenetméret:** legfeljebb 65536 bájt (`HAELION_MAX_MESSAGE_BYTES`); túl nagy üzenetre 1009-es kóddal bont.
- **Szövegek:** felhasználónév 3–20, jelszó 8–128, karakternév 3–16, chat 1–200 karakter; táska 30 hely, legfeljebb 20 aktív quest, 50 barát, 3 fős party (raidben 10), 4 karakter fiókonként, trade-ajánlat legfeljebb 8 tétel.
- **Bejelentkezési próbák:** legfeljebb 5 hibás belépés felhasználónevenként 60 s alatt.
- **`INTERNAL_ERROR`:** kezeletlen szerverhiba esetén jön, a kapcsolat megmarad.

## Függelék A Dev-only üzenetek

**Csak `HAELION_DEV_CHEATS=1` mellett.** A kapcsoló alapból ki van kapcsolva, és ilyenkor minden alábbi üzenetre `UNKNOWN_TYPE` jön. A kliens éles buildje ezeket nem használja; terhelés- és összeomlásteszteléshez valók. Mindegyik `enter_world`-öt igényel (`NOT_IN_WORLD`), kivéve a `dev_stats`-ot.

| Irány | t | d | Megjegyzés |
|---|---|---|---|
| C→S | `dev_set_level` | `{"level", "gold"?}` | szint és arany beállítása; utána `stats`, `xp`, `level` és `gold` esemény jön, és a szint azonnal mentődik |
| C→S | `dev_time` | `{"t": 0..1}` | a napszak átállítása mindenkinek; utána mindenki kap egy `world_time` üzenetet; hibás `t` esetén `INVALID_INPUT` hiba jön |
| C→S | `dev_weather` | `{"kind", "intensity"?: 0..1, "wind"?: {"dir":[x,z], "strength": 0..1}, "fade_s"?: 0..120}` | a saját időjárás-zóna időjárása 10 percre a megadottra áll, utána a seedelt sorozat folytatódik; a régió minden játékosa kap egy `weather` üzenetet. Instance-ban, vagy ismeretlen `kind` esetén `INVALID_INPUT` hiba jön |
| C→S és S→C | `dev_boss_hp` | C→S: `{"pct": 1..100}`; S→C: `{"id","hp","hp_max"}` | a régió (instance) bossának HP-ja a megadott százalékra áll, így a fázisváltás, az addok és a jelölések igény szerint előidézhetők; ha nincs élő boss, `INVALID_INPUT` hiba jön |
| C→S és S→C | `dev_stats` | C→S: `{"reset"?}`; S→C: tick-költség, `players`, `instances` | `rid`-del válaszol |
| C→S | `dev_warp` | `{"id", "entrance"?}` | teleport egy dungeon bejáratához; `INVALID_INPUT` ismeretlen dungeonra, instance-ban vagy halottként |
| C→S | `dev_goto` | `{"region","x","z"}` | teleport egy nem-instance régió pontjára (`haelion` vagy `sample`; a világ POI-pontjai a `features.json`-ban) |
| C→S és S→C | `dev_spawn` | C→S: `{"mob","count"}` (normál vagy elit mob, boss nem); S→C: `{"count"}` | mobok idézése a játékos köré terheléses teszthez; `rid`-del válaszol |
| C→S és S→C | `dev_loot` | C→S: `{"gold"}` vagy `{"base","rarity"?,"qty"?}`; S→C: `{"id"}` | személyes ground loot a lábánál; a válasz a loot entity id |

## Változásnapló

- v0 (2026-12-02): fejlesztési változatok, lásd git history
- v1 (2026-12-02): első lezárt spec
- v1 (2026-12-04): az EntState kiegészült a `name` és a `char_id` mezővel játékosnál; `dev_boss_hp`; a `dev_set_level` eseményeket küld (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-04): irány és támadás-rögzítés (W-004): az `input` opcionális `strafe` mezője, az EntState `yaw` a test iránya, `balance.combat.action_root_ms` (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-04): terep (W-003): a régió-JSON `terrain` és `dev` mezője, EntState `state: "swim"`, `balance.terrain`/`balance.body`, a lejtő-, víz-, ütközés- és testblokkolási szabályok a 4. fejezetben (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-04): napszak és időjárás (W-005): S→C `world_time` és `weather` (6.17), `balance.world`, `shared/data/weather.json` (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-04): folyamatos világ (W-007c, D-35/D-36): a `haelion` az egyetlen játékvilág-régió (`greenvale`, `haelion_city`, `ember_wastes` megszűnt, nincsenek kijáratok és `region_change` a helyek között); S→C `zone` esemény; a `pvp_zone` zónaalapú (6.16); `weather.zone` időjárás-zóna id (6.17, `weather.json` `regions`); `explore`/`pvp_kill` quest-cél `zone` mezővel; régió-JSON `zone_names`, a `city`/`safe`/`city_zone`/`pvp`/`safe_zones` megszűnt; a dungeon-portálok a világban (a `proto` 1 marad; a kliensnek a régió-id-k és a quest-célmezők változását kell követnie)
- v1 (2026-12-09): playtest-javítások (PT-A1..PT-A4): `input.sprint`, `snap.stamina`/`stamina_max`, CharState `stamina`/`stamina_max`, `balance.stamina`, `player.sprint_mult`, `dodge.{blink_distance_m, stamina_cost}`, `classes.json` `dodge_style`, AOI `dodge` esemény (`style`: `leap`|`roll`|`blink`); lejtő a lejtő-raszter szerint, világ pereme (`features.json` `walk_bounds`, `terrain.edge_margin_m`). Új hibakód nincs (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-09): élő világ, 1. fázis (LW-A1..A4): az EntState mob-entitásán `elite: true` + `name` (generált elit) és `night: true` (éjszakai réteg); a `death` esemény `night?` mezője; új mobok (goblin, farkas-, bandita-, élőhalott-szintek, vadállatok `deer`/`rabbit`/`wild_boar`/`tusker` `wildlife` mezővel), új anyagok (`raw_hide`, `boar_tusk`), `shared/data/camps.json` (nem törő változás, a `proto` 1 marad; a kliensnek az új `model`-azonosítók kellenek, hiányukban a tintázott humanoid tartalék jelenik meg)
- v1 (2026-12-09): ugrás és irányított dodge (S-050): C→S `input.jump` (nyomásszámláló) és `input.dodge_dir`; EntState `jy` (a talaj fölötti magasság, a `pos`-szal együtt interpolálandó); AOI `jump` esemény (`t`: indulási tick); `balance.jump.{height_m, duration_s, cooldown_s, stamina_cost}` (nem törő változás, a `proto` 1 marad; a `jump`/`dodge_dir` nélküli régi kliens változatlanul működik)
- v1 (2026-12-09): kamerairányú célzás (S-051): a `target` a célkereszt talajpontja, a `yaw` a kamera iránya (tartalék); a talajra célzott körök (`arrow_rain`, `heal_circle`) célpontja az első akadálynál megáll; `|target|` > 1e6 `INVALID_INPUT`; `combat.aim_min_dist_m`; új mező nincs (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-09): többcélpontos közelharci ív (S-052): egy csapás célpontonként egy `dmg` eseményt ad (legközelebbi elöl), legfeljebb `max_targets` célpontra (`classes.json` `basic_attack` és `abilities.json` opcionális mező), a további célpontok sebzése `balance.combat.melee_extra_target_mult`-szoros, a falon túli célpont nem sérül; `balance.combat.{melee_max_targets, melee_extra_target_mult}`; új esemény- vagy üzenetmező nincs (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-09): lövedékek (S-053): AOI `proj` (indulás: `id`, `src`, `pos`, `dir`, `speed`, `range`, `pierce`) és `proj_end` (`id`, `pos`, `why`: `hit`\|`blocked`\|`range`) esemény; `pierce` (legtöbb találat) opcionális mező a lövedék-képességeken, `piercing_shot` = 3; a lövedék a célpontnál nem áll meg, csak a hatótávnál, az első találatnál (átszúrásnál az utolsónál), akadálynál vagy a világ peremén (nem törő változás, a `proto` 1 marad; a régi kliens az ismeretlen eseményeket figyelmen kívül hagyhatja)
- v1 (2026-12-09): mozgás támadás közben (S-054): a játékos az action-ablakban (`combat.action_root_ms`) nem áll meg, hanem `balance.combat.attack_move_mult` (0,5) szorzóval lassabban mozog (nincs futás, a `yaw` és az `attack` állapot marad; opcionális `move_mult` a képességen/alaptámadáson); a cast továbbra is rögzít, a mobok megállása változatlan; új üzenet- vagy eseménymező nincs (a kliens predikciójának az ablakot és a szorzót követnie kell; a `proto` 1 marad)
- v1 (2026-12-09): mob-AI (S-055): az alaptámadás felkészüléssel érkezik, és `telegraph` esemény (`ab: "attack"`, `shape: "cone"`) jelzi; a mobok lassabban üldöznek és ritkábban támadnak, látás nélkül nem aggrózik a mob, a harci zajra késéssel csatlakozik, a távolsági mob hátrál, a messzire menekülő játékost elengedi; `balance.ai.{chase_speed_mult, attack_interval_mult, attack_windup_s, leash_min_m, give_up_m, noise_radius_m, noise_delay_s}`, mobonként opcionális `attack_windup_s` és `give_up_m` (a boss változatlan; új esemény- vagy üzenetmező nincs, a `proto` 1 marad)
- v1 (2026-12-09): mage és loadout (S-057): a `cleric` osztály azonosítója `mage` (DB-migráció 014: `characters.class`, `items.base` `mace_*` -> `wand_*`; a `char_create` a `cleric` értéket elutasítja); `input.act` új értéke `attack2` (jobb egér), az `ab5` megszűnt (`ab1`..`ab4` marad); CharState `loadout` `{rmb, skills}` (az `abilities` változatlanul = `skills`); `classes.json` `rmb` + pontosan 4 `abilities`, mage `weapon_basic` (fegyvertípusonkénti alaptámadás); `items.json` típus `two_handed` (`staff`), új `wand` típus (a `mace` megszűnt); új képességek (javasolt, jóváhagyásra vár): heavy_strike, whirlwind, earthshatter, quick_shot, concussive_shot, caltrop_burst, arcane_blast, frost_nova, fireball (nem törő a `proto` szempontjából, a `proto` 1 marad).
- v1 (2026-12-14): fix napszak és kikapcsolható időjárás (S-061, D-53..D-62): opcionális `balance.world.fixed_time` (0..1) és `balance.world.weather_enabled` (bool, alapból igaz); fix idővel a `world_time` mindig `t` = `fixed_time` és `day_s` = 1 000 000 000 (a kliens interpolációja így nem mozdul, a fázis a `phases` szerint számolódik, a `dev_time` nem hat); kikapcsolt időjárással nincs `weather` üzenet és nincs időjárás-zóna; a `balance.json` alapértéke változatlan (napszak + időjárás), a kezdősziget adata kapcsolja ki (nem törő változás, a `proto` 1 marad)
- v1 (2026-12-14): többszintű járófelületek (S-060): opcionális `shared/world/<map>/decks.json` (`poly`/`strip`/`mesh`, él: `rail`/`open`/`link`, `mat`), padlószabály és közös vektorok (`shared/data/deck_vectors.json`), a rail-collider alakja, `collision` `y0`/`y1`/`profile`, `mob_spawns[].y`; EntState `fy` (+ `fy: null` a talajra lépéskor) és `state: "fall"`; AOI esemény `fall` (`src`, `from_y`, `to_y`, `dmg`); esés-sebzés nem öl (`balance.fall`), `balance.deck.level_band_m` (3.1 fejezet; nem törő változás, a `proto` 1 marad; deck nélküli térképen semmi nem változik)
- v2 (2026-12-14): célkijelölés-alapú harc (S-063, D-63), TÖRŐ változás, `proto` 2: C→S `input` új `select` (id\|null, ragadós) és `auto` (bool, ragadós) mezői, `act` = `ab1`..`ab8` (`attack`, `attack2`, `dodge` megszűnt), a `target`, `strafe`, `dodge_dir` mezők megszűntek; `snap.combat` `{target, auto, pause}` (csak változáskor); AOI `cast` új alakja (`src`, `ab`, `dst`, `windup_ms`), `dmg.ab` mindig, új `miss` (`why`: `dodge`\|`gone`), `proj` (célkövető: `id`, `src`, `dst`, `ab`, `pos`, `speed`) és `proj_end` (`why`: `hit`\|`lost`\|`range`), saját `deny` (`why`: `target`\|`range`\|`los`\|`facing`\|`cd`\|`busy`); megszűnt a `dodge`, `telegraph`, `mark` esemény, a `state: "dodge"`, a `pierce`, a `melee_arc`/`cone`/`line` alakzat, a raid-/bossmechanika (`bosses.json` `mechanics`); CharState `loadout` = `{bar}` (legfeljebb 8), `derived.dodge`; `balance.dodge_stat`, `balance.combat.{backpedal_mult, front_deg, windup_melee_s, windup_ranged_s, circle_max_targets}`; `abilities.json` alakzatai `target`\|`projectile`\|`circle`; az auto-attack nem lassít, az azonnali képesség igen (S-054), hátrálás ×0,6 futás nélkül, cast alatt az ugrás megtagadott, a hatótáv/LOS/irány csak a felkészülés kezdetén számít, a lövedék LOS-át csak indításkor ellenőrzi a szerver

- v2 (2026-12-14): képesség-sor és játékos-szint (S-064), nem törő változás, a `proto` 2 marad: felkészülés alatti `ab1`..`ab8` nyomás nem `deny` `busy`, hanem sorba kerül (egy várakozó nyomás, a legutóbbi nyer, lefut a felkészülés végén a szokásos ellenőrzésekkel, `balance.combat.ability_queue_s` 1,0 s után `deny` `busy`); az EntState új `level` mezője játékosnál (teljes bejegyzésben mindig, szintlépéskor delta-ként); tips.json új vezérlés-szövegek, a `first_dodge` trigger megszűnt; a régió-JSON opcionális `xp_mult` mezője (csak szerveroldali: a mob-XP szorzója a régióban; `forest_isle`: 0,78), a `dodge` és `telegraph_warn` hang kikerült az audio-manifestből
- v2 (2026-12-14): játékos HP-regeneráció (S-065), nem törő változás, a `proto` 2 marad: `balance.hp_regen` {`in_combat_pct_per_s`, `out_combat_pct_per_s`, `out_combat_delay_s`}; új mező nincs, az EntState `hp` a regeneráció miatt gyakrabban változik
