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
    """Simuliert das Geraet: PROGRAM/identify/read (variabel)/write/END."""

    corrupt_big_reads = False   # True -> grosse Read-Frames mit falscher Summe
    unstable_vital = False      # True -> Vital-Reads flackern (2. Read anders)

    def __init__(self):
        self.memory = {}
        self.written = []
        self.inbuf = bytearray()
        self.is_open = True
        self.read_count = 0
        self.vital_seen = set()
        # Stun/Kill-Flags in LocalInfo sind 0 (gesund)
        self.memory[0x04F80000] = 0
        self.memory[0x04F80001] = 0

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
            size = data[5]
            self.read_count += 1
            payload = bytes(self.memory.get(addr + i, 0xFF)
                            for i in range(size))
            vital_bulk = (0x04F00000 <= addr < 0x04F80000
                          or 0x04FC0000 <= addr < 0x05000000)
            if (self.unstable_vital and size > 16 and vital_bulk
                    and addr not in self.vital_seen):
                # erstes Lesen einer Bulk-Adresse verfaelscht, zweites nicht
                # -> der Pass-1/Pass-2-Vergleich in backup() muss anschlagen
                self.vital_seen.add(addr)
                payload = bytes([payload[0] ^ 0x01]) + payload[1:]
            resp = bytearray(b"W" + struct.pack(">I", addr) + bytes([size])
                             + payload)
            resp.append(sum(resp[1:size + 6]) % 256)
            if self.corrupt_big_reads and size > 16:
                resp[-1] ^= 0xFF   # Checksumme verderben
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


def make_dev(mock_cls=MockSerial):
    dev = ap.D890UV.__new__(ap.D890UV)
    dev.ser = mock_cls()
    dev.port_name = "MOCK"
    dev.read_size = ap.FRAME
    dev._enter_program()
    dev._identify()
    dev._negotiate_read_size()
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

    # 10. auto_backup: Datei mit Datumsname + valides Image
    import glob, re
    dev5 = make_dev()
    # Bitmaps nullen, sonst liest der Mock 4000 Kanaele
    for base, ln in ((0x03482A00, 512), (0x03980000, 1264),
                     (0x03482C00, 32), (0x03482C60, 32),
                     (0x03701510, 32)):
        for i in range(ln):
            dev5.ser.memory[base + i] = 0xFF if base == 0x03980000 else 0
    olddir = ap.BACKUP_DIR
    ap.BACKUP_DIR = tempfile.mkdtemp()
    try:
        p = ap.auto_backup(dev5, "pre-restore")
        base = os.path.basename(p)
        ok = bool(re.match(r"\d{4}-\d{2}-\d{2}_\d{6}_D890UV_V100_pre-restore\.img", base))
        check("auto_backup name", ok)
        m, s = ap.load_image(p)
        check("auto_backup valides image", m["model"] == "D890UV" and len(s) > 0)
    finally:
        ap.BACKUP_DIR = olddir

    # 11. verify_ranges: Match und Mismatch
    data16 = bytes(range(16))
    for i, b in enumerate(data16):
        dev5.ser.memory[0x03500000 + i] = b
    check("verify match", ap.verify_ranges(dev5, [(0x03500000, data16)]) == 0)
    wrong = bytes([x ^ 1 for x in data16])
    check("verify mismatch erkannt", ap.verify_ranges(dev5, [(0x03500000, wrong)]) == 1)

    # 12. diff_report
    segsA = [(0x1000, bytes([1, 2, 3]), "a")]
    segsB = [(0x1000, bytes([1, 9, 3]), "b")]
    import io as _io
    buf = _io.StringIO(); old = sys.stdout; sys.stdout = buf
    ndiff = ap.diff_report("A", segsA, "B", segsB)
    sys.stdout = old
    check("diff_report zaehlt", ndiff == 1)

    # 13. Read-Size-Negotiation: 0xf0 wenn mock gross kann, 0x10-Fallback sonst
    check("negotiate 0xf0", dev.read_size == ap.READ_SIZE_MAX)

    class SmallOnlyMock(MockSerial):
        corrupt_big_reads = True
    devs = make_dev(SmallOnlyMock)
    check("negotiate fallback 0x10", devs.read_size == ap.FRAME)
    # kleine Reads bleiben korrekt
    for i in range(16):
        devs.ser.memory[0x03500100 + i] = i
    blk = devs.read(0x03500100, 32)
    check("fallback read korrekt", blk[:16] == bytes(range(16)))

    # 13b. grosser variabler Read ueber Frame-Grenzen (nicht vielfaches von 0xf0)
    devv = make_dev()
    for i in range(64):
        devv.ser.memory[0x03500200 + i] = i & 0xFF
    rd = devv.read(0x03500200, 0x120)   # 0x120 = 288 = 1x0xf0 + 0x30
    check("variabler read 0x120", len(rd) == 0x120
          and rd[:64] == bytes(range(64)))

    # 14. restore: Vital-Segmente werden hart uebersprungen
    dev6 = make_dev()
    vd = bytes(0x20)
    nd = bytes(range(16))
    man = {"created": "t", "model": "D890UV", "version": "1.04", "bands": 0,
           "segments": [
               {"addr": 0x04F00000, "size": len(vd), "desc": "vital:vital-tune-a",
                "sha256": hashlib.sha256(vd).hexdigest()[:16]},
               {"addr": 0x03500000, "size": len(nd), "desc": "settings",
                "sha256": hashlib.sha256(nd).hexdigest()[:16]}]}
    js = json.dumps(man).encode()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as f:
        f.write(ap.MAGIC + struct.pack("<I", len(js)) + js + vd + nd)
        vpath = f.name
    buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
    wr = ap.restore(dev6, vpath, dry_run=True)
    sys.stdout = old
    os.unlink(vpath)
    out = buf.getvalue()
    check("restore vital-skip gemeldet", "Vital-Segmente uebersprungen" in out)
    check("restore vital: nur 1 range geschrieben", len(wr) == 1
          and wr[0][0] == 0x03500000)

    # 15. Vital-Doppelread: instabile Unit -> harter Fehler, kein Backup
    class UnstableMock(MockSerial):
        unstable_vital = True
    dev7 = make_dev(UnstableMock)
    for base, ln in ((0x03482A00, 512), (0x03980000, 1264),
                     (0x03482C00, 32), (0x03482C60, 32),
                     (0x03701510, 32)):
        for i in range(ln):
            dev7.ser.memory[base + i] = 0xFF if base == 0x03980000 else 0
    ap.BACKUP_DIR = tempfile.mkdtemp()
    try:
        buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
        err = None
        try:
            ap.backup(dev7, os.path.join(ap.BACKUP_DIR, "x.img"))
        except ap.ProtoError as e:
            err = e
        finally:
            sys.stdout = old
        check("vital instabil erkannt",
              err is not None and "instabil" in str(err))
    finally:
        ap.BACKUP_DIR = olddir

    # 16. Stun/Kill-Guard: Flag gesetzt -> StunKillError
    dev8 = make_dev()
    dev8.ser.memory[0x04F80000] = 1
    try:
        ap.stun_kill_guard(dev8)
        check("stun/kill erkannt", False)
    except ap.StunKillError as e:
        check("stun/kill erkannt", "Stun/Kill" in str(e))
    dev8.ser.memory[0x04F80000] = 0
    ap.stun_kill_guard(dev8)
    check("stun/kill gesund pass", True)

    # 17. CLI-Parsing: opts OHNE '--' (Regression — '--dry-run' in opts war
    # nie wahr und haette einen vermeintlichen Dry-Run REAL geschrieben)
    cmd, args, opts, port = ap.parse_cli(
        ["x", "restore", "img.img", "--dry-run", "--port=COM9"])
    check("cli cmd/args", cmd == "restore" and args == ["img.img"])
    check("cli dry-run erkannt", "dry-run" in opts)
    check("cli port", port == "COM9")
    cmd, args, opts, port = ap.parse_cli(["x", "write", "0x3500000", "f.bin",
                                          "--force"])
    check("cli force erkannt", "force" in opts and port is None)

    # 18. ID-Datenbank: BCD-Encoding (auf Geraet verifiziertes Format)
    check("bcd32 2622581", ap.bcd32(2622581) == bytes.fromhex("02622581"))
    check("bcd32 1", ap.bcd32(1) == bytes.fromhex("00000001"))

    # 19. IDC-Record: 6B-Header + sechs 00 00-terminierte Wide-Strings
    rec = ap.encode_idc_record((2622581, "DL9FHX", "Fabian", "Kiel",
                                "Schleswig-Holstein", "Germany", ""))
    check("idc header", rec[:6] == bytes((0, 0)) + bytes.fromhex("02622581"))
    # Komposition: name, city, callsign, state, country, remark — je
    # wide-string mit 00 00-terminator (aligned parse, nicht byte-split)
    exp = (ap._wide("Fabian", 16) + ap._wide("Kiel", 15)
           + ap._wide("DL9FHX", 8) + ap._wide("Schleswig-Holste", 16)
           + ap._wide("Germany", 16) + ap._wide("", 16))
    check("idc komposition", rec[6:] == exp)
    check("idc wide terminiert", ap._wide("Fabian", 16)
          == "Fabian".encode("utf-16-le") + b"\x00\x00")
    check("idc wide cap", ap._wide("DL9FHXEXTRA", 8).decode("utf-16-le")
          .rstrip("\x00") == "DL9FHXEX")
    check("idc wide leer", ap._wide("", 16) == b"\x00\x00")
    check("idc wide kein astral/control",
          ap._wide("AB\x01\U0001F600CD", 16).decode("utf-16-le")
          .rstrip("\x00") == "ABCD")

    # 20. Hop-Mapping
    check("hop block0", ap.hop_addr(0x07900000, 5, 0x30D40, 0x80000)
          == 0x07900005)
    check("hop block1", ap.hop_addr(0x07900000, 0x30D40, 0x30D40, 0x80000)
          == 0x07980000)
    check("hop block1+x", ap.hop_addr(0x07900000, 0x30D41, 0x30D40, 0x80000)
          == 0x07980001)

    # 21. pack_idc: Sortierung, Dedup, Padding, Meta-Endadresse
    rows = [(3000003, "C", "n3", "", "", "", ""),
            (1000001, "A", "n1", "", "", "", ""),
            (1000001, "A", "dup", "", "", "", ""),   # Duplikat -> raus
            (2000002, "B", "n2", "", "", "", "")]
    meta, order_lin, data_lin, chunks = ap.pack_idc(rows)
    cnt, end = struct.unpack("<II", meta[:8])
    check("idc pack count dedup", cnt == 3)
    keys = [struct.unpack("<I", order_lin[i * 8:i * 8 + 4])[0]
            for i in range(3)]
    check("idc order sortiert", keys == sorted(keys))
    check("idc order key=x2",
          keys[0] == struct.unpack(">I", ap.bcd32(1000001))[0] * 2)
    check("idc order 16-aligned", len(order_lin) % 16 == 0)
    # end = gehoppte physische Adresse hinter dem letzten Datenbyte
    check("idc meta end", end == ap.hop_addr(0x07900000, len(data_lin),
                                             0x30D40, 0x80000))
    # chunks: aufsteigend, 16-aligned, meta zuerst
    addrs = [a for a, _ in chunks]
    check("idc chunks sortiert", addrs == sorted(addrs))
    check("idc chunks aligned", all(a % 16 == 0 and len(f) == 16
                                    for a, f in chunks))
    check("idc chunk0 meta", chunks[0][0] == 0x07000000)
    check("idc keine sektor-marker",
          all(a % 0x40000 not in ap.UNIT_TAIL_BLOCKS for a, _ in chunks))
    # Rekonstruktion: gehoppte Chunks zurueck in linear
    re_order = bytearray()
    for a, f in chunks:
        if 0x07080000 <= a < 0x07900000:
            re_order += f
    check("idc order roundtrip", bytes(re_order[:len(order_lin)]) == order_lin)

    print()
    print("ERGEBNIS:", "ALLE PASS" if fails == 0 else "%d FAILS" % fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
