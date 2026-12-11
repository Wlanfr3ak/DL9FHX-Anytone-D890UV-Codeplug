# Firmware-Diff 1.03 / 1.04 / 1.05 (D890UV)

Stand: 2026-12-14. Vollständiger Eigenvergleich der offiziellen
Pakete `AT-D890UV-V1.03` (Build 2025-12-25), `D890UV_V1.04`
(Build 2026-03-05/07) und `D890UV V1.05 DMR official release
260521` (Build 2026-05-20/21), alle in `~/Downloads`.
Methodik: Byte-/String-Diff der `.CDD`-Images (kein Ghidra-Import
von 1.03/1.05 nötig — alle Befunde auf Binärebene beweisbar).

> **Projekt-Constraint:** unser Gerät bleibt auf **1.04**
> (Verkäufer-Absprache). Dieses Dokument dient der Kenntnis —
> nicht als Update-Empfehlung.

## 1. Paket-Inhalt im Drei-Versionen-Vergleich

| Komponente | 1.03 | 1.04 | 1.05 |
|---|---|---|---|
| MCU-Firmware `.CDD` | 1.670.568 B (`0x197da8`) | 1.674.504 B (`0x198d08`, +0xf60) | 1.675.272 B (`0x199008`, +0x300) |
| `.CDI` | `D890UV_MAIN.bin`, Ladeadresse `0x0800c000` | identisch | identisch |
| `.spi` | `"D890UV  V100 … V100"` | identisch | identisch (**„V100" = HW-Rev**, unverändert) |
| SCT3288-Hex `V3_01_01A6_20250610` | md5 `1a92bf30…` | **identisch** | **identisch** |
| Icon `.CDD` | V101, md5 `033d8e49…` | V101, **identisch** | **V102** (+14.336 B) |
| NR-Board `.ufw` | **V110** (20250811) | V112 (20260306) | V112, **identisch zu 1.04** |
| NR-Update-Tool | JLUartUpdate | JLUartUpdate | `Eng D890UV JL Bootloader.zip` (neu paketiert) |
| BT-Firmware-Paket | **`ET25_QXDZ_V1024.ufw` + OTA-APK** | nur PDF-Anleitung | nur PDF-Anleitung |
| CPS Setup | 1.03, 3.814.194 B | 1.04, 3.821.905 B | 1.05, 3.817.912 B (alle InstallAware `MZP`) |
| Extras | **User Manual + Programming Guide (PDF) + STM-VCP-Treiber WIN7/8** | – | – |

**Versionsblöcke (Vendor):** 1.03: FW V1.03·CPS V1.03·NR V110·Icon V1.01·SCT A6·BT 10024 · 1.04: NR→**V112**, Icon unverändert · 1.05: Icon→**V1.02**, Rest unverändert.

## 2. Vendor-Changelogs (offizielles Change-Log-PDF, kumulativ)

### 1.05 (2026-05-20) — 14 Punkte

1. Analog-APRS-RX verbessert. 2. **XBand-Repeat-Audio** analog nur
einseitig — gefixt. 3. Digital-Monitor verbessert. 4. **Online Alert**
in Gruppenrufen gefixt. 5. **DTMF aus Analog-Adressbuch auf VFO B**
gefixt. 6. AM-Airband-Scan schneller. 7. **2-Tone-Dekoder** bei engen
Frequenzabständen (18,5 Hz) gefixt. 8. **BT03-Funkmikrofon** gefixt.
9. **Zeitzonen +9:30/+10:30** ergänzt *(binär belegt)*. 10. Scan-
Gruppen-Limit **50→100**. 11. **NR-Recovery PF1+PF3**+Power erzwingt
NR-Update (bei „APRS/NR version null"). 12. **„Flash Error !!
Check & Change"** nach Update gefixt. 13. **BT-KISS-TNC** für
APRSDroid verbessert. 14. MMDVM-Duplex-Hold-Time-Race: **nicht per
FW lösbar** — Workaround `TXHang > 10` (Vendor-Doku selbst).

### 1.04 (2026-03-07) — 12 Punkte

15. **Freq-Step-Taste** (Key-Function). 16. **APRS/NR-Versionsinfo**
in Device Settings. 17. APRS-Prompt-Sound-Fix. 18. **SubSpk in TX**
(Sub-Kanal stummschalten während TX). 19. VHF-RX bei AM-an-Fix.
20. APRSDroid-Beacon: falsche Extra-Zahl gefixt. 21. Auto-Backlight
im Scan-Modus. 22. „Last Call" zeigt Callsign. 23. UTC+0-Datumsfix
(Profi-Modus). 24. NXDN-SMS-Reply-Delay. 25. **eigener Freq-Step
für AM-Kanal**. 26. Repeater-Whitelist-Option (OFF = alle TGs/
Kontakte passieren den XBand-Repeater).

### 1.03 (2025-12-25) — 8 Punkte

27. Weather-Alarm ins Hauptmenü („NOAA"). 28. ARC4-Code-Fix.
29. CTCSS/DCS-Deviation bei MDC1200 zu groß — gefixt.
30. TX-Preamble CPS↔Gerät-Abgleich. 31. Freq-Sync erkennt
CTCSS/DCS + Override-Nachfrage. 32. MDC1200-Adressbuch CPS↔Radio.
33. CPS-Scanlist-Read-Bug (große Listen). 34. NOAA-off-Display-Fix.

**Nach jedem FW-Update Pflicht: MCU-Reset** (PTT+PF1+Power →
„MCU Reset, Please Wait") — sonst „Flash Error" (Item 12).

## 3. Sprach-Landschaft: Türkisch (1.03+1.04) → Russisch (1.05)

| | 1.03 | 1.04 | 1.05 |
|---|---|---|---|
| Türkisch-Strings | ~410 | ~415 | **0** (komplett entfernt) |
| Russisch-Strings | 0 | 0 | **~700+** (`Русский`@`0x176172`) |
| English | ja | ja | ja (+Case-Normalisierung `Rx`→`RX` u. a.) |

Der Sprach-Index `DAT_200148e5` (Stride-8-Deskriptoren, RE-2)
adressiert in 1.05 also eine andere Sprachmenge — Mechanik gleich,
Menge anders.

## 4. Binär-Befunde

### 4.1 Action-Registry: **in allen drei Versionen id-identisch**

| | Offset | Records | Inhalt |
|---|---|---|---|
| 1.03 | `0x0813efa8` | 55 | Leader/Singles/Quads für **ids 0x01–0x36** + Terminator `0x0002109e` |
| 1.04 | `0x0813ffc4` (+0x101c) | 55 | **identische ID-Map** |
| 1.05 | `0x081405a0` (+0x5dc) | 55 | **identische ID-Map** |

Leader-Marker `4,9,0xe,…,0x36` und Quads `{5-8},{a-d},{0f-12},…,
{32-35}` überall gleich; nur Handler-Adressen verschoben (Rebuild).
**Konsequenz:** Die interne Enum {0x01…0x36} existierte schon in
1.03 vollständig — „Freq Step" (Vendor-Item 15) war in 1.03 bereits
als interner Code + String (`Freq Step` @ `0x1747b8` ✓) vorhanden;
1.04 hat ihn nur im **CPS-Dropdown freigeschaltet** (`AM Step`/
`Frekans Step` sind 1.04-neue Strings). `action-enum-map.txt`
(Record=`0x10`) gilt damit für alle drei Stände.

### 4.2 Zeitzonen

`UTC+`-Liste: **1.03 = 18 = 1.04**, 1.05 = **20** (`UTC+09:30`/
`UTC+10:30` neu; `UTC-` stets 13). Binär-Beleg für Vendor-Item 9.

### 4.3 BT/AT-Kommandos

`+SPK:0`/`+SPK:1` (Speaker-Routing) existieren **nur in 1.05**
(`0x13f411`, BT-Kommando-Tabelle neben `+PTT=P/R`, `+AGHF:`,
`+ADATA:`). 1.03/1.04: kein Treffer.

### 4.4 String-Diff 1.03 → 1.04 (Feature-Ebene)

**NEU in 1.04** (nicht-Türkisch, case-insensitiv gefiltert):

| String(s) | Vendor-Item |
|---|---|
| `SubSpk In Tx`, `BT +dahili hop.` (tr) | #18 SubSpk-in-TX |
| `APRS/Nr Ver.:` / `Aprs/Nr Ver:` (ersetzt `APRS Kart Ver.:`/`Aprs Board Ver:`) | #16 Versionsinfo — **Umbenennung**, nicht ganz neu |
| `Ack Delay` | #24 NXDN-SMS-Reply-Delay |
| `AM Step`, `In AM`, `Frekans Step` | #25 AM-eigener Freq-Step |
| `Rep ID Limit`/`Rep Id Limit`, `le ID Limit` | #26 Repeater-Whitelist |
| `Beacon 1`–`Beacon 8` | APRS-Beacon-Slots (UI) |
| `NOAA Alert` (ersetzt `WX ALarm`), `161.650MHz`–`163.275MHz` (10 Freqs, ersetzen `Channel 1`–`10`) | NOAA-Kanalanzeige: Namen → Frequenzen |
| `Diji Moni CC` (ersetzt Tippfehler `Diji Moni CD`) | Label-Fix |
| `CSQ STE` (ersetzt `Sinyal yok STE`) | Squelch-Tail-Label |
| `Ver 1.04` | Versionsanzeige |

**ENTFERNT in 1.04**: `Last Pro Date:`/`Son Prog. Tarihi:`
(„zuletzt programmiert"-Anzeige weg), `TOT Tahmin`, `Preciditing`
(Typo), `FREK`, `2025-08-15` (Build-String).

### 4.5 String-Diff 1.04 → 1.05

- **Gross**: tr raus / ru rein (s. §3).
- **Neu**: `+SPK:0/1`, `Hytera SMS`/`Motorola SMS`, 14 Freq-Steps
  `2.5 K`–`4.095 K`, `Ch FontColor` (+`Ch Background`/`Ch Color A/B`),
  `TX Pow AGC`, `BOT 5Tone`/`EOT 5Tone`, `My current GPS position is`,
  `Use When Error`, `Upload W/N`, `SQ 1-5`, `A SQ`, `TX/TXRx CDT`,
  `Zone `, `Ver 1.05`, `UTC+09:30`/`UTC+10:30`.
- **Record-Subsystem**: alle 16 `Record*`-Strings identisch in
  allen drei Versionen — Recording seit 1.03 unverändert.
  „500 Hour Record" = CPS-Options-Häkchen (beide Paket-Dokus).

### 4.6 Bootloader (`0x0`–`0xbfff`) & Struktur

| Vergleich | Identisch | Bemerkung |
|---|---|---|
| 1.03↔1.04 | ~**37 %** (`0x44fd`/0xc000) | größerer Umbau |
| 1.04↔1.05 | ~**70 %** (u. a. Run `0x33a`–`0x3876`) | Feintuning |

- **Reset-Handler `0x0800c24d` in allen drei identisch.**
- SP: `0x20025ea8` (1.03) → `0x20025ed8` (1.04) → `0x20025fa0` (1.05)
  — RAM-Layout minimal verschoben.
- `Ver`-String-Offsets: `0x14c9e0`→`0x14da10`→`0x14e0b4`.

## 5. Zuordnung Vendor-Items → Code-Bereiche

| Items | Betroffener Pfad (aus 1.04-RE) |
|---|---|
| 1.05#1 Analog-APRS-RX | APRS-Decoder (`AHU:`/`SQTHV1A:`-Statusfelder) |
| 1.05#2 XBand-Audio | Audio-Routing; `+SPK`-/SubSpk-Pfade |
| 1.05#3 Digi-Monitor | `DigiMoni CC/ID`-Filter + Monitor-Match-Logik |
| 1.05#4 Online Alert | Alarm-Task `FUN_08127638` (RE-7) |
| 1.05#5 DTMF VFO B | VFO-Gate `DAT_2001490c` (cat4-sub05) |
| 1.05#6 AM-Scan | Airband-Scanner + neue Step-Werte |
| 1.05#7 2-Tone | 2Tone-Decoder (`BOT/EOT 5Tone`-Labels) |
| 1.05#8/13 BT | BT-Kommando-Tabelle `0x13fxxx` (`+SPK` neu) |
| 1.05#9 TZ | UTC-Liste `0x172bxx` — **belegt** |
| 1.05#10 Scan 100 | Scan-Listen-Grenze (Konstante, nicht isoliert) |
| 1.05#11 NR-Recovery | neue Boot-Combo PF1+PF3 (statisch unverifiziert) |
| 1.05#12 Flash-Error | Boot-Init (`Check&Change`-Cluster, RE-1) |
| 1.04#15 Freq-Step-Taste | Action existierte in 1.03 → **CPS-Exposition** neu |
| 1.04#16 APRS/Nr-Ver | `APRS/Nr Ver:`-Label + Device-Info-Pfad |
| 1.04#18 SubSpk | `SubSpk In Tx` (cat? — `DAT_2001xxxx`) |
| 1.04#25 AM-Step | `AM Step`-Label |
| 1.04#26 Repeater-WL | `Rep ID Limit`-Labels |
| 1.03#27 NOAA-Hauptmenü | Menu-Tabellen (NOAA-Cluster) |
| 1.03#33 Scanlist-Bug | CPS-seitig (erklärt unseren CPS-Import-Crash) |

## 6. Was das für uns bedeutet

- **Alle 1.04-RE-Erkenntnisse bleiben gültig** — Gerät pinnt auf 1.04;
  Element-Interface, `.CDI`-Semantik (nur ≥`0x0800c000`), Action-Enum,
  RAM-Settings-Map unverändert in allen drei Ständen.
- **Enum-Stabilität seit 1.03**: `action-enum-map.txt` gilt 1.03–1.05.
- **Interessant für qdmr & Co.**: 1.05 rotiert Sprachmenge (tr→ru) —
  CPS-1.05-seitige Language-/TZ-/Step-Listen ändern sich ohne
  Enum-Bruch.
- **Paket-Only-Funde**: 1.03 ist das einzige Paket mit **BT-Firmware-
  Datei** (`ET25_QXDZ_V1024.ufw` + OTA-APK), User-Manual,
  Programming-Guide-PDF und WIN7/8-VCP-Treibern; NR-Board-Versionen
  wandern V110→V112 (UFW-Format, separater Upgrade-Pfad).
- **Offen** (nur mit Ghidra-Import der Fremdstände): PF1+PF3-Boot-
  Check, Scan-Limit-Konstante, echte Code-Diffs der Bugfix-Items,
  RAM-Map-Verifikation außerhalb 1.04.
