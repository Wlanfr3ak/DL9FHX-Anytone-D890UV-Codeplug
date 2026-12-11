#!/usr/bin/env python3
"""Offline-Selbsttest fuer anytone_proto.py — Mock-Serial, keine Hardware noetig.

Prueft: PROGRAM-Handshake, Identify, Read-Frame-Aufbau + Checksumme,
Write-Frame + Sektor-Tail-Guard, Bitmap-Dekodierung (inkl. invertierter
Kontakt-Bitmap), Segmentplan, Image-Roundtrip.

  python tools/test_anytone_proto.py
"""

import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anytone_proto as ap


class MockSerial:
    """Simuliert das Geraet: PROGRAM/identify/read/write/END."""

    def __init__(self):
        self.memory = {}
        self.written = []
        self.inbuf = bytearray()
        self.is_open = True

    # serial-API ------------------------------------------------------
    def reset_input_buffer(self):
        pass

    def write(self, data):
        if data == b"PROGRAM":
            self.inbuf += b"QX\x06"
        elif data == b"\x02":
            self.inbuf += (b"I" + b"D890UV\0" + bytes([0x00])
                           + b"V100\0\0" + b"\x06")
        elif data == b"END":
            self.inbuf += b"\x06"
        elif data[:1] == b"R":
            addr = struct.unpack(">I", data[1:5])[0]
            payload = bytes(self.memory.get(addr + i, 0xFF)
                            for i in range(16))
            resp = bytearray(b"W" + struct.pack(">I", addr) + b"\x10"
                             + payload)
            resp.append(sum(resp[1:22]) % 256)
            resp.append(0x06)
            self.inbuf += resp
        elif data[:1] == b"W":
            addr = struct.unpack(">I", data[1:5])[0]
            assert sum(data[1:22]) % 256 == data[22], "Host-Checksum falsch"
            assert data[23] == 0x06
            self.written.append((addr, bytes(data[6:22])))
            self.inbuf += b"\x06"
        else:
            raise AssertionError("unbekanntes Kommando %r" % data)
        return len(data)

    def flush(self):
        pass

    def read(self, n):
        out = bytes(self.inbuf[:n])
        del self.inbuf[:n]
        return out

    def close(self):
        self.is_open = False


def make_dev():
    dev = ap.D890UV.__new__(ap.D890UV)
    dev.ser = MockSerial()
    dev.port_name = "MOCK"
    dev._enter_program()
    dev._identify()
    return dev


def main():
    fails = 0

    def check(name, ok):
        nonlocal fails
        print(("PASS" if ok else "FAIL"), name)
        if not ok:
            fails += 1

    # 1. Handshake + Identify
    dev = make_dev()
    check("identify model", dev.info["model"] == "D890UV")
    check("identify version", dev.info["version"] == "V100")

    # 1b. Firmware-Guard: V100 ok, unbekannt verweigert, --force uebersteuert
    ap.fw_guard(dev)
    check("fw_guard V100 pass", True)
    dev.info["version"] = "V999"
    try:
        ap.fw_guard(dev)
        check("fw_guard unbekannt verweigert", False)
    except ap.ProtoError as e:
        check("fw_guard unbekannt verweigert", "VERWEIGERT" in str(e))
    ap.fw_guard(dev, force=True)
    check("fw_guard --force", True)
    dev.info["version"] = "V100"

    # 2. Read: bekannte Bytes zurueck
    for i in range(16):
        dev.ser.memory[0x03500000 + i] = i * 3
    blk = dev.read_block(0x03500000)
    check("read_block payload", blk == bytes(i * 3 for i in range(16)))

    # 3. Checksummen-Manipulation wird erkannt
    dev2 = make_dev()
    orig_read = dev2.ser.read
    def poisoned(n, orig=orig_read, first=[True]):
        out = orig(n)
        if first[0] and len(out) == 24:
            out = out[:22] + bytes([out[22] ^ 0xFF]) + out[23:]
            first[0] = False
        return out
    dev2.ser.read = poisoned
    try:
        dev2.read_block(0x03500010)
        check("checksum erkannt", False)
    except ap.ProtoError as e:
        check("checksum erkannt", "Checksumme" in str(e))

    # 4. Write: Frame-Format + ACK (MockSerial asserted Format intern)
    dev.write_block(0x03500000, bytes(range(16)))
    check("write_block ack", dev.ser.written[-1][0] == 0x03500000)

    # 5. Sektor-Tail-Guard
    for tail in (0x3FBF0, 0x3FFF0):
        try:
            dev.write_block(0x03500000 - (0x03500000 % 0x40000) + tail,
                            bytes(16))
            check("guard %05x" % tail, False)
        except ap.ProtoError as e:
            check("guard %05x" % tail, "VERWEIGERT" in str(e))
    # normaler Block am Unit-Anfang geht
    dev.write_block(0x03400000, bytes(16))
    check("guard laesst normalen Block", True)

    # 6. Bitmap-Dekodierung: normal + invertiert
    buf = bytes([0b00000101]) + bytes(10)
    bits = ap.D890UV.bitmap_bits(buf, 8, inverted=False)
    check("bitmap normal", bits[0] and bits[2] and not bits[1])
    ibits = ap.D890UV.bitmap_bits(buf, 8, inverted=True)
    check("bitmap invertiert", not ibits[0] and ibits[1] and not ibits[2])

    # 7. Segmentplan: 3 Kanaele, 1 Kontakt, 1 Zone, 1 Scanlist, 1 Gruppe
    dev3 = make_dev()
    def set_region(addr, data):
        for i, b in enumerate(data):
            dev3.ser.memory[addr + i] = b
    chmap = bytearray(512); chmap[0] = 0b00000111
    set_region(0x03482A00, chmap)
    cmap = bytearray([0xFF] * 1264); cmap[0] = 0xFE   # Bit0=0 -> belegt (inv)
    set_region(0x03980000, cmap)
    zmap = bytearray(32); zmap[0] = 0x01
    set_region(0x03482C00, zmap)
    smap = bytearray(32); smap[0] = 0x01
    set_region(0x03482C60, smap)
    gmap = bytearray(32); gmap[0] = 0x01
    set_region(0x03701510, gmap)
    segs, bm = ap.build_segment_plan(dev3)
    kinds = [d for _, _, d in segs]
    check("plan: 3 kanaele", sum(1 for k in kinds if k.startswith("channel[")) == 3)
    check("plan: 1 kontaktbank", any("contacts bank 0" in k for k in kinds))
    check("plan: contactIdTable", any("contactIdTable" in k for k in kinds))
    check("plan: zone + scan + group",
          any("zonech[0]" == k for k in kinds)
          and any("scanlist[0]" == k for k in kinds)
          and any("grouplist[0]" == k for k in kinds))
    check("plan: sortiert", all(segs[i][0] <= segs[i + 1][0]
                                for i in range(len(segs) - 1)))
    check("plan: aligned", all(a % 16 == 0 and s % 16 == 0
                               for a, s, _ in segs))

    # 8. Image-Roundtrip
    import tempfile, hashlib
    manifest = {"created": "t", "model": "D890UV", "version": "1.04",
                "bands": 0, "segments": [
                    {"addr": 0x03500000, "size": 32, "desc": "x",
                     "sha256": hashlib.sha256(bytes(range(32))).hexdigest()[:16]}]}
    import json
    js = json.dumps(manifest).encode()
    img = ap.MAGIC + struct.pack("<I", len(js)) + js + bytes(range(32))
    with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as f:
        f.write(img); path = f.name
    m2, segs2 = ap.load_image(path)
    os.unlink(path)
    check("image roundtrip", segs2[0][0] == 0x03500000
          and segs2[0][1] == bytes(range(32)))

    # 9. restore dry-run ueberspringt exakt die Tail-Bloecke
    dev4 = make_dev()
    imgsegs = []
    payload = bytearray()
    import json as _json, hashlib as _h
    unit0 = 0x03400000
    data = bytes(0x40000)
    for off in range(0, len(data), 16):
        pass
    man = {"created": "t", "model": "D890UV", "version": "1.04", "bands": 0,
           "segments": [{"addr": unit0, "size": len(data), "desc": "unit",
                         "sha256": _h.sha256(data).hexdigest()[:16]}]}
    js = _json.dumps(man).encode()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as f:
        f.write(ap.MAGIC + struct.pack("<I", len(js)) + js + data)
        path = f.name
    import io
    buf = io.StringIO()
    old = sys.stdout; sys.stdout = buf
    ap.restore(dev4, path, dry_run=True)
    sys.stdout = old
    os.unlink(path)
    out = buf.getvalue()
    check("restore dry-run tail-skip", "2 Sektor-Tail-Bloecke" in out)

    print()
    print("ERGEBNIS:", "ALLE PASS" if fails == 0 else "%d FAILS" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
