# Serielles Protokoll + Memory-Map: AnyTone AT-D890UV

Stand: 2026-12-11. Basis fuer `tools/anytone_proto.py` — komplettes
Lesen/Schreiben des Geraets in reinem Python (pyserial), plattform-
unabhaengig (Linux `/dev/ttyACM*`, Windows `COMx`, macOS).

## Quellen (Vertrauensgrad)

| Quelle | Was | Grad |
|---|---|---|
| qdmr-Fork `ranzbak/qdmr`, Branch `d890uv-support` | `lib/anytone_interface.cc` (Wire-Protokoll), `lib/d890uv_codeplug.hh/cc` (Memory-Map), `D890UV-PORT-PLAN.md` (usbmon-Captures der Hersteller-CPS, Write-Safety auf Hardware belegt) | **auf echter Hardware verifiziert** |
| Ghidra-Analyse der CPS (`docs/ghidra-re.md`) | `ModComm.bas`-Gates, mit denen der Fork die Adressen im CPS-Binary kreuzverifiziert hat | verifiziert |
| Eigene Verifikation | `tools/test_anytone_proto.py` (Mock-Serial, 18 Checks) + Hardware-Backup/Restore | offline PASS, HW s. unten |

## Transport

- USB CDC ACM („Virtual COM Port"), **VID:PID `0483:5740`** — ST-Generic-
  VID (nicht AnyTones eigener `2e3c`!), identisch zur OpenRTX-Firmware;
  Unterscheidung nur per Probe (AnyTone-Handshake).
- **115200 baud, 8N1**, keine Flusskontrolle. Port enumeriert nur bei
  eingeschaltetem Geraet.
- Linux: Nutzer in Gruppe `dialout` (oder udev-Regel), Port `/dev/ttyACM0`.

## Frame-Protokoll

Alle Multi-Byte-Adressen **big-endian** (qdmr `.cc` ist autoritativ —
der Kommentar im `.hh` („little-endian") ist falsch/veraltet).

```
1) Programm-Modus:
   Host -> "PROGRAM" (7 B)
   Geraet -> "QX\x06" (3 B)          — sonst: kein AnyTone-Geraet

2) Identify (im Programm-Modus):
   Host -> "\x02" (1 B)
   Geraet -> 'I' + model[7] + bands(u8) + version[6] + '\x06'  (16 B)
             bei uns: model="D890UV", version z. B. "1.04"

3) Read (je 16 Bytes Payload):
   Host -> 'R' + addr(u32 BE) + 0x10                        (6 B)
   Geraet -> 'W' + addr(u32 BE) + 0x10 + data[16] + sum + 0x06 (24 B)
   sum = Summe(addr|size|data, 21 B) mod 256; ACK-Byte = 0x06

4) Write (je 16 Bytes Payload):
   Host -> 'W' + addr(u32 BE) + 0x10 + data[16] + sum + 0x06 (24 B)
   Geraet -> 0x06 (1 B ACK)

5) Ende:
   Host -> "END" (3 B)
   Geraet -> 1 B, dann rebootet das Geraet
```

Randbedingungen: Adressen und Laengen muessen **16-aligned** sein;
Timeout je Frame 1 s (qdmr) — das Tool toleriert 5 s gesamt.
Durchsatz: 29 Bytes Wire-Overhead+Richtungswechsel je 16 B Payload —
Vollbackup (~700–900 KB) dauert grob 2–3 Minuten.

## Firmware-Kompatibilitaet (wichtig!)

Zwei Versions-Namespaces, oft verwechselt:

- **Firmware-/Hardware-Revision** (meldet das Geraet im Identify):
  `V100`/`V101`/`V102`. Die CPS-Gate (`Mod_DV13_Load_File.bas:845`)
  akzeptiert exakt diese drei. Die Memory-Map unten ist **nur gegen
  V100 vermessen** (qdmr-Fork, usbmon-Captures der CPS auf FW 1.04 +
  Firmware-1.05-Pattern).
- **Codeplug-Dateiformat-Versionen** (V1220, V1230–V1306, V1320) —
  betreffen .rdt/.dat-Dateien, nicht das Geraet (s. `ghidra-re.md`).

Konsequenz fuer dieses Tool:

| Operation | FW-abhaengig? | Risiko bei neuer/unbekannter FW |
|---|---|---|
| `info` / `read` / `backup` | nein | keines — read-only; schlimmstenfalls liest der Dump bei umgebauter Map falsche/leere Regionen, **das Geraet bleibt unberuehrt** |
| `write` / `restore` | **ja** | Writes an veraltete Adressen koennen die Config zerstoeren. Daher **harte Whitelist** `KNOWN_WRITE_FW = {"V100"}` in `anytone_proto.py`; `--force` ist der dokumentierte Notausgang. Bei neuen Revisionen: Map erst gegen CPS-Captures verifizieren, dann Whitelist erweitern. |

Die Sektor-Tail-Regel unten ist eine **Hardware-Eigenschaft** (Flash-
Verwaltung) und gilt unabhaengig von der Firmware.

## WRITE-SAFETY (nicht verhandelbar, auf Hardware belegt)

1. **Sektor-Management-Bloecke**: an `+0x3fbf0` und `+0x3fff0` **jeder
   `0x40000`-Erase-Unit** liegen zwei 16-Bloecke Flash-Verwaltung des
   Geraets. Ein Write dahin liess ein reales Geraet mit *„Program error
   please initialise the radio!"* **werkzuruecksetzen** (Operator-Config
   zerstoert). Die CPS schreibt sie nie (9976 Write-Frames, 0 Treffer).
   `anytone_proto.py` verweigert solche Writes hart (`ProtoError`).
2. **Sparse Writes sind sicher**: die Firmware macht Read-Modify-Write
   intern — die CPS selbst fuellt Erase-Units im schlimmsten Fall nur zu
   0,02 %. Es ist also NICHT noetig, ganze Units zu restaurieren.
3. **Kanaele ohne Zonen = Brick**: ein Codeplug mit Kanaelen, aber null
   Zonen, ist ein invalider Zustand — gleiche Brick-Meldung. Bei raw
   Restore unmoeglich (Zustand stammt vom Geraet), bei kuenftiger
   Codeplug-Generierung zwingend pruefen.

## Memory-Map (Geraet, nicht .rdt!)

`.rdt` ist das CPS-Dateiformat (kompakt, ASCII-Namen, variable Records);
das Geraet speichert UTF-16-Namen, feste Strides, Bitmap-Verwaltung.

### Bitmaps

| Addr | Eintraege | Polaritaet |
|---|---|---|
| `0x03482a00` | 4000 Kanaele | Bit gesetzt = belegt |
| `0x03482c00` | 250 Zonen | gesetzt = belegt |
| `0x03482c20` | hidden-zone-Bitmap | — |
| `0x03482c40` | 250 Radio-IDs | gesetzt = belegt |
| `0x03482c60` | 250 Scanlisten (**nur 0–99 valide**) | gesetzt = belegt |
| `0x03701510` | 250 RX-Gruppen | gesetzt = belegt |
| `0x03980000` | 10000 Kontakte | **INVERTIERT: gesetzt = frei** |
| `0x02980800` | SMS-Bytemap | **invertiert byteweise: 0x00=used, 0xff=free** |
| `0x03402050` | 100 FM-Kanaele | gesetzt = belegt |
| `0x02084000` / `0x02084080` | Roaming-Kanaele / -Zonen | gesetzt = belegt |
| `0x03585600` / `0x03585620` | AES- / ARC4-Keys | gesetzt = belegt |

Bit-Kodierung: Eintrag `i` → Byte `i/8`, Bit `i%8` (LSB-first).

### Daten-Regionen

| Addr | Inhalt | Record/Stride |
|---|---|---|
| `0x01000000` | **Kanaele**, 32 Bänke à 128, Bank-Stride `0x80000` | 0x80 B (Name UTF-16[16] @+0x44, Extension inline @+0x40, ARC4-Key-Idx @+0x3d, Scrambler @+0x3e/3f, txColorCode @+0x43) |
| `0x01f81000` / `+0x80` | VFO-A- / VFO-B-Kanal | 0x80 B |
| `0x02000000` | Zonen-Memberlisten, Stride `0x200` | u16-Kanalindizes |
| `0x03600000` | Zonennamen, Stride `0x40` | UTF-16 |
| `0x02100000` | Scanlisten (max. 100), Stride `0x200` | Name UTF-16 @+0x0e, 100 Member u16 @+0x30, Revert @+0xf8 |
| `0x03680000` | Radio-IDs, Stride `0x40` | Name UTF-16 @+0x04; Primary-ID @`0x03684000` |
| `0x03780000` | RX-Gruppen, Stride `0x200` | Record 0x120, Name @+0x100, Member = TG-Bankslot-Indizes u32 LE, unused `ffffffff` |
| `0x03a00000` | Kontakte, 10 Bänke à 1000, Bank-Stride `0x80000` | **0xc8 B**: type @+0, alert @+1, number BCD **big-endian** @+2, name UTF-16 @+6 |
| `0x03f00000` | ContactIdTable („Contact Map") | 8 B/Eintrag: (BCD-ID<<1)\|isGroup @+0, Index @+4, Terminator `ff…` |
| `0x02980000` | SMS-Indexliste (0x10-Stride) +0x640 | CPS liest 0x640, schreibt 0x50 |
| `0x03180000` | SMS-Texte, 5 Bänke à 20, Bank-Stride `0x80000` | Bank 0x800 B |
| `0x03400000` | FM-Rundfunk-Kanaele (100) + FM-VFO @`0x03402000` + Bitmap @`0x03402050` | |
| `0x03480000`+ | 5-Tone IDs (100×0x40) / Settings / Functions; 2-Tone analog @+0x2000…; DTMF-Settings @`0x03481e00` | |
| `0x03483200` | Auto-Repeater-Offset-Frequenzen | |
| `0x03482e00` / `0x03483000` | Alarm-Settings + Digital-Extension | je 0x30 |
| `0x03500000` | **General Settings, 0x200 B** (SQL-Pegel, Boot-Kanal/Zone @+0xd7–db, Timezone …) | |
| `0x03500400` | Zone-A/B-Kanal-Listen | |
| `0x03500800` | DTMF-ID-Liste | |
| `0x03500900` | Boot-Settings, 0x60: Intro1 UTF-16 @+0x00, Intro2 @+0x20, Passwort ASCII @+0x40 | |
| `0x03501000` | APRS-Settings, 0xca B | |
| `0x03501200` | FM-APRS-Message, 40 UTF-16-Zeichen +0x52 | |
| `0x03501280` | GPS-Info-String (+0x30); `0x03502000` GPS-Roaming (+0x500) | |
| `0x03580000`+ | AES-Keys @+0x0, ARC4 @+0x4000, DMR-Basic-Keys @`0x03585000` (32×2 B), Enhanced @`0x03585100` (Stride 0x28), Bitmaps @`0x03585600/20` | |
| `0x03700000`+ | Analog-Quick-Calls (+0x100), Status-Messages 32×0x40 @+0x100, HotKeys 18×0x30 @+0x1000 — Gesamtspanne 0x1530 | |
| `0x03880000` | Airband-Kanaele (256); Zonen (16) @`0x03888000` | |
| `0x02080000` | Roaming-Kanaele (250×0x40); Zonen (64) @`0x02085000` | |
| `0x04a80000` | Satelliten-Config (25 Sats, Kepler-Elemente) | |
| `0x04c80000` | TG-Whitelist — CPS schreibt sie, das Geraet ignoriert sie (werkzurueckgesetzt = erased) | |
| `0x07000000`+ | Callsign-DB (Limits @+0x0, ContactMap @+0x80000, Daten @+0x900000) — **wird von anytone_proto v1 nicht gelesen** (riesig) | |

Limits: 4000 Kanaele (128/Bank), 250 Zonen, 250 Radio-IDs, 250
RX-Gruppen, 100 valide Scanlisten à 100 Member, 250 Roaming-Kanaele,
64 Roaming-Zonen, 256 Airband, 100 FM, 10000 Kontakte, 25 Satelliten.

## Image-Format (`backup`/`restore`)

```
8 B   Magic "D890IMG1"
4 B   json_len (u32 LE)
…     JSON-Manifest: {created, model, version, bands,
                      segments: [{addr, size, sha256, desc}]}
…     Payload: Segmentdaten in Manifest-Reihenfolge
```

`restore` schreibt alle Segmente zurueck, sortiert, und ueberspringt
die Sektor-Management-Bloecke (s. o.). `--dry-run` zeigt den Plan ohne
Writes. Segment-Hashes werden beim Laden geprueft.

## Bedienung

```
python tools/anytone_proto.py info                  # Identify only
python tools/anytone_proto.py backup backup.img     # Vollbackup
python tools/anytone_proto.py restore backup.img --dry-run
python tools/anytone_proto.py restore backup.img    # zurueckschreiben
python tools/anytone_proto.py read 0x3500000 0x200 settings.bin
python tools/anytone_proto.py segments              # Segmenttabelle
```

Port wird per VID:PID auto-detektiert; `--port COM3` bzw.
`--port /dev/ttyACM0` erzwingt einen Port.

### Good-Practice-Regel (fest eingebaut, nicht abschaltbar)

**Vor jedem schreibenden Zugriff** (`write`, `restore` ohne `--dry-run`)
laeuft automatisch:

1. **Pflicht-Vollbackup** des Geraets nach
   `export/geraet-backups/YYYY-MM-DD_HHMMSS_D890UV_<fw>_pre-write|pre-restore.img`
   — die Sicherung, mit der nichts unwiederbringlich kaputt geht.
2. **Referenz-Gegenpruefung** (bei `restore`): das frische Backup (= exakter
   Geraetezustand) wird byteweise gegen das Ziel-Image gediffed und die
   Anzahl/Beispiele der Unterschiede ausgegeben, bevor irgendetwas
   geschrieben wird.
3. **Re-Read-Verifikation** nach dem Schreiben: jeder geschriebene
   16-B-Block wird erneut gelesen und mit den Solldaten verglichen;
   bei Mismatch endet das Tool mit Fehlercode + Hinweis aufs Backup.

Damit ist jede Schreiboperation jederzeit rueckabwickelbar: der Stand
vorher liegt als Image, der Stand nachher ist verifiziert.

## Verifikationsstand

- Offline: `tools/test_anytone_proto.py` — 18/18 PASS (Frames,
  Checksummen, invertierte Bitmaps, Segmentplan, Image-Roundtrip,
  Tail-Guard).
- Hardware: ausstehend — sobald das Geraet eingeschaltet ist:
  `info` + `backup` + Bytevergleich gegen CPS-Export.
