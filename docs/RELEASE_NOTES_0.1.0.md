# Haelion 0.1.0 – kiadási jegyzet

Állapot: kiadás előtti (0.1.0rc1). A végleges 0.1.0 az MVP-átvétel ([MVP_ACCEPTANCE.md](MVP_ACCEPTANCE.md)) ablakos végigjátszása után készül.

## Tartalom

- **Világ:** a főváros (Haelion, safe zone), a Greenvale (1–20. szint, 45 mob, 3 waypoint), az Ember Wastes (nyílt PvP), a Crypt of Whispers (solo dungeon, Whisper Lich), a Sunken Bastion (3 fős dungeon, Drowned Warlord), az Ashen Sanctum (5–10 fős raid, Ashen Colossus) és az aréna.
- **Osztályok:** Warrior (tank), Ranger (DPS), Cleric (healer), osztályonként 2 képességgel és specializációs alappal.
- **Progresszió:** az 1–20. szint ~10 óra játékidő (szimulált); a maximális szint 60, a 20 feletti tartalom későbbi.
- **Itemek:** 7 slot, Common, Rare, Epic és Legendary ritkaság, tier 1–2, 3 set, 9 egyedi boss-item, enhancement +10-ig törés nélkül, crafting 10 recepttel.
- **Közösség:** chat (say, party, global, whisper), party (3 fő), raid (10 fő), barátlista, trade.
- **PvP:** aréna 1v1 és 3v3, normalizált statokkal és Elo-ratinggel; nyílt PvP zóna saját felszereléssel.

## Futtatás

- **Szerver:** `docker compose up -d --build`, a `haelion-server:0.1.0` képpel (a kiadásig `0.1.0rc1`). Részletek: [README](../README.md).
- **Kliens:** `dist/haelion-client-0.1.0-win64.zip` (a GitHub release `v0.1.0` assetjeként is). Indítás: `start_haelion.bat [ws://host:port]`.
- **A zip tartalma** (~148 MiB): `Haelion.exe` (a pck be van ágyazva) és `start_haelion.bat`. Az exe nincs aláírva, ezért a Windows SmartScreen figyelmeztetést mutathat.
- **Build:** `$env:GODOT="<Godot_v4.7.2-stable_win64_console.exe>"; powershell client\release\build_release.ps1`. Ehhez telepített Godot 4.7.2 export template-ek kellenek. A verzió egy helyen van megadva: `client/project.godot` → `application/config/version`; a login képernyőn látszik.
- **Rendszerigény:** Windows 10/11 x86_64, Vulkan-képes GPU (Forward+); a szerverhez Docker vagy Python 3.12.

## Mért értékek

- **Szerver:** 50 játékos egy helyen harcolva átlag 11 ms/tick a 50 ms-os keretből; vegyes terhelésnél ~6 ms/tick, ~4 KB/s kliensenként. Részletek: [perf/m5.md](perf/m5.md).
- **Tesztek:**
  - szerver: 730+ automatikus teszt, köztük kill-utáni adatintegritás és fuzz teszt minden üzenetre;
  - kliens: unit tesztek és élő smoke tesztek.

## Ismert korlátok

- Aukciósház, hátasok, PostgreSQL és a 20. szint feletti régiók nincsenek benne.
- Az assetek kódból generáltak (stilizált, kategóriánként 5,5–7/10 a belső skálán); a zene és a hangok procedurálisak.
- A billentyűk nem állíthatók át (a beállításokban csak lista).
- Admin parancsok csak a szerver gépéről, tokennel érhetők el; a némítás újraindításkor elvész, a tiltás megmarad.
- A csoportos és a raid-boss egyensúlya szimulált; valódi csapatos játékteszt még nem volt.
- A Greenvale-ben néhány útcsonk hirtelen végződik (kozmetikai).
