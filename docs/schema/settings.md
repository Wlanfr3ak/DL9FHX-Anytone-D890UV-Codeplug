# Geräteeinstellungen & sonstige Dateien

## `OptionalSetting.CSV` – 199 Felder, ein Datensatz

Geräte-globalen Einstellungen. Keine Header-Beschreibung in der CPS-Doku –
die folgende Gruppierung basiert auf den Feldnamen. Viele sind interne Enums
(`0`=off/Standard). Felder mit Text statt Zahl: `Start_Char`, `Password_Char`,
`Start_Char2` (Boot-Anzeigetexte).

### Gruppen

**Audio/Anzeige:** `Beep`, `MicLevel`, `AnaMic`(=2), `MaxVol`, `VolType`,
`MinVolData`, `EarMaxVol`, `MicInBlueTooth`, `SpkInBlueTooth`, `BhtMicGain`,
`BhtSpkGain`, `EnSoundEffect`, `VolNoteEn`, `SqOnVoice`, `AnaSqOnVoice`,
`TalkTips`, `Boot_Sound`, `OverVoice`, `Voice_Note`, `MsgRing`, `CallRing`,
`SoundMode`-artige Töne.

**Display/UI:** `Lightness`, `AutoBKLightTime`, `Language`, `FreqDis`,
`DateDisKind`, `DateDisFormat`, `ChanNumDisKind`, `ChanNameColour`,
`ChanNameColourB`, `ZoneNameColourA`/`B`, `CallSignColour`,
`WorkCharDisColour`, `ChanDisCtr`, `MenuDisWorkContact`, `NightMode`,
`ZoneBarsEn`, `DiviDisEn`, `bkpic`, `StartDspSet`, `Start_Char`,
`Reserved_Start_Char`, `Start_Char2`, `FixRomanStartOp`, `MainState`,
`SubMode`, `TalkOverPoint`, `ApoKind`.

**Bedienung/Tasten:** `KeyLock`, `PfLongTime`, `MenuLowPower`, `VoxHeadset`,
`VOX`, `VOX_Delay`, `BhtHoldTime`, `BhtHoldDelay`, `BhtPttHold`,
`PttSleepTime`, `DialGroupHold`, `DialPrivateHold`, `GroupTalkHold`,
`PersonTalkHold`, `AnaHoldTime`, `CurTalkPathHold`, `FixTimeMute`,
`TxDimWait`, `RxDimWait`.

**Squelch/Scan:** `SQL1`, `SQL2`, `STE_Type`, `STE_Freq`, `SteTime`, `DcsSte`,
`ScanType`, `Scan_Pri_Current`, `PriZoneA`, `PriZoneB`, `AutoScan`-nah,
`AmSqLevel`, `AmOffset`, `SateAnaSql`.

**Betriebsmodi/Boot:** `Work_FMCH`, `FM_VFO`, `Work_Zone1`, `Work_Zone2`,
`FM_En`, `Record_En`, `RecordDelay`, `WtRecordNote`, `StartChUse`,
`StartZone1`, `StartZone2`, `StartCurChan1`, `StartCurChan2`, `StartTestGps`,
`StartResetEn`, `AutoPowerOff`, `TOT`, `TotPreEn`, `PowerSave`, `Password`,
`FailAlarm`, `MonType`, `LastCallDis`, `LastHeardChanSet`, `comVersion`,
`TimeRoamOn`, `CurRoamZone`, `RoamEffectChanDis`.

**DMR/Digital:** `DigiStunKillEn`, `Reserved_DigiKillEn`, `RemoteMoniEn`,
`DigiMoni`, `DigiMoniCc`, `DigiMoniId`, `DigiEmgKind`, `GroupCallS_Ext`,
`Contact_Compression`, `RX_Contact_Compression`, `File_Optimization`,
`MsgOacsuSet`, `SmsFormat`, `DataACK`-nah, `DmrRasEn`, `Drc`,
`Dial*`-Hold (s. Bedienung), `RepMode`, `RepCcLimit`, `RepSlotPathA/B`
(Simplex-Repeater!), `VcallRpheader`.

**Repeater/Offset:** `AutoRepeater`, `UhfAutoRep`, `VhfAutoRep`,
`UhfAutoRep2`, `VhfAutoRep2`, `CurUhfAutoRep`, `CurVhfAutoRep`,
`AutoRepFreq0..3` (136/174/400/480), `AutoRepMinFreqV2/MaxFreqV2`,
`AutoRepMinFreqU2/autoRepMaxFreqU2` (136/174/400/480), `OutRepNote`,
`OutNoteTimes`, `AutoRepeaterB`, `BsModeCheck`, `TimeBsCheck`,
`BsCheckTimes`.

**GPS/APRS:** `Gps`, `GpsMode`, `GpsReplyEn`, `GpsTextUsed`, `TmZone`,
`AprsUpDate`, `AprsTxFreq`, `AprsDistanceDis`, `ManDownWait`, `SateLocalKind`,
`SateTxPower`, `SateAosLimit`, `StartTestGps`, `CurWxChan`, `WxAlarmSign`,
`WanderPerod`, `WanderEffectWait`, `MissCallFilter`, `IdleWait`,
`IdleWait`-nah.

**Bluetooth:** `BlueToothOn`, `MicInBlueTooth`, `SpkInBlueTooth`,
`BhtMicGain`, `BhtSpkGain`, `BhtHoldTime`, `BhtHoldDelay`, `BhtPttHold`.

**Airband/FM/SAT:** `Work_FMCH`, `FM_VFO`, `FM_En`, `FmMon`, `AmChanVfo`,
`CurAmChan`, `AmOffset`, `AmSqLevel`, `Sate*`, `CurWxChan`.

**Protokoll/NXDN:** `DigiProtocal` (`0`=DMR? `1`=NXDN?), `NxdnMic`(`2`),
`ResetDigiProtocal`, `RxNr`, `TxNr` (Noise Reduction).

**Weitere:** `TbST`, `TalkTips`, `Preamble`, `PreWave`, `Ext_Opt1`,
`Ext_Opt2`, `Reserved_EMG_Kind`, `MeasurePeriod`, `CallModeDisKind`,
`BookOwnId`, `RemoteKill`-nah, `ShutState`-nah, `Stretch`.

> **Vorgehen:** Da viele Felder intern sind, empfiehlt sich `settings.passthrough`
> in `codeplug.yaml` (Feld→Wert) statt jedem Feld eine YAML-Struktur zu geben.
> Bei Einsatz neuer Funktionen (Repeater, Satellite, WX) einzelne Felder
> gezielt in der CPS verifizieren und Doku ergänzen.

## `APRS.CSV` – APRS-Konfiguration, ein Datensatz (176 Felder)

Blöcke:

- **Timing/Roaming:** `Manual TX Interval[s]` (40), `APRS Auto TX Interval[s]`, `Support For Roaming`, `Repeater Activation Delay[ms]`, `Transmit Delay[ms]` (1200), `Prewave Time[ms]` (1500)
- **Festposition:** `Fixed Location Beacon`, `LatiDegree/LatiMinInt/LatiMinMark`, `North or South`, `LongtiDegree/LongtiMinInt/LongtiMinMark`, `East or West Hemisphere`
- **Digitale APRS-Kanäle 1–8:** je `channelN`, `slotN`, `Aprs TgN`, `Call TypeN` (Kanalindex 4001 = VFO A, TG 5057; `Call Type` 0)
- **Analog-APRS:** `APRS TG`, `Call Type`, `TOCALL` (`APAT51`), `TOCALL SSID`, `Your Call Sign` (`BG6LKK`), `Your SSID` (8), `APRS Symbol Table` (`/`), `APRS Map Icon` (`&`), `Digipeater Path` (`WIDE1-1`), `Enter Your Sending Text`, `Transmission Frequency [MHz]`, `Send Sub Tone`, `CTCSS`, `DCS`, `Transmit Power`
- **Empfangsfilter 1–32:** je `Receive FilterN`, `Call SignN`, `SSIDN`
- **Paketarten-Maske:** `POSITION`, `MIC-E`, `OBJECT`, `ITEM`, `MESSAGE`, `WX REPORT`, `NMEA REPORT`, `STATUS REPORT`, `OTHER` (`1`=anzeigen)
- **APRS-Sendefrequenzen 0–7:** `Transmission Frequency0..7` (im Werk `144.64` = europäische APRS-Frequenz)

> Der Werksdatensatz enthält eine Beispiel-Konfiguration (chinesischer
> TOCALL `APAT51`, Callsign `BG6LKK`). Für uns: eigene Rufzeichen/SSID setzen,
> europäische 144.800 MHz prüfen.

## `AlertTone.CSV`

5 Alarmtöne, je 5 Frequenz/Zeit-Paare: `FreqXY` (Hz), `TimeXY` (ms), X=Ton 1–5, Y=Teilton 1–5. `0` = nicht genutzt. Werk: typische Auf-/Abtöne (700/1500/1900/1200/900 Hz-Muster).

## `HotKey_*.CSV`

- `HotKey_QuickCall.CSV`: 4 Einträge à `Operation Type`, `Call ID` (beide `Off`)
- `HotKey_State.CSV`: `No.`, `State Content` (Status-Text)
- `HotKey_HotKey.CSV`: 18 Tasten. Spalten: `Key`, `Mode` (`Menu`/`Call`), `Menu`, `Call Type`, `Call Object`, `Call Object Call Type`, `Call Object TG/DMR ID`, `Digi Call Type`, `Content`

## `PrefabricatedSMS.CSV`

`No.`, `Text` – SMS-Vorlagen (5 Werks-Texte). Zeilen können beliebig ergänzt werden.

## `AutoRepeaterOffsetFrequencys.CSV`

2 Einträge: `Offset Frequency` = `600.00 KHz` (2 m) und `5.00000 MHz` (70 cm) – Standard-Ablagen für Auto-Repeater-Erkennung. Deutsche Relais: 2 m = −600 kHz, 70 cm = −7,6 MHz → für deutsche Codeplugs den 70-cm-Wert auf `7.60000 MHz` anpassen!

## `RoamingChannel.CSV` / `RoamingZone.CSV` / `GPSRoaming.CSV`

DMR-Roaming + GPS-gesteuerte Zonenwahl:
- `RoamingChannel.CSV`: `No.`, `RX Freq`, `TX Freq`, `Color Code`, `Slot` (jeweils `No Use`=auto), `Name`
- `RoamingZone.CSV`: `No.`, `Name`, `Roaming Channel Member` (`|`-Liste); Header mit trailing `,`
- `GPSRoaming.CSV`: **fest 32 Zeilen**: `OnOff`, `Zone`, `Latitude/Longtitude Degree`, `North or South`/`East or West`, `Latitude/Longtitude Minute`, `…Minute1`, `Radius(Meter)`; ungenutzte Zeilen = `255`/`33488895`-Platzhalter.

## Verschlüsselungsdateien

| Datei | Struktur | Bemerkung |
|---|---|---|
| `EncryptionCode.CSV` | `No`, `Encryption Key`, `Encryption ID` (=257×n); fest 32 Zeilen | Normale DMR-Verschlüsselung |
| `AESEncryptionCode.CSV` | `id`, `num`, `aeskey`; im Werk leer | AES-256 |
| `ARC4EncryptionCode.CSV` | `id`, `aeskey`; leer | ARC4 |
| `NXEncryptionCode.CSV` | `Valid`, `EMGCode`, `KeyId`; fest 32 | NXDN (s. nxdn.md) |

> ⚠️ **Sicherheit:** Echte Schlüssel **nicht** in die Versionierung committen.
> Im Config nur Referenzen/Platzhalter (`encryption.*`) – Schlüssel lokal
> pflegen oder via Secrets-Mechanismus einbringen.
