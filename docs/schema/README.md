# CPS-Export-Format – Übersicht

Analyse des CSV-Exports der Anytone-CPS für das D890UV (Firmware 1.04),
basierend auf dem Werks-Export in `Factory Config/2026-09-25-export-all-factory-settings/`.

## Allgemeine Formatkonventionen

| Merkmal | Beobachtung |
|---|---|
| Encoding | UTF-8 |
| Trennzeichen | `,` (Komma) |
| Quoting | **Jedes** Feld in doppelten Anführungszeichen `"…"` – bei Generierung exakt so einhalten |
| Header | Erste Zeile = Spaltennamen in `"…"` |
| Frequenzen | MHz als Dezimalzahl mit 5 Nachkommastellen (`435.52500`); Airband 4 (`125.5500`); FM-Radio 3 (`108.000`) |
| Listen in Zellen | Mehrere Einträge in einer Zelle, getrennt durch `\|` (z. B. `Channel 1\|Channel 2`), jeweils mit den Frequenzen in derselben Reihenfolge denormalisiert mitgeliefert |
| Booleans | `"Off"`/`"On"`, `"0"`/`"1"`, `"Add"`/`"Del"` – je nach Spalte verschieden |
| Zeilenenden | CRLF (Windows), Dateiende teils mit trailing `,` in der Headerzeile (z. B. `RoamingZone.CSV`, `MDC1200*.CSV`, `AlertTone.CSV`) |
| Indexdatei | `1.LST`: `<Zeilen-Nr>\|<Index>,"<Dateiname>"`; Kopfzeile `38` = Anzahl der gelisteten Dateien |

## Spezielle Nummerierungen (beobachtet)

- `Channel.CSV`: Kanäle `1..n`; **`4001` = Channel VFO A**, **`4002` = Channel VFO B** (immer vorhanden).
- `AMAir.CSV`: Airband-Kanäle `1..256`; Zeile **`257` = Airband-VFO-Arbeitskanal** (im Werkszustand Duplikat von CH 010).
- `FM.CSV`: Einträge `1..100` mit `Scan = Add`; Einträge `101..200` mit `Scan = Del` (Werkszustand: zweite Bank/Marker).
- Feste Tabellengrößen: `EncryptionCode.CSV` = 32 Zeilen, `NXEncryptionCode.CSV` = 32 Zeilen, `NXStateMSG.CSV` = 50 Zeilen, `GPSRoaming.CSV` = 32 Zeilen (werden immer vollständig exportiert, unbenutzte Zeilen mit `0`/`255` gefüllt).
- `EncryptionCode.CSV`: `Encryption ID` = `257 × Zeilennummer` (1→257, 2→514, …).
- `NXReceiveGroupCallList.CSV`: leere Referenz = `-1` / leerer String.

## Dateiindex (38 Dateien laut `1.LST`)

| # | Datei | Zweck | Detail-Doku |
|---|---|---|---|
| 0 | `Channel.CSV` | Speicherkanäle + VFO A/B (78 Spalten: Analog, DMR, APRS-, NXDN-Felder) | [channels.md](channels.md) |
| 1 | `RadioIDList.CSV` | DMR-/NXDN-Funkgeräte-IDs des Nutzers | [dmr.md](dmr.md) |
| 2 | `DMRZone.CSV` | Zonen (Kanalgruppen, A/B-Startkanal) | [dmr.md](dmr.md) |
| 3 | `ScanList.CSV` | Scanlisten inkl. Prioritätskanäle | [channels.md](channels.md) |
| 4 | `AnalogAddressBook.CSV` | Analoge Rufnummern (DTMF-Adressbuch) | [analog.md](analog.md) |
| 5 | `DMRTalkGroups.CSV` | DMR-Kontakte/Talkgroups | [dmr.md](dmr.md) |
| 6 | `PrefabricatedSMS.CSV` | SMS-Textbausteine | [settings.md](settings.md) |
| 7 | `FM.CSV` | UKW-Rundfunk-Empfangskanäle (nur RX) | [rx-services.md](rx-services.md) |
| 8 | `DMRReceiveGroupCallList.CSV` | DMR-Empfangsgruppen (RX Group Lists) | [dmr.md](dmr.md) |
| 9 | `5ToneEncode.CSV` | 5-Ton-Rufe (ZVEI1…) | [analog.md](analog.md) |
| 10 | `2ToneEncode.CSV` | 2-Ton-Rufe | [analog.md](analog.md) |
| 11 | `DTMFEncode.CSV` | DTMF-Codes | [analog.md](analog.md) |
| 12 | `HotKey_QuickCall.CSV` | Schnellwahl-Tasten | [settings.md](settings.md) |
| 13 | `HotKey_State.CSV` | Statusmeldungen auf Tasten | [settings.md](settings.md) |
| 14 | `HotKey_HotKey.CSV` | 18 programmierbare Tastenaktionen | [settings.md](settings.md) |
| 15 | `DMRDigitalContactList.CSV` | DMR-Kontaktdatenbank (Callsign/Name/Ort) | [dmr.md](dmr.md) |
| 16 | `AutoRepeaterOffsetFrequencys.CSV` | Auto-Repeater-Ablagen (600 kHz / 5 MHz) | [settings.md](settings.md) |
| 17 | `RoamingChannel.CSV` | DMR-Roaming-Kanäle | [settings.md](settings.md) |
| 18 | `RoamingZone.CSV` | DMR-Roaming-Zonen | [settings.md](settings.md) |
| 19 | `APRS.CSV` | APRS-Konfiguration (176 Felder, 1 Datensatz) | [settings.md](settings.md) |
| 20 | `GPSRoaming.CSV` | GPS-basierte Zonenumschaltung (32 feste Zeilen) | [settings.md](settings.md) |
| 21 | `OptionalSetting.CSV` | 199 Geräteeinstellungen (1 Datensatz) | [settings.md](settings.md) |
| 22 | `AlertTone.CSV` | 5 Alarmtöne à 5 Frequenz/Zeit-Paare | [settings.md](settings.md) |
| 23 | `NXEncryptionCode.CSV` | NXDN-Verschlüsselungscodes (32 fest) | [nxdn.md](nxdn.md) |
| 24 | `NXStateMSG.CSV` | NXDN-Statusmeldungen (50 fest) | [nxdn.md](nxdn.md) |
| 25 | `NXReceiveGroupCallList.CSV` | NXDN-Empfangsgruppen | [nxdn.md](nxdn.md) |
| 26 | `NXTalkGroup.CSV` | NXDN-Talkgroups/Kontakte | [nxdn.md](nxdn.md) |
| 27 | `AMAir.CSV` | Flugfunk-Airband AM (nur RX), 1–256 + VFO 257 | [rx-services.md](rx-services.md) |
| 28 | `AESEncryptionCode.CSV` | AES-Schlüssel | [settings.md](settings.md) |
| 29 | `ARC4EncryptionCode.CSV` | ARC4-Schlüssel | [settings.md](settings.md) |
| 30 | `AMZone.CSV` | Airband-Zonen | [rx-services.md](rx-services.md) |
| 31 | `NXDigitalContactList.CSV` | NXDN-Kontaktdatenbank | [nxdn.md](nxdn.md) |
| 32 | `TalkGroupWhitelist(Repeater).CSV` | Repeater-TG-Whitelist | [dmr.md](dmr.md) |
| 33 | `DigitalContactWhitelist(Repeater).CSV` | Repeater-Kontakt-Whitelist | [dmr.md](dmr.md) |
| 34 | `NXSetting.CSV` | NXDN-Geräteeinstellungen (43 Felder) | [nxdn.md](nxdn.md) |
| 35 | `MDC1200AddressBook.CSV` | MDC1200-Adressbuch | [analog.md](analog.md) |
| 36 | `MDC1200Encode.CSV` | MDC1200-Encoder | [analog.md](analog.md) |
| 37 | `EncryptionCode.CSV` | Normale Verschlüsselung (32 fest) | [settings.md](settings.md) |

## Abhängigkeitsgraph (Referenzen per Name/ID)

```
RadioIDList.Name ────────────────┐
DMRTalkGroups.Name ──┐           │
DMRReceiveGroupCallList.Name ──┐ │
AnalogAddressBook ──(kein Bezug)│ │
ScanList.Name ───────────────┐ │ │
                             ▼ ▼ ▼
                     Channel.CSV  (Referenzen: Contact/Talk Group,
                     Radio ID, Scan List, Receive Group List,
                     DTMF/2Tone/5Tone-ID per Index)
                             ▲
DMRZone."Zone Channel Member" ┘   (Kanalnamen |-separiert + denorm. Frequenzen)

AMAir.Name ──► AMZone."Zone Channel Member"
RoamingChannel.Name ──► RoamingZone."Roaming Channel Member"
DMRTalkGroups.(Name+ID) ──► DMRReceiveGroupCallList.(Contact+TG/DMR ID)
NXTalkGroup ──► NXReceiveGroupCallList
```

**Wichtig für Generierung:** Referenzen laufen über **Namen** (nicht IDs/Indizes),
Zonen/Scanlisten tragen die Frequenzen der Mitglieder redundant mit. Beim
Erzeugen müssen die denormalisierten Frequenz-Spalten konsistent zu den
Kanaldefinitionen gesetzt werden, sonst lehnt die CPS den Import ab oder das
Gerät zeigt falsche Daten.
