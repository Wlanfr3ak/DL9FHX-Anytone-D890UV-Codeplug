# Kanäle: `Channel.CSV` und `ScanList.CSV`

## Channel.CSV

**Eine Zeile pro Speicherkanal.** Werkszustand: Kanäle 1–8 plus `4001` (Channel VFO A) und `4002` (Channel VFO B). 78 Spalten; die hintere Hälfte (ab Sp. 47) sind teilweise interne/undokumentierte NXDN- und DMR-Flags – bei Generierung Werks-Defaults verwenden, sofern die Funktion nicht gezielt genutzt wird.

### Spalten (beobachtete Werte des Werks-Exports in Klammern)

| # | Spalte | Bedeutung / Werte |
|---|---|---|
| 1 | `No.` | Kanalnummer; 1–4000 Speicher, 4001/4002 = VFO A/B |
| 2 | `Channel Name` | Anzeigename (Referenz für Zonen/Scanlisten) |
| 3 | `Receive Frequency` | MHz, 5 Dezimalstellen (`435.52500`) |
| 4 | `Transmit Frequency` | MHz, 5 Dezimalstellen; = RX bei Simplex |
| 5 | `Channel Type` | `A-Analog`, `D-Digital`, `A+D TX A` (RX analog+digital, TX analog), `D+A TX D` (TX digital); NXDN-Typ vermutlich weiterer Enum, im Werks-Export nicht belegt |
| 6 | `Transmit Power` | `Turbo` (weitere Stufen in CPS: Low/Mid/High/Turbo – zu verifizieren) |
| 7 | `Band Width` | `25K` (CPS bietet üblicherweise 12.5K/20K/25K) |
| 8 | `CTCSS/DCS Decode` | `Off` oder CTCSS-Freq (`131.8`)/DCS-Code |
| 9 | `CTCSS/DCS Encode` | wie Decode |
| 10 | `Contact/Talk Group` | Name aus `DMRTalkGroups.Name` (nur digital) |
| 11 | `Contact/Talk Group Call Type` | `Group Call` / `Private Call` / `All Call` |
| 12 | `Contact/Talk Group TG/DMR ID` | TG/DMR-ID (`12345678`) |
| 13 | `Radio ID` | Name aus `RadioIDList.Name` (`My Radio`) |
| 14 | `Busy Lock/TX Permit` | `Off`, `Always` (CPS bietet weitere CC-Regeln) |
| 15 | `Squelch Mode` | `Carrier` (Optionen üblich: Carrier/CTCSS/…&Signal) |
| 16 | `Optional Signal` | `Off`; Optionen: DTMF/2-Tone/5-Tone/MDC1200 |
| 17 | `DTMF ID` | Index auf `DTMFEncode.CSV` |
| 18 | `2Tone ID` | Index auf `2ToneEncode.CSV` |
| 19 | `5Tone ID` | Index auf `5ToneEncode.CSV` |
| 20 | `PTT ID` | `Off` |
| 21 | `RX Color Code` | DMR Color Code Empfang (`1`) |
| 22 | `Slot` | DMR-Timeslot (`1`/`2`) |
| 23 | `Scan List` | Name aus `ScanList."Scan List Name"` oder `Off` |
| 24 | `Receive Group List` | Name aus `DMRReceiveGroupCallList."Group Name"` |
| 25 | `PTT Prohibit` | `Off`/`On` – **TX-Sperre; für alle RX-only-Kanäle (AP 5/6) auf `On` setzen** |
| 26 | `Reverse` | Richtungsumkehr RX/TX (`Off`) |
| 27 | `Digital Duplex` | (`Off`) |
| 28 | `Slot Suit` | (`Off`) |
| 29 | `AES Digital Encryption` | `Normal Encryption` o. ä.; verweist auf `AESEncryptionCode.CSV` |
| 30 | `Digital Encryption` | `Off`; einfache DMR-Verschlüsselung (`EncryptionCode.CSV`) |
| 31 | `Call Confirmation` | `Off` |
| 32 | `Talk Around(Simplex)` | `Off` – Simplex-Betrieb auf RX-Freq bei Repeaterausfall |
| 33 | `Work Alone` | `Off` – Alleinarbeitsschutz |
| 34 | `Custom CTCSS` | Benutzerdefinierter Subton (`131.8`) |
| 35 | `2TONE Decode` | Index/Setting (`1`) |
| 36 | `Ranging` | DMR-Ranging (`Off`) |
| 37 | `Idle TX` | (`Off`) |
| 38 | `APRS RX` | `Off` |
| 39 | `Analog APRS PTT Mode` | `Off` |
| 40 | `Digital APRS PTT Mode` | `Off` |
| 41 | `APRS Report Type` | `Off` |
| 42 | `Digital APRS Report Channel` | Index (`1`) |
| 43 | `Correct Frequency[Hz]` | Frequenzkorrektur in Hz (`0`) |
| 44 | `SMS Confirmation` | `Off` |
| 45 | `Exclude channel from roaming` | `0`/`1` |
| 46 | `DMR MODE` | `1` (interner Modus-Enum) |
| 47 | `DataACK Disable` | `1` |
| 48–50 | `R5toneBot`, `R5ToneEot`, `Auto Scan` | 5-Ton BOT/EOT, Auto-Scan (`0`) |
| 51 | `Ana APRS Mute` | `0` |
| 52 | `Send Talker Alias DMR/NX` | `0` |
| 53 | `AnaAprsTxPath` | APRS-Analog-Sendepfad (`0`) |
| 54 | `ARC4` | ARC4-Encryption-Index (`0`) |
| 55 | `ex_emg_kind` | Emergency-Art (`0`) |
| 56 | `Rpga_Mdc` | MDC-Betrieb (`0`) |
| 57–58 | `DisturEn`, `DisturFreq` | Störer/Unterbrecher (`0`,`0`) |
| 59 | `dmr_crc_ignore` | CRC-Fehler ignorieren (`0`) |
| 60 | `compand` | Kompander (`0`) |
| 61 | `tx_talkalaes` | Talker-Alias über AES? (`0`) |
| 62 | `dup_call` | (`0`) |
| 63 | `tx_int` | (`0`) |
| 64 | `BtRxState` | Bluetooth-RX (`0`) |
| 65 | `idle_tx` | (`0`) |
| 66–77 | `nxdn_wn`, `NxdnRpga`, `nxdnSqCon`, `NxdnTxBusy`, `NxDnPttId`, `EnRan`, `DeRan`, `NxdnEncry`, `NxdnGroupId`, `NxdnIdNum`, `NxdnStateNum`, `txcc` | NXDN-Kanalfelder: Wide/Narrow, RAN-Code (255 = ungültig), Squelch-Cond., TX-Busy, PTT-ID, Enc-RAN/Dec-RAN, Encryption-Key, Group ID, Unit-ID, Status-Nr., TX-CC. Details: [nxdn.md](nxdn.md) |

> **Hinweis:** Spalten 46–77 sind CPS-interne Enums. Im Werks-Export durchweg `0`/`1`/`255`. Solange keine NXDN-Kanäle bzw. Spezialfunktionen genutzt werden, diese Werte 1:1 übernehmen.

## ScanList.CSV

**Eine Zeile pro Scanliste** (18 Spalten):

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Scan List Name` | Referenzname für `Channel.CSV` |
| `Scan Channel Member` | Kanalnamen, `\|`-separiert |
| `Scan Channel Member RX Frequency` | denormalisierte RX-Frequenzen, gleiche Reihenfolge, `\|`-separiert |
| `Scan Channel Member TX Frequency` | dto. TX |
| `Scan Mode` | `Off` o. a. |
| `Priority Channel Select` | `Off` o. a. |
| `Priority Channel 1` + RX/TX Frequency | Prio-Kanal 1 (Name + denorm. Freqs) |
| `Priority Channel 2` + RX/TX Frequency | Prio-Kanal 2 |
| `Revert Channel` | `Selected` u. a. – Rücksprungkanal |
| `Look Back Time A[s]` | `1.5` s |
| `Look Back Time B[s]` | `2.5` s |
| `Dropout Delay Time[s]` | `2.9` s |
| `Dwell Time[s]` | `2.9` s |

## `DMRZone.CSV` (Zonen; hier dokumentiert, weil kanalbezogen)

12 Spalten: `No.`, `Zone Name`, `Zone Channel Member` (`|`-Liste), `Zone Channel Member RX Frequency` und `…TX Frequency` (denorm.), `A Channel` + RX/TX Freq, `B Channel` + RX/TX Freq, `Zone Hide` (`0`).
