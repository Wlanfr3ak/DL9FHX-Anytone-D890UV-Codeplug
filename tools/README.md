# tools/cpsgen.py – Codeplug-Generator

Erzeugt aus recherchierten Regionsdaten importfertige CPS-CSV-Dateien für das
Anytone D890UV (FW 1.04).

## Voraussetzungen

```bash
pip install -r tools/requirements.txt
```

(Python ≥ 3.10; `requests`, `pyyaml`)

## Workflow (AP 3)

```bash
# 1. Region recherchieren -> export/candidates.json + export/review.html
python tools/cpsgen.py fetch --region "Nürnberg" --bundesland "Bayern" --radius-km 60

# Alternativ: Regionen aus config/codeplug.yaml (regions[]), mehrere auf einmal
python tools/cpsgen.py fetch

# Parallele Presets: eigene Config per --config, Ausgabe getrennt
# unter export/<config-name>/ (z. B. config/codeplug-nz.yaml ->
# export/codeplug-nz/). Die Standard-Config bleibt export/.
python tools/cpsgen.py fetch --config config/codeplug-nz.yaml

# 2. export/review.html bzw. export/<config-name>/review.html im Browser
#    öffnen -> Häkchen setzen/abwählen, Kanalnamen anpassen ->
#    "Auswahl speichern" -> selection.json ins selbe Verzeichnis legen.

# 3. CSVs erzeugen -> export/YYYY-MM-DD-codeplug/ (bzw. export/<config-name>/...)
python tools/cpsgen.py build --selection export/selection.json
python tools/cpsgen.py build --config config/codeplug-nz.yaml \
    --selection export/codeplug-nz/selection.json
```

Der `export/YYYY-MM-DD-codeplug/`-Ordner enthält dann alle 38 CPS-Dateien +
`1.LST` (Vollständigkeit/Archiv).

**Import in die CPS 1.04:** Der `.LST`-Listenimport („Import From File List")
**funktioniert** (HW-verifiziert v0.26.0/v0.27.0) — Voraussetzung: sauberes
CRLF in der `1.LST`. Der Generator schreibt sie deshalb als Bytes
(Textmodus unter Windows verdoppelt CR → `ImportFromFileListError`).
Ablauf: `Datei → Neu` (oder „Read From Radio"), dann `Werkzeuge → Import →`
**„Import From File List"** mit der generierten `1.LST` aus
`export/<config>/import-set/`. Ausnahmen: `ScanList.CSV` crasht die CPS
(wird binär injiziert, `rdt_scanlist.py`); `OptionalSetting.CSV` ist laut
AnyTone nicht re-importierbar; `DMRDigitalContactList.CSV` importiert zwar,
aber die CPS lädt sie nicht aus der `.rdt` zurück und schreibt eine leere
Kontaktbank → die ID-Datenbank flasht `anytone_proto.py contacts-write`
direkt aufs Gerät (siehe dort).

## Datenfluss

```
relaislisten.darc.de (CGI, CSV) ──┐
data/license_free.csv            │
data/marine.csv                  ├─> candidates.json ─> review.html (Maske)
data/airband_de.csv              │                        │ optische Kontrolle
data/fm_broadcast_de.csv         │                        v
config/codeplug.yaml ────────────┘              selection.json
                                                          │
                                        build ─> export/*-codeplug/*.CSV
```

## Regeln, die der Generator durchsetzt

- **RX-only-Dienste** (marine, freenet, pmr446, lpd433, prs, fm_broadcast,
  airband): `PTT Prohibit = On` – Senden gesperrt. Ausnahme: je Dienst
  `license_free.<dienst>.tx_allowed: true` (oder Zeilen-Flag
  `tx_allowed_for_this_radio` in `license_free.csv`) laesst die Kanaele
  sendbar (z. B. PRS in NZ – Verantwortung beim Betreiber).
- **DMR-Hotspot** (`hotspot` in der Config): eigene Zone (z. B. `PISTAR`),
  ein Kanal je eingetragener TG auf der Hotspot-Frequenz, Sendeleistung
  `power` (für Pi-Star: `low`), kein Scanlist-Eintrag; `rx_group_all`
  bündelt alle Hotspot-TGs in einer RX-Gruppe.
- **Statische Daten:** `airband_*.csv`/`fm_broadcast_*.csv` werden als
  Glob geladen (z. B. `*_de.csv` + `*_nz.csv` parallel) und per
  Distanz/Bundesland zur Region gefiltert.
- **Reihenfolge:** Lizenzfreie Kanäle stehen immer am **Anfang** der
  Kanalliste – PRS (NZ) bzw. LPD433 (EU) ab Kanal 1, dann Freenet,
  PMR446, Seefunk, Relais.
- **DMR-Relais** werden je 2× erzeugt: `…1` = TS1/TG262 (DL), `…2` = TS2/TG9
  (Lokal). Konstanten `DMR_TS1_TG`/`DMR_TS2_TG` im Skript.
- **Bandfilter:** nur 2 m (144–146 MHz) und 70 cm (430–440 MHz) – das D890UV
  ist ein VHF/UHF-Gerät; 23 cm o. ä. werden verworfen.
- **Zonen:** je Dienst+Region eine Zone (`<REGION> <DIENST>`), RX-Dienste in
  eigenen Zonen (`SEEFUNK`, `FREENET`, `PMR446`, `LPD433`).
- **Scanlisten je Art:** jede Gruppe bekommt eigene Scanliste(n)
  `<ZONENNAME> SC` (z. B. `LPD433 SC`, `PMR446 SC`, `NURNBERG DMR SC`).
  Bei mehr als `SCAN_MAX` (64) Kanälen wird automatisch in
  `-1`, `-2`, … gesplittet (z. B. `LPD433-1 SC` + `LPD433-2 SC` für die
  69 LPD-Kanäle). Jeder Kanal referenziert seine Service-Scanliste in der
  Spalte `Scan List` – im Gerät also direkt „alle LPD"/„alle PMR" scannbar.
- **VFO-Kanäle** 4001/4002 werden immer aus der Werksvorlage ergänzt.
- Nicht generierte CSVs werden 1:1 aus `Factory Config/` kopiert
  (Defaults-Passthrough) – der Export bleibt ein vollständiger Satz.
- `RadioIDList.CSV`: ohne `radio_ids` in der Config wird der Werks-Platzhalter
  `12345678`/`My Radio` geschrieben → **vor dem Aufspielen eigene DMR-ID
  in `config/codeplug.yaml` eintragen.**

## Datenquellen & Qualität

Siehe `docs/datenquellen.md`. Kurz:

- Relais (analog+DMR): relaislisten.darc.de – aktuell, DARC-gepflegt.
- Airband/UKW: Seed-Dateien mit `verified=false` → Einträge sind in der Maske
  mit ⚠ markiert und müssen vom Nutzer gegengeprüft werden.
- Hinweis: relaislisten.darc.de aktualisiert die DB stündlich ~:05 – bei
  Timeout einfach erneut aufrufen (Tool retried automatisch).


## rdt_scanlist.py – Scanlisten direkt ins .rdt schreiben

Der CPS-Import von ScanList.CSV ist defekt (runtime error 9/13).
Workaround: Scanlisten binaer in ein gespeichertes .rdt injizieren.

    python tools/rdt_scanlist.py BASE.rdt ScanList.CSV OUT.rdt

- BASE.rdt: ein in der CPS gespeicherter Codeplug (z. B. nach dem
  Einzelimport aller CSVs, ohne Scanlisten)
- Member- und Prio-Namen werden gegen die Kanalnamen im .rdt aufgeloest
- OUT.rdt danach in der CPS oeffnen, Scanlisten pruefen, aufs Geraet


## anytone_proto.py – direkter Geraete-Zugriff ohne CPS (Linux-tauglich)

Komplettes Lesen/Schreiben des Geraets in reinem Python (pyserial),
plattformunabhaengig. Protokoll + Memory-Map: `docs/protokoll.md`;
Versionslandschaft + Risiken: `docs/versionen.md`.

    pip install pyserial

    python tools/anytone_proto.py info                  # Identify
    python tools/anytone_proto.py backup backup.img     # Vollbackup
    python tools/anytone_proto.py restore backup.img --dry-run
    python tools/anytone_proto.py restore backup.img
    python tools/anytone_proto.py read 0x3500000 0x200 settings.bin
    python tools/anytone_proto.py segments              # Segmenttabelle

- Port-Auto-Detect per VID:PID 0483:5740; `--port COM3` /
  `--port /dev/ttyACM0` erzwingt. Linux: Nutzer in Gruppe `dialout`.
- **Write-Safety eingebaut**: Writes auf die Sektor-Management-Bloecke
  (+0x3fbf0/+0x3fff0 je 0x40000-Unit) werden hart verweigert — sie
  factory-resetten das Geraet (auf Hardware belegt, s. protokoll.md).
  Vital-Regionen (Kalibrierung/LocalInfo, 0x04F00000+) werden nie
  geschrieben; Restore ueberspringt sie hart.
- **Backup = alles**: jedes Backup enthaelt die Vital-Units (doppelt
  gelesen + verglichen) und alle bitmap-belegten + festen Segmente inkl.
  NXDN; vor jedem Write/Restore laeuft das Pflicht-Backup automatisch.
- **Verify cross-session**: nach dem Schreiben END+Reboot, Verify erst in
  einer NEUEN Session — ein R-nach-W in der Schreib-Session wuerde den
  Commit verhindern (s. protokoll.md „Session-Semantik").
- Offline-Selbsttest (kein Geraet noetig):
  `python tools/test_anytone_proto.py` (36 Checks, Mock-Serial).
- Hinweis: das Image ist ein **raw Memory-Dump** — das Geraete-Layout
  (UTF-16, Bitmaps, feste Strides), nicht das .rdt-Dateiformat.
  Restore ist byte-identisch zurueckschreibbar; logische Edits
  uebernimmt `flashimg.py` (naechster Abschnitt).

## flashimg.py – Codec logisches Modell ↔ Flash-Bytes (CPS-Ersatz, Phase 1+2a)

Decoder/Encoder fuer alle Objekt-Regionen: Kanaele (inkl. VFO A/B),
Zonen, Scanlisten, RX-Gruppen, TG-Kontakte, Radio-IDs, Bitmaps.
Feld-fuer-Feld-Doku: `docs/flash-layout.md`.

    python tools/flashimg.py decode backup.img [--json model.json]
    python tools/flashimg.py roundtrip backup.img   # encode(decode(x))==x, byte-exakt
    python tools/flashimg.py imagediff backup.img   # Image-Golden-Test vs CPS-Bytes
    python tools/flashimg.py bitmapcheck backup.img # Bitmap-Semantik pruefen

- **Golden-Test bewiesen**: `encode(decode(CPS-Geraete-Backup))` ==
  CPS-geschriebene Bytes (165.336 Bytes, 0 Mismatches; 4 NOR-Restbits in
  FF-Padding toleriert). Scratch-Encoding (ohne Template) reproduziert
  CPS-Defaults/Padding exakt.
- **Brick-Guards als Code** (mit Regressionstests): B1 digitaler Kanal
  ohne Kontakt-Index verweigert; B2 Kanaele ohne Zonen verweigert;
  Sektor-Metadaten/Vital werden nie adressiert.
- Tests: `python tools/test_flashimg.py` (19 Tests; die 4 Golden-Tests
  skippen, wenn kein lokales Backup existiert — export/ ist gitignored).

## csv2model.py – CPS-CSV -> flashimg-Modell (CPS-Ersatz, Phase 2b)

Rekonstruiert das logische Modell direkt aus den generierten CPS-CSVs
(Channel/DMRZone/ScanList/DMRTalkGroups/DMRReceiveGroupCallList/
RadioIDList) — ohne CPS-Umweg. Feld-Mapping-Tabelle:
`docs/flash-layout.md` (Abschnitt „CPS-CSV → Byte-Mapping").

    python tools/csv2model.py goldendiff export/codeplug-nz/import-set \
        export/geraet-backups/2026-12-11_nach-v0270-flash.img
    python tools/csv2model.py dump export/codeplug-nz/import-set --json model.json

- **Golden-Test bewiesen**: CSV→Modell→`build_regions()` == CPS-
  geschriebene Geraetebytes (165.336 Bytes, 0 Mismatches; 5 Bitverlust-
  Noise-Positionen — Flash-Bits fallen monoton 1→0, separat gezaehlt).
- Damit ist die provenance-Kette geschlossen: Config/CSVs sind die
  vollstaendige Spezifikation des Geraete-Zustands — der CPS-Weg ist
  fuer die Core-Objekte ersetzbar.
- Tests: `python tools/test_csv2model.py` (13 Tests inkl. Golden).

## minwrite.py – Minimal-Write-Pfad (Phase 3)

Schreibt ein flashimg-Modell auf das Geraet mit **Erase-Unit-RMW**
(256-KB-Units: jeder Write erasest seine Unit beim END-Commit — host-
seitiges Read-Modify-Write ist Pflicht, s. docs/protokoll.md
WRITE-SAFETY 2/7). Ablauf erzwingt die Session-Semantik:

1. `validate_model` — Brick-Guards G1–G5 (Zonen vorhanden+nicht leer,
   Radio-IDs bei digitalen Kanaelen, keine Writes in Unit 0x0 / Vital /
   Sektor-Marker / unter 0x01000000)
2. **Alle** beruehrten Units frisch lesen — vor dem ersten Write-Frame
   (ein Read nach dem ersten Write verhindert die Markierung; Read als
   letzter Befehl vor END skippt den Commit-Walk)
3. Sparse-Write: nur non-`0xFF` 16B-Bloecke, aufsteigend, Sektor-Marker
   ausgenommen (RMW fuellt Block-Raender mit frisch gelesenem Inhalt —
   Kontakt-Stride 0xC8 / Bitmap-Laengen sind kein Problem)
4. END → Reboot → **Verify in neuer Session** (RAM-Shadow: In-Session-
   Readback ungueltig)

    python tools/minwrite.py plan  export/codeplug-nz/import-set
    python tools/minwrite.py write export/codeplug-nz/import-set \
        [--port COM3] [--dry-run] [--yes]

`write` ohne `--yes` bricht vor END ab (kein Commit); `--dry-run`
schreibt gar nichts. Pflicht-Backup vor jedem Write via
`auto_backup()`. Tests: `python tools/test_csv2model.py` … `test_minwrite.py`
(21 Tests inkl. Golden-No-op-Simulation: Plan gegen das echte Backup =
byte-exakt der CPS-Zustand, 0 Mismatches).

## settings.py – Settings-Codec (Region-Onboarding 1)

Decode/Encode der Settings-Region `0x03500000`+`0x2600` (OptionalSettings
Main/Ext, APRS Global-Config, Receive-Filter, GPS-Info-Text, GPS-Roaming,
Beacon-Namen). Byte-exakter Golden-Roundtrip gegen HW-Backup;
Layout in docs/flash-layout.md.

    python tools/settings.py decode export/geraet-backups/<backup>.img

**Write-enable** (mit `minwrite write --settings overrides.json`): Overrides
werden auf den frisch gelesenen Geraetestand angewendet; ein Diff-Subset-
Guard erzwingt, dass nur erlaubte Offsets differieren (Never-Patch-State,
ZoneA/B-Tabellen und unmodellierte Bytes sind ausgeschlossen); Passwort-
Paarregel (Enable+Digits nur gemeinsam). Override-Keys:

    {"line1": "DMR-NZ", "aprs.manual_tx_interval": 30,
     "aprs.slot1.tg": 262994, "gpsroam1.radius_m": 20000,
     "powerOnPasswordEnabled": false, "password": ""}

Tests: `python tools/test_settings.py` (20 Tests inkl. Golden + End-to-End-
Simulation des Write-Pfads).
