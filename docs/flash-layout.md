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

Encryption-Keys, NXDN, Roaming, APRS-Systeme, FM/AM-RX-Kanäle, Messages,
Optional-Settings: werden vom CPS-Ersatz **niemals geschrieben** (Minimal-Diff-
Strategie in Phase 3). Werden sie später benötigt, kommt jede Region mit einem
eigenen Golden-Test hinzu.
