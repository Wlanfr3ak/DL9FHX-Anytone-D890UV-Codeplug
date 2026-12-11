# Firmware-Internals D890UV (FW 1.04) — statische Analyse

Stand: 2026-12-12. Quelle: `D890UV_V1.04_20260305.CDD` (1.674.504 B,
sha256 `e6814f9d…`), Vendor-Paket unter `C:\Users\fabia\Downloads\D890UV_V1.04`.
Vollständiger String-Katalog (ASCII + UTF-16LE mit Adressen):
`analysis/fw-strings.txt` (generiert, ~3.300 Einträge).

**Methodik-Disclaimer:** Reine statische Binäranalyse (Strings, Tabellen,
Konstanten, Entropie) — **keine Disassemblierung**. Alles hier ist
„vorhanden im Image", nicht „verifiziert im Ablauf". Ghidra-Tiefgang
(Funktions-XRefs um die Fundstellen) ist als Folgeschritt eingeplant.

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

## Folgeschritte (optional, nach Bedarf)

1. **Ghidra-Import** des .CDD (ARM Cortex-M33, Basis `0x08000000`) —
   Funktions-XRefs um die Fundstellen: Testmodus-Entry, Recording-Format,
   Satelliten-Propagator, Boot-Key-Kombis. Projekt-Pfad analog zum
   CPS-Projekt (`C:\Users\fabia\ghidra-projects\`).
2. Recording-Region empirisch lokalisieren (Gerät nötig).
3. Wire-Capture des „Record USB Mode" (usbmon/Wireshark + CPS).
