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
- **Einschränkung NZ:** Für `dxcc=zl` ignoriert der Endpunkt Locator und
  Land und liefert nur die deutsche Default-Liste (JO42-Umgebung) zurück;
  zudem ist die NZ-Datenbasis meldebasiert und veraltet (führt u. a. das
  am 3.1.2024 abgeschaltete National-System-Relais „Wanganui 9875" auf
  439.875 MHz weiter). → Für `dxcc=zl` nutzt der Generator stattdessen
  die vhf.nz-Lizenzliste (s. u.), DARC bleibt Fallback bei Nichterreichbarkeit.

## Analog-Relais NZ – primäre Quelle vhf.nz (seit 0.53.0)

**`https://vhf.nz/maps/licences.csv`** – offizielle neuseeländische
Lizenzdaten (RSM), laufend aktualisiert:

- ~280 Zeilen; `Type` filtert auf `Amateur Repeater` (Beacons, Digipeater
  und TV-Relais fallen raus), Geräteband-Filter 2 m/70 cm.
- Spalten u. a.: `Name`, `Number` (Lizenznr.), `Callsign`, `Frequency`
  (RX/Ausgang), `Offset` (vorzeichenbehaftet, MHz), `CTCSS Tone`,
  `Notes`, `Site Name`, `Latitude`, `Longitude`.
- **Vorteile:** nur aktuell lizenzierte Standorte (abgeschaltete Relais
  wie „Wanganui 9875" fehlen automatisch), Koordinaten direkt dabei –
  Umkreissuche lokal, kein Geocoding nötig.
- **Digital-Abgrenzung** (die Liste kodiert den Betriebsmode nicht):
  a) Namensfilter `DMR|TRBO|MMDVM|NXDN|M17|Fusion|Pocsag|Digital`
  (D-Star-/P25-Namen nur ohne `Voice`-/`Analog`-/`FM`-Bestandteil –
  Multimode-Relais bleiben als Analog-Kanal nutzbar);
  b) Abgleich mit `rptrs.json`: gleiche QRG **und** Standortnähe ≤ 45 km
  = dasselbe System, dessen DMR-Kanäle liefert `fetch_radioid` sauber
  mit CC/Netz/TGs. Analog-Link-Verbünde (Notes „Linked to …") bleiben
  ausdrücklich analog, auch wenn ein gleichfrequentes DMR-System existiert.
- Kanalname = `Callsign` (bzw. `Name`) + `Site Name`, CTCSS aus der
  Lizenz; `note` trägt die Lizenznummer + Notes.

## DMR-Relais – Ergänzungsquelle radioid.net (seit 0.19.0 automatisiert)

**`radioid.net/static/rptrs.json`** (≈6 MB, weltweit, z. B. 763× Deutschland,
66× Neuseeland):

- Felder: `callsign`, `city`, `state`, `country`, `frequency`, `color_code`,
  `offset`, `ts_linked`, `ipsc_network`, `status`, `talkgroups`
  (inkl. Timeslot!) – **ohne Koordinaten** und ohne Locator.
- **Warum nötig:** Die DARC-Liste ist meldebasiert. Das neuseeländische
  **ZL-TRBO-Netz** (DMR-MARC/cBridge, KEIN BrandMeister) fehlt dort komplett –
  u. a. **ZL2JA Whanganui 439.2375 MHz (−5 MHz, CC1)**, seit 3.1.2024 der
  Nachfolger des National-System-Relais in Wanganui (Standort Landguard
  Bluff). radioid.net führt diese Relais inkl. TS-Belegung (ZL2JA: TS1
  TG1/TG13, TS2 TG530).
- **Verarbeitung im Generator** (`fetch_radioid` in `cpsgen.py`):
  - Filter: `country` per `dxcc`-Mapping (`DXCC_COUNTRY`), `status=ACTIVE`,
    nur VHF/UHF-Bänder des Geräts (2 m/70 cm – 927-MHz-TRBO- und HF-Links
    fallen raus), reine D-STAR-Systeme werden verworfen (radioid führt sie
    trotz `identity_type=DMR` im selben Verzeichnis).
  - `offset` wird auf die RX-Frequenz angewendet → TX-Frequenz.
  - **Dedup** über (Rufzeichen, Frequenz) gegen die DARC-Ergebnisse –
    bekannte Relais kommen nicht doppelt.
  - **Geocoding:** Da Koordinaten fehlen, wird `city, country` per Nominatim
    geokodiert (Cache `export/.geocache.json`, max. 1 Request/s – Fair-Use).
    Bei DE-Regionen mit `bundesland` werden Einträge anderer Bundesländer
    vorab verworfen (`state`-Feld), damit nicht landesweit hunderte Orte
    geokodiert werden. Nicht lokalisierbare Einträge landen mit dem Hinweis
    „Position unbekannt" ohne Entfernung in der Maske (sortieren bei
    `limits` zuletzt).
  - `ipsc_network` wird normalisiert: `ZL-TRBO`, `BrandMeister`, `DMRplus`
    (inkl. Schreibweise „DMR-plus"), `FreeDMR`, `DMR-MARC`. Das Netz steuert
    das TG-Profil (`dmr_channels_by_network`, Vorrang vor
    `dmr_channels_by_region`) und die Scanlisten-Gruppierung
    (z. B. `NZ-NORD TRBO SC` vs. `NZ-NORD BM SC`).
- **Achtung Datenkonflikte:** ZL2KB steht in der DARC-Liste als
  BrandMeister (439.650 MHz, Paraparaumu), bei radioid.net als ZL-TRBO
  (439.700 MHz, Kapiti) – vermutlich ist die DARC-Info veraltet, seit ZL-TRBO
  die National-System-Standorte ablöst. Vor Ort prüfen.
- DMR-ID-Datenbank (für `DMRDigitalContactList.CSV`):
  `https://radioid.net/static/users.csv` (weiterhin nicht automatisiert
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
