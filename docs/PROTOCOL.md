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
| S→C | `char_create_ok` | `{"char": {"id", "name", "class", "level"}}` |
| C→S | `enter_world` | `{"char_id": int}` |
| S→C | `world_enter` | `{"you": <entity_id>, "region": str, "tick": int, "self": <CharState>}` |

A sikeres `register` és `login` is hitelesíti a kapcsolatot. Egy újabb `login` ugyanazon a kapcsolaton lecseréli a fiókot és a tokent. A válasz mindig visszaküldi a kérés `rid`-jét.

**Megkötések:**
- felhasználónév: 3–20 karakter, `[A-Za-z0-9_]`;
- jelszó: 8–128 karakter;
- karakternév: 3–16 karakter, `[A-Za-z][A-Za-z0-9]*`; kis- és nagybetűtől függetlenül egyedi;
- legfeljebb 4 karakter fiókonként;
- hibás belépésből legfeljebb 5 lehet felhasználónevenként 60 másodperc alatt.

**Hibakódok:**
- `BAD_MESSAGE`, `UNKNOWN_TYPE`, `PROTO_MISMATCH`;
- `NOT_AUTHENTICATED`, `BAD_CREDENTIALS`, `NAME_TAKEN`, `INVALID_INPUT`, `CHAR_LIMIT`, `RATE_LIMITED`;
- `ALREADY_IN_WORLD`, `NOT_IN_WORLD` (ez utóbbit egy `enter_world` előtt küldött `input` váltja ki);
- `NOT_NEAR_NPC` (`sell`, `enhance` vagy `respec`, ha nincs a közelben a megfelelő NPC);
- `LEVEL_TOO_LOW`, `WRONG_CLASS`, `BAG_FULL` (inventory);
- `TOO_FAR`, `MAX_LEVEL`, `NOT_ENOUGH_GOLD`, `NOT_ENOUGH_MATERIALS` (loot, enhance);
- `NOT_AT_WAYPOINT`, `NOT_DISCOVERED`, `IN_COMBAT` (teleport);
- `QUEST_UNAVAILABLE`, `QUEST_NOT_ACTIVE`, `QUEST_INCOMPLETE`, `QUEST_LOG_FULL` (questek);
- `NOT_AT_ENTRANCE` (dungeon);
- `PLAYER_OFFLINE`, `NOT_IN_PARTY`, `ALREADY_IN_PARTY`, `PARTY_FULL`, `NOT_LEADER`, `INVITE_EXPIRED` (chat, party);
- `PLAYER_NOT_FOUND`, `FRIEND_LIST_FULL`, `ALREADY_FRIENDS` (barátok);
- `BUSY`, `ITEM_BOUND`, `NOT_IN_TRADE`, `INTERNAL_ERROR` (trade);
- `ALREADY_RAID`, `NOT_IN_RAID`, `NOT_ENOUGH_PLAYERS` (raid);
- `IN_INSTANCE`, `ALREADY_QUEUED`, `PARTY_SIZE`, `NOT_QUEUED` (aréna).

**`enter_world` és `world_enter`:**
- Ismeretlen vagy más fiókhoz tartozó karakterre `INVALID_INPUT` jön.
- A `world_enter` válasz visszaküldi a kérés `rid`-jét.
- A kapcsolat bontása kilépést jelent a világból.

**CharState:**
```
{"id": char_id, "name", "class", "level", "hp", "hp_max", "pos": [x, z], "yaw",
 "attributes": {"str", "dex", "int", "vit"},
 "derived": {"attack", "defense", "crit", "atk_speed", "hp", "resist"},
 "abilities": [ability_id], "xp", "xp_next", "free_points"}
```
- Az `attributes` már a kiosztott pontokat is tartalmazza.
- A 60. szinten az `xp_next` értéke 0.
A `you` mező a világbeli entity id, a CharState `id` mezője pedig a karakter id-je; a kettő nem ugyanaz.

**Régió:**
- A kliens a `shared/data/regions/<region>.json` fájlból építi fel a pályát.
- Az akadály `radius` vagy `size` mezője a méterben megadott ütközési kiterjedés.
- A `scale` és a `yaw` csak a megjelenítést befolyásolja.
- A box akadályok tengelyhez igazítottak.
- Opcionális mező: `city_zone: {"pos": [x, z], "radius"}`. A játékos ebben a zónában frissíti a `last_city` értékét, vagyis az újraéledési várost.
- A `world_enter.self` mentett `pos`, `yaw` és `hp` értékeket tartalmaz (S-008). Új karakter, érvénytelen mentett pozíció és 0 HP esetén a spawnponton jelenik meg, teli HP-val.

## Játékmenet
| Irány | t | d |
|---|---|---|
| C→S | `input` | `{"seq": int, "move": [x, z], "yaw": float, "act": null | "attack" | "dodge" | "ab1".."ab5", "target": [x, z] | null}` |
| S→C | `snap` | `{"tick": int, "ack": <legutóbb feldolgozott input seq>, "ents": [<EntState>], "gone": [entity_id]}` |
| S→C | `ev` | `{"tick": int, "list": [<Event>]}` |

**Input:**
- Amíg a játékos a világban van, a kliens **pontosan 50 ms-onként küld egy inputot** (egy tickhez egyet), akkor is, ha `move` = [0, 0].
- A szerver tickenként egy inputot dolgoz fel, egy tick (dt = 0,05 s) mozgásával. Ha egy tickre nem érkezik input, abban a tickben nincs mozgás; az inputot nem ismétli meg a szerver.
- A sorban legfeljebb 3 input várakozhat, és ha betelik, a legrégebbi esik ki. Az elavult vagy már feldolgozott `seq` értékeket a szerver figyelmen kívül hagyja.
- Ha másodpercenként 60-nál több input érkezik, a szerver 1008-as kóddal bontja a kapcsolatot.
- A `move` hosszát a szerver legfeljebb 1-re vágja. A `yaw` értéket ±π közé hozza.
- A kliens predikciója pontosan ezt a lépést szimulálja: `class move_speed × dt`, ütközéssel együtt, ugyanazzal a régió-JSON-nal.

**Snapshot:**
- A `snap` üzenet csak akkor megy ki, ha változott valami, vagy ha változott az `ack`.
- A játékos saját entitása is benne van.
- A delta snapshotot az AOI-ra (~40 m-es sugár) küldi a szerver. Az új entitás első megjelenésekor teljes állapot megy, utána már csak a megváltozott mezők a `pos`, `yaw`, `hp`, `hp_max` és `state` közül.
- A `pos` 0,01-re, a `yaw` 0,001-re kerekítve megy.
- Az AOI-ból kilépő entitás a `gone` listába kerül.
- Az EntState `proto` mezője játékosnál az osztály id-je, mobnál a mob id-je (például `skeleton_warrior`).
- Ha a kliens nem győzi a fogadást, a szerver 1008-as kóddal bontja a kapcsolatot.
- **EntState:** `{"id", "kind": "player"|"mob", "proto": str, "pos": [x, z], "yaw", "hp", "hp_max", "state": "idle"|"move"|"attack"|"cast"|"dodge"|"dead"}`. Delta snapshotban a `kind` és a `proto` csak az első megjelenéskor szerepel.
- **Event:** `{"k": "dmg", "src", "dst", "amt", "crit": bool}` · `{"k": "cast", "src", "ab", "target": [x, z]}` · `{"k": "death", "id"}` · `{"k": "respawn", "id", "pos"}` · `{"k": "cd", "ab", "ready_tick"}` (csak a saját játékosnak).
- A sebzést, a cooldownt és a találatot kizárólag a szerver számolja; a kliens csak megjeleníti.

**Harc (S-006):**
- **Irány:** `yaw = atan2(dx, dz)`, azaz az előre-vektor (x, z) síkban `(sin yaw, cos yaw)`.
  - Támadásnál, castnál és dodge-nál a szerver a célzás irányába fordítja a játékost.
  - Ha nincs `target`, vagy az a játékos saját pozíciója, a jelenlegi `yaw` irányába céloz.
- **Érvényesség:** az `act` értéke csak `null`, `attack`, `dodge` vagy `ab1`..`ab5` lehet, a `target` pedig `null` vagy `[x, z]`. Minden más esetben `INVALID_INPUT` hiba jön.
- **Célzás:** az `ab1`..`ab5` a CharState `abilities` listájának sorrendjét követi. A `target` értékét a szerver a képesség hatótávjára vágja.
- **Figyelmen kívül hagyott input:** halál, kábulás, cast és dodge közben a szerver az inputot nyugtázza (`ack`), de a benne lévő mozgást, akciót és yaw-t eldobja.
  - A cast alatt a játékos nem mozoghat.
  - A kábulás megszakítja a castot.
- **Állapot:** amikor egy támadás vagy cast lezárul, az állapot `attack`, egészen addig, amíg a következő input `move` vagy `idle` állapotot nem hoz.
- **Halál:** halott játékos 5 s múlva éled újra a régió várospontján, teli HP-val. A halott mob 2 s múlva a `gone` listába kerül, és a `respawn_s` letelte után ugyanabban a spawncsoportban jelenik meg újra.
- **Események:** a játékos azokat az eseményeket kapja, amelyek az AOI-ján belül történnek.
- **Új és pontosított eseménymezők:**
  - `{"k":"heal","src","dst","amt"}`: az `amt` a ténylegesen visszakapott HP. A `heal_pct` a célpont `hp_max` értékének a hányada.
  - `{"k":"cast","src","ab","target"}`: az `ab` értéke alaptámadásnál `"attack"`, egyébként a képesség id-je. A `target` a hatótávra vágott célpont.
  - `{"k":"cd","ab":"dodge","charges":n,"ready_tick"}`: a `ready_tick` a következő tick, amelyen dodge-olni lehet. Ha van szabad töltés, ez az aktuális tick.

**Progression (S-010, S-011):**

| Irány | t | d |
|---|---|---|
| C→S | `alloc_points` | `{"str","dex","int","vit"}` |
| C→S | `respec` | `{}` |

- **`alloc_points`:** a hiányzó kulcs 0-nak számít. Minden érték nemnegatív egész szám, ismeretlen kulcs nem lehet, és az összeg legfeljebb `free_points` lehet. Ha ezek közül bármelyik sérül, `INVALID_INPUT` hiba jön.
- **`respec`:** csak egy `trainer` NPC interakciós sugarán belül működik, egyébként `NOT_NEAR_NPC` hiba jön. Az összes kiosztott pontot visszaadja.
- Mindkét üzenet előbb `enter_world`-öt igényel, enélkül `NOT_IN_WORLD` hiba jön. Siker esetén a válasz egy `stats` esemény.
- **Új események** (az `ev` listában, `rid` nélkül):
  - `{"k":"xp","amt","xp","xp_next"}`: csak a saját játékosnak.
  - `{"k":"stats","attributes","derived","hp_max","free_points"}`: csak a saját játékosnak, szintlépés, `alloc_points` és `respec` után.
  - `{"k":"level","id","level"}`: az AOI-ban lévő játékosoknak.
- **Az XP szabályai:**
  - Mob halálakor minden játékos, aki sebezte, teljes XP-t kap.
  - Ha a játékos több mint 2 szinttel magasabb a mobnál, minden további szintkülönbség 10%-kal csökkenti az XP-t, legfeljebb 10%-ig.
  - Szintlépéskor a karakter teljes HP-t kap és +2 szabad pontot.

**Itemek és inventory (S-012, S-013):**

| Irány | t | d |
|---|---|---|
| S→C | `inventory` | `{"gold", "bag": [Item\|null ×30], "equip": {slot: Item}}` (közvetlenül a `world_enter` után) |
| C→S | `equip` | `{"uid"}` |
| C→S | `unequip` | `{"slot"}` |
| C→S | `move_item` | `{"uid", "to": 0..29}` |
| C→S | `drop_item` | `{"uid"}` (az item megsemmisül) |

- **Item:** `{"uid","base","rarity","ilvl","affixes":[[stat,value]],"enhance","bound"}`.
  - A kliens a `base` mező alapján a `shared/data/items.json`-ból olvassa ki a `model` mezőt, az alapstatokat, a slotot és a típust.
  - Slotok: `weapon`, `offhand`, `helmet`, `chest`, `gloves`, `boots`, `ring`.
- **`move_item`:** ha a cél táskahelyen van item, a kettő helyet cserél. Felvett itemet csak üres helyre lehet áthelyezni, egyébként `BAG_FULL` hiba jön.
- **`unequip`:** ha nincs szabad táskahely, `BAG_FULL` hiba jön.
- **`INVALID_INPUT` hiba jön, ha:** a uid ismeretlen, a slot hibás vagy üres, a `to` index hibás, vagy `equip` esetén az item már fel van véve.
- Előbb mindegyik üzenet `enter_world`-öt igényel, enélkül `NOT_IN_WORLD` hiba jön.
- **Az `inv` esemény** (csak a saját játékosnak): `{"k":"inv","bag":{"<idx>": Item|null},"equip":{"<slot>": Item|null}}`. Csak a megváltozott elemeket tartalmazza. Felszerelésváltáskor egy `stats` esemény is jön.
- **Az EntState `eq` mezője:** `{slot: model_id}` a `weapon`, `offhand`, `helmet`, `chest`, `gloves` és `boots` slotra. A gyűrű nem látszik.
  - Az entitás első megjelenésekor mindig benne van (mobnál és üres felszerelésnél `{}`).
  - Ha változik, a teljes dict újra elküldésre kerül.
- **Kezdőfelszerelés:** minden új karakter megkapja az osztályának megfelelő common tier 1 fegyvert és offhandet, felvéve:
  - warrior: `sword_t1` és `shield_t1`;
  - ranger: `bow_t1` és `quiver_t1`;
  - cleric: `mace_t1` és `tome_t1`.

**Loot, gazdaság, enhance, setek (S-014–S-016):**

| Irány | t | d | Megkötés |
|---|---|---|---|
| C→S | `pickup` | `{"id"}` (loot entity id) | csak a saját loot; legfeljebb 3 m-ről, különben `TOO_FAR`; tele táskánál `BAG_FULL` |
| C→S | `sell` | `{"uid"}` | csak `vendor` NPC közelében (`NOT_NEAR_NPC`); felvett vagy kötött item nem adható el |
| C→S | `salvage` | `{"uid"}` | bárhol, csak táskában lévő itemre |
| C→S | `enhance` | `{"uid"}` | csak `enhancer` NPC közelében (`NOT_NEAR_NPC`); táskában lévő vagy felvett itemre |
| C→S | `npc_interact` | `{"id"}` (NPC entity id) | az NPC interakciós sugarán (alap 3 m) belül, különben `TOO_FAR`; válasz: `npc_dialog` |
| S→C | `npc_dialog` | `{"id","name","roles":[...],"dialog","stock"?:[{"base","rarity","price"}]}` | `stock` csak vendornál |
| C→S | `buy` | `{"npc","index","qty"?}` | `npc` = entity id, `index` = a `stock` indexe; `qty` (1–99, alap 1) csak anyagnál >1; `NOT_ENOUGH_GOLD`, `BAG_FULL`, `TOO_FAR`; siker: `gold` és `inv` esemény |

- **NPC entity:** `kind:"npc"`, `proto` = az NPC id-ja (`npcs.json`); statikus. A `hp`/`hp_max` mindig 1, `state:"idle"`, `eq:{}`: tartalmatlan, a kliens hagyja figyelmen kívül. Nem támadható. A modell az `npcs.json` `model` mezője (`npc_merchant`, `npc_blacksmith`, `npc_mage`, `npc_guard`, `npc_elder`), a név az `npc_dialog`-ban jön.

- **Ground loot:** csak a gazdája snapshotjában jelenik meg.
  - Mezői: `kind:"loot"`, a `proto` az item base id-je vagy `"gold"`, az első megjelenéskor pedig egy `rarity` mező is van.
  - A `hp`, `state` és `eq` mező is benne van, de értéke tartalmatlan; a kliens hagyja figyelmen kívül.
  - 60 s után eltűnik, és a `gone` listába kerül.
- **Események** (csak a saját játékosnak): `{"k":"gold","gold"}` és `{"k":"enhance","uid","ok","level"}`.
  - Egy felvétel vagy salvage két `inv` eseményt is kiválthat.
- **A `stats` eseményben és a CharState-ben** van egy `sets` mező: `[{"id","count","active":[küszöb]}]`.
- **Az Item új mezője a `qty`** (alapértéke 1).
  - Az anyagok `kind:"material"` típusú alapitemek, legfeljebb 99 darab fér egy helyre.
  - Nincs slotjuk, ezért nem lehet felvenni őket.
- **Enhance:**
  - Szintenként +5%-ot ad az alapstatokhoz; a bónuszstatokhoz nem.
  - A siker esélye +0-n 100%, +9-en 20%. Sikertelenség esetén az arany és az anyag elfogy, de az item nem sérül.
  - Az értékek a `balance.json`-ban hangolhatók.

**Chat, party, barátok (S-026–S-028):**

| Irány | t | d |
|---|---|---|
| C→S | `chat` | `{"ch":"say"\|"party"\|"global"\|"whisper","text","to"?: karakternév}` |
| S→C | `chat` | `{"ch","from","from_id","text","to"?}`; rendszerüzenet: `{"ch":"system","text"}` |
| C→S | `party_invite` / `party_accept` / `party_decline` | `{"name"}` / `{"party"}` / `{"party"}` |
| C→S | `party_leave` / `party_kick` / `party_promote` | `{}` / `{"char_id"}` / `{"char_id"}` |
| S→C | `party_invite` | `{"party","from"}` (a meghívottnak) |
| S→C | `party` | `{"id","leader","members":[{"char_id","name","class","level","online","hp","hp_max","region","pos"?}]}` |
| S→C | `party_update` | `{"id","members":[{"char_id","hp","hp_max","region","pos"?}]}` |
| C→S | `friend_add` / `friend_accept` / `friend_remove` | `{"name"}` / `{"char_id"}` / `{"char_id"}` |
| S→C | `friends` | `{"list":[{"char_id","name","class","level","online","status"}]}` |

**Chat:**
- A `say` csatornát a 30 m-en belüli játékosok kapják meg, ugyanabban a régióban vagy instance-ban.
- A `whisper` címzettje karakternév; kis- és nagybetűtől függetlenül egyezik.
- A küldő is visszakapja a saját whisperjét, `to` mezővel.
- A szöveg 1–200 karakter lehet, vezérlőkarakterek nélkül.
- Legfeljebb 5 üzenet mehet 5 s alatt, efölött `RATE_LIMITED` hiba jön.

**Party (3 fő):**
- A `party` üzenet minden változáskor teljes állapotot küld. A `party {"id": null}` azt jelenti, hogy a címzett kilépett, vagy a party feloszlott.
- A party az első meghívással jön létre, és feloszlik, ha 2-nél kevesebb tagja marad, és nincs függő meghívás.
- A meghívás 60 s után lejár.
- A `party_update` üzenet másodpercenként kétszer megy, csak az online tagokról. A `pos` mező csak akkor szerepel benne, ha a tag ugyanabban a régióban vagy instance-ban van.
- A kilépett tag 5 percig offline-ként a partyban marad.
- **Közös jóváírás (csak nyílt világban):** ha egy mob meghal, minden olyan élő tag, aki 50 m-en belül van egy jóváírt (a mobot sebző) tagtól, megkapja:
  - az XP-t: `mob_xp × (1 + 0,1·(n−1)) / n`, ahol n a jogosult tagok száma;
  - a quest-ölést;
  - egy saját lootdobást.
- Party-tagok nem sebezhetik egymást.

**Barátok (legfeljebb 50, a függő kérések is beleszámítanak):**
- A `status` értéke `accepted`, `pending_out` (te kérted) vagy `pending_in` (ő kérte).
- Ha a másik fél már küldött kérést, a `friend_add` elfogadja azt.
- A `friend_remove` függő kérésnél elutasítást vagy visszavonást jelent.
- A `friends` lista a `quest_log` után jön.
- **Események:** `{"k":"friend","char_id","name","class","level","online","status"}` (kérés vagy elfogadás), `{"k":"friend","char_id","status":"removed"}` (törlés) és `{"k":"friend","char_id","online"}` (be- vagy kilépés).

**Trade (S-029):**

| Irány | t | d |
|---|---|---|
| C→S | `trade_request` | `{"char_id"}` |
| S→C | `trade_request` | `{"from_id","from"}` |
| C→S | `trade_accept` / `trade_decline` | `{"from_id"}` |
| C→S | `trade_offer` | `{"items":[{"uid","qty"?}],"gold"}` |
| C→S | `trade_lock` / `trade_confirm` / `trade_cancel` | `{}` |
| S→C | `trade` | `{"id","with_id","with","mine":{"items","gold","locked","confirmed"},"theirs":{...}}` |
| S→C | `trade` (vége) | `{"id": null, "reason"}` |

- **Kérés:**
  - A két fél legfeljebb 10 m-re lehet egymástól, ugyanabban a régióban vagy instance-ban.
  - A kérés 30 s után lejár, ekkor `INVITE_EXPIRED` hiba jön.
  - Ha a másik fél épp tradel vagy halott, `BUSY` hiba jön. Harc közben `IN_COMBAT` hiba jön.
- **Ajánlat:**
  - Legfeljebb 8 tételt tartalmazhat.
  - Csak táskában lévő, nem felvett, nem kötött és nem quest-itemet lehet felajánlani, különben `ITEM_BOUND` hiba jön.
  - Ha bármelyik fél módosítja az ajánlatát, mindkét zárolás feloldódik.
- **Csere:** csak akkor megy végbe, ha mindkét fél zárolt és megerősített.
  - Egyetlen adatbázis-tranzakcióban történik, és a szerver közben mindent újraellenőriz.
  - Ha valamelyik táska megtelik, a trade megszakad `bag_full` okkal.
- **A `reason` mező lehetséges értékei:** `completed`, `cancelled`, `distance` (15 m-nél nagyobb távolság), `death`, `region`, `disconnect`, `bag_full`, `invalid`, `error`.

**Csoportos dungeon (S-030):**
- A `dungeon_enter` a party közös instance-át hozza létre, vagy ahhoz csatlakoztat.
  - Ha a dungeon `max_players` értéke 1-nél nagyobb, csak party-taggal lehet belépni, különben `NOT_IN_PARTY` hiba jön.
  - A solo kripta változatlanul solo maradt.
- **Kizárás:** ha valaki bent kilép a partyból, kap egy `{"k":"dungeon","id","status":"expelled","in_s":30}` eseményt, és 30 s múlva kikerül az instance-ból.
- Az instance-on belül is a party szabályai szerint jár a közös XP, a quest-jóváírás és a loot.
- **Boss-skálázás:** minden további játékos után a boss +80% HP-t és +20% sebzést kap.

**Raid (S-031):**
- **Átalakítás:** a party vezetője a `raid_convert {}` üzenettel alakítja raiddé. Hibák: `NOT_IN_PARTY`, `NOT_LEADER`, `ALREADY_RAID`.
  - Raidben a `party_invite` legfeljebb 10 főig fogad el tagot.
  - A `party` üzenetben ilyenkor `"raid": true` szerepel, és minden tagnál egy `"group": 1|2` mező (5 fős csoportok).
- **Belépés** az `ashen_sanctum` raidbe, `dungeon_enter`-rel:
  - csak raid lehet belépni, különben `NOT_IN_RAID` hiba jön;
  - új instance-hoz legalább 5 online tag kell, különben `NOT_ENOUGH_PLAYERS` hiba jön;
  - a 20. szint alatt `LEVEL_TOO_LOW` hiba jön.
- **Csapatmechanikák:** a `{"k":"mark","src","kind":"spread"|"stack"|"fixate","targets":[entity id],"radius","resolve_tick"}` esemény jelzi őket.
  - A kör a megjelölt játékost követi, külön `telegraph` esemény nincs.
  - A feloldás egy `cast` esemény, amelynek `ab` mezője `raid_spread`, `raid_stack` vagy `fixate_blast`.
  - `spread`: minden megjelölt játékos körül robbanás, ami a közelében álló szövetségeseket is eltalálja.
  - `stack`: a sebzés megoszlik a körben állók között.
  - `fixate`: egy add (`src`) üldözi a célpontot, és érintéskor felrobban. Ha a célpont meghal, az add új célpontot választ, és új `mark` esemény jön.
- **Heti lockout:**
  - Szerda 00:00 UTC-ig tart.
  - A boss megölésekor a játékos kap egy `{"k":"lockout","raid","until"}` eseményt.
  - A `world_enter.self` és a `region_change.self` egy `lockouts: [{"raid","until"}]` mezőt kap.
  - Zárolt karakter beléphet és harcolhat, de boss-lootot nem kap.
- **Skálázás:** a boss HP-ja és sebzése a pull pillanatában a létszám alapján rögzül.

**PvP aréna (S-032):**

| Irány | t | d |
|---|---|---|
| C→S | `arena_queue` | `{"mode":"1v1"\|"3v3"}` |
| C→S | `arena_leave_queue` | `{}` (egy függő meccset is elutasít) |
| C→S | `arena_accept` / `arena_decline` | `{"match"}` |
| S→C | `arena_queue` | `{"mode","state":"queued"\|"left","rating"?}` |
| S→C | `arena_found` | `{"match","mode","accept_s"}` |
| S→C | `arena_cancelled` | `{"match","reason":"declined"\|"timeout"\|"unavailable"}` (a többiek az eredeti várakozási idejükkel kerülnek vissza a sorba) |

- **Hibák:**
  - `INVALID_INPUT`: hibás mód, vagy halott a karakter;
  - `IN_INSTANCE`: instance-ban van, vagy már meccsben;
  - `ALREADY_QUEUED`, `NOT_LEADER`, `PARTY_SIZE`, `NOT_QUEUED`;
  - `BUSY`: trade közben.
- **3v3:** a pontosan 3 fős party egy csapat. Az egyedül sorba álló játékosokat a matchmaking rating alapján csoportosítja.
- **Belépés:** a `region_change` egy `arena: {"mode","team"}` mezőt kap, az `instance` mező mellett.
- **Normalizált statok:** az arénában a `self.derived` a normalizált statokat mutatja. Mindenki 20. szintű alapot és egy közös aréna-gear profilt kap, a saját felszerelés nem számít.
- **Események:**
  - `{"k":"arena","state":"countdown"|"fight","until_tick","team"?}`: a visszaszámlálás alatt a szerver eldobja az inputot;
  - `{"k":"arena","state":"ended","winner":0|1|null,"rating":{"old","new"}}`: a `null` döntetlent jelent (időtúllépésnél egyenlő HP%).
- **Halál az arénában:** nincs újraéledés, a halott játékos a meccs végéig néző.
- **Kilépés a meccs végén:** a játékos oda kerül vissza, ahol a meccs kezdetén állt.
- **Kilépés meccs közben:** a disconnect azonnali vereség.
- **Rating:** Elo, K = 32. A CharState-ben `arena: {"1v1": r, "3v3": r}` szerepel, a kezdőérték 1500.

**Nyílt PvP zóna (S-033):**
- **Régió és bejárat:** az új régió az `ember_wastes`. A Greenvale `wastes_gate` kijáratán át érhető el, a `[0,-94]` pontnál.
- **Régió-JSON:**
  - `pvp: true` jelöli a PvP-régiót;
  - `safe_zones: [{"pos","radius"}]`: ezeken belül senki nem sebez és nem sebződik, a mobokat is beleértve.
- **Sebzés:** a party- és raidtagok egymásnak barátságosak, a sebzés szorzója 0,6.
- **Események:**
  - `{"k":"pvp_zone","on":true|false}`: belépéskor, illetve közvetlenül a `region_change` előtt.
  - `{"k":"pvp_kill","id","gold","kills"}`, utána egy `gold` esemény.
- **Az EntState** a játékosoknál PvP-régióban vagy arénában az első megjelenéskor `pvp: true`, arénában pedig `team` mezőt is kap.
- **Visszaélés elleni szabályok:** ugyanazért az áldozatért 600 s-on belül nem jár újra jutalom, és 5-nél nagyobb szintkülönbségnél sem jár semmi.
- **Halál:** a D-18 szerint, az utolsó városban; loot nem esik.
- **Új quest-céltípus:** `pvp_kill {"region","count"}`.

**Fejlesztői üzenetek (S-034, csak `HAELION_DEV_CHEATS=1` mellett):**
- `dev_set_level {"level","gold"?}`;
- `dev_stats {"reset"?}`: tick-költség, játékos- és instance-szám;
- `dev_warp {"id"}`: teleport egy portálhoz vagy waypointhoz.

A kapcsoló alapból ki van kapcsolva, és ilyenkor mindhárom üzenetre `UNKNOWN_TYPE` hiba jön. A kliens éles buildje ezeket nem használja.

**Régió-JSON, megjelenítés:**
- `ground`: a talajcsempe id-je. Ha hiányzik, a kliens a saját alapértelmezését használja.
- `roads`: `[{"tile","from":[x,z],"to":[x,z],"width"}]`, csak megjelenítés.
- `decor`: `[{"prop","pos","yaw","scale"}]`, csak megjelenítés, ütközés nélkül.
- **Forgatás:** a `yaw` 0 értéknél a modell eleje (Blenderben −Y) a világban +z felé néz, a `forward = (sin yaw, cos yaw)` konvenció szerint. Égtájakat a protokoll nem definiál.
- `obstacles[].visual: false`: csak ütközés, modell nincs hozzá. A városkapu modellje például `decor`-ként szerepel, a két oldala pedig `visual:false` boxként.

**Dungeon és boss (S-023, S-024):**

| Irány | t | d | Hibák |
|---|---|---|---|
| C→S | `dungeon_enter` | `{"id"}` (a portál sugarán belül) | `LEVEL_TOO_LOW`, `NOT_AT_ENTRANCE`, `IN_COMBAT`, `INVALID_INPUT` (ismeretlen id, halott karakter, már dungeonban van, vagy megtelt az instance) |
| C→S | `dungeon_leave` | `{}` | `INVALID_INPUT` (nincs dungeonban, vagy halott) |

- **Belépéskor és bejelentkezéskor** a `region_change` és a `world_enter` egy `instance` mezőt is kap (például `crypt_of_whispers#3`).
  - A `region` ilyenkor a template id-je (`crypt_of_whispers`), a kliens ez alapján tölti be a régiót.
  - Az `instance` mező csak instance-on belül szerepel.
- **Bejelentkezés:** ha a karakter élő instance-ban volt, oda tér vissza. Ha az instance már nem létezik, a portálnál jelenik meg.
- **Kilépés:** a `dungeon_leave` üzenettel vagy az instance kijárati zónájába lépve. Mindkét esetben a portál `arrive` pontjára kerül a karakter.
- **Halál** instance-on belül: a karakter a bejáratnál éled újra. A mobok nem élednek újra.
- **Életciklus:** az üres instance 300 s múlva megszűnik. A teljesített instance akkor szűnik meg, amikor a játékos kilép belőle.
- **Események:**
  - `{"k":"dungeon","id","status":"cleared"}`: az instance játékosainak.
  - `{"k":"boss","id":<entity id>,"phase":1..3,"enrage_tick"}`: pullkor és fázisváltáskor. `phase:0` azt jelenti, hogy a boss resetelt.
- **A boss EntState-je:** `kind:"mob"`, és az első megjelenéskor `boss:true`.
- **Boss-mechanika:**
  - Fázisok 100%, 60% és 30% HP-nál; a 2. fázisban addok jönnek.
  - 180 s után enrage: 3× sebzés.
  - Nem húzható ki a helyéről. Ha minden játékos meghal vagy kilép, a boss reseteli magát.
- **Egyedi boss-loot:** legendary és kötött, nem adható el.

**Crafting és mob-képességek (S-021, S-022):**

| Irány | t | d | Megkötés és hibák |
|---|---|---|---|
| C→S | `craft` | `{"recipe", "qty"?: 1..99}` | crafter NPC közelében. 1-nél nagyobb `qty` csak anyag eredménynél lehet. Vagy minden lefut, vagy semmi. Hibák: `NOT_NEAR_NPC`, `LEVEL_TOO_LOW`, `NOT_ENOUGH_GOLD`, `NOT_ENOUGH_MATERIALS`, `BAG_FULL`, `INVALID_INPUT` |

- **Siker esetén** `inv` és `gold` esemény jön, valamint egy `{"k":"craft","recipe","uids":[...]}` esemény.
- **A crafter NPC `npc_dialog` válasza** egy `recipes: [recipe_id]` mezőt is tartalmaz. A receptek definíciója a `shared/data/recipes.json`-ban van.
- **A `telegraph` esemény** az AOI-ban lévő játékosoknak megy, a mob felkészülésének (windup) elején:
  - formája: `{"k":"telegraph","src","ab","shape","pos":[x,z],"yaw","resolve_tick", ...}`;
  - `circle`: + `radius`; a `pos` a földön lévő középpont;
  - `cone`: + `length` és `angle` (fokban); a `pos` a támadó pozíciója, a `yaw` a célpont felé mutat;
  - `line`: + `length` és `width`; a `pos` a támadó pozíciója, a `yaw` a célpont felé mutat.
- **A találat** a `resolve_tick` pillanatában dől el: azt sebzi, aki akkor az alakzaton belül van. Aki addig kilép belőle, vagy épp sebezhetetlen (dodge i-frame), azt nem találja el.
- **A mob `cast` eseménye:**
  - telegrafált képességnél a `resolve_tick`-en jön (ez a találati animáció jele);
  - lövedéknél a felkészülés elején jön.
- **Mob-állapot:** a mob állapota `"cast"` is lehet. A kábítás megszakítja a felkészülést.
- **Mob-adatok:** a `mobs.json`-ban `model`, `rig`, `rank` (`normal` vagy `elite`) és `scale` mező is van.

**Questek (S-020):**

| Irány | t | d | Megkötés és hibák |
|---|---|---|---|
| S→C | `quest_log` | `{"active":[{"id","progress":[n,...]}],"completed":[id]}` | közvetlenül az `inventory` után jön |
| C→S | `quest_accept` | `{"quest"}` | a questadó NPC közelében. Hibák: `NOT_NEAR_NPC`; `QUEST_UNAVAILABLE` (ismeretlen quest, túl alacsony szint, nincs teljesítve az előfeltétel, már aktív vagy teljesített, a napit ma már teljesítette); `QUEST_LOG_FULL` (legfeljebb 20 aktív quest) |
| C→S | `quest_turn_in` | `{"quest","choice"?}` | a leadó NPC közelében (alapból a questadó). Hibák: `QUEST_NOT_ACTIVE`, `NOT_NEAR_NPC`, `QUEST_INCOMPLETE`, `INVALID_INPUT` (választható jutalomnál hiányzik vagy hibás a `choice` index), `BAG_FULL` |
| C→S | `quest_abandon` | `{"quest"}` | hiba: `QUEST_NOT_ACTIVE` |

- **Quest-esemény** (csak a saját játékosnak): `{"k":"quest","id","status","progress":[n,...]}`.
  - `status`: `active` (elfogadva, vagy haladt), `ready` (minden cél teljesült), `completed` vagy `abandoned` (ekkor a `progress` üres).
- **Az `npc_dialog` válasz** mindig tartalmazza: `quests: {"available":[...], "turn_in":[...], "active":[...]}`.
- **Céltípusok:**
  - `kill`: a mobot sebző játékosok kapják meg, ugyanúgy, mint az XP-t.
  - `talk`: az `npc_interact` teljesíti, még mielőtt a quest-listák elkészülnek.
  - `explore`: a zónába lépve teljesül.
  - `collect`: a haladás a táskában lévő darabszám.
  - `clear_dungeon`: az S-023-mal érkezik.
- **Quest-itemek** (`quest_item: true`, kötött): személyes ground lootként esnek, és `pickup`-pal lehet felvenni őket. Leadáskor eltűnnek a táskából.
- **Jutalom:** csak akkor jár, ha minden elfér a táskában. Ha nem fér el, `BAG_FULL` hiba jön, és semmi nem változik.
- **A napi questek** 00:00 UTC-kor nullázódnak.

**Régiók és teleport (S-017, S-018):**

| Irány | t | d |
|---|---|---|
| S→C | `region_change` | `{"region", "you": <új entity id>, "self": CharState}` |
| C→S | `teleport` | `{"id": waypoint_id}` |

- **Régiók:** `haelion_city` (főváros, safe) és `greenvale` (a régi `start` helyett).
  - Új karakter, illetve ismeretlen régióban lévő karakter a `haelion_city` (0, 0) pontján lép be.
  - Az entity id minden régióváltáskor megváltozik, és az összes régióban egyedi.
- **Mikor jön `region_change`:**
  - kijárati zónába lépéskor;
  - régiók közötti teleportkor;
  - halál után, ha az újraéledés a `last_city` régióban történik.

  Utána friss snapshotok jönnek. A kliens törli az összes régi entitást, betölti az új régió JSON-ját, és a predikciót a `self.pos` értékre állítja. Az `inventory` üzenet nem jön újra.
- **Safe régióban** a szerver szó nélkül eldobja a támadást és az `ab1`..`ab5` akciót. Mozogni és dodge-olni lehet.
- **Waypoint:**
  - Az első felfedezéskor a játékos egy `{"k":"waypoint","id"}` eseményt kap.
  - A CharState új mezője a `waypoints: [id]`.
- **Teleport:** a hibákat ebben a sorrendben ellenőrzi a szerver:
  1. `INVALID_INPUT`: ismeretlen id, vagy halott a karakter.
  2. `NOT_AT_WAYPOINT`: a karakter nincs városban, és egy felfedezett waypoint sugarán belül sem.
  3. `NOT_DISCOVERED`: a cél waypoint nincs felfedezve.
  4. `IN_COMBAT`: a karakter az elmúlt 5 s-ben sebzést kapott vagy okozott.

  Régión belüli teleportnál csak a pozíció változik a következő snapshotban. Régiók között `region_change` jön.
- **Új régió-JSON mezők:**
  - `city: bool`;
  - `safe: bool` (mob spawn nem lehet benne);
  - `exits: [{"id","pos","radius","to_region","to_exit","arrive":[x,z]}]`;
  - `waypoints: [{"id","pos","radius"}]`, az id-k globálisan egyediek.

**Kapcsolati korlátok (S-036):**
- **Kézfogás:** a `hello` üzenetnek a kapcsolódás után 10 s-on belül meg kell érkeznie, különben a szerver 1008-as kóddal bontja a kapcsolatot.
- **Rate limit:** minden üzenettípusnak van korlátja (`balance.json` → `net.rate_limits`, `[darab, ablak_s]`, és egy közös `default`).
  - A korlát túllépésére `RATE_LIMITED` hiba jön.
  - 10 s alatt 50 elutasítás után a szerver 1008-as kóddal bont.
  - Az `input` üzenetnek külön árvízvédelme van.
- **Kapcsolatlimit:** IP-nként legfeljebb 8, összesen legfeljebb 200 kapcsolat. Túllépéskor 1013-as kóddal bont.
  - Állítható: `HAELION_MAX_CONN_PER_IP`.
  - A loopback alapból kivétel; a `HAELION_IP_LIMIT_LOOPBACK=1` beállítással ő is beleszámít.
- **Üzenetméret:** a túl nagy üzenetre 1009-es kóddal bont.
- **`INTERNAL_ERROR`:** általános hibakód. Kezeletlen szerverhiba esetén jön, és a kapcsolat ilyenkor megmarad.

## Verziózás
A `proto` szám törő változásnál nő. A változásokat ebben a fájlban, a változásnapló alatt kell rögzíteni.

### Változásnapló
- v0 (2026-12-02): első vázlat.
- v0 (2026-12-02): `char_create_ok`, a megkötések és a hibakódok rögzítése (nem törő változás).
- v0 (2026-12-02): CharState, input-ütemezés, snapshot-szabályok, régió-formátum (S-005).
- v0 (2026-12-02): harc, a `heal` esemény, dodge cd, yaw-konvenció (S-006).
- v0 (2026-12-02): progression: `alloc_points`, `respec`, az `xp`, `stats` és `level` esemény, CharState-bővítés (S-010, S-011).
- v0 (2026-12-02): itemek, inventory, felszerelés, az EntState `eq` mezője (S-012, S-013).
- v0 (2026-12-02): loot, eladás, salvage, enhance, setek, az Item `qty` mezője (S-014–S-016).
- v0 (2026-12-02): több régió, `region_change`, `teleport`, waypointok; a `start` régió átnevezése `greenvale`-re (S-017, S-018).
- v0 (2026-12-02): NPC-k: `npc_interact`, `npc_dialog`, `buy`, `kind:"npc"` entity, `NOT_NEAR_NPC` a `NOT_IN_CITY` helyett (S-019).
- v0 (2026-12-02): questek: `quest_log`, `quest_accept`, `quest_turn_in`, `quest_abandon`, `quest` esemény, az `npc_dialog` bővítése `quests` mezővel (S-020).
- v0 (2026-12-02): `craft`, `npc_dialog.recipes`, `telegraph` esemény, mob `cast` állapot (S-021, S-022).
- v0 (2026-12-02): `dungeon_enter`, `dungeon_leave`, az `instance` mező, a `dungeon` és a `boss` esemény, az EntState `boss` mezője (S-023, S-024).
- v0 (2026-12-02): chat, party, barátlista (S-026–S-028).
- v0 (2026-12-02): trade és party-instance-ok; a `dungeon` eseménynek új `expelled` státusza van (S-029, S-030).
- v0 (2026-12-02): raid (`raid_convert`, a `mark` és a `lockout` esemény, `lockouts`); a régió-JSON új mezői: `ground`, `roads`, `decor`, `visual` (S-031, B kérése).
- v0 (2026-12-02): PvP aréna és nyílt PvP zóna; a régió-JSON új mezői: `pvp`, `safe_zones`, `arena` (S-032, S-033).
- v0 (2026-12-02): kapcsolati korlátok, rate limit minden üzenetre, általános `INTERNAL_ERROR` (S-036).
