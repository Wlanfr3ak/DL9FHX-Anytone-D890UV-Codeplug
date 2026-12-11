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
von Screen-Mode + Tastensequenz auffindbar — aufgelöst in Abschnitt
„RE-3: Boot-Modus-Eintritt & Tastenmatrix".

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
| `0x20007cc0` | Key-Queue-Byte (Scanner → Dispatcher) |
| `0x2001ae8f` | Key-Event-Flag (0 = Event pending, '\n' = idle) |
| `0x20000c64` | Hotkey-Callback-Tabelle (kurz), indiziert via `DAT_200148f0–f4` |
| `0x20000d68` | Hotkey-Callback-Tabelle (lang) |
| `0x2000f075` | Boot-Varianten-Flag (Combo 0xc+PA8 → Screen 0x13 statt 0x12) |
| `0x2001ad71` | Update-Mode-Selektor (1/2 via Combo 0xd/0xe+PA10) |
| `0x2000d896` | Gate für Chip-Check-Modus 0x22 |
| `0x20004ba0` | Screen-Event-Pending (-1/0/0x80000000) |

Peripherie: TIM1/2/3/4/5/8/15/16/17 (+Secure-Aliase `0x5xxxxxxx`);
GPIOA `0x42020000` (dediz. Keys 8/10/14), GPIOB `0x42020400` (Matrix-Spalten
1/2), GPIOC `0x42020800` (Matrix-Spalte 4), GPIOE `0x42021000`
(Matrix-Zeilen 7–14 + Pin 2 dediziert), ADC `0x42028000` (27 Refs),
SPI1 `0x40013000` / SPI2 `0x40003800`, USART1 `0x40013800` / USART2
`0x40004400` / UART4 `0x40004c00`, GPDMA-Kanalstrukturen
`0x40020150`–`0x400207d0` (14×, Stride 0x80), Peripherieblöcke
`0x46002000`/`0x46007800`/`0x46020c00` (Chip-Reg — 0x6060 = ID-Check).

## Referenzierte UI-Features (zusätzlich zu firmware-internals.md)

UTC-Zeitzonen-Tabelle (`UTC-03:00`…`UTC+07:00`), `Encrypt 1`–`Encrypt 32`,
Band-Labels `136-174` / `430-440 144-146` / `144-146` (Frequenzbereich-
Anzeige), APRS-Statusfelder `SQTHV1A:` / `AHU:`, türkische Menüs
(`Kanal Ayarlar`, `Telsiz Veri Ver.:`), `NOAA Moni…`.

## Engine-Rangliste (zentrale Funktionen)

`analysis/ghidra/engine_rank.txt`; Top: `FUN_0809367c` (170 Konstanten —
Hauptmenü-Engine), `FUN_0809ada4` (138), `FUN_0808f550` (107),
`FUN_080a1878` (94), `FUN_080a72fc` (52). Decompiles: `ghidra-out/fw/engine_*.txt`.

## RE-3: Boot-Modus-Eintritt & Tastenmatrix (2026-12-13)

Der Mechanismus, wie Power-on-Tastenkombis in Spezialmodi führen, ist jetzt
**vollständig decompiliert**. Architektur:

### Boot-Modus-Verteiler

`FUN_081326c8` ist die zentrale App-Init-Sequenz (~50 sequentielle
Init-/Task-Aufrufe). Eingebettet sind **Mode-Eintritts-Prüfungen**: Jede
prüft ihre Bedingung; trifft sie zu, enterte sie eine **modale
Screen-Schleife** (`while (DAT_20004b98 == X) { Tasten in Dispatcher
einspeisen }`) und kehrt nie zurück — die nachfolgenden Inits laufen dann
nicht. Trifft keine zu, läuft die Sequenz bis zum Normalbetrieb durch.

### Tasten-Hardware-Topologie (vermessen)

**`FUN_080f4d08`** = Boot-Zeit-Matrixscanner (entprellt, liest 2× mit 100-Tick-Pause):

| Zeilen-Treiber (Output, aktiv low) | Spalten-Eingänge |
|---|---|
| **GPIOE** `0x42021000` Pins 7–14 (`0x80`…`0x4000`) | GPIOC.4 (`0x42020800+0x10`), GPIOB.1 (`0x42020400+0x2`), GPIOB.2 (`+0x4`) |

18 Matrix-Positionen → Tokens: Ziffern **1–10**, Sonder **0xb, 0xc, 0xd,
0xe, 0xf, 0x10, 0x13, 0x14**. Im Dispatcher: `0xf/0x10` = Up/Down
(Kanalwechsel), `0x13/0x14` + `0x15/0x16/0x17` dispatchen über die
**Hotkey-Callback-Tabelle `0x20000c64`** (kurz) / `0x20000d68` (lang) —
das sind die programmierbaren PF-Tasten.

**Dedizierte Pins** (aktiv low, nicht Matrix): GPIOA.8 (`0x100`),
GPIOA.10 (`0x400`), GPIOA.14 (`0x4000`), GPIOE.2 (`0x4`) — Kandidaten für
PTT / PF-Tasten / Orange-Key (physische Zuordnung empirisch zu
verifizieren; GPIOA.10 ist der wahrscheinlichste PTT-Kandidat, da alle
Community-dokumentierten PTT-Kombos darauf aufsetzen).

### Gefundene Power-on-Kombis (Firmware-verifiziert)

| Prüfung in | Bedingung | Ergebnis |
|---|---|---|
| `FUN_08013738` | keyscan == **0xb** && GPIOA.10 == 0 (2×, entprellt) | **Screen-0x19-Modalschleife** (`FUN_08026128`) — Testmodus-Verdacht (s. u.) |
| `FUN_08013794` | keyscan == **0xc** && GPIOA.8 == 0 (2×) | Flag `DAT_2000f075` = 1 → Init wählt Screen **0x13** statt 0x12 (Boot-Variante) |
| `FUN_08013cc4` | keyscan == **0xd** && GPIOA.10 == 0 | `DAT_2001ad71` = **1** + Screen **0x2f** + Warte-auf-Loslassen — Update-Mode 1 |
| `FUN_08013cc4` | keyscan == **0xe** && GPIOA.10 == 0 | `DAT_2001ad71` = **2** + Screen **0x2f** — Update-Mode 2 |
| `FUN_08015dd8` | GPIOA.10 && GPIOE.2 && GPIOA.14 alle 0 (kein Matrix-Key) | Zweig a: `DAT_200151b1` → `FUN_0805dea8` (Screen 0x1b, Release-Warte) / Zweig b: `DAT_200149ca` → **Screen-0x23-Modalschleife** — 3-Tasten-Kombo (Reset-Verdacht) |
| `FUN_080137f4` | Register-Read via `0x46007800` == **`0x6060`** | **Screen-0x22-Modalschleife** — Chip-Present/Eigenmodus (kein Tastenpfad) |
| `FUN_0801392c` | RAM-Flags `DAT_200148e7` && `DAT_20013262` | **Screen-0x21-Modalschleife** (vorzeitiges Flag, Quelle offen) |

### Modal-Loop-Muster (alle gleich)

```
_DAT_20003088 = 0 / _DAT_2000c248 = 0xffff / _DAT_20004ba0 = -1
FUN_0807a648(<screen>)                    // Screen-Mode setzen
while (DAT_20004b98 == <screen>) {
    FUN_080be174()                        // auf Tasten-Event warten
    DAT_20002a88 = DAT_20007cc0           // Key-Token aus Queue
    FUN_0800a960()                        // zentraler Dispatcher
}
```

Schlüsselfunktionen: `FUN_0803a9c4` = Key-Token-Produzent (Queue
`FUN_080b351c` → `DAT_20007cc0`), `FUN_080be174` = Key-Event-Warte,
`FUN_0807a648` = Screen-Mode-Setter, `FUN_08115ab8` = **Haupt-Key-Task**
(Endlosschleife: Token holen → Dispatcher; 0x18/0x19/0x1e/0x1f abgefangen),
`FUN_0805dea8` = „Alle Tasten loslassen"-Warte (Screen 0x1b),
`FUN_0805de40` = Parameter-Flash-Write (Mode-0x19-Confirm!).

### Verifikation gegen Community-Wissen

Extern dokumentierte D890UV/Familie-Kombis (edvoncken.net — **am D890UV
durchgeführt**, pc5e.nl-Cheatsheet 868/878):

- **PTT+1 → TEST MODE** (Band-Plan „00000" einstellen): passt auf
  `FUN_08013738`, wenn Token `0xb` der Taste „1" entspricht — plausibel,
  da `0xb` im Dispatcher auf Hauptscreens als Ziffern-/Eingabetaste
  behandelt wird; Screen 0x19's Confirm-Pfad (`FUN_0805de40`) schreibt in
  den Parameter-Flash-Block `0x0814a1c4` ≙ „Mode speichern".
- **PTT+PF1+PF2 → Factory-Reset**: passt auf `FUN_08015dd8` (3 dedizierte
  Pins low ohne Matrix-Key).
- **Orange+X / PTT+PF2 → Update-/Icon-Modi**: passen auf `FUN_08013cc4`
  (`DAT_2001ad71` 1 vs 2 — zwei Update-Varianten).
- **Seriell `FACTORY`** (auf D878 falsch geschrieben `FALTORY`): Im D890UV-
  Image liegt der Kommando-Blob `UU+ACTIVE\x00FACTORY\x00PROGRAM\x00UPDATE`
  bei `0x08144f06` — Parser iteriert NUL-separierte Tokens vom
  Blob-Anker `0x08144ea1` (keine Einzelzeiger — deshalb unsichtbar für
  Zeiger-Scans).

Offen daran: physische Zuordnung GPIOA.8/10/14 + GPIOE.2 → PTT/PF/Orange
(endgültig nur am Gerät); Writer von `DAT_200148e7` (0x21-Gate).

## RE-4: Kommando-/Tabellen-Architektur `0x814xxxx` (2026-12-13)

### Regionsatlas `0x08140000`–`0x08150000`

| Bereich | Inhalt |
|---|---|
| `0x1403d8`–`0x1416b0` | **Mega-Deskriptor: 1.206 LE32-Einträge** → UTF-16-Optionstexte in `0x817axxx` + Binärdaten in `0x814dxxx`. Nutzt **Suffix-Sharing**: Einträge zeigen mitten in Strings (`"ff"` liegt in `"Off"`, `"t Roaming"` in `"...t Roaming"`) — platzsparende String-Teilung |
| `0x141800`–`0x145000` | Binärzone (u. a. `Contact1`-Templates, `$CFGSYS`-NMEA-Fragment) |
| `0x144c00`–`0x144f40` | **Seriell/USB-Kommando-Blob**: GPRMC-Testframe (Xiamen-Koordinaten), `UU+ACTIVE`, `FACTORY`, `PROGRAM`, `UPDATE`, `CHECK 4G BLOCK FOR VALID` — Anker `0x08144ea1` über Record-Feld [5] der 56-B-Records |
| `0x145000`–`0x146000` | UI-Deskriptor-Arrays (`Zone 1`-Strings) |
| `0x146400`–`0x149800` | Binärzone |
| `0x149800`–`0x14cc00` | Große Deskriptor-Arrays (Menü-System, ~200+ Einträge je Block) |
| `0x14cc00`–`0x14d800` | Binärzone |
| `0x14d800`–`0x14f000` | Weitere Deskriptor-Arrays |
| `0x14f600`–`0x14f798` | **7 Records à 56 B** (14×u32): `{tpl_str, bin_tbl, font_a, font_b, descr_tbl, anchor, ?, title_str, scale_fp, param, -1/0, f1, flags, f2}` — Suffix-Sharing-Titel wie `"Edit State"`/`"Input St"`/`"Send St"` → **Input-Screen-Deskriptoren** (Felder [8]/[9] = Fixed-Point-Skalen 0x2000/0x1333/0x666 ≈ 0.25/0.15/0.05) |

### BT-/AT-Kommando-Vokabular (komplett extrahiert)

Blob `0x0813dd98`–`0x0813de9e` — Header-Records `80 08 <u16>` ×6 (Offsets
0x0288/0x0290/0x0298/0x0500/0x0508/0x0510), dann 30 NUL-Token:

**Queries:** `AGHF?` `CONN?` `LENAME?` `PIN?` `VER?`
**Kommandos:** `AUDIO=0/1` `DISC=000000000000` `MICEN=0/1` `SPKEN=0/1`
`LENAME=` `CONN=` `HFDISCOVER=1` `LESCAN=2` `MICGAIN=` `NSSUPPRESS=`
`NSAGGRESS=` `PTTLPMT=` `SCAN=1` `ADATA=01,` `AGHF=0/1` `DNAME=` `PIN=`
`SPKGAIN=` `ATEST=1` `LEDISC=000000000000`
**Reply-Präfixe:** `+DATA:` `+ADATA:` · Konstante `0507091113` (PIN/Passkey?)

Neue Klarstellung zu früheren Annahmen: das ist die **BT-Modul-DSP- und
HFP-Ansteuerung** (Noise-Suppression `NSSUPPRESS`/`NSAGGRESS`, Mic/Speaker
`MICGAIN`/`SPKGAIN`/`MICEN`/`SPKEN`, LE-Scan `LESCAN`/`LEDISC`, HF-Profil
`AGHF`/`HFDISCOVER`, `PTTLPMT` = PTT-Limit/Loop-Test?). `ATEST`/`SCAN` sind
Test-Einstiege.

### Zugriffsmodell — warum der Parser so schwer zu fassen ist

Die Kommando-Strings werden **in keiner Kodierung referenziert** (kein
LE32-Zeiger, kein movw/movt-Immediate, keine u16/u32-Delta-Tabelle):
entweder Iteration vom Blob-Anker oder initiales Kopieren nach RAM.
Dasselbe Muster wie Totzone + Serial-Blob → **AnyTone referenziert
Ressourcen-Blobs systematisch per Anker + Laufindex**, nicht per
Einzeltabelle. Für die Handler-Map ist der nächste Schritt: UART-RX-Task
finden (USART2 `0x40004400` ×12 / UART4 `0x40004c00` ×13 / USART1
`0x40013800` ×8 — BT wahrscheinlich UART4) oder empirisch am Gerät ein
AT-Kommando senden und Antwort beobachten.

## RE-5: Recording-Pfad — Peripherie-Topologie & Codec-Fazit (2026-12-13)

### Peripherie-Karte (movw/movt-Zensus, imm16-Layout korrigiert)

| Basis | Peripherie | Beleg |
|---|---|---|
| `0x42020000`+0x400-Stride | **GPIO A/B/C/D** (+`0x42021000` GPIOE Keypad, RE-3) | ×248 Sites, 78 Fn |
| `0x46020000` | **OCTOSPI1** — externer Flash/NAND-Controller | ×494 Sites, 50 Fn |
| `0x46007000` | **USB-OTG** (Chip-Reg `0x46007800==0x6060` → Screen-0x22-Gate) | ×51 |
| `0x40004400/4800/4c00` | **USART2/USART3/UART4** — GPS + BT + ggf. DSP | ×27 |
| `0x40013800` | **USART1** | ×8 |
| `0x40012c00–0x40014800` | TIM1/8/15/16/17 (RE-3: Input-Capture-Handler) | ×37 |
| `0x40001000/1400` | TIM6/TIM7 (Basis-Ticker) | ×15 |
| `0x40013000` | **SPI1** — ext. Gerät (`FUN_080cab48` CS/Reset-GPIO-Sequenz: GPIOC.6, GPIOB.12, GPIOD.8/9/10) | ×31 |
| `0x40003800` | **SPI2** — SCT3288-DSP (`FUN_0804a1d4` ← `FUN_080fe120`/`FUN_080fe0b8`) | ×5 |

### Storage-Callchain (callgraph.pkl — 24.092 BL-Kanten)

```
FUN_080ca99c (Flash-Service: read FUN_08113ce4 / write FUN_081141f8)
  → FUN_08047f40 (OCTOSPI-Transfer, Timing/Divider-Mathe in FUN_08045600)
  → FUN_08045f0c (Geometrie: param 0x40000/0x2000 → Größen 0x8000/0x7d00/0x5b8d8/0xfa)
Boot (FUN_081326c8) liest via FUN_081141f8; Key-Task via FUN_080ca6cc.
```

### Codec-Befund — **Speex-NB ist im MCU** (Assert-Beweis)

- `../SPEEX/nb_celp.c` @ `0x816eeab`, `SUBMODE(ltp_quant)` @ `0x813507e`,
  `innovation_quant` @ `0x81350a6`, `narrowband` @ `0x816ee9d` —
  libspeex **nb_celp kompiliert** (nur NB, kein `sb_celp`/`wideband` →
  8-kHz-CELP für die „500 Hour Record"-Aufzeichnungen).
- ⚠️ Fallstrick: `'Speex'`/`'speex'`/`'OggS'` finden nichts — der Pfad ist
  `SPEEX` **uppercase**. Case-sensitive Suche zuerst falsch-negativ.
- Region `0x815xxxx` ("Codebook"-Verdacht v0.38) ist **überwiegend
  multilinguale UI-Tabellen** (stride 8: `{u32 ptr, u8 x, u8 y}`, Index
  `DAT_200148e5`) — Float-Scan: 0 plausible Floats in 64 KiB; Speex-NB-
  Fixed-Point-Codebooks (int16) sind darunter nicht auszumachen.
- Die eigentlichen Encoder-Aufrufstellen bleiben **anchor-opak**: Assert-
  Strings werden (wie alle Ressourcen, s. RE-4/RE-1) über Basis+Index
  adressiert — kein LE32-Zeiger, kein movw/movt, kein LDR-Pool-Eintrag.
- Audio-Datenweg (Modell): **SCT3288 → SPI2** (`FUN_0804a1d4` ←
  `FUN_080fe120`/`FUN_080fe0b8`) → Speex-Enc im MCU → **OCTOSPI-Flash**.
  `Record_En`/`RecordDelay`/`WtRecordNote` existieren im OptionalSetting-
  Layout (CPS-Felder).

### Hotkey-Dispatch vollständig dekodiert

- Kurz/Lang-Tabellen `0x20000c64`/`0x20000d68`: **65 Einträge** je Tabelle
  (0x104-Byte-Abstand), RAM-gefüllt — Flash-Array existiert **nicht**
  (0 Code-Ptr-Runs im Image) → initiales Programm-Füllen
- `DAT_20002a88` ∈ {0x15,0x16,0x17} = PF1/PF2/PF3; `DAT_200148f0–f4` =
  Kurz-Aktionscodes, `DAT_20014921–25` = Lang-Aktionscodes;
  `DAT_200148f3==0xc` = Sonderzweig; `FUN_081112c4` validiert Codes
- Aktion `0x06`/`0x09` geprüft via `FUN_080ba6f0`/`FUN_080c680c`
  (Nebenbedingung `DAT_20013203`, Lang über `DAT_200149xx`)

### Scan-Fix (Nebenbefund)

Thumb-**imm16**-Layout in Inline-Scans war falsch (`i<<15|imm4<<12` statt
korrekt `imm4<<12|i<<11|imm3<<8|imm8`) → korrigiert; `scan_refs.py` nutzte
bereits das richtige Layout. Dadurch wurden Peripherie- + RAM-Konstanten
erst sichtbar (`0x400xxxxx`, `0x20000c64`).

## RE-6: Satelliten-Propagator — komplett gelöst (2026-12-13)

### Callchain (callgraph-verifiziert)

```
FUN_0808f550 (Satelliten-Screen-Engine)
  → FUN_08055b7c  (Lazy-Once: DAT_2001e58c&1 → einmalig)
    → FUN_08131344 (Treiber: 12 Slots × 0x78-B-Records)
      → FUN_080d360c (TLE-Loader)
          FUN_08017dec(0x4a80000) || FUN_08017dec(0x4ac0000)  (Region-Check, Fallback)
          FUN_0802bc58(region + slot*0x200, out, 0x78)        (Flash-Read)
      → FUN_08138890(rec+0x00, rec+0x08, rec+0x21, out=slot*0x1d0+0x2001f954)  (Solver)
        → FUN_08138040  (TLE→Bahnelemente)
        → FUN_08136970  (Zeit/GMST; Caller: u. a. FUN_0807a120, FUN_0812fc4c, FUN_0812fef8)
      → FUN_0800385a(out+0x90, 0x140)  (Pass/AOS-LOS-Puffer je Satellit)
QTH: FUN_0803e150 liest _DAT_200097d8 (Lat,'N'-Flag) + _DAT_200098d0 (Lon,'E')
  → FUN_08138580 (ECEF-Position des Standorts)
```

### Verifizierende Konstanten (vldr.64-Scan)

| Funktion | Konstanten | Deutung |
|---|---|---|
| `FUN_08138040` | **398600.0** (μ km³/s²), **6.300388** (ω⊕ rad/Tag), 86400, deg→rad, **0.001623945 ≈ 1.5·J2** | Bahnelemente |
| `FUN_08138580` | **7.292115854779528e-05** (ω⊕ rad/s), 40408302.6, 1000 | ECEF/Erdrotation |
| `FUN_08136970` | 60/24/±7/±3, 2π, −π, **299792** (c km/s), 180/π | Zeit/Siderisch |
| `FUN_08138890` | 1e-06, 1e-07 | Newton-Toleranzen (Kepler-Iter.) |
| `FUN_08132a48` | **7539.8223684** (typ. LEO-Bahn km), π/2 | Sat-Helper |
| libm | `FUN_0813a738` (π/2,π/4), `FUN_0813aa98` (±π/2,1.5), `FUN_0813ae70` (**log₂e**=1.442695, exp-Koeff.) | atan2/exp/log |

### Werks-TLE-Format (Flash `0x813e07a`+)

Abgeflachte TLEs — 3 NUL-Strings pro Satellit `{tle1_tail, tle2, name}`:
`24205.09467381  .00012089  00000-0  73751-3 0  9990` +
` 97.5730  79.3263 0208463 173.1784 187.2355 14.94070191361021` + `AO-91`.
Zeilen-Präfixe `1 `/`2 ` entfallen (implizit). **Zeigerlos** — Verzehr per
Anker + String-Iteration (AnyTone-Muster). NAND-Records (0x78 B, Stride
0x200, Regionen `0x4a80000`/`0x4ac0000`) = die vom Codeplug-Codec
geschriebenen Satelliten — die Werks-TLEs im Image sind nur Fallback.

### Ergebnis-RAM

| Adresse | Inhalt |
|---|---|
| `0x2001f954` | 12×0x1d0 Propagator-Ergebnis-Structs (Position/Pass) |
| `0x2001f9b4`+ | kopierter Kopf: 2×u32 + 4×u8 + 2×u16 + u32 + 2×u8 + u16 |
| `0x2001e58c` | Bit0: Propagator schon gelaufen (Lazy-Flag) |
| `0x200097d8`/`0x200098d0` | QTH-Lat/Lon (doubles) + Hemisphären-Flags |
| `0x2001f718` | `FUN_08132a48(0x12c0)`-Boot-Ergebnis |

## RE-7: Rätsel-Runde — lose Knoten aufgelöst (2026-12-13)

| Knoten | Lösung |
|---|---|
| `FUN_0804ae18` | **TIM-IC-Kanal-Aktivierung**: Kanal `param_2` ∈ {0,4,8,0xc,0x10} → Callback-Triple `0x8120aa5/0x8120b19/0x8120b8d` (IC-IRQ-Handler `FUN_08120720`-Familie) in `param_1[9..c]+0x60/0x64/0x68`, Kanal-Enable-Bits 0x200/0x400/0x800/0x1000 (CCER-Maske). |
| `FUN_08121614` | **Menü-Item-Resolver**: `DAT_2001ba4f` (Menü-Index 0–0x1b+) → liest konfigurierten Wert aus gecachtem OptionalSettings-Block `0x200151xx` → `DAT_2001ba50/51` (Wert + Anzeige); `FUN_08110160` = enum→Label-Mapper; `param 'T'` = Text-Variante. |
| `FUN_081112c4` | **Hotkey-Code-Validator**: gültige Spezial-Aktionscodes = **{0x09, 0x0c, 0x12, 0x2e}** (Menü-Navigations-Klasse) — Record & Co. sind normale Einträge der 65er-Tabelle, nicht diese. |
| `FUN_08132a48(0x12c0)` | **Boot-Orbit-Init**: `_DAT_2001ef00=3`, `0x2001ef08 = 7539.82km * f(0x12c0=4800s=80min)` + 4 Slot-Arrays (`0x2001ef10`+, π/2) — Pass-Fenster-Kalibrierung beim Boot (`FUN_08135434` ← `FUN_081326c8`). |
| `FUN_0808f550` | **Zone-/Satelliten-Screen-Engine** (Mode-Nibble 4): `DAT_2000c312`/`DAT_20003151` = Listen-Indizes, `DAT_20003120`/`DAT_200030b3` = Prev-Snapshots für Scroll-Diffing; treibt den Lazy-Propagator (`FUN_08055b7c`). |
| `FUN_08045f0c` | **Flash-Geometrie-Decoder**: (Region, Klasse) → liest OCTOSPI-DCR-Bitfelder `0x46020ce0/0xce4` → Größen 0xbb80 (48 KB), **0xf42400 (16 MiB)**, **0x2dc6c00 (48 MiB)** + dynamische Helfer — die Firmware liest die NAND-Die-Geometrie aus der OCTOSPI-Konfig. |
| `FUN_0805de40` | Test-Mode-Confirm: `FUN_0811ffa0` ×5 auf `0x814a1c4/0x814a1cc` — **Funktionszeiger-Vtable** (`0x0818b866`, `0x08187e78`, `0x08187f9c`, `0x081561c4`), 7-B-Entries + Delays; `_DAT_2001c65c=0`. |
| `FUN_08127638` | **Alarm-/Notruf-State-Task**: `DAT_2000f988==DAT_2001490c` (Call vom eigenen Kontakt), `DAT_20005f63` Work-Mode, `FUN_080cb410(0x44/0x10004)` Event-Posts, `DAT_20003096=0x15` Screen-Jump, `DAT_20021607/0x20007f17` Flags-Reset. |
| `FUN_08127c08` | **Async-Poll-Timeout**: 20-Tick-Countdown auf `DAT_2000f96d` oder `_DAT_2002108e==-2` (Sentinel), `FUN_080b438c(10)` = 10-ms-Sleep. |
| `FUN_08017dec` | **Flash-Region-Validierer** (~110 Caller — generische CRC/Marker-Prüfung für alle Codeplug-Regionen). |
| `FUN_0802bc58` | **Zentraler Flash-Reader** (~190 Caller — NAND-Read für alle Daten: Codeplug, Settings, TLEs). |

## RE-8: Rätsel-Runde 2 — CJK-Fonts, UART-TX, Mode-Switch, Menü-Karte (2026-12-13)

| Knoten | Lösung |
|---|---|
| `0x814a1c4`-„Vtable" | **Kein Code-Vtable** — Deskriptor mit Zeigern in `0x818xxxx`/`0x815xxxx` = **CJK-Zeichensatz-Daten** (Chinesisch 麜灊麝灋…, Koreanisch 쮼맠…). Volle CJK-Lokalisierung im Image; die 0x814xxxx-PTRARRAY-Zone referenziert teilweise Font-Tabellen. |
| `FUN_0811ffa0` | **UART-TX-Service**: Semaphore-guarded (`FUN_080b3844`/`FUN_080b3964` auf Queue `0x20012660`), Byte-Loop via `FUN_081125ec`; Gate `DAT_2000a479==1 && DAT_2001c652==0`. `FUN_0805de40` sendet damit 7-B-Kommando-Bytes (Deskriptor-Ptrs = Font-Page-Kommandos an den Display-Controller). |
| `FUN_0810b3b4` | **Mode-Switch-Handler**: SPI1-CS-Reset (`FUN_080cab48`) + Screen-0x1d-Render + DSP-Reconfig (`FUN_0800e760` unter `DAT_2001c652`-Flag) + `FUN_080e7b88`. SPI1 = Display-/RF-Chip-Pfad. |
| `FUN_08121614` vollständig | **103 Cases = komplette Settings-Menü-Karte** (Index 0–0x91): jeder Case mappt Menü-Index → OptionalSettings-Feld `0x20015xxx` (+ `enum-map` via `FUN_08110160` vs. `val` direkt, 2×`txt`). Artefakt: `analysis/ghidra/menu-index-map.txt` — die Wert/Label-Enume für spätere Feld-Dekodierung. |

**Korrektur zu RE-7**: `FUN_0805de40` schreibt keine Code-Vtable —
`0x814a1c4`/`0x814a1cc` sind CJK-Font-Deskriptoren, versendet via UART-TX.

## RE-9: Kanal-/Peripherie-Pfade + NAND-Region-Usage-Map (2026-12-13)

### Aufgelöste Knoten

| Knoten | Lösung |
|---|---|
| `FUN_081125ec` | **UART4-TX-Byte** (`0x40004c00`, TXE-Poll via `FUN_08085774`) → **UART4 = Display-/Font-Kanal** (Font-Page-Kommandos aus `FUN_0805de40` gehen über UART4 zum Display-Controller — er hat eigene Font-Tabellen). |
| `FUN_08110160` | trivial: u16 → 2 Bytes (enum-map schreibt Rohwert, kein String-Lookup). |
| `FUN_080cfb08` | **VFO-/Kanal-Selektor-Engine**: `DAT_2001490c` = A/B-Selektor, Kanal-Felder `param_2+0x14` (Nr), `+0x18` (Freq-Index), `+0x1c` (Kontakt/Zone), `+0x3a` — resolved via `FUN_080d1914`/`FUN_080d1950`/`FUN_080d0dec` → `FUN_081015dc` render. |
| `FUN_080cb550` | **SPI-Deselect** (Gegenstück zu `FUN_080cab48`): CS-Pins GPIOC.6, GPIOB.12, GPIOD.8/9/10 alle auf inaktiv. |
| `FUN_080b3844`/`FUN_080b3964` | **uC/OS-II Queue-Pend/-Post** (TCB `0x2000a47c`: +0x30 pend, +0x31 status, +0x2c msg, Error-Codes 0/10/14). |
| `FUN_080ba908` | **Band-/VFO-State**: `DAT_20014901` ∈ {2,3} (VFO A/B), `DAT_2001490c` Band, Guards `DAT_20014a23/0x14a37/0x01da3/0x0c23c` → 0/1/2 (idle/aktiv/blockiert). |
| `FUN_080e7b88` | **DSP-Kommando-Wrapper**: ready-check `FUN_080e7b58` → `FUN_080ecb54(mode)` → `FUN_080edc68(code∈{2,3,4})` (SCT3288-Mode-Select). |
| `FUN_080d1914` | **RadioID-Lesen**: Region `0x3680000` (Fallback `0x36c0000`), Stride 0x40, liest **0x28 B** → bestätigt Flash-Map (RadioIDs @0x3680000). |
| `FUN_080d1950` | **RX-Gruppen-Member-Auflösung**: `0x3780000` (+0x40000 Fallback), Stride 0x200, **u32-TG-Bankslot-Indizes <20000** → `FUN_080d0cfc` → Cache `0x20005d40`/`0x20005e40` (64 Einträge, VFO A/B) → bestätigt Flash-Map + Runtime-Member-Cache. |

### NAND-Region-Usage-Map (Artefakt: `analysis/ghidra/nand-region-usage.txt`)

118 geladene `0x0xxx0000`-Konstanten (mov.w Modified-Immediate, ror-Dekode)
mit Caller-Funktionen. **Wichtige Interpretation**: die mit ~400/~100
Callern (`0x4000000` = 64 MiB, `0x3fc0000`, `0x3e80000`) sind **Bounds-/
Größen-Limits** der Flash-Zugriffsfunktionen — keine Regionsbasen. Echte
Feature-Regionen haben wenige, spezifische Caller (Beispiele: `0x3680000`
RadioIDs, `0x3780000` RX-Gruppen, `0x3a00000` Kontakt/DMR-Cache,
`0x4a80000`/`0x4ac0000` Satelliten, `0x4b00000` NXDN,
`0x3500000` OptionalSettings, `0x3580000` Encryption-Tabellen).

### Konstanten-Kodierung — alle 5 Ladepfade (für weitere Scans)

1. `movw` + `movt`-Paar (imm16: `imm4<<12|i<<11|imm3<<8|imm8`)
2. `ldr rt, [pc, #imm8*4]` (16-bit) / `ldr.w rt, [pc, #imm12]` (32-bit)
3. `movs` + `lsls` (Region-Hälften)
4. **`mov.w rd, #modified-imm`** (ror-kodierte Byte-Muster — Regions!)
5. **anchor+index** (Runtime-berechnet — Strings/Tabellen, nicht scanbar)

## RE-10: Hotkey-/Settings-Dispatch komplett vermessen (2026-12-13)

### Settings-Editor-Subsystem (Read↔Write-Spiegelung)

| Funktion | Rolle |
|---|---|
| `FUN_08121614` | **Read-Dispatcher**: `DAT_2001ba4f` = Feld-ID → kopiert OptionalSettings-Feld (`0x20015xxx`) in Selektions-Slot `0x2001ba50` (103 Cases) |
| `FUN_08122f40` | **Write-Back-Dispatcher** (Spiegelbild): Slot → Feld + Seiteneffekte — `FUN_0800da24(id)` Screen-Refresh, `FUN_080cb514(0x19)`, `FUN_080c9b1c`, `FUN_0810de78` (EEPROM-Commit-Gate `DAT_2000c221`) |
| `FUN_08116f38` | **Text-Eingabe-Commit**: `&DAT_2001ba51` → Namens-Puffer (Längen 0x19/0x28/0x29/0x2d → Callsign ~45 B, Zonen-/Kontaktnamen 40 B, Custom-Text 41 B) |
| `FUN_081175fc` | **Kanal-Feld-Write-Back**: Edit-Puffer `0x20013a24`, Commit `FUN_08019f20`, Event `0x207844` |

### PF-/Hotkey-Dispatch — Mechanismus geknackt

```
DAT_200148f0..f4  = 5 PF-Key-Action-Slots (CPS-programmierte Action-Codes)
DAT_200148e0      = Kontext-Struct (heisses Global, ~700 Referenzen;
                    +0x10..0x14 = Action-Codes, +0x13 = 0x200148f3)
```

```c
// Dispatcher in FUN_0800a960 (Zeilen ~833 ff.):
iVar2 = FUN_081112c4(DAT_200148f3);   // Gate: Action ∈ {0x09,0x0c,0x12,0x2e}?
if (iVar2 == 0)                        // Nicht-Nav-Klasse
    (*(code**)(DAT_200148f3 * 4 + 0x20000c64))();   // Tabelle 1 (kurz)
else                                   // Nav-Klasse
    (*(code**)(DAT_200148f3 * 4 + 0x20000d68))();   // Tabelle 2 (lang)
```

- **`0x20000c64` / `0x20000d68`** = RAM-Funktionszeiger-Tabellen, je **65
  Einträge** (Stride 4, 0x104 B), indiziert per **Action-Code** (0–0x41).
- `FUN_081112c4` = Nav-Klassen-Gate `{0x09,0x0c,0x12,0x2e}` — wählt Tabelle.
- `DAT_20014921–25` = gespiegelte Action-Slots (zweiter Press-Typ).
- Direkte `blx 0x20000c64` / `blx 0x20000d68` Sites zeigen zusätzlich:
  **die Firmware führt Code im RAM aus** (Thunks/IAP-Stubs — RAM-Ausführung
  für Flash-Programmierpfade ist der wahrscheinliche Grund für das
  RAM-residente Design).

### Was für die Record-Jagd bedeutet

- Action-Enum hat **65 Slots** (0x00–0x40); die Tabellen liegen in `.bss`
  und werden zur Laufzeit befüllt.
- **Befüllungs-Pfad offen**: keine Flash-Resident-Handler-Tabelle gefunden
  (Odd-/Even-Scans, Pool-Scans, ADR-Scan alle negativ); Kandidat:
  programmatischer Init aus einem `tbb/tbh`-Jump oder `.data`-Init mit
  nicht-adressförmiger Kodierung — markiert als ungelöst.
- CPS-HotKey-CSV speichert **Namen** („SMS“, „Zone“, „Radio Set“ …) —
  die Name→Code-Abbildung steckt in der CPS-Dropdown-Reihenfolge = der
  Reihenfolge der Action-Stringliste in der UI (String-Deskriptor-Tabelle
  `0x815xxxx`, multilingual indiziert).

## RE-11: Action-Enum entschlüsselt + RAM-Tabellen-Population (2026-12-14)

### Die Rosetta: CPS `english.ini`

`C:\Program Files (x86)\D890UV_1.04\language\english.ini` enthält die
**dropdown-genauen Label-Listen**: IDs **30050–30081** = 32 Action-Einträge
in CPS-Reihenfolge (Voltage, Power, Talk Around, …, Auto, None). Zusammen
mit `FUN_080af728` (CPS-Idx → interner Code, per-Key-Lochmenge) und
`FUN_081112c4` (Nav-Klasse `{0x09,0x0c,0x12,0x2e}`) ergibt sich der
interne Enum: die 32 CPS-Einträge plus eingestreute Löcher bei intern
`{0x06, 0x09, 0x0c, 0x12, 0x2e}` (vier Nav-Klassen-Slots + ein
unbekannter Slot 0x06).

**Vollständige Map**: `analysis/ghidra/action-enum-map.txt`
(0x00 Voltage … **0x10 Record** … 0x23 None + Tail-Items ab 0x24).

### Record = interner Code **0x10**

CPS-Dropdown-Idx 13 → Übersetzung `13>5→14>8→15>0xb→0x10` (Felder 9/10:
Löcher {6,9,0xc,0x12,0x2e}) — konsistent mit dem Ini-als-volle-Liste-
Modell (Löcher = nicht im Dropdown sichtbare Einträge). Verify-Pfad am
Gerät: PF-Taste auf „Record" legen → `DAT_200148fX == 0x10`.

### Flash-Registry `0x0813ffc4`–`0x08140254` (stride 0x0c, ~49 Records)

`{u32 group_marker, u32 case_label, u32 id | 4×u8 ids}` — mappt
Action-IDs 1–0x36 auf **Case-Labels innerhalb `FUN_0809ada4`** (keine
eigenen Funktionen — Multi-Entry-Cases im Mega-Dispatcher). Gruppen à 5
Records: Leader (`marker = 4,9,0xe,…,0x36`, +5) + 3 Single-ID-Records +
1 Quad-Record (4 gepackte IDs). Id 0x10 → Label `0x0809f67d` (Leader-
Record; Alt: `0x0809b3c5` über Quad {0f–12}).

### RAM-Tabellen-Population — statisch unlösbar (negativ belegt)

`0x20000c64`/`0x20000d68` (je 65×4 B) werden nur **gelesen** (20 Sites,
alle in `FUN_0800a960`: `movw/movt` → `ldr.w [r0,r1,lsl#2]` → `blx`).

Ausgeschlossen als Writer: (a) `movw/movt` der Adressen (nur die 20
Reader), (b) `ldr`-Literal-Pools (0 dword-Literale der Adressen im
gesamten Image), (c) `.data`-Init-Deskriptoren (keine), (d) `str.w
[rn,#imm]` für jede Basis in Reichweite (0 Treffer), (e) Split-u16-
Deskriptoren (nur Instruktionsrauschen), (f) `str.w [rn,rm,lsl#2]`-
Writer mit auffindbarer Tabellenbasis (keine), (g) Bootloader-Region
(mitgescannt).

**Resthypothesen:** (1) Writer bekommt Tabellenbasis als *Parameter*
über eine Kette, deren Wurzel ein RAM-Pointer ist (Pointer-Init nicht
adressförmig, z. B. struct-relativ); (2) ein aus NAND geladenes
RAM-Modul befüllt sie; (3) CPS/USB-DMA schreibt RAM direkt.
→ **Runtime-Watchpoint nötig** (JTAG/SWD oder QEMU-Emulation).

### Korrektur zu RE-10

- Die beiden Tabellen sind **nicht** „kurz/lang": `0x20000c64` wird für
  beide Press-Typen benutzt (sowohl `DAT_200148f3` als auch
  `DAT_20014924` indizieren sie); `0x20000d68` wird nur für die
  **Nav-Klasse** `{0x09,0x0c,0x12,0x2e}` benutzt — also
  „Aktionen" vs. „Menü-Sprungziele".
- Die Ini-Liste **ist** die Action-Stringliste (RE-10-Vermutung
  bestätigt, Liste gefunden: nicht im Firmware-Image, sondern in der
  installierten CPS).

## RE-12: Write-Protokoll + Record-Handler-Verdikt (2026-12-14)

### `FUN_08105494` vollständig — die Write-Protokoll-Primitive

`FUN_08105494(field_idx, value, category)` ist der **zentrale
Config-Schreibpunkt** — aufgerufen aus dem Radio-Menü
(`FUN_080a1878` ×6, `FUN_080a72fc` ×2) mit
`idx ← FUN_080beef8(DAT_20004250)`, `value ← DAT_20004240`,
`category ← FUN_0803dbc8(DAT_2000424c)`. Dieselbe Primitive bedient
den CPS/USB-Pfad: **(Kategorie, Feld-Index, Byte-Wert) →
Settings-Cache `0x200148xx..0x20014xxx`**; Commit separat.

Vollständige Tabelle: `analysis/ghidra/cps-write-protocol.txt`.
Kurzfassung:

| cat | Inhalt | Felder |
|---|---|---|
| 0 | OptionalSettings A (sub 0–0x11) | 18 Byte-Felder `0x200148e0…0x20014a3b` |
| 1 | OptionalSettings B (sub 0–0x0e) | **sub4 = SPRACHE** (`DAT_200148e5`, Font-Tabellen-Umschaltung via `0x081734cc`); **sub0xd = VFO-A/B-Toggle** (`DAT_2001490c`, rendert beide Kanäle neu) |
| 2 | **Hotkey-Zuweisung** (sub 0–0x0a) | 11 Slots: `0x200148e2` + Short `0x200148f0–f4` + Long `0x20014921–25`; alle durch `FUN_080af728` (CPS-Idx → intern, per-Slot-Lochmenge) |
| 3 | Name-/Zone-Edit (dual via `DAT_20014a32`) | Gate==0: 3 Byte-Felder; Gate!=0: Name-Commits `FUN_08106ecc` aus Staging `0x20006c45` → `0x20014cf6/0x20014cf9` + `0x20014d04` (14 B) |
| 4 | OptionalSettings C (sub 0–0x20) | ~29 Felder: sub0xc = VFO/Mode-Resync, sub0x12 = `DAT_200148e7` (Screen-0x21-Gate aus RE-3!), sub0x13/0x14 = Kanal-Save (VFO-abhängig), sub0x20 = `DAT_20014a32` **das Mode-Gate selbst** |

Tail: `cat==3 && DAT_20014a32==1 → FUN_0812ccd4()` sonst
`FUN_08129bbc()` (Finalize/Dirty-Notify).

### Record-Handler-Verdikt

Registry id **0x10** → zwei Kandidaten, Code-Shape entscheidet
vorläufig für **`0x0809b3c5`** (Quad-Handler {0f,10,11,12} = Record
Switch / Record / SMS / NAV): speichert Wert-Byte, postet Event-Maske
`0x8008a000` → `0x20006668`, lädt Lang-indizierte String-Tabellen
`0x0815bd7c/0x0815bddc` + Name-Buffer `0x20006982` — ein
Screen-/Status-Eintritt. Alternativ-Label `0x0809f67d` (Leader-Record)
inkrementiert nur `0x20001fc2` → `0x200042c2` = Next-Item-Navigation.
Registry-Semantik: Leaders (`field1 = quad_prev_end+1`, `field3 =
quad_prev[1]`) markieren Gruppengrenzen/Re-Assignments — Auflösung
braucht den Tabellen-Reader (noch nicht lokalisiert; derselbe
Population-Blocker wie bei `0x20000c64`).

### Weitere Knoten

- `FUN_081127e8` = **Roaming-/Reset-Sequenz**: Timeout-Loop
  (`DAT_2000f0d8`), dann Re-Init-Kette (`FUN_08029720` NAND,
  `FUN_080294cc/29280/292c0`, `FUN_08113140`, `FUN_08014868`,
  `FUN_08054740`, `FUN_08027208`) — läuft wenn `DAT_2000318b >
  DAT_200149c9` (Roam-Kanalzähler > Max) → wahrscheinlich
  „Next Roaming Zone"-Wrap oder Long-Press-Reset-Action.
- `FUN_080c4cf8` = Zone-/Kanal-Busy-Prädikat (Record-Flags +0x08&3,
  +0x3b<0 auf `0x2000bb58`/`0x2000bb5c` + Mode `0x2001257c`/`0x2000d9a3`).
- `FUN_08058b84` = **Font-Glyph-Renderer**: `PTR_DAT_0814b510[state*0xb
  + glyph]` + Parallel-Bytetabelle `0x814b630` — Stride 0xb pro
  Font-Page (CJK-Rendering-Pfad).

## Offene Folgarbeit (priorisiert)

1. ~~Testmodus-Entry~~ → gelöst in RE-3; offen nur physische Pin-Zuordnung
   + `DAT_200148e7`-Writer.
2. ~~AT-Parser~~ → Vokabular + Struktur dekodiert (RE-4); **Handler-
   Dispatch** braucht UART-RX-Task-Verfolgung oder Gerät.
3. ~~Recording-Topologie + Codec~~ → vermessen (RE-5: Speex-NB belegt,
   Peripherie/Storage-Callchain kartiert); **Record-Action = interner
   Code 0x10** (RE-11 gelöst); Engine-Eintritt: Case-Label `0x0809f67c`
   (Kandidat) in `FUN_0809ada4` bzw. RAM-Tabellen-Slot 0x10 →
   Runtime-Verfolgung am Gerät; Recording-NAND-Region empirisch
   (Aufnahme anlegen → Flash-Diff).
4. ~~Satelliten-Propagator~~ → **gelöst in RE-6** (s. oben): Loader
   `FUN_080d360c` (Region `0x4a80000`/`0x4ac0000`, Stride 0x200, 12×0x78),
   Solver `FUN_08138890` (Newton tol 1e-6), Elemente `FUN_08138040`
   (μ=398600, ω⊕=6.300388 rad/Tag), GMST `FUN_08136970`, ECEF
   `FUN_08138580`, Treiber `FUN_08131344` ← Engine `FUN_0808f550` lazy.
5. **Totzone empirisch auflösen** (s. oben).
