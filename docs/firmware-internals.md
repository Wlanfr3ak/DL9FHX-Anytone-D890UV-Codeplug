# Firmware-Internals D890UV (FW 1.04) — statische Analyse

Stand: 2026-12-12. Quelle: `D890UV_V1.04_20260305.CDD` (1.674.504 B,
sha256 `e6814f9d…`), Vendor-Paket unter `C:\Users\fabia\Downloads\D890UV_V1.04`.
Vollständiger String-Katalog (ASCII + UTF-16LE mit Adressen):
`analysis/fw-strings.txt` (generiert, ~3.300 Einträge).

**Methodik-Disclaimer:** Statische Binäranalyse (Strings, Tabellen,
Konstanten, Entropie) plus — seit 2026-12-12 — **Ghidra-Disassemblierung**
(s. Kapitel „Ghidra-Tiefgang"). Aussagen sind „vorhanden/im Code verifiziert",
nicht „auf Hardware im Ablauf beobachtet".

## Grundstruktur

- **Unverschleiertes, ungepacktes Raw-Image** — keine Krypto/Obfuscation.
  Datei = Flash-Abbild, gemappt ab `0x08000000` (STM32-Flash-Basis);
  Datei-Offset = Flash-Adresse − `0x08000000`.
- **Klassische Cortex-M-Vektortabelle** @`0x08000000`: Initial-SP
  `0x20025ed8`, Reset-Handler `0x0800c24d` (Thumb-Bit), NMI/HardFault dahinter.
- MCU: **STM32U575** (Cortex-M33, nur single-precision-FPU — Doubles in
  Software emuliert), RTOS **uC/OS-II** (Tasknamen `uC/OS-II Idle/Stat/Tmr`
  im Image), USB über **STM32 Virtual ComPort** (CDC-Deskriptor-Strings).

### Entropie-Karte (16-KiB-Blöcke)

| Bereich | Entropie | Interpretation |
|---|---|---|
| `0x08000000`–`0x0812c000` (~1,15 MB) | ~6,0–6,4 | ARM-Thumb-2-**Code** |
| `0x08130000`–`0x08144000` | ~6,9–7,0 | dichte Tabellen/Konstanten (u. a. TLEs, AT-Kommandos) |
| `0x08150000`–`0x08164000` | ~7,42 | sehr dicht — **Speex-Codebooks**/Lookup-Tabellen |
| `0x08168000`–`0x0817c000` | ~3,6–5,9 | **UTF-16-Message-Katalog** (Wide-Chars = halbe Nullbytes) |
| `0x08180000`+ | ~7,3 | weitere dichte Tabellen (Fonts/Lookup) |

## Die „Magie" — was im MCU tatsächlich gerechnet wird

### 1. Speex (Narrowband-CELP) — der Recording-Codec

`../SPEEX/nb_celp.c` + Speex-Assert-Strings (`SUBMODE(ltp_quant)`,
`innovation_quant` …) + `narrowband` + dichte Codebook-Tabellen
@`0x08150000`+. **Speex ist Open Source** — daraus folgt:

- Die „500 Hour Record"-Aufzeichnungen sind **Speex-NB-kodiert** (8 kHz,
  CELP). Falls Aufzeichnungen im NAND existieren, sind sie mit freien
  Dekodern (speexdec/ffmpeg) prinzipiell **rekonstruierbar**.
- UI-Bestätigung des Features: `Recording...`, `Record?`, `Local Record`,
  `Record File`, `Record Delete`, `Record Playing`, `Record Switch` —
  und **`Record Send`** (Aufzeichnungen werden auf Knopfdruck **gefunkt**).
- `Record USB Mode`/`PC RECORD` — ein dedizierter USB-Modus für Aufzeichnungen
  existiert (unvermessen — Kandidat für eine spätere wire-capture-Session).
- Offen: NAND-Position der Aufzeichnungen (nicht im Backup — nie benutzt?
  Empirischer Pfad: kurze Aufzeichnung am Gerät → Dump → diffen).
  Auffällige Konstante `1015808.0` = 0xF8000 = **992 KiB** — möglicherweise
  die Recording-Area-Größe (unbewiesen).

### 2. Satelliten-Prediction — mit Werks-TLEs im Image

- **Hardcodierte TLEs** (ASCII, epoch 24205.x) für die Werks-Satelliten —
  die Werte decken sich 1:1 mit den Satelliten-Records auf dem Gerät
  (AO-27: epoch `24205.55911311`, incl `98.7863`, RAAN `258.7100` …).
  Das erklärt, woher ein frisch initialisiertes Gerät seine Keps hat —
  und **warum sie veralten**: Werks-TLEs sind eingefroren; unsere
  Satellite-Codec-Pipeline (v0.37.0) kann sie aktualisieren.
- Mathe-Konstanten: `π/2`, `π`, `2π` als Doubles @`0x08136958`, Cluster
  `180.0/3.141593/360.0` @`0x08008a68`, Lat/Lon-Grenzen `90.0/−180.0`
  @`0x0801d068`.
- **Keine klassischen SGP4-Konstanten gefunden** (xke/ck2/ck4/xj3/qo/s/
  xkmper weder als f64 noch als Fixed-Point): Der Propagator ist vermutlich
  ein vereinfachter Kreisbahn-Rechner (mittlere Bewegung → Umlaufzeit,
  sphärische Geometrie für Az/El) statt vollem SGP4 — für AOS/LOS-
  Vorhersage auf Minuten genau ausreichend. UI: `Satellite`,
  `Predicting`, `TOT Predict`, `Satellite/PACsat`, `Sate Num:`.

### 3. APRS — inkl. Wetter-Parsing

Parser-Strings für **APRS-Wetterberichte**: `BARO:`, `GUST:`,
`=Humidity:`, `Rain1Hr:`, `Rain24Hrs:`, `Rian-Mn:` (sic — Tippfehler
im Firmware-String), `Temp:`, `Wind DIR:`, `WindSpeed:`, `TIME MDHM:`.
Report-Klassifikation im UI: `NMEA Report:`, `WX Report:`,
`Undef Report:`, `Status Report:`, `Telemetry:`, `Third-party:`.
Plus `APRS PassAll` (Filter-Modus) und die Template-Zeile
`My current GPS position is`. Hardcodiertes **NMEA-Testframe**
`$GPRMC,015857.000,A,2458.1856,N,11838.3059,E,…` — Koordinaten in
**Xiamen, China** (24,58 N / 118,38 E) — Vendor-HQ-Region (Qixiang).

### 4. Bluetooth-Modul — AT-Kommandos mit DSP-Parametern

Vollständige AT-Kommando-Tabelle (UART → BT-Audio-Modul) @`0x0813dd98`+:
`VER?`, `CONN?/CONN=`, `PIN?/PIN=`, `LENAME?/LENAME=` (BLE-Name),
`DNAME=`, `SCAN=1`, `LESCAN=2`, `HFDISCOVER=1`, `DISC=000000000000`,
`LEDISC=000000000000`, `AUDIO=0/1`, `MICEN=0/1`, `SPKEN=0/1`,
`AGHF?/AGHF=1/0`, **`MICGAIN=`**, **`SPKGAIN=`**, **`NSSUPPRESS=`**,
**`NSAGGRESS=`**, `PTTLPMT=`, `ATEST=1`, `ADATA=01,`/`ADATA=00,`,
Antworten `+DATA:`/`+ADATA:`/`+RADIO OK`.

**Erkenntnis:** Das BT-Modul hat eine eigene Audio-DSP-Kette mit
**parametrierbarer Noise-Suppression und Mic/Speaker-Verstärkung** —
wer BT-Audioqualität am Gerät erlebt, hängt an diesen Reglern.
(Nicht user-zugänglich — MCU-intern; aber die Knöpfe existieren.)
UI-Seite: `Set BT`, `RESET BT`, `For BT`.

### 5. Was NICHT im MCU ist (definitive Negative — wertvoll dokumentiert)

- **Kein AES** im Haupt-MCU (keine S-Box im gesamten Image) — Encryption
  passiert im SCT3288 oder ist unimplementiert; die UI kennt dennoch
  `Encrypt 1`–`Encrypt 32` (32 Schlüssel-Slots).
- **Keine CTCSS/DCS/DTMF-Ton-Tabellen** — weder als u16/f32/f64 noch als
  Integer×10/×100. Ton-Erzeugung/-Dekodierung sitzt in den Peripherie-Chips
  (WX4818N/SCT3288); der MCU sendet nur Indizes (konsistent zum Kanal-Record-
  Layout). Folge: keine Möglichkeit, Tonparameter im MCU zu beeinflussen.
- **Kein CW/RTTY/PSK/SSTV** — keine Decoder oder Modi dieser Art im Image
  (der einzige „CW"-String war Zeichenrauschen).

## Versteckte/verifikationswürdige Funktionen im UI-Katalog

- **Testmodi**: `TEST MODE`, `TEST STANDARD`, `TEST GPS`, `TEST BHT`,
  `Set DSP` — Entry-Sequenzen statisch nicht bestimmbar (Ghidra-XRef oder
  Tastenkombi-Empirie nötig).
- **Modus-Screens**: `PC READ`/`PC WRITE`/`PC MODE`/`UPDATE MODE`/
  `BOOT MODE`/`This is Boot Mode`/`Enter Boot`/`Record USB Mode`.
- **Boot-Fehler-Taxonomie** @`0x0816eebc`+: `RTC ERROR!`, `RTC Trying...`,
  `for Sct!!!` (SCT3288-Ansprech!), `Rf Error!!`, `Flash Error!!`,
  `THE PASSWORD!`, `The Radio!`, `Booting...`, `Please Wait!`,
  `Checking Flash`, `Bad Block`, `Program Error`, `Initialize radio?`,
  `Please Initialize`, `Do Not Power Off`, `Copying Data`.
- **NOAA-Wetterfunk**: `NOAA FUNC`, `NOAA Scan...`, `NOAA Moni`,
  `WX Service`, `NOAA CH/KNL` — eigener 162-MHz-Wetterscan/Monitor
  (US-Dienst, für NZ nutzlos, aber Feature existiert).
- **Man-Down**-Alarm (Liegealarm), `Lone Worker` existiert im Kanal-Record.
- **Hot Keys**: `Hot Key 1`–`6` mit PF1/PF2 Short/Long-Belegung
  (`PF1 Short:`, `PF2 Long:` …).
- **`Upload Freq 1`–`7`** — Multi-Frequenz-Upload-Feature (vermutlich
  Satelliten-Transponder-Sequenzen).
- **Mehrsprachigkeit**: Englisch + **Türkisch** im Katalog
  (`Telsiz ID`, `Deniz Feneri` = „Leuchtturm", `bulunamad` …) — weitere
  Sprachen vermutlich font-indiziert.
- `890#` — das Band-Password ist auch im Firmware-Zeichensatz verankert.
- `D890QX CMD 002/003/004/008/009` — Kommando-IDs zum Vendor-Protokoll
  (QX = Qixiang) — unvermessen.

## Möglichkeiten, die sich daraus ergeben (ehrlich bewertet)

| Entdeckung | Realisierbar? |
|---|---|
| Aufzeichnungen aus NAND als Audio rekonstruieren | **Ja, prinzipiell** — Speex ist offen. Pfad: Aufzeichnung am Gerät → Dump → Region lokalisieren → Frame-Format vermessen → speexdec. Empirisch, braucht Gerät |
| Satelliten-Keps aktualisieren | **Ja — Pipeline existiert** (v0.37.0 Codec). Werks-TLEs im Image sind eingefroren → frische TLEs schreiben ist ein echter Mehrwert (Config-Schema-Erweiterung ausstehend) |
| BT-Audio DSP-Tuning (Mic-Gain/Noise-Suppression) | Prinzipiell — würde ein RE der MCU→BT-Kommando-Auslösung brauchen; kein User-Pfad |
| Record USB Mode vermessen | Wire-Capture mit CPS nötig — könnte Aufzeichnungen direkt über USB liefern (eleganter als NAND-forensik) |
| Testmodi nutzen | Entry-Sequenzen unbekannt — Ghidra-XRef oder Tasten-Empirie; Nutzen fraglich |
| CW/andere Modi aktivieren | **Nein** — nicht vorhanden, Firmware-Patching bleibt tabu (s. wilde-todo) |

## Ghidra-Tiefgang (2026-12-12)

Das Image wurde vollständig disassembliert und auto-analysiert. Ergebnisse
und Arbeitsdateien: `analysis/ghidra/` (`oracle.txt`, `report.txt`,
`tablemap.txt`, `engine_rank.txt`, `functions.txt`); Decompile-Dumps und
Scripts liegen außerhalb des Repos unter `C:\Users\fabia\ghidra-out\fw\`
bzw. `C:\Users\fabia\ghidra-inputs\`, Ghidra-Projekt `D890UVFW` unter
`C:\Users\fabia\ghidra-projects\`.

### Import-Rezept (Ghidra 12.2, headless)

```
analyzeHeadless <projdir> D890UVFW -import D890UV_V104.CDD \
  -processor ARM:LE:32:Cortex -loader BinaryLoader -loader-baseAddr 0x08000000 \
  -postScript <script> -scriptPath <dir>
```

- `ARM:LE:32:Cortex` = Thumb little-endian — Disassemblierung sauber
  (47k `movw` + 46k `movt` = typische Thumb-2-Constant-Loads).
- **Fallstrick:** `-loader-baseAddr` platziert den Memory-Block korrekt bei
  `0x08000000`, lässt die imageBase-*Property* aber auf 0. **Kein
  nachträgliches `setImageBase()`** — das verschiebt den Block ein zweites
  Mal (alle Funktionen landeten bei `0x100xxxxx`; musste neu importiert
  werden).
- Auto-Analyse: **3.758 Funktionen, ~432.000 Instruktionen**. Vektortabelle
  @`0x08000000`; Reset-Handler `0x0800c24c` disassembliert sauber
  (SRAM-Init, dann Tabellen-Lookup `ldr.w [r0, r1, lsl #3]` @`0x0815bf50`,
  stride 8).

### .CDI/.spi entschlüsselt

`D890UV_V1.04_20260305.CDI` (278 B): 256-Byte-Dateinamenfeld
(`D890UV_MAIN.bin`, NUL/Space-padding), dann u32-LE-Felder:
**Update-Start `0x0800c000`** @`0x100`, **Länge `0x198d08`** @`0x104`
(= Dateigröße − 0xC0), `0`, `1`, `0`. Bedeutung: **Der CPS/Bootloader-
Updater programmiert nur den App-Bereich ab Flash `0x0800c000`** — die
ersten 48 KiB (`0x08000000`–`0x0800bfff`, Vektortabelle + Boot/Update-Code
mit `BOOT MODE`/`UPDATE MODE`) sind eine geschützte Bootloader-Region, die
bei User-Updates nie angefasst wird. `.spi` (51 B) enthält nur die
Ident-Strings `D890UV  V100`.

### Referenzierung — wie der Code an Strings/Tabellen kommt

- **Keine direkten XRefs auf Strings**: Adressen werden per
  `movw`/`movt`-Immediate-Paar oder LDR-Literal-Pool geladen; Ghidras
  Reference-Manager erzeugt dafür keine Einträge. Lösung: eigenes
  „Konstanten-Orakel" (Script `FwHarvest2.java`), das alle movw/movt-Paare
  rekonstruiert und LDR-Pools auflöst → **1.212 tatsächlich referenzierte
  Image-Adressen mit Code-Sites** (`analysis/ghidra/oracle.txt`).
- **UI-Strings sind deskriptor-basiert**: Tabellen mit Einträgen
  `{u32 string_ptr, u8 param1, u8 param2}` (stride 8), indiziert über den
  **Sprach-Index `DAT_200148e5`** — die UI ist strukturell multilingual
  (EN/TR im Katalog). Zeiger zeigen mitunter mitten in Strings (Speicher-
  optimierte, überlappende Layouts).
- Menü-Navigation ist eine **Zustandsmaschine**: `DAT_20004248` =
  Menü-Ebene, `DAT_2000424c` = Submenü, `DAT_20004240` = Cursor.
  Zentrale Engine `FUN_0809367c` (170 referenzierte Konstanten), weitere
  Render/Dispatch-Engines `FUN_0809ada4` (138), `FUN_0808f550` (107),
  `FUN_080a1878` (94) — Rangliste in `engine_rank.txt`, Decompiles in
  `ghidra-out/fw/engine_*.txt`.
- **uC/OS-II Message-Passing** sichtbar: Posts mit Event-IDs wie
  `0x89000`/`0x8a000`/`0x601e7` (`FUN_08026fb0`/`FUN_08023720` …).
- RAM-Karte (emergent): `0x20004xxx` UI-State, `0x20014xxx`
  Config-Mirror/Language, `0x2001axxx` div. State, SRAM-Spitze
  `0x20025ed8` (Initial-SP).
- Im Klartext referenziert u. a.: UTC-Zeitzonen-Tabelle (`UTC-03:00` …
  `UTC+07:00`), `Encrypt 1`–`Encrypt 32`, Band-Labels `136-174` /
  `430-440 144-146` / `144-146` (Frequenzbereich-Anzeige), APRS-Status-
  Felder `SQTHV1A:`/`AHU:`, türkische Menübäume (`Kanal Ayarlar` …).

### Was der Tiefgang (noch) nicht liefert

- **Entry-Sequenzen der Testmodi**: Menüeinträge werden per Index-Dispatch
  erreicht, nicht über direkte Zeiger — die Kette Tabelle→Menü-ID→Handler
  ist iterative Folgarbeit (interaktives Ghidra oder Tasten-Empirie).
- AT-Parser-Funktion, Recording-Frame-Format, Satelliten-Propagator:
  identifizierbar über das Orakel, aber noch nicht decompiliert verifiziert.

## Folgeschritte (optional, nach Bedarf)

1. **Interaktives Ghidra** auf Projekt `D890UVFW`: Menü-Dispatch-Kette
   verfolgen (Descriptor-Tabelle → ID → Handler), Testmodus-Entry,
   Recording-Format, Propagator. Orakel-Script `FwHarvest2.java` ist
   wiederverwendbar.
2. Recording-Region empirisch lokalisieren (Gerät nötig).
3. Wire-Capture des „Record USB Mode" (usbmon/Wireshark + CPS).
