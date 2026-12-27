# Codeplug Anytone D890UV

## Projektziel

Erstellung eines Codeplugs für das Anytone **D890UV** Funkgerät.

- **Gerät:** Anytone D890UV
- **Firmware-Version:** 1.04
- **Hersteller-CPS:** Anytone CPS (Customer Programming Software), passend zur FW 1.04

## Pflichtregeln

### 1. Versionierung

- Bei **jeder Änderung** am Projekt (Config, Schema, generierte Daten, Scripts, Dokumentation) wird die Versionsnummer hochgezählt.
- Die Versionsnummer muss **gut erkennbar** sein:
  - Zentrale `VERSION`-Datei im Projektroot (Format: `MAJOR.MINOR.PATCH`, z. B. `0.3.1`)
  - Die Versionsnummer wird zusätzlich in generierten Artefakten (Config-Header, CSV-Ausgaben) eingetragen, sofern das Format es zulässt.
- Versionierungsschema:
  - `MAJOR`: Grundlegende Strukturänderungen (Schema-Bruch, Formatwechsel)
  - `MINOR`: Neue Funktionen, neue Datenblöcke, neue Betriebsarten
  - `PATCH`: Korrekturen, Datenpflege, kleine Anpassungen

### 2. Changelog

- Für jede Änderung wird ein **ausführlicher Changelog** in `CHANGELOG.md` geführt.
- Jeder Eintrag enthält:
  - Versionsnummer und Datum
  - Was wurde geändert (Dateien, Kanäle, Zonen, Kontakte …)
  - Warum wurde es geändert
  - Quelle der Daten (z. B. Relais-Liste, CPS-Export, manuelle Eingabe)
- Format: jeweils neuester Eintrag oben.

### 3. README & Releases mitpflegen

- **`README.md`** wird bei jeder Feature-, Workflow- oder Struktur-Änderung **im selben Commit** aktualisiert (Features, Verzeichnisstruktur, Workflow, Fallen). README ist kein Nachzügler.
- **Bei jedem Version-Bump** wird ein annotierter Git-Tag `vX.Y.Z` auf den **Versions-Commit** gesetzt und mitgepusht:
  ```bash
  git tag -a vX.Y.Z -m "vX.Y.Z: <Kernpunkte aus dem Changelog>"
  git push origin main vX.Y.Z
  ```
- Bei MINOR/MAJOR zusätzlich ein **GitHub-Release** `$projektname X.Y.Z`
  anlegen. Das `gh`-CLI ist installiert und authentifiziert (Wlanfr3ak):
  ```bash
  gh release create vX.Y.Z --title "DL9FHX-Anytone-D890UV-Codeplug X.Y.Z" --notes-file <notes.md>
  ```
  Release-Text in der Form `## Aenderungen gegenueber <vorherige>` —
  **ASCII ohne Umlaute**, mit Verweis auf den `CHANGELOG.md`-Eintrag.
  Ohne Release-Tooling genügt der Tag (erscheint auf GitHub unter
  Releases).
- Bei MINOR/MAJOR trägt die Tag-Message die Kernpunkte des Changelog-Eintrags; bei PATCH genügt die Kurzzeile.

### 4. Externe Abhängigkeiten

- **Keine neuen externen Abhängigkeiten ohne ausdrückliche Freigabe**
  des Users. Bestehende, abgesprochene Dependencies: `requests`,
  `pyyaml`, `pyserial` (+ Windows-only `pywinauto`/`pygetwindow` für
  `cps_auto.py`) — vollständig in `tools/requirements.txt` und der
  README dokumentiert.
- Neue freigegebene Dependencies müssen **im selben Commit** in
  `tools/requirements.txt` (mit Mindestalter ~7 Tage, keine floating
  `latest`) und README eingetragen werden.

### 5. Geheimnisse & sensible Daten

- **Geheimnisse niemals in committete Dateien** — Passwörter/Keys nur
  über `.env` oder `env:VARIABLE`-Referenzen.
- Alles Sensible/Private gehört in `.gitignore` (bereits ausgenommen:
  `export/` inkl. Geräte-Backups, `Factory Config/`, fremde Codeplugs).
- **Datensparsamkeit:** Keine personenbezogenen Daten, Verlinkungen
  oder Erwähnungen im Repo, soweit vermeidbar. Auf mögliche
  Informationen dieser Art immer **hinweisen**.
- **Konkret (User-Entscheidung 2026-12-11):** Rufzeichen und DMR-ID
  dürfen in **Doku** stehen, aber in **committeten Configs** nur als
  Platzhalter `env:DMR_ID` / `env:CALLSIGN` / `env:APRS_COMMENT`
  (aufgelöst aus `.env`/Umgebung; `.env` ist gitignored, Vorlage:
  `.env.example`). Andere Nutzer müssen ihre eigenen Werte eintragen.
  Hinweis: In der Git-History stehen die echten Werte weiter (vor
  v0.25.0) — eine History-Rewrite wurde nicht durchgeführt.

## Vorhandene Daten / Ausgangslage

Verzeichnis `Factory Config/`:

| Pfad | Inhalt |
|---|---|
| `2026-09-25-export-all-factory-settings/` | Vollständiger CSV-Export der Hersteller-CPS (Werkszustand): 38 CSV-Dateien + `1.LST` Indexdatei |
| `2026-09-25-factory-settings/new.rdt` | Rohformat des Codeplugs, wie von der CPS gespeichert (binär, ~25 KB) |

Die `1.LST` listet alle 38 CSV-Dateien des Exports mit Index, u. a.:

- `Channel.CSV` – Kanäle (Analog + Digital, ~78 Spalten inkl. DMR-, APRS- und NXDN-Feldern)
- `DMRZone.CSV` – Zonen mit Kanalmitgliedern (`|`-separiert)
- `DMRDigitalContactList.CSV`, `DMRTalkGroups.CSV`, `DMRReceiveGroupCallList.CSV`, `RadioIDList.CSV`
- `ScanList.CSV`, `RoamingChannel.CSV`, `RoamingZone.CSV`, `GPSRoaming.CSV`, `APRS.CSV`
- `5ToneEncode.CSV`, `2ToneEncode.CSV`, `DTMFEncode.CSV`, `MDC1200*.CSV`
- `NX*.CSV` – NXDN-spezifische Dateien (Kontakte, Talkgroups, Settings, Encryption, State MSG)
- `AESEncryptionCode.CSV`, `ARC4EncryptionCode.CSV`, `EncryptionCode.CSV`, `NXEncryptionCode.CSV`
- `FM.CSV` – UKW-Rundfunk-Empfangskanäle (nur RX, siehe AP 6)
- `AMAir.CSV`, `AMZone.CSV` – Flugfunk-Airband AM (nur RX, siehe AP 6)
- `OptionalSetting.CSV`, `AlertTone.CSV`, `HotKey_*.CSV`, `PrefabricatedSMS.CSV`, `AnalogAddressBook.CSV`, `AutoRepeaterOffsetFrequencys.CSV`, `TalkGroupWhitelist(Repeater).CSV`, `DigitalContactWhitelist(Repeater).CSV`

## Arbeitspakete (Roadmap)

### AP 1 – CPS-Export analysieren und Config-Schema dokumentieren

- Alle CSV-Dateien des CPS-Exports analysieren: Spalten, Datentypen, Wertebereiche, Abhängigkeiten zwischen Dateien (z. B. Kanal → Scan List → Zone).
- Daraus ein **Schema für eine eigene Config** ableiten (z. B. YAML/JSON), aus der später CSV-Importe für die CPS oder der Codeplug generiert werden können.
- Das Schema wird **ausführlich dokumentiert** (Feld für Feld, inkl. zulässiger Werte und Verweisen auf die Original-CSV-Spalten).
- Ablage: `docs/schema/` (Dokumentation), `config/` (Config-Dateien).

### AP 2 – Rohformat (.rdt) reverse engineering

- Das von der CPS gespeicherte Binärformat (`new.rdt`) soll **falls möglich reverse-engineered** werden.
- Vorgehen: Vergleich bekannte CSV-Werte ↔ Hex-Dump, Änderung einzelner Felder in der CPS und Diff der `.rdt`, Aufbau einer Offset-/Struktur-Dokumentation.
- Ergebnis dokumentieren in `docs/rdt-format.md`; gefundene Strukturen ggf. als Parser/Generator in `tools/` ablegen.
- Falls das Format nicht vollständig geknackt werden kann, wird dokumentiert, welche Bereiche verstanden sind und wo offene Fragen bleiben.

### AP 3 – Gebietsauswahl mit Frequenz-Recherche und Auswahlmaske

- Der Nutzer soll **Städte bzw. Bundesländer angeben** können.
- Für die gewählten Gebiete werden die Frequenzen der Relais (DMR-Repeater, Analog-Repeater, ggf. NXDN) sowie weitere relevante Frequenzen herausgesucht.
- Die Daten werden so **aufbereitet**, dass sie über eine **Maske ausgewählt** werden können (Auswahloberfläche/Formular) und die Werte **optisch kontrolliert** werden können, bevor sie in den Codeplug übernommen werden.
- Ergebnis fließt in die Config aus AP 1 ein.
- Datenquellen (Relais-Listen, Behörden-/Verbandsverzeichnisse) werden je nach Verfügbarkeit festgelegt und in der Doku vermerkt.

### AP 4 – Betriebsarten abdecken

Der Codeplug soll folgende Betriebsarten abdecken:

- **Analog FM** (klassische Relais, Simplex)
- **DMR** (Talkgroups, Color Codes, Timeslots, Kontaktlisten, RX-Gruppen, Radio ID)
- **NXDN** (soweit vom Gerät und der CPS unterstützt – siehe `NX*.CSV` Exporte)

### AP 5 – Lizenzfreie Dienste / Notfallkommunikation

Zusätzlich zu den Amateurfunk-Kanälen sollen **lizenzfreie Dienste** abgedeckt werden, um im Notfall auch dort kommunizieren zu können, z. B.:

- **Freenet** (149 MHz, 6 Kanäle)
- **PMR446** (16 analoge + 32 digitale Kanäle)
- **LPD433** (69 Kanäle, 433,075–434,775 MHz)
- ggf. weitere relevante freie Frequenzen

**Reihenfolge:** Lizenzfreie Kanäle stehen **immer am Anfang der Kanalliste** – **LPD433 ab Kanal 1**, dann Freenet, PMR446, danach Seefunk und Amateurfunk – wie bei den vorprogrammierten Lizenzfrei-Sätzen üblicher Codeplugs.

Hinweis: Sendebetrieb auf diesen Diensten ist nur mit dafür zugelassenen Geräten erlaubt – die Kanäle dienen primär dem Empfang/Monitoring und der Notfallvorsorge. Dies wird in der Config/Doku entsprechend gekennzeichnet.

### AP 6 – RX-Empfangsdienste je Gebiet (nur Empfang)

Zusätzlich zu AP 3/AP 5 sollen **empfangbare Dienste der gewählten Region** (Stadt/Bundesland) aufgelistet und hinterlegt werden:

- **UKW-Rundfunk (FM, 87,5–108 MHz):** FM-Radiosender der jeweiligen Region auflisten und als Empfangskanäle hinterlegen. Das Gerät unterstützt UKW-Rundfunkempfang nativ (vgl. `FM.CSV` im CPS-Export).
- **Flugfunk (AM, 118–137 MHz):** Frequenzen der jeweiligen Region (Flugplätze, Tower, Ground, ATIS, Radar, Fluginformationsdienst etc.), nur RX. Unterstützt über die Airband-Funktion des Geräts (vgl. `AMAir.CSV`, `AMZone.CSV`).
- **Seefunk / Marine-VHF (156–162 MHz):** Relevante Schifffahrtskanäle hinterlegen – internationale Kanalnummerierung (z. B. Kanal 16 Notruf/Anruf, weitere Simplex-/Duplex-Kanäle für Küsten- und Binnenschifffahrt). Besonders bei Auswahl von Küstenregionen bzw. Bundesländern mit Bundeswasserstraßen relevant; ggf. regionsabhängig einspeisen.

Konvention: Alle Kanäle aus AP 6 werden in der Auswahlmaske (AP 3) gesondert gekennzeichnet/optisch kontrollierbar dargestellt. **TX-Sperren:** Das Zielgerät ist per TEST MODE bandoffen (`docs/bandsperre.md`) – seit v0.53.0 wird auf den RX-/Lizenzfrei-Kanälen **kein** `PTT Prohibit` mehr gesetzt (User-Entscheidung); die Sendefreigabe liegt beim Betreiber. Ausnahme: reine Downlinks ohne Sendegegenstelle (Wettersonden, Satelliten ohne Uplink) bleiben RX-only.

## Projektstruktur

```
AGENTS.md / CHANGELOG.md / VERSION
Factory Config/          # CPS-Werksdaten (read-only Referenz)
config/codeplug.yaml     # Master-Config (Generator-Eingabe)
config/schema/           # JSON-Schema zur Config-Validierung
data/                    # statische Kanaltabellen (Seefunk, Freenet, PMR, Airband, UKW)
docs/schema/             # CPS-Formatdoku je Dateigruppe
docs/datenquellen.md     # Quellen & Qualität der Frequenzdaten
tools/cpsgen.py          # Generator: fetch -> Maske -> build
export/                  # generiert: candidates.json, review.html, *-codeplug/
```

## Konventionen

- **Sprache:** Dokumentation und Changelog auf Deutsch; Code/Kommentare Deutsch oder Englisch nach Kontext.
- **Encoding:** CSV-Dateien der CPS sind UTF-8 mit `"`-Quoting – beim Generieren unbedingt exakt das CPS-Format einhalten (Spaltenzahl, Header, Quoting, Zeilenenden), sonst schlägt der Import fehl.
- **Referenzdaten:** Die Werks-Exporte in `Factory Config/` sind read-only-Referenz und werden **nicht verändert**.
- **Namensgebung generierter Dateien:** Datumspräfix `YYYY-MM-DD` wie im bestehenden `Factory Config/` Ordner.
