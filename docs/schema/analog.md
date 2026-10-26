# Analog-Signalisierung

Dateien für analoge Rufsysteme (Selektivrufe, PTT-ID). Werden von `Channel.CSV`
über `Optional Signal` + ID-Felder referenziert.

## `AnalogAddressBook.CSV`

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Number` | Rufnummer (String, `12345`) |
| `Name` | Anzeigename |

## `DTMFEncode.CSV`

Spalten: `DTMF ID`, `DTMF Encode`. Werkszustand leer (nur Header). DTMF-Strings für `Channel.CSV` Sp. `DTMF ID`.

## `2ToneEncode.CSV`

| Spalte | Bedeutung |
|---|---|
| `NO.` | Index |
| `1st Tone Frequency[Hz]` | Erste Tonfrequenz (`321.7`) |
| `2nd Tone Frequency[Hz]` | Zweite Tonfrequenz (`928.1`) |
| `Name` | Anzeigename |

## `5ToneEncode.CSV`

| Spalte | Bedeutung |
|---|---|
| `NO.` | Index |
| `Encode ID` | 5-Ton-Folge hex (`123456789ABCDE`) |
| `Encode/Decode Standard` | `ZVEI1` u. a. (CCIR, EEA, …) |
| `Time Of Encode Tone[ms]` | Tondauer (`70` ms) |
| `Name` | Anzeigename |

## `MDC1200AddressBook.CSV`

| Spalte | Bedeutung |
|---|---|
| `ID` | MDC1200-ID (`0`) |
| `Type` | `0` |
| `Attr` | `0` |
| `ACK` | `0` |
| `GROUP_ID` | `1` |
| `PRI_ID` | `1` |
| `Name` | Anzeigename |

Header endet mit trailing `,` (leere 8. Spalte).

## `MDC1200Encode.CSV`

| Spalte | Bedeutung |
|---|---|
| `ID` | Index |
| `Enc_Type`, `ENC_KIND`, `ENC_MDC_ACK` | Encoder-Typ/Kind/ACK (`0`) |
| `ENC_GROUP_ID`, `ENC_PRI_ID` | Gruppen-/Prio-ID (`1`) |
| `ENC_MDC_ENC_NAME` | Name |

Header endet mit trailing `,`.
