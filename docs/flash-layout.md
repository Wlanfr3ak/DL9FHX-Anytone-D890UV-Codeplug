# Flash-Layout D890UV (FW 1.04) — Objekt-Records

Feld-für-Feld-Dokumentation des CPS-Ersatz-Codecs (`tools/flashimg.py`).

**Verifikationsstatus-Legende:**
- **[HW]** auf unserem Gerät verifiziert (Backup-Analyse / geflasht + gelesen)
- **[GOLDEN]** durch den Golden-Test bewiesen: `encode(decode(Backup))` reproduziert
  die CPS-geschriebenen Gerätebytes byte-exakt (165.336 Bytes, 0 Mismatches)
- **[GOLDEN-CSV]** Phase-2b-Golden-Test (`tools/csv2model.py`): der Pfad
  CPS-CSV → Modell → `build_regions()` reproduziert die CPS-geschriebenen
  Gerätebytes byte-exakt (165.336 Bytes, 0 Mismatches, 5 Bitverlust-Noise)
- **[qd]** Quelle: ranzbak/qdmr Branch `d890uv-support` (teils HW-verifiziert dort)
- **[cs]** Quelle: codeplug-studio (V1.05-Firmware im Emulator)

## Memory-Map (Objekt-Regionen)

| Objekt | Adresse | Record | Kapazität | Quelle |
|---|---|---|---|---|
| Kanäle | `0x01000000` | 0x80 B, 128/Bank, Bankstride `0x80000` | 4000 (+VFO) | [qd][HW] |
| Zonen-Member | `0x02000000` | 0x200 B, u16le, `0xFFFF`=frei | 250 | [qd][HW] |
| Scanlisten | `0x02100000` | 0x200 B | 250 | [qd][HW] |
| Zonen-Namen | `0x03600000` | 0x40 B | 250 | [qd][HW] |
| Radio-IDs | `0x03680000` | 0x40 B | 250 | [qd][HW] |
| RX-Gruppen | `0x03780000` | 0x200 B | 250 | [qd][HW] |
| TG-Kontakte | `0x03a00000` | 0xc8 B, 1000/Bank, Bankstride `0x80000` | 10000 | [qd][HW] |
| Kontakt-ID-Tabelle | `0x03f00000` | 16 B/Eintrag, FF-Terminator | — | [qd][HW] |
| VFO A/B | Kanalindex 4000/4001 (`0x01f81000/+0x80`) | 0x80 B | 2 | [qd][GOLDEN] |
| FM-Rundfunk-Kanäle | `0x03400000` | 0x40 B | 128 | [GOLDEN][GOLDEN-CSV] |
| AM-Airband-Kanäle | `0x03880000` | 0x40 B | 256 (+VFO-Slot 256) | [GOLDEN][GOLDEN-CSV] |
| AM-Zonen | `0x03888000` | 0x80 B | 16 | [GOLDEN][GOLDEN-CSV] |
| Roaming-Kanäle | `0x02080000` | 0x40 B | 256 | [GOLDEN][GOLDEN-CSV] |
| Roaming-Zonen | `0x02085000` | 0x80 B | 128 | [GOLDEN][GOLDEN-CSV] |
| Satelliten-Keps | `0x04a80000` | 0x200 B | 25 | [GOLDEN][cs] |

RX-Bank-Bitmaps (**positiv**: bit=1 heisst belegt — Gegenteil der
Kontakt-Bitmap!): AM-Airband `0x03884200`, AM-Zonen `0x03884400`
(beide HW-verifiziert: `ffffff01` = 25 Kanäle / `01` = 1 Zone).
Ob FM eine Bitmap nutzt, ist **unbekannt** (Adresse liegt außerhalb der
Backup-Segmente) — wir schreiben FM-Records ohne Bitmap, exakt wie der
Golden-Stand. Hilfstabellen: A-Kanal je AM-Zone `0x03884600`
(u16 = Memberposition), Scan-Bits je AM-Zone `0x03884800` (u32) — die CPS
schreibt beide Tabellen mit **fix 0x10 Bytes** (ACh: 8 Zonen × u16,
Scan: 4 Zonen × u32), Rest FF-Padding. Mehr zu schreiben bricht den
Golden-Test.

Bitmaps (bit=belegt, LSB-first im Byte) **[GOLDEN]**:
Kanäle `0x03482a00` (inkl. Bits 4000/4001 = VFO A/B), Zonen `0x03482c00`,
Hidden-Zones `0x03482c20`, Radio-IDs `0x03482c40`, Scanlisten `0x03482c60`,
RX-Gruppen `0x03701510`, Kontakte `0x03980000` (letztere liegt außerhalb
der Backup-Segmente — beim Schreiben gesondert behandeln).

## Kanal-Record (0x80 B)

| Offset | Inhalt | Status |
|---|---|---|
| `0x00` | RX-Frequenz, 4 B BCD byteweise (Hi-Nibble zuerst), 10-Hz-Schritte. `47 64 25 00` = 476,425 MHz | [GOLDEN][HW] |
| `0x04` | TX-Offset (BCD wie 0x00): rmode 1 → tx=rx+off, rmode 2 → tx=rx−off (ISS-Kanal: 145,8−0,6 MHz). **CPS-Quirk:** bei Simplex steht eine RX-Kopie hier | [GOLDEN][HW] |
| `0x08` | Bits: mode (0–1), power (2–3), bandwidth (4–5), repeaterMode (6–7: 0 simplex, 1 +off, 2 −off) | [GOLDEN] |
| `0x09` | Bits: rxOnly/PTT-Prohibit **`0x20`** (HW-korrigiert — qdmr-Labels waren vertauscht), `0x04` = CTCSS/DCS-Encode aktiv (aus Tonfeldern abgeleitet), `0x08` = talkaround (unbelegt); Rest unmodelliert (Passthrough `b9_extra`) | [GOLDEN][GOLDEN-CSV] |
| `0x0a`/`0x0b` | TX/RX-CTCSS als Index in die 51-Ton-Tabelle (62,5–254,1 Hz); **„Off" = Index 0** (HW-korrigiert) | [qd][GOLDEN][GOLDEN-CSV] |
| `0x0c`/`0x0e` | TX/RX-DCS (u16le) | [qd][GOLDEN] |
| `0x10` | customCTCSS u16le = Ton ×10; CPS-Default `1318` (131,8 Hz) auch unbenutzt | [GOLDEN] |
| `0x14` | Kontakt-Index **u32le**; `0xFFFFFFFF` = keiner. **Brick-Guard B1:** digitaler Kanal ohne gültigen Index ist verboten | [GOLDEN][cs] |
| `0x18` | Radio-ID-Index u8 | [GOLDEN] |
| `0x19` | Bit 4 (`0x10`) = squelchMode | [qd][GOLDEN] |
| `0x1a` | admitCriterion | [qd][GOLDEN] |
| `0x1b` | Scanlisten-Index u8 (`0xFF` = keine) | [GOLDEN] |
| `0x1c` | RX-Gruppen-Index u8 (`0xFF` = keine) | [GOLDEN] |
| `0x1d`–`0x1f` | twoTone-/fiveTone-/dtmfID-Index | [qd] |
| `0x20` | Color Code u8 | [GOLDEN] |
| `0x21` | Bit 0 = Timeslot, Bit 6 (`0x40`) = loneWorker | [GOLDEN] |
| `0x22` | AES-Key-Index | [qd] |
| `0x34` | CPS-Default `0x08` (roaming/dataACK/autoScan-Bits) | [GOLDEN] |
| `0x36`–`0x3c` | APRS-/Encryption-/freqCorrection-Felder (D878 geerbt) | [qd] |
| `0x3d`/`0x3e`/`0x3f` | arc4KeyIndex / scramblerSet / customScrambler (Default `0x0d`) | [qd][GOLDEN] |
| `0x40`–`0x43` | fiveToneBOT/EOT, qdc1200Index, txColorCode (Default `0x01`) | [qd][GOLDEN] |
| `0x44`–`0x64` | Name UTF-16LE, 16 Zeichen, zero-padded | [GOLDEN][HW] |
| `0x66`/`0x6b` | CPS-Konstanten `0x01` / `0xFF` (Funktion unbekannt) | [GOLDEN] |

## Scanlisten-Record (0x200 B) [GOLDEN]

| Offset | Inhalt |
|---|---|
| `0x00`–`0x0d` | 7× u16le: `[scanmode (0=Off), prio1 = Kanalindex+1 (0=keiner), prio2 = Kanalindex+1, LookBackA×10, LookBackB×10, Dropout×10, Dwell×10]` **[GOLDEN-CSV]** — Achtung: im `.rdt` ist die Prio-Konvention idx+**2** (rdt_scanlist.py), auf dem Gerät idx+**1** |
| `0x0e`–`0x2e` | Name UTF-16LE, 16 Zeichen, zero-padded |
| `0x30` | Member u16le ×100. **Padding-Muster (HW):** Member bis zum ersten `0xFFFF`; Slots 50–79 sind Werksmüll `0x0000`; Rest `0xFFFF`. Encoder reproduziert das Muster exakt |
| `0xf8` | revertChannel — CPS-„Selected" landet als **`0xFF`** [GOLDEN-CSV] |
| `0xf9`–`0x200` | FF |

## RX-Gruppen-Record (0x200 B) [GOLDEN]

| Offset | Inhalt |
|---|---|
| `0x00`–`0x100` | Member-Kontaktindizes u32le ×64, Padding `0xFFFFFFFF` |
| `0x100`–`0x120` | Name UTF-16LE, 16 Zeichen, zero-padded |
| `0x120`–`0x200` | FF |

## Zonen [GOLDEN]

- Namenrecord (0x40 B): `0x00`–`0x20` = Name UTF-16LE (16 Zeichen, zero-padded),
  `0x20`–`0x40` = FF. **Achtung:** In FF-Tails können NOR-Flash-Restbits der CPS
  stehen (1→0); der Golden-Test toleriert genau diese als Noise.
- Memberrecord (0x200 B): u16le-Kanalindizes, Padding `0xFFFF`.

## TG-Kontakt-Record (0xc8 B) [GOLDEN][HW]

| Offset | Inhalt |
|---|---|
| `0x00` | type (0 private / 1 group / 2 all) |
| `0x01` | callAlert |
| `0x02`–`0x06` | TG-Nummer, 4 B BCD big-endian (`02622581` = 2622581) |
| `0x06` | Name UTF-16LE, 16 Zeichen, zero-padded |

Kontakt-ID-Tabelle `0x03f00000` [qd][HW]: je Eintrag 16 B —
`(bcd_id << 1) | isGroup` u32le @0, Kontaktindex u32le @4, FF @8–16;
sortiert nach ID; Terminator 16× FF.

## Radio-ID-Record (0x40 B) [GOLDEN][GOLDEN-CSV]

**Layout HW-korrigiert (2026-12-12):** Nummer 4 B BCD-BE @**0x00**, dann
Name UTF-16LE @**0x04** (16 Zeichen, zero-padded), Rest Nullen.
(Raw-Beweis: `02622581 44004c0039004600480058…` = 2622581 + „DL9FHX".)

## CPS-CSV → Byte-Mapping (Phase 2b, empirisch aus dem Golden-Backup)

Die Tabelle definiert, wie die CPS die Import-CSV-Spalten in Gerätebytes
übersetzt — implementiert in `tools/csv2model.py` **[GOLDEN-CSV]**:

| CSV-Spalte (Channel.CSV) | Gerätewert |
|---|---|
| Channel Type `A-Analog`/`D-Digital` | mode 0/1 |
| Transmit Power `Low`/`Mid`/`High`/`Turbo` | power 0/1/2/3 |
| Band Width `12.5K` | bandwidth 0 (25K im Golden-Set unbelegt) |
| Slot `1`/`2` | timeslot 0/1 |
| RX Color Code | colorcode; txColorCode konstant 1 |
| PTT Prohibit `On` | rxOnly (byte9 bit `0x20`) |
| CTCSS/DCS Decode/Encode `Off` | Index 0; Ton-Hz → Tabellenindex; aktiver Encode → byte9 bit `0x04` |
| Custom CTCSS `131.8` | CPS-Default-Konstante (auch unbenutzt) |
| Contact/Talk Group (Name) | positioneller Index in DMRTalkGroups.CSV — auch Analog-Kanäle zeigen auf die erste TG |
| Scan List (Name) | positioneller Index in ScanList.CSV; `None` → `0xFF` |
| Receive Group List (Name) | positioneller Index in DMRReceiveGroupCallList.CSV; `None` → `0xFF` |
| Radio ID (Name) | positioneller Index in RadioIDList.CSV |
| Squelch Mode `Carrier` | squelchMode 0 (byte19 konstant 0) |
| Busy Lock/TX Permit `Off` | admitCriterion 0 |
| No. `4001`/`4002` | VFO A/B → Geräte-Indizes 4000/4001 |

Weitere CPS-Konventionen (empirisch):

- **Trailing Leerzeichen** in Objektnamen werden beim Import gestrippt
  (auf dem Gerät steht 0x00-Padding) — Memberlisten referenzieren Namen
  dennoch mit Padding.
- **Bitverlust-Noise:** Flash-Bits fallen monoton 1→0. Der Golden-Test
  toleriert Positionen mit `backup & ~encoded == 0` als Noise (beobachtet:
  Restbits in FF-Padding + ein Einzelbit `D`→`@` in einem Zonennamen).
- Kontakt-Typen: `Group Call`/`Private Call`/`All Call` → type 1/0/2;
  Call Alert `None`/`Ring`/`Online Alert` → 0/1/2.

## Grenzen des Modells (bewusst nicht abgedeckt)

Encryption-Keys, NXDN, Messages:
werden vom CPS-Ersatz **niemals geschrieben** (Minimal-Diff-
Strategie in Phase 3). Werden sie später benötigt, kommt jede Region mit einem
eigenen Golden-Test hinzu. FM/AM-RX-Kanäle sind seit v0.35.0 modelliert
(Region-Onboarding 2), Roaming seit v0.36.0 (Region-Onboarding 3) —
eigene Abschnitte unten.

## Settings-Region `0x03500000`+`0x2600` (Region-Onboarding 1, v0.34.0)

Codec: `tools/settings.py` — Byte-exakter Roundtrip gegen HW-Backup
2026-12-11_034340 belegt (Golden-Test). Das komplette Segment liegt in
**einer** Erase-Unit (`0x3500000`); RMW erhält alle Co-Residenten.
Layout-Quellen: empirisch gegen Geräte-Backup + CPS-CSVs verifiziert,
kreuzverifiziert mit cps-studio-ref (`at-d890uv/settingsFields.ts`,
`aprs.md`, `constants.ts` — Offsets decken sich 1:1 mit den HW-Bytes).

| Offset | Länge | Inhalt |
|---|---|---|
| `+0x0000` | 0x200 | **OptionalSettings Main** — 63 typisierte Felder (s. `FIELD_LAYOUT`): Tastenbelegung kurz/lang `+0x10..14`/`+0x41..45`, Töne, Display/Farben, Timer, DMR-Hangtimes, Sprache `+0x05`, Passwort-Enable `+0x07`, Auto-Repeater-Bereiche (le32, 10-Hz-Einheiten: `13600000`/`17400000` = 136/174 MHz), `+0x110` Bitfeld (Kanaltyp/TS/CC-Anzeige) |
| `+0x0400` | 0x200 | ZoneA-Kanaltabelle — **gehört zum Codeplug-Write, nie von Settings-Writes berührt** |
| `+0x0600` | 0x200 | ZoneB-Kanaltabelle — dto. |
| `+0x0800` | 0x100 | DTMF-ID-Liste (unmodelliert, Passthrough) |
| `+0x0900` | 0x20 | Power-On-Line 1, UTF-16LE (`'WELCOME'`) |
| `+0x0920` | 0x20 | Power-On-Line 2, UTF-16LE (`'ANYTONE'`) |
| `+0x0940` | 8 | Power-On-Passwort: ASCII-Ziffern, NUL-terminiert (Prefix-Match!) |
| `+0x0960` | 0xA0 | Ext-Tail (unmodelliert) |
| `+0x1000` | 0x260 | **APRS Global-Config** (s. unten) |
| `+0x1280` | 0x42 | GPS-Info-Text (UTF-16LE; wird an Positionsmeldung angehängt, wenn Main `+0x53`≠0) |
| `+0x1300` | 0x100 | **32× APRS-Receive-Filter** à 8 B: `[enabled, 6×ASCII Callsign, ssid]` |
| `+0x2000` | 32×0x20 | **GPS-Roaming** (Zonenautomatik): `[on, zone, latDeg, latMin, latMin2, N/S(1=S), lonDeg, lonMin, lonMin2, E/W(0=E), 0, 0, radius le16, …]` — Minuten nur ganzzahlig (CPS rundet; 55.95→56) |
| `+0x2400` | 8×0x22 | APRS-Beacon-Namen, UTF-16LE |

**Never-Patch-Offsets im Main** (Geräte-Zustand, keine Settings — Guard als
Code in `settings.py`): `0x15, 0x16, 0x1D–0x21, 0x2C, 0x4E, 0x6F, 0x70,
0xDB, 0x13E–0x140, 0x14E–0x150`.

### APRS Global-Config (`+0x1000`, relativ zum Block)

| Offset | Feld | Kodierung |
|---|---|---|
| `0x0A` | Manual TX Interval | u8 Sekunden (HW: 40) |
| `0x0B` | Auto TX Interval | Wire-Code k: `(k+3)×15` s, 0=aus |
| `0x0C` | Support Roaming | u8 |
| `0x0D` | Fixed Location Beacon | 0=aus, 1=Beacon-Slot 1 |
| `0x0E–0x11` | Fix-Lat | deg, minInt, minMark, N/S (1=S) |
| `0x12–0x15` | Fix-Lon | deg, minInt, minMark, E/W (0=E) |
| `0x40+2i` | Report-Kanal Slot i (0–7) | u16 LE, 0-basiger Kanalindex; Sentinels `0x0FA0/0x0FA1/0x0FA2/0xFFFF` = VFO-A/VFO-B/Current/none (CPS-No. = Index+1: `4001`→VFO-A) |
| `0x50+4i` | Report-TG Slot i | BCD-as-hex u32 BE (Dezimalziffern als Nibbles: `00 00 50 57`→5057) |
| `0x70+i` | Call-Type Slot i | 0 private, 1 group |
| `0x79+i` | Timeslot Slot i | 0 current, 1 TS1, 2 TS2 |
| `0x200` | Sending-Text | UTF-16LE, 0x20 B (`'DL9FHX D890UV'`) |
| Rest | TX-Frequenzen 1–8 (BCD `14 45 75`=144.575 MHz), Töne, Digipeater-Pfad, Symbol, Beacon 2–8, Höhe | **unmodelliert — RMW-Passthrough** |

### Write-enable (Settings)

`minwrite.py write --settings overrides.json`: Feld-Overrides werden auf den
**frisch gelesenen** Settings-Stand angewendet, das Ergebnis läuft durch den
Diff-Subset-Guard (`assert_settings_write_permitted`: Differenz darf nur in
`ALLOWED_WRITE_OFFSETS` liegen — deckt Never-Patch, ZoneA/B und unmodellierte
Bytes ab) und erst dann in den normalen RMW-Write-Plan. Passwort-Paarregel:
Enable-Byte und Digits werden nur gemeinsam geschrieben (nie aktives Prompt
ohne tippbare Digits). Override-Keys: Main-Feldname, `line1`/`line2`,
`password`+`powerOnPasswordEnabled`, `aprs.*`/`aprs.slot<N>.*`,
`gpsroam<N>.*`, `filter<N>.*`, `beacon<N>`.

Beobachtete Abweichung Gerät ↔ CPS-CSV (erhalten, nicht „korrigiert"):
Fix-Position auf dem Gerät steht auf **N** statt S und minMark 0 statt 80 —
die CPS hat die APRS.CSV-Werte offenbar nicht vollständig übernommen.

## RX-Banken: FM-Rundfunk + AM-Airband (Region-Onboarding 2, v0.35.0)

Codec in `tools/flashimg.py` (`decode/encode_fm|amair|amzone`), CSV-Pfad in
`csv2model.py` (`FM.CSV`/`AMAir.CSV`/`AMZone.CSV`). Byte-exakter Golden-Test
gegen das CPS-Backup: **0 Mismatches** — Image-Level jetzt über
**169.546 Bytes** (vorher 165.336). Bestand auf dem Gerät: 32 FM-Sender,
25 Airband-Kanäle (NZ: Ohakea GND/TWR/APP/CTR, Wellington, Auckland,
Palmerston North …), 1 AM-Zone.

### FM-Rundfunk-Kanal (`0x03400000`, 0x40 B, max. 128)

| Offset | Inhalt |
|---|---|
| `0x00`–`0x03` | RX-Frequenz BCD in **100-Hz-Schritten** (`freq_encode(hz//10)`). `00 93 60 00` = 93,6 MHz |
| `0x04`–`0x23` | Name UTF-16LE, 16 Zeichen, zero-padded |
| `0x24`–`0x3f` | Nullen |

### AM-Airband-Kanal (`0x03880000`, 0x40 B, max. 256 programmierbar)

Identisches Layout, aber Frequenz in **10-Hz-Schritten** wie die normalen
Kanäle (`freq_encode(hz)`): `12 02 00 00` = 120,2 MHz. **Slot 256 ist der
Airband-VFO** (in `AMAir.CSV` Zeile `No. 257`) — gehört nicht in die
programmierbare Bank, wird beim Parsen herausgefiltert. CPS-Artefakt im
Backup: Slot 255 ist ein **Null-Record** — Decode-Filter müssen all-`FF`
**und** all-`00` Records aussortieren.

### AM-Zone (`0x03888000`, 0x80 B, max. 16)

| Offset | Inhalt |
|---|---|
| `0x00`–`0x21` | Name UTF-16LE, **17 Zeichen** |
| `0x22`–`0x61` | Memberliste: 32 × u16 LE, 0-basige AM-Kanalindizes, `0xFFFF` = frei/Terminator |
| `0x62`–`0x7f` | Nullen |

A-Kanal-Position und Scan-Bits liegen **nicht im Record**, sondern in den
Hilfstabellen `0x03884600`/`0x03884800` (s. Memory-Map).

### CSV-Quirks (csv2model)

- `AMAir.CSV`-Namen enthalten **embedded NUL + Leer-Padding**
  (`'WU MBZ RIVER\x00   '`) — am NUL abschneiden, dann rstrippen.
- `AMZone.CSV`-Membertokens referenzieren Kanalnamen **mit** Padding —
  Auflösung gegen die Roh-CSV-Namen, nicht gegen die gestripten Modellnamen.
- FM-Frequenzen in der CSV in MHz mit Punkt (`93.6`) → ×1e6 Hz, Rundung auf
  100 Hz; Airband in MHz mit 10-Hz-Auflösung.

## Roaming (Region-Onboarding 3, v0.36.0)

Komplett in **einer** Erase-Unit (`0x2080000`) — RMW-freundlich.
Bestand auf dem Gerät: 30 Roaming-Kanäle + 30 Roaming-Zonen (je 1 Member,
NZ-DMR-Repeater für Auto-Roaming). Golden-Tests: **0 Mismatches** —
Image-Level jetzt über **175.338 Bytes** (1120 Regionen).

### Roaming-Kanal (`0x2080000`, 0x40 B, max. 256)

| Offset | Inhalt |
|---|---|
| `0x00`–`0x03` | RX-Frequenz BCD, 10-Hz-Schritte (wie Kanäle) |
| `0x04`–`0x07` | **TX-Frequenz BCD — volle Frequenz, kein Offset!** (auch >440 MHz normal kodiert: `44 44 00 00` = 444,4 MHz) |
| `0x08` | Color Code u8 |
| `0x09` | Timeslot − 1 (CSV `1` → wire `0`) |
| `0x0a`–`0x29` | Name UTF-16LE, 16 Zeichen, zero-padded |

### Roaming-Zone (`0x2085000`, 0x80 B, max. 128)

| Offset | Inhalt |
|---|---|
| `0x00`–`0x3f` | Memberliste: 64 × **u8** 0-basige Roaming-Kanalindizes, `0xFF` = frei/Terminator |
| `0x40`–`0x7f` | Name UTF-16LE, 16 Zeichen, zero-padded (Rest Nullen) |

### Bitmaps (beide **positiv**: bit=1 = belegt)

- Roaming-Kanäle `0x2084000` (0x20 B = 256 Bits) — HW: `ff ff ff 3f` = 30 Kanäle
- Roaming-Zonen `0x2084080` (0x10 B = 128 Bits) — HW: `ff ff ff 3f` = 30 Zonen

CSV-Pfad: `RoamingChannel.CSV` (RX/TX in MHz, CC, Slot, Name),
`RoamingZone.CSV` (Member per Name, `|`-separiert).

## Satelliten-Keps (Region-Onboarding 4, v0.37.0)

Standalone-Tabelle für die AOS/LOS-Satellitenverfolgung des Geräts —
**kein** Teil des CPS-CSV-Imports (die CPS schreibt sie aus einem eigenen
TLE-Dialog), keine Occupancy-Bitmap, keine Referenz aus Kanälen. Layout-
Quelle: cps-studio-ref `satellite-keps.md` (aus anytone-cps/qdmr-GPL-
Quellen), **hardware-verifiziert** gegen Backup 2026-12-11 (12 Sats:
AO-27, ISS, SO-50, LILACSAT, IO-86, AO-91, PO-101, Tevel-2/3/4/7/8).

Erase-Sicherheit: Basis `0x4a80000` ist exakt erase-unit-aligned (Unit
298); die Boot-/BK-Images (Units 254/256/258, je nur 0xa000 lang) reichen
nicht hinein, und `D890_MAP` deklariert keine Nachbarn in Units 259–317 —
RMW erhält den Rest der Unit trotzdem.

### Satelliten-Record (`0x04a80000`, 0x200 B, max. 25)

Orbital-Elemente als **rohe ASCII-TLE-Substrings** (space-padded, kein
Binärpacking):

| Offset | Länge | Feld | Encoding |
|---|---|---|---|
| `0x00` | 8 | Name | ASCII, auf dem Gerät **NUL-terminiert mit Stale-Bytes dahinter** (CPS-Artefakt — Template-Overlay erhält sie; frische Writes NUL-padden) |
| `0x08` | 14 | Epoch | linksjustiert (`24205.55911311`); nominal 16 B, aber die letzten 2 werden vom nächsten Feld überschrieben (CPS-Overlap-Quirk) |
| `0x16` | 11 | Mean-Motion-Derivative | rechtsjustiert |
| `0x21` | 8 | Inklination | rechtsjustiert |
| `0x29` | 9 | RAAN | rechtsjustiert |
| `0x32` | 8 | Exzentrizität | rechtsjustiert |
| `0x3a` | 9 | Argument der Perigäe | rechtsjustiert |
| `0x43` | 9 | Mittlere Anomalie | rechtsjustiert |
| `0x4c` | 12 | Mittlere Bewegung | rechtsjustiert |
| `0x58` | 5 | Umlaufnummer | rechtsjustiert |
| `0x60` | 4 | RX-Frequenz | u32 **LE Binär in 10-Hz-Einheiten** — kein BCD! (43679500 = 436,795 MHz; stimmt mit AO-27-Publikdaten überein) |
| `0x64` | 4 | TX-Frequenz | ebenso |
| `0x68`/`0x69` | 1+1 | CTCSS/DCS-Typ enc/dec | 0=kein, 1=CTCSS, 2=DCS |
| `0x6a`/`0x6b` | 1+1 | CTCSS-Ton-Index enc/dec | wie Kanal-Tabelle |
| `0x6c`/`0x6e` | 2+2 | DCS-Code enc/dec | u16 LE |
| `0x70`–`0x77` | 8 | **Konstanter Marker** `91 f8 05 08 00 00 00 00` — auf allen Records identisch (CPS-Artefakt, Funktion unbekannt), wird repliziert |
| `0x78`–`0x1ff` | — | **FF — nie programmiert** (CPS schreibt sie nicht; Encoder lässt sie FF, kein Zero-Fill!) |

**Keine Trailing-Slot-Clearing-Garantie:** Die CPS schreibt Slots 0..n−1
und räumt alte Slots ≥ n **nicht** ab (GPL-Quelle; nicht hardware-
verifiziert, ob die Firmware eine Count-Grenze kennt). Beim Schreiben
weniger Satelliten als zuvor müssen wir alte Slots selbst mit FF
überschreiben.

## Signalgebung/sonstige Regionen — Audit (Region-Onboarding 5, v0.37.1)

**Ergebnis: kein Codec nötig** — dreifach abgesichert:

1. **Funktional ungenutzt:** Kein einziger der 800 Kanal-Records (inkl.
   VFOs) referenziert 5T-/2T-/DTMF-/MDC1200-/AES-/ARC4-Indizes (Bytes
   `0x1d`/`0x1e`/`0x1f`/`0x42`/`0x22`/`0x3d` alle 0/FF).
2. **Inhalt inert:** Die Crypto-Region `0x3580000`–`0x3585600` (22 KB) ist
   komplett mit **Nullen** programmiert (leere Key-Slots, kein Material).
   Ebenso zero-filled: `0x3481900`+.
3. **Co-Residency sicher:** Alarm-Bitmap `0x3482e00` + Alarm-Records
   `0x3483000` liegen in Erase-Unit `0x3480000`, die wir mit RMW schreiben
   — beim No-op-Write byte-exakt verifiziert erhalten. Die DTMF-Liste
   `0x3500800` liegt in der Settings-Unit (Template-Overlay erhält sie).
   NXDN `0x4b00000` und die Vital-Regionen `0x4f00000`+ liegen in Units,
   die wir nie berühren.

Prefab-SMS / Analog-Addressbuch: keine unattribuierten non-FF-Daten auf
dem Gerät — nichts zu erhalten. HotKey-**Belegung** ist Teil der
modellierten OptionalSettings (`+0x10..14`/`+0x41..45`).

Falls der Codeplug später 5T/DTMF etc. nutzt: jede Region kommt dann mit
eigenem Golden-Test hinzu (Onboarding-Prozedur wie gehabt).
