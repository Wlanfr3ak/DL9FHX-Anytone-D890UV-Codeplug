# RX-Empfangsdienste (AP 6)

Dateien für die reinen Empfangsdienste des D890UV. **Alle nur RX** – keine
Sendefunktion, entsprechend gibt es hier keine TX-Felder.

## `FM.CSV` – UKW-Rundfunk

| Spalte | Bedeutung |
|---|---|
| `No.` | Index 1–100 (Scan-Liste `Add`), 101–200 (`Del`-Liste im Werk) |
| `Frequency[MHz]` | 87.5–108.0 MHz, 3 Dezimalstellen (`108.000`) |
| `Scan` | `Add` = beim FM-Scan berücksichtigen, `Del` = überspringen |
| `Name` | Sendername (`FM CH 1`) |

> Für AP 6: regionale UKW-Sender als `Add`-Einträge 1–100, `Scan=Del` nur für auszublendende Frequenzen.

## `AMAir.CSV` – Flugfunk-Airband (AM)

| Spalte | Bedeutung |
|---|---|
| `No.` | Index 1–256 Speicherkanäle; **257 = Airband-VFO-Arbeitskanal** |
| `Frequency[MHz]` | Airband, 4 Dezimalstellen (`125.5500`) – AM-Empfang 108–136.975 MHz |
| `Name` | Kanalname, 16 Zeichen mit Leerzeichen-Padding (`AM CH 001      `) |

## `AMZone.CSV` – Airband-Zonen

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Zone Name` | Referenzname |
| `Zone Channel Member` | `\|`-separierte Airband-Kanalnamen aus `AMAir.Name` |
| `A Channel` | Startkanal der Zone |
| `Scan Channel ` | (trailing Space im Header!) Scan-Kanal, leer im Werk |

## Seefunk / Marine-VHF

Es gibt **keine eigene Marine-CSV** – Seefunkkanäle werden als normale
Analog-Kanäle in `Channel.CSV` abgebildet (`Channel Type=A-Analog`,
`PTT Prohibit=On`, eigene Zone "Marine"/"Seefunk").

Referenz internationale Kanäle (Auswahl, RX-Frequenz; Duplexkanäle haben
abweichende TX-Frequenz +4,6 MHz):

| Kanal | RX-Freq [MHz] | Nutzung |
|---|---|---|
| 16 | 156.800 | Notruf/Anruf (DSC-Anrufkanal) |
| 70 | 156.525 | DSC – nur Daten, kein Sprechfunk |
| 06 | 156.300 | Sicherheit/SAR |
| 13 | 156.650 | Schiff-Schiff Navigation |
| 72/77 | 156.625/156.875 | Schiff-Schiff |
| 10, 12, 14 | 156.500/600/700 | Hafenbetrieb (duplex) |
| 80, 21 | 157.025/157.050 | Marina/Yacht (duplex) |

Lizenzhinweis: Seefunk-TX erfordert SRC/UBI-Zeugnis + Schiffszulassung – hier
strikt nur Empfang.
