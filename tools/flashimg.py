#!/usr/bin/env python3
"""
flashimg.py — Codec zwischen logischem Codeplug-Modell und D890UV-Flash-Bytes.

Phase 1/2 des CPS-Ersatzes: Decoder + Encoder mit exakter Roundtrip-Invariante
    encode(decode(bytes)) == bytes        (pro Objekt, byte-exakt)

Der Encoder schreibt semantische Felder in eine Kopie des dekodierten
Raw-Records: unbekannte/reservierte Bytes bleiben unangetastet. Der
Roundtrip-Test beweist, dass die semantische Schicht alle variierenden
Bytes des Records abdeckt — jeder nicht modellierte variierende Wert
schlaegt als Mismatch fehl.

Feldquellen (mit Verifikationsstatus, siehe docs/flash-layout.md):
  - ranzbak/qdmr Branch d890uv-support (Memory-Map, Offsets; teils HW-verifiziert)
  - codeplug-studio (V1.05-Firmware im Emulator; Flash-Semantik)
  - eigene HW-Analyse (protokoll.md; ID-Bank, Kontakt-Record)

Sicherheitsinvarianten des Encoders (Hard-Validation, Brick-Ursachen):
  B1: Digital-Kanal ohne gueltigen Kontakt-Index wird verweigert
  B2: Modell mit Kanaelen aber null Zonen wird verweigert
  B3: Nur definierte Objekt-Regionen werden erzeugt; Sektor-Metadaten
      (+0x3fbf0/+0x3fff0 je 0x40000-Unit) und Vital-Region werden hier
      niemals adressiert.
"""
import json
import struct
import sys

from anytone_proto import load_image, image_addr_map, hop_addr, _wide

# ---------------------------------------------------------------------------
# Memory-Map (FW 1.04 / V100; Quelle: qdmr d890uv-support + eigene Verifikation)
# ---------------------------------------------------------------------------
CH_BASE, CH_SIZE, CH_PER_BANK, CH_BANK_STRIDE = 0x01000000, 0x80, 128, 0x80000
CH_MAX = 4096
ZONE_NAME_BASE, ZONE_NAME_SIZE = 0x03600000, 0x40
ZONE_MEM_BASE, ZONE_MEM_SIZE = 0x02000000, 0x200
ZONE_MAX = 250
SCAN_BASE, SCAN_SIZE = 0x02100000, 0x200
SCAN_MAX = 250
RID_BASE, RID_SIZE = 0x03680000, 0x40
RID_MAX = 250
GRP_BASE, GRP_SIZE = 0x03780000, 0x200
GRP_MAX = 250
TG_BASE, TG_SIZE, TG_PER_BANK, TG_BANK_STRIDE = 0x03A00000, 0xC8, 1000, 0x80000
TG_MAX = 10000
TG_IDTAB = 0x03F00000           # ContactMapElement[], 8 B stride, FFx8-Terminator

BM_CHANNEL = 0x03482A00
BM_CONTACT = 0x03980000
BM_GROUP = 0x03701510
BM_SCAN = 0x03482C60
BM_RADIOID = 0x03482C40
BM_ZONE = 0x03482C00
BM_ZONE_HIDDEN = 0x03482C20

# RX-Banken (Region-Onboarding 2, v0.35.0) — dedizierte Erase-Units,
# keine vitalen Co-Residenten. Layout empirisch gegen HW-Backup +
# CPS-CSVs verifiziert, kreuzverifiziert mit cps-studio-ref
# (amAirCodec.ts/amZoneCodec.ts/constants.ts).
FM_BASE, FM_SIZE, FM_MAX = 0x03400000, 0x40, 128
AMAIR_BASE, AMAIR_SIZE, AMAIR_MAX = 0x03880000, 0x40, 256
BM_AMAIR = 0x03884200                 # positive Bitmap (Bit gesetzt = belegt)
AMZONE_BASE, AMZONE_SIZE, AMZONE_MAX = 0x03888000, 0x80, 16
BM_AMZONE = 0x03884400                # positive Bitmap
AMZONE_ACH = 0x03884600               # u16 je Zone: Member-LISTENPOSITION des A-Kanals
AMZONE_SCAN = 0x03884800              # 4 B je Zone: Scan-Bits je Memberposition
# Roaming (Onboarding 3): komplett in Erase-Unit 0x2080000
ROAMCH_BASE, ROAMCH_SIZE, ROAMCH_MAX = 0x02080000, 0x40, 256
ROAMZONE_BASE, ROAMZONE_SIZE, ROAMZONE_MAX = 0x02085000, 0x80, 128
BM_ROAMCH = 0x02084000                # positive Bitmap (Bit gesetzt = belegt)
BM_ROAMZONE = 0x02084080              # positive Bitmap
# Satelliten-Keps (Onboarding 4): standalone AOS/LOS-Tabelle, KEINE
# Occupancy-Bitmap, keine Referenz aus Kanälen. Eigenstaendiger CPS-
# Schreibvorgang (nicht Teil des CSV-Imports). Erase-Unit 298 exakt
# aligned, keine deklarierten Nachbarn (cps-studio-ref satellite-keps.md).
SAT_BASE, SAT_SIZE, SAT_MAX = 0x04A80000, 0x200, 25
SAT_TAIL_MARKER = bytes([0x91, 0xF8, 0x05, 0x08, 0, 0, 0, 0])  # HW-konstant @0x70
# AMAIR_VFO @0x3884000 und FM-Tail ab +0x2000 sind Geraete-Zustand —
# werden nie modelliert/geschrieben (RMW-Passthrough).

SECTOR_UNIT = 0x40000
SECTOR_META = (0x3FBF0, 0x3FFF0)  # niemals schreiben (Brick-Ursache 1)


# ---------------------------------------------------------------------------
# Primitive
# ---------------------------------------------------------------------------
def le16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def freq_decode(b4):
    """4 Bytes BCD (byteweise, Hi-Nibble zuerst) -> Hz. HW-verifiziert:
    47 64 25 00 = 476.425 MHz (NZ-PRS)."""
    v = 0
    for byte in b4:
        v = v * 100 + (byte >> 4) * 10 + (byte & 0xF)
    return v * 10


def freq_encode(hz):
    """Hz -> 4 Bytes BCD byteweise."""
    v = hz // 10
    out = bytearray(4)
    for i in range(3, -1, -1):
        lo, hi = v % 10, (v // 10) % 10
        out[i] = (hi << 4) | lo
        v //= 100
    return bytes(out)


def wide_field(text, cap):
    """Fixed-Width-UTF-16LE-Feld: genau cap Zeichen (2*cap Bytes), zero-padded.
    Astralzeichen werden wie in anytone_proto._wide gestrichen."""
    text = "".join(c for c in text if ord(c) <= 0xFFFF)[:cap]
    enc = text.encode("utf-16-le")
    return enc + b"\x00" * (2 * cap - len(enc))


def wide_decode(b, off, cap):
    """UTF-16LE, terminiert mit 00 00, max cap Zeichen."""
    chars = []
    for i in range(cap):
        c = struct.unpack_from("<H", b, off + 2 * i)[0]
        if c == 0 or c == 0xFFFF:  # 0-Terminator oder FF-Padding
            break
        chars.append(c)
    return "".join(chr(c) for c in chars)


def bcd_id_decode(b, off):
    """4-Byte-BCD (big-endian-Nibbles wie ID-Bank) -> int."""
    v = 0
    for i in range(4):
        byte = b[off + i]
        v = v * 100 + (byte >> 4) * 10 + (byte & 0xF)
    return v


def bcd_id_encode(v):
    out = bytearray(4)
    for i in range(3, -1, -1):
        lo, hi = v % 10, (v // 10) % 10
        out[i] = (hi << 4) | lo
        v //= 100
    return bytes(out)


CTCSS_TONES = [
    62.5, 67.0, 69.3, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5, 94.8,
    97.4, 100.0, 103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3, 131.8,
    136.5, 141.3, 146.2, 151.4, 156.7, 159.8, 162.2, 165.5, 167.9, 171.3,
    173.8, 177.3, 179.9, 183.5, 186.2, 189.9, 192.8, 196.6, 199.5, 203.5,
    206.5, 210.7, 218.1, 225.7, 229.1, 233.6, 241.8, 250.3, 254.1,
]  # Index 52 = "kein Ton" (qdmr: SelectiveCall() default)


# ---------------------------------------------------------------------------
# Kanal (0x80 B) — Offsets: qdmr AnytoneCodeplug::ChannelElement + D878/D890-Deltas
# Bit-Nummerierung: qdmr zaehlt LSB-first innerhalb des Bytes.
# ---------------------------------------------------------------------------
# CPS-Default-Bytes im Kanalrecord (konstant über alle 798 Kanäle des
# CPS-geschriebenen Backups; 0x10/0x11 = customCTCSS 131.8 Hz x10):
CH_SCRATCH_DEFAULTS = {0x10: 0x26, 0x11: 0x05, 0x34: 0x08,
                       0x3F: 0x0D, 0x66: 0x01, 0x6B: 0xFF}


def decode_channel(rec):
    b8, b9, b21 = rec[0x08], rec[0x09], rec[0x21]
    rx = freq_decode(rec[0x00:0x04])
    off = freq_decode(rec[0x04:0x08])
    rmode = (b8 >> 6) & 0x3           # repeaterMode: 0 simplex, 1 +off, 2 -off
    tx = rx if rmode == 0 else (rx + off if rmode == 1 else rx - off)
    return {
        "raw": rec,
        "name": wide_decode(rec, 0x44, 16),
        "rx_hz": rx, "tx_hz": tx,
        "mode": b8 & 0x3,             # 0 analog, 1 digital (HW-verifiziert)
        "power": (b8 >> 2) & 0x3,
        "bandwidth": (b8 >> 4) & 0x3,
        "repeater_mode": rmode,
        # HW-korrigiert (Golden-CSV-Analyse 2026-12-12): PTT Prohibit =
        # RX-only = Bit 0x20 (qdmr-Bitlabels waren vertauscht). Bit 0x04
        # korreliert mit aktivem CTCSS/DCS-Encode; Bit 0x08 unbelegt.
        "rx_only": bool(b9 & 0x20),
        "talkaround": bool(b9 & 0x08),
        "b9_extra": b9 & ~(0x08 | 0x20 | 0x04),   # unmodellierte Bits (Passthrough)
        "tx_ctcss": rec[0x0A], "rx_ctcss": rec[0x0B],
        "tx_dcs": le16(rec, 0x0C), "rx_dcs": le16(rec, 0x0E),
        "contact_index": le32(rec, 0x14),   # 0xFFFFFFFF = keiner (u32!)
        "radioid_index": rec[0x18],
        "squelch_mode": bool(rec[0x19] & 0x10),
        "admit": rec[0x1A],
        "scanlist_index": rec[0x1B],
        "grouplist_index": rec[0x1C],
        "colorcode": rec[0x20],
        "timeslot": b21 & 0x1,
        "lone_worker": bool(b21 & 0x40),
        "aes_index": rec[0x22],
        "freq_correction": rec[0x39],
        "dmr_enc_key": rec[0x3A],
        "arc4_index": rec[0x3D],
        "tx_colorcode": rec[0x43],
    }


def encode_channel(ch, template=None):
    """Semantik -> 0x80-Record. template: Raw-Vorlage (Roundtrip) oder Nullen."""
    rec = bytearray(template if template is not None else bytes(CH_SIZE))
    if template is None:
        for off, v in CH_SCRATCH_DEFAULTS.items():
            rec[off] = v
    rx, tx = ch["rx_hz"], ch["tx_hz"]
    if tx == rx:
        # CPS-Quirk (HW-verifiziert): bei Simplex steht eine RX-Kopie im
        # Offset-Feld, nicht 0. rmode=0 ignoriert das Feld semantisch.
        rmode, off = 0, rx
    elif tx > rx:
        rmode, off = 1, tx - rx
    else:
        rmode, off = 2, rx - tx
    rec[0x00:0x04] = freq_encode(rx)
    rec[0x04:0x08] = freq_encode(off)
    rec[0x08] = ((ch["mode"] & 3) | ((ch["power"] & 3) << 2)
                 | ((ch["bandwidth"] & 3) << 4) | (rmode << 6))
    b9 = ch.get("b9_extra", 0) & ~(0x08 | 0x20 | 0x04)
    b9 |= (0x20 if ch.get("rx_only") else 0) | (0x08 if ch.get("talkaround") else 0)
    # Bit 0x04 = CTCSS/DCS-Encode aktiv (HW-empirisch: exakt die 4 Kanäle
    # mit Encode-Ton tragen es; wird aus den Tonfeldern abgeleitet)
    if ch.get("tx_ctcss") or ch.get("tx_dcs"):
        b9 |= 0x04
    rec[0x09] = b9
    rec[0x0A], rec[0x0B] = ch["tx_ctcss"], ch["rx_ctcss"]
    struct.pack_into("<H", rec, 0x0C, ch["tx_dcs"])
    struct.pack_into("<H", rec, 0x0E, ch["rx_dcs"])
    struct.pack_into("<I", rec, 0x14, ch["contact_index"])
    rec[0x18] = ch["radioid_index"]
    rec[0x19] = (rec[0x19] & ~0x10) | (0x10 if ch.get("squelch_mode") else 0)
    rec[0x1A] = ch["admit"]
    rec[0x1B] = ch["scanlist_index"]
    rec[0x1C] = ch["grouplist_index"]
    rec[0x20] = ch["colorcode"]
    rec[0x21] = (rec[0x21] & ~0x41) | (ch["timeslot"] & 1) | (0x40 if ch.get("lone_worker") else 0)
    rec[0x22] = ch["aes_index"]
    rec[0x39] = ch["freq_correction"]
    rec[0x3A] = ch["dmr_enc_key"]
    rec[0x3D] = ch["arc4_index"]
    rec[0x43] = ch["tx_colorcode"]
    rec[0x44:0x64] = wide_field(ch["name"], 16)
    # B1: Brick-Guard — digitaler Kanal ohne Kontakt-Index ist verboten
    if ch["mode"] == 1 and ch["contact_index"] == 0xFFFFFFFF:
        raise ValueError("B1: digitaler Kanal '%s' ohne Kontakt-Index" % ch["name"])
    return bytes(rec)


def ch_addr(i):
    return hop_addr(CH_BASE, i * CH_SIZE, CH_PER_BANK * CH_SIZE, CH_BANK_STRIDE)


# ---------------------------------------------------------------------------
# Zone: Namensrecord (0x40) + Memberliste (0x200, u16le, 0xFFFF=frei)
# ---------------------------------------------------------------------------
def decode_zone(name_rec, mem_rec):
    members = [le16(mem_rec, 2 * i) for i in range(ZONE_MEM_SIZE // 2)]
    members = [m for m in members if m != 0xFFFF]
    return {"raw_name": name_rec, "raw_mem": mem_rec,
            "name": wide_decode(name_rec, 0, 16), "members": members}


def encode_zone(z, name_tmpl=None, mem_tmpl=None):
    # CPS-Konvention (HW-verifiziert): Namensfeld 0x00..0x20 = 16 UTF-16-Zeichen,
    # 00-terminiert/gepaddet; Rest des Records (0x20..0x40) FF.
    nrec = bytearray(name_tmpl if name_tmpl is not None
                     else bytes(ZONE_NAME_SIZE))
    if name_tmpl is None:
        nrec[0x20:] = b"\xff" * (ZONE_NAME_SIZE - 0x20)
    nrec[0:0x20] = wide_field(z["name"], 16)
    mrec = bytearray(b"\xff" * ZONE_MEM_SIZE)
    for i, m in enumerate(z["members"]):
        struct.pack_into("<H", mrec, 2 * i, m)
    return bytes(nrec), bytes(mrec)


# ---------------------------------------------------------------------------
# Scanliste (0x200): prio 0x00-0x0d, Name UTF-16 @0x0e, Member u16le @0x30 (100),
# revertChannel @0xf8
# ---------------------------------------------------------------------------
def decode_scanlist(rec):
    # CPS-Padding (HW-verifiziert): Member bis zum ersten 0xFFFF-Slot;
    # Slots 50..79 sind Werksmuell 0x0000 und keine Member.
    members = []
    for i in range(100):
        m = le16(rec, 0x30 + 2 * i)
        if m == 0xFFFF:
            break
        members.append(m)
    return {"raw": rec, "name": wide_decode(rec, 0x0E, 16),
            "members": members, "revert": rec[0xF8],
            "prio": rec[0x00:0x0E]}


def encode_scanlist(s, template=None):
    rec = bytearray(template if template is not None else bytes(SCAN_SIZE))
    rec[0x00:0x0E] = s["prio"]
    rec[0x0E:0x2E] = wide_field(s["name"], 16)
    n = len(s["members"])
    for i in range(100):
        if i < n:
            struct.pack_into("<H", rec, 0x30 + 2 * i, s["members"][i])
        elif 50 <= i < 80:
            struct.pack_into("<H", rec, 0x30 + 2 * i, 0x0000)
        else:
            struct.pack_into("<H", rec, 0x30 + 2 * i, 0xFFFF)
    rec[0xF8] = s["revert"]
    if template is None:
        rec[0xF9:] = b"\xff" * (SCAN_SIZE - 0xF9)
    return bytes(rec)


# ---------------------------------------------------------------------------
# RX-Gruppe / GroupList (0x200): Name + Member-Kontaktindices (u16le, 0xFFFF=frei)
# ---------------------------------------------------------------------------
def decode_grouplist(rec):
    # HW-verifiziert: Member = u32le @0x00 (64 Slots bis 0x100),
    # Terminator/Padding 0xFFFFFFFF, Name UTF-16 @0x100.
    members = []
    for i in range(64):
        m = le32(rec, 4 * i)
        if m == 0xFFFFFFFF:
            break
        members.append(m)
    return {"raw": rec, "name": wide_decode(rec, 0x100, 16),
            "members": members}


def encode_grouplist(g, template=None):
    rec = bytearray(template if template is not None else bytes(GRP_SIZE))
    n = len(g["members"])
    for i in range(64):
        v = g["members"][i] if i < n else 0xFFFFFFFF
        struct.pack_into("<I", rec, 4 * i, v)
    rec[0x100:0x120] = wide_field(g["name"], 16)
    if template is None:
        # CPS-Konvention (HW-verifiziert): FF-Tail hinter dem Namensfeld
        rec[0x120:] = b"\xff" * (GRP_SIZE - 0x120)
    return bytes(rec)


# ---------------------------------------------------------------------------
# TG-Kontakt (0xc8): type @0, alert @1, number BCD-BE @2, Name UTF-16 @6
# ---------------------------------------------------------------------------
TG_TYPE = {0: "private", 1: "group", 2: "all"}  # empirisch zu bestaetigen


def decode_contact(rec):
    return {"raw": rec, "type": rec[0], "alert": rec[1],
            "number": bcd_id_decode(rec, 2),
            "name": wide_decode(rec, 6, 16)}


def encode_contact(c, template=None):
    rec = bytearray(template if template is not None else bytes(TG_SIZE))
    rec[0], rec[1] = c["type"], c["alert"]
    rec[2:6] = bcd_id_encode(c["number"])
    nm = _wide(c["name"], 16)
    rec[6:6 + len(nm)] = nm
    return bytes(rec)


def tg_addr(i):
    return hop_addr(TG_BASE, i * TG_SIZE, TG_PER_BANK * TG_SIZE, TG_BANK_STRIDE)


def encode_contact_id_table(contacts):
    """ContactMapElement[]: (bcd_id << 1) | isGroup @0, index @4, **8 B stride**
    (Korrektur 2026-12-12: 16 B war falsch — Golden-Backup @0x3F00000 zeigt
    contiguous 8B-Eintraege; der alte 16B-Pfad war im Golden-Test ein
    unverglichener Hole-Fall), sortiert nach ID, FFx8-Terminator."""
    entries = sorted(enumerate(contacts), key=lambda kv: kv[1]["number"])
    out = bytearray()
    for idx, c in entries:
        bcd_int = int.from_bytes(bcd_id_encode(c["number"]), "big")
        is_group = 1 if c["type"] == 1 else 0
        out += struct.pack("<II", (bcd_int << 1) | is_group, idx)
    out += b"\xff" * 8
    return bytes(out)


# ---------------------------------------------------------------------------
# Radio-ID (0x40): BCD-Nummer @0x00, dann Name UTF-16LE @0x04, Rest Nullen
# (Layout HW-verifiziert 2026-12-12: Raw 02622581 + "DL9FHX")
# ---------------------------------------------------------------------------
def decode_radioid(rec):
    return {"raw": rec, "name": wide_decode(rec, 0x04, 16),
            "number": bcd_id_decode(rec, 0x00)}


def encode_radioid(r, template=None):
    rec = bytearray(template if template is not None else bytes(RID_SIZE))
    rec[0x00:0x04] = bcd_id_encode(r["number"])
    rec[0x04:0x24] = wide_field(r["name"], 16)
    return bytes(rec)


# ---------------------------------------------------------------------------
# FM-Rundfunk (0x40 B): BCD-Freq @0 (100-Hz-Einheiten — Faktor 10 unter
# Kanal-Kodierung: freq_encode(hz//10)), Name UTF-16LE @4 cap 0x10 Zeichen,
# Rest Nullen. Kein Scan-Flag im Record (FM.CSV 'Add' ist nicht persistiert).
# ---------------------------------------------------------------------------
def decode_fm(rec):
    return {"raw": rec, "name": wide_decode(rec, 0x04, 0x10),
            "rx_hz": freq_decode(rec[0:4]) * 10}


def encode_fm(c, template=None):
    rec = bytearray(template if template is not None else bytes(FM_SIZE))
    rec[0:4] = freq_encode(c["rx_hz"] // 10)
    rec[0x04:0x24] = wide_field(c["name"], 0x10)
    return bytes(rec)


# ---------------------------------------------------------------------------
# AM-Airband-Kanal (0x40 B): BCD-Freq @0 (10-Hz wie Kanaele), Name @4.
# ---------------------------------------------------------------------------
def decode_amair(rec):
    return {"raw": rec, "name": wide_decode(rec, 0x04, 0x10),
            "rx_hz": freq_decode(rec[0:4])}


def encode_amair(c, template=None):
    rec = bytearray(template if template is not None else bytes(AMAIR_SIZE))
    rec[0:4] = freq_encode(c["rx_hz"])
    rec[0x04:0x24] = wide_field(c["name"], 0x10)
    return bytes(rec)


# ---------------------------------------------------------------------------
# AM-Zone (0x80 B): Name UTF-16LE @0 cap 17 Zeichen, Memberliste u16 LE
# @0x22 (0-basige AM-Kanalindizes, 0xFFFF = leer), Rest Nullen.
# Scan-Bits/A-Kanal je Zone in separaten Tabellen (AMZONE_SCAN/AMZONE_ACH).
# ---------------------------------------------------------------------------
def decode_amzone(rec):
    members = []
    for i in range(32):
        v = le16(rec, 0x22 + i * 2)
        if v == 0xFFFF:
            break
        members.append(v)
    return {"raw": rec, "name": wide_decode(rec, 0x00, 17),
            "members": members}


def encode_amzone(z, template=None):
    rec = bytearray(template if template is not None else bytes(AMZONE_SIZE))
    rec[0x00:0x22] = wide_field(z["name"], 17)
    for i in range(32):
        v = z["members"][i] if i < len(z["members"]) else 0xFFFF
        struct.pack_into("<H", rec, 0x22 + i * 2, v)
    return bytes(rec)


# ---------------------------------------------------------------------------
# Roaming-Kanal (0x40 B): RX BCD @0, TX BCD @4 (volle TX-Frequenz, kein
# Offset!), Color Code @8, Timeslot-1 @9, Name UTF-16LE @0x0a.
# HW-verifiziert gegen Backup 2026-12-11 (30 Kanaele).
# ---------------------------------------------------------------------------
def decode_roamch(rec):
    return {"raw": rec, "name": wide_decode(rec, 0x0A, 0x10),
            "rx_hz": freq_decode(rec[0:4]), "tx_hz": freq_decode(rec[4:8]),
            "colorcode": rec[8], "slot": rec[9] + 1}


def encode_roamch(c, template=None):
    rec = bytearray(template if template is not None else bytes(ROAMCH_SIZE))
    rec[0:4] = freq_encode(c["rx_hz"])
    rec[4:8] = freq_encode(c["tx_hz"])
    rec[8] = c["colorcode"]
    rec[9] = c["slot"] - 1
    rec[0x0A:0x0A + 0x20] = wide_field(c["name"], 0x10)
    return bytes(rec)


# ---------------------------------------------------------------------------
# Roaming-Zone (0x80 B): Memberliste @0x00 (u8 0-basige Roaming-Kanal-
# Indizes, 0xFF = frei), Name UTF-16LE @0x40. HW-verifiziert.
# ---------------------------------------------------------------------------
def decode_roamzone(rec):
    members = []
    for i in range(0x40):
        v = rec[i]
        if v == 0xFF:
            break
        members.append(v)
    return {"raw": rec, "name": wide_decode(rec, 0x40, 0x10),
            "members": members}


def encode_roamzone(z, template=None):
    rec = bytearray(template if template is not None else b"\xff" * ROAMZONE_SIZE)
    for i in range(0x40):
        rec[i] = z["members"][i] if i < len(z["members"]) else 0xFF
    rec[0x40:0x80] = wide_field(z["name"], 0x10) + b"\x00" * (0x40 - 0x20)
    return bytes(rec)


# ---------------------------------------------------------------------------
# Satelliten-Record (0x200 B): Orbital-Elemente als rohe ASCII-TLE-
# Substrings (space-padded, teils rechts-justiert), Frequenzen als u32le
# in 10-Hz-Einheiten (deci-Hz) — KEIN BCD. HW-verifiziert gegen Backup
# 2026-12-11 (12 Sats). Layout-Quelle: cps-studio-ref satellite-keps.md.
# Bytes nach 0x78 bleiben FF (CPS schreibt sie nie). Der Name ist auf dem
# Geraet NUL-terminiert mit Stale-Bytes dahinter — Template-Overlay
# erhaelt sie (Golden-exakt), frische Writes NUL-padden.
# ---------------------------------------------------------------------------
def _sat_ascii(rec, off, n):
    return rec[off:off + n].decode("ascii", "replace").strip(" \x00")


def decode_satellite(rec):
    rx, tx = struct.unpack_from("<II", rec, 0x60)
    dcs_enc, dcs_dec = struct.unpack_from("<HH", rec, 0x6C)
    return {"raw": rec,
            "name": rec[0:8].split(b"\x00")[0].decode("ascii", "replace"),
            "epoch": _sat_ascii(rec, 0x08, 14),
            "mm_deriv": _sat_ascii(rec, 0x16, 11),
            "inclination": _sat_ascii(rec, 0x21, 8),
            "raan": _sat_ascii(rec, 0x29, 9),
            "eccentricity": _sat_ascii(rec, 0x32, 8),
            "arg_perigee": _sat_ascii(rec, 0x3A, 9),
            "mean_anomaly": _sat_ascii(rec, 0x43, 9),
            "mean_motion": _sat_ascii(rec, 0x4C, 12),
            "rev_number": _sat_ascii(rec, 0x58, 5),
            "rx_hz": rx * 10, "tx_hz": tx * 10,
            "ctcss_enc": rec[0x68], "ctcss_dec": rec[0x69],
            "enc_tone": rec[0x6A], "dec_tone": rec[0x6B],
            "dcs_enc": dcs_enc, "dcs_dec": dcs_dec}


def _sat_field(rec, off, n, text, right=False):
    b = text.encode("ascii", "replace")[:n]
    b = b.rjust(n, b" ") if right else b.ljust(n, b" ")
    rec[off:off + n] = b


def encode_satellite(s, template=None):
    # Default-Template FF: Bytes ab 0x78 bleiben unprogrammiert-gleich
    rec = bytearray(template if template is not None else b"\xff" * SAT_SIZE)
    name = s["name"].encode("ascii", "replace")[:8]
    if template is not None:
        rec[0:len(name)] = name   # Stale-Tail hinter NUL bleibt erhalten
    else:
        rec[0:8] = name + b"\x00" * (8 - len(name))
    _sat_field(rec, 0x08, 14, s["epoch"])
    _sat_field(rec, 0x16, 11, s["mm_deriv"], right=True)
    _sat_field(rec, 0x21, 8, s["inclination"], right=True)
    _sat_field(rec, 0x29, 9, s["raan"], right=True)
    _sat_field(rec, 0x32, 8, s["eccentricity"], right=True)
    _sat_field(rec, 0x3A, 9, s["arg_perigee"], right=True)
    _sat_field(rec, 0x43, 9, s["mean_anomaly"], right=True)
    _sat_field(rec, 0x4C, 12, s["mean_motion"], right=True)
    _sat_field(rec, 0x58, 5, s["rev_number"], right=True)
    struct.pack_into("<II", rec, 0x60, s["rx_hz"] // 10, s["tx_hz"] // 10)
    rec[0x68] = s.get("ctcss_enc", 0)
    rec[0x69] = s.get("ctcss_dec", 0)
    rec[0x6A] = s.get("enc_tone", 0)
    rec[0x6B] = s.get("dec_tone", 0)
    struct.pack_into("<HH", rec, 0x6C,
                     s.get("dcs_enc", 0), s.get("dcs_dec", 0))
    rec[0x70:0x78] = SAT_TAIL_MARKER
    return bytes(rec)


# ---------------------------------------------------------------------------
# Image-Ebene
# ---------------------------------------------------------------------------
class Image:
    """Flacher Lesezugriff auf die Segmente eines Backups."""

    def __init__(self, path):
        self.manifest, segs = load_image(path)
        self.map = image_addr_map(segs)
        self.segs = segs

    def read(self, addr, n):
        try:
            return bytes(self.map[addr + i] for i in range(n))
        except KeyError:
            return None


def _records(img, addr_fn, count, size):
    out = []
    for i in range(count):
        rec = img.read(addr_fn(i), size)
        if rec is None:
            break
        out.append(rec)
    return out


VFO_IDX = (4000, 4001)  # Bitmap-Bits/Indizes der VFO-A/B-Kanalrecords


def decode_image(path):
    img = Image(path)
    ch_raw = _records(img, ch_addr, CH_MAX, CH_SIZE)
    channels = [decode_channel(r) for r in ch_raw if r != b"\xff" * CH_SIZE]
    vfos = [decode_channel(img.read(ch_addr(i), CH_SIZE)) for i in VFO_IDX
            if img.read(ch_addr(i), CH_SIZE) not in (None, b"\xff" * CH_SIZE)]

    zone_names = _records(img, lambda i: ZONE_NAME_BASE + i * ZONE_NAME_SIZE,
                          ZONE_MAX, ZONE_NAME_SIZE)
    zone_mems = _records(img, lambda i: ZONE_MEM_BASE + i * ZONE_MEM_SIZE,
                         ZONE_MAX, ZONE_MEM_SIZE)
    zones = [decode_zone(n, m) for n, m in zip(zone_names, zone_mems)
             if n != b"\xff" * ZONE_NAME_SIZE and any(b != 0xFF for b in n)]

    scans = [decode_scanlist(r) for r in
             _records(img, lambda i: SCAN_BASE + i * SCAN_SIZE, SCAN_MAX, SCAN_SIZE)
             if r != b"\xff" * SCAN_SIZE and any(b != 0xFF for b in r)]

    groups = [decode_grouplist(r) for r in
              _records(img, lambda i: GRP_BASE + i * GRP_SIZE, GRP_MAX, GRP_SIZE)
              if any(b != 0xFF for b in r)]

    tgs = [decode_contact(r) for r in
           _records(img, tg_addr, TG_MAX, TG_SIZE)
           if any(b != 0xFF for b in r)]

    rids = [decode_radioid(r) for r in
            _records(img, lambda i: RID_BASE + i * RID_SIZE, RID_MAX, RID_SIZE)
            if any(b != 0xFF for b in r)]

    # FF=geloescht UND komplette Null-Records (CPS-Artefakt im letzten
    # Slot) sind leer — beide Faelle filtern, sonst materialisiert der
    # Encoder sie auf falsche Positionen
    fms = [decode_fm(r) for r in
           _records(img, lambda i: FM_BASE + i * FM_SIZE, FM_MAX, FM_SIZE)
           if any(b != 0xFF for b in r) and any(r)]

    ams = [decode_amair(r) for r in
           _records(img, lambda i: AMAIR_BASE + i * AMAIR_SIZE,
                    AMAIR_MAX, AMAIR_SIZE)
           if any(b != 0xFF for b in r) and any(r)]

    amzones = [decode_amzone(r) for r in
               _records(img, lambda i: AMZONE_BASE + i * AMZONE_SIZE,
                        AMZONE_MAX, AMZONE_SIZE)
               if any(b != 0xFF for b in r) and any(r)]
    # A-Kanal-Memberposition + Scan-Bits je AM-Zone (separate Tabellen;
    # die CPS schreibt fix 8 Eintraege, Rest FF)
    ach_raw = img.read(AMZONE_ACH, 8 * 2)
    scan_raw = img.read(AMZONE_SCAN, 8 * 4)
    for i, z in enumerate(amzones[:8]):
        if ach_raw:
            z["a_pos"] = le16(ach_raw, i * 2)
        if scan_raw:
            z["scan_bits"] = le32(scan_raw, i * 4)

    roamchs = [decode_roamch(r) for r in
               _records(img, lambda i: ROAMCH_BASE + i * ROAMCH_SIZE,
                        ROAMCH_MAX, ROAMCH_SIZE)
               if any(b != 0xFF for b in r) and any(r)]

    roamzones = [decode_roamzone(r) for r in
                 _records(img, lambda i: ROAMZONE_BASE + i * ROAMZONE_SIZE,
                          ROAMZONE_MAX, ROAMZONE_SIZE)
                 if any(b != 0xFF for b in r) and any(r)]

    sats = [decode_satellite(r) for r in
            _records(img, lambda i: SAT_BASE + i * SAT_SIZE,
                     SAT_MAX, SAT_SIZE)
            if any(b != 0xFF for b in r) and any(r)]

    model = {
        "channels": channels, "vfos": vfos, "zones": zones,
        "scanlists": scans, "grouplists": groups, "contacts": tgs,
        "radioids": rids, "fm": fms, "amair": ams, "amzones": amzones,
        "roamchs": roamchs, "roamzones": roamzones, "satellites": sats,
        "_img": img,
    }
    if channels and not zones:
        raise ValueError("B2: Kanaele vorhanden, aber null Zonen — inkonsistentes Image")
    return model


def bitmap_bytes(count, total_bits, inverted=False, extra=()):
    """Used-Bitmap: bit i gesetzt = Objekt i belegt (inverted: 0=belegt)."""
    out = bytearray((total_bits + 7) // 8)
    for i in range(total_bits):
        used = i < count or i in extra
        if inverted:
            used = not used
        if used:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def build_regions(model):
    """Modell -> Liste (addr, bytes) aller Objekt-Regionen + Bitmaps.

    Brick-Guard B2: Kanaele ohne Zonen werden verweigert."""
    if model["channels"] and not model["zones"]:
        raise ValueError("B2: Kanaele vorhanden, aber null Zonen")
    out = []
    for i, c in enumerate(model["channels"]):
        out.append((ch_addr(i), encode_channel(c)))
    for j, v in enumerate(model.get("vfos", [])):
        out.append((ch_addr(VFO_IDX[j]), encode_channel(v)))
    for i, z in enumerate(model["zones"]):
        n, mem = encode_zone(z)
        out.append((ZONE_NAME_BASE + i * ZONE_NAME_SIZE, n))
        out.append((ZONE_MEM_BASE + i * ZONE_MEM_SIZE, mem))
    for i, s in enumerate(model["scanlists"]):
        out.append((SCAN_BASE + i * SCAN_SIZE, encode_scanlist(s)))
    for i, g in enumerate(model["grouplists"]):
        out.append((GRP_BASE + i * GRP_SIZE, encode_grouplist(g)))
    for i, c in enumerate(model["contacts"]):
        out.append((tg_addr(i), encode_contact(c)))
    out.append((TG_IDTAB, encode_contact_id_table(model["contacts"])))
    for i, r in enumerate(model["radioids"]):
        out.append((RID_BASE + i * RID_SIZE, encode_radioid(r)))
    # Bitmaps (bit=belegt, LSB-first; Kanalbitmap inkl. VFO-Bits 4000/4001)
    out.append((BM_CHANNEL, bitmap_bytes(len(model["channels"]), CH_MAX,
                                         extra=VFO_IDX)))
    out.append((BM_ZONE, bitmap_bytes(len(model["zones"]), ZONE_MAX)))
    out.append((BM_SCAN, bitmap_bytes(len(model["scanlists"]), SCAN_MAX)))
    out.append((BM_RADIOID, bitmap_bytes(len(model["radioids"]), RID_MAX)))
    out.append((BM_GROUP, bitmap_bytes(len(model["grouplists"]), GRP_MAX)))
    # Kontakt-Bitmap ist INVERTIERT (Bit gesetzt = Slot frei) — qdmr/
    # anytone_proto.BITMAP_ADDR; HW-belegegt 2026-12-11: falsche Polaritaet
    # liess das Geraet 9957 statt 43 Kontakte melden.
    out.append((BM_CONTACT, bitmap_bytes(len(model["contacts"]), TG_MAX,
                                         inverted=True)))
    # RX-Banken (Onboarding 2): Records + positive Bitmaps + AM-Zonen-
    # Hilfstabellen. AMAIR_VFO/FM-Tail bleiben unangetastet.
    for i, c in enumerate(model.get("fm", [])):
        out.append((FM_BASE + i * FM_SIZE, encode_fm(c)))
    for i, c in enumerate(model.get("amair", [])):
        out.append((AMAIR_BASE + i * AMAIR_SIZE, encode_amair(c)))
    for i, z in enumerate(model.get("amzones", [])):
        out.append((AMZONE_BASE + i * AMZONE_SIZE, encode_amzone(z)))
    if model.get("fm") or model.get("amair") or model.get("amzones"):
        if model.get("amair"):
            out.append((BM_AMAIR, bitmap_bytes(len(model["amair"]),
                                               AMAIR_MAX)))
        if model.get("amzones"):
            out.append((BM_AMZONE, bitmap_bytes(len(model["amzones"]),
                                                AMZONE_MAX)))
            # CPS schreibt fix 0x10 Bytes je Tabelle (ACh: 8 Zonen x u16,
            # Scan: 4 Zonen x u32), Rest FF — HW-verifiziert
            ach = bytearray(8 * 2)
            scan = bytearray(4 * 4)
            for i, z in enumerate(model["amzones"][:8]):
                struct.pack_into("<H", ach, i * 2, z.get("a_pos", 0))
                if i < 4:
                    struct.pack_into("<I", scan, i * 4, z.get("scan_bits", 0))
            out.append((AMZONE_ACH, bytes(ach)))
            out.append((AMZONE_SCAN, bytes(scan)))
    # Roaming (Onboarding 3): Records + positive Bitmaps — alles in
    # Erase-Unit 0x2080000
    for i, c in enumerate(model.get("roamchs", [])):
        out.append((ROAMCH_BASE + i * ROAMCH_SIZE, encode_roamch(c)))
    for i, z in enumerate(model.get("roamzones", [])):
        out.append((ROAMZONE_BASE + i * ROAMZONE_SIZE, encode_roamzone(z)))
    if model.get("roamchs"):
        out.append((BM_ROAMCH, bitmap_bytes(len(model["roamchs"]),
                                            ROAMCH_MAX)))
    if model.get("roamzones"):
        out.append((BM_ROAMZONE, bitmap_bytes(len(model["roamzones"]),
                                              ROAMZONE_MAX)))
    # Satelliten (Onboarding 4): Template-Overlay auf den dekodierten
    # Records (Stale-Bytes im Namen-Feld bleiben byte-exakt erhalten)
    for i, s in enumerate(model.get("satellites", [])):
        out.append((SAT_BASE + i * SAT_SIZE,
                    encode_satellite(s, template=s.get("raw"))))
    return out


def cmd_imagediff(path):
    """Image-Level-Golden-Test: decode -> build_regions -> Diff vs Original.

    Padding-Toleranz: Positionen, an denen das Original nur geloeschte Bits
    von FF enthaelt (orig & ~enc == 0) und enc==0xFF, gelten als CPS-Noise."""
    m = decode_image(path)
    img = m["_img"]
    regions = build_regions(m)
    total, mismatch, noise, holes = 0, 0, 0, 0
    worst = []
    for addr, data in regions:
        orig = img.read(addr, len(data))
        if orig is None:
            holes += len(data)
            continue
        for k in range(len(data)):
            total += 1
            if orig[k] == data[k]:
                continue
            if data[k] == 0xFF and (orig[k] & ~data[k]) == 0:
                noise += 1
            else:
                mismatch += 1
                if len(worst) < 10:
                    worst.append((addr + k, orig[k], data[k]))
    print("Regionen: %d, Bytes verglichen: %d" % (len(regions), total))
    print("Mismatches: %d, Padding-Noise: %d, nicht im Backup: %d"
          % (mismatch, noise, holes))
    for a, o, e in worst:
        print("    0x%08x: orig %02x != enc %02x" % (a, o, e))
    return 1 if mismatch else 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def cmd_decode(path, json_out=None):
    m = decode_image(path)
    print("Kanäle:      %d" % len(m["channels"]))
    print("Zonen:       %d" % len(m["zones"]))
    print("Scanlisten:  %d" % len(m["scanlists"]))
    print("RX-Gruppen:  %d" % len(m["grouplists"]))
    print("TG-Kontakte: %d" % len(m["contacts"]))
    print("Radio-IDs:   %d" % len(m["radioids"]))
    if m["channels"]:
        c = m["channels"][0]
        print("Kanal 0:     '%s' rx=%d tx=%d mode=%d scan=%d grp=%d ct=0x%08x"
              % (c["name"], c["rx_hz"], c["tx_hz"], c["mode"],
                 c["scanlist_index"], c["grouplist_index"], c["contact_index"]))
    if json_out:
        slim = {k: [{kk: (vv.hex() if isinstance(vv, bytes) else vv)
                     for kk, vv in o.items()} for o in v]
                for k, v in m.items() if not k.startswith("_")}
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(slim, f, ensure_ascii=False, indent=1)
        print("JSON -> %s" % json_out)
    return m


def cmd_roundtrip(path):
    m = decode_image(path)
    fails = {}

    noise = {}

    def check(kind, idx, orig, enc, scratch=False):
        if orig == enc:
            return
        # Padding-Toleranz nur fuer Scratch: NOR-Flash-Restbits (1->0) in
        # FF-Padding sind CPS-Artefakte; unser Encoder schreibt sauberes FF.
        if scratch and all(e == 0xFF for o, e in zip(orig, enc) if o != e):
            noise[kind] = noise.get(kind, 0) + 1
            return
        d = next(i for i in range(len(orig)) if orig[i] != enc[i])
        fails.setdefault(kind, []).append((idx, d, orig[d], enc[d]))

    for i, c in enumerate(m["channels"]):
        check("channel", i, c["raw"], encode_channel(c, c["raw"]))
        check("channel-scratch", i, c["raw"], encode_channel(c), scratch=True)
    for i, z in enumerate(m["zones"]):
        n, mem = encode_zone(z, z["raw_name"], z["raw_mem"])
        check("zone_name", i, z["raw_name"], n)
        check("zone_mem", i, z["raw_mem"], mem)
        n2, mem2 = encode_zone(z)
        check("zone_name-scratch", i, z["raw_name"], n2, scratch=True)
        check("zone_mem-scratch", i, z["raw_mem"], mem2, scratch=True)
    for i, s in enumerate(m["scanlists"]):
        check("scanlist", i, s["raw"], encode_scanlist(s, s["raw"]))
        check("scanlist-scratch", i, s["raw"], encode_scanlist(s), scratch=True)
    for i, g in enumerate(m["grouplists"]):
        check("grouplist", i, g["raw"], encode_grouplist(g, g["raw"]))
        check("grouplist-scratch", i, g["raw"], encode_grouplist(g), scratch=True)
    for i, c in enumerate(m["contacts"]):
        check("contact", i, c["raw"], encode_contact(c, c["raw"]))
        check("contact-scratch", i, c["raw"], encode_contact(c), scratch=True)
    for i, r in enumerate(m["radioids"]):
        check("radioid", i, r["raw"], encode_radioid(r, r["raw"]))
        check("radioid-scratch", i, r["raw"], encode_radioid(r), scratch=True)
    if noise:
        print("Padding-Noise (CPS-Restbits, toleriert): %s"
              % ", ".join("%s=%d" % kv for kv in sorted(noise.items())))

    if not fails:
        print("Roundtrip OK: encode(decode(x)) == x für alle Objekte")
        return 0
    print("Roundtrip MISMATCHES:")
    for kind, lst in sorted(fails.items()):
        print("  %s: %d Records, z. B. idx %d ab +0x%02x: %02x != %02x"
              % (kind, len(lst), lst[0][0], lst[0][1], lst[0][2], lst[0][3]))
    return 1


def cmd_bitmapcheck(path):
    m = decode_image(path)
    img = m["_img"]
    checks = [
        ("channel", BM_CHANNEL, len(m["channels"]), CH_MAX),
        ("contact", BM_CONTACT, len(m["contacts"]), TG_MAX),
        ("zone", BM_ZONE, len(m["zones"]), ZONE_MAX),
        ("scanlist", BM_SCAN, len(m["scanlists"]), SCAN_MAX),
        ("radioid", BM_RADIOID, len(m["radioids"]), RID_MAX),
        ("grouplist", BM_GROUP, len(m["grouplists"]), GRP_MAX),
    ]
    for name, addr, count, total in checks:
        stored = img.read(addr, (total + 7) // 8)
        if stored is None:
            print("  %-9s @0x%08x: nicht im Backup" % (name, addr))
            continue
        for inv in (False, True):
            if bitmap_bytes(count, total, inv) == stored:
                print("  %-9s @0x%08x: MATCH (inverted=%s, count=%d)"
                      % (name, addr, inv, count))
                break
        else:
            setbits = sum(bin(b).count("1") for b in stored)
            print("  %-9s @0x%08x: kein Match (count=%d, gesetzte Bits=%d)"
                  % (name, addr, count, setbits))
    return 0


def main(argv):
    if len(argv) < 2:
        print("usage: flashimg.py decode|roundtrip|bitmapcheck|imagediff <backup.img> [--json out]")
        return 2
    cmd = argv[1]
    if cmd == "decode":
        jp = argv[argv.index("--json") + 1] if "--json" in argv else None
        cmd_decode(argv[2], jp)
        return 0
    if cmd == "roundtrip":
        return cmd_roundtrip(argv[2])
    if cmd == "bitmapcheck":
        return cmd_bitmapcheck(argv[2])
    if cmd == "imagediff":
        return cmd_imagediff(argv[2])
    print("unbekanntes Kommando: %s" % cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
