# Changelog

## 0.53.1 – 2026-12-27
- **csv2model.py: Header-Aliase (pick()) fuer CPS-Spaltenvarianten** —
  der Direkt-Schreibpfad (csv2model -> flashimg -> minwrite) scheiterte
  an Header-Drift zwischen Werks-CPS-Dateien und den im Parser
  verdrahteten Namen: `Radio ID` vs `TG/DMR ID` (DMRTalkGroups),
  `Scan Channel Member` vs `Scan List Member` (ScanList),
  `Frequency[MHz]` vs `Frequency` (FM/AMAir), `Receive/Transmit
  Frequency` vs `RX/TX Frequency` + `Name` vs `Channel Name`
  (RoamingChannel), `Name` vs `Zone Name` (RoamingZone). Alle
  betroffenen Lookups akzeptieren jetzt beide Schreibweisen.
- Erfolgreich am Geraet verifiziert: minwrite write (8333 Bloecke,
  byte-exakt VERIFY PASS) + contacts-write (24882 DMR-IDs, verify OK),
  NZ-Codeplug v0.53.0 komplett geflasht.

## 0.53.0 – 2026-12-27
- **Neue NZ-Datenquelle vhf.nz (tools/cpsgen.py):** Fuer `dxcc=zl` werden
  analoge Relais jetzt aus der offiziellen neuseelaendischen Lizenzliste
  `vhf.nz/maps/licences.csv` geholt (Funktion `fetch_licences_nz`).
  Grund: relaislisten.darc.de liefert fuer `dxcc=zl` nur die deutsche
  Default-Liste (JO42) und ist fuer NZ meldebasiert veraltet – es
  fuehrte u. a. das am 3.1.2024 abgeschaltete analoge National-System-
  Relais „Wanganui 9875" (439.875 MHz, Landguard Bluff) weiter, das
  durch das ZL-TRBO-DMR-Relais ZL2JA 439.2375 MHz ersetzt wurde.
  licences.csv enthaelt nur aktuell lizenzierte Standorte inkl.
  Koordinaten -> tote Relais fallen automatisch weg, die Umkreissuche
  laeuft lokal ohne Geocoding. Digital-Abgrenzung per Namensfilter
  (DMR/TRBO/MMDVM/NXDN/...; D-Star/P25 nur ohne Voice-Bestandteil –
  Multimode-Relais bleiben analog nutzbar) plus Abgleich mit
  radioid.net (gleiche QRG + <=45 km Naehe -> DMR kommt weiterhin
  sauber via `fetch_radioid`); analoge „Linked"-Verbunde bleiben
  ausdruecklich analog. Fallback auf DARC bei Nichterreichbarkeit.
  Ergebnis NZ-NORD: 143 analoge + 50 DMR-Kandidaten, darunter korrekt
  Wanganui 146.9 (Maewa) + 146.3 (Kaharoa) analog und ZL2JA als DMR;
  kein analoger 439.875er in Whanganui mehr.
- **TX-Sperren bei zivilen Diensten entfernt (tools/cpsgen.py,
  config, Schema, README, AGENTS.md):** Das Geraet ist per TEST MODE
  bandoffen (docs/bandsperre.md) – der Export setzt daher kein
  `PTT Prohibit` mehr auf Seefunk, Freenet, PMR446, LPD433 und PRS.
  Die config-Option `tx_allowed` wurde entfernt (Config + JSON-Schema);
  `power:` je Dienst bleibt (PRS weiterhin `mid`). Relais-Eingaenge
  ausserhalb 144–148/430–440 MHz (z. B. Taupo TX 148.45 MHz) werden
  nicht mehr als RX-only markiert. Unveraendert RX-only bleiben
  reine Downlinks ohne Sendegegenstelle (Wettersonden, Satelliten
  ohne Uplink) sowie FM-Rundfunk/Airband (eigene Dateien, kein
  TX-Konzept). Die Sendefreigabe liegt in jedem Fall beim Betreiber.
- **docs/datenquellen.md:** Neue Sektion „Analog-Relais NZ – primaere
  Quelle vhf.nz" + NZ-Einschraenkung der DARC-Liste dokumentiert.

## 0.52.1 – 2026-12-27
- **Neue Talkgroup TG 26223 „Chaoswelle"** (config/codeplug.yaml +
  config/codeplug-nz.yaml): Kontakt `TG26223 Chaosw.` (Group Call)
  angelegt und in die Hotspot-Zonen `PISTAR` (DL-Config) bzw.
  `PISTAR-DL` (NZ-Config, Heimat-Profil) aufgenommen. Ergibt die
  Kanaele `PISTAR-26223` / `PISTAR-DL-26223` (438.800 MHz, CC1, TS2,
  Low) inkl. Aufnahme in die Zonen-RX-Gruppe. Quelle: BrandMeister-
  Wiki + chaoswelle.de – TG 26223 ist die weltweit geroutete OV-TG
  der Chaoswelle (CCC-/D23-Umfeld).

## 0.52.0 – 2026-12-14
- **FW-1.03-Paket analysiert + Drei-Versionen-Diff**
  (`docs/firmware-1.05-diff.md` erweitert, README-Tabelle 3-spaltig):
  - Image 1.03 = 0x197da8 (kleinstes); Registry @0x0813efa8 —
    **ID-Map 0x01–0x36 in allen drei Versionen identisch** (55 Records
    inkl. Terminator): Action-Enum stabil seit 1.03; „Freq Step" war
    schon in 1.03 als Code+String vorhanden, 1.04 schaltete nur das
    CPS-Dropdown frei.
  - Sprachen: tr schon in 1.03 (~410), ru erst in 1.05 — Sprach-Swap
    eindeutig der 1.05 zugeordnet.
  - 1.03→1.04 Feature-Strings: SubSpk In Tx, APRS/Nr Ver (Umbenennung
    von „Aprs Board Ver"), Ack Delay, AM Step, Rep ID Limit,
    Beacon 1–8, NOAA-Freqs ersetzen „Channel 1–10", Tippfix Moni CD→CC;
    entfernt: „Last Pro Date", „TOT Tahmin", „Preciditing".
  - Paket-Extras nur in 1.03: BT-FW `ET25_QXDZ_V1024.ufw` + OTA-APK,
    User-Manual + Programming-Guide-PDF, WIN7/8-VCP-Treiber;
    NR-Board V110 (1.04+: V112).
  - Bootloader-Identität: 1.03↔1.04 nur ~37% (Umbau), 1.04↔1.05 ~70%;
    Reset-Handler 0x0800c24d überall identisch; SCT3288-Hex und
    Icon-V101 md5-identisch 1.03↔1.04.
  - `docs/versionen.md`: 1.03-Zeile aktualisiert.

## 0.51.1 – 2026-12-14
- **README**: prominente Firmware-Vergleichstabelle 1.04↔1.05
  (Image-Größen, Sprachen-Swap, Registry, Zeitzonen, +SPK,
  undokumentierte Neuerungen, Vendor-Fixes, identische Module)
  + Doku-Baum aktualisiert (firmware-1.05-diff.md, RE-Range korrigiert).

## 0.51.0 – 2026-12-14
- **FW-1.05-Vollvergleich** (`docs/firmware-1.05-diff.md`): kompletter
  Eigen-Diff der offiziellen Pakete 1.04↔1.05 (CDD/CDI/spi, SCT3288,
  NR-Board, Icon, CPS, Vendor-Changelog-PDF):
  - **Sprach-Swap binär belegt**: Türkisch komplett entfernt
    (~758 Strings, Latin-Ext 416→1), Russisch komplett neu (~700+,
    `Русский`@0x176172). Englische Labels case-normalisiert
    (Rx→RX, Id→ID, Cc→CC).
  - UTC+09:30/+10:30 im Image belegt (UTC+-Liste 18→20).
  - **Action-Enum strukturell identisch**: Registry 51 Records
    bytegleich (nur Adressen +0x5dc → 0x081405a0), kein neuer
    Action-Code; Record=0x10 gilt für 1.05.
  - Neue BT/AT-Kommandos `+SPK:0/1` (Speaker-Routing, BT-Kommando-
    Tabelle; BT03/KISS-Kontext).
  - Undokumentierte Neuerungen: `Hytera SMS`/`Motorola SMS`,
    14 Freq-Steps 2.5K–4.095K, `Ch FontColor`, `TX Pow AGC`,
    `BOT/EOT 5Tone`, APRS-Template "My current GPS position is".
  - Bootloader: Reset-Handler identisch (0x0800c24d), ~70% byte-gleich,
    SP +0xc8; Image +768 B; SCT3288/NR-ufw md5-identisch;
    Icon V102 +14 KiB; NR-Tool neu paketiert.
  - `docs/versionen.md`: 1.05-Zeile mit verifizierten Befunden
    aktualisiert (Write-Whitelist bleibt V100-only).

## 0.50.0 – 2026-12-14
- **RE-12: Write-Protokoll + Record-Handler-Verdikt** (`docs/firmware-re.md`):
  - `FUN_08105494(field_idx, value, category)` komplett dekodiert:
    5 Kategorien × Sub-Indizes → Settings-Cache `0x200148xx..0x20014xxx`.
    Artefakt: `analysis/ghidra/cps-write-protocol.txt`.
    Highlights: cat1-sub4 = Sprache, cat1-sub0xd = VFO-A/B-Toggle,
    cat2 = Hotkey-Slots (0x200148f0-f4 short / 0x20014921-25 long),
    cat3 = Name-/Zone-Edit (Gate DAT_20014a32), cat4-sub0x20 = das
    Mode-Gate selbst.
  - Record-Handler: Code-Shape-Favorit `0x0809b3c5` (Quad-Handler
    {0f,10,11,12}: Event-Mask + String-Tabellen + Name-Buffer);
    Alt `0x0809f67d` = Next-Item-Navigation. Auflösung braucht
    Tabellen-Reader.

## 0.49.0 – 2026-12-14
- **RE-11: Action-Enum entschlüsselt** (`docs/firmware-re.md`):
  - Rosetta-Stein gefunden: `english.ini` der installierten CPS 1.04 —
    IDs 30050–30081 = die 32 CPS-Dropdown-Labels in Reihenfolge.
  - Interner Enum rekonstruiert: 32 CPS-Einträge + Löcher bei intern
    `{0x06,0x09,0x0c,0x12,0x2e}` (Nav-Klasse); **Record = Code 0x10**.
    Artefakt: `analysis/ghidra/action-enum-map.txt`.
  - Flash-Registry `0x0813ffc4`–`0x08140254` (stride 0x0c, ~49 Records
    `{marker, case_label, id(s)}`) mappt Action-IDs 1–0x36 auf
    Case-Labels innerhalb `FUN_0809ada4`.
  - **RAM-Tabellen-Population statisch unlösbar** — vollständige
    Negativ-Evidenz dokumentiert (kein movwt/Pool/dword/base+offset/
    Split/Indexed-Writer im gesamten Image inkl. Bootloader);
    Resthypothesen: Parameter-Kette, NAND-Modul, CPS/USB-DMA →
    Runtime-Watchpoint nötig.
  - Korrektur RE-10: `0x20000c64`/`0x20000d68` sind **nicht**
    „kurz/lang" — Tabelle 1 = alle Aktionen (beide Press-Typen),
    Tabelle 2 = nur Nav-Klasse (Menü-Sprungziele).

## 0.48.0 – 2026-12-13
- **RE-10: Hotkey-/Settings-Dispatch komplett vermessen** (`docs/firmware-re.md`):
  - Settings-Editor-Subsystem: `FUN_08121614` (Read-Dispatch, 103 Cases)
    ↔ `FUN_08122f40` (Write-Back + Seiteneffekte: Screen-Refresh,
    EEPROM-Commit); `FUN_08116f38` = Text-Input-Commit (Namenslängen
    0x19/0x28/0x29/0x2d); `FUN_081175fc` = Kanal-Feld-Write-Back.
  - **PF-/Hotkey-Dispatch geknackt**: `DAT_200148f0–f4` = 5 PF-Key-
    Action-Slots → Action-Code (0–0x40) indexiert **RAM-Funktionszeiger-
    Tabellen** `0x20000c64` (Tabelle 1) / `0x20000d68` (Tabelle 2),
    je 65 Einträge; Gate `FUN_081112c4` {0x09,0x0c,0x12,0x2e} =
    Nav-Klasse wählt Tabelle 2.
  - **RAM-Code-Ausführung belegt**: direkte `blx 0x20000c64/0x20000d68`
    — wahrscheinlich IAP-/Flash-Programmier-Thunks.
  - `FUN_081127e8` = Roaming-Wrap/Reset-Sequenz; `FUN_080c4cf8` =
    Busy-Prädikat; `FUN_08058b84` = Font-Glyph-Renderer (Stride 0xb).
  - Offen dokumentiert: Befüllung der RAM-Tabellen (keine Flash-Const-
    Tabelle auffindbar — vermutlich programmatischer Init-Pfad).

## 0.47.0 – 2026-12-13
- **RE-9: Kanal-/Peripherie-Pfade + NAND-Region-Usage-Map**
  (`docs/firmware-re.md`, Artefakt `analysis/ghidra/nand-region-usage.txt`):
  - **UART4 = Display-Kanal** (`FUN_081125ec` TX-Byte `0x40004c00`) —
    Font-Page-Kommandos gehen an den Display-Controller (eigene
    Font-Tabellen, erklärt CJK-Deskriptor-Transport).
  - `FUN_080cfb08` = **VFO-/Kanal-Selektor-Engine** (A/B-Selektor
    `DAT_2001490c`, Kanal-Felder +0x14/+0x18/+0x1c).
  - `FUN_080b3844`/`b3964` = **uC/OS-II Queue-Pend/-Post** (TCB
    `0x2000a47c`, Error 0/10/14).
  - `FUN_080ba908` = Band-/VFO-State (VFO A `DAT_20014901`==2 / B ==3);
    `FUN_080e7b88` = DSP-Kommando-Wrapper (`FUN_080edc68` Mode {2,3,4}).
  - **Flash-Map-Crosscheck**: `FUN_080d1914` liest RadioIDs (`0x3680000`,
    Stride 0x40, 0x28 B) ✓; `FUN_080d1950` löst RX-Gruppen-Member auf
    (`0x3780000`, Stride 0x200, u32-Bankslots → Cache `0x20005d40/5e40`) ✓.
  - **118 geladene NAND-Konstanten** vermessen (mov.w-imm ror-Scan —
    5. Ladepfad entdeckt); Interpretations-Regel: Heavy-Caller-Werte
    (`0x4000000`, `0x3fc0000`, `0x3e80000`) sind Bounds-Limits, echte
    Feature-Regionen haben wenige spezifische Caller.
  - Dokumentiert: alle **5 Konstanten-Ladepfade** der Firmware.

## 0.46.0 – 2026-12-13
- **RE-8: Rätsel-Runde 2** (`docs/firmware-re.md`) + README-Doku-Liste ergänzt:
  - `0x814a1c4` = **CJK-Font-Deskriptor** (KEIN Code-Vtable — Korrektur zu
    RE-7): Ziele `0x818xxxx`/`0x815xxxx` = chinesische + koreanische
    Zeichensatz-Daten → **volle CJK-Lokalisierung** im Image.
  - `FUN_0811ffa0` = **UART-TX-Service** (semaphore-guarded Byte-Loop auf
    Queue `0x20012660`); `FUN_0805de40` sendet damit 7-B-Font-Page-
    Kommandos an den Display-Controller.
  - `FUN_0810b3b4` = **Mode-Switch-Handler** (SPI1-CS-Reset + Screen-0x1d +
    DSP-Reconfig) — SPI1 = Display-/RF-Pfad.
  - `FUN_08121614` vollständig: **103 Cases = komplette Settings-Menü-
    Karte** (Index 0–0x91 → Feld `0x20015xxx`, enum-map/val/txt typisiert);
    Artefakt `analysis/ghidra/menu-index-map.txt`.

## 0.45.0 – 2026-12-13
- **RE-7: Rätsel-Runde — 11 lose Knoten aufgelöst**
  (`docs/firmware-re.md`, neue Tabelle):
  - `FUN_0804ae18` = TIM-IC-Kanal-Aktivierung (4 Kanäle, Callback-Triple
    `0x8120aa5/b19/b8d`, CCER-Maske).
  - `FUN_08121614` = Menü-Item-Resolver (`DAT_2001ba4f` Index → Werte aus
    `0x200151xx` OptionalSettings-Cache → Anzeige).
  - `FUN_081112c4` = Hotkey-Validator: Spezialcodes **{0x09, 0x0c, 0x12,
    0x2e}** = Menü-Navigations-Klasse.
  - `FUN_08132a48(0x12c0)` = Boot-Orbit-Init (7539.82-km-Bahn × 80-min-
    Fenster, 4 Slot-Arrays `0x2001ef10`+).
  - `FUN_08045f0c` = Flash-Geometrie-Decoder (OCTOSPI-DCR → **16 MiB /
    48 MiB** Die-Größen).
  - `FUN_0805de40` = Test-Confirm: schreibt Funktionszeiger-Vtable
    (`0x814a1c4`/`0x814a1cc`, Entries 0x0818b866/0x08187e78/…).
  - `FUN_08127638` = Alarm-State-Task (eigener-Kontakt-Check, Event-Posts,
    Screen-Jump 0x15); `FUN_08127c08` = Async-Poll-Timeout (20 Ticks).
  - `FUN_0808f550` = Zone-/Satelliten-Engine (Scroll-Diffing-Snapshots).
  - `FUN_08017dec` = generischer Region-Validierer (~110 Caller);
    `FUN_0802bc58` = zentraler NAND-Reader (~190 Caller).

## 0.44.0 – 2026-12-13
- **RE-6: Satelliten-Propagator komplett gelöst** (`docs/firmware-re.md`):
  - **Callchain**: `FUN_0808f550` (Satelliten-Screen) → `FUN_08055b7c`
    (Lazy-Once, `DAT_2001e58c`) → `FUN_08131344` (Treiber: **12 Slots ×
    0x78-B-Records**) → `FUN_080d360c` (TLE-Loader: Region `0x4a80000`,
    Fallback `0x4ac0000`, **Stride 0x200** — exakt die NAND-Regionen unseres
    Keps-Codecs) → `FUN_08138890` (Solver, Newton tol 1e-6/1e-7).
  - **Orbit-Mathe verifiziert via vldr.64-Scan**: `FUN_08138040` lädt
    μ=398600 km³/s², ω⊕=6.300388 rad/Tag, ~1.5·J2=0.001623945;
    `FUN_08138580` ω⊕=7.2921e-05 rad/s (ECEF, QTH aus `0x200097d8`/
    `0x200098d0`); `FUN_08136970` GMST/Zeit (c=299792, 180/π);
    `FUN_08132a48` LEO-Referenz 7539.82 km. libm: `FUN_0813a738`/`aa98`
    (atan2), `FUN_0813ae70` (exp/log, log₂e=1.442695).
  - **Werks-TLE-Format**: abgeflacht — 3 NUL-Strings `{tle1_tail, tle2,
    name}` ohne `1 `/`2 `-Präfixe; zeigerlos (Anker+Iteration).
  - **Ergebnis-RAM**: `0x2001f954` (12×0x1d0 Ergebnis-Structs + Pass-
    Puffer 0x140); QTH-Flags `N`/`E`.
  - **vldr.64-Scanner** neu in der RE-Toolbox (PC-relative Double-Läden).

## 0.43.0 – 2026-12-13
- **RE-5: Recording-Pfad vermessen — Codec belegt, Engine-Entry offen**
  (`docs/firmware-re.md`, neuer Abschnitt):
  - **Speex-NB im MCU belegt**: `../SPEEX/nb_celp.c`, `SUBMODE(ltp_quant)`,
    `innovation_quant`, `narrowband` — nur Narrowband (8-kHz-CELP).
    Fallstrick dokumentiert: `SPEEX` ist uppercase — `'speex'`/`'Speex'`-
    Suche läuft ins Leere.
  - **Peripherie-Karte** aus korrigiertem movw/movt-Zensus (Thumb-imm16-
    Layout: `imm4<<12|i<<11|imm3<<8|imm8`): GPIO A–E `0x4202xxxx` (Stride
    0x400/Port), OCTOSPI1 `0x46020000` (externer Flash), USB-OTG
    `0x46007000`, USART1/2/3 + UART4, TIM1–17, SPI1/SPI2 (SCT3288-DSP an
    SPI2, CS/Reset-GPIO-Sequenz `FUN_080cab48`).
  - **Storage-Callchain**: `FUN_080ca99c` (Flash-Service) →
    `FUN_08113ce4`/`FUN_081141f8` → OCTOSPI-Layer `FUN_08047f40` +
    Geometrie `FUN_08045f0c` (Größenklassen 0x8000/0x7d00/0x5b8d8/0xfa).
  - **Hotkey-Dispatch komplett**: RAM-Tabellen `0x20000c64`/`0x20000d68`
    (je 65 Einträge, programmatisch gefüllt — kein Flash-Array);
    `DAT_20002a88` ∈ {0x15,0x16,0x17} = PF1/2/3, `DAT_200148fX`/`DAT_2001492X`
    = Kurz/Lang-Aktionscodes, `FUN_081112c4` = Code-Validator.
  - **`0x815xxxx` revidiert**: überwiegend multilinguale UI-Tabellen
    (stride-8), nicht Speex-Codebooks.
  - **Callgraph-Artefakt**: `callgraph.pkl` (24.092 BL-Kanten, Thumb-BL-
    Decode mit korrektem S:I1:I2-Layout) — RE-Infrastruktur.
  - Offen: Record-Engine-Entry (Hotkey-Aktionscode am Gerät), NAND-Region
    (empirisch: Aufnahme → Diff).

## 0.42.0 – 2026-12-13
- **RE-4: Kommando-/Tabellen-Architektur `0x814xxxx` dekodiert**
  (`docs/firmware-re.md`, neuer Abschnitt):
  - **Regionsatlas `0x08140000`–`0x08150000`**: Mega-Deskriptor mit 1.206
    Einträgen (UTF-16-Optionstexte mit **Suffix-Sharing** — Einträge zeigen
    mitten in Strings, `"ff"` teilt sich `"Off"`); UI-Deskriptor-Arrays;
    7×56-B-Input-Screen-Records mit Fixed-Point-Skalen;
    Serial-Kommando-Blob (GPRMC-Testframe, `UU+ACTIVE`/`FACTORY`/`PROGRAM`/
    `UPDATE`).
  - **BT-/AT-Vokabular komplett extrahiert** (Blob `0x0813dd98`, 30 Token):
    Queries `AGHF?`/`CONN?`/`LENAME?`/`PIN?`/`VER?`; Kommandos
    `MICGAIN`/`SPKGAIN`/`MICEN`/`SPKEN`/`NSSUPPRESS`/`NSAGGRESS`
    (BT-Modul-DSP!), `AUDIO`, `CONN`, `LENAME`, `DNAME`, `PIN`, `DISC`,
    `HFDISCOVER`, `LESCAN`, `LEDISC`, `SCAN`, `ATEST`, `PTTLPMT`, `ADATA`;
    Reply-Präfixe `+DATA:`/`+ADATA:`.
  - **Zugriffsmodell verallgemeinert**: Ressourcen-Blobs werden per
    Anker + Laufindex iteriert — kein Zeiger, kein Immediate, keine
    Delta-Tabelle (dasselbe Muster wie Totzone); Handler-Dispatch braucht
    UART-RX-Task oder Gerät.
  - Pseudo-Treffer ausgeschlossen: Literal-Pool-„Refs" bei `0x1987xx`
    erwiesen sich als Double-Konstanten in Math-Funktionen.

## 0.41.0 – 2026-12-13
- **RE-3 abgeschlossen: Boot-Modus-Eintritt & Tastenmatrix decompiliert**
  (`docs/firmware-re.md`, neuer Abschnitt):
  - **Boot-Verteiler identifiziert**: `FUN_081326c8` läuft ~50 Init-Aufrufe;
    eingebettete Mode-Prüfungen entern bei Kombi-Treffer modale Screen-
    Schleifen und kehren nie zurück (die übrige Init entfällt dann).
  - **Tasten-Hardware-Topologie vermessen**: Matrix = GPIOE-Pins 7–14 als
    Zeilen-Treiber × GPIOC.4/GPIOB.1/GPIOB.2 als Spalten → 18 Positionen,
    Tokens 1–10 (Ziffern) + 0xb–0x14 (Sonder); dedizierte Pins GPIOA.8/10/14
    + GPIOE.2 (aktiv low; A.10 = PTT-Hauptverdacht). Hotkey-Callback-
    Tabellen `0x20000c64` (kurz) / `0x20000d68` (lang) gefunden.
  - **Sieben Power-on-Kombis firmware-verifiziert**: Matrix-Key + A.10 →
    Screen-0x19/0x2f-Loops; A.10+E.2+A.14 → Screen-0x23-Loop; Chip-ID
    `0x6060` → Screen-0x22; Flag-Gate → Screen-0x21; keyscan 0xc+A.8 →
    Boot-Variante Screen 0x13.
  - **Community-Kreuzcheck**: PTT+1→TEST MODE, PTT+PF1+PF2→Reset,
    Orange+X→Update-Modi passen zu den gefundenen Kombos; USB-Kommando-Blob
    `UU+ACTIVE/FACTORY/PROGRAM/UPDATE` bei `0x08144f06` (Parser iteriert
    NUL-Token — zeigerlos, deshalb unsichtbar für Zeiger-Scans).
  - Schlüsselfunktionen benannt: `FUN_080f4d08` Matrixscanner,
    `FUN_0803a9c4` Key-Token-Produzent, `FUN_08115ab8` Haupt-Key-Task,
    `FUN_0807a648` Screen-Setter, `FUN_0805dea8` Release-Warte,
    `FUN_0805de40` Parameter-Flash-Write (Mode-0x19-Confirm).
  - RAM-Karte um 8 Globals erweitert (Key-Queue, Hotkey-Tabellen,
    Update-/Boot-Flags); Peripherie-Map um GPIO-Ports, ADC, SPI, USART,
    GPDMA-Kanäle ergänzt.
  - Nebenbefund: movw/movt-Decoder-Bug fix (Maske `0xFBFF`→`0xFBF0` ließ
    nur imm4==0 durch) + BL-Layout-Korrektur (S:I1:I2 bei Bit 24/23/22) —
    Python-Scans jetzt referenz-genau.

## 0.40.0 – 2026-12-12
- **Firmware-RE-Vertiefung** (`docs/firmware-re.md`, neu) — Funktions-Level-
  Reverse-Engineering auf dem Ghidra-Projekt `D890UVFW`:
  - **Bootloader-Region komplett decompiliert**: alle 161 Funktionen unter
    `0x0800c000` (51 KiB), 0 Fehler. Autarkes Subsystem: Vektortabelle,
    frühe Init mit Callback-Vtable, Update-/Flash-Logik.
  - **Zentraler UI-Dispatcher identifiziert** (`FUN_0800a960`): Tasten-Token
    `DAT_20002a88` × Screen-Mode `DAT_20004b98`, Tasten teils als ASCII
    (`'X'`); Ziffern-/Menü-/Confirm-Handler benannt.
  - **Peripherie-Registrierung**: Timer-Input-Capture-Kanäle TIM1–TIM17
    inkl. STM32U5-Secure-Aliase `0x5xxxxxxx`, drei IC-Callbacks je Kanal.
  - **32 versteckte indirekte Einstiege** gefunden (vom Auto-Analyzer nie
    disassemblierter Code), 20 decompiliert — uC/OS-II-Task-Tick-Loops.
  - **Zugriffsmodell vermessen**: UI-Strings via multilingualen Deskriptor-
    Tabellen; AT/TLE-Strings indirekt über Zeigertabellen in `0x814xxxx`;
    Speex-Codebooks direkt referenziert (426 Keys — Encoder aktiv).
  - **Totzonen-Rätsel dokumentiert**: 24 KiB Boot-/Test-Strings in
    `0x816c000`–`0x8171c00` unreferenziert — drei Hypothesen + empirischer
    Auflösungspfad.
  - RAM-Karte (10 verifizierte Symbole) + Engine-Rangliste +
    priorisierte Folgarbeit (Testmodus-Entry, AT-Parser, Recording-Pfad,
    Propagator).
  - Warum: strukturierte Vertiefung „Licht ins Dunkle" — alle Artefakte
    reproduzierbar abgelegt (`analysis/ghidra/`), Scripts dokumentiert.
  - Quelle: Ghidra 12.2 headless; kein Hardware-Zugriff nötig.

## 0.39.0 – 2026-12-12
- **Ghidra-Tiefgang der MCU-Firmware** (`docs/firmware-internals.md`,
  neues Kapitel + Arbeitsdaten unter `analysis/ghidra/`) — vollständige
  Disassemblierung von `D890UV_V1.04_20260305.CDD`:
  - Import-Rezept verifiziert (Ghidra 12.2 headless, `ARM:LE:32:Cortex`,
    BinaryLoader baseAddr `0x08000000`; Fallstrick imageBase-Property
    dokumentiert). Auto-Analyse: **3.758 Funktionen / ~432k Instruktionen**,
    Reset-Handler `0x0800c24c` sauber disassembliert.
  - **`.CDI` entschlüsselt**: 256 B Dateinamenfeld (`D890UV_MAIN.bin`),
    Update-Start `0x0800c000` @0x100, Länge `0x198d08` @0x104 → User-Updates
    programmieren nur den App-Bereich; die ersten 48 KiB sind eine
    geschützte Bootloader-Region (BOOT/UPDATE MODE).
  - **Referenzierungs-Modell geknackt**: keine direkten String-XRefs —
    Adressen kommen per movw/movt-Immediate-Paaren und LDR-Literal-Pools;
    eigenes „Konstanten-Orakel" (`FwHarvest2.java`) rekonstruiert
    **1.212 referenzierte Image-Adressen mit Code-Sites** (`oracle.txt`).
  - **UI-Architektur**: multilingual indizierte String-Deskriptor-Tabellen
    (stride 8, Sprach-Index `DAT_200148e5`), Menü-Zustandsmaschine
    (`0x20004248/4c/40`), zentrale Engine `FUN_0809367c` (170 Konstanten);
    Engine-Rangliste + Decompile-Dumps; uC/OS-II-Event-IDs sichtbar.
  - Neu verifiziert referenziert: UTC-Zeitzonen-Tabelle, `Encrypt 1`–`32`,
    Band-Labels `136-174`/`430-440 144-146`, APRS-Statusfelder
    `SQTHV1A:`/`AHU:`, türkische Menübäume.
  - Offene Folgarbeit dokumentiert: Menü-Dispatch-Kette (Testmodus-Entry),
    AT-Parser, Recording-Frame-Format, Satelliten-Propagator.
  - Warum: Fundstellen aus 0.38.0 sind jetzt maschinell greifbar; Ghidra-
    Projekt `D890UVFW` steht für interaktive Sessions bereit.
  - Quelle: Ghidra 12.2 headless-Analyse; kein Hardware-Zugriff nötig.

## 0.38.0 – 2026-12-12
- **Firmware-Internals-Analyse** (`docs/firmware-internals.md`) — statische
  Analyse des MCU-Images `D890UV_V1.04_20260305.CDD` (unverschleiertes
  Raw-Image @0x08000000, Cortex-M33-Vektortabelle, uC/OS-II, STM32 CDC):
  - **Speex-NB-CELP ist der Recording-Codec** (Open Source!) — Aufzeichnungen
    prinzipiell rekonstruierbar; `Record Send` funkt Aufzeichnungen;
    eigener `Record USB Mode` existiert.
  - **Werks-TLEs hardcodiert im Image** (1:1 die Geräte-Satelliten) —
    erklaert eingefrorene Keps; unsere v0.37.0-Pipeline kann sie
    aktualisieren. Propagator vermutlich vereinfachter Kreisbahn-Rechner
    (keine klassischen SGP4-Konstanten gefunden; pi/2pi + Lat/Lon-Grenzen
    als Doubles vorhanden).
  - **APRS-Wetter-Parsing** im MCU (BARO/GUST/Rain/Temp/Wind) +
    Report-Klassifikation; NMEA-Testframe mit Xiamen-Koordinaten
    (Vendor-HQ).
  - **BT-Modul-AT-Interface komplett kartiert** inkl. parametrierbarer
    Noise-Suppression + Mic/Speaker-Gain (`NSSUPPRESS=`/`NSAGGRESS=`/
    `MICGAIN=`/`SPKGAIN=`).
  - Definitive Negative dokumentiert: **kein AES im MCU** (keine S-Box),
    **keine Ton-Tabellen** (CTCSS/DCS/DTMF in den Peripherie-Chips),
    **kein CW/RTTY/PSK/SSTV**.
  - Versteckte UI-Funktionen kartiert: Testmodi (TEST STANDARD/GPS/BHT,
    Set DSP), NOAA-Wetterscan, Man-Down, Hot Keys 1-6, Upload Freq 1-7,
    tuerkische Lokalisierung, Boot-Fehler-Taxonomie.
  - Entropie-Karte des Images; Bewertung welche Möglichkeiten sich
    realistisch ergeben (Recording-Extraktion = ja/empirisch,
    Keps-Update = ja/Pipeline existiert).
  - `analysis/fw-strings.txt`: vollstaendiger String-Katalog
    (6.531 Eintraege, ASCII+UTF-16 mit Flash-Adressen).
- Ghidra-Tiefgang (XRefs zu Testmodus-Entry/Recording-Format) als
  optionaler Folgeschritt dokumentiert.

## 0.37.1 – 2026-12-12
- **Region-Onboarding 5: Audit — kein Codec nötig** (Doku-only):
  - Vollstaendige Attribution aller non-FF-Bereiche im Backup: alles
    entweder modelliert, inert (zero-filled leere Crypto-Tabellen
    `0x3580000`, 22 KB), co-resident in RMW-verifizierten Units
    (Alarm in `0x3480000`, DTMF-Liste in Settings-Unit) oder in
    niemals beruehrten Units (NXDN `0x4b00000`, Vital `0x4f00000`+).
  - **Null Referenzen** auf 5T/2T/DTMF/MDC1200/AES/ARC4 aus allen
    800 Kanal-Records — Signalgebung im NZ-Codeplug funktional
    ungenutzt. Keine SMS-/Adressbuch-Daten auf dem Geraet.
  - HotKey-Belegung ist bereits Teil der modellierten OptionalSettings.
  - Falls spaeter benoetigt: eigener Golden-Test je Region
    (Onboarding-Prozedur). Dokumentiert in docs/flash-layout.md.
- Damit ist das **Region-Onboarding komplett**: Alle auf dem Geraet
  belegten Regionen sind entweder byte-exakt modelliert (Golden 0
  Mismatches ueber 181.482 Bytes) oder nachweislich sicher erhalten.

## 0.37.0 – 2026-12-12
- **Region-Onboarding 4: Satelliten-Keps** — Codec in `flashimg.py`
  (`decode/encode_satellite`) fuer die standalone AOS/LOS-Tabelle
  `0x04a80000` (0x200-B-Records, max. 25):
  - Orbital-Elemente als rohe ASCII-TLE-Substrings (space-padded,
    rechtsjustiert), Frequenzen als **u32 LE in 10-Hz-Einheiten — kein
    BCD** (43679500 = 436,795 MHz; unabhaengig gegen AO-27-Publikdaten
    verifiziert).
  - Kein CSV-Pfad: Satelliten sind nicht Teil des CPS-CSV-Imports
    (eigener CPS-TLE-Dialog) — Codec + Image-Golden, Config-Anbindung
    ist ein eigenes Folge-Arbeitspaket.
  - **HW-verifiziert** gegen Backup 2026-12-11: 12 Sats (AO-27, ISS,
    SO-50, LILACSAT, IO-86, AO-91, PO-101, Tevel-2/3/4/7/8). Layout-
    Quelle cps-studio-ref satellite-keps.md, bestaetigt inkl. Epoch/
    Derivative-Overlap-Quirk.
  - **HW-Abweichungen von der GPL-Referenz dokumentiert**: Name ist
    NUL-terminiert mit Stale-Bytes dahinter (Template-Overlay erhaelt
    sie byte-exakt); Bytes 0x70-0x77 enthalten einen konstanten Marker
    `91 f8 05 08 00 00 00 00` statt Nullen; Bytes ab 0x78 bleiben FF
    (CPS programmiert sie nie — Encoder fuellt NICHT mit Nullen).
  - Erase-Sicherheit: Unit 298 exakt aligned, Boot-/BK-Images reichen
    nicht hinein, keine D890_MAP-Nachbarn in Units 259-317.
  - **Golden-Test 0 Mismatches** — Image-Level jetzt ueber **181.482
    Bytes** (1132 Regionen, vorher 175.338).
  - Warnung dokumentiert: CPS raeumt trailing Slots beim Schreiben
    weniger Sats nicht ab — beim Write muessen wir sie selbst FFen.
- Doku: Record-Layout + Memory-Map in docs/flash-layout.md.
- Tests: 90/90 gruen (32 flashimg inkl. TestSatellite + 13 csv2model +
  25 minwrite + 20 settings).

## 0.36.0 – 2026-12-12
- **Region-Onboarding 3: Roaming-Kanaele + -Zonen** — voll modelliert
  (Decode/Encode in `flashimg.py`, CSV-Pfad `RoamingChannel.CSV`/
  `RoamingZone.CSV` in `csv2model.py`):
  - **Roaming-Kanaele** `0x02080000` (0x40-B-Records, max. 256): RX + TX als
    BCD 10-Hz — TX ist die **volle Frequenz, kein Offset**; Color Code @8,
    Timeslot−1 @9, Name UTF-16LE @0x0a.
  - **Roaming-Zonen** `0x02085000` (0x80 B, max. 128): Memberliste 64×**u8**
    0-basige Indizes mit FF-Terminator @0x00, Name @0x40.
  - Bitmaps **positiv**: Kanaele `0x02084000` (0x20 B), Zonen `0x02084080`
    (0x10 B) — HW-verifiziert (`ff ff ff 3f` = je 30 Eintraege).
  - Komplette Roaming-Region in **einer** Erase-Unit `0x2080000` —
    RMW-freundlich.
  - **Golden-Tests 0 Mismatches**: Image-Level jetzt ueber **175.338 Bytes**
    (1120 Regionen, vorher 169.530), CSV-Pfad ebenfalls 0 — nur die 5
    bekannten Verschleiss-Noise-Positionen. Geraete-Bestand: 30 Roaming-
    Kanaele + 30 Zonen (je 1 Member, NZ-DMR-Repeater).
  - Encoder-Fallstrick behoben: Roaming-Zonen-Name wird auf volle 0x40-B-
    Feldbreite gepaddet (Slice-Width-Bug vermieden).
- Erratum v0.35.0: Airband-Bestand ist 25 Kanaele (nicht 26) —
  `ffffff01` = Bits 0..24. In flash-layout.md + Changelog korrigiert.
- Doku: Roaming-Layouts + Memory-Map-Eintraege in docs/flash-layout.md.
- Tests: 86/86 gruen (28 flashimg inkl. TestRoaming + 13 csv2model inkl.
  Roaming-Counts + 25 minwrite + 20 settings).

## 0.35.0 – 2026-12-12
- **Region-Onboarding 2: FM-Rundfunk + AM-Airband (AP 6)** — die drei
  dedizierten RX-Regionen sind jetzt voll modelliert (Decode/Encode in
  `flashimg.py`, CSV-Pfad in `csv2model.py`):
  - **FM-Rundfunk** `0x03400000` (0x40-B-Records, max. 128): BCD-Frequenz in
    100-Hz-Schritten, Name UTF-16LE @0x04.
  - **AM-Airband** `0x03880000` (0x40-B-Records, max. 256 + VFO-Slot 256):
    BCD-Frequenz in 10-Hz-Schritten. Airband-VFO (CSV-Zeile No. 257) wird
    beim Parsen aus der programmierbaren Bank gefiltert; CPS-Null-Record-
    Artefakt (Slot 255) durch FF- **und** 00-Decode-Filter abgedeckt.
  - **AM-Zonen** `0x03888000` (0x80 B, max. 16): Name 17 Zeichen, Memberliste
    32×u16 LE @0x22 mit 0xFFFF-Terminator; A-Kanal-Position + Scan-Bits in
    den Hilfstabellen `0x03884600`/`0x03884800` — CPS schreibt fix 0x10
    Bytes je Tabelle (mehr bricht den Golden-Test).
  - RX-Bank-Bitmaps `0x03884200`/`0x03884400` sind **positiv** (bit=1 =
    belegt — Gegenteil der Kontakt-Bitmap), HW-verifiziert. Ob FM eine
    Bitmap nutzt, ist unbekannt (ausserhalb der Backup-Segmente) — FM wird
    ohne Bitmap geschrieben, exakt wie der Golden-Stand.
  - **Golden-Tests 0 Mismatches**: Image-Level jetzt ueber **169.530 Bytes**
    (vorher 165.336; 1058 Regionen), CSV-Pfad (`goldendiff`) ebenfalls 0 —
    nur die 5 bekannten Flash-Verschleiss-Noise-Positionen. Bestand auf dem
    Geraet: 32 FM-Sender, 25 Airband-Kanaele (NZ: Ohakea/Wellington/
    Auckland/Palmerston North u.a.), 1 AM-Zone.
  - CSV-Quirks behandelt: AMAir-Namen mit embedded NUL + Padding (am NUL
    abschneiden), AMZone-Memberaufloesung gegen Roh-CSV-Namen.
  - DMRZone.CSV: chirurgischer „PRS-TEST"-Testname aus dem HW-Einzeltest
    zurueck auf „PRS" (Geraet zeigt bis zum naechsten Write noch PRS-TEST —
    wird dann mitkorrigiert).
- Doku: Record-Layouts + Memory-Map in docs/flash-layout.md.
- Tests: 82/82 gruen (24 flashimg inkl. neuer TestRxBanks + 13 csv2model
  inkl. FM/AM-Counts im Golden-Test + 25 minwrite + 20 settings).

## 0.34.0 – 2026-12-12
- **Region-Onboarding 1: OptionalSettings + APRS/GPS** — neuer Codec
  `tools/settings.py` fuer die Settings-Region `0x03500000`+`0x2600`:
  - Decode/Encode der Bloecke OptionalSettings Main (63 typisierte Felder:
    Tasten, Toene, Display, Timer, DMR-Hangtimes, Sprache, Auto-Repeater),
    Power-On-Lines + Passwort (Ext), APRS Global-Config (Intervalle,
    Fix-Position, 8 Report-Slots mit VFO-Sentinels + BCD-TGs, Sending-Text),
    32 Receive-Filter, GPS-Info-Text, 32 GPS-Roaming-Zoneneintraege,
    8 Beacon-Namen; ZoneA/B + DTMF + unmodellierte Bytes als Passthrough.
  - **Golden-Test byte-exakt** gegen HW-Backup 2026-12-11_034340 (0 Diff,
    doppelter Roundtrip stabil); Feldwerte decken sich mit den CPS-CSVs
    (Manual-TX 40, TG 5057, Fix-Position NZ, GPS-Roaming 30 aktive Zonen,
    Minuten ganzzahlig gerundet).
  - Layout kreuzverifiziert mit cps-studio-ref (settingsFields.ts/aprs.md/
    constants.ts) — Offsets identisch zu den HW-Bytes.
  - **Write-enable**: `minwrite.py write --settings overrides.json` —
    Overrides auf frisch gelesenen Stand, Diff-Subset-Guard als Code
    (`assert_settings_write_permitted`: nur ALLOWED_WRITE_OFFSETS;
    Never-Patch-State-Bytes, ZoneA/B-Tabellen und unmodellierte APRS-Bytes
    sind ausgeschlossen), Passwort-Paarregel (Enable+Digits nur gemeinsam).
    End-to-End-Simulationstest: nur Erase-Unit 0x3500000 beruehrt,
    Co-Residenten erhalten, Verify byte-exakt. HW-Test beim naechsten
    angeschlossenen Geraet.
  - CLI `settings.py decode <backup.img>` zur Inspektion.
  - Doku: Layout-Tabellen in docs/flash-layout.md; Fund: Geraet-Fix-
    Position steht auf N/0 statt S/80 vs. CPS-CSV (CPS-Uebernahme
    unvollstaendig — erhalten, nicht korrigiert).
- Tests: 77/77 gruen (19 flashimg + 13 csv2model + 25 minwrite +
  20 settings).

## 0.33.1 – 2026-12-12
- Neu: `docs/wilde-todo.md` — Blue-Sky-Ideenliste aus der RS41-/DMR-
  Diskussion (SDR-Pfade, Earphone-Experiment, NAND-Recording-RE,
  bewertete Sackgassen inkl. Begruendung). Kein Roadmap-Inhalt.

## 0.33.0 – 2026-12-12
- **Phase 3-HW auf Hardware bestanden** (Geraet DL9FHX, FW V100):
  (1) **No-op-Write** — 8122/8123 16B-Bloecke byte-exakt verifiziert
  nach END-Commit + Reboot + frischer Session; RMW-Erhaltung aller 18
  beruehrten Units bewiesen. Die 1 Abweichung ist die bekannte
  Verschleisszelle @0x360020E (0x44 programmiert → 0x40 gelesen,
  stuck-at-0 — bitweise monoton, jetzt als Noise toleriert).
  (2) **Einzeländerung** — Zone 0 „PRS"→„PRS-TEST" geschrieben,
  VERIFY PASS 94/94, am Geraet sichtbar bestaetigt.
- **Diff-Filter im Write-Pfad**: nur geaenderte Regionen werden
  geschrieben — unveraenderte Units werden nie beruehrt (Einzel-
  aenderung beruehrte 2 statt 18 Units, 94 statt 8123 Bloecke).
  No-op-Write auf einem bereits aktuellen Geraet schreibt jetzt null.
- **Encoder-Bugfix auf Hardware gefunden + korrigiert**: Kontakt-Bitmap
  ist INVERTIERT (Bit gesetzt = Slot frei); falsch kodiert meldete das
  Geraet 9957 statt 43 Kontakte. Golden-Blindspot geschlossen:
  BM_CONTACT @0x3980000 ist jetzt eigenes Backup-Segment (war zuvor in
  keinem Backup enthalten — „nicht im Backup: 1250"). Verify toleriert
  monotonen Bitverlust; Verify-Session endet ohne END (kein Extra-
  Reboot). Tests: 20+24+13+proto gruen.

## 0.32.0 – 2026-12-12
- **Phase 3 implementiert**: neues `tools/minwrite.py` — Minimal-Write-
  Pfad mit Erase-Unit-RMW (alle beruehrten Units frisch lesen vor dem
  ersten Write, sparse non-`0xFF`-Bloecke aufsteigend, Sektor-Marker
  ausgenommen, END-Commit, Verify erst in neuer Session nach Reboot)
  + Brick-Guards G1–G5 als Code (Zonen/Sichtbarkeit, Radio-IDs,
  Verbotsliste Unit 0x0/Vital/Sektor-Marker/<0x01000000). CLI:
  `plan` (offline) / `write [--dry-run] [--yes]` (Pflicht-Backup,
  Abbruch ohne `--yes` vor END = kein Commit).
- **Encoder-Bugfix (durch minwrite-Golden-No-op gefunden)**:
  Contact-ID-Tabelle ist **8 B/Eintrag**, nicht 16 B — der alte Pfad
  war im bisherigen Golden-Test ein unverglichener Hole-Fall (Backup-
  Segment 352 B < enkodierte 704 B → read=None → skip). Jetzt
  HW-verifiziert korrigiert; goldendiff vergleicht jetzt 165.688 Bytes
  (vorher 165.336), weiterhin 0 Mismatches / 5 Bitverlust-Noise.
- Tests: test_minwrite.py (21 Tests inkl. Golden-No-op-Simulation:
  Write-Plan == CPS-Zustand byte-exakt); alle Suiten gruen
  (21+19+13+proto).

## 0.31.0 – 2026-12-12
- **Boot-Check-Mini-RE abgeschlossen** (Voraussetzung fuer Phase-3-HW):
  „Program Error" semantisch aufgeloest — Boot-Validation verweigert
  Codeplugs ohne (sichtbare) Zone, ohne Radio-ID (DMR), mit leerer
  Zone A/B oder out-of-range Kanal/Kontakt; **kein Hard-Brick**: das
  Geraet akzeptiert auf diesem Screen den Computer → Rewrite moeglich
  (AesApp-Bootscreen-Doku + codeplug-studio #768/#769/#880/#1125,
  teils operator-bestatigt).
- **KORREKTUR WRITE-SAFETY 2 (sicherheitskritisch)**: die Firmware
  macht KEIN internes RMW — jeder Write erasest seine komplette
  **256-KB-Erase-Unit** beim END-Commit, nur in derselben Session
  erneut uebertragene Bytes ueberleben (hardware-gemessen, erklaert
  den Fremd-„Passwort/Chinese-UI-Brick"). Neuer Minimal-Write-Grundsatz:
  host-seitiges RMW pro beruehrter Unit (frisch lesen VOR dem ersten
  Write-Frame, non-`0xFF`-Bytes vollstaendig aufsteigend zurueck,
  Sektor-Marker auslassen).
- Neue Regel 7 (RAM-Shadow): In-Session-Read-back ist wertlos —
  Verify erst nach Power-Cycle. Protokoll-Fakten: 240-B-Reads ok,
  Writes >16 B ungetestet, sequenzielle Reads ~116 kB/s.
- Boot-Messages-Tabelle (alle D890UV-Screens mit Trigger/Konsequenz)
  + Erase-Unit-Inventur unserer Write-Regionen inkl. der zwei fatalen
  Adjazenzen (Bitmaps↔Alarm @`0x3480000`, ZoneA/B↔OptionalSettings/
  Passwort @`0x3500000`) dokumentiert. FW-Stringpool @CDD `0x16eebc`
  (index-referenziert, uC/OS-II+Speex+USB-CDC artefakte).

## 0.30.0 – 2026-12-12
- **Phase 2b abgeschlossen — Golden-Test encode(config-CSVs)==CPS-Backup
  BESTANDEN**: neues `tools/csv2model.py` rekonstruiert das flashimg-
  Modell direkt aus den CPS-Import-CSVs (Channel/DMRZone/ScanList/
  DMRTalkGroups/DMRReceiveGroupCallList/RadioIDList) — encode ergibt
  die CPS-geschriebenen Geraetebytes byte-exakt (165.336 Bytes,
  0 Mismatches; 5 Bitverlust-Noise-Positionen, monoton 1→0, separat
  gezaehlt). Provenance-Kette geschlossen: die CPS ist fuer die Core-
  Objekte (Kanaele/Zonen/Scanlisten/RX-Gruppen/Kontakte/Radio-IDs/
  Bitmaps/VFOs) vollstaendig ersetzbar.
- **CPS-CSV→Byte-Mapping empirisch abgeleitet + dokumentiert**
  (docs/flash-layout.md): Power Low/Mid/High/Turbo→0-3, Slot→ts-1,
  Scanlist-Prio=chidx+1 (rdt: +2!), Revert „Selected"→0xFF, CTCSS
  „Off"→Index 0, Kontakt-/Scanlisten-/RX-Gruppen-Referenzen positionell,
  CPS strippt trailing Leerzeichen in Namen.
- **flashimg-Korrekturen** (semantisch, roundtrip-neutral):
  rxOnly/PTT-Prohibit = byte9 bit 0x20 (qdmr-Labels vertauscht), bit 0x04
  = CTCSS/DCS-Encode aktiv (aus Tonfeldern abgeleitet), RadioID-Record =
  BCD-Nummer @0x00 + Name @0x04 (war umgekehrt angenommen).
- Tests: test_csv2model.py (13 Tests inkl. Golden) — alle Suites gruen
  (13+19+36 Checks).

## 0.29.6 – 2026-12-12
- WiMo-Boot-Logo durch Nutzer am Geraet bestaetigt — Kette „Bytes im
  Forensik-Dump = Boot-Screen" geschlossen; Logo pixel-perfekt
  reproduzierbar gesichert (docs/protokoll.md).

## 0.29.5 – 2026-12-12
- **WiMo-Boot-Logo identifiziert und pixel-perfekt dekodiert** — der
  eigentliche Boot-Splash liegt bei **NAND 0x000000** (nicht 0x40000),
  Nutzdaten 0x0–0x9000 (36864 B): RGB565 big-endian, row-major, 128×144 px
  gespeichert, transponiert dargestellt als 144×128 px. Inhalt: IC/Chip-
  Umriss mit Anschlusspins oben+unten, „WiMo" mittig, Pin-1-Marker — das
  WiMo-Firmenlogo, exakt wie vom Nutzer beschrieben. Pixel: Schwarz/Weiss
  mit AA-Grauwerten (32 Werte) — RGB565-Graustufen, nicht 1bpp.
  Renders: wimo_logo_final.png / wimo_logo_1x.png. Fundmethode:
  Kontaktbogen der ganzen Icon-Region im Seller-Format.
- **Korrektur** (docs/protokoll.md): die 0x40000-Literals in der FW laden
  NICHT das Boot-Logo. Die Galaxie @0x3B400–0x46400 (128×176) wird auf
  dem Geraet nie angezeigt (User-bestaetigt) — Hypothese: Standby-BK-
  Picture des Seller-Pakets, deaktiviert/ungenutzt.

## 0.29.4 – 2026-12-11
- **Forensik-Image publiziert**: komplettes NAND-Image (42,7 MB) als
  Release-Asset `D890UV_forensic-nand-dump_2026-12-11_fw1.04.img` an
  Release v0.29.3 — Backup fuer uns, Referenz fuer andere. Privacy-
  Inventur vorher: keine Keys/GPS/SMS/Adressbuch-Daten; nur oeffentliche
  Daten (Rufzeichen/DMR-ID, generierter Codeplug, radioid.net-Snapshot).
- **WiMo-Boot-Bild dekodiert**: RGB565 big-endian, row-major, 128×100 px,
  25600 B @0x40000 — Weltraum/Galaxie-Grafik (Sternenfeld + cyan/te-
  Nebel + goldene Spirale), kein Text im Bitmap. Beweiskette:
  Autokorrelation delta=128 (Zeilenbreite), BE-Farbkohaerenz, FF-Grenze.
  Render export/geraet-backups/wimo_be_sharp.png. Kontrast: Stock-Paket
  ist RGB565 LE spalten-major 160×128 — verschiedene Konverter-
  Generationen.
- Seller-Region inventarisiert: eigene UI-Bitmaps (Pill-Buttons,
  ~32-px-Kacheln) + Fonts ab 0x48000 (wimo_region_tiles.png,
  wimo_ui_zoom.png).
- Manual-Erkenntnis (WiMo-gehostetes Manual): es gibt ZWEI Custom-Bilder
  — „Boot Image" (Einschaltbild) und „Standby BK Picture" (Hintergrund
  im Normalbetrieb), beide BMP via CPS hinterlegbar.

## 0.29.3 – 2026-12-11
- **Boot-Logo-Ladepfad in der Firmware lokalisiert**: Literal-Pool-
  Referenzen auf NAND `0x00040000` im Grafik-Subsystem (um 0x08146224)
  der V1.04-.CDD — die Firmware laedt den Splash genau von dort.
- **Icon-NAND-Karte komplett entschluesselt**: `.CDI`-Format geparst
  (Name NUL-terminiert + Space-Padding, dann 4× u32 {NAND-Adr, Laenge,
  CDD-Offset, Flag}); alle 32 Eintraege des Stock-Pakets dokumentiert
  (Logo, UI-Bitmaps, Fonts UNICODE_ALL_12/16, LATIN_UNICODE).
- **Pixelformat des Stock-Splashs geknackt**: RGB565 little-endian,
  spalten-major, 160×128 — Rendertest reproduziert das AnyTone-Logo
  sauber (`export/geraet-backups/logo_stock_colmaj.png`).
- **Wichtiger Geraetebefund**: unser Geraet traegt ein **komplett eigenes
  Icon-Paket des Verkäufers** (alle 32 Regionen auf Zufallsniveau
  verschieden, 3–10 %) — eigene Geometrie/Codierung. Splash-Bytes sind
  im Forensik-Dump byte-exakt gesichert; saubere Dekodierung ist offen
  (nicht zlib, kein BMP — vermutlich RLE/proprietaer), aber fuer die
  Erhaltung irrelevant. Konsequenz dokumentiert: Stock-Offsets niemals
  als Schreibziele annehmen.

## 0.29.2 – 2026-12-11
- **NEU: `tools/forensic_dump.py` — forensisches Gesamt-Image der NAND**
  (reine Read-Session, nicht-destruktiv). Komplette Kartierung des
  logischen Raums 0x0–0x20000000: 1-MB-Grobscan, 64-KB-Verfeinerung,
  Dense-Read aller Datenbloecke, Muster-Proofs + Aliasing-Check.
  Ergebnis: 42,7 MB in 377 s, 284 Datenbloecke, null Fehler.
- **Boot-Logo gesichert**: Geraet @0x40000 enthaelt echte Bitmap-Daten,
  abweichend vom Stock-`anytone.bin` = das Verkäufer-Logo ist jetzt im
  Forensik-Image erfasst (Datei gitignored, persoenliche Daten).
- **Aliasing byte-bewiesen**: alle 367 „55 55…"-Proof-Bloecke im hohen
  Raum teilen einen SHA-256 — keine echten eigenen Inhalte dort.
- **Hardware-Architektur dokumentiert** (FCC-interne Fotos + Datenblatt):
  STM32U575 MCU, **Kioxia TC58CVG2S0H = 512 MB SPI-NAND** (logischer
  Raum = exakt die NAND: Codeplug + Fonts/Icons/Logo + Sprachaufzeich-
  nungen), SCT3288QD DMR-Basisband, 2× WX4818N RF, CC1167Q GPS,
  JL BP2K240 BT. Konsequenz: NAND-Bad-Block-Liste existiert; ihr Verlust
  triggert „Checking Flash" = **Total-Erase inkl. Kalibrierung** —
  der Forensik-Dump ist die Versicherung.
- Korrektur einer Erstannahme in WRITE-SAFETY Punkt 6: Grafikspeicher
  ist **derselbe NAND-Chip** (nicht separat), aber in Regionen, die nie
  adressiert werden — Schutzargument bleibt, jetzt mit Backup dahinter.
- Recherche-Ertrag: F4NJU-Emulatorprojekt (STM32U575, trace-getrieben),
  MM9PDY-Modded-Firmware (nur V1.05 — nicht fuer uns), wouxun.us-Hinweis
  zu den zwei Toshiba-Flash-Varianten (erklaert FW 1.03→1.04).

## 0.29.1 – 2026-12-11
- **Doku: Vendor-Paket `Downloads/D890UV_V1.04` gesichtet und ausgewertet.**
- **Boot-Logo (Verkäufer-Logo) — Erhalt strukturell garantiert + wie es
  funktioniert** (neuer WRITE-SAFETY-Punkt 6 in protokoll.md): Startlogo/
  UI-Bitmaps/Fonts liegen in einem separaten Grafikspeicher, beschreibbar
  nur im dedizierten UPDATE-MODE (PTT+PF2) via „Firmware and Icon Update"
  mit `.spi`-Paketen. Normale CPS-Sessions und unsere Pipeline adressieren
  diesen Speicher nie. Icon-Paketformat (.spi/.CDI/.CDD) analysiert und
  dokumentiert: zwei Startlogo-Slots („Anytone Start up"/„Welcome Start
  up"), Icon-Version V1.01.
- `docs/versionen.md`: echte Vendor-Changelogs fuer 1.03/1.04 aus der
  beigelegten PDF (u. a. erklaert 1.03-Fix „CPS can't show scan list
  correctly when read a big scan list" unseren ScanList.CSV-Crash).
- Inventar des Pakets: CPS-Setup 1.04 (= unsere Version), FW 1.04
  (2026-03-05/07), NR-Board V112, BT 1024, SCT3288-Basiband-Updater,
  STM-VCP-Treiber, Handbuecher, JSON→CSV-Konverter (Vendor-Pendant zu
  unserem radioid.net-Pfad — wir machen die Konversion in Python).

## 0.29.0 – 2026-12-11
- **NEU: `tools/flashimg.py` — Codec logisches Modell ↔ Flash-Bytes**
  (Phase 1+2a des CPS-Ersatzes). Decoder parst alle Objekt-Regionen eines
  Backups (798 Kanaele, 46 Zonen, 12 Scanlisten, 41 RX-Gruppen, 43
  TG-Kontakte, Radio-IDs, VFO A/B, Bitmaps), Encoder reproduziert sie.
- **Golden-Test bewiesen (offline, ohne Geraet):** `encode(decode(Backup))`
  reproduziert die CPS-geschriebenen Geraetebytes **byte-exakt** —
  165.336 Bytes verglichen, 0 Mismatches, nur 4 tolerierte NOR-Flash-
  Restbits in FF-Padding (CPS-Artefakte). Zusaetzlich Scratch-Encoding
  (encode ohne Template) = CPS-Bytes, d. h. Defaults/Padding exakt.
- Neu entschluesselt/verifiziert: Frequenz-BCD byteweise (`47 64 25 00` =
  476,425 MHz); TX-Offset-Semantik inkl. CPS-Simplex-Quirk (RX-Kopie im
  Offset-Feld); Kanal-Bitmap-Bits 4000/4001 = VFO A/B; Scanlisten-Padding
  (Slots 50–79 = Werksmuell 0x0000); RX-Gruppen = u32le-Member @0x00 +
  Name @0x100; Zonenname zero-padded @0x00–0x20 + FF-Tail; CPS-Default-
  Konstanten im Kanalrecord (0x10/0x34/0x3f/0x66/0x6b).
- **Brick-Guards als Code:** B1 (digitaler Kanal ohne Kontakt-Index) und
  B2 (Kanaele ohne Zonen) werfen im Encoder; Regressionstests vorhanden.
- **NEU: `tools/test_flashimg.py`** — 19 Tests (13 synthetisch immer,
  4 Golden gegen das CPS-geschriebene Backup, skippen wenn nicht vorhanden).
- **NEU: `docs/flash-layout.md`** — Feld-fuer-Feld-Doku mit Quelle +
  Verifikationsstatus ([HW]/[GOLDEN]/[qd]/[cs]).
- Quelle der Feldoffsets: ranzbak/qdmr `d890uv-support`, codeplug-studio;
  jede Feldinterpretation gegen unser Geraete-Backup verifiziert.
- Kein Schreibzugriff auf das Geraet in dieser Phase — rein offline.

## 0.28.0 – 2026-12-11
- **NEU: `anytone_proto.py contacts-write` — Anrufer-ID-Datenbank wird
  komplett CPS-frei direkt aufs Geraet geschrieben** (Python, Linux-tauglich).
  Hintergrund (HW-Experiment): Die CPS 1.04 importiert
  `DMRDigitalContactList.CSV` zwar („Import Complete!", `.rdt` waechst um
  die obfuskierte Sektion), laedt die Kontakte aber beim Oeffnen nicht
  zurueck und schreibt eine **leere** Bank (Meta count=0, auf dem Geraet
  verifiziert). Das Write-Objects-Formular bietet nur NXDN-Kontakte an.
  - Format aus codeplug-studio (`memory-layout.md`/`digital-contacts.md`,
    gegen echte V1.05-Firmware im Emulator verifiziert): Meta @0x07000000,
    Order @0x07080000 (Block-Hop 0x3e800/0x80000), Data @0x07900000
    (Block-Hop 0x30d40/0x80000); Records = 6-B-Header (type/alert/BCD-ID)
    + sechs 00 00-terminierte UTF-16LE-Strings (name/city/callsign/state/
    country/remark mit Caps 16/15/8/16/16/16); BCD-as-hex (2622581 →
    `02 62 25 81`, auf unserem Geraet bestaetigt); Order-Key = BCD-BE×2.
  - Ablauf: packen → 16-B-Frames aufsteigend (nie Sektor-Marker) →
    END/Reboot → **20-s-Zwangspause** (Geraet kopiert intern, Display zeigt
    Fortschritt — darf nicht gestoert werden) → Re-Connect → vollstaendige
    Cross-Session-Verifikation (Meta+Order+Data byte-exakt).
  - `contacts-info` zeigt count/end + ersten Eintrag des Geraets.
  - Offline-Tests: BCD, Record-Komposition, Hop-Mapping, Pack-Sortierung/
    Dedup/Padding/Meta-Endadresse, Sektor-Marker-Freiheit, Order-Roundtrip.
- **Bugfix: `1.LST` wurde mit verdoppeltem CR geschrieben** (`\r\r\n`) —
  `write_text()` im Windows-Textmodus übersetzte das explizite `\r\n`.
  CPS lehnte die Liste mit `ImportFromFileListError` ab. Jetzt als Bytes
  geschrieben. Damit **funktioniert der „Import From File List" in CPS
  1.04** — die bisherige Doku-Behauptung „defekt" war falsch und wurde in
  README/tools-README/00-ANLEITUNG (Generator-Text) korrigiert.
- Doku: `docs/protokoll.md` hat jetzt das komplette ID-Bank-Layout;
  CPS-Fallen-Liste aktualisiert (ScanList-Crash bleibt; Kontaktbank
  via CPS unmöglich; LST-CRLF-Anforderung).

## 0.27.0 – 2026-12-11
- **NEU: DMR-ID-Datenbank für die Anruferanzeige** (`dmr_id_db` in beiden
  Configs). `build` lädt radioid.net `users.json` (Cache in
  `export/<preset>/.radioid-users.json`, TTL 7 Tage), filtert per
  Länderliste (DL+AT+CH+NZ) und schreibt `DMRDigitalContactList.CSV`
  (24.802 Einträge von max. 500.000 laut Vendor). Spalten exakt im
  CPS-Format; eigene ID verifiziert vorhanden.
- **Datenschutz-Umsetzung:** die CSV enthält personenbezogene Daten
  Dritter → sie existiert nur im gitignorierten `export/`; im Repo steht
  ausschließlich der Länderfilter. Hinweis in Config + README.
- **Import-Set `1.LST` wird jetzt generiert** (vorher manuell kuratiert):
  Werks-Indizes aus der Factory-`1.LST`, Reihenfolge wie das bewährte
  Set, ScanList.CSV weiterhin ausgenommen (CPS-Import crasht).
  Neu: Eintrag `15,"DMRDigitalContactList.CSV"` (13 Dateien).
- Schema: `dmr_id_db`-Block ergänzt (`additionalProperties: false`
  würde die Config sonst invalidieren).

## 0.26.0 – 2026-12-11
- **Zonennamen mit Ort** (Nutzerwunsch): DMR-Zonen heißen jetzt
  `<CALL> <ORT>` statt nur `<CALL>` — z. B. `ZL2JA WHANGANUI`,
  `ZL1TPD TAURANGA`; Heimat-Zonen `<CALL>-DL <ORT>` (`ZL2AB-DL NEW PLY`).
  Budget 16 Zeichen (CPS-Feld), Ort wird gekürzt; Locator-Anhänge im
  `city`-Feld („Hamilton RF72pe") werden vorher entfernt. Analog-Kanal-
  namen trugen den Ort bereits.
- **Kanalnamen in `-DL`-Zonen** bleiben kompakt (`ZL2JA-DL-530`) —
  werden aus Rufzeichen+Suffix gebaut, nicht aus dem Zonennamen
  (sonst würde die TG-Nummer im 16-Zeichen-Feld abgeschnitten).
- **RX-Gruppen** heißen jetzt `RX <CALL>` (statt `RX <zone>`) — kurz
  und eindeutig, unabhängig von Ort-Kürzung.
- Verhalten bei Mehrfach-Rufzeichen unverändert korrekt: gleicher Call
  + gleicher Ort mergen in eine Zone (ZL1OZ 438.625+439.650 →
  29 Kanäle), verschiedene Orte bleiben getrennt (ZL2WA Wellington /
  Porirua).
- `mkprint.py`: `-DL`-Zonenliste in der PDF nutzt dieselbe Namenslogik
  (inkl. `re`-Import-Fix); PDF regeneriert, Liste verifiziert.
- Neu-Build NZ: 46 Zonen (inkl. PISTAR/PISTAR-DL), 12 Scanlisten
  unverändert befüllt.

## 0.25.1 – 2026-12-11
- **Echte GitHub-Releases nachträglich angelegt** (gh-CLI 2.106.1,
  authentifiziert als Wlanfr3ak): v0.18.1 bis v0.25.0 — jeweils Titel
  `DL9FHX-Anytone-D890UV-Codeplug X.Y.Z` und Text `## Aenderungen
  gegenueber <vorherige>` (ASCII ohne Umlaute, Changelog-Verweis) gemäß
  Pflichtregel 3. v0.10.3 hatte bereits ein eigenes Release (unverändert).
- AGENTS.md Regel 3: konkreter `gh release create`-Befehl dokumentiert.

## 0.25.0 – 2026-12-11
- **Datensparsamkeit umgesetzt** (User-Entscheidung): persönliche Daten
  (DMR-ID `radio_ids[].id`, Rufzeichen `radio_ids[].name` +
  `aprs.callsign`, `aprs.comment`) sind in den committeten Configs
  jetzt **Platzhalter** (`env:DMR_ID`, `env:CALLSIGN`, `env:APRS_COMMENT`).
  Fremde Nutzer müssen eigene Werte eintragen — Copy-paste-Betrieb mit
  fremder Identität ist ausgeschlossen.
- **`env:`-Auflösung im Generator** (`cpsgen.py`): `load_config()`
  ersetzt rekursiv `env:KEY`-Strings aus Umgebungsvariablen oder der
  gitignorierten `.env` (einfacher KEY=VALUE-Parser, **keine** neue
  Dependency — Regel 4). Numerische Werte werden zu `int` (DMR-IDs).
  Fehlende Keys → Abbruch mit klarer Meldung inkl. Pfad im Config-Baum.
  Verifiziert: Positivtest liefert echte Werte, Negativtest bricht
  korrekt ab.
- **`mkprint.py`** nutzt denselben Resolver (importiert aus cpsgen).
- **`.env.example`** als committete Vorlage; `.env` in `.gitignore`.
- README (Installation) + AGENTS.md Regel 5 dokumentieren den
  Mechanismus; Hinweis, dass die echten Werte in der Git-History
  verbleiben (keine Rewrite).
- gh-CLI 2.106.1 installiert (Vorbereitung echte GitHub-Releases
  gemäß Pflichtregel 3).

## 0.24.2 – 2026-12-11
- **Pflichtregeln aus der User-Standard-AGENTS** (mixed-scripts) übernommen
  und auf das Projekt adaptiert:
  - Regel 3 erweitert: GitHub-Release-Format spezifiziert
    (`$projektname X.Y.Z`, Text `## Aenderungen gegenueber <vorherige>`,
    ASCII ohne Umlaute, Verweis auf Changelog; Tag auf Versions-Commit).
  - **Neu Regel 4:** keine neuen externen Abhängigkeiten ohne Freigabe;
    freigegebene Dependencies vollständig in requirements + README.
  - **Neu Regel 5:** Geheimnisse nie committen (`.env`/`env:VAR`),
    sensible Inhalte in `.gitignore`, Datensparsamkeit — mit
    dokumentiertem Bestand (DMR-ID in Config, Rufzeichen im Repo-Namen).

## 0.24.1 – 2026-12-11
- **README + Releases nachgezogen** (Nutzerhinweis: beide waren seit v0.10.x
  verwaist):
  - `README.md` komplett überarbeitet auf den aktuellen Projektstand:
    Bandsperre/Mode-0, CPS-Automatisierung (`cps_auto.py`), Druck-PDF
    (`mkprint.py`), direkter Gerätezugriff ohne CPS (`anytone_proto.py`
    inkl. Sicherheitsregeln), `dmr_channels_home`/Hotspot, Verzeichnis-
    und Workflow-Abschnitte aktualisiert (drei Pfade: automatisierte
    CPS-Pipeline / direkt ohne CPS / manuell).
  - **Neue Pflichtregel 3 in `AGENTS.md`**: README wird bei Feature-/
    Workflow-Änderungen im selben Commit mitgepflegt; bei jedem
    Version-Bump wird ein annotierter Git-Tag `vX.Y.Z` gesetzt und
    gepusht (erscheint auf GitHub unter Releases).
  - **Nachträgliche annotierte Tags** für alle Versionen seit v0.18.1
    auf die jeweiligen Versions-Commits gesetzt und gepusht —
    die GitHub-Release-Liste ist jetzt vollständig.

## 0.24.0 – 2026-12-11
- **PDF: neue Sektion „DMR-Talkgroups im Codeplug"** (Nutzerwunsch,
  eigene Seite am Ende) — drei getrennte Tabellen mit TG-Nr/Name/Slot:
  1. **BrandMeister NZ** (`dmr_channels`: TS1 nationale/globale TGs +
     XLX-Bridges, TS2 lokale/regionale) — pro BM-Relais als Kanaele,
     dynamisch aufmachbar
  2. **BrandMeister Deutschland** (`dmr_channels_home`: 15 DL/SH-TGs auf
     TS1) — inkl. Liste der 11 `-DL`-Zonen (ZL1AFZ/ZL1CNM/ZL1CZ/ZL1OZ/
     ZL1TPD/ZL2AB/ZL2AUS/ZL2KB/ZL2KJB/ZL2WB/ZL2WL) + Hinweis auf
     PISTAR-DL (Superset: + TG265112 Notfunk, TG263112/3 HiOrg/Wetter,
     TG9112 EMCOM-EU, TAC1–4)
  3. **ZL-TRBO NZ** (`dmr_channels_by_network`: TS1 TG1/13/8/UAE1/2,
     TS2 TG530/9/5) — statisch provisioniert, mit Liste der 10 TRBO-
     Relais im Plug (inkl. ZL2JA Wanganui)
- Konsistenz gegen Geraet-Backup verifiziert: 12 `-DL`-Zonen auf dem
  Geraet = 11 BM-Relais-Zonen + PISTAR-DL (Hotspot) — kein Drift.
- TG-Nummern werden aus `contacts[]` aufgeloest (nicht hardcodiert).

## 0.23.2 – 2026-12-11
- **Write-Pfad end-to-end auf Hardware validiert** — ungeplant, aber im
  bestmoglichen Versuchsaufbau: ein als Dry-Run gedachter Lauf stellte
  sich als **echter** Restore des soeben gezogenen Backups heraus
  (byte-identisch zum Geraetezustand = No-op). Alle 22.892 Bloecke
  (357,7 KB) geschrieben, END+Reboot, **Cross-Session-Verify:
  0 Mismatches**. Damit ist belegt: Write-Frames → Commit-Walk →
  Re-Enumeration → Verify funktionieren auf unserer FW 1.04 komplett.
- **Sicherheitskritischer CLI-Bug gefixt**: `opts` enthaelt Optionsnamen
  ohne `--`, aber die Checks prueften `'--dry-run'`/`'--force'` — nie
  wahr. Folge: `--dry-run` waere immer ein **echter** Write gewesen;
  `--force` waere nie erkannt worden. Parsing in `parse_cli()`
  extrahiert + Regressionstests. Erneuter echter Dry-Run nach dem Fix:
  korrekt (kein Backup, keine Writes, keine Reboot-Verifikation).
- Tests: **40/40 PASS**.

## 0.23.1 – 2026-12-11
- **Hardware-Verifikation PASS**: erstes Vollbackup gegen das echte Geraet
  (`export/geraet-backups/2026-12-11_erstes-hw-backup.img`, 1.512.142 B,
  918 Segmente in 20 s — 0xf0-Read-Negotiation funktioniert auf Hardware).
  `info`: `D890UV vV100, bands=0x00` — Revision in der Write-Whitelist,
  Band-Byte 0 = Mode 0 bestaetigt. Bitmap: 798 Kanaele, 43 Kontakte,
  45 Zonen, 12 Scanlisten, 41 RX-Gruppen = geflashter v0.20.0-Stand.
  Aus dem Image dekodiert verifiziert: alle 12 injizierten Scanlisten
  (Namen+Memberzahlen), alle 12 `-DL`-Zonen, Kanaele, LocalInfo
  (Stun/Kill gesund, Band-Code 0, Serial lesbar). Vital-Hashes stabil
  ueber zwei Laeufe. FW-1.04-Spezifikum: vital-tune-b liefert eigene
  Bytes statt der V1.05-LocalInfo-Umlenkung.
- Fix: `backup()` legt das Ausgabeverzeichnis jetzt selbst an
  (FileNotFoundError beim ersten Lauf).
- Doku: Verifikationsstand in `docs/protokoll.md`, Offenes/abgeschlossen
  in `docs/versionen.md` aktualisiert.

## 0.23.0 – 2026-12-11
- **Internet-Recherche ausgewertet** (Nutzerauftrag „Backups/Codeplugs/
  Versionen ueberblicken"): neue Doku **`docs/versionen.md`** — drei
  Versions-Namespaces (FW-Revision V100/V101/V102 vs. FW-Release 1.03–
  1.06c vs. .rdt-Dateiformat V1220/V123x/V1320), FW-Changelog-Tabelle,
  **authoritative Band-Code-Tabelle 0–18** (LocalInfo+0x03; Ident-Byte 8;
  TX-Enforcement an PTT), Drittprojekte (qdmr-Fork, **codeplug-studio**
  mit Emulator-Laeufen der echten V1.05-Firmware, dmr-tools v1.05-Map,
  AesApp WebCPS, MM9PDY-Mod), oeffentliche Referenz-Codeplugs und eine
  **Risikomatrix** („was kann schiefgehen" → Schutz). Projekt-Constraint
  dokumentiert: Geraet bleibt auf FW 1.04 (Verkaeufer-Absprache).
- **Kritischer Fix in anytone_proto.py: Cross-Session-Verify.** Die
  Forschung (codeplug-studio flash-sectors/protocol) belegt: ein `R` nach
  dem ersten `W` in derselben PROGRAM-Session verhindert die Unit-
  Markierung; ein `R` als letzter Befehl vor END laesst END den Commit-
  Walk komplett ueberspringen — Writes werden nie committed. Zudem liefern
  In-Session-Reads FLASH (Pre-Write-Bytes) — Readback-Verify waere per
  Konstruktion ungueltig. `write`/`restore` schreiben jetzt, senden
  END+Reboot, warten auf USB-Re-Enumeration (~20+ s Boot) und verifizieren
  in einer **neuen** Session (`reconnect()`).
- **Read-Negotiation bis 0xf0 (240 B/Frame)**: Probe gegen 16-B-Baseline
  am LocalInfo-Start beim Connect, Fallback 0x10 bei jedem Fehler
  (codeplug-studio #793). Backup ~4–5× schneller (~2–3 s je 256-KiB-Unit).
  Write bleibt hart bei 16 B (breitere Write-Frames desynchronisieren das
  Geraet — Hardware-belegt); Writes lock-step, nie pipelined.
- **Vital-Backup eingebaut** (codeplug-studio #1288-Konzept): die vier
  Vital-Units `0x04F00000/0x04F40000/0x04F80000/0x04FC0000`
  (werksindividuelle RF-**Kalibrierung** + **LocalInfo**/Serial/Band-Code/
  Stun-Kill — unwiederbringlich bei Verlust) werden in jedem Backup
  **zweimal gelesen und verglichen** (instabiler Read = harter Fehler,
  kein Backup). `restore()` ueberspringt Vital-Segmente hart — sie werden
  NIEMALS geschrieben.
- **Stun/Kill-Guard**: ist LocalInfo +0x00/+0x01 non-zero, wird die Session
  ohne END beendet (`abandon()`) — END wuerde das Flag loeschen und
  LocalInfo erasen/rewriten; Nutzer power-cyclet. Exit-Code 2.
- **Backup-Abdeckung erweitert**: NXDN-Settings (`0x04B00000`), NXDN-RX-
  Gruppen (`0x04B80000`+Bitmap), NXDN-Listenkopf (`0x18000000`) — die CPS
  liest dieselben Regionen.
- Doku: `docs/protokoll.md` um „Session-Semantik" (END-Commit-Walk, A/B-
  Haelften, R-nach-W-Hazard, In-Session-Read-Verbot), Baudrate-ohne-Belang
  (nativer CDC), USB-Framing/2-KiB-Ring und die neuen Safety-Regeln
  erweitert; `docs/bandsperre.md` Nachtrag mit Verweis auf die
  authoritative Band-Tabelle.
- Tests: **36/36 PASS** (neu: Negotiation+Fallback, variable Read-Groessen,
  Vital-Skip, Vital-Doppelread-Mismatch, Stun/Kill).
- Quelle der neuen Fakten: `C:\Users\fabia\cps-studio-ref` (Clone von
  pskillen/codeplug-studio, docs/reference/radios/anytone/at-d890uv/).

## 0.22.0 – 2026-12-11
- **Good-Practice-Regel fest in anytone_proto.py eingebaut** (Nutzer-
  Vorgabe „nie etwas kaputt machen"): vor JEDEM schreibenden Zugriff
  (`write`/`restore`, nicht bei `--dry-run`) laeuft automatisch
  1. ein **Pflicht-Vollbackup** — automatisch benannt
     `export/geraet-backups/YYYY-MM-DD_HHMMSS_D890UV_<fw>_pre-write|pre-restore.img`
     (export/ ist gitignored),
  2. die **Referenz-Gegenpruefung** bei restore: frisches Backup
     (= exakter Geraetezustand) wird gegen das Ziel-Image byteweise
     gediffed und die Differenzen VOR dem Schreiben ausgegeben,
  3. die **Re-Read-Verifikation** nach dem Schreiben: jeder Block wird
     erneut gelesen und mit den Solldaten verglichen; Mismatch =
     Fehlercode + Backup-Hinweis. Sektor-Tail-Bloecke werden in allen
     Pfaden konsistent uebersprungen.
- Neue Helfer: `auto_backup`, `diff_report`, `verify_ranges`,
  `image_addr_map`; Selbsttest erweitert (26/26 PASS, u. a. Name-
  Schema, Image-Validitaet, Mismatch-Erkennung).
- `docs/protokoll.md`: Abschnitt „Good-Practice-Regel" dokumentiert.

## 0.21.1 – 2026-12-11
- **Firmware-Guard fuer anytone_proto.py**: Write-Pfade (`write`,
  `restore`) verweigern jetzt hart auf unverifizierten Firmware-
  Revisionen — `KNOWN_WRITE_FW = {"V100"}` (die einzige Revision, gegen
  die die Memory-Map vermessen ist), `--force` als dokumentierter
  Notausgang. Hintergrund: CPS-Gate `Mod_DV13_Load_File.bas:845`
  akzeptiert V100/V101/V102, aber nur V100 ist verifiziert; ein Write
  mit umgebauter Map (kuenftige FW) kann die Config zerstoeren.
  Read-only-Pfade (info/read/backup) bleiben firmware-unschaedlich und
  laufen ohne Guard.
- **Namespace-Klarstellung** in docs/protokoll.md + ghidra-re.md:
  Firmware-Revision (V100/V101/V102, Geraet) vs. Dateiformat-Versionen
  (V12xx/V13xx, .rdt) — zwei verschiedene Dinge.
- Mock-Serial im Selbsttest meldet jetzt realistisch `V100`; 3 neue
  Guard-Checks (21/21 PASS).

## 0.21.0 – 2026-12-11
- **NEU: `tools/anytone_proto.py` — kompletter Geraete-Zugriff ohne CPS,
  rein Python + pyserial, Linux/macOS/Windows.** Grundlage: qdmr-Fork
  `ranzbak/qdmr` Branch `d890uv-support` (D890UV-Support, auf Hardware
  verifiziert; als Referenz geklont unter `~/qdmr-ref`, nicht im Repo).
  - Wire-Protokoll implementiert: PROGRAM-Handshake (`QX\x06`),
    Identify (`I`+model+bands+version), 16B-Read/Write-Frames mit
    Adressen big-endian + Summen-Checksum + ACK 0x06, END/Reboot.
    Serial: 115200 8N1, VID:PID 0483:5740 (STM32-VCP), Port-Auto-Detect.
  - Kommandos: `info`, `backup` (bitmap-getriebener Voll-Dump in
    D890IMG1-Image mit SHA256-Manifest), `restore` (sortiert zurueck,
    `--dry-run`), `read`, `write --force`, `segments`.
  - **Write-Safety eingebaut** (aus D890UV-PORT-PLAN.md, auf Hardware
    belegt): Writes auf die Sektor-Management-Bloecke +0x3fbf0/+0x3fff0
    jeder 0x40000-Erase-Unit werden hart verweigert — sie lassen das
    Geraet werksruecksetzen. Sparse Writes sind sicher (Firmware macht
    RMW intern; CPS-Capture: max. 0,02 % Unit-Fuellung).
  - Bitmap-Semantiken: Kontakt-Bitmap INVERTIERT (gesetzt=frei),
    SMS-Bytemap invertiert byteweise; Scanlisten nur Slots 0–99 valide.
- **NEU: `tools/test_anytone_proto.py`** — Offline-Selbsttest mit
  Mock-Serial: 18/18 PASS (Frames, Checksummen, invertierte Bitmaps,
  Segmentplan-Sortierung+Alignment, Image-Roundtrip, Tail-Guard).
  Hardware-Verifikation (info/backup/Diff) ist der naechste Schritt,
  sobald das Geraet eingeschaltet ist.
- **NEU: `docs/protokoll.md`** — vollstaendige Doku: Frame-Protokoll,
  Memory-Map (alle Regionen/Strides/Bitmaps), Write-Safety-Regeln,
  Image-Format, Linux-Hinweise, Verifikationsstand.
- **`docs/ghidra-re.md` aktualisiert**: Versionscheck-Funktionen
  praedikat-exakt aus dem Ghidra-Log extrahiert — `FUN_0090d870`
  akzeptiert V1220/V1230/V1231–V1260/V1320, `FUN_009185d0`
  V1220/V1230/V1231–V1261/V1320 (Pflicht fuer eigenen .rdt-Writer:
  V1320 @0 + Trailer). Serializer `FUN_00751630` bestaetigt als
  ASCII-zentrischer Save-Pfad (V1320 x3). Kreuzreferenzen: der qdmr-
  Fork verifizierte die Geraete-Adressen gegen CPS-`ModComm.bas`-Gates
  (5Tone 0x0092f022, 2Tone 0x0092f020, OneKey 0x0092f030, Alarm
  0x0092f024). Verbleibendes Ghidra-Ziel: `FUN_00751630` voll mappen
  fuer rein-pythonischen .rdt-Writer (CPS komplett umgehen).
- **`tools/README.md`**: Abschnitt anytone_proto.py + Test.
- pyserial als neue Dependency (pip install pyserial).

## 0.20.0 – 2026-12-11
- **„Nachhause funken": DL/SH-Zonen auf NZ-BM-Relais** – neue Config-
  Option `dmr_channels_home` (in `codeplug-nz.yaml`): jedes BrandMeister-
  DMR-Relais bekommt eine Extra-Zone `<CALL>-DL` mit 15 DL/SH-TGs auf
  TS1 (TG262 DL, TG2622 HH-SH, TG26220 GrHH, TG26222/28/29 OH/SH,
  TG26224-26, TG26237 Nordsee, TG26201 Marine, TG91/92, TG9, TG8).
  Moeglich, weil BM-Relais TGs dynamisch aufmachen; auf ZL-TRBO NICHT
  (statisch provisioniert) -> TRBO-Zonen bleiben ohne DL-Ableger.
  DL-Zonen landen nicht in Scanlisten (gezieltes QSO, kein Scan).
- **codeplug-nz.yaml wiederhergestellt**: Datei war versehentlich durch
  einen Pfad-String ueberschrieben und in diesem Zustand committet
  worden; Wiederherstellung aus Devin Local-History (`hPQk.yaml`,
  Stand v0.12.0). ZL-TRBO-Kontakte + `dmr_channels_by_network` aus
  v0.19.0 nachgezogen.
- **Neu-Build NZ**: Fetch jetzt 388 Kandidaten (+44 DMR via radioid.net,
  u. a. **ZL2JA Whanganui 439.2375 MHz in 0.3 km** Entfernung!).
  Build: 800 Kanaele, 45 Zonen (12 x `-DL`), 12 Scanlisten,
  Limits analog 60 / DMR 30 (naechste zuerst).

## 0.19.0 – 2026-12-11
- **radioid.net als zweite DMR-Quelle angebunden** (`fetch_radioid` in
  `cpsgen.py`). Grund: Die DARC-Relaisliste ist meldebasiert und kennt das
  neuseelaendische **ZL-TRBO-Netz** (DMR-MARC/cBridge, kein BrandMeister)
  komplett nicht – dadurch fehlte u. a. **ZL2JA Whanganui 439.2375 MHz
  (-5 MHz, CC1)**, seit 3.1.2024 der DMR-Nachfolger des National-System-
  Relais in Wanganui. radioid.net listet 20 ZL-TRBO-Relais im Geraeteband
  (plus weitere BM/FreeDMR/DMRplus-Relais, die der DARC-Liste fehlen,
  z. B. ZL1OZ Waitarere Beach).
  - Filter: `country` per dxcc-Mapping, `status=ACTIVE`, nur 2m/70cm
    (927-MHz-TRBO- und HF-Links fallen raus), reine D-STAR-Systeme werden
    verworfen. `offset` -> TX-Frequenz.
  - Dedup ueber (Rufzeichen, Frequenz) gegen die DARC-Ergebnisse.
  - rptrs.json hat **keine Koordinaten** -> Staedte werden per Nominatim
    geokodiert (neuer Cache `export/.geocache.json`, max. 1 Request/s).
    Bei DE-Regionen mit `bundesland` werden Eintraege anderer Bundeslaender
    vorab verworfen (sonst wuerden landesweit hunderte Orte geokodiert).
    Nicht lokalisierbare Eintraege erscheinen mit „Position unbekannt".
  - Netzwerk-Normalisierung (`norm_network`): ZL-TRBO, BrandMeister,
    DMRplus (inkl. „DMR-plus"), FreeDMR, DMR-MARC; wird in der Maske
    angezeigt. DARC-Eintraege bekommen ihr Netz aus BM#/DM# im Node-Feld.
  - Quelle: radioid.net/static/rptrs.json + zl2ja.org.nz/repeaters +
    arec.site/arec-dmr-network (TS-/TG-Belegung).
- **Neues Config-Profil `dmr_channels_by_network`** (Vorrang vor
  `dmr_channels_by_region`) mit ZL-TRBO-Belegung: TS1 = TG1 WW-Calling,
  TG13 WWE, TG8 ZK (AREC), TG113/123 UAE1/2; TS2 = TG530 ZL-national,
  TG9 LCL, TG5 VK/ZL. Hintergrund: ZL-TRBO ist ein MARC/cBridge-Netz mit
  **statisch provisionierten** TGs – kein dynamisches Aufmachen wie bei
  BrandMeister; die BM-orientierten NZ-Profile waeren auf TRBO-Relais
  funktionslos. Neue Kontakte: TG1, TG13, TG113, TG123, TG119, TG129, TG5.
- **Scanlisten je Region+Netz getrennt** (z. B. `NZ-NORD TRBO SC` vs.
  `NZ-NORD BM SC` vs. `NZ-NORD FDMR SC`), damit beim Scannen keine Netze
  gemischt werden. Damit steigt die Scanlisten-Anzahl im Testexport auf
  24 (alle <= 15 Zeichen; Injection via `rdt_scanlist.py` unveraendert).
  Jede Zone bleibt weiterhin einzeln je Relais (Zonenname = Rufzeichen,
  z. B. Zone `ZL2JA` mit Kanaelen `ZL2JA-530` (TS2), `ZL2JA-1`, `ZL2JA-13`
  (TS1) usw.).
- **Pi-Star-Hotspot konfiguriert** (`hotspot:` in codeplug.yaml):
  Simplex 438.800 MHz, CC1, TS2, Low Power, eigene Zone `PISTAR` mit
  DL-Heimat-TGs (TG262, TG91, TG92, TG2622, TG26200) + ZL-lokal
  (TG530, TG5302) – der dynamische Weg nach DL, da ZL-TRBO keinen
  BrandMeister-Anschluss hat.
- **Maske:** DMR-Spalte zeigt jetzt CC + Netzwerk (+ BM#-Master) statt
  des statischen TS-Hinweises; die radioid-TS-Belegung steht im Info-Feld.
- **Schema nachgezogen** (`config/schema/codeplug.schema.json`):
  `dmr_channels`, `dmr_channels_by_region`, `radiosonde` und neu
  `dmr_channels_by_network` ergaenzt – die ersten drei fehlten bislang
  komplett (bei `additionalProperties: false` waere die Config streng
  genommen invalid gewesen). Zusaetzlich duerfen leere YAML-Bloecke
  (`channels`, `zones`, `scan_lists` usw.) jetzt `null` sein –
  die Config validiert erstmals komplett gegen das Schema.
- **Doku:** `docs/datenquellen.md` (radioid-Verarbeitung, Datenkonflikt
  ZL2KB DARC=BM vs. radioid=ZL-TRBO), `docs/schema/codeplug-config.md`
  (neue Bloecke), README (Features + Datenquellen).
- Verifikation: `fetch` (683 Kandidaten, +39/+38/+12 radioid-Eintraege je
  Region) und `build` laufen fehlerfrei; Zone ZL2JA, PISTAR-Zone,
  Scanlisten-Split und Namenslaengen im Export geprueft. (Lokaler Test mit
  Header-only-Werksvorlagen, da `Factory Config/` nicht im Repo liegt.)

## 0.18.1 – 2026-12-11
- **mkprint.py verfeinert**: Relais-Marker jetzt **nummeriert**
  (Nr. auf Karte = `#`-Spalte in den Tabellen; analog 1–103,
  DMR 104–112). Ueberlappende Nummern werden per Kraft-Entzerrung
  im Pixelraum auseinandergeschoben, mit duenner Linie zur echten
  Position (km-Genauigkeit auf der Karte zweitrangig).
  Karte auf die **Nordinsel eingegrenzt** und hochkant gerendert
  (1000x1420, passt zur Inselform; Suedinsel-Relais bleiben in
  den Tabellen). Seite 1 kombiniert: links Mini-Tabelle
  „Die naechsten Relais ab Whanganui" (22 Eintraege), rechts
  die Karte – danach laufen alle Volltabellen; PDF 9 Seiten.

## 0.18.0 – 2026-12-11
- **Neu `tools/mkprint.py`**: Druckfertige PDF-Uebersicht des
  NZ-Codeplugs (`export/codeplug-nz/print/codeplug-uebersicht.pdf`,
  A4-Querformat, ~10 Seiten). Enthaelt:
  - OSM/Leaflet-Karte mit allen Analog- und DMR-Relais-Standorten
    plus Whanganui (Home QTH, RF70) als Referenzpunkt
  - Tabellen je Dienst, sortiert nach **Luftlinien-Entfernung ab
    Whanganui** (km): 103 analoge + 9 DMR-Relais (Display-Name,
    Standort, RX/TX MHz, Band, CTCSS), PRS (80), Seefunk (26),
    Airband (25), Sonden (5), Satelliten (9), UKW-Rundfunk (32)
  - Quelle: `candidates.json` gefiltert auf `selection.json`
    (nur die 287 wirklich programmierten Kanaele)
  - Generierung zweistufig: Karte zuerst per Chrome-Headless
    Screenshot als PNG gerendert (Leaflet-Canvas druckt sonst
    grau/leer), dann als eingebettetes Bild im Print-HTML ->
    `--print-to-pdf`

## 0.17.0 – 2026-12-11
- **Neue Doku `docs/bandsperre.md`**: komplette Mode-Wechsel-Anleitung
  (Test-Mode, PTT + Zifferntaste „1" auf dem **Geräte-Keypad**, nicht
  eine externe Funktionstaste), Mode-Tabelle 0–18 aus Exe-Strings,
  Henne-Ei-Problem File-Band vs. Geraete-Band, Verifikation.
- **Neue Doku `docs/ghidra-re.md`**: alle Ghidra-Befunde (Version-
  Check FUN_0090d870/9185d0, Save-Serializer FUN_00751630, CSV-
  Dispatcher FUN_00703fe0/FUN_008d3a90, Serializer-Familie
  SetCommDataByXxxError, Band-Strings, Passwort `890#` @0x54f04)
  + Bewertung der Automatisierungs-/Linux-Wege (qdmr, Protokoll-
  Mitschnitt, Wine, Web AT Options).

## 0.16.1 – 2026-12-11
- **Squelch-Fix**: Alle Kanaele hatten offene Rauschsperre.
  Ursache: `SQL Level(A)`/`SQL Level(B)` = Off in den
  OptionalSettings (Dokument-Default nach Mode-Init;
  OptionalSetting.CSV wird bewusst nicht importiert und muss
  direkt in der CPS gesetzt werden). Gesetzt: A=3 (normale
  Sperre), B=Off (Sonden-Empfang auf VFO B frei).
  Hinweis: Squelch-Pegel ist VFO-global, nicht kanalbezogen.

## 0.16.0 – 2026-12-11
- **„TX Freq Error" auf PRS/Analog/Seefunk geloest**: Ursache war
  die Hardware-Bandsperre des EU-Geraets (Mode 3 = Amateur Europe,
  TX nur 144-146/430-440 MHz). NZ-Relais-Eingaenge liegen bei
  146-147.975 MHz, PRS bei 476-477 MHz -> alle ausserhalb.
- **Geraete-Mode geaendert**: Radio im Test-Mode gestartet
  (aus -> PTT + Taste „1" halten -> einschalten -> „TEST MODE"
  -> Kanalknopf auf `00000` -> „initializing" bestaetigen).
  Mode 0 = „Commercial Europe": `UHF{400-480} VHF{136-174}`
  (TX = voller RX-Bereich). Kalibrierung bleibt erhalten
  (separater Factory-Flash, nicht Teil der .rdt).
  Modi 11/14 standen am Geraet nicht zur Auswahl.
- **Erkenntnisse Band/Mode (verifiziert)**:
  - `Model -> Model Information` (Passwort `890#`, String in
    der CPS-Exe) aendert nur die Band des DOKUMENTS, nicht die
    des Geraets („Changing the Band Mode in the CPS does not
    change the Band Mode in the radio" - AnyTone/BridgeCom).
  - Write To Radio prueft File-Band vs. Geraete-Band ->
    „Band Error!" bei Mismatch. Geraete-Band nur im Test-Mode
    am Geraet (oder per AnyTone-Dealer-Tool „AT-Options") aenderbar.
  - 19 Band-Modi in der CPS-Exe als Strings (Band 0-18):
    0=Commercial Europe, 3=Amateur Europe (Auslieferung),
    7=Amateur US, 10=Amateur Australia/Canada (VHF TX 144-148),
    11=UHF{400-520}VHF{136-174}, 14=Maintenance (triband),
    16=Amateur Thailand, 17=Commercial Thailand.
- Pipeline fuer Mode 0 erneut gefahren: Model Info -> Band 0 ->
  1.LST-Import -> Save As -> rdt_scanlist -> Write To Radio
  -> „Write Data Completed." Artefakte:
  `import-set/2026-12-11-nz-band0.rdt` + `-band0-fertig.rdt`.

## 0.15.0 – 2026-12-10
- **Codeplug erfolgreich aufs Geraet geschrieben** (COM3,
  "Write Data Completed.") – komplette Pipeline verifiziert:
  Generator -> 1.LST-Batchimport -> CPS-Save -> rdt_scanlist-
  Injektion -> Write To Radio.
- `tools/cps_auto.py`: Dateidialog-Automatisierung endgueltig
  geloest. Der Vista+-Common-Item-Dialog ignoriert saemtliche
  Message-Pfade (WM_COMMAND IDOK, BM_CLICK auf Button, Enter-
  Tasten, sogar physikalische mouse_event-Clicks auf korrekten
  Koordinaten – alles geht durch, der Dialog reagiert nicht).
  Was funktioniert: `SetForegroundWindow` + `edit.click_input()`
  + `edit.type_keys(...)`/`{ENTER}` (echte SendInput-Tasten).
  Zusaetzlich muss der Dialog VOR file_pick im Vordergrund sein.
- `1.LST` (Batch-Import): die Indexnummer ist KEINE
  Aufzaehlung, sondern das Werks-Typ-Mapping! Die CPS importiert
  jede Zeile anhand des Index als den Werks-CSV-Typ
  (0=Channel, 1=RadioIDList, 2=DMRZone, 3=ScanList, 5=DMRTalkGroups,
  7=FM, 8=DMRReceiveGroupCallList, 17/18=RoamingChannel/Zone,
  19=APRS, 20=GPSRoaming, 27=AMAir, 30=AMZone). Alphabetische
  0..11-Reihenfolge -> ImportFromFileError bei 9/12 Dateien.
- **Band-Fehler beim Schreiben**: "File -> Neu" erzeugt einen
  Codeplug mit VOLLER Bandbreite `UHF{400-480} VHF{136-174}`.
  Das Geraet (EU-Variante) erwartet eingeschraenktes TX:
  `UHF{Rx(400-480) Tx(430-440)} VHF{Rx(136-174) Tx(144-146)}`.
  Write -> "Band error" vom Geraet. FIX: das Geraete-Backup
  (.rdt, vom Radio gelesen) als Basis oeffnen und per 1.LST
  die generierten CSVs darueber importieren -> Band-Info bleibt
  korrekt erhalten (Titelzeile zeigt eingeschraenktes Band).
- `tools/rdt_scanlist.py`: `parse_section` akzeptierte nur
  Record-Indizes 0..n-1. Die Backup-Linie enthaelt Fragmente
  alter Listen mit nicht-nullbasierten IDs (z. B. 4,5) ->
  Parse schlug fehl, "leere Sektion"-Heuristik traf das
  Flag-Byte des letzten Members -> `Get_FileData_Ver_Error`
  beim CPS-Laden. Fix: Index muss streng monoton steigen.
  Jetzt wird die Fragment-Sektion korrekt erkannt und ersetzt.
- Workflow jetzt komplett automatisiert: Backup.rdt oeffnen ->
  1.LST-Import (12 CSVs, ScanList bewusst ausgenommen) ->
  Save As -> Scanlisten binaer injizieren -> Write To Radio.

## 0.14.0 – 2026-12-09
- `tools/cps_auto.py` (neu): Win32-Fernsteuerung der VB6-CPS —
  Menue-IDs via WM_COMMAND/PostMessage (Open=3, Save=4, SaveAs=5,
  Read=31, Write=32, Import=38), #32770-Dialog-Handling, file_pick
  via Edit+IDOK. WICHTIG gelernt: SendMessage blockiert auf modalen
  Dialogen und kann die CPS zum Absturz bringen – immer PostMessage
  + Dialog-Polling, keine gestapelten modalen Aufrufe.
- `export/codeplug-nz/import-set/1.LST` (neu): Indexdatei im
  CPS-Export-Format (`<count>` + `idx,"Datei.CSV"`-Zeilen) fuer
  Tool->Import->"Import From File &List" = Batch-Import aller 12
  CSVs auf einen Schlag (ScanList.CSV bewusst ausgenommen – Import
  crasht die CPS, Scanlisten sind bereits binaer in der .rdt).
- Verifiziert: `2026-12-09-mit-scanlisten.rdt` oeffnet sauber in
  der CPS (Titelzeile, kein Fehlerdialog) – die fruehere
  Lade-Verweigerung war die fehlende RadioIDList, nicht das
  Scanlisten-Layout (byte-identisch zu CPS-Save bewiesen).
- Offen: Import-Formular-Buttons gemappt (Radio ID List=25,
  Scan List=27, &=Import=22, Import From File &List=21, &Close=23);
  Common-Dialog-OK-Klick noch unzuverlaessig (Dialog bleibt nach
  IDOK sichtbar -> naechster Ansatz: echter Button-Klick auf id=1).

## 0.13.1 – 2026-12-09
- `cpsgen.py` Import-Set: enthaelt jetzt **alle** generierten Dateien,
  nicht nur die zum Werksexport geaenderten. Hintergrund: beim
  CPS-Workflow "Datei -> Neu + Einzelimport" fehlt der Codeplug sonst
  komplett – eine mit dem Werksexport identische `RadioIDList.CSV`
  wurde weggelassen und die CPS verweigerte das Laden/Schreiben der
  .rdt (fehlende DMR ID). Identisch importierte Daten sind harmlos,
  fehlende sind kaputt.
- `tools/ghidra/RdtSerializerXref.java`: Ghidra-Headless-postScript zum
  Reverse Engineering der .rdt-Serialisierung in der CPS (Xrefs auf
  `V1320`/`Scan_Pri_Current`-Strings + Funktions-Decompile).

## 0.13.0 – 2026-12-09
- `rdt_scanlist.py`: **korrekter Sektions-Anker**. CPS-Diff von
  `2026-12-09.rdt` (ohne Scanlisten) vs. `2026-12-09-manual.rdt` (mit
  einer manuell angelegten Liste) zeigt: die Scanlisten-Sektion endet
  exakt 9 Bytes vor dem ersten `10 d4 63`-Record (4B Trailer
  `00 <u16> 00` + 5B Folgeblock-Header `<id> <u16> <u16>`); im leeren
  File ist die Sektion ein einzelnes Count-Byte `00`, das durch
  `Count + Records` ersetzt wird. Primaer-Anker = erstes `10 d4 63`
  minus 9; Fallback `11 02 00 06` fuer das Backup-Layout (Sektion vor
  dem `10 d4 a3 cc`-Block).
- **Verifiziert byte-exakt**: rekonstruierte 1-Listen-Injektion ==
  CPS-Save (`2026-12-09-manual.rdt`), 0 Byte-Diffs.
- Korrigiertes Format-Verstaendnis in `docs/rdt-format.md` (Trailer/
  Folgeblock-Header dokumentiert, `11 02 00 06`-Missinterpretation
  aufgeklaert, Leere-Sektion-Verhalten beschrieben).
- `load_channels_by_name`: Kanaltyp-Sanity-Check von `in (0,2)` auf
  `<= 2` gelockert – Kanal-Records koennen Typ-Byte `01` tragen
  (z. B. analoge ZL-Relais); betroffene Kanaele wurden sonst beim
  Member-/Prio-Lookup nicht gefunden.
- Ergebnis: `2026-12-09-mit-scanlisten.rdt` (58.681 B, 8 Scanlisten,
  185 Member) in `export/codeplug-nz/import-set/`.

## 0.12.2 – 2026-12-09
- `license_free.<dienst>.power`: Sendeleistung je Lizenzfrei-Dienst
  konfigurierbar (low/mid/high/turbo -> CPS Low/Mid/High/Turbo,
  Default unveraendert Turbo). In codeplug-nz.yaml `prs.power: "mid"`
  gesetzt (NZ PRS-GURL ~5 W Limit). POWER-Map als Modul-Konstante,
  Hotspot nutzt dieselbe Map.
- Erster echter CPS-Werksexport des Nutzers einsortiert:
  `Factory Config/2026-12-09-export-all-factory-settings/` (38 CSVs
  + 1.LST) + Codeplug-Backup `Factory Config/2026-12-09-Codeplug-Backup.rdt`
  (Gerät hatte bereits Codeplug mit 3071 Kanaelen, RadioID DL9FHX ok)

## 0.12.1 – 2026-12-09
- `FACTORY_DIR` jetzt flexibel: nimmt automatisch den neuesten Ordner
  `Factory Config/*factory-settings*` (Datumspräfix sortierbar) – ein
  frischer CPS-Werksexport kann mit aktuellem Datum abgelegt werden,
  ohne den Pfad im Code anzupassen. Fallback: bisheriger 2026-09-25-Pfad.

## 0.12.0 – 2026-12-09
- **`hotspot` jetzt als Liste moeglich** (Einzel-Objekt bleibt kompatibel):
  je Eintrag eine eigene Hotspot-Zone – ermoeglicht mehrere TG-Saetze auf
  derselben Pi-Star-Hardware. In `codeplug-nz.yaml` als zweite Zone
  **PISTAR-DL** mit den DL-/Kiel-TGs ("nachhause funken" via BrandMeister):
  TG262, SH-Regionals (2622/26220/26222/26228/26229/26224-26226/26237/
  26201), EMCOM (265112/263112/263113/9112), TAC 1-4. Gemeinsame
  Hardware-Defaults per YAML-Anker `&hs` + Merge-Key `<<: *hs` geerbt –
  Frequenz/CC/Leistung nur einmal pflegen.
- `contacts[]` in codeplug-nz.yaml um die DL-/Kiel-TGs ergaenzt (benoetigt
  fuer die Hotspot-Kanaele; landen nicht auf ZL-Relais)
- Schema: `hotspot` -> `oneOf` Objekt|Liste, `$defs/hotspot_zone`

## 0.11.0 – 2026-12-09
- **Neues paralleles Preset `config/codeplug-nz.yaml`** (Nordinsel
  Neuseeland, Zentrum Whanganui ~Locator RF70, dxcc `zl`, 500 km) –
  `config/codeplug.yaml` (Kiel) bleibt unveraendert. Inhalt:
  - `contacts`/`dmr_channels`: nur weltweite + ZL-Talkgroups (TG530,
    TG5301–5304, XLX-Bridges, TG95/93/91/9/8); DL-Regionals-TGs entfallen
  - `aprs`: ZL-Nationalfrequenz **144.575 MHz** (statt EU 144.800),
    Digipfad `WIDE1-1,WIDE2-1` (zlaprs-Empfehlung mobil), Position
    Whanganui; `dmr_aprs_tg` offen (ZL-TG nicht verifiziert)
  - `license_free`: `prs` aktiviert mit `tx_allowed: true` (TX frei,
    kein PTT Prohibit); `freenet`/`pmr446`/`lpd433` deaktiviert
    (EU-Dienste, in NZ nicht zugelassen)
- **Neue Daten:** `data/airband_nz.csv` (26 Frequenzen: NZWU/NZOH/NZPM/
  NZFI + CFZ + Majors AKL/WN/HN/NP; Quellen CAA GAP Manawatu, RadioWiki,
  VATNZ; unverifizierte als `verified=false` -> ⚠ in der Maske),
  `data/fm_broadcast_nz.csv` (32 UKW-Sender Wharite/Whanganui, Quelle
  Wikipedia), `data/license_free.csv` +80 `prs`-Zeilen (476.425–
  477.4125 MHz, GURL-Plan 2011, Repeater-/Daten-/Guard-Kanaele markiert)
- **cpsgen.py:**
  - `--config` fuer `fetch`/`build`: parallele Presets; Export je Config
    getrennt (`export/<config-name>/`, Standard bleibt `export/`)
  - `load_static_glob`: `airband_*.csv`/`fm_broadcast_*.csv` werden als
    Glob geladen (DE+NZ parallel, Distanzfilter je Zeile wie bisher)
  - Neuer Dienst `prs` (Zone `PRS`, lizenzfrei an Listenanfang)
  - Lizenzfrei-TX: `license_free.<dienst>.tx_allowed` bzw. Zeilen-Flag
    `tx_allowed_for_this_radio` (bisher ignoriert) heben PTT Prohibit
    auf; Default bleibt RX-only
  - Neuer Config-Block `hotspot`: eigene DMR-Zone fuer Pi-Star/MMDVM –
    ein Kanal je TG auf der Hotspot-Frequenz, `power` (default `low` ->
    CPS `Low`), Color Code + Timeslots konfigurierbar, optionale
    Sammel-RX-Gruppe `RX <name>`, keine Scanliste
  - `Transmit Power` jetzt aus Kanal-Keywords (`power`), Default `Turbo`
    wie bisher (Hotspot nutzt `Low`; CPS-Wertebereich Low/Mid/High/Turbo
    beim Import ggf. pruefen)
- **Schema:** `license_free.prs`/`.tx_allowed` + `hotspot` in
  codeplug.schema.json
- **Doku:** tools/README.md (--config-Workflow, prs, hotspot, Glob,
  tx_allowed), docs/schema/codeplug-config.md (license_free+hotspot)
- **Fix:** `data/fm_broadcast_de.csv` Zeile 20 – Komma im Stationsnamen
  `NDR90,3` nicht gequotet -> ValueError beim fetch (betraf alle Configs)

## 0.10.3 – 2026-10-26
- **GitHub-Vorbereitung**: `README.md` (Projektbeschreibung, Features,
  Verzeichnisstruktur, kompletter Workflow, bekannte CPS-Fallen,
  .rdt-Format-Stand, Datenquellen, Lizenz), `LICENSE` (MIT), `.gitignore`
- `.gitignore` schliesst `export/`, `Factory Config/`, `AFUNDR-Codeplugs/`
  und Python-Caches aus (Fremd-/generierte Daten nicht im Repo)

## 0.10.2 – 2026-09-25
- Fix: Scanlisten-Namen kuerzen jetzt die Basis so, dass das `SC`-Suffix
  und die Chunk-Nummer erhalten bleiben (vorher fiel `SC` bei >15 Z weg,
  z. B. `NZ-SUED ANALO S`); Ergebnis z. B. `NZ-NORD AN-1 SC`

## 0.10.1 – 2026-09-25
- **ZL-spezifische Talkgroups + weltweite TGs**: neue Kontakte TG530
  (ZL National), TG5301-5304 (ZL1-ZL4 Regional), TG53020/21/29/50/60/99
  (XLX-Bridges, IFROAR, Taupo ARC), TG95 Pacific, TG93 Nordamerika
- Neue Config `dmr_channels_by_region`: TG-Profil je Region –
  NZ-NORD bekommt ZL1/ZL2-Regional, NZ-SUED ZL3/ZL4; TS1 =
  national/weltweit, TS2 = lokal/regional (14 TGs je ZL-Relais)
- Neu gebaut: 1185 Kanaele / 49 Zonen / 16 Scanlisten

## 0.10.0 – 2026-09-25
- **Neuseeland als eigene Regionen**: `NZ-NORD` (Locator RF75) + `NZ-SUED`
  (RE64) in `regions[]`, je 500 km – 100+23 analoge Relais, 12 DMR-Relais
- `fetch_darc`: `dxcc` pro Region konfigurierbar (`zl`); `lat`/`lon` direkt
  in Region-Config (Geocoding war DE-only); Region ohne locator nutzt
  nominatim wie bisher
- Clientseitige Radius-Filterung nach Haversine: die DARC-DB ignoriert den
  Locator bei manchen dxcc (zl) und liefert das ganze Land -> selbst filtern
- `limits` gelten jetzt **pro Region** (sonst verdrängen nahe Relais die
  fernen komplett); Kiel dadurch jetzt echte 200 km statt ~320 km
- Bandfilter 2m auf 148 MHz erweitert (NZ-Relais-Outputs liegen 146-147 MHz)
- Neu gebaut: 1293 Kanaele / 49 Zonen / 16 Scanlisten (u. a. NZ-NORD/
  NZ-SUED ANALOG + DMR SC)

## 0.9.9 – 2026-09-25
- **Neuer RX-Dienst `radiosonde`** (Wettersonden, 400.15-406 MHz Met-Aids-Band):
  56 Kanaele nach Startort benannt, Zone `SONDE`, Scanlisten `SONDE-1/2 SC`,
  RX-only (PTT Prohibit), NFM 12.5k
- Datenquelle `data/radiosonde.csv`: Startorte DE (14), DK (Karup), PL (3),
  BE (3), NL (De Bilt), LU (Findel), SE (4), NZ (5) - je dokumentierte
  Frequenz ein Kanal; Quellen: radiosondes.la-radio.eu + radiosondy.info
- `config/codeplug.yaml`: `radiosonde.enabled` (global, wie satellites)
- Review-Maske: Sektion "Wettersonden 403 MHz (nur RX, Peilen)"
- Neu gebaut: 934 Kanaele / 36 Zonen / 11 Scanlisten

## 0.9.8 – 2026-09-25
- **.rdt-Scanlisten-Injektion validiert**: CPS oeffnet `codeplug-mit-scanlisten-v4.rdt`
  und speichert sie byte-identisch neu (0 Diffs) -> Format vollstaendig korrekt
- Erkenntnis: Scanlisten-Namen max. **15** Zeichen (16 -> "Get File Data Error"),
  cpsgen + rdt_scanlist kappen jetzt auf 15
- Erkenntnis: keine Datei-Pruefsumme; Header-Flags @17/82/91/107/109/116 sind
  CPS-Schreibmarker ohne Laderelevanz
- parse_section() gehaertet: sequentielle Index-Pruefung + Printable-Check +
  fruehester gueltiger Start (fix: 2-Listen-Sektion wurde falsch erkannt)

## 0.9.7 – 2026-09-25
- **Neues Tool `tools/rdt_scanlist.py`**: Scanlisten direkt in .rdt injizieren
  (umgeht defekten CPS-CSV-Import komplett); vorhandene Listen werden ersetzt
- Rekonstruktions-Test: dmrid + 2 Sektionen ≙ langername.rdt bis auf CPS-Speicherrauschen
- Erkenntnis: Kanalnamen max. 16 Zeichen, bei exakt 16 ohne  -Terminierung
- Erkenntnis: Member-Kanaele brauchen KEINE Rueckreferenz-Flags im Kanal-Record
- Erkenntnis: CPS regeneriert bei jedem Save die Tabellen ~357-379k (kein Patch-Problem)
- Ergebnisdatei: `export/import-set/codeplug-mit-scanlisten.rdt` (9 Listen, 154 Member)

## 0.9.6 – 2026-09-25
- .rdt-RE: Scanlisten-Layout final dekodiert (zweite Testliste LANGERNAME, 3 Member inkl. Indizes >255)
- Sektions-Header = u8 Listen-Count; Record = u8 Index + Name  + u16 res. + u16LE Prio1/Prio2
  (**Kanalindex+2**: 0=Off, 1=Selected) + Timings + u8 Count + Member je 3B (Flag+u16LE Idx)
- Nutzer verifizierte Member/Prios: Liste2 = DO0HA-263113, LPD-01(Prio2), DO0HA-8(Prio1)
- Prio1 von ".A" = `01` = "Selected"-Enum erklaert

## 0.9.5 – 2026-09-25
- Aufraeumen: `export/` konsolidiert (Testordner → `export/tests/`, `nul`-Artefakt geloescht)
- Externe Referenz ausgewertet: qdmr-Fork `ranzbak/qdmr@d890uv-support` dokumentiert die komplette
  D890UV-Geraete-Memory-Map (qdmr kann das Geraet direkt programmieren, Linux)
- Daraus verifizierte Limits: **100 Scanlisten, 100 Member/Liste**; Kanal-Record 0x80B mit UTF-16-Name;
  Scanlist-Record 0x200B im Geraet (vs. variabel im .rdt – Dateiformat != Device-Image)
- docs/rdt-format.md um Memory-Map-Sektion erweitert

## 0.9.4 – 2026-09-25
- .rdt-RE: Scanlisten-Layout vervollstaendigt – **Listenname steht doch im Record** (ASCII  -terminiert ab +2; Testliste hiess ".A" = `2e 41`)
- Prioritaetskanal-Marker identifiziert: Member-Kanaele erhalten `64 64`-Rueckreferenz, der Prio-Kanal zusaetzlich `ff -> 00` bei N-14
- Member-Eintraege: 3 Bytes je Member (Kanalindex + Flag), {126,6,2} = DB0IL KIEL/LPD-07/LPD-03 verifiziert

## 0.9.3 – 2026-09-25
- .rdt-RE: Scanlisten-Block lokalisiert und dekodiert (Diff Backup-001 vs. dmrid-at-last: +28 B bei Offset 347684, zwischen Zonen- und FM-Block)
- Record-Layout: u16 Listen-Nr., 4 Timing-Bytes x10 (LookBack/Dropout/Dwell), u8 Member-Count, Member je 3 B (u16LE Kanalindex + Flag)
- Member-Verifikation: Kanalindizes 126/6/2 = DB0IL KIEL / LPD-07 / LPD-03
- Nebeneffekt dokumentiert: Member-Kanaele erhalten 64 64-Rueckreferenz-Flags
- Offen: Listenname steckt nicht im Record (separater Block?), Feld +2 (0x412e) unklar
- Grundlage fuer direktes .rdt-Schreiben der Scanlisten (CSV-Import bleibt defekt) – Codeplug Anytone D890UV

Format: neuester Eintrag jeweils oben. Versionsschema siehe `AGENTS.md`.

## [0.9.2] – 2026-09-25

### Hinzugefuegt (.rdt Reverse Engineering, AP 2)

- **`docs/rdt-format.md`**: erste Formatdoku mit Header-Layout,
  Sektionskarte und Kanal-Record-Feldmap.
- Dekodiert bisher:
  - Header: `V1320` (CPS 1.04) / `V1318` (FW 1.03), Payload-Groesse bei
    Offset 5 (uint32 LE = Dateigroesse − 14), Modell `D890UV`,
    Formatversion `V100`, PIN-Feld (`F1234`/leer).
  - Kanal-Records: variabel **99 + len(Name)** Bytes; RX-Freq @N−46,
    TX @N−41 (uint32 LE, Einheit Hz/10 – verifiziert an allen 878
    Kanaelen); Kanal-Index @N−48/−47 (uint16); Typ @N−42 (2=DMR,
    0=Analog); Typ-Flag @N−37; analog-Flag @N−33; DMR-Call-Type @N−13
    (1/2/4); Timeslot @N−7; Name variabel \0-terminiert.
  - Zonen-/AMZone-Members = uint16-Kanalindizes (nicht Namen).
  - Datei-Trailer `V1320`; kein offensichtlicher CRC.
- Sektionskarte: Kanalblock ~250–339.7k, RadioID, Zonen, FM, RX-Gruppen,
  APRS, Roaming, leere 65-Byte-Tabellen, Airband am Dateiende.
- Naechster Schritt: Feld-Map vervollstaendigen (CTCSS, Power,
  Scanlisten-Referenz) + Scanlisten-Block identifizieren (benoetigt
  einen .rdt-Snapshot MIT manuell angelegter Scanliste).

## [0.9.1] – 2026-09-25

### Hinzugefuegt

- **`limits`-Block in `config/codeplug.yaml`**: Obergrenzen pro Dienst,
  beim `build` angewendet; bei Ueberschreitung werden die naechsten
  (kleinste Entfernung) behalten. Aktuell `analog: 60`, `dmr: 30`.
- Schema-Eintraeg in `codeplug.schema.json` ergaenzt.

### Ergebnis (Kiel-Build)

- Kanale: 3071 → **878**, Zonen: 113 → **35**, Scanlisten: 16 → **9**.
- `KIEL ANALOG` passt jetzt in eine einzelne Zone (60 < 160).
- Grund: Uebersichtlichkeit am Geraet nach erstem Testlauf.

### Hinweis (kein Generator-Fehler)

- „Squelch offen" am Geraet: `OptionalSetting.CSV` wird absichtlich
  nicht importiert → globale Rauschsperren-Pegel (`SQL1`/`SQL2`) sind
  CPS-Defaults. Am Geraet `Menü → Einstellungen → Rauschsperre` auf
  ca. 3–4 stellen.

## [0.9.0] – 2026-09-25

### Ergebnis: Einzeldatei-Import erfolgreich (bis auf Scanlisten)

- Der Nutzer hat den Einzeldatei-Import durchgezogen und nach jedem
  Schritt eine `.rdt`-Sicherung angelegt (`export/import-set/*.rdt`).
  **Importiert OK**: RadioIDList, DMRTalkGroups,
  DMRReceiveGroupCallList, Channel (3071), DMRZone (113), FM (100),
  AMAir (7), AMZone, APRS, RoamingChannel+RoamingZone.
- **ScanList.CSV ist nicht importierbar**: auch die unveraenderte
  Werks-`ScanList.CSV` crasht die CPS mit „Run-time error '13'
  (Type mismatch)". Mechanismus in dieser CPS-Version defekt →
  Scanlisten muessen per GUI angelegt oder spaeter direkt ins `.rdt`
  geschrieben werden.
- **Offen**: GPSRoaming.CSV wurde (vermutlich) nicht einzeln getestet.

### Reverse Engineering `.rdt` (AP 2, begonnen)

- Nutzer-Snapshots liefern Ground Truth. Bisher dekodiert:
  - Header: `"V1320"` (CPS 1.04; 1.03 = `"V1318"`), Dateigroesse LE,
    `"D890UV"`, `"V100"`, Passwort-Feld (`F1234` bzw. `F\x00`).
  - Kanal-Records: ~105 Bytes, 16-Byte-Name, Frequenz als
    32-bit-LE-Wert in 10-Hz-Einheiten.
- Vollstaendiger Codeplug-Stand liegt als
  `export/import-set/new-test-with-dmrid-at-last.rdt` vor (380 KB).

## [0.8.9] – 2026-09-25

### Analyse (CPS-Import: ScanList.CSV, Fortsetzung 2)

- Minimal-Test (1 Liste, 6 Mitglieder) liefert jetzt
  **„Run-time error '13': Type mismatch"** statt Fehler 9 → der
  Array-Ueberlauf ist behoben, neuer Fehler anderer Art.
- **Arbeitshypothese**: Der Scanlisten-Importer loest Member-Kanalnamen
  gegen den geladenen Codeplug auf. Wird die Datei in einen Codeplug
  ohne unsere Kanaele importiert (frisches „Neu" nach Absturz),
  schlaegt das Lookup fehl → Nothing → Typfehler.
  ⇒ Reihenfolge-Abhaengigkeit: `Channel.CSV` muss zwingend vor
  `ScanList.CSV` importiert werden.
- Zwei neue Testdateien in `export/import-set/`:
  - `scanlist-test-A/ScanList.CSV` – FREENET-Liste, `No.` korrigiert
    auf 1 (setzt unsere Kanaele voraus)
  - `scanlist-test-B/ScanList.CSV` – unveraenderte Werksdatei als
    Kontrolle (Kanaele „Channel 1-8", entspricht einem
    Factory-Default-Codeplug)

## [0.8.8] – 2026-09-25

### Bugfix (CPS-Import: ScanList.CSV, Fortsetzung)

- **Hauptursache „subscript out of range"**: Der Generator erzeugte
  **120 Scanlisten** (u. a. je DMR-Relais eine). Das interne
  Scanlisten-Array der CPS ist fix dimensioniert und laeuft ueber.
- Scanlisten werden jetzt wieder **pro Dienst aggregiert**
  (LPD433/FREENET/PMR446/SEEFUNK/SATELLIT/`REGION ANALOG`/`REGION DMR`),
  in 50er-Haeppchen gechunked → jetzt **16 Listen** statt 120.
- **DMR-Scanliste enthaelt nur 1 Kanal je Relais** (den ersten
  generierten TG-Kanal): Scanning ueber 2622 TG-Kanaele waere ohnehin
  sinnlos; die restlichen DMR-Kanaele bekommen `Scan List = "None"`.
- Zonen bleiben unveraendert pro Relais (Anzeige-Struktur), nur die
  Scanlisten sind gebuendelt.
- Zusaetzliche Minimal-Testdatei
  `export/import-set/scanlist-test/ScanList.CSV` (1 Liste, 6 Mitglieder)
  zum schnellen Gegentest, falls der Fehler weiter auftritt.

## [0.8.7] – 2026-09-25

### Bugfix (CPS-Import: ScanList.CSV)

- **Einzeldatei-Import getestet**: Schritte 1–5 (RadioID, TalkGroups,
  RX-Gruppen, Channel, DMRZone) importieren erfolgreich.
  `ScanList.CSV` crashte mit VB6 „Run-time error '9': subscript out of
  range".
- **Fix 1 – Trailing-Pipe**: Werksformat beendet `|`-separierte
  Member-/Frequenzlisten mit einem Schluss-Pipe
  (`"Channel 1|...|Channel 4|"`). Generator haengt jetzt bei
  ScanList-, DMRZone- und RoamingZone-Listen das `|` an.
- **Fix 2 – Scanlisten-Limit**: `SCAN_MAX` von 64 auf **50 Mitglieder**
  gesenkt – das interne Array der CPS ist offenbar kleiner
  dimensioniert (Fehler bereits bei Zeile 1 mit 64 Mitgliedern).
- Format-Verifikation: Mitgliedsnamen, RX-/TX-Listen und Header sind
  byte-konsistent zur Werksvorlage, keine toten Referenzen.

## [0.8.6] – 2026-09-25

### Geaendert (Import-Workflow)

- **Testergebnis**: `.LST`-Listenimport schlaegt fehl (auch reine
  Werksdateien, auch ohne `OptionalSetting.CSV`) – der Mechanismus ist
  in dieser CPS-Version unbrauchbar. **Einzeldatei-Import
  (`Channel.CSV` allein) funktioniert dagegen** – entspricht der
  AFUNDR-Vorgehensweise (drei Einzel-CSVs statt `.LST`).
- Der Generator erzeugt jetzt automatisch **`export/import-set/`**:
  nur die gegenueber Werk geaenderten CSVs (aktuell 13) plus
  generierte `00-ANLEITUNG.txt` mit dokumentierter Importreihenfolge
  (RadioID → TalkGroups → RX-Gruppen → Channel → Zonen → Scanlisten →
  FM/AMAir/AMZone → APRS → Roaming). `OptionalSetting.CSV` ist darin
  absichtlich nicht enthalten.

## [0.8.5] – 2026-09-25

### Hinzugefügt (Import-Debugging, Fortsetzung)

- **`test-0-factory` (reine Werkskopie) scheitert ebenfalls** → die
  Fehlerursache liegt nicht in unseren generierten Daten, sondern am
  Import-Weg selbst.
- **Recherche AnyTone-CPS-Importprozedur** (PC5E/AG7GN-Guides + CPS-Hilfe
  `English.HPT`, `FrmImport`): Dokumentierter Workflow ist
  `File → New` (leerer Codeplug!) → `Tool → Import` → Button
  **„Import From File List"** → `.LST` wählen.
- **Hauptverdacht: `OptionalSetting.CSV`** – laut offiziellem
  AnyTone-Rebuild-Guide darf diese Datei *nicht* re-importiert werden
  („Delete OptionalSetting.CSV"). Die CPS exportiert sie zwar in die
  `.LST`, der Re-Import kracht dort aber bekanntermaßen.
- Neuer Testordner **`export/test-f1-no-optset`**: reine Werkskopie ohne
  `OptionalSetting.CSV`, `1.LST`-Zaehler von 38 auf 37 angepasst.
- Weitere Hypothese dokumentiert: Windows-Ländereinstellung Deutsch
  (Dezimalkomma) koennte VB6-Parsing von `435.52500` verfaelschen –
  Gegenprobe wäre Format „Englisch (USA)" oder Einzeldatei-Import.
- AFUNDR-Webseitentext bestaetigt: offizieller Importweg sind
  **drei Einzel-CSVs** (TGs → Channels → Zones) in einen neuen Codeplug,
  nicht der `.LST`-Gesamtimport.

## [0.8.4] – 2026-09-25

### Hinzugefügt (Import-Debugging)

- **Einzelfile-Bisektion** unter `export/`: `test-0-factory` (reine
  Werkskopie als Kontrolle) sowie `test-e1..e6` – jeweils nur **eine** Datei
  aus unserem Export gegen Werk getauscht (`DMRTalkGroups`, `RadioIDList`,
  `ScanList`, `DMRZone`, `DMRReceiveGroupCallList`, `Channel`).
  Referenzfelder in den getauschten Dateien wurden auf Werksnamen
  remapt (`Contact1`, `Scan List 1`, `GGrroouupp  LLii`, `My Radio`,
  `Channel 1..8`), damit Cross-File-Lookups das Ergebnis nicht verfaelschen.

### Ergebnis bisher

- `test-a-core` … `test-d-roam` schlagen alle fehl → Fehler im Kernsatz
  oder am `.LST`-Mechanismus selbst; Einzeltests laufen.

## [0.8.3] – 2026-09-25

### Bugfix (CPS-Import, Fortsetzung)

- **Neue Referenz: echter CPS-Export FW 1.03** (`AFUNDR-Codeplugs/` vom
  Nutzer, AFUNDR-Hamburg-Codeplug) – Spaltenlayout identisch mit 1.04.
  Daraus die korrekte Konvention: **unbenutzte Referenzfelder stehen als
  `"None"`** (nicht leer): `Scan List` und `Receive Group List` analoger
  Kanäle + VFOs jetzt `"None"`; `Contact/Talk Group` verweist auch bei
  Analog-Kanälen auf eine echte TG (AFUNDR nutzt `lokal`/TG9 – wir den
  ersten Config-Kontakt). Zusätzlich erzeugt: Test-Exporte zur Bisektion
  (`export/test-a-core` = nur Kern-CSVs, `test-b-rx` = +FM/Airband,
  `test-c-aprs` = +APRS, `test-d-roam` = +Roaming/GPSRoaming).
- Erkenntnisse aus dem Vergleich (für Doku): `Radio ID`-Name dort
  `Primary`; `Custom CTCSS` `251.1`; `Transmit Power` `High` statt `Turbo`.

### Quelle

- Nutzer-Upload `AFUNDR-Codeplugs/` (WiMo/AFUNDR Hamburg, FW 1.03).

## [0.8.2] – 2026-09-25

### Bugfix (CPS-Import: `ImportFromFileListError`)

- **Hauptbefund:** In `Channel.CSV` sind die Referenzfelder `Contact/Talk
  Group`, `Contact/Talk Group TG/DMR ID`, `Scan List`, `Receive Group List`
  und `Radio ID` im Werks-Export **niemals leer** – selbst analoge Kanäle
  und VFOs tragen gültige Referenzen (`Contact1`/`Scan List 1`/`GGrroouupp
  LLii`/`My Radio`). Unser Export ließ diese Felder bei analogen/Lizenzfrei-
  Kanälen und den VFOs leer → der CPS-Importer (VB6, Fehlerstring
  `ImportFromFileListError` im Binary lokalisiert) bricht beim
  Name→Index-Lookup ab.
- Fix in `ch_row()`: fehlendes `contact`/`tgid` → erster Kontakt aus der
  Config (`TG262 DL`/`262`); fehlendes `rx_group` → neue Sammel-RX-Gruppe
  **`RX ALLE`** (alle 23 TGs, wird immer mit emittiert); VFO 4001/4002
  bekommen erste Scanliste + `RX ALLE` + ersten Kontakt statt Werks-Platzhalter.
- Verifiziert: 0 leere Referenzfelder, 0 unresolvable Referenzen
  (Kanal→TG/RX-Gruppe/Scanliste/Radio-ID), `DMRReceiveGroupCallList` jetzt
  106 Zeilen (105 Relais-Gruppen + `RX ALLE`).

### Quelle

- Nutzer-Fehlermeldung + Binary-Stringanalyse `D890UV.exe`
  (`C:\Program Files (x86)\D890UV_1.04\`).

## [0.8.1] – 2026-09-25

### Bugfix (CPS-Import-Absturz, Format-Audit gegen Werksvorlage)

Vollständiger Abgleich aller 13 generierten Dateien gegen die Werks-CSVs
(Spaltenzahl, Wertedomänen, Encoding, Quoting, Zeilenenden). Befunde:

- **Zonen-Limit überschritten:** Handbuch AT-D890UV: max. **160 Kanäle je
  Zone** (250 Zonen). `KIEL ANALOG` hatte 321 Mitglieder (5-kB-Memberstring)
  → Zonen werden jetzt wie Scanlisten gechunked (`<NAME>-1`/`-2` …,
  `ZONE_MAX=160`). Quelle: AT-D890UV-Manual §7.4.
- **`RoamingZone.CSV`:** Werksformat hat 4. (leere) Spalte (Header endet mit
  Trenner) → generierte Zeilen bekamen das 4. Feld nachgerüstet.
- **`/` in Kanal-/Zonennamen:** 18 Namen enthielten Slashes (z. B.
  `DB0HEI HEIDE/HOL`, `DO0TPB BASEDOW /`) → `/` wird jetzt zu `-`
  sanitizied, in `norm_name` (Fetch) *und* `uniq_name` (Build, falls in der
  Maske manuell editiert).
- **`AMAir.CSV`:** Werks-Namen sind mit `\x00`+Spaces auf 16 Zeichen
  gepaddet (`'AM CH 001\x00      '`) → `ampad()` repliziert das exakt.
  `AMZone.CSV`-Mitgliedsreferenzen bleiben ungepaddet (Werksformat).

### Verifiziert ok (kein Fehler)

Header byte-identisch, UTF-8/CRLF/All-Quoting wie Werk, Spaltenzahl korrekt,
Enum-Werte innerhalb der Werksdomänen (außer bewusst gesetzte: 12.5K,
Slot 2, CC-Werte), keine doppelten Kanalnamen, alle 38 Dateien vorhanden,
1.LST kopiert, `No.` 1…3069 + 4001/4002.

### Build-Ergebnis

`DMRZone.CSV` 113 Zonen (≤160 Mitglieder), alle Referenzen konsistent.

## [0.8.0] – 2026-09-25

### Hinzugefügt

- **Satelliten** (`data/satellites.csv` + `satellites.enabled` in
  `codeplug.yaml`): 9 Kanäle in eigener Zone `SATELLIT` + Scanliste
  `SATELLIT SC` – ISS-APRS (145,825), ISS-Voice (145,800/145,200),
  SO-50, AO-91, AO-92, AO-27 (FM-Duplex mit Uplink-CTCSS) sowie
  NOAA-15/18/19 APT (RX-only, `PTT Prohibit=On`).
  ⚠ alle `verified=false` – Sat-Frequenzen/Betrieb ändern sich.
- **APRS** (`aprs:`-Block → `APRS.CSV`): analoge 2-m-APRS-Konfiguration –
  Call `DL9FHX-7`, **144.800 MHz** (Werksvorlage hatte CN-Default 144.64!),
  Pfad `WIDE1-1`, Icon `>` (Mobil), TOCALL `APAT51`, alle 8 Per-Kanal-
  TX-Frequenzen, DMR-APRS-TG 262994 (BM DL), optional `fixed_location`
  Beacon (Grad/Min-Format: deg + MinInt + MinMark).
- **DMR-GPS-Roaming** (`gps_roaming:` → `RoamingChannel.CSV`,
  `RoamingZone.CSV`, `GPSRoaming.CSV`): die nächsten ≤32 DMR-Relais mit
  Koordinaten werden je eine Roaming-Zone (`RM <CALL>`-Kanal mit CC/Slot)
  plus GPS-Kreis (`radius_m`, Default 15 km) – das Gerät wählt das Relais
  automatisch nach Standort.
- Config-Schema erweitert (`satellites`, `aprs`, `gps_roaming`);
  Dokumentation ergänzt.

### Bugfix

- **CTCSS-Parsing:** DARC schreibt Töne mit Komma-Dezimal (`67,0Hz`) –
  Regex + Umwandlung gefixt; viele dt. Relais sind ohnehin tonlos.
- **Dedup-Key:** `e.get("callsign") or e["name"]` – zuvor fiel der
  leere-String-Fallback weg, sodass AO-27 vs. SO-50 (gleiche Downlink-
  Frequenz 436,795) als Dublette verworfen wurde.

### Verifikation

Kiel-Build: `Channel.CSV` 3071 (+9 SAT), `APRS.CSV` 1 Zeile (DL9FHX-7,
144.8 überall), `RoamingChannel`/`RoamingZone`/`GPSRoaming` je 32 Zeilen
(32 aktiv), 0 doppelte Kanalnamen. GPSRoaming-Minutenformat (zwei
`MM.mm`-Spalten) und `Zone`-Spalten-Referenz auf RoamingZone-Nr. sind
nach CPS-Import zu verifizieren.

### Quelle

- Nutzeranforderung (APRS/Satelliten/GPS-Roaming); Sat-Frequenzen:
  AMSAT-Tabellen (unverifiziert markiert); APRS-Format: Werks-`APRS.CSV`
  Analyse.

## [0.7.1] – 2026-09-25

### Hinzugefügt / Geändert

- **UKW-Senderliste Schleswig-Holstein/Hamburg komplett**
  (`data/fm_broadcast_de.csv`): 144 reale Sender statt nur ÖR-Platzhalter –
  jetzt u. a. **R.SH** (Kiel 102,4 / Lübeck 100,2+101,5+102,5 / Flensburg
  101,4+102,8 / Heide 103,8+100,0 / Hamburg 102,9), **delta radio**
  (Mitte 105,9 Kiel, Ost 104,1, Süd 96,5/107,4, N/W 100,4+), **Radio BOB!**
  (10 Sender), **Kiel FM** (101,2), **Antenne Sylt**, **Syltfunk**,
  **BFBS 2 Holtenau**, **HAMBURG ZWEI**, **Energy**, **Radio Hamburg**,
  **Klassik Radio**, **Byte FM**, Offene Kanäle, alle NDR-/DLF-Ketten –
  je Sender mit Standort + Koordinaten.
- **Frequenzen verifiziert** (`verified=true`): Quelle bandscan.de-
  Frequenzliste HH/SH (Basis: offizielle MA-HSH-Senderlisten).
  Falsche Bungsberg-Platzhalterwerte korrigiert (z. B. NDR 2 = 91,9 statt
  NDR 1 WN).
- **RX-Reichweite je Dienst** statt pauschal 1,5× Radius:
  FM-Rundfunk max. 120 km (UKW-Bodenreichweite), Airband weiterhin 1,5×
  (Flugzeug in Flughöhe) – in `cpsgen.py` `maxdist`-Map.
- **FM.CSV-Limit:** max. 100 Speicherplätze (Werksvorlage: No. 1–100 + Del-
  Block) → bei mehr Sendern die nächsten 100 (nach `dist_km` sortiert),
  Konsole melden Hinweis.

### Verifikation

Kiel-Build: 111 FM-Kandidaten im Umkreis → `FM.CSV` 100 Zeilen; Plätze 1–11 =
alle Kieler Standorte (BOB 97,0 / R.SH 102,4 / Kiel FM 101,2 / delta Mitte
105,9 / NDR-Kette Kronshagen); R.SH×6, BOB×10, delta×4 im Satz.

### Quelle

- Nutzerhinweis (R.SH & private Sender fehlten); bandscan.de/listen/
  hamburg_sh.php bzw. MA-HSH-UKW-Listen 6/2023.

## [0.7.0] – 2026-09-25

### Hinzugefügt / Geändert

- **Erster echter Testlauf: Kiel / Schleswig-Holstein, 200 km**, Identität
  `DL9FHX` / DMR-ID `2622581` (in `config/codeplug.yaml` → `regions`,
  `radio_ids`). Ergebnis: 564 Kandidaten (321 analog, 114 DMR, 69 LPD,
  26 Seefunk, 16 PMR446, 6 Freenet, 6 UKW, 6 Airband).
- **DMR-TG-Profil konfigurierbar** (`dmr_channels` in `codeplug.yaml`): je
  Timeslot eine Liste von Talkgroups → pro DMR-Relais wird ein eigener Kanal je
  TG erzeugt (`<CALL>-<TGID>`, z. B. `DM0KIL-262`, `DM0KIL-263113`).
  Etabliertes deutsches Codeplug-Schema: TS1 = national/global/Notfunk/TAC,
  TS2 = Local/Regional/SH-TGs/Wetter.
- **23 Talkgroups recherchiert & hinterlegt** (Quelle: BrandMeister-API
  `api.brandmeister.network/v2/talkgroup`): TG262 DL, TG91/92, TG9/TG8,
  TG2622 HH-SH, TG26220/26222/26224/26225/26226/26228/26229/26237/26201
  (Norddeutschland), **TG265112 Notfunk-Deutschland**, TG263112 HiOrg-EmComm,
  TG263113 (Un)Wetter-Netz, TG9112 Emcom-EU, TAC 1–4 (TG26200/26299/26233/26266).
- **RX-Gruppen je DMR-Relais** (`RX <CALL>`): jeder DMR-Kanal hört alle
  konfigurierten TGs des Relais → `DMRReceiveGroupCallList.CSV` (105 Listen).
- **Zone je DMR-Relais** (statt einer Sammelzone): Zonenname = Rufzeichen
  → `DMRZone.CSV` mit 110 Zonen.
- **Koordinaten-Filter für RX-Seeds:** `airband_de.csv` +
  `fm_broadcast_de.csv` haben neue Spalten `lat`/`lon`; Filterung per
  Entfernung (≤ 1,5× Radius, RX-Reichweite!) statt starrem Bundesland-Vergleich
  → Hamburg (EDDH, NDR-Sender) erscheint jetzt bei Kiel-200-km korrekt.
  Seeds für Schleswig-Holstein ergänzt (EDHK Kiel, EDHL Lübeck, EDDW Bremen,
  Bungsberg-Standort).

### Bugfix

- **`contacts:`-Schlüssel doppelt im YAML** (neuer Block + alter
  auskommentierter Block) → Parser nahm den letzten (leeren) → es wurden nur
  2 Default-TGs generiert statt 23. Alten Block entfernt; Hinweis in
  `docs/schema/codeplug-config.md`.
- **180 doppelte Kanalnamen:** gleiche Rufzeichen auf verschiedenen Bändern
  (2 m + 70 cm) bzw. FM+DMR erzeugten identische Namen – kritisch, da CPS über
  Namen referenziert. Fix: `uniq_name()` hängt bei Kollision ein
  Frequenz-Suffix an (`-275` = letzte 3 kHz-Stellen). Verifiziert: 0 Dubletten.
- **DMR-Zonenname** von `name` (Ort, kollidierbar) auf `callsign`
  (eindeutig) umgestellt.
- **VFO-Kanäle** zeigten noch Werks-`Radio ID` „My Radio" → jetzt `DL9FHX`.

### Verifikation (Build `export/2026-09-25-codeplug/`)

- `Channel.CSV` 3062 Zeilen; `DMRTalkGroups.CSV` 23; `RadioIDList.CSV` 1
  (DL9FHX/2622581); `DMRReceiveGroupCallList.CSV` 105; `DMRZone.CSV` 110;
  `ScanList.CSV` 118; `FM.CSV` 6; `AMAir.CSV` 7; `AMZone.CSV` 1.
- **0 doppelte Kanalnamen, 0 Referenzfehler** (Kanal→Scanliste, →RX-Gruppe,
  →Kontakt; Scanlisten-/Zonen-Mitglieder ↔ Kanäle; RX-Gruppe ↔ TGs).
- Stichprobe DM0KIL: 23 TG-Kanäle, TS1/TS2 korrekt getrennt, CC übernommen,
  RX-Gruppe enthält alle 23 TGs.

### Quelle

- Testauftrag Nutzer (DL9FHX, Kiel/SH, 200 km, TG-Set);
  TG-IDs/Namen: BrandMeister-API; Seed-Frequenzen weiterhin `verified=false`
  (im Export/Maske markiert).

## [0.6.0] – 2026-09-25

### Hinzugefügt / Geändert

- **Scanlisten je Dienst/Art:** statt einer Sammel-Scanliste „Alle Relais" erzeugt der Generator jetzt je Gruppe eine eigene Scanliste `<ZONENNAME> SC` (z. B. `LPD433 SC`, `FREENET SC`, `PMR446 SC`, `SEEFUNK SC`, `NURNBERG ANAL SC`, `NURNBERG DMR SC`) und verweist aus jedem Kanal (`Scan List`-Spalte) auf seine Liste – im Gerät direkt „alle LPD"/„alle PMR" usw. scannbar.
- **Automatisches Chunking:** >64 Kanäle je Liste werden gesplittet (`<NAME>-N SC`); getestet mit allen 69 LPD-Kanälen → `LPD433-1 SC` (64) + `LPD433-2 SC` (5).
- Build-Logik umstrukturiert: 2-Pass (Gruppen sammeln → Zone+Scanliste+Kanäle emitttieren) – Reihenfolge Lizenzfrei-zuerst unverändert.

### Bugfix

- VFO-Kanäle 4001/4002 übernahmen aus der Werksvorlage die Referenz „Scan List 1", die im generierten Satz nicht existiert → `Scan List`/`Receive Group List` der VFOs jetzt leer. Verifiziert: keine dangling Referenzen.

### Quelle

- Nutzeranforderung (Scanlisten pro Art); CPS-Format aus Werks-Export.

## [0.5.1] – 2026-09-25

### Geändert

- **Klarstellung Nutzeranforderung:** „LPR" = LPD (LPD433). Reihenfolge angepasst – **LPD433 jetzt wortwörtlich ab Kanal 1**, dann Freenet, PMR446, Seefunk, Relais.
- Begrifflichkeit in Doku/Kommentaren von „LPR" auf „LPD" korrigiert (`AGENTS.md`, `config/codeplug.yaml`, `tools/README.md`, `tools/cpsgen.py`).
- `export/review.html` neu generiert (LPD433-Gruppe ganz oben).

### Verifikation

- Build-Test: Kanal 1 = `LPD-01` (433,075 MHz) … Kanal 5 = `LPD-05`, danach Freenet/PMR446/Marine/Relais – `PTT Prohibit=On` auf allen Lizenzfrei-/RX-Kanälen.

## [0.5.0] – 2026-09-25

### Hinzugefügt / Geändert

- **LPR-Anforderung umgesetzt:** Lizenzfreie Kanäle („LPR"-Satz) stehen jetzt **immer am Anfang der Kanalliste** – Reihenfolge in `Channel.CSV`: Freenet → PMR446 → LPD433 → Seefunk → analoge Relais → DMR-Relais → VFO. Maske (`review.html`) zeigt die Gruppen in derselben Reihenfolge.
- **Neuer Dienst `lpd433`:** `data/license_free.csv` um alle 69 LPD433-Kanäle (433,075–434,775 MHz, 25-kHz-Raster) ergänzt; `config/codeplug.yaml` um `license_free.lpd433` erweitert.
- Zonen für RX-Dienste heißen jetzt `FREENET`, `PMR446`, `LPD433`, `SEEFUNK` (statt generischer Namen).
- Doku angepasst: `AGENTS.md` (AP 5 + Reihenfolge-Regel), `tools/README.md`, `docs/datenquellen.md`.

### Verifikation

- Test-Build mit gemischter Auswahl: Kanäle 1–6 Freenet, 7–9 PMR446, 10–14 LPD433, 15–16 Marine, dann Relais, 4001/4002 VFO – alle RX-Dienste mit `PTT Prohibit=On`.

### Quelle

- Nutzeranforderung; LPD433-Kanalraster lt. BNetzA-Allgemeinverfügung.

## [0.4.0] – 2026-09-25

### Hinzugefügt – AP 3 (erster Teil): Recherche-Pipeline + Auswahlmaske + CSV-Generator

- `tools/cpsgen.py` – CLI-Generator mit drei Schritten:
  - `fetch`: Geocoding (Nominatim/Bundesland-Zentroide/Locator) → Abfrage `relaislisten.darc.de` (CSV-Export, Radius) → normalisierte `export/candidates.json` + Auswahlmaske `export/review.html`
  - `build`: `selection.json` → kompletter CPS-CSV-Satz nach `export/YYYY-MM-DD-codeplug/` (generiert: Channel, DMRZone, ScanList, RadioIDList, DMRTalkGroups, DMRReceiveGroupCallList, FM, AMAir, AMZone; Rest als Werks-Defaults kopiert)
  - `listregions`: Bundesland-Zentroide anzeigen
- Auswahlmaske (`review.html`, standalone, kein Server nötig): Checkboxen je Kandidat, editierbare Kanalnamen, ⚠-Markierung unverifizierter Einträge, Service-Gruppierung, JSON-Export per Download
- `data/license_free.csv` – Freenet (6 Kanäle) + PMR446 (16 Kanäle)
- `data/marine.csv` – 26 internationale Seefunkkanäle
- `data/airband_de.csv` – 12 dt. Airband-Frequenzen (⚠ unverifiziert)
- `data/fm_broadcast_de.csv` – 10 UKW-Sender (⚠ unverifiziert)
- `docs/datenquellen.md` – Dokumentation aller Quellen, CSV-Feldformate der DARC-DB, Aktualisierungsintervalle
- `tools/README.md`, `tools/requirements.txt` (requests, pyyaml)

### Implementierte Regeln

- RX-only-Dienste (Seefunk/Freenet/PMR/UKW/Airband) bekommen `PTT Prohibit=On`
- DMR-Relais: je 2 Kanäle (TS1→TG262 DL, TS2→TG9 Lokal, CC aus Datenquelle, BM-ID extrahiert)
- Bandfilter 2 m/70 cm; Zonen je Dienst+Region; Scanliste "Alle Relais"; VFO 4001/4002 automatisch
- Retry mit Backoff für stündliches DB-Refresh-Fenster von relaislisten.darc.de

### Bugfix während Entwicklung

- DARC-CSV enthält HTML-Entities mit Semikolon (`&#252;`) → Split-Reihenfolge korrigiert (erst unescape, dann splitten); Encoding cp1252. Vorher wurden DMR-Zeilen als analog klassifiziert.

### Verifikation

- End-to-End-Test Region Nürnberg (JN59MK, 60 km): 493 Kandidaten (317 analog, 120 DMR, 26 Marine, 16 PMR, 6 Freenet, 5 FM, 3 Airband) → Build erzeugt valide CSVs; Stichprobe: `PTT Prohibit=On` auf allen RX-only-Kanälen, DMR-Kanäle mit CC1/TG/Slot korrekt.

### Quelle

- relaislisten.darc.de (Live-Daten), radioid.net (Struktur verifiziert), ITU-Kanalraster Seefunk, BNetzA-Freenet/PMR446.

## [0.3.0] – 2026-09-25

### Hinzugefügt – AP 1: CPS-Export analysiert und Config-Schema erstellt

- Alle 38 CSV-Dateien des Werks-Exports analysiert (Spalten, Datentypen, Werks-Beispielwerte, feste Tabellengrößen, Spezialnummerierungen).
- `config/codeplug.yaml` – kommentiertes Master-Config-Template: Blöcke für meta, regions (AP-3-Gebietsauswahl), radio_ids, contacts, rx_group_lists, channels (analog/dmr/nxdn-Unterblöcke), zones, scan_lists, fm_broadcast, airband, marine, license_free, signaling, nxdn, roaming, encryption (nur Referenzen), settings + output.
- `config/schema/codeplug.schema.json` – JSON Schema (Draft 2020-12) zur Validierung der Config: alle Blöcke mit Pflichtfeldern, Enums und Wertebereichen (z. B. FM 87,5–108 MHz, Airband 108–136,975 MHz, Color Code 0–15, Slot 1/2).
- `docs/schema/README.md` – Formatkonventionen (UTF-8, Voll-Quoting, `|`-Listen, CRLF, trailing commas), Spezialnummerierungen (Kanal 4001/4002 = VFO A/B, AMAir 257 = Airband-VFO, EncryptionCode ID = 257×n), kompletter Dateiindex aller 38 CSVs, Abhängigkeitsgraph der Namensreferenzen.
- `docs/schema/channels.md` – `Channel.CSV`: alle 78 Spalten dokumentiert inkl. interner NXDN/DMR-Flags (Sp. 46–77); `ScanList.CSV` (18 Spalten) und `DMRZone.CSV` (12 Spalten).
- `docs/schema/dmr.md` – `RadioIDList`, `DMRTalkGroups`, `DMRReceiveGroupCallList`, `DMRDigitalContactList`, Repeater-Whitelists, Roaming.
- `docs/schema/nxdn.md` – `NXSetting` (43 Felder), NX-Kontakte/RX-Gruppen/Statusmeldungen (50 fest)/Encryption (32 fest), NXDN-Kanalspalten.
- `docs/schema/analog.md` – `AnalogAddressBook`, `DTMFEncode`, `2ToneEncode`, `5ToneEncode`, `MDC1200*`.
- `docs/schema/rx-services.md` – `FM.CSV`, `AMAir.CSV`, `AMZone.CSV` (AP 6) + Marine-Kanaltabelle als Referenz.
- `docs/schema/settings.md` – `OptionalSetting` (199 Felder, gruppiert dokumentiert), `APRS` (176 Felder), `AlertTone`, `HotKey_*`, `PrefabricatedSMS`, `AutoRepeaterOffsetFrequencys`, Roaming/GPSRoaming, Verschlüsselungsdateien.
- `docs/schema/codeplug-config.md` – ausführliche Doku des eigenen Config-Formats mit Feld-Mapping auf die CSV-Spalten und Minimalbeispiel.

### Erkenntnisse (für spätere APs relevant)

- Referenzen laufen per **Name**, nicht per ID; Zonen/Scanlisten tragen Mitglieder-Frequenzen denormalisiert mit (`|`-separiert) – Generator muss diese konsistent füllen.
- Feste Tabellengrößen: EncryptionCode/NXEncryptionCode/GPSRoaming = 32, NXStateMSG = 50.
- `Channel.CSV` Nr. 4001/4002 = VFO A/B; `AMAir.CSV` Nr. 257 = Airband-VFO.
- `AutoRepeaterOffsetFrequencys.CSV` hat Werkswert 5 MHz für 70 cm – deutsche Relais nutzen −7,6 MHz → beim Generieren anpassen.
- Werks-`APRS.CSV` enthält CN-Beispielkonfiguration (`APAT51`, `BG6LKK`, 144.64 MHz).

### Quelle

- Werks-CSV-Export `Factory Config/2026-09-25-export-all-factory-settings/` (Analyse).

## [0.2.0] – 2026-09-25

### Hinzugefügt

- Neues Arbeitspaket **AP 6 – RX-Empfangsdienste je Gebiet** in `AGENTS.md`:
  - UKW-Rundfunk (FM 87,5–108 MHz): regionale Radiosender auflisten und hinterlegen (nur RX, Gerät unterstützt das nativ über `FM.CSV`)
  - Flugfunk (AM 118–137 MHz): regionale Airband-Frequenzen, nur RX (`AMAir.CSV`/`AMZone.CSV` bereits im CPS-Export vorhanden)
  - Seefunk / Marine-VHF (156–162 MHz): internationale Kanalnummerierung, besonders für Küsten-/Binnenwasserstraßen-Regionen
  - Konvention: Alle AP-6-Kanäle RX-only mit TX-Sperre, gesondert gekennzeichnet in der Auswahlmaske
- Dateiübersicht in `AGENTS.md` um Erläuterungen zu `FM.CSV`, `AMAir.CSV`, `AMZone.CSV` ergänzt.

### Quelle

- Nutzeranforderung (Erweiterung des Projektumfangs um RX-Dienste).

## [0.1.0] – 2026-09-25

### Hinzugefügt

- `AGENTS.md` erstellt: Projektziel (Codeplug für Anytone D890UV, FW 1.04), Pflichtregeln für Versionierung und Changelog, Übersicht der vorhandenen CPS-Exportdaten sowie Roadmap mit Arbeitspaketen:
  - AP 1: Analyse der CPS-CSV-Exporte und Aufbau eines dokumentierten Config-Schemas
  - AP 2: Reverse Engineering des `.rdt`-Rohformats (soweit möglich)
  - AP 3: Gebietsauswahl (Städte/Bundesländer) mit Relais-Frequenz-Recherche und Auswahlmaske zur optischen Kontrolle
  - AP 4: Betriebsarten Analog, DMR, NXDN
  - AP 5: Lizenzfreie Dienste (Freenet, PMR446 u. a.) für Notfallkommunikation
- `VERSION` angelegt und auf `0.1.0` gesetzt.
- `CHANGELOG.md` angelegt.

### Quelle

- Initialprojektsetup; Ist-Aufnahme des Verzeichnisses `Factory Config/` (38 CPS-CSV-Exporte + `1.LST` + `new.rdt`).
