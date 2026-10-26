# Datenquellen für Frequenz-Recherche (AP 3)

## Relais (Analog FM + DMR) – primäre Quelle

**`relaislisten.darc.de`** (DARC/DL3EL, >8000 Einträge weltweit):

- CGI-Endpunkt: `https://relaislisten.darc.de/cgi-bin/relais.pl`
- Parameter: `sel=gridsq`, `gs=<Locator>`, `kmmls=<Radius km>`, `dxcc=dl`,
  `printas=csv`, `type_fr=1` (FM), `type_dm=1` (DMR)
- Antwort: `;`-separiertes CSV (cp1252, mit HTML-Entities – **vor dem
  Splitten `html.unescape` anwenden**, Entities wie `&#252;` enthalten `;`!)
- Spalten: `Call; QRG; Input; Locator; Info; Breite; Länge; CTCSS/CC; Mode/Node;
  Entfernung; Flag(T/M/FR/FM); …` (je nach Satz 11–16 Felder)
- DMR-Zeilen: `CTCSS`-Feld = `CC<n>` (Color Code), `Mode/Node` = `BM#<id>`
  (BrandMeister-Master) oder `DM#<id>` (DMR+/freeDMR)
- **Aktualisierung:** stündlich ~5 Min. nach voller Stunde → kurzzeitige
  Timeouts normal, Tool retried automatisch.

## DMR-Relais Details – Ergänzungsquelle

**`radioid.net/static/rptrs.json`** (≈6 MB, 763× Deutschland):

- Felder: `callsign`, `city`, `state`, `country`, `frequency`, `color_code`,
  `offset`, `ts_linked`, `ipsc_network`, `status`, `talkgroups`
- Nützlich für TS-Belegung/Netzwerk-Zuordnung; **ohne Koordinaten** –
  Region-Filterung daher über `city`/`state`.
- DMR-ID-Datenbank (für `DMRDigitalContactList.CSV`):
  `https://radioid.net/static/users.csv` (aktuell nicht automatisiert
  angebunden – bei Bedarf nachrüsten).

## Feste Kanaltabellen – `data/`

| Datei | Inhalt | Quelle |
|---|---|---|
| `license_free.csv` | Freenet (6×, 149 MHz), PMR446 (16×, 446 MHz), **LPD433** (69×, 433,075–434,775 MHz, 25-kHz-Raster) | Standard-Tabellen (BNetzA-Allgemeinverfügungen); LPD433 liegt **im 70-cm-Amateurband** – nur zugelassene Geräte dürfen dort senden |
| `marine.csv` | 26 internationale Seefunkkanäle (156,3–157,425 MHz) | ITU M.-Reihe, internat. Kanalraster |
| `satellites.csv` | FM-Sats (ISS, SO-50, AO-9x, AO-27) + NOAA-APT (nur RX) | AMSAT-/N2YO-Tabellen, **⚠ `verified=false`** – Bahnen/Frequenzen ändern sich, vor Nutzung prüfen |
| `airband_de.csv` | dt. Flughafen-TWR/APP/ATIS (118–137 MHz, AM) mit `lat`/`lon` | **⚠ Platzhalter – gegen DFS AIP prüfen** (`verified=false`) |
| `fm_broadcast_de.csv` | UKW-Senderstandorte mit `lat`/`lon` (87,5–108 MHz) | **SH/HH komplett** (~140 Zeilen): bandscan.de-Frequenzliste (Basis: MA-HSH-Landeslisten) → `verified=true`; übrige BL weiterhin ⚠ Platzhalter (`verified=false`) |

Die Seed-Dateien sind bewusst als `verified=false` markiert; die Maske zeigt
diese Einträge mit ⚠ an. Erweiterung: einfach CSV-Zeilen ergänzen,
`verified=true` setzen, wenn geprüft.

**Region-Filterung (seit 0.7.0):** `airband_de.csv` und
`fm_broadcast_de.csv` tragen Standortkoordinaten (`lat`/`lon`). Der Generator
filtert per Entfernung zum Regionszentrum (≤ 1,5× `radius_km` – RX-Dienste
haben größere Reichweite als Relais). Zeilen ohne Koordinaten fallen auf den
Bundesland-Vergleich zurück.

## Geocoding

`nominatim.openstreetmap.org` (OSM) für Stadt → lat/lon → Maidenhead-Locator.
Bundesländer werden über eine interne Zentroid-Tabelle aufgelöst
(`BUNDESLAND_CENTER` in `cpsgen.py`). Alternativ `locator` direkt in
`config/codeplug.yaml` unter `regions[]` setzen (umgeht Geocoding).

## Wettersonden (data/radiosonde.csv)

- Quellen: radiosondes.la-radio.eu (Startorte/Frequenzen Europa),
  radiosondy.info (Tracker-DB, verifizierte Frequenzen DK/NZ)
- 400.15-406 MHz Met-Aids-Band, RS41/DFM-09/iMet senden GFSK-Daten
- verified=false bei unbestaetigten Frequenzen (Findel, Elsenborn,
  Invercargill, Raoul, Chatham) -> in der Maske gegenpruefen
- Peilen: Sonden hoerbar sobald ueber dem Horizont (~300+ km);
  Frequenz pro Start kann +/-50 kHz driften, Scanliste SONDE nutzen
