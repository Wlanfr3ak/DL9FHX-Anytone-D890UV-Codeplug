# Config-Format `config/codeplug.yaml`

Die Master-Config, aus der alle CPS-CSV-Dateien (und perspektivisch `.rdt`)
generiert werden. Validierung gegen `config/schema/codeplug.schema.json`.

Designprinzipien:

- **Namen als Referenzen** – wie die CPS: Kanäle referenzieren Zonen, Kontakte,
  Scanlisten per Name. Der Generator löst sie auf und füllt die
  denormalisierten Frequenzspalten.
- **Nur Abweichungen pflegen** – nicht gesetzte Felder bekommen die
  Werks-Defaults aus `Factory Config/` zugewiesen.
- **RX-only explizit** – `rx_only: true` setzt beim Export `PTT Prohibit=On`
  und sperrt den Sendebetrieb (Pflicht für AP-5/6-Kanäle).
- **Keine Geheimnisse** – Encryption-Keys nur als Referenz, nie im Klartext.

## Top-Level-Blöcke

| Block | Erzeugt | Beschreibung |
|---|---|---|
| `meta` | – | `config_version` (= VERSION), `schema_version`, `device`, `firmware`, `created` |
| `regions` | treibt Generator | Städte/Bundesländer + gewünschte Dienste (AP 3); der Generator recherchiert Frequenzen und befüllt channels/fm_broadcast/airband/marine |
| `radio_ids` | `RadioIDList.CSV` | Eigene DMR-ID(s) |
| `contacts` | `DMRTalkGroups.CSV`, `DMRDigitalContactList.CSV` | TGs/Kontakte: `id`, `name`, `call_type` (`group_call`/`private_call`/`all_call`), `call_alert`, optional `callsign/city/state/country/remarks`. **Hinweis:** Schlüssel darf nur einmal im YAML vorkommen – letzte Definition gewinnt. |
| `dmr_channels` | `Channel.CSV` (D-Digital) | TG-Profil je DMR-Relais: `1: [TS1-Kontaktnamen]`, `2: [TS2-Kontaktnamen]` – erzeugt pro Relais & TG einen Kanal (`<CALL>-<TGID>`) plus Zone + RX-Gruppe je Relais |
| `dmr_channels_by_region` | `Channel.CSV` (D-Digital) | wie `dmr_channels`, aber je Regionsname (`NZ-NORD: {1: [...], 2: [...]}`) – überschreibt das Default-Profil für Relais dieser Region |
| `dmr_channels_by_network` | `Channel.CSV` (D-Digital) | wie `dmr_channels`, aber je **Netzwerk** (normalisierter Name, z. B. `ZL-TRBO`) – hat Vorrang vor `dmr_channels_by_region`. Nötig, weil z. B. ZL-TRBO (DMR-MARC/cBridge) andere, statisch provisionierte TGs nutzt als BrandMeister. Scanlisten werden je Region+Netz getrennt (`NZ-NORD TRBO SC` vs. `NZ-NORD BM SC`) |
| `rx_group_lists` | `DMRReceiveGroupCallList.CSV` | Name + Liste von Kontaktnamen |
| `analog_address_book` | `AnalogAddressBook.CSV` | `number` + `name` |
| `channels` | `Channel.CSV` | siehe unten |
| `zones` | `DMRZone.CSV` | `name`, `members[]`, `a_channel`, `b_channel`, `hide` |
| `scan_lists` | `ScanList.CSV` | Mitglieder + Prioritäts-/Timing-Parameter |
| `fm_broadcast` | `FM.CSV` | `freq` (87.5–108.0), `name`, `scan` (`add`/`del`), `region` |
| `airband` | `AMAir.CSV`, `AMZone.CSV` | `channels[]` (`freq` 108–136.975, `name`), `zones[]` (`members`, `a_channel`) |
| `marine` | `Channel.CSV` (analog, rx_only) | `channel_no` (int. Kanalnr.), `freq`, `name`, `duplex`, `note` |
| `license_free` | `Channel.CSV` | `freenet.enabled`, `pmr446.enabled`, `lpd433.enabled`, `prs.enabled` (NZ UHF-CB, 80 Kanäle) – Generator legt Standardkanäle an; `tx_allowed: true` je Dienst schaltet TX frei (Default RX-only), ebenso das Zeilen-Flag `tx_allowed_for_this_radio` in `license_free.csv` |
| `hotspot` | `Channel.CSV`, `DMRZone.CSV`, `DMRReceiveGroupCallList.CSV` | Pi-Star/MMDVM-Hotspot(s): Einzel-Objekt **oder Liste** (je Eintrag eine Zone). Felder je Eintrag: `enabled`, `name` (Zone+Kanal-Präfix), `rx_freq`/`tx_freq` (MHz), `color_code`, `slots[]` (Simplex `[2]`, Duplex `[1,2]`), `power` (`low`/`mid`/`high`/`turbo` → CPS `Low`/`Mid`/`High`/`Turbo`), `rx_group_all` (alle TGs in einer RX-Gruppe `RX <name>`), `talkgroups[]` (Kontaktnamen aus `contacts[]`, je TG ein Kanal `<name>-<TGID>`). Keine Scanliste. |
| `satellites` | `Channel.CSV` (eigene Zone SATELLIT) | `enabled` – FM-Sats als Duplex-Kanäle (Downlink/Uplink), NOAA als RX-only; Daten `data/satellites.csv` |
| `aprs` | `APRS.CSV` | Analog-APRS: `callsign`, `ssid`, `freq_mhz` (144.800), `digi_path`, `icon`/`symbol_table`, `comment`, `dmr_aprs_tg`, optional `fixed_location`+`lat`/`lon` |
| `gps_roaming` | `RoamingChannel/Zone`, `GPSRoaming` | `enabled`, `radius_m`, `max_zones` (≤32) – nächste DMR-Relais mit Koordinaten werden Roaming-Zonen + GPS-Kreise |
| `signaling` | `DTMFEncode`, `2ToneEncode`, `5ToneEncode`, `MDC1200*` | Rufsignal-Definitionen |
| `nxdn` | `NX*.CSV` | `settings`, `contacts`, `talk_groups`, `rx_group_lists`, `state_messages` (max. 50), `encryption` (max. 32) |
| `roaming` | `RoamingChannel/Zone`, `GPSRoaming` | DMR-Roaming + GPS-Zonen |
| `encryption` | `EncryptionCode`, `AES`, `ARC4` | nur Referenzen! |
| `settings` | `OptionalSetting`, `APRS`, `AlertTone`, `HotKey*`, `PrefabricatedSMS` | `passthrough` = rohe Feldmap für OptionalSetting |
| `output` | – | `dir`, `date_prefix`, `charset` |

## `channels[]` im Detail

Pflichtfelder: `name`, `rx_freq`, `tx_freq`, `mode`.

| Feld | Typ | Export-Mapping (Channel.CSV-Spalte) |
|---|---|---|
| `name` | string ≤16 | `Channel Name` (Referenz für zones/scan_lists) |
| `rx_freq` / `tx_freq` | MHz | `Receive/Transmit Frequency` (5 Dez.) |
| `mode` | enum | `analog`→`A-Analog`, `dmr`→`D-Digital`, `a_d_tx_a`→`A+D TX A`, `d_a_tx_d`→`D+A TX D`, `nxdn`→NXDN-Typ |
| `power` | enum | `Transmit Power` (`low`/`mid`/`high`/`turbo`→`Turbo`) |
| `bandwidth` | enum | `Band Width` (`12.5K`/`20K`/`25K`) |
| `scan_list` | string | `Scan List` (Name aus `scan_lists[]`) |
| `rx_only` | bool | → `PTT Prohibit=On` |
| `radio_id` | string | `Radio ID` (Name aus `radio_ids[]`) |
| `analog.*` | objekt | CTCSS/Squelch/Signal-Felder (Sp. 8–20, 34–35) |
| `dmr.*` | objekt | Contact/CallType/CC/Slot/RX-Group/Encryption (Sp. 10–12, 21–22, 24, 29–30) |
| `nxdn.*` | objekt | RAN/GroupID/UnitID/Encryption (Sp. 66–77) |

Vollständige Feldliste der Ziel-CSV: [channels.md](channels.md).

## Beispiel – Minimal-Config

```yaml
meta:
  config_version: "0.3.0"
  schema_version: 1
  device: "Anytone D890UV"
  firmware: "1.04"

regions:
  - name: "Nürnberg"
    bundesland: "Bayern"
    services: [dmr, analog_repeater, fm_broadcast, airband]

radio_ids:
  - id: 2621234
    name: "DO1XX"

license_free:
  freenet: { enabled: true }
  pmr446:  { enabled: true }
```

Der Generator würde daraus: DMR-/Analog-Relais Nürnberg + UKW-Sender
Nürnberg + Airband EDDN + Freenet-6/PMR446-16 als RX-Kanäle + eine Zone je
Dienst + Scanliste.
