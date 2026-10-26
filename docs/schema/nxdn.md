# NXDN-Dateien

Das D890UV unterstützt NXDN (NEXEDGE) neben DMR. Alle `NX*.CSV`-Dateien gehören dazu.

## `NXSetting.CSV` – NXDN-Geräteeinstellungen

**Ein Datensatz, 43 Spalten:**

| Spalte | Bedeutung (soweit ersichtlich) |
|---|---|
| `OwnId` | Eigene NXDN Unit ID |
| `StationId` | Stations-ID (`12345`) |
| `StationType` | `0` |
| `OwnIdAbleMin`, `OwnIdAbleMax` | Erlaubter Unit-ID-Bereich |
| `TxAliasEn`, `TxAliasName` | Talker-Alias senden + Name |
| `NxdnRemoteAck` | ACK bei Remote-Befehlen |
| `SecondCallBeep`, `BeppInGroupCall`, `GroupInPriCall` | Hinweistöne für Anruftypen |
| `ReTryTimes` | Wiederholungen (`2`) |
| `TxBusyWait`, `DataAckWait` | Wartezeiten |
| `MicEnhance` | Mikrofon-Nachbearbeitung |
| `ResetTime` | `25` |
| `SoundMode` | `2` |
| `PriConfirm`, `RespondTime_nop`, `PttDelayTime_NOP` | Prio-/Response-Timing |
| `TxModuDelay`, `TxPreTime` | TX-Modulationsverzögerung (`10`, `2`) |
| `PriConfirmBeep`, `PriProBeeo`, `PriCallBeepDelay`, `SelCallAck`, `SelCallAckWait_nop`, `PriCallBeep`, `GroupCallBeep`, `SelCallBeep_nop` | Töne/LEDs je Rufart |
| `PriCallLed`, `GroupCallLed`, `SelCallLed_nop`, `SelCallLedEn_nop` | LED-Signalisierung |
| `StateMsg1`, `StateMsg2`, `DefaultState`, `StartState` | Statusmeldungen (Verweis auf `NXStateMSG.CSV`) |
| `RemoteKillState`, `ShutState` | Stun/Kill/Revive-Zustände |
| `NxdnMoni`, `NxdnMoniRan`, `NxdnMoniId` | NXDN-Monitor (Empfang aller IDs/RAN) |

> Viele Felder sind interne Enums (`0`/`1`/`2`). Bei eigener NXDN-Nutzung Werte in der CPS prüfen und hier nachdokumentieren.

## `NXDigitalContactList.CSV` / `NXTalkGroup.CSV`

NXDN-Kontakte. Identischer Header (10 Spalten):
`RADIO_ID`, `CALLSIGN`, `FIRST_NAME`, `LAST_NAME`, `CITY`, `STATE`, `COUNTRY`, `Attr`, `TxForbid`, `Ring`. Im Werkszustand beide leer.

## `NXReceiveGroupCallList.CSV`

| Spalte | Bedeutung |
|---|---|
| `No.` | Index |
| `Group Name` | Referenzname |
| `Contact` | Mitglieder (`\|`-Liste), leer = `""` |
| `Contact TG/DMR ID` | IDs, `-1` = ungültig/leer |

## `NXStateMSG.CSV` – Statusmeldungen

**Fest 50 Zeilen.** Spalten: `Valid` (`1`/`0`), `StateNum`, `TxForbid`, `Name` (16 Zeichen, mit Leerzeichen aufgefüllt), `Beep`. Ungenutzte Zeilen komplett `0`/leer.

## `NXEncryptionCode.CSV` – NXDN-Verschlüsselung

**Fest 32 Zeilen.** Spalten: `Valid`, `EMGCode` (15-Bit-Key), `KeyId`. Werkszustand alle `0`.

## NXDN-Kanalfelder in `Channel.CSV`

Kanalspalten 66–77 (NXDN-spezifisch, siehe [channels.md](channels.md)):

| Kanalspalte | Bedeutung |
|---|---|
| `nxdn_wn` | Wide/Narrow (6.25/12.5 kHz) |
| `NxdnRpga` | NXDN-Paging/RPTA |
| `nxdnSqCon` | Squelch-Bedingung |
| `NxdnTxBusy` | TX bei belegtem Kanal |
| `NxDnPttId` | PTT-ID senden |
| `EnRan` / `DeRan` | Encode/Decode RAN (Radio Access Number, 0–63; `255` = ungültig/Any) |
| `NxdnEncry` | Verweis auf `NXEncryptionCode`-KeyId |
| `NxdnGroupId` | NXDN Group ID |
| `NxdnIdNum` | Unit ID des Gesprächspartners |
| `NxdnStateNum` | Verweis auf `NXStateMSG`-Zeile |
| `txcc` | TX Color/Control (`1` im Werk) |
