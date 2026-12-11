# Firmware-Diff 1.04 → 1.05 (D890UV)

Stand: 2026-12-14. Vollständiger Eigenvergleich der offiziellen
Pakete `D890UV_V1.04` (Build 2026-03-05/07) und `D890UV V1.05 DMR
official release 260521` (Build 2026-05-20/21), beide in
`~/Downloads`. Methodik: Byte-/String-Diff der `.CDD`-Images
(kein Ghidra-Import der 1.05 nötig — alle Befunde sind
beweisbar auf Binärebene).

> **Projekt-Constraint:** unser Gerät bleibt auf **1.04**
> (Verkäufer-Absprache). Dieses Dokument dient der Kenntnis —
> nicht als Update-Empfehlung.

## 1. Paket-Inhalt: was sich geändert hat

| Komponente | 1.04-Paket | 1.05-Paket | Diff |
|---|---|---|---|
| MCU-Firmware | `D890UV_V1.04_20260305.CDD` 1.674.504 B | `D890UV_V1.05_20260521.CDD` 1.675.272 B | **+768 B (+0x300)** |
| `.CDI`-Descriptor | 278 B | 278 B | identisch außer Längenfeld (`0x198d08`→`0x199008`), Ladeadresse `0x0800c000` gleich |
| `.spi`-Descriptor | 51 B `"D890UV  V100 … V100"` | 51 B, identischer Text | **„V100" bleibt** — HW-Revision unverändert |
| SCT3288-Basisband | `SCT3288QD_UpdateFlash_V3_01_01A6_20250610.hex` | gleiche Datei | **md5-identisch** (Vendor: „no change" ✓) |
| NR-Board-FW | `D890_NR_BOARD_V112_20260306.ufw` | gleiche Datei | **md5-identisch** (Vendor: „V112 no change" ✓) |
| NR-Update-Tool | `JLUartUpdate/JL Bootloader.exe` + Newtonsoft.Json.dll | `Eng D890UV JL Bootloader.zip` | **neu paketiert** (englische Tool-Variante) |
| Icon-Paket | `D890UV_ICON_V101.CDD` 4.226.627 B | `D890UV_ICON_V102_20260324.CDD` 4.240.963 B | **+14.336 B**, CDI 8896→9174 B |
| CPS | `D890UV_Setup_1.04.exe` 3.821.905 B | `D890UV_Setup_1.05.exe` 3.817.912 B | InstallAware-Installer (`MZP`-Header) |
| Docs | 9 PDFs + `~$ange Log…`-Lockfile | gleicher Satz | Anleitungen identisch |

**Versionsblock des 1.05-Pakets** (Vendor): FW V1.05 · CPS V1.05 ·
NR-Board V112 (no change) · Icon V1.02 · SCT3288 V3_01_01A6
(no change) · BT 10024 (no change).

## 2. Vendor-Changelog 1.05 (offiziell, 14 Punkte)

Quelle: `A READ FIRST - Update Instructions/Change Log - D890UV FW_CPS.pdf`.

1. Analog-APRS-RX verbessert.
2. **Cross-Band-Repeater**: Audio lief analog nur in eine Richtung — gefixt.
3. Digital-Monitor verbessert (Referenz: „168 picks up way more").
4. **Online Alert** in Gruppenrufen funktionierte nicht — gefixt.
5. **DTMF aus dem Analog-Adressbuch** funktionierte nur auf VFO A —
   auf VFO B tat sich nichts — gefixt.
6. **AM-Airband-Scan**: Geschwindigkeit verbessert.
7. **2-Tone-Decodierung** bei eng beieinanderliegenden Frequenzen
   (z. B. 18,5 Hz Abstand) schlug fehl — gefixt.
8. **BT03-Funkmikrofon** funktionierte schlecht — gefixt.
9. **Zeitzonen +9:30 und +10:30** fehlten — ergänzt. *(Binär verifiziert,
   s. §4.)*
10. **Scan-Gruppen-Limit 50 → 100 Kanäle**.
11. **Neuer Recovery-Pfad**: Radios, die nach NR-Update „APRS/NR version
    null" zeigen und nicht mehr in den NR-Update-Modus kommen, können
    per **PF1+PF3 beim Einschalten** in den NR-Update gezwungen werden.
12. **„Flash Error !! Check & Change"** nach FW-Upgrade — gefixt.
    *(String `Check&Change` steht im Boot/Test-Cluster — siehe RE-1.)*
13. **BT-KISS-TNC** für APRSDroid verbessert.
14. **MMDVM-Duplex-Hotspot**: erste zwei PTT-Versuche schlagen fehl,
    wenn der Hotspot nahe seiner Hold-Time (~4 s) liegt — AnyTone erklärt
    das als **nicht per Firmware lösbar** (Repeater-Aktivierung ↔ Sync-
    Race); Workaround: `MMDVMHost → DMR → TXHang > 10` (WPSD/Pi-Star).

Wichtiger Hinweis im Dokument: **Nach FW-Update ist MCU-Reset
Pflicht** (PTT+PF1 beim Einschalten → „MCU Reset, Please Wait") —
sonst „Flash Error"-Symptome (Item 12 bekämpft genau diese Fälle).

## 3. Die größte binäre Änderung: **Sprachen-Swap Türkisch → Russisch**

Der permissive UTF-16-String-Diff zeigt eine **komplette
UI-Lokalisierungs-Rotation**, die der Vendor-Changelog nicht erwähnt:

- **ENTFERNT**: ~758 Türkisch-Strings (gesamte tr-UI: `Ayar`,
  `Frekans`, `Kanal`, `Tarama`, `Kayıt`, `Şifreleme`, `İstasyon`,
  …). Strings mit Latin-Ext-Zeichen: **416 → 1**.
- **NEU**: ~700+ kyrillische Strings (`Русский` selbst als
  Sprachmenü-Eintrag @ `0x176172`; `Язык` = „Sprache"; `Радиостанция`,
  `Роуминг`, `зоны`, `BT сопряжение`, `DMR-режим`, `PF1 коротко` …).
- Sprachname `English` bleibt (@ `0x17aab6` → `0x17e038`).
- **Effekt auf unsere RE-Erkenntnisse:** der Sprach-Index
  `DAT_200148e5` (RE-2/RE-9, „×8-Stride in String-Deskriptor-Tabellen")
  adressiert in 1.05 eine **andere Sprachmenge** — tr-Offsets sind
  ungültig; die Mechanik (Stride-8-Deskriptoren, multilingual
  strukturell) bleibt identisch.

Nebenbei: Das englische Label-Set bekam eine **Case-Normalisierung**
(`Rx`→`RX`, `Tx`→`TX`, `Cc`→`CC`, `Id`→`ID`, `Ver.`→`Ver` —
z. B. `Sct 3288 Ver.:` → `SCT 3288 Ver:`, `Caller Id:` → `Caller ID:`).

## 4. Binär verifizierte Feature-Änderungen

### 4.1 Zeitzonen +9:30 / +10:30 — im Image belegt

`UTC+09:30` @ `0x172f1e` und `UTC+10:30` @ `0x172ea2` existieren
**nur in 1.05**. Die `UTC+`-Stringliste wuchs 18 → 20 Einträge,
`UTC-` bleibt 13. (NZ-relevanter Vendor-Punkt 9 — für uns ohne
Bedeutung, +12/+13 gab es schon.)

### 4.2 Action-Enum & Hotkey-Registry: **byte-identische Struktur**

Die Action-Registry (RE-10/RE-11) liegt in 1.05 bei
**`0x081405a0`** (1.04: `0x0813ffc4`, Shift **+0x5dc**).
Alle 51 Records: identische Marker/IDs (Leader 4,9,0xe,…,0x36;
Quads `{5-8},{a-d},{0f-12},{14-17},{19-1c},{1e-21},{23-26},
{28-2b},{2d-30},{32-35}`). Handler-Adressen um ~+0x354
verschoben (Rebuild), **kein neuer Action-Code** — die
`action-enum-map.txt` (Record=0x10) gilt unverändert für 1.05.

### 4.3 Neue BT/AT-Kommandos: `+SPK:0` / `+SPK:1`

Einzige neue ASCII-Strings im Kommando-Bereich (`0x13f411`),
Nachbarn `+KEY=`, `+PTT=P/R`, `+AGHF:`, `+ADATA:`, `+HFREQ:` —
die **BT-Kommando-Tabelle**. `+SPK` = Speaker-Routing
(BT-extern vs. intern; russische UI dazu: `BT+внут.дин.` =
„BT+interner Lautsprecher"). Passt zu Vendor-Items 8+13
(BT03-Mic, KISS-TNC) **und** zum 1.04-Feature „SubSpk in TX".

### 4.4 Neu im String-Set (nicht im Vendor-Log erwähnt)

| String(s) | Deutung |
|---|---|
| `Hytera SMS`, `Motorola SMS` | **SMS-Format-Auswahl** (Hersteller-Dialekte für DMR-SMS) |
| `2.5 K`–`4.095 K` (14 Werte, u. a. `3.29 K`, `3.39 K`, `3.458 K`) | **neue Freq-Step-Stufen** — krumme Schritte, vermutlich AM-Airband-/Sonder-Schritte (Item 6 Kontext) |
| `Ch FontColor` (+ `Ch Background`, `Ch Color A/B`) | **Kanal-Anzeige-Farben** — Display-Anpassung |
| `TX Pow AGC` | TX-Leistungs-AGC-Label |
| `BOT 5Tone` / `EOT 5Tone` | 5-Tone Begin/End-Labels (Item-7-Kontext) |
| `My current GPS position is` | APRS-Nachrichten-Template |
| `Use When Error`, `Upload W/N`, `A SQ`, `TX/TXRx CDT`, `SQ 1-5`, `Zone ` | diverse neue UI-Felder |
| `Ver 1.05` | Versionsanzeige |

### 4.5 Record-Subsystem: unverändert

Alle 16 `Record*`-Strings identisch (`Local Record`, `Record Busy`,
`Record Switch`, `Record USB Mode` …). Die CPS-Options-Notiz
„GPS, BT, **500 Hour Record** and APRS options" steht in **beiden**
Paket-Dokumenten — Recording-Kapazität ist CPS-seitig gated
(Options-Häkchen), konsistent mit unserem RE-12-Befund
(`DAT_20014a27`/`DAT_2000f074` als Record_En-Kandidaten).

## 5. Struktur-Vergleich (für den Fall eines 1.05-Imports)

| Ebene | Befund |
|---|---|
| Vektortabelle | Reset-Handler **identisch** `0x0800c24d`; SP `0x20025ed8`→`0x20025fa0` (+0xc8); Handler-Adressen verschoben |
| Bootloader (`0x0`–`0xc000`) | ~70 % byte-identisch, u. a. lückenloser Run `0x33a`–`0x3876` (13,6 KiB); Diffs punktuell in Tabellen/Handlers |
| App-Code | ~95 % Byte-Diff je 64 KiB (Rebuild = Adress-Shift, kein Feature-Diff-Maß) |
| Dispatcher-Region `0x809xxxx` | Labels ca. **+0x354** |
| Registry | `0x0813ffc4` → `0x081405a0` (**+0x5dc**) |
| String-Blob `0x16/17xxxx` | ca. **+0xe28** an Referenzpunkten; Layout durch tr→ru-Umbau verändert |
| Tail | +0x300 = zusätzliche Tabellen-Einträge am Image-Ende |
| RAM-Map | nicht statisch verifiziert; SP-Delta +0xc8 spricht für unverändertes Layout (Settings-Cache `0x200148xx` vermutlich gleich) |

## 6. Zuordnung Vendor-Items → Code-Bereiche

| Item | Betroffener Pfad (aus 1.04-RE) |
|---|---|
| 1 Analog-APRS-RX | APRS-Decoder (`AHU:`/`SQTHV1A:`-Statusfelder, RE-2-Fund) |
| 2 XBand-Repeat-Audio | Audio-Routing; `+SPK`-/SubSpk-Pfade (cat4-sub0x1b `DAT_200148f8`?) |
| 3 Digi-Monitor | `DigiMoni CC/ID`-Filter-UI (Strings, leicht umbenannt) + Monitor-Match-Logik |
| 4 Online Alert Gruppenruf | Alarm-State-Task `FUN_08127638` (RE-7: Event 0x44/0x10004 → Screen 0x15) |
| 5 DTMF VFO B | VFO-Gate `DAT_2001490c`-Pfad (cat4-sub0x05) |
| 6 AM-Scan-Speed | Airband-Scanner (neue Freq-Steps 2.5K–4.095K passen hierzu) |
| 7 2-Tone nah beieinander | 2Tone-Decoder (`BOT/EOT 5Tone`-Labels dazu) |
| 8/13 BT03 + KISS-TNC | BT-Kommando-Tabelle `0x13fxxx` (wo `+SPK` neu ist) |
| 9 TZ +9:30/+10:30 | UTC-Stringliste `0x172bxx` — **binär belegt** |
| 10 Scan 50→100 | Scan-Listen-Array-Grenze (Konstante; nicht isoliert) |
| 11 NR-Recovery PF1+PF3 | **neue Boot-Combo** — RE-3-Liste erweitern (unverifiziert statisch) |
| 12 Flash-Error-Fix | Boot-Init-Pfad (String im Test-Cluster bekannt) |

## 7. Was das für uns bedeutet

- **Alle 1.04-RE-Erkenntnisse bleiben gültig** — wir arbeiten weiter
  auf 1.04; die `.CDI`-Semantik (nur ≥`0x0800c000` beschreibbar),
  das Element-Interface und die RAM-Settings-Map sind nach allem,
  was messbar ist, unverändert.
- **Registry/Enum-Kompatibilität bestätigt**: `action-enum-map.txt`,
  `cps-write-protocol.txt` und die Record-Struktur gelten strukturell
  auch für 1.05 (nur Flash-Adressen +Shift).
- **Für Fremd-Tools (qdmr & Co.)** relevant: 1.05 ändert Sprachmenge
  (tr→ru), fügt 2 TZ + Freq-Steps + `+SPK` hinzu — das erklärt evtl.
  CPS-1.05-seitige Dropdown-Änderungen (Language-Liste, TZ-Liste,
  Step-Liste) ohne Enum-Bruch.
- **Offen** (nur mit 1.05-Ghidra-Import lösbar): PF1+PF3-Boot-Check,
  Scan-Limit-Konstante, tatsächliche Code-Diffs der gefixten Items,
  RAM-Map-Verifikation.
