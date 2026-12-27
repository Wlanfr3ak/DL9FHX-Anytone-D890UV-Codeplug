# Codeplug-Generator – AnyTone AT-D890UV

Generator und Werkzeugsammlung zum Erstellen, Verifizieren und **direkten
Schreiben** eines konfigurierbaren, dokumentierten Codeplugs für das
**AnyTone AT-D890UV** Handfunkgerät (**Firmware 1.04**, CPS `D890UV_1.04`
— Firmware-Pin aus Verkäufer-Abmachung, keine FW-Updates).

Das Projekt entstand aus dem Wunsch nach einem **pflegbaren** Codeplug:
Statt Kanäle mühsam in der CPS zu tippen, werden alle Frequenzen aus
Datenquellen und statischen Tabellen erzeugt – über eine Review-Maske
auswählbar – und als CPS-kompatible CSV-Importe sowie direkt als
`.rdt`-Patch ausgegeben. Seit v0.21 kann das Gerät zusätzlich
**vollständig ohne CPS** gelesen und beschrieben werden
(`tools/anytone_proto.py`, Linux-tauglich, reines Python + pyserial) –
inkl. Pflicht-Backup vor jedem Schreibzugriff.

> **Hinweis:** Für den Sendebetrieb im Amateurfunkdienst ist eine
> Amateurfunkzulassung erforderlich. Das Gerät ist bandoffen
> (TEST MODE, siehe `docs/bandsperre.md`) – der Export setzt daher
> **kein `PTT Prohibit`** mehr auf den Empfangsdiensten (Seefunk,
> lizenzfreie Bänder u. a.); die Sendefreigabe liegt beim Betreiber.
> Reine Downlink-Dienste ohne Sendegegenstelle (Wettersonden,
> Satelliten ohne Uplink) bleiben RX-only. Alle Frequenzdaten vor
> Nutzung prüfen – keine Gewähr für Vollständigkeit oder Aktualität.

## Features

- **Gebietsauswahl:** Stadt/Bundesland oder Locator + Radius, je Region
  konfigurierbar – inkl. Nicht-DE-Regionen über `dxcc` (z. B. `zl` für
  Neuseeland; eingebaut: `NZ-NORD`/`NZ-SUED`)
- **Betriebsarten:** Analog FM, DMR (BrandMeister-TGs, Color Code,
  Timeslots, RX-Gruppen, Radio ID), NXDN (Grundgerüst)
- **RX-Empfangsdienste:** UKW-Rundfunk (FM.CSV), Flugfunk AM (Airband),
  Seefunk/Marine-VHF, Satelliten, **Wettersonden** (400–406 MHz,
  nach Startort benannt – zum Hören und Peilen)
- **Lizenzfreie Dienste:** LPD433 (69), Freenet (6), PMR446 (16) –
  immer am Anfang der Kanalliste, TX frei (bandoffenes Gerät)
- **Review-Maske:** `export/review.html` – optische Kontrolle aller
  Kandidaten, Abwahl + Umbenennen vor dem Export; unverifizierte
  Daten mit ⚠ markiert
- **Scanlisten je Dienst** mit Auto-Split (>50 Mitglieder) –
  werden **direkt ins `.rdt` injiziert** (der CPS-CSV-Import für
  Scanlisten ist defekt – `rdt_scanlist.py` umgeht ihn)
- **Regionale + netzspezifische DMR-TG-Profile** (`dmr_channels_by_region`,
  `dmr_channels_by_network`): deutsche BM-TGs für DL-Relais, ZL-TGs
  (530 National, 5301–5304, XLX-Bridges) für Neuseeland, eigenes MARC-Profil
  für ZL-TRBO (statisch provisionierte TGs: TS2 TG530/TG9, TS1 TG1/TG13/TG8)
- **„Nachhause-Zonen"** (`dmr_channels_home`): jedes BrandMeister-Relais
  bekommt eine Extra-Zone `<CALL>-DL` mit den DL/SH-Talkgroups auf TS1
  (TG262 DL, HH-SH, OH-Nord/Süd …) – dynamisches Aufmachen beliebiger
  TGs funktioniert nur auf BM, nicht auf ZL-TRBO
- **Zonennamen mit Ort:** DMR-Zonen heißen `<CALL> <ORT>` (z. B.
  `ZL2JA WANGANUI`, `-DL`-Zonen `ZL2AB-DL NEW PLY`) – im 16-Zeichen-Feld
  smart gekürzt
- **Pi-Star-Hotspot** als eigene Zonen (`PISTAR` ZL-Profil / `PISTAR-DL`
  Heimat-Profil) auf 438.800 MHz
- **DMR-Quellen kombiniert:** DARC-Relaisliste + radioid.net (Letztere
  deckt Netze ab, die der DARC-Liste fehlen – z. B. das komplette
  ZL-TRBO-Netz inkl. ZL2JA Whanganui 439.2375 MHz); Scanlisten je
  Region+Netz getrennt (`NZ-NORD TRBO SC` vs. `NZ-NORD BM SC`)
- **DMR-ID-Datenbank für die Anruferanzeige** (`dmr_id_db`):
  radioid.net `users.json` gefiltert per Länderliste (z. B. DL+AT+CH+NZ
  ≈ 25.000 von max. 500.000 Einträgen) → `DMRDigitalContactList.CSV`;
  Display zeigt Rufzeichen/Name/Ort des Rufenden. Cache mit TTL;
  **Datenschutz:** generierte CSV bleibt in gitignoriertem `export/`,
  niemals im Repo
- **Bandsperre gelöst & dokumentiert:** „Band Error" auf dem Gerät war
  der Werks-Bandmode; Umstellung auf **Mode 0** (TX 136–174 / 400–480)
  über CPS – Verifikation jetzt auch über das Identify-Byte 8
  (`docs/bandsperre.md`)
- **CPS-Automatisierung** (`cps_auto.py`): komplette Windows-Pipeline
  (Import → Save → Scanlisten-Injektion → Write To Radio) ohne
  Handklicks
- **Druck-PDF** (`mkprint.py`): Laminiertaugliche Codeplug-Übersicht –
  Karte (nummerierte Relais-Marker), Tabellen je Dienst, eigene Seite
  mit den **DMR-Talkgroups getrennt nach Netz** (BM-NZ / BM-DE
  „Nachhause" inkl. `-DL`-Zonenliste / ZL-TRBO statisch)
- **Direkter Gerätezugriff ohne CPS** (`anytone_proto.py`, Linux-tauglich):
  bitmap-getriebenes Vollbackup inkl. Vital-Regionen (Kalibrierung,
  LocalInfo), Restore mit Pflicht-Backup + Referenz-Diff +
  Cross-Session-Verify, Firmware-Write-Whitelist, Sektor-Marker-/Vital-
  Schutz – auf FW 1.04 hardware-verifiziert (0/22892 Mismatches).
  Details: `docs/protokoll.md`
- **`.rdt`-Reverse-Engineering**: Scanlisten-Sektion vollständig
  dekodiert und gegen die CPS verifiziert (byte-identischer
  Re-Save); Versionslisten aus Ghidra. Details: `docs/rdt-format.md`,
  `docs/ghidra-re.md`
- **Versionierung + Changelog-Pflicht** (`VERSION`, `CHANGELOG.md`),
  README/Tag-Pflege geregelt in `AGENTS.md`

## Firmware-Vergleich: 1.03 ↔ 1.04 ↔ 1.05

Vollständiger Eigen-Diff aller drei offiziellen Pakete in
`docs/firmware-1.05-diff.md` (binär verifiziert, kein Vendor-Hörensagen).
**Unser Gerät bleibt auf 1.04** – die Tabelle dient der Kenntnis:

| Punkt | FW 1.03 (2025-12-25) | **FW 1.04 (unser Stand)** | FW 1.05 (2026-05-21) |
|---|---|---|---|
| MCU-Image (.CDD) | 1.670.568 B | 1.674.504 B (+3.936) | 1.675.272 B (+768) |
| Bootloader ≤ `0x0800c000` | ~37 % identisch zu 1.04 | – | ~70 % identisch zu 1.04; Reset-Handler **überall** `0x0800c24d` |
| Action-Registry (Hotkeys) | `0x0813efa8` | `0x0813ffc4` | `0x081405a0` – **55 Records id-identisch in allen drei** (ids 0x01–0x36, Record = `0x10`) |
| **UI-Sprachen** | EN + Türkisch | EN + Türkisch | EN + **Russisch** – Türkisch entfernt (~758), Russisch neu (~700) |
| Zeitzonen | UTC+ 18 / UTC− 13 | = 1.03 | **+UTC+09:30, +10:30** (20/13) |
| BT/AT-Kommandos | – | – | `+SPK:0`/`+SPK:1` neu (Speaker-Routing) |
| Feature-Strings neu | – | `SubSpk In Tx`, `APRS/Nr Ver:`, `Ack Delay`, `AM Step`, `Rep ID Limit`, `Beacon 1–8`, NOAA-Freqs statt `Channel 1–10`, Tippfix `Moni CD`→`CC` | `Hytera/Motorola SMS`, Freq-Steps 2.5K–4.095K, `Ch FontColor`, `TX Pow AGC`, `BOT/EOT 5Tone` |
| Vendor-Fixes (Log) | 8 Punkte (NOAA ins Hauptmenü, ARC4, MDC1200, TX-Preamble, Freq-Sync, Scanlist-CPS-Bug) | 12 Punkte (Freq-Step-Taste, APRS/Nr-Info, SubSpk-TX, „Last Call"-Callsign, UTC+0-Fix, NXDN-SMS-Delay, Repeater-Whitelist) | 14 Punkte (XBand-Audio, Online-Alert, DTMF-VFO-B, 2-Tone, BT03, Airband-Scan, Digi-Monitor, KISS-TNC, Flash-Error-Fix, **Scan 50→100**, NR-Recovery PF1+PF3; MMDVM-Hold-Time = nicht lösbar → `TXHang>10`) |
| Basisband / NR / BT | SCT `V3_01_01A6` (md5-identisch) · NR **V110** · BT `10024` | NR **V112** | = 1.04 |
| Icon-Pack | V1.01 | V1.01 (md5-identisch) | V1.02 (+14 KiB) |
| Paket-Extras | **BT-UFW + OTA-APK, Manuals, VCP-Treiber** | – | – |

Was **gleich** bleibt (alle drei): Element-Interface/Protokoll,
.CDI-Semantik (nur ≥ `0x0800c000` flashbar), Action-Enum, Record-
Subsystem, `.spi`-Modellstring „V100". Wichtig: „Freq Step" war als
interner Code + String schon in 1.03 vorhanden — 1.04 hat ihn nur
im CPS-Dropdown freigeschaltet.

## Verzeichnisstruktur

```
├── AGENTS.md                 # Projektregeln / Roadmap (AP 1-6) + Pflichtregeln
├── CHANGELOG.md              # ausführlicher Änderungsverlauf
├── VERSION                   # aktuelle Version (MAJOR.MINOR.PATCH)
├── config/
│   ├── codeplug.yaml         # Master-Config (Regionen, TGs, Dienste, Limits)
│   ├── codeplug-nz.yaml      # NZ-Preset (Whanganui, ZL-TRBO, DL-Heimatzonen)
│   └── schema/               # JSON-Schema zur Validierung
├── data/                     # statische Kanaltabellen (CSV-Seeds)
│   ├── license_free.csv      # Freenet, PMR446, LPD433
│   ├── marine.csv            # Seefunkkanäle
│   ├── airband_de.csv / airband_nz.csv
│   ├── fm_broadcast_de.csv / fm_broadcast_nz.csv
│   ├── satellites.csv        # FM-Sats + NOAA-APT
│   └── radiosonde.csv        # Wettersonden-Startorte + Frequenzen
├── docs/
│   ├── protokoll.md          # Geräte-Wire-Protokoll, Memory-Map, Write-Safety
│   ├── versionen.md          # Firmware-/CPS-/Dateiformat-Versionen + Risiken
│   ├── bandsperre.md         # Band/Mode-Codes, „Band Error"-Lösung
│   ├── rdt-format.md         # .rdt-Reverse-Engineering (Felder, Offsets)
│   ├── ghidra-re.md          # Ghidra-Befunde (Serializer, Versionslisten)
│   ├── firmware-internals.md # FW-Image-Autopsie: Strings, Features, Architektur
│   ├── firmware-re.md        # FW-Decompile-Serie RE-1..RE-12 (Boot, Menüs, AT, Speex, Orbit, Protokoll)
│   ├── firmware-1.05-diff.md # Paket-/Binär-Diff FW 1.03↔1.04↔1.05 (Sprachen, Enum, Strings)
│   ├── datenquellen.md       # Quellen & Datenqualität
│   └── schema/               # CPS-CSV-Formatdoku je Dateigruppe
├── tools/
│   ├── cpsgen.py             # fetch -> review -> build
│   ├── rdt_scanlist.py       # Scanlisten direkt ins .rdt schreiben
│   ├── cps_auto.py           # CPS-Pipeline-Automatisierung (Windows/pywinauto)
│   ├── mkprint.py            # Druck-PDF (Karte + Tabellen + TG-Übersicht)
│   ├── anytone_proto.py      # direkter Gerätezugriff ohne CPS (Linux/Win)
│   ├── test_anytone_proto.py # Offline-Selbsttest (Mock-Serial, 40 Tests)
│   ├── ghidra/               # Ghidra-Analyse-Skripte + Logs
│   └── README.md             # Tool-Details
└── export/                   # generiert (nicht im Repo):
    ├── candidates.json, review.html, selection.json
    ├── YYYY-MM-DD-codeplug/  # kompletter CSV-Satz
    ├── import-set/           # Import-Set + 00-ANLEITUNG.txt
    ├── codeplug-nz/print/    # codeplug-uebersicht.pdf + Karte
    └── geraet-backups/       # automatische Geräte-Dumps (anytone_proto)
```

## Installation

```bash
pip install -r tools/requirements.txt   # Python >= 3.10
# requests, pyyaml, pyserial (+ windows-only: pywinauto, pygetwindow für cps_auto)
cp .env.example .env                    # eigene Werte eintragen!
```

**`.env` (gitignored, niemals committen):** Die committeten Configs
enthalten Platzhalter (`env:DMR_ID`, `env:CALLSIGN`, `env:APRS_COMMENT`)
statt echter persönlicher Daten — der Generator löst sie aus `.env`
oder Umgebungsvariablen auf und bricht mit klarer Fehlermeldung ab,
wenn sie fehlen. Ohne eigene Einträge läuft kein Build.

## Workflow

### A) Automatisierte CPS-Pipeline (Windows, mit Hersteller-CPS)

```bash
python tools/cpsgen.py fetch                                   # Kandidaten
# export/review.html im Browser: auswählen, speichern
python tools/cpsgen.py build --selection export/selection.json # CSVs
python tools/cps_auto.py ...                                   # Import->Save->Inject->Write
python tools/mkprint.py                                        # Druck-PDF
```

Details und Parameter: `tools/README.md`. Die Pipeline sichert vor dem
Schreiben den Gerätezustand (CPS-Read + binäres `.rdt`-Backup in
`export/geraet-backup/`) und portiert manuelle Geräte-Fixes (z. B. APRS)
in die Config, statt sie zu überschreiben.

### B) Direkt ohne CPS (Linux/Windows, reines Python)

```bash
python tools/anytone_proto.py info        # Modell/FW-Revision/Band-Code
python tools/anytone_proto.py backup export/geraet-backups/backup.img
python tools/anytone_proto.py restore backup.img --dry-run   # Plan ohne Writes
python tools/anytone_proto.py restore backup.img             # Pflicht-Backup -> Write -> Verify
```

Sicherheitsregeln sind hart codiert: **Pflicht-Vollbackup vor jedem
Write** (Datum/Uhrzeit im Namen), Referenz-Diff vor dem Schreiben,
Cross-Session-Verify nach END/Reboot, keine Writes auf Vital-Regionen/
Flash-Sektor-Marker, Firmware-Whitelist (`V100`) mit `--force`-Notausgang,
Stun/Kill-Guard. Siehe `docs/protokoll.md`.

### C) Manuell in der CPS (Fallback)

Reihenfolge steht in `export/import-set/00-ANLEITUNG.txt`:

1. CPS → `Datei → Neu` (leerer Codeplug)
2. `Werkzeuge → Import →` Button **„Import From File List"** mit der
   mitgenerierten `1.LST` (funktioniert in CPS 1.04 — die Liste muss
   sauberes CRLF haben; der Generator schreibt sie als Bytes, da
   Textmodus unter Windows CR verdoppeln würde). Ausnahme:
   `ScanList.CSV` wird **nicht** importiert (crasht die CPS), sondern
   binär injiziert (Schritt 4).
3. Codeplug als `.rdt` speichern
4. Scanlisten injizieren:
   `python tools/rdt_scanlist.py CODEPLUG.rdt export/import-set/ScanList.CSV fertig.rdt`
5. `fertig.rdt` in der CPS öffnen (Scanlisten prüfen), dann aufs Gerät
   schreiben.

## Bekannte CPS-Fallen (FW 1.04)

- **„Import From File List" funktioniert** — aber die `.LST` darf keine
  verdoppelten CR haben (`\r\r\n` → `ImportFromFileListError`; passiert
  beim Schreiben im Windows-Textmodus).
- **`DMRDigitalContactList.CSV` (ID-Datenbank) ist via CPS nicht
  flashbar**: Import läuft, die `.rdt` wächst (obfuskierte Sektion), aber
  beim Öffnen lädt die CPS die Kontakte nicht zurück und „Write To Radio"
  schreibt eine **leere** Bank (Meta count=0) — daher schreibt
  `anytone_proto.py contacts-write` die Bank direkt (Format aus
  codeplug-studio, verifiziert).
- **`ScanList.CSV`-Import crasht** die CPS (runtime error 9/13), egal
  welcher Inhalt → `rdt_scanlist.py` schreibt Listen binär ins `.rdt`.
- **Scanlisten-Namen max. 15 Zeichen** (Kanalnamen 16), sonst
  „Get File Data Error" beim Öffnen.
- `OptionalSetting.CSV` darf laut AnyTone nicht re-importiert werden
  (Geräteeinstellungen wie Rauschsperre direkt am Gerät/in der CPS
  setzen). Der CPS-CSV-Export bildet Timezone/SQL-Level ohnehin nicht
  ab (lossy) → vollständige Gerätesicherung nur binär.
- **„Band Error"** beim Senden = falscher Werks-Bandmode →
  `docs/bandsperre.md`.

## .rdt-Format (Stand der Analyse)

Dokumentiert in `docs/rdt-format.md` / `docs/ghidra-re.md`:

- Header `V1320` (FW 1.04) / `V1318` (FW 1.03), Größenfeld @5 =
  Dateigröße −14, **keine Prüfsumme**
- CPS akzeptiert .rdt-Dateiformate: **V1220, V1230, V1231–V1260(61),
  V1320** (Versionslisten aus Ghidra; das sind **Dateiformat**-Versionen,
  keine Firmware-Versionen!)
- Kanal-Records variabel: Name ASCII (≤16, bei 16 ohne NUL),
  RX/TX-Freq als u32LE/10 Hz bei Name−46/−41, Kanal-Index −48,
  Typ −42, CTCSS-Indizes −30/−29/−26/−25, DMR Call-Type −13,
  Slot −7
- Scanlisten-Sektion vollständig dekodiert (Count + variabel lange
  Records: Index, Name ≤15, Prio1/2 = Kanal+2, Timings ×10,
  Member als Flag+u16LE-Index)
- Verifiziert: vom Tool gepatchte Datei wird von der CPS
  **byte-identisch** wieder gespeichert
- Externe Referenz: qdmr-Fork `ranzbak/qdmr@d890uv-support`
  (Geräte-Memory-Map ≠ `.rdt` – UTF-16-Namen, feste Records,
  USB VID/PID 0483:5740)

## Datenquellen

Siehe `docs/datenquellen.md`. Kurz:

- **Relais:** relaislisten.darc.de (DARC, stündlich aktualisiert,
  weltweit per `dxcc` filterbar), ergänzt durch radioid.net
  (`rptrs.json` – DMR-only, Netz + TS-Belegung; Geocoding der Standorte
  via Nominatim mit Cache, siehe `docs/datenquellen.md`)
- **DMR-Talkgroups:** BrandMeister-TG-Liste, AREC/ZL-TRBO-Belegung
- **Wettersonden:** radiosondes.la-radio.eu + radiosondy.info
- **Airband/UKW/Sats:** `data/*.csv` Seeds, teils `verified=false`
  → in der Maske ⚠-gekennzeichnet

## Mitmachen / Regeln

Siehe `AGENTS.md`:

1. Jede Änderung bekommt eine neue `VERSION` (`MAJOR.MINOR.PATCH`)
   und einen ausführlichen `CHANGELOG.md`-Eintrag.
2. **`README.md` wird im selben Commit mitgepflegt** (Features,
   Struktur, Workflow).
3. Bei jedem Version-Bump wird ein annotierter Git-Tag `vX.Y.Z`
   gesetzt und gepusht (erscheint als GitHub-Release).

Doku und Changelog auf Deutsch.

## Lizenz

MIT – siehe [LICENSE](LICENSE). Fremde Datenbestände
(CPS-Werksexporte, Codeplugs Dritter) sind nicht Teil dieses Repos.
