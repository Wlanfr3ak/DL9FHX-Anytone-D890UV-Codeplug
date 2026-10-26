# DMR-Dateien

## `RadioIDList.CSV`

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Radio ID` | DMR-ID/CCS7 des Geräts (`12345678`) – eigene ID aus der Amateurfunk-DMR-ID-Registrierung |
| `Name` | Referenzname (`My Radio`), benutzt von `Channel.CSV` Sp. `Radio ID` |

## `DMRTalkGroups.CSV`

Kontakte/Talkgroups für `Channel.CSV` (Sp. `Contact/Talk Group`).

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Radio ID` | TG/DMR-ID des Kontakts (Zahl) |
| `Name` | Anzeigename (`Contact1`) – **Referenz für Kanäle und RX-Gruppen** |
| `Call Type` | `Group Call`, `Private Call`, `All Call` |
| `Call Alert` | `None`, Ring/Online-Alert |

## `DMRReceiveGroupCallList.CSV`

RX-Gruppenlisten (welche TGs ein Kanal gleichzeitig hört).

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Group Name` | Referenzname für `Channel.CSV` Sp. `Receive Group List` |
| `Contact` | `\|`-separierte Kontaktnamen aus `DMRTalkGroups` |
| `Contact TG/DMR ID` | dto. IDs, gleiche Reihenfolge |

Werksbeispiel zeigt verdoppelte Zeichen im Namen (`GGrroouupp  LLii`) – CPS-Anzeigeartefakt; für eigene Listen normale Namen verwenden.

## `DMRDigitalContactList.CSV`

Große DMR-Kontaktdatenbank (z. B. komplette DMR-ID-Datenbank / BrandMeister-Liste). Header nur, im Werkszustand leer.

Spalten: `No.`, `Radio ID`, `Callsign`, `Name`, `City`, `State`, `Country`, `Remarks`, `Call Type`, `Call Alert`.

## `TalkGroupWhitelist(Repeater).CSV`

Whitelist für Repeater-Funktion (Timeslot-TGs, die das Gerät als Simplex-Repeater weitergibt). Spalten: `Code` (TG/DMR-ID), `Call Type`. Werkszustand leer.

## `DigitalContactWhitelist(Repeater).CSV`

Kontakt-Whitelist für Repeater-Funktion. Spalte: `Code`. Werkszustand leer.

## `RoamingChannel.CSV` / `RoamingZone.CSV`

DMR-Roaming (automatische Relaiswahl nach Empfangsqualität):

- `RoamingChannel.CSV`: `No.`, `Receive Frequency`, `Transmit Frequency`, `Color Code` (`No Use` = beliebig), `Slot` (`No Use`), `Name` (Referenz)
- `RoamingZone.CSV`: `No.`, `Name`, `Roaming Channel Member` (`|`-Namen)

Details auch in [settings.md](settings.md).
