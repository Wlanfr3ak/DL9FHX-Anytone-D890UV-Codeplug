# Serielles Protokoll + Memory-Map: AnyTone AT-D890UV

Stand: 2026-12-11. Basis fuer `tools/anytone_proto.py` — komplettes
Lesen/Schreiben des Geraets in reinem Python (pyserial), plattform-
unabhaengig (Linux `/dev/ttyACM*`, Windows `COMx`, macOS).

## Quellen (Vertrauensgrad)

| Quelle | Was | Grad |
|---|---|---|
| qdmr-Fork `ranzbak/qdmr`, Branch `d890uv-support` | `lib/anytone_interface.cc` (Wire-Protokoll), `lib/d890uv_codeplug.hh/cc` (Memory-Map), `D890UV-PORT-PLAN.md` (usbmon-Captures der Hersteller-CPS, Write-Safety auf Hardware belegt) | **auf echter Hardware verifiziert** |
| **codeplug-studio** (pskillen), `docs/reference/radios/anytone/at-d890uv/` | Session-Semantik aus **Emulator-Laeufen der echten V1.05-Firmware** (END-Commit-Walk, R-nach-W-Hazard, A/B-Haelften), 0xf0-Read-Negotiation, Vital-Backup-Konzept, Band-Code-Tabelle | Emulator + Hardware-Runs |
| Ghidra-Analyse der CPS (`docs/ghidra-re.md`) | `ModComm.bas`-Gates, mit denen der Fork die Adressen im CPS-Binary kreuzverifiziert hat | verifiziert |
| Eigene Verifikation | `tools/test_anytone_proto.py` (Mock-Serial, 36 Checks) + Hardware-Backup/Restore | offline PASS, HW s. unten |

## Transport

- USB CDC ACM („Virtual COM Port"), **VID:PID `0483:5740`** — ST-Generic-
  VID (nicht AnyTones eigener `2e3c`!), identisch zur OpenRTX-Firmware;
  Unterscheidung nur per Probe (AnyTone-Handshake).
- **Baudrate ohne Belang** (nativer ST-CDC, kein Bridge-Chip) — anytone-cps
  nutzt 921600, qdmr 115200, wir 115200. 8N1, keine Flusskontrolle.
  Port enumeriert nur bei eingeschaltetem Geraet.
- USB-Framing: das Geraet reassembliert OUT-Pakete in einem 2-KiB-Ring und
  schneidet Frames per Opcode (W=24 B, R=6 B) — gesplittete Host-Writes
  sind harmlos. Nie mehr als ~2 KiB in flight; Writes strikt lock-step
  (ein ACK abwarten, nie pipelinen — ACKs koennen sonst verlorengehen).
- Linux: Nutzer in Gruppe `dialout` (oder udev-Regel), Port `/dev/ttyACM0`.

## Frame-Protokoll

Alle Multi-Byte-Adressen **big-endian** (qdmr `.cc` ist autoritativ —
der Kommentar im `.hh` („little-endian") ist falsch/veraltet).

```
1) Programm-Modus:
   Host -> "PROGRAM" (7 B)
   Geraet -> "QX\x06" (3 B)          — sonst: kein AnyTone-Geraet

2) Identify (im Programm-Modus):
   Host -> "\x02" (1 B)
   Geraet -> 16 B:  'I'+'D890UV\0' + byte8 + 'V100' + 00 00 + '\x06'
             byte8 = Band-/Mode-Code (sanitisierte Kopie von
             LocalInfo+0x03; bei uns 0x00 = Mode 0 Commercial Europe).
             Im Bootloader-Modus (FW-Update) ist byte8 = 0x00 und die
             Framing-Regeln anders — wir betreten diesen Modus nie.

3) Read (Payload len = 0x10..0xf0, beim Connect ausgehandelt):
   Host -> 'R' + addr(u32 BE) + len                         (6 B)
   Geraet -> 'W' + addr(u32 BE) + len + data[len] + sum + 0x06 (len+8 B)
   sum = Summe(addr|size|data) mod 256; ACK-Byte = 0x06
   Negotiation (codeplug-studio #793): 0xf0 gegen eine 16-B-Baseline am
   LocalInfo-Start probieren; bei jedem Fehler Fallback 0x10. Write bleibt
   IMMER 0x10 — breitere Write-Frames desynchronisieren das Geraet
   (Hardware-belegt: Radio hoert auf zu antworten, nichts committed).

4) Write (je 16 Bytes Payload, fest!):
   Host -> 'W' + addr(u32 BE) + 0x10 + data[16] + sum + 0x06 (24 B)
   Geraet -> 0x06 (1 B ACK)
   Sonderfaelle (Firmware-Emulation belegt): ein 'W' auf die selbe Adresse
   wie das vorherige wird ACKed+ignoriert; 'W' unter 0x01000000 wird
   ACKed+fallengelassen (Ausnahme: spezieller LocalInfo-Pfad 0x04F80000,
   nur fuer Range-Change — von uns nicht genutzt).

5) Ende:
   Host -> "END" (3 B)
   Geraet -> bare 0x06, dann rebootet das Geraet; USB enumeriert nach
             ~20+ s Boot neu. END nach einem erfolgreichen Upload ist die
             Beendigung; nach fehlgeschlagenen/abgebrochenen Uploads oder
             bei gesetztem Stun/Kill-Flag wird END NICHT gesendet
             (abandon), Nutzer power-cyclet.
```

Randbedingungen: Adressen und Laengen muessen **16-aligned** sein;
Timeout je Frame 1 s (qdmr) — das Tool toleriert 5 s gesamt.
Durchsatz mit 0xf0-Frames: ~97 % Netto — 256 KiB in ~2–3 s
(codeplug-studio-Messung); Vollbackup inkl. Vital (~2 MB, Vital doppelt
gelesen) grob 1–2 Minuten. Mit 16-B-Fallback ~4–5× langsamer.

## Session-Semantik (kritisch — aus Emulator-Laeufen der echten Firmware)

Die Firmware verwaltet je `0x40000`-Erase-Unit zwei Haelften (live /
non-live); PC-Writes landen in der non-live Haelfte:

1. Das **erste `W`** in eine Unit loescht deren non-live Haelfte — Bytes,
   die der Host nie sendet, lesen danach `FF`. (Deshalb reicht „sparse":
   das erste W erased, unsere Writes fuellen, END promoted.)
2. **Verlassen** einer Unit schreibt den PC-Marker (`22 33 44 55` an
   `+0x3FBF4`); **`END`** walked alle Baenke und promoted jede markierte
   Haelfte zu live. Es gibt **kein** separates Commit-/Erase-/Swap-
   Kommando (voller CPS-Capture: 19.960 Frames, null unbekannte).
3. **`R` nach dem ersten `W`** in derselben Session verhindert die
   Markierung der aktuellen Unit; ein `R` als **letzter Befehl vor END**
   laesst END den Commit-Walk komplett ueberspringen → **Writes werden
   nie committed**. Konsequenz: in Schreib-Sessions niemals lesen.
4. **In-Session-Reads liefern FLASH (Pre-Write-Bytes)** — Readback-Verify
   in derselben Session ist per Konstruktion ungueltig. Verify laeuft
   daher in einer **neuen Session nach END + Reboot + Re-Enumeration**
   (so implementiert in `anytone_proto.py`).
5. Abandoned Sessions (kein END) lassen markierte Units pending — eine
   spaetere Schreib-Session mit END committed sie dann. Kein Datenverlust.

## Firmware-Kompatibilitaet (wichtig!)

Zwei Versions-Namespaces, oft verwechselt:

- **Firmware-/Hardware-Revision** (meldet das Geraet im Identify):
  `V100`/`V101`/`V102`. Die CPS-Gate (`Mod_DV13_Load_File.bas:845`)
  akzeptiert exakt diese drei. Die Memory-Map unten ist **nur gegen
  V100 vermessen** (qdmr-Fork, usbmon-Captures der CPS auf FW 1.04 +
  Firmware-1.05-Pattern).
- **Codeplug-Dateiformat-Versionen** (V1220, V1230–V1306, V1320) —
  betreffen .rdt/.dat-Dateien, nicht das Geraet (s. `ghidra-re.md`).

Konsequenz fuer dieses Tool:

| Operation | FW-abhaengig? | Risiko bei neuer/unbekannter FW |
|---|---|---|
| `info` / `read` / `backup` | nein | keines — read-only; schlimmstenfalls liest der Dump bei umgebauter Map falsche/leere Regionen, **das Geraet bleibt unberuehrt** |
| `write` / `restore` | **ja** | Writes an veraltete Adressen koennen die Config zerstoeren. Daher **harte Whitelist** `KNOWN_WRITE_FW = {"V100"}` in `anytone_proto.py`; `--force` ist der dokumentierte Notausgang. Bei neuen Revisionen: Map erst gegen CPS-Captures verifizieren, dann Whitelist erweitern. |

Die Sektor-Tail-Regel unten ist eine **Hardware-Eigenschaft** (Flash-
Verwaltung) und gilt unabhaengig von der Firmware.

## WRITE-SAFETY (nicht verhandelbar, auf Hardware belegt)

1. **Sektor-Management-Bloecke**: an `+0x3fbf0` und `+0x3fff0` **jeder
   `0x40000`-Erase-Unit** liegen zwei 16-Bloecke Flash-Verwaltung des
   Geraets. Ein Write dahin liess ein reales Geraet mit *„Program error
   please initialise the radio!"* **werkzuruecksetzen** (Operator-Config
   zerstoert). Die CPS schreibt sie nie (9976 Write-Frames, 0 Treffer).
   `anytone_proto.py` verweigert solche Writes hart (`ProtoError`).
2. **Erase-Unit-Gesetz (KORREKTUR 2026-12-12, hardware-gemessen)**:
   Erase-Unit = **`0x40000` (256 KB), aligned** (adressmaessig: alles im
   selben `0x80000`-aligned Block). **Jeder Write in eine Unit erasest
   die gesamte Unit beim END-Commit; nur Bytes ueberleben, die in
   derselben Session erneut uebertragen wurden.** Die Firmware macht
   KEIN internes Read-Modify-Write — die CPS ueberlebt nur, weil sie
   alle nicht-`0xFF`-Bytes aller beruehrten Units vollstaendig sendet
   (ihr normales Write-Set enthaelt z. B. `0x3500000`/`0x3500900`/
   `0x3501280`/`0x3482e00`/`0x3483000` immer mit). Konsequenz fuer
   unseren Minimal-Write-Pfad: **Host-seitiges RMW pro beruehrter Unit**
   — Unit frisch lesen (vor jedem Write-Frame der Session!), Aenderungen
   ueberlagern, alle nicht-`0xFF`-Bytes der Unit aufsteigend zurueck-
   schreiben (sparse reicht: erase setzt `0xFF`, `0xFF`-Bytes muessen
   nicht gesendet werden). Fremd-Brick-Beleg (codeplug-studio #768):
   Writes nur in ChannelSet/ZoneAChannel eraseten OptionalSettings
   **inkl. Power-on-Passwort-Flag + Sprache** → „Chinese-UI/Passwort-
   Brick" — auf dem D890UV ohne PC-MODE-Ausweg (andernfalls Dealer).
   Messung: 96/96 Sentinels — Writes in dieselbe Unit innerhalb einer
   Session koexistieren (RAM-Staging, Union).
3. **Boot-Validation / „Program Error"** (AesApp-Bootscreen-Doku +
   codeplug-studio #880/#1125, operator-bestatigt): das Geraet prueft
   den Codeplug beim Start — Fehler zeigt „Program Error / Please
   Initialize / The Radio! / Confirm". Belegte Ursachen:
   (a) **keine Zone** bzw. **null sichtbare Zonen** (ZoneHide-Bitmap:
   Bit gesetzt = versteckt; all-`0xFF`-Fuellung = null sichtbare Zonen
   → Error!),
   (b) **keine Radio ID** (beim D890UV nur in DMR relevant),
   (c) **Zone A oder B ohne Kanaele**,
   (d) **gewaehlter Kanal oder dessen Kontakt ausserhalb der gueltigen
   Bereiche** (u. a. Kontakt-Index `0xFFFFFFFF` an Record+0x14),
   (e) die Sektor-Marker aus (1).
   **Kein Brick im harten Sinn**: auf diesem Screen akzeptiert das
   Geraet weiterhin den Computer — Rewrite eines validen Codeplugs
   moeglich. MENU/Confirm = Werksreset (erasest Codeplug — Logo bleibt
   im UPDATE-Pfad unberuehrt). Guards als Code in `flashimg.py` (B1/B2)
   + Write-Pfad muss zusaetzlich „>=1 sichtbare Zone" erzwingen.
4. **Vital-Regionen niemals schreiben** (`0x04F00000`–`0x04FFFFFF`):
   Kalibrierung (werksindividuell, unwiederbringlich) + LocalInfo
   (Identitaet/Serial/Stun-Kill/Band-Code). `restore()` ueberspringt
   diese hart; das Backup liest sie doppelt (s. unten).
5. **Stun/Kill-Guard**: ist LocalInfo `+0x00` oder `+0x01` non-zero, darf
   **kein END** gesendet werden (END wuerde das Flag loeschen und
   LocalInfo erasen/rewriten) — Port ohne END schliessen, Power-Cycle.
7. **RAM-Shadow / Verify erst nach Power-Cycle** (codeplug-studio #769):
   Writes werden im RAM gestaged und erst beim END-Commit ins NAND
   programmiert. **Read-back innerhalb derselben Session liefert den
   RAM-Schatten, nicht den Flash-Inhalt** — In-Session-Verify ist
   wertlos. Korrekte Pruefkette: END → Power-Cycle → neu verbinden →
   frisch lesen → byte-vergleichen. Weitere Protokoll-Fakten aus der
   Fremdmessung: Reads bis **240 B/Frame** akzeptiert (CPS nutzt nur 16),
   Writes >16 B ungetestet; kontiguoere sequenzielle Reads ~116 kB/s,
   Random-Access deutlich langsamer.
6. **Boot-Logo / UI-Grafik niemals anfassen** (Verkäufer-Logo muss
   erhalten bleiben): Startlogo + UI-Bitmaps + Fonts liegen in eigenen
   NAND-Regionen im unteren logischen Raum (Boot-Logo @`0x0`, Stock-
   Splash-Slot `0x00040000`, Fonts darumherum — `.CDI`-Zieladressen),
   beschreibbar nur im dedizierten UPDATE-MODE (PTT+**PF2**, Display
   „UPDATE MODE") via CPS → Tool → „Firmware and Icon Update".
   Korrektur zur Erstannahme: es ist **derselbe NAND-Chip** wie der
   Codeplug (AesApp-Bootscreen-Doku: der „Checking Flash"-Selbsttest
   erasesst im Fehlerfall Codeplug **und** Icons/Fonts/Logo **und**
   Kalibrierung), aber in Regionen, die weder die CPS im Normalmodus
   noch unsere Pipeline je adressieren. Solange wir UPDATE-MODE nie
   betreten, ist das Logo strukturell sicher — und seit dem Forensik-
   Dump (`forensic_dump.py`) sind seine Bytes zusaetzlich **gesichert**
   (WiMo-Logo @`0x0` pixel-perfekt dekodiert, s. unten).

### Icon-Paket-Format (aus `D890UV_ICON_V101.*` analysiert)

- **`.spi`** (14 B): Update-Deskriptor — u32 `0x20` (Typ/Flash-Page),
  u16 Typ (`0x20`=Icon, FW-Pakete `0x01`), u32 Payload-Grösse; FW-`.spi`
  hängt Modell-/Versionsstrings an („D890UV  V100" — matcht unsere
  FW-Whitelist).
- **`.CDI`**: Datei-Index, Einträge je ~0x116 B: Name (teilweise GBK-
  Chinesisch: 图标.bin = Icon, 图标(选中) = „Icon (ausgewählt)"),
  u32 Zieladresse + Grösse. Inhalt des V1.01-Pakets: `anytone.bin`
  (Anytone-Startlogo) + Welcome-Startlogo, UI-Bitmaps (Inbox, Entwurf,
  call_log, Roaming, NOAA, GPS …) und die Display-Fonts
  (`UNICODE_ALL_12/16.bin`, `LATIN_UNICODE.bin`).
- **`.CDD`**: Payload, alle `.bin` concatenated (4,2 MB — passt in
  keinen MCU-Flash-Bereich unserer Memory-Map, weitere Bestätigung
  für „separater Grafikspeicher"). FW-`.CDD` beginnt mit einer ARM-
  Cortex-M-Vektortabelle (SP `0x20025ed8`, Reset `0x0800c24d`,
  Flash-Basis `0x08000000`).
- Es gibt **zwei Startlogo-Slots** („Anytone Start up" / „Welcome Start
  up" laut Icon-Update-Anleitung) — das Verkäufer-Logo ersetzt eines
  davon. Icon-Version unseres Pakets: **V1.01** (lt. FW-Changelog bei
  1.03/1.04 unverändert).

## Hardware-Architektur (FCC-interne Fotos T4K-D890UV + Datenblatt)

| Chip | Funktion |
|---|---|
| STM32U575 (Cortex-M33) | Haupt-MCU; Firmware @0x08000000+ (interner Flash, nie gelesen — Bootloader-Protokoll ist write-only) |
| **Kioxia/Toshiba TC58CVG2S0H** | **4 Gbit = 512 MB SPI-NAND** — Codeplug + Fonts/Icons/Logo + Sprachaufzeichnungen („500 Hour Record" laut Vendor-Changelog). Der logische Adressraum 0x0–0x20000000 = exakt 512 MB = **die gesamte NAND** |
| SCT3288QD | DMR-Basisband (eigene FW, eigener Update-Pfad) |
| 2× WX4818N (abgeschirmt) | RF-Transceiver (VHF/UHF) |
| CC1167Q | GPS (nahe GPS-Antenne) |
| JL BP2K240-56A4 | Bluetooth (eigenes Board, eigene FW) |

Wichtig: NAND ⇒ **Bad-Block-Verwaltung** — das Geraet haelt eine
Bad-Block-Liste; kann es sie nicht lesen, testet es alle Bloecke neu
(„Checking Flash Please Wait") und **erasest dabei den gesamten NAND**
(Codeplug, Icons, Fonts, Logo, Kalibrierung!). Vendor-Hintergrund: zwei
intern verschiedene Toshiba-Flash-Varianten zwangen den FW-Fix
1.03→1.04; falsche Kombination zeigt „Flash Error!! Check&Change".

### Boot-/Power-on-Messages (Semantik, AesApp-WebCPS-Manual verifiziert)

Die FW-Strings liegen als gepackter UTF-16LE-Pool @CDD `0x16eebc`+,
index-referenziert (keine direkten Zeiger — statisches Xref endet dort;
Pool u. a. mit `uC/OS-II`-Tasknamen = Micrium-RTOS, Speex-Codec-Pfad,
USB-CDC-Deskriptoren). Bedeutung der D890UV-relevanten Screens:

| Screen | Bedeutung / Trigger | Konsequenz |
|---|---|---|
| `Booting... / Please Wait!` | normaler Start, jedes Power-on | — |
| `RADIO IS / NOT ACTIVE` | Aktivierung fehlt | Dealer |
| `Flash Error!! / Check&Change` (rot) | NAND-Chip nicht identifizierbar/antwortet nicht (vgl. Toshiba-Varianten) | Hardware-Fault, stoppt |
| `Checking Flash / Please Wait` | Bad-Block-Liste unlesbar → kompletter Selbsttest **mit Total-Erase** (Codeplug+Icons+Fonts+Logo+Kalibrierung) | danach UPDATE MODE; Kalibrierung nur Dealer |
| `Too Many / Bad Block` (rot) | zu viele defekte NAND-Bloecke | stoppt bei jedem Power-on, Dealer |
| `Program Error / Please Initialize / The Radio! / Confirm` | Codeplug faellt die Boot-Validation (Details: WRITE-SAFETY 3) | **Computer wird akzeptiert → Rewrite moeglich**; MENU = Werksreset |
| `PLEASE INPUT / THE PASSWORD!` | Power-on-Passwort aktiv; **Writes schlagen fehl bis zur Eingabe** (CPS meldet dann „Band Error!"); vergessen = Dealer (kein PC-MODE-Ausweg wie beim 878!) | Regel 2 verhindert genau diese Erasure- Falle: Passwort-Enable @OptSettings `0x3500000+0x07`, Zeichen @`0x3500920`, Sprache @`+0x05` — Erase auf `0xFF` = Passwort aktiv mit unbekanntem Wert |
| `Initialize / Radio....` | Werksreset laeuft (nach Checking Flash, Sprachwechsel, PTT+PF1+PF2 beim Einschalten oder Reset-Frage) | Codeplug wird durch Factory ersetzt |
| `Are you sure / you want to / Initialize radio? / Confirm / Exit` | Reset-Frage bei gehaltenen Tasten (PTT+PF1; nur solange „Startup Reset" aktiv) | Confirm = Werksreset, Exit = normaler Start |
| `RTC ERROR! / RTC Trying...` | RTC-Pufferbatterie leer; 3 Versuche, dann Start ohne Uhrzeit | Batterie tauschen (Dealer) |
| `Calibrate Date` | RTC wurde resetted → Datum/Zeit/Zone abfragen | setzen + MENU |
| `Rf Error!! / Check&Change` (rot) | RF-Chip antwortet nicht | Hardware-Fault, stoppt |
| `Stun` / Kill-Boot (Screen dunkel) | Remote-Stun/Kill-Kommando | Wake bzw. Dealer; s. WRITE-SAFETY 5 |

### Erase-Unit-Inventur unserer Write-Regionen (Unit = 256 KB)

Aus `flashimg.py`-Adressen × Unit-Grenzen. **Fett** markierte Units
enthalten Fremdregionen, die beim Schreiben zwingend per RMW
mitgeschickt werden muessen (sonst Erasure — s. WRITE-SAFETY 2):

| Unit | Unsere Regionen | Kritische Co-Residenten |
|---|---|---|
| `0x01000000`–`0x01F80000` (je Bank 2 Units) | Kanaele inkl. VFO-Records #4000/#4001 (@`0x1F86000`) | keine bekannt |
| `0x02000000`+ | Zonen-Memberlisten | keine bekannt |
| `0x02100000` | Scanlisten | keine bekannt |
| **`0x03480000`** | Bitmaps CH/ZONE/ZONE_HIDDEN/RADIOID/SCAN | **AlarmBitmap `0x3482e00`, AlarmData `0x3483000`, AutoRepeater `0x3483200`** (Fremd-Brick #768!) |
| **`0x03500000`** | (ZoneAChannel `0x3500400` / ZoneBChannel `0x3500600` — derzeit nicht geschrieben) | **OptionalSettings Main/Ext/APRS inkl. Sprache + Power-on-Passwort** (Passwort-Brick ohne Ausweg!) + GPSRoaming |
| `0x03600000` | Zonen-Namen | unbekannt → RMW pflicht |
| `0x03680000` | RadioIDs | unbekannt → RMW pflicht |
| `0x03700000` | BM_GROUP | unbekannt → RMW pflicht |
| `0x03780000` | RX-Gruppen | unbekannt → RMW pflicht |
| `0x03980000` | BM_CONTACT | unbekannt → RMW pflicht |
| `0x03A00000` | Kontakte (TG) | unbekannt → RMW pflicht |
| `0x03F40000` | TG_IDTAB | unbekannt → RMW pflicht |
| `0x00000000` | **niemals** (SECTOR_META-Marker + WiMo-Logo @`0x0`) | Boot-Logo! |

Sektor-Marker liegen an `+0x3FBF0`/`+0x3FFF0` **jeder** Unit — der RMW-
Pfad muss sie beim Zurueckschreiben auslassen (Regel 1 greift bereits
hart in `anytone_proto.py`).

### Icon-NAND-Karte (aus `D890UV_ICON_V101.CDI`, 32 Eintraege)

`.CDI`-Eintraege: Name (NUL-terminiert, Space-Padding) + 4× u32
{NAND-Adresse, Laenge, Offset in .CDD, Flag 0x10000}. Stock-Layout:

| NAND | Datei | Laenge | Zweck |
|---|---|---|---|
| 0x040000 | anytone.bin | 0xA000 | **Startlogo Slot „Anytone Start up"** |
| 0x04A000 | 序列号.bin (+ „选中"-Variante @0x56000) | 0xB400 | Menue/Seriennummer-Bitmaps |
| 0x063000–0x0BE000 | p_g_call, digi_main_*, point_icon, all_call, BLACK_IMAG_GPS, IMAG_a020, black_point, APRS_REC_ALL_BLACK u. a. | — | UI-Bitmaps/Icons |
| 0x0BF000 | UNICODE_ALL_12.bin | 0x180000 | Font 12px |
| 0x23F000 | UNICODE_ALL_16.bin | 0x200000 | Font 16px |
| 0x440000 | LATIN_UNICODE.bin | 0xE600 | Latin-Font |

**Pixelformat (Stock-Logo verifiziert):** RGB565 little-endian,
spalten-major, 160×128 px — Rendertest erzeugt das saubere AnyTone-Logo.
Firmware verweist direkt auf `0x00040000` (Literal-Pool @0x08146224/…3c/…6c
im Grafik-Subsystem 0x08146xxx–0x08149xxx) — der Bootloader/App laedt den
Splash also genau von dort.

**Verkäufer-Logo-Befund (2026-12-11):** Das Geraet traegt ein **komplett
eigenes Icon-Paket** des Verkäufers — alle 32 Stock-Regionen unterscheiden
sich auf Zufallsniveau (3–10 % Byte-Identitaet), d. h. nicht nur der Splash
wurde ersetzt, sondern das Paket hat ein eigenes Layout/eigene Codierung.
Konsequenzen:

1. Die Stock-Offsets gelten fuer unser Geraet **nicht 1:1** — niemals
   Stock-Offsets als Schreibziele annehmen (wir schreiben ohnehin nie dorthin).
2. Die Bytes sind im Forensik-Dump byte-exakt gesichert.
3. CPS-Boot-Modi laut Programming Guide/Manual: Picture (AnyTone) /
   Character (CPS-Text) / **Customer's Pic** — eigenes BMP via CPS →
   Tool → „Boot Image"; zusaetzlich „CH Background" (Standby-BK Picture)
   = eigenes Hintergrundbild im Normalbetrieb.

**WiMo-Boot-Logo IDENTIFIZIERT (2026-12-12, pixel-perfekt):**

- **NAND-Adresse `0x000000`** (nicht `0x40000`!), Nutzdaten `0x0`–`0x9000`
  (36864 B), danach Null-Padding bis `0xA000` (ab dort naechstes
  Paket-Element)
- Format: **RGB565 big-endian**, row-major, Zeilenbreite 128 px ×
  144 Zeilen; die Anzeige-Orientierung ist **transponiert** (im Speicher
  um 90° verdreht) → dargestellt **144×128 px** auf dem 240×320-LCD
- Pixel: Schwarz/Weiss mit **Anti-Aliasing-Grauwerten** an den Kanten
  (32 distinct Werte: 14964× schwarz, 2108× weiss, Rest AA-Graustufen)
  — also kein 1bpp-Monochrom, sondern RGB565-Graustufen
- Inhalt: IC/Chip-Umriss mit Anschlusspins oben+unten, **„WiMo" mittig**,
  Pin-1-Marker-Dreieck links unten — exakt die Nutzer-Beschreibung,
  das WiMo-Firmenlogo. Renders: `export/geraet-backups/wimo_logo_final.png`
  (4×), `wimo_logo_1x.png` (1:1). **Vom Nutzer am Geraet bestaetigt**
  (2026-12-12) — Kette „Bytes im Dump = Boot-Screen" geschlossen; das
  Logo ist damit pixel-perfekt reproduzierbar gesichert.
- Boot-Ablauf (FW-Strings @`0x0816ef68/96` + User-Beobachtung):
  „Booting…/Please Wait!"-Textscreen → **WiMo-Logo von NAND `0x0`** →
  Normalbetrieb
- Fundmethode: Kontaktbogen der kompletten Icon-Region (0x0–0x460000)
  im Seller-Pipeline-Format (BE row-major, Breite 128) — das Logo steht
  am ersten Byte des NAND und war in allen Einzelblob-Scans unsichtbar,
  weil es ausserhalb der angenommenen Splash-Geometrie/Slots liegt

**Korrektur zur Erstannahme:** die `0x40000`-Literals in der FW laden
NICHT das Boot-Logo. Die dort liegende **Galaxie** @`0x3B400`–`0x46400`
(128×176 px, RGB565 BE row-major; Sternenfeld + cyan/tefarbener Nebel +
goldene Spirale — `wimo_be_sharp.png`) wird auf dem Geraet **nie
angezeigt** (User-bestaetigt). Hypothese: „CH Background"/Standby-BK-
Picture aus dem Seller-Paket, im Normalbetrieb deaktiviert/ungenutzt.
Der Stock-`anytone.bin`-Splash @`0x40000` (RGB565 LE, spalten-major,
160×128) stammt aus dem Stock-Paket — auf unserem Geraet liegt dort die
Galaxie des Sellers. Rest der Seller-Region: eigene UI-Bitmaps (farbige
Pill-Buttons) + Font-Daten (`wimo_region_tiles.png`, `wimo_ui_zoom.png`).

### Forensisches Gesamt-Image (`forensic_dump.py`, 2026-12-11)

Komplette Kartierung 0x0–0x20000000 (1-MB-Grobscan + 64-KB-Verfeinerung
+ Dense-Read aller Datenbloecke), reine Read-Session, nicht-destruktiv:
- **284 Datenbloecke (~18,5 MB)** + 367 Muster-Proof-Bloecke + Marker,
  42,7-MB-Image in 377 s, null Fehler.
- **Aliasing byte-bewiesen**: alle 367 „55 55…"-Proof-Bloecke ueber den
  gesamten hohen Raum haben denselben SHA-256 — die hohen logischen
  Adressen sind keine echten eigenen Inhalte (MCU-Antworten fuer
  ungemappte NAND-Bereiche oder Werks-Fuellmuster).
- **Alles Reale ist erfasst**: Fonts/Bitmaps/Logo (0x0–0x410000),
  Kanaele (0xFC0000+), Zonen/Settings/Kontakte (0x02…/0x03…),
  NXDN/Satelliten/Vital (0x04A…-0x04F…), ID-DB (0x07…), diverse kleine
  NXDN-Reste (0x17FF…/0x1827…/0x1CFF…). Aufzeichnungsbereiche: FF
  (nie aufgenommen).
- Datei: `export/geraet-backups/2026-12-11_forensik.img` (gitignored,
  enthaelt persoenliche Daten).

## Memory-Map (Geraet, nicht .rdt!)

`.rdt` ist das CPS-Dateiformat (kompakt, ASCII-Namen, variable Records);
das Geraet speichert UTF-16-Namen, feste Strides, Bitmap-Verwaltung.

### Bitmaps

| Addr | Eintraege | Polaritaet |
|---|---|---|
| `0x03482a00` | 4000 Kanaele | Bit gesetzt = belegt |
| `0x03482c00` | 250 Zonen | gesetzt = belegt |
| `0x03482c20` | hidden-zone-Bitmap | — |
| `0x03482c40` | 250 Radio-IDs | gesetzt = belegt |
| `0x03482c60` | 250 Scanlisten (**nur 0–99 valide**) | gesetzt = belegt |
| `0x03701510` | 250 RX-Gruppen | gesetzt = belegt |
| `0x03980000` | 10000 Kontakte | **INVERTIERT: gesetzt = frei** |
| `0x02980800` | SMS-Bytemap | **invertiert byteweise: 0x00=used, 0xff=free** |
| `0x03402050` | 100 FM-Kanaele | gesetzt = belegt |
| `0x02084000` / `0x02084080` | Roaming-Kanaele / -Zonen | gesetzt = belegt |
| `0x03585600` / `0x03585620` | AES- / ARC4-Keys | gesetzt = belegt |

Bit-Kodierung: Eintrag `i` → Byte `i/8`, Bit `i%8` (LSB-first).

### Daten-Regionen

| Addr | Inhalt | Record/Stride |
|---|---|---|
| `0x01000000` | **Kanaele**, 32 Bänke à 128, Bank-Stride `0x80000` | 0x80 B (Name UTF-16[16] @+0x44, Extension inline @+0x40, ARC4-Key-Idx @+0x3d, Scrambler @+0x3e/3f, txColorCode @+0x43) |
| `0x01f81000` / `+0x80` | VFO-A- / VFO-B-Kanal | 0x80 B |
| `0x02000000` | Zonen-Memberlisten, Stride `0x200` | u16-Kanalindizes |
| `0x03600000` | Zonennamen, Stride `0x40` | UTF-16 |
| `0x02100000` | Scanlisten (max. 100), Stride `0x200` | Name UTF-16 @+0x0e, 100 Member u16 @+0x30, Revert @+0xf8 |
| `0x03680000` | Radio-IDs, Stride `0x40` | Name UTF-16 @+0x04; Primary-ID @`0x03684000` |
| `0x03780000` | RX-Gruppen, Stride `0x200` | Record 0x120, Name @+0x100, Member = TG-Bankslot-Indizes u32 LE, unused `ffffffff` |
| `0x03a00000` | Kontakte, 10 Bänke à 1000, Bank-Stride `0x80000` | **0xc8 B**: type @+0, alert @+1, number BCD **big-endian** @+2, name UTF-16 @+6 |
| `0x03f00000` | ContactIdTable („Contact Map") | 16 B/Eintrag: (BCD-ID<<1)\|isGroup @+0, Index @+4, 8 B FF-Padding, Terminator 16× `ff` |

**Objekt-Record-Layouts (Kanäle/Zonen/Scanlisten/RX-Gruppen/Kontakte/Radio-IDs,
inkl. Padding-Konventionen, VFO-Bits 4000/4001 und Verifikationsstatus):
`docs/flash-layout.md`** — byte-exakt durch den Golden-Test bewiesen.
| `0x02980000` | SMS-Indexliste (0x10-Stride) +0x640 | CPS liest 0x640, schreibt 0x50 |
| `0x03180000` | SMS-Texte, 5 Bänke à 20, Bank-Stride `0x80000` | Bank 0x800 B |
| `0x03400000` | FM-Rundfunk-Kanaele (100) + FM-VFO @`0x03402000` + Bitmap @`0x03402050` | |
| `0x03480000`+ | 5-Tone IDs (100×0x40) / Settings / Functions; 2-Tone analog @+0x2000…; DTMF-Settings @`0x03481e00` | |
| `0x03483200` | Auto-Repeater-Offset-Frequenzen | |
| `0x03482e00` / `0x03483000` | Alarm-Settings + Digital-Extension | je 0x30 |
| `0x03500000` | **General Settings, 0x200 B** (SQL-Pegel, Boot-Kanal/Zone @+0xd7–db, Timezone …) | |
| `0x03500400` | Zone-A/B-Kanal-Listen | |
| `0x03500800` | DTMF-ID-Liste | |
| `0x03500900` | Boot-Settings, 0x60: Intro1 UTF-16 @+0x00, Intro2 @+0x20, Passwort ASCII @+0x40 | |
| `0x03501000` | APRS-Settings, 0xca B | |
| `0x03501200` | FM-APRS-Message, 40 UTF-16-Zeichen +0x52 | |
| `0x03501280` | GPS-Info-String (+0x30); `0x03502000` GPS-Roaming (+0x500) | |
| `0x03580000`+ | AES-Keys @+0x0, ARC4 @+0x4000, DMR-Basic-Keys @`0x03585000` (32×2 B), Enhanced @`0x03585100` (Stride 0x28), Bitmaps @`0x03585600/20` | |
| `0x03700000`+ | Analog-Quick-Calls (+0x100), Status-Messages 32×0x40 @+0x100, HotKeys 18×0x30 @+0x1000 — Gesamtspanne 0x1530 | |
| `0x03880000` | Airband-Kanaele (256); Zonen (16) @`0x03888000` | |
| `0x02080000` | Roaming-Kanaele (250×0x40); Zonen (64) @`0x02085000` | |
| `0x04a80000` | Satelliten-Config (25 Sats, Kepler-Elemente) | |
| `0x04b00000` | NXDN-Settings/Keys/State-Messages (+0x000/+0x200/+0x400) | |
| `0x04b80000` / `0x04ba0000` | NXDN-RX-Group-Listen + Bitmap | |
| `0x04c80000` | TG-Whitelist — CPS schreibt sie, das Geraet ignoriert sie (werkzurueckgesetzt = erased) | |
| **`0x04f00000`** | **Vital: Kalibrierung/Tune-Bank (live)** — Oszillator-Trim, Power-Referenzen/-Tabellen, Squelch-/Meter-Referenzen, Tracking-Filter, DC-Offsets. Werksindividuell, **unwiederbringlich**. Live-Marker `55 55 AA AA` an +0x3FFFC | READ-ONLY |
| `0x04f40000` | Vital: Tune obere Unit — das Geraet **lenkt Reads auf LocalInfo um** (as-returned, keine B-Kopie) | READ-ONLY |
| **`0x04f80000`** | **Vital: LocalInfo (live)** — Serial @+0x30, Band/Range-Code @+0x03, Stun/Kill @+0x00/+0x01, Band-Passwort @+0x0B | READ-ONLY |
| `0x04fc0000` | Vital: LocalInfo obere Unit | READ-ONLY |
| `0x07000000`+ | **Anrufer-ID-Datenbank** (DMRDigitalContactList) — eigene riesige Bank, block-gehoppt, NICHT bitmap-markiert (daher nicht im Normal-Backup). Details unten | `contacts-write`/`contacts-info` |
| `0x18000000`+ | NXDN-TG/Kontaktliste (Index/Set/Records/Order, 4 Units) — Kopf wird gelesen | |

### Anrufer-ID-Datenbank (`0x07000000`+, „DigitalContact huge bank")

Layout (codeplug-studio `memory-layout.md`/`digital-contacts.md` — aus
Emulator-Laeufen der echten V1.05-Firmware; Record-Format zusaetzlich auf
unserem Geraet verifiziert: BCD `02 62 25 81` + UTF-16LE „DL9FHX"):

- **Meta** @`0x07000000` (0x10 B): u32LE `count` @+0, u32LE `end` @+4
  (physische, gehoppte Adresse **hinter** dem letzten Datenbyte), 8 B pad.
- **Order** @`0x07080000`: 8 B/Eintrag — u32LE key = BCD-Bytes als
  big-endian-int **× 2** (+0, private), u32LE linearer Datenoffset.
  Sortiert nach key, dedupliziert; ungerade Anzahl → ein `FF×8`-Pad.
  Block-Hopping: Block `0x3e800`, Stride `0x80000`.
- **Data** @`0x07900000`: variable Records back-to-back. Block-Hopping:
  Block `0x30d40`, Stride `0x80000`.
- **Record**: `[callType(0=private), callAlert(0=none), BCD-ID 4 B]` +
  sechs UTF-16LE-Strings, je `00 00`-terminiert (kein Laengenfeld):
  **name(16), city(15), callsign(8), state(16), country(16), remark(16)**.
- **Hop-Mapping**: logisch `i` → phys `base + floor(i/blocklen)*stride
  + i%blocklen`. Bloecke sitzen am Anfang der A-Haelfte je Erase-Unit;
  Sektor-Marker (`+0x3fbf0`/`+0x3fff0`) liegen dahinter und werden nie
  beruehrt. Letzter Record mit `FF` auf 16 B gepaddet.
- BCD-Encoding: Dezimalziffern 0-padding auf 8, je Ziffernpaar ein Byte
  („BCD-as-hex"): 2622581 → `02 62 25 81`.

**Warum nicht via CPS?** (HW-experiment 2026-12-11): Der CPS-Import von
`DMRDigitalContactList.CSV` laeuft („Import Complete!") und die `.rdt`
waechst um die obfuskierte Kontaktsektion (~1 MB fuer 24,8k Eintraege).
Aber: Beim **Oeffnen** laedt die CPS die Kontakte nicht zurueck, und
„Write To Radio" schreibt eine **leere** Bank (Meta `count=0`). Das
Write-Objects-Formular hat zudem nur eine „NX Digital Contact List"-
Checkbox (NXDN). → Die Bank flasht `anytone_proto.py contacts-write`
direkt: packen → 16-B-Frames aufsteigend → END/Reboot (**danach kopiert
das Geraet intern — Display zeigt Fortschritt, nicht stoeren**,
Zwangspause eingebaut) → Cross-Session-Verify (Meta+Order+Data linear
byte-exakt). Kapazitaet: 500.000 Eintraege (Vendor).

Limits: 4000 Kanaele (128/Bank), 250 Zonen, 250 Radio-IDs, 250
RX-Gruppen, 100 valide Scanlisten à 100 Member, 250 Roaming-Kanaele,
64 Roaming-Zonen, 256 Airband, 100 FM, 10000 Kontakte, 25 Satelliten.

## Image-Format (`backup`/`restore`)

```
8 B   Magic "D890IMG1"
4 B   json_len (u32 LE)
…     JSON-Manifest: {created, model, version, bands,
                      segments: [{addr, size, sha256, desc}]}
…     Payload: Segmentdaten in Manifest-Reihenfolge
```

`restore` schreibt alle Segmente zurueck, sortiert, und ueberspringt
die Sektor-Management-Bloecke (s. o.). `--dry-run` zeigt den Plan ohne
Writes. Segment-Hashes werden beim Laden geprueft.

## Bedienung

```
python tools/anytone_proto.py info                  # Identify only
python tools/anytone_proto.py backup backup.img     # Vollbackup
python tools/anytone_proto.py restore backup.img --dry-run
python tools/anytone_proto.py restore backup.img    # zurueckschreiben
python tools/anytone_proto.py read 0x3500000 0x200 settings.bin
python tools/anytone_proto.py segments              # Segmenttabelle
python tools/anytone_proto.py contacts-info         # ID-DB: count/end
python tools/anytone_proto.py contacts-write DMRDigitalContactList.CSV --dry-run
python tools/anytone_proto.py contacts-write DMRDigitalContactList.CSV
```

Port wird per VID:PID auto-detektiert; `--port COM3` bzw.
`--port /dev/ttyACM0` erzwingt einen Port.

### Good-Practice-Regel (fest eingebaut, nicht abschaltbar)

**Vor jedem schreibenden Zugriff** (`write`, `restore` ohne `--dry-run`)
laeuft automatisch:

1. **Pflicht-Vollbackup** des Geraets nach
   `export/geraet-backups/YYYY-MM-DD_HHMMSS_D890UV_<fw>_pre-write|pre-restore.img`
   — die Sicherung, mit der nichts unwiederbringlich kaputt geht.
   **Inklusive der vier Vital-Units** (Kalibrierung + LocalInfo, je
   256 KiB), die jeweils **zweimal gelesen und verglichen** werden —
   ein instabiler Read ist ein harter Fehler, kein Backup wird
   geschrieben. Vor jedem Backup laeuft der Stun/Kill-Guard.
2. **Referenz-Gegenpruefung** (bei `restore`): das frische Backup (= exakter
   Geraetezustand) wird byteweise gegen das Ziel-Image gediffed und die
   Anzahl/Beispiele der Unterschiede ausgegeben, bevor irgendetwas
   geschrieben wird.
3. **Re-Read-Verifikation** nach dem Schreiben **in einer neuen Session**
   (END + Reboot + Re-Enumeration; In-Session-Reads waeren ungueltig und
   ein R-nach-W verhindert den Commit — s. Session-Semantik): jeder
   geschriebene 16-B-Block wird gelesen und mit den Solldaten verglichen;
   bei Mismatch endet das Tool mit Fehlercode + Hinweis aufs Backup.

Damit ist jede Schreiboperation jederzeit rueckabwickelbar: der Stand
vorher liegt als Image, der Stand nachher ist verifiziert.

Hinweis Sensitivitaet: ein Backup-Image enthaelt ggf. den BrandMeister-
AirSecurity-Seed (Settings +0x220..+0x23F) und die Geraete-Serial —
Images nicht oeffentlich teilen.

## Verifikationsstand

- Offline: `tools/test_anytone_proto.py` — 36/36 PASS (Frames,
  Checksummen, invertierte Bitmaps, Segmentplan, Image-Roundtrip,
  Tail-Guard, Read-Size-Negotiation + Fallback, Vital-Skip im Restore,
  Vital-Doppelread-Mismatch, Stun/Kill-Guard, Diff/Verify).
- **Hardware 2026-12-11: PASS.** `info` meldet `D890UV vV100,
  bands=0x00` (Revision in der Write-Whitelist; Band-Byte 0x00 = Mode 0
  Commercial Europe — direkte Bestaetigung der Bandsperre-Umstellung;
  matcht LocalInfo+0x03=0). Vollbackup `export/geraet-backups/
  2026-12-11_erstes-hw-backup.img` (1.512.142 B, 918 Segmente) in
  **20 s** — 0xf0-Read-Negotiation funktioniert auf echter Hardware.
  Bitmap-Zaehlung: 798 Kanaele, 43 Kontakte, 45 Zonen, 12 Scanlisten,
  41 RX-Gruppen = exakt der geflashte v0.20.0-Stand. Aus dem Image
  dekodiert: alle 12 Scanlisten mit Namen/Memberzahlen (PRS-1 SC 80
  Member …), alle 12 `-DL`-Zonen, Kanaele (PRS-01 @0x01000000 …),
  LocalInfo (Stun/Kill=00/00 gesund, Serial lesbar). Vital-Units
  stabil (zwei unabhaengige Laeufe → identische SHA-256).
  Auffaelligkeit: auf FW 1.04 liefert `vital-tune-b` eigene Bytes
  (nicht die LocalInfo-Umlenkung der V1.05-Literatur); `vital-local-info`
  und `vital-local-info-b` sind identisch.
