# Firmware-RE Vertiefung — D890UV FW 1.04 (Ghidra)

Stand: 2026-12-12. Basis-Dokument: `docs/firmware-internals.md` (String-Katalog,
Entropie, Import-Rezept). Dieses Dokument sammelt die Ergebnisse der
**Ghidra-Vertiefung**: Funktions-Level-Reverse-Engineering des MCU-Images.

## Toolchain & Pipeline

- Ghidra 12.2 headless (`analyzeHeadless.bat`, JAVA_HOME = jdk-25),
  Projekt `D890UVFW` unter `C:\Users\fabia\ghidra-projects\`.
- Import: `ARM:LE:32:Cortex`, `BinaryLoader`, `baseAddr 0x08000000`
  (Fallstrick siehe firmware-internals.md — **nie** nachträglich rebasen).
- Scripts (außerhalb des Repos, `C:\Users\fabia\ghidra-inputs\`):
  - `scan_refs.py` / `scan_tables.py` — Python-Byte-Scans: direkte LE32-
    Zeiger, movw/movt-Kodierungen, Tabellen-Reverse-Map
  - `FwHarvest2.java` — **Konstanten-Orakel**: rekonstruiert alle
    movw/movt-Paare + LDR-Literal-Pools über 432k Instruktionen →
    1.212 referenzierte Image-Adressen mit Code-Sites
  - `FwEngines.java` — Rangliste der zentralsten Funktionen + Decompile
  - `FwDisarm.java` — gezielte Disassemblierung unentdeckter Einstiege
  - `FwLoaders.java` / `FwBootAll.java` — Decompile-Sets (Loader,
    komplette Bootloader-Region)
  - `FwProbe.java` / `FwBlocks.java` / `FwFunctions.java` — Sonden/Exporte
  - `build_report.py` — kombiniert Orakel + Funktionsliste + Image →
    `report.txt` (referenzierter String/Ziel → Funktionen)
- Arbeitsdaten im Repo: `analysis/ghidra/` (`oracle.txt`, `report.txt`,
  `tablemap.txt`, `engine_rank.txt`, `functions.txt`).
  Decompile-Dumps außerhalb: `C:\Users\fabia\ghidra-out\fw\` (`boot_*.txt`
  ×161, `engine_*.txt` ×12, `loader_*.txt` ×23, `disarm_*.txt` ×20).

## Gesicherte Erkenntnisse

### 1. Bootloader-Region vollständig decompiliert

Alle **161 Funktionen** unter `0x0800c000` (51 KiB) decompiliert, **0
Fehler** (`boot_index.txt` + `boot_*.txt`). Die Region ist autark:
Vektortabelle, frühe Init (`FUN_08003e60` baut eine Callback-Vtable aus
Flash-Konstanten `DAT_08003efc/…f00/…f04`), Update-/Flash-Logik. Der
Reset-Handler `0x0800c24d` selbst liegt knapp **oberhalb** der Grenze im
App-Bereich — die Vektortabelle springt direkt in die App; die Boot-Region
wird vom Updater nie beschrieben (CDI: Update-Start `0x0800c000`).

### 2. Zentraler UI-Dispatcher gefunden

`FUN_0800a960` (10,75 KB — größte Boot-nahe Funktion, Decompile:
`boot_0800a960.txt`) ist die **Haupt-Tasten/Event-Zustandsmaschine**:

- `DAT_20002a88` = aktuelles Tasten-/Event-Token (Werte 0–0x1c+, Ziffern
  1–10 = Zifferntasten, 0x0d ≈ Confirm, 0x0b ≈ Menu)
- `DAT_20004b98` = aktueller Screen/Modus (0–0x24; 0 = normaler
  Kanalbetrieb, 0xe/0x10/0x21 = Untermenüs)
- `DAT_2000420d` = letzte Taste als **ASCII** (`'X'` als Sondertaste)
- `DAT_20007cd0` = weiterer Tasten-Kontext (ASCII-Control-Codes)
- `DAT_20003096` = Dispatcher-Ergebnisstatus
- Digit-Eingabe im Kanalbetrieb → `FUN_0805a3b0`; Menübewegung →
  `FUN_0805c480`; `FUN_080594e4` im `'X'`-Kontext; Confirm-Kaskaden über
  `FUN_0802a654`/`FUN_0802915c`/`FUN_0805b6f4`.

Damit sind Testmodus-/Spezialscreen-Eintritte **prinzipiell** als Kombination
von Screen-Mode + Tastensequenz auffindbar — interaktive Folgarbeit.

### 3. Peripherie-Registrierung vermessen

`FUN_0804ae18` registriert **Timer-Input-Capture-Kanäle**: STM32-
Peripheral-Basen TIM1 `0x40012c00`, TIM8 `0x40013400`, TIM2/3/4/5
`0x40000000/400/800/c00`, TIM15/16/17 `0x40014000/4400/4800` — inklusive
Secure-Alias-Spiegel `0x5xxxxxxx` (STM32U5-Doppelmapping). Pro Kanal drei
Callbacks `0x08120aa5/0x08120b19/0x08120b8d` (+0x60/+0x64/+0x68 im
Timer-Struct) — Kandidaten für Drehgeber-Quadratur/Tasten-Timing.
`FUN_08114c28` ≈ HAL-Channel-Start.

### 4. Die versteckte Welt: 32 indirekte Einstiege

Das Orakel enthält 32 Thumb-Funktionszeiger auf Code, den die Auto-Analyse
**nie disassembliert** hatte (kein Funktions-Entry). `FwDisarm` hat 20 davon
disassembliert + decompiliert (`disarm_*.txt`): Task-Tick-Loops mit
Zählern/Zustandsautomaten — typische uC/OS-II-Periodik (z. B.
`FUN_08127764` = PTT/RF-Tick mit Timeout `0xfa`, `FUN_080c1418` =
Retry-/Timeout-Automat). Registrierungs-Sites dokumentiert
(`loader_*.txt`).

### 5. Zugriffsmodell für Strings/Daten — drei Welten

| Population | Bereich | Zugriff |
|---|---|---|
| UI-Menü-Strings | `0x8171c00`–`0x8184000` | Deskriptor-Tabellen (stride 8, multilingual via Sprach-Index `DAT_200148e5`), 6.714 Zeiger |
| AT-Commands/TLEs/Asserts | `0x8134000`–`0x813e000` | **indirekt** über Zeigertabellen in `0x814xxxx` (1.595 Table-Pointer); Parser lädt Tabellenbasen (306 Orakel-Keys in `0x8140000`–`0x8150000`) |
| Speex-Codebooks | `0x8150000`–`0x8164000` | direkt geladen (426 Orakel-Keys) — **Encoder/Decoder aktiv im MCU** |

### 6. Das Totzonen-Rätsel (offen, Hypothesen dokumentiert)

`0x816c000`–`0x8171c00` (~24 KiB): Boot-/Test-/Recording-/Report-Strings
(`TEST MODE`, `TEST GPS`, `TEST BHT`, `INPUT PASSWORD:`, `Recording…`,
`NMEA/WX/Status/Telemetry Report`, `for Sct!!!` …) werden **weder per Zeiger
(2-/4-aligned, alle Kodierungen) noch per movw/movt-Immediate noch per
u16-Offset-Tabelle** referenziert.

Hypothesen (unverifiziert):

1. **Tote Legacy-/Varianten-Daten** im Build (Strings anderer Firmware-
   Varianten — `DIGI D-M2`, `RepMode`, `Check&Change` wirken fremd).
2. Rein **arithmetisch verrechnete Anker** (`add/sub`-Immediates auf einen
   geladenen Basiszeiger — unsichtbar für alle Scans).
3. Der Bereich ist ein **Ablage-Abbild für externen Speicher**, das bei der
   Produktion dorthin kopiert wird und nie MCU-adressiert ist.

Empirischer Auflöser (später, mit Gerät): TEST-MODE-Screen am Gerät öffnen;
wenn die Strings dort erscheinen, ist (2) wahr → interaktive Verfolgung der
Display-Funktion nötig.

## RAM-Karte (emergent, verifiziert referenziert)

| Adresse | Bedeutung |
|---|---|
| `0x20002a88` | Tasten-/Event-Token |
| `0x20004b98` | aktueller Screen/Modus |
| `0x20004248/4c/40` | Menü-Ebene / Submenü / Cursor |
| `0x200148e5` | Sprach-Index (multilinguale Tabellen) |
| `0x2000420d` | letzte Taste (ASCII) |
| `0x20007cd0` | Tasten-Kontext (ASCII-Control) |
| `0x20003096` | Dispatcher-Status |
| `0x20001350` | RAM-Indirektionstabelle für String-Deskriptoren (indiziert über `DAT_20008177`) |
| `0x20008780` | Zeiger auf Kanal-/Kontext-Struct (Felder +0x35/0x36/0x37, +8, +0x1a) |
| `0x2001ae5c` | Timer/Timeout (10) |
| `0x20025ed8` | Initial-SP (SRAM-Spitze) |

Peripherie: TIM1/2/3/4/5/8/15/16/17 (+Secure-Aliase `0x5xxxxxxx`).

## Referenzierte UI-Features (zusätzlich zu firmware-internals.md)

UTC-Zeitzonen-Tabelle (`UTC-03:00`…`UTC+07:00`), `Encrypt 1`–`Encrypt 32`,
Band-Labels `136-174` / `430-440 144-146` / `144-146` (Frequenzbereich-
Anzeige), APRS-Statusfelder `SQTHV1A:` / `AHU:`, türkische Menüs
(`Kanal Ayarlar`, `Telsiz Veri Ver.:`), `NOAA Moni…`.

## Engine-Rangliste (zentrale Funktionen)

`analysis/ghidra/engine_rank.txt`; Top: `FUN_0809367c` (170 Konstanten —
Hauptmenü-Engine), `FUN_0809ada4` (138), `FUN_0808f550` (107),
`FUN_080a1878` (94), `FUN_080a72fc` (52). Decompiles: `ghidra-out/fw/engine_*.txt`.

## Offene Folgarbeit (priorisiert)

1. **Testmodus-Entry**: Display-Funktionen der Test-Screens über
   Screen-Mode-Verfolgung im Dispatcher; Tastensequenz rekonstruieren
   (interaktives Ghidra empfohlen — Projekt steht).
2. **AT-Parser**: Zeigertabellen in `0x814xxxx` dekodieren (Stride/Einträge)
   → Kommando→Handler-Map; Sites der 306 Keys aus `report.txt`.
3. **Recording-Pfad**: Speex-Encoder-Callchain (Codebook-Keys → rufende
   Funktionen) + NAND-Region-Verdacht (empirisch mit Gerät).
4. **Satelliten-Propagator**: TLE-Zeilen haben fixe 69-Zeichen-Stride —
   Verzehr via `base + idx*stride` plausibel (erklärt Zeigerlosigkeit);
   Propagator-Funktion über Doubles-Cluster `0x8136958` (π/2, π, 2π) +
   `180/π/360`-Cluster anfassen.
5. **Totzone empirisch auflösen** (s. oben).
