#!/usr/bin/env python3
"""settings.py — Decoder/Encoder fuer die Settings-Region 0x03500000+0x2600.

Region-Onboarding 1 (v0.34.0): OptionalSettings Main/Ext, APRS-Config,
APRS-Receive-Filter, GPS-Info-Text, GPS-Roaming (Zonenautomatik),
APRS-Beacon-Namen, ZoneA/B-Tabellen + DTMF-Liste (opaker Passthrough).

Layout-Quellen:
  - Empirisch verifiziert gegen Geraete-Backup 2026-12-11_034340 (HW)
  - cps-studio-ref (at-d890uv/settingsFields.ts, aprs.md, constants.ts) —
    Offsets decken sich 1:1 mit den HW-Bytes (z. B. Manual-TX 40 @+0x100a,
    VFO-A-Sentinel 0x0fa0 @+0x1040, TG 5057 BCD-hex @+0x1052)

Roundtrip-Garantie: encode() overlayt die typisierten Felder auf die
Roh-Templates — unbekannte Bytes werden nie neu erzeugt, nur durchgereicht.
"""

import struct

SETTINGS_BASE = 0x03500000
SETTINGS_LEN = 0x2600

# Block-Offsets innerhalb des Segments
MAIN_OFF, MAIN_LEN = 0x0000, 0x200
ZONEA_OFF, ZONEB_OFF, ZONEAB_LEN = 0x0400, 0x0600, 0x200
DTMF_OFF, DTMF_LEN = 0x0800, 0x100
EXT_OFF, EXT_LEN = 0x0900, 0x60
EXT_TAIL_OFF, EXT_TAIL_LEN = 0x0960, 0xA0
APRS_OFF, APRS_LEN = 0x1000, 0x260
GPSINFO_OFF, GPSINFO_LEN = 0x1280, 0x42
FILTERS_OFF, FILTERS_LEN = 0x1300, 0x100
GPSROAM_OFF = 0x2000
GPSROAM_COUNT, GPSROAM_SIZE = 32, 0x20
BEACON_OFF = 0x2400
BEACON_COUNT, BEACON_SIZE = 8, 0x22

POWER_ON_LINE_BYTES = 0x20
PASSWORD_DIGITS = 8

# Felder, die Geraete-Zustand (nicht Settings) halten — niemals patchen
# (Quelle: cps-studio-ref AT_D890_NEVER_PATCH_MAIN_OFFSETS)
NEVER_PATCH_MAIN_OFFSETS = frozenset(
    [0x15, 0x16, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x2C, 0x4E, 0x6F, 0x70, 0xDB,
     0x13E, 0x13F, 0x140, 0x14E, 0x14F, 0x150])

# (name, offset, kind[, mask]) — kind: bool/anynz (boolean), u8 (option/int),
# text (UTF-16LE im Ext), password (ASCII-Digits im Ext)
FIELD_LAYOUT = [
    # Call display
    ("callDisplayMode", 0xAF, "u8"), ("callSignColour", 0xBC, "u8"),
    ("lastCaller", 0x4D, "u8"), ("aliasDisplayPriority", 0xED, "u8"),
    ("aliasTxFormat", 0xEE, "u8"), ("showCurrentContact", 0xB9, "bool"),
    ("channelNumberStyle", 0xB8, "u8"),
    ("showChannelType", 0x110, "bool", 0x01), ("showTimeSlot", 0x110, "bool", 0x02),
    ("showColourCode", 0x110, "bool", 0x04),
    # Start-up
    ("powerOnScreen", 0x06, "u8"), ("startupTone", 0x39, "anynz"),
    ("powerOnVolumeType", 0x155, "u8"), ("powerOnVolumeLevel", 0x156, "u8"),
    # Volume und Audio
    ("volumeBar", 0x47, "anynz"), ("maxVolume", 0x3B, "u8"),
    ("maxHeadphoneVolume", 0x52, "u8"), ("audioProfile", 0x57, "u8"),
    ("rxNoiseReduction", 0x148, "u8"), ("txNoiseReduction", 0x149, "u8"),
    ("rxDrc", 0x147, "u8"), ("dmrMicGain", 0x0F, "u8"),
    ("analogueMicGain", 0x113, "u8"),
    # Toene
    ("keyTone", 0x00, "anynz"), ("talkPermitTone", 0x31, "u8"),
    ("callResetTone", 0x32, "u8"), ("digitalIdleTone", 0x36, "u8"),
    ("analogueIdleTone", 0x111, "u8"), ("smsAlert", 0x29, "u8"),
    ("callAlert", 0x2F, "u8"),
    # Display
    ("displayMode", 0x01, "u8"), ("backlightLevel", 0x26, "u8"),
    ("backlightTimeout", 0x27, "u8"), ("menuExitTime", 0x37, "u8"),
    ("standbyTextColour", 0xC0, "u8"), ("channelNameColourA", 0xE3, "u8"),
    ("channelNameColourB", 0x109, "u8"), ("zoneNameColourA", 0x10D, "u8"),
    ("zoneNameColourB", 0x10E, "u8"), ("standbyBackground", 0xC1, "u8"),
    ("nightMode", 0x14D, "u8"), ("clockOnStandby", 0x51, "anynz"),
    ("dateFormat", 0x112, "u8"), ("timeZone", 0x30, "u8"),
    # Tasten (kurz +0x10..0x14, lang +0x41..0x45)
    ("keyShortPF1", 0x10, "u8"), ("keyShortPF2", 0x11, "u8"),
    ("keyShortPF3", 0x12, "u8"), ("keyShortP1", 0x13, "u8"),
    ("keyShortP2", 0x14, "u8"), ("keyLongPF1", 0x41, "u8"),
    ("keyLongPF2", 0x42, "u8"), ("keyLongPF3", 0x43, "u8"),
    ("keyLongP1", 0x44, "u8"), ("keyLongP2", 0x45, "u8"),
    ("longPressTime", 0x46, "u8"),
    # Power und Timer
    ("autoPowerOff", 0x03, "u8"), ("autoPowerOffType", 0x10F, "u8"),
    ("txTimeout", 0x04, "u8"), ("txTimeoutPreAlert", 0x10B, "anynz"),
    ("powerSave", 0x0B, "u8"),
    # DMR
    ("groupCallHangTime", 0x19, "u8"), ("privateCallHangTime", 0x1A, "u8"),
    ("manualDialGroupHangTime", 0x107, "u8"),
    ("manualDialPrivateHangTime", 0x108, "u8"), ("analogueCallHold", 0x50, "u8"),
    ("txPreamble", 0x1C, "u8"), ("voiceHeaderRepeats", 0x1B, "u8"),
    ("smsFormat", 0xC3, "u8"), ("missedCallFilterOwnId", 0x38, "u8"),
    # Advanced
    ("language", 0x05, "u8"), ("powerOnPasswordEnabled", 0x07, "anynz"),
    ("professionalMode", 0x34, "u8"), ("repeaterMode", 0x143, "u8"),
    ("acceptRemoteKill", 0x3C, "u8"), ("acceptRemoteMonitor", 0x3E, "u8"),
    ("answerGpsRequests", 0x3F, "u8"), ("encryptionType", 0x10A, "u8"),
    ("autoRepeaterA", 0x48, "u8"), ("autoRepeaterB", 0xD4, "u8"),
]

# APRS-Report-Channel-Sentinels (u16 LE, 0-basiger Kanalindex sonst)
APRS_SENTINELS = {0x0FA0: "VFO-A", 0x0FA1: "VFO-B", 0x0FA2: "Current", 0xFFFF: "none"}


def _wide_decode(b):
    """UTF-16LE bis NUL; nicht-druckbare Zeichen -> None."""
    out = []
    for i in range(0, len(b) - 1, 2):
        c = b[i] | (b[i + 1] << 8)
        if c == 0:
            break
        if not (0x20 <= c <= 0x7E):
            return None
        out.append(chr(c))
    return "".join(out)


def _wide_encode(text, size):
    """Frisches NUL-gepolstertes UTF-16LE-Feld (fuer Writes ohne Template)."""
    out = bytearray(size)
    for i, ch in enumerate(text[: size // 2]):
        out[i * 2] = ord(ch) & 0xFF
    return bytes(out)


def _bcd_hex_u32_decode(b4):
    """BCD-as-hex u32 (BE): Dezimalziffern als Nibbles — 00 00 50 57 -> 5057."""
    return int(b4.hex())


def _bcd_hex_u32_encode(v):
    return bytes.fromhex("%08d" % v)


def _overlay_wide(raw, text):
    """Text (UTF-16LE) auf Rohbytes overlayn: nur belegte Zeichen + NUL-
    Terminator werden geschrieben, der Rest des Fensters bleibt unveraendert
    (Padding kann FF oder 00 sein — Passthrough garantiert Roundtrip)."""
    out = bytearray(raw)
    if not text:
        return bytes(out)
    n = min(len(text), len(raw) // 2)
    for i in range(n):
        out[i * 2] = ord(text[i]) & 0xFF
        out[i * 2 + 1] = 0
    if n * 2 + 1 < len(raw):
        out[n * 2] = 0
        out[n * 2 + 1] = 0
    return bytes(out)


def decode_settings(seg):
    """Segmentbytes (0x2600) -> typisiertes Modell + Rohbloecke."""
    if len(seg) != SETTINGS_LEN:
        raise ValueError("Settings-Segment muss 0x%x Bytes haben" % SETTINGS_LEN)
    main = seg[MAIN_OFF:MAIN_OFF + MAIN_LEN]
    ext = seg[EXT_OFF:EXT_OFF + EXT_LEN]

    fields = {}
    for entry in FIELD_LAYOUT:
        name, off, kind = entry[0], entry[1], entry[2]
        mask = entry[3] if len(entry) > 3 else None
        if off in NEVER_PATCH_MAIN_OFFSETS:
            raise ValueError("Feld %s auf Never-Patch-Offset 0x%02x" % (name, off))
        raw = main[off]
        if kind == "bool":
            fields[name] = bool(raw & mask) if mask is not None else raw != 0
        elif kind == "anynz":
            fields[name] = raw != 0
        else:
            fields[name] = raw

    aprs_blk = seg[APRS_OFF:APRS_OFF + APRS_LEN]
    aprs = {
        "manual_tx_interval": aprs_blk[0x0A],
        "auto_tx_code": aprs_blk[0x0B],          # wire: (k+3)*15 s, 0=aus
        "auto_tx_seconds": (aprs_blk[0x0B] + 3) * 15 if aprs_blk[0x0B] else 0,
        "support_roaming": aprs_blk[0x0C],
        "fixed_location_beacon": aprs_blk[0x0D],
        "fix_lat_deg": aprs_blk[0x0E], "fix_lat_min": aprs_blk[0x0F],
        "fix_lat_mark": aprs_blk[0x10], "fix_lat_ns": aprs_blk[0x11],
        "fix_lon_deg": aprs_blk[0x12], "fix_lon_min": aprs_blk[0x13],
        "fix_lon_mark": aprs_blk[0x14], "fix_lon_ew": aprs_blk[0x15],
        "slots": [],
        "sending_text": _wide_decode(aprs_blk[0x200:0x200 + POWER_ON_LINE_BYTES]),
    }
    for i in range(8):
        ch = struct.unpack_from("<H", aprs_blk, 0x40 + i * 2)[0]
        aprs["slots"].append({
            "channel": ch, "channel_name": APRS_SENTINELS.get(ch),
            "tg": _bcd_hex_u32_decode(aprs_blk[0x50 + i * 4:0x54 + i * 4]),
            "call_type": aprs_blk[0x70 + i], "timeslot": aprs_blk[0x79 + i],
        })

    filters = []
    for i in range(32):
        rec = seg[FILTERS_OFF + i * 8: FILTERS_OFF + i * 8 + 8]
        call = rec[1:7].split(b"\0")[0]
        filters.append({"enabled": rec[0],
                        "callsign": call.decode("ascii", "replace"),
                        "ssid": rec[7]})

    gps_roam = []
    for i in range(GPSROAM_COUNT):
        r = seg[GPSROAM_OFF + i * GPSROAM_SIZE: GPSROAM_OFF + (i + 1) * GPSROAM_SIZE]
        gps_roam.append({
            "on": r[0], "zone": r[1],
            "lat_deg": r[2], "lat_min": r[3], "lat_min2": r[4], "lat_ns": r[5],
            "lon_deg": r[6], "lon_min": r[7], "lon_min2": r[8], "lon_ew": r[9],
            "radius_m": struct.unpack_from("<H", r, 12)[0],
        })

    beacons = [_wide_decode(seg[BEACON_OFF + i * BEACON_SIZE:
                                BEACON_OFF + (i + 1) * BEACON_SIZE])
               for i in range(BEACON_COUNT)]

    return {
        "fields": fields,
        "power_on_line1": _wide_decode(ext[0x00:0x20]),
        "power_on_line2": _wide_decode(ext[0x20:0x40]),
        "password_digits": ext[0x40:0x48].split(b"\0")[0].decode("ascii", "replace"),
        "aprs": aprs,
        "filters": filters,
        "gps_info_text": _wide_decode(seg[GPSINFO_OFF:GPSINFO_OFF + GPSINFO_LEN]),
        "gps_roam": gps_roam,
        "beacon_names": beacons,
        # Opake Bloecke (Passthrough, unveraendert)
        "raw_main": main,
        "raw_ext": ext,
        "raw_zonea": seg[ZONEA_OFF:ZONEA_OFF + ZONEAB_LEN],
        "raw_zoneb": seg[ZONEB_OFF:ZONEB_OFF + ZONEAB_LEN],
        "raw_dtmf": seg[DTMF_OFF:DTMF_OFF + DTMF_LEN],
        "raw_ext_tail": seg[EXT_TAIL_OFF:EXT_TAIL_OFF + EXT_TAIL_LEN],
        "raw_aprs": aprs_blk,
        "raw_gpsinfo": seg[GPSINFO_OFF:GPSINFO_OFF + GPSINFO_LEN],
        "raw_filters": seg[FILTERS_OFF:FILTERS_OFF + FILTERS_LEN],
        "raw_gpsroam": seg[GPSROAM_OFF:GPSROAM_OFF + GPSROAM_COUNT * GPSROAM_SIZE],
        "raw_beacons": seg[BEACON_OFF:BEACON_OFF + BEACON_COUNT * BEACON_SIZE],
        "_seg": bytes(seg),
    }


def encode_settings(model):
    """Modell -> Segmentbytes. Felder werden auf die Roh-Templates overlayt."""
    seg = bytearray(model["_seg"])
    main = bytearray(model["raw_main"])
    ext = bytearray(model["raw_ext"])

    for entry in FIELD_LAYOUT:
        name, off, kind = entry[0], entry[1], entry[2]
        mask = entry[3] if len(entry) > 3 else None
        v = model["fields"][name]
        if kind == "bool":
            if mask is not None:
                main[off] = (main[off] & ~mask) | (mask if v else 0)
            else:
                main[off] = 1 if v else 0
        elif kind == "anynz":
            main[off] = 1 if v else 0
        else:
            if not (0 <= int(v) <= 255):
                raise ValueError("Feld %s ausserhalb u8: %r" % (name, v))
            main[off] = int(v)

    ext[0x00:0x20] = _overlay_wide(ext[0x00:0x20], model["power_on_line1"] or "")
    ext[0x20:0x40] = _overlay_wide(ext[0x20:0x40], model["power_on_line2"] or "")
    if model["password_digits"]:
        digits = model["password_digits"]
        if not digits.isdigit() or len(digits) > PASSWORD_DIGITS:
            raise ValueError("Passwort: nur bis zu 8 ASCII-Ziffern")
        pw = bytearray(ext[0x40:0x48])
        pw[:len(digits)] = digits.encode("ascii")
        if len(digits) < PASSWORD_DIGITS:
            pw[len(digits)] = 0
        ext[0x40:0x48] = pw

    aprs = bytearray(model["raw_aprs"])
    a = model["aprs"]
    aprs[0x0A] = a["manual_tx_interval"] & 0xFF
    aprs[0x0B] = a["auto_tx_code"] & 0xFF
    aprs[0x0C] = a["support_roaming"] & 0xFF
    aprs[0x0D] = a["fixed_location_beacon"] & 0xFF
    aprs[0x0E], aprs[0x0F], aprs[0x10], aprs[0x11] = (
        a["fix_lat_deg"] & 0xFF, a["fix_lat_min"] & 0xFF,
        a["fix_lat_mark"] & 0xFF, a["fix_lat_ns"] & 0xFF)
    aprs[0x12], aprs[0x13], aprs[0x14], aprs[0x15] = (
        a["fix_lon_deg"] & 0xFF, a["fix_lon_min"] & 0xFF,
        a["fix_lon_mark"] & 0xFF, a["fix_lon_ew"] & 0xFF)
    for i, s in enumerate(a["slots"]):
        struct.pack_into("<H", aprs, 0x40 + i * 2, s["channel"] & 0xFFFF)
        aprs[0x50 + i * 4:0x54 + i * 4] = _bcd_hex_u32_encode(s["tg"])
        aprs[0x70 + i] = s["call_type"] & 0xFF
        aprs[0x79 + i] = s["timeslot"] & 0xFF
    aprs[0x200:0x200 + POWER_ON_LINE_BYTES] = _overlay_wide(
        aprs[0x200:0x200 + POWER_ON_LINE_BYTES], a["sending_text"] or "")

    flt = bytearray(model["raw_filters"])
    for i, f in enumerate(model["filters"]):
        rec = bytearray(flt[i * 8:(i + 1) * 8])
        rec[0] = f["enabled"] & 0xFF
        call = f["callsign"].encode("ascii", "replace")[:6]
        rec[1:1 + len(call)] = call
        if len(call) < 6:
            rec[1 + len(call)] = 0
        rec[7] = f["ssid"] & 0xFF
        flt[i * 8:(i + 1) * 8] = rec

    roam = bytearray(model["raw_gpsroam"])
    for i, g in enumerate(model["gps_roam"]):
        rec = bytearray(roam[i * GPSROAM_SIZE:(i + 1) * GPSROAM_SIZE])
        rec[0], rec[1] = g["on"] & 0xFF, g["zone"] & 0xFF
        rec[2], rec[3], rec[4], rec[5] = (g["lat_deg"] & 0xFF, g["lat_min"] & 0xFF,
                                         g["lat_min2"] & 0xFF, g["lat_ns"] & 0xFF)
        rec[6], rec[7], rec[8], rec[9] = (g["lon_deg"] & 0xFF, g["lon_min"] & 0xFF,
                                         g["lon_min2"] & 0xFF, g["lon_ew"] & 0xFF)
        struct.pack_into("<H", rec, 12, g["radius_m"] & 0xFFFF)
        roam[i * GPSROAM_SIZE:(i + 1) * GPSROAM_SIZE] = rec

    bc = bytearray(model["raw_beacons"])
    for i, name in enumerate(model["beacon_names"]):
        bc[i * BEACON_SIZE:(i + 1) * BEACON_SIZE] = _overlay_wide(
            bc[i * BEACON_SIZE:(i + 1) * BEACON_SIZE], name or "")

    gpsinfo = bytearray(model["raw_gpsinfo"])
    gpsinfo[:] = _overlay_wide(gpsinfo, model["gps_info_text"] or "")

    seg[MAIN_OFF:MAIN_OFF + MAIN_LEN] = main
    seg[EXT_OFF:EXT_OFF + EXT_LEN] = ext
    seg[ZONEA_OFF:ZONEA_OFF + ZONEAB_LEN] = model["raw_zonea"]
    seg[ZONEB_OFF:ZONEB_OFF + ZONEAB_LEN] = model["raw_zoneb"]
    seg[DTMF_OFF:DTMF_OFF + DTMF_LEN] = model["raw_dtmf"]
    seg[EXT_TAIL_OFF:EXT_TAIL_OFF + EXT_TAIL_LEN] = model["raw_ext_tail"]
    seg[APRS_OFF:APRS_OFF + APRS_LEN] = aprs
    seg[GPSINFO_OFF:GPSINFO_OFF + GPSINFO_LEN] = gpsinfo
    seg[FILTERS_OFF:FILTERS_OFF + FILTERS_LEN] = flt
    seg[GPSROAM_OFF:GPSROAM_OFF + GPSROAM_COUNT * GPSROAM_SIZE] = roam
    seg[BEACON_OFF:BEACON_OFF + BEACON_COUNT * BEACON_SIZE] = bc
    return bytes(seg)


# ------------------------------------------------------------- Write-enable
class SettingsGuardError(Exception):
    pass


def _allowed_write_offsets():
    """Menge aller segment-relativen Offsets, die Settings-Writes
    veraendern duerfen: typisierte Main-Felder, Power-On-Lines + Passwort,
    modellierte APRS-Felder, komplette Filter/GPS-Roaming/Beacon-Bloecke.
    NICHT enthalten: ZoneA/B-Tabellen (gehoeren zum Codeplug-Write),
    DTMF-Liste, Never-Patch-State-Bytes, alle unmodellierten APRS-Bytes."""
    allowed = set()
    for entry in FIELD_LAYOUT:
        off = entry[1]
        if off in NEVER_PATCH_MAIN_OFFSETS:
            raise SettingsGuardError("Feldlayout beruehrt Never-Patch 0x%02x" % off)
        allowed.add(MAIN_OFF + off)
    allowed.update(range(EXT_OFF, EXT_OFF + 0x48))          # Lines + Passwort
    # APRS modelliert: Header-Felder + Slot-Tabelle + Sending-Text
    allowed.update(APRS_OFF + i for i in range(0x0A, 0x16))
    for i in range(8):
        allowed.update(APRS_OFF + 0x40 + i * 2 + j for j in range(2))
        allowed.update(APRS_OFF + 0x50 + i * 4 + j for j in range(4))
        allowed.add(APRS_OFF + 0x70 + i)
        allowed.add(APRS_OFF + 0x79 + i)
    allowed.update(APRS_OFF + 0x200 + i for i in range(POWER_ON_LINE_BYTES))
    allowed.update(range(FILTERS_OFF, FILTERS_OFF + FILTERS_LEN))
    allowed.update(range(GPSROAM_OFF, GPSROAM_OFF + GPSROAM_COUNT * GPSROAM_SIZE))
    allowed.update(range(BEACON_OFF, BEACON_OFF + BEACON_COUNT * BEACON_SIZE))
    return allowed


ALLOWED_WRITE_OFFSETS = frozenset(_allowed_write_offsets())


def assert_settings_write_permitted(orig_seg, new_seg):
    """Hard-Guard als Code: die Differenz zwischen frisch gelesenem und
    neuem Segment darf ausschliesslich in ALLOWED_WRITE_OFFSETS liegen.
    Deckt Never-Patch-State, ZoneA/B und unmodellierte APRS-Bytes ab —
    unabhaengig davon, wie der Encoder sie erzeugt haette."""
    if len(orig_seg) != SETTINGS_LEN or len(new_seg) != SETTINGS_LEN:
        raise SettingsGuardError("Segment-Laenge falsch")
    bad = [i for i in range(SETTINGS_LEN) if orig_seg[i] != new_seg[i]
           and i not in ALLOWED_WRITE_OFFSETS]
    if bad:
        raise SettingsGuardError(
            "Settings-Write ausserhalb erlaubter Offsets, z. B. +0x%04x" % bad[0])
    return True


def apply_overrides(model, overrides):
    """Flache Overrides auf das Modell anwenden. Schluessel:
    Feldname (Main), 'line1'/'line2', 'password', 'aprs.manual_tx_interval',
    'aprs.slot<N>.<field>', 'aprs.sending_text', 'gpsroam<N>.<field>',
    'filter<N>.<field>', 'beacon<N>'.

    Passwort-Paarregel (wie cps-studio): Enable-Byte und Digits werden nur
    gemeinsam geschrieben — nie ein aktives Prompt ohne tipbbare Digits."""
    pw_en = "powerOnPasswordEnabled" in overrides
    pw_dg = "password" in overrides
    if pw_en != pw_dg:
        raise SettingsGuardError(
            "powerOnPasswordEnabled und password nur gemeinsam schreibbar")
    if pw_en:
        en, dg = overrides["powerOnPasswordEnabled"], overrides["password"]
        if en and not dg:
            raise SettingsGuardError("Passwort an braucht 1-8 Ziffern")
        if not en and dg:
            raise SettingsGuardError("Passwort aus loescht die Digits")
    for key, v in overrides.items():
        if key in ("line1", "line2"):
            model["power_on_" + key] = str(v)
        elif key == "password":
            model["password_digits"] = str(v)
        elif key.startswith("aprs.slot"):
            _, rest = key.split(".", 1)
            slotnum, fld = rest.split(".")
            idx = int(slotnum[len("slot"):]) - 1
            if not (0 <= idx < 8):
                raise SettingsGuardError("APRS-Slot ausserhalb 1-8")
            model["aprs"]["slots"][idx][fld] = v
        elif key.startswith("aprs."):
            model["aprs"][key[5:]] = v
        elif key.startswith("gpsroam"):
            _, rest = key.split(".", 1)
            idx, fld = rest.split(".")
            model["gps_roam"][int(idx) - 1][fld] = v
        elif key.startswith("filter"):
            _, rest = key.split(".", 1)
            idx, fld = rest.split(".")
            model["filters"][int(idx) - 1][fld] = v
        elif key.startswith("beacon"):
            model["beacon_names"][int(key[6:]) - 1] = str(v)
        elif key == "powerOnPasswordEnabled":
            model["fields"][key] = bool(v)
        elif key in model["fields"]:
            kind = next(e[2] for e in FIELD_LAYOUT if e[0] == key)
            model["fields"][key] = bool(v) if kind in ("bool", "anynz") else int(v)
        else:
            raise SettingsGuardError("unbekanntes Override: %s" % key)
    return model


def build_settings_writes(model):
    """Modell -> [(addr, bytes)] — eine Region: das komplette Segment.
    diff_filter/plan_unit_writes reduzieren das auf die geaenderten
    16B-Bloecke; unveraenderte Bytes sind per Overlay-Konstruktion
    identisch zum frisch gelesenen Inhalt."""
    return [(SETTINGS_BASE, encode_settings(model))]


# ------------------------------------------------------------------- CLI
def cmd_decode(path):
    from flashimg import Image
    img = Image(path)
    seg = img.read(SETTINGS_BASE, SETTINGS_LEN)
    if seg is None:
        print("Settings-Segment nicht im Image")
        return 1
    m = decode_settings(seg)
    print("Power-On: %r / %r — Passwort %s (%d Ziffern)"
          % (m["power_on_line1"], m["power_on_line2"],
             "aktiv" if m["fields"]["powerOnPasswordEnabled"] else "aus",
             len(m["password_digits"])))
    a = m["aprs"]
    print("APRS: manual-tx %ds, auto-tx %ds, fixed-beacon slot %d"
          % (a["manual_tx_interval"], a["auto_tx_seconds"],
             a["fixed_location_beacon"]))
    print("  Fix-Position: %d°%02d.%02d'%s  %d°%02d.%02d'%s"
          % (a["fix_lat_deg"], a["fix_lat_min"], a["fix_lat_mark"],
             "S" if a["fix_lat_ns"] else "N",
             a["fix_lon_deg"], a["fix_lon_min"], a["fix_lon_mark"],
             "W" if a["fix_lon_ew"] else "E"))
    print("  Sending-Text: %r" % a["sending_text"])
    for i, s in enumerate(a["slots"]):
        print("  Slot %d: %s ch=%s tg=%d calltype=%d ts=%d"
              % (i + 1, s["channel_name"] or "Kanal", s["channel"],
                 s["tg"], s["call_type"], s["timeslot"]))
    nf = sum(1 for f in m["filters"] if f["enabled"])
    print("Receive-Filter: %d von 32 aktiv" % nf)
    act = [g for g in m["gps_roam"] if g["on"]]
    print("GPS-Roaming: %d von 32 Zonen aktiv" % len(act))
    for g in act[:4]:
        print("  Zone %d: %d°%02d'%s %d°%02d'%s r=%dm"
              % (g["zone"], g["lat_deg"], g["lat_min"],
                 "S" if g["lat_ns"] else "N", g["lon_deg"], g["lon_min"],
                 "W" if g["lon_ew"] else "E", g["radius_m"]))
    print("GPS-Info-Text: %r" % m["gps_info_text"])
    nb = [b for b in m["beacon_names"] if b]
    print("Beacon-Namen: %s" % (nb if nb else "keine"))
    return 0


def main(argv):
    import sys
    if len(argv) < 3 or argv[1] != "decode":
        print("usage: settings.py decode <backup.img>")
        return 2
    return cmd_decode(argv[2])


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv))
