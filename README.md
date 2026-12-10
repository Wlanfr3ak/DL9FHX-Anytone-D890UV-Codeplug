# Codeplug-Generator – AnyTone AT-D890UV

Generator und Werkzeugsammlung zum Erstellen eines konfigurierbaren,
dokumentierten Codeplugs für das **AnyTone AT-D890UV** Handfunkgerät
(**Firmware 1.04**, CPS `D890UV_1.04`).

Das Projekt entstand aus dem Wunsch nach einem **pflegbaren** Codeplug:
Statt Kanäle mühsam in der CPS zu tippen, werden alle Frequenzen aus
Datenquellen und statischen Tabellen erzeugt – über eine Review-Maske
auswählbar – und als CPS-kompatible CSV-Importe sowie direkt als
`.rdt`-Patch ausgegeben.

> **Hinweis:** Für den Sendebetrieb im Amateurfunkdienst ist eine
> Amateurfunkzulassung erforderlich. Die mitgelieferten
> Empfangsdienste (Seefunk, Flugfunk, UKW, Wettersonden, lizenzfreie
> Bänder) sind als RX-only markiert und im Export mit `PTT Prohibit`
> gesperrt. Alle Frequenzdaten vor Nutzung prüfen – keine Gewähr für
> Vollständigkeit oder Aktualität.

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
  immer am Anfang der Kanalliste, RX-only-gesperrt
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
- **DMR-Quellen kombiniert:** DARC-Relaisliste + radioid.net (Letztere
  deckt Netze ab, die der DARC-Liste fehlen – z. B. das komplette
  ZL-TRBO-Netz inkl. ZL2JA Whanganui 439.2375 MHz); Scanlisten je
  Region+Netz getrennt (`NZ-NORD TRBO SC` vs. `NZ-NORD BM SC`)
- **`.rdt`-Reverse-Engineering**: Scanlisten-Sektion vollständig
  dekodiert und gegen die CPS verifiziert (byte-identischer
  Re-Save). Details: `docs/rdt-format.md`
- **Versionierung + Changelog-Pflicht** (`VERSION`, `CHANGELOG.md`)

## Verzeichnisstruktur

```
├── AGENTS.md                 # Projektregeln / Roadmap (AP 1-6)
├── CHANGELOG.md              # ausführlicher Änderungsverlauf
├── VERSION                   # aktuelle Version (MAJOR.MINOR.PATCH)
├── config/
│   ├── codeplug.yaml         # Master-Config (Regionen, TGs, Dienste, Limits)
│   └── schema/               # JSON-Schema zur Validierung
├── data/                     # statische Kanaltabellen (CSV-Seeds)
│   ├── license_free.csv      # Freenet, PMR446, LPD433
│   ├── marine.csv            # Seefunkkanäle
│   ├── airband_de.csv        # Flugfunk DE (teils unverifiziert)
│   ├── fm_broadcast_de.csv   # UKW-Sender DE
│   ├── satellites.csv        # FM-Sats + NOAA-APT
│   └── radiosonde.csv        # Wettersonden-Startorte + Frequenzen
├── docs/
│   ├── rdt-format.md         # .rdt-Reverse-Engineering (Felder, Offsets)
│   ├── datenquellen.md       # Quellen & Datenqualität
│   └── schema/               # CPS-CSV-Formatdoku je Dateigruppe
├── tools/
│   ├── cpsgen.py             # fetch -> review -> build
│   ├── rdt_scanlist.py       # Scanlisten direkt ins .rdt schreiben
│   ├── requirements.txt
│   └── README.md
└── export/                   # generiert (nicht im Repo):
    ├── candidates.json, review.html, selection.json
    ├── YYYY-MM-DD-codeplug/  # kompletter CSV-Satz
    └── import-set/           # Import-Set + 00-ANLEITUNG.txt
```

## Installation

```bash
pip install -r tools/requirements.txt   # Python >= 3.10, requests, pyyaml
```

## Workflow

### 1. Regionen in `config/codeplug.yaml` definieren

```yaml
regions:
  - name: "Kiel"
    bundesland: "Schleswig-Holstein"
    radius_km: 200
    services: [dmr, analog_repeater, fm_broadcast, airband,
               marine, license_free]
  - name: "NZ-NORD"            # Auslandsregion: locator + lat/lon + dxcc
    locator: "RF75"
    lat: -39.5
    lon: 175.6
    dxcc: "zl"
    radius_km: 500
    services: [dmr, analog_repeater]
```

Weitere Schalter: `limits` (pro Region, nächste Entfernung zuerst),
`radio_ids` (eigene DMR-ID!), `contacts`, `dmr_channels` /
`dmr_channels_by_region`, `license_free`, `satellites`, `radiosonde`,
`aprs`, `gps_roaming`.

### 2. Frequenzen recherchieren

```bash
python tools/cpsgen.py fetch
# -> export/candidates.json + export/review.html
```

### 3. In der Maske auswählen

`export/review.html` im Browser öffnen, Einträge anhaken/abwählen,
Namen anpassen, Auswahl speichern → `export/selection.json`.

### 4. CSVs erzeugen

```bash
python tools/cpsgen.py build --selection export/selection.json
# -> export/YYYY-MM-DD-codeplug/ (38 Dateien) + export/import-set/
```

### 5. In die CPS importieren

Reihenfolge steht in `export/import-set/00-ANLEITUNG.txt`:

1. CPS → `Datei → Neu` (leerer Codeplug)
2. `Werkzeuge → Import →` Button **„Import"** einzeln für jede Datei
   (**nicht** „Import From File List" – der ist in dieser CPS-Version
   defekt, ebenso der `ScanList.CSV`-Einzelexport-Import)
3. Codeplug als `.rdt` speichern

### 6. Scanlisten injizieren (der defekte CPS-Import wird umgangen)

```bash
python tools/rdt_scanlist.py CODEPLUG.rdt export/import-set/ScanList.CSV fertig.rdt
```

`fertig.rdt` in der CPS öffnen (Scanlisten prüfen), dann aufs Gerät
schreiben.

## Bekannte CPS-Fallen (FW 1.04)

- **„Import From File List"** schlägt fehl – auch mit Werksdateien.
- **`ScanList.CSV`-Import crasht** die CPS (runtime error 9/13), egal
  welcher Inhalt → `rdt_scanlist.py` schreibt Listen binär ins `.rdt`.
- **Scanlisten-Namen max. 15 Zeichen** (Kanalnamen 16), sonst
  „Get File Data Error" beim Öffnen.
- `OptionalSetting.CSV` darf laut AnyTone nicht re-importiert werden
  (Geräteeinstellungen wie Rauschsperre direkt am Gerät/in der CPS
  setzen).

## .rdt-Format (Stand der Analyse)

Dokumentiert in `docs/rdt-format.md`:

- Header `V1320` (FW 1.04) / `V1318` (FW 1.03), Größenfeld @5 =
  Dateigröße −14, **keine Prüfsumme**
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
- **DMR-Talkgroups:** BrandMeister-TG-Liste
- **Wettersonden:** radiosondes.la-radio.eu + radiosondy.info
- **Airband/UKW/Sats:** `data/*.csv` Seeds, teils `verified=false`
  → in der Maske ⚠-gekennzeichnet

## Mitmachen / Regeln

Siehe `AGENTS.md`: Jede Änderung bekommt eine neue `VERSION`
(`MAJOR.MINOR.PATCH`) und einen ausführlichen `CHANGELOG.md`-Eintrag.
Doku und Changelog auf Deutsch.

## Lizenz

MIT – siehe [LICENSE](LICENSE). Fremde Datenbestände
(CPS-Werksexporte, Codeplugs Dritter) sind nicht Teil dieses Repos.
