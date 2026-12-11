# Flash-Layout D890UV (FW 1.04) — Objekt-Records

Feld-für-Feld-Dokumentation des CPS-Ersatz-Codecs (`tools/flashimg.py`).

**Verifikationsstatus-Legende:**
- **[HW]** auf unserem Gerät verifiziert (Backup-Analyse / geflasht + gelesen)
- **[GOLDEN]** durch den Golden-Test bewiesen: `encode(decode(Backup))` reproduziert
  die CPS-geschriebenen Gerätebytes byte-exakt (165.336 Bytes, 0 Mismatches)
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
| `0x09` | Bits: rxOnly `0x08`, talkaround `0x20`; Rest unmodelliert (Passthrough `b9_extra`) | [GOLDEN] |
| `0x0a`/`0x0b` | TX/RX-CTCSS als Index in die 51-Ton-Tabelle (62,5–254,1 Hz; Index 52 = aus) | [qd][GOLDEN] |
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
| `0x00`–`0x0d` | Prioritätskanal-Settings + Dwell-Zeiten (7× u16le, Passthrough) |
| `0x0e`–`0x2e` | Name UTF-16LE, 16 Zeichen, zero-padded |
| `0x30` | Member u16le ×100. **Padding-Muster (HW):** Member bis zum ersten `0xFFFF`; Slots 50–79 sind Werksmüll `0x0000`; Rest `0xFFFF`. Encoder reproduziert das Muster exakt |
| `0xf8` | revertChannel |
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

## Radio-ID-Record (0x40 B) [GOLDEN]

Name UTF-16LE @0x00 (16 Zeichen), Nummer 4 B BCD-BE @0x20.

## Grenzen des Modells (bewusst nicht abgedeckt)

Encryption-Keys, NXDN, Roaming, APRS-Systeme, FM/AM-RX-Kanäle, Messages,
Optional-Settings: werden vom CPS-Ersatz **niemals geschrieben** (Minimal-Diff-
Strategie in Phase 3). Werden sie später benötigt, kommt jede Region mit einem
eigenen Golden-Test hinzu.
