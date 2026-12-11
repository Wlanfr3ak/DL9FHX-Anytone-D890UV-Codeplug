#!/usr/bin/env python3
"""AnyTone AT-D890UV Serial-Protokoll — reines Python (pyserial), Linux/Windows/macOS.

Ermoeglicht komplette Lese- und Schreiboperationen auf dem Geraet ohne die
Hersteller-CPS: Backup (Geraet -> Datei), Restore (Datei -> Geraet) sowie
gezielte Raw-Reads/Writes fuer Reverse Engineering und zukuenftige
Codeplug-Generierung direkt aufs Geraet.

Protokoll-Quelle (verifiziert gegen Hardware durch den qdmr-Fork):
  ranzbak/qdmr, Branch d890uv-support
  - lib/anytone_interface.cc    Wire-Protokoll (Frames, Checksummen, ACKs)
  - lib/d890uv_codeplug.hh/cc   Memory-Map des Geraets
  - D890UV-PORT-PLAN.md         Write-Safety-Regeln (siehe unten)

Wire-Protokoll (115200 8N1, USB CDC ACM, VID:PID 0483:5740):
  1. Host -> "PROGRAM"          Geraet -> "QX\\x06"         (Programm-Modus)
  2. Host -> "\\x02"            Geraet -> 'I'+model[7]+bands+version[6]+'\\x06'
  3. Read  je 16B: Host -> 'R'+addr(BE u32)+0x10
                    Geraet -> 'W'+addr(BE)+0x10+data[16]+sum+0x06  (24 B)
  4. Write je 16B: Host -> 'W'+addr(BE)+0x10+data[16]+sum+0x06 (24 B)
                    Geraet -> 0x06 (1 B ACK)
  5. Host -> "END"              Geraet -> 1 B, dann Reboot
  sum = Summe der Bytes addr+size+data (21 Bytes) mod 256.

WRITE-SAFETY (aus D890UV-PORT-PLAN.md, auf Hardware belegt):
  - Die zwei 16B-Bloecke an +0x3fbf0 und +0x3fff0 jeder 0x40000-Erase-Unit
    sind Sektor-Management-Metadaten des Geraets. Sie zu schreiben liess ein
    reales Geraet sich mit "Program error please initialise the radio!"
    WERKSRUECKSETZEN. Dieses Tool verweigert solche Writes hart.
  - Sparse Writes sind sicher: die Firmware macht Read-Modify-Write intern
    (die CPS selbst schreibt Erase-Units nur zu 0,02 % voll).
  - Ein Codeplug mit Kanaelen, aber null Zonen, brickt das Geraet
    (bei raw restore nicht erreichbar — der Zustand kam vom Geraet).

CLI:
  python tools/anytone_proto.py info     [--port COM3]
  python tools/anytone_proto.py backup   out.img [--port ...]
  python tools/anytone_proto.py restore  in.img  [--port ...] [--dry-run]
  python tools/anytone_proto.py read     0x3500000 0x200 out.bin
  python tools/anytone_proto.py write    0x3500000 in.bin [--force]
  python tools/anytone_proto.py segments          (Segmenttabelle anzeigen)

Image-Format (.img): 8B Magic "D890IMG1" + u32LE json_len + JSON-Manifest
{created, model, version, bands, segments:[{addr,size,sha256}]} + Payload
(Segmente in Manifest-Reihenfolge konkateniert).
"""

import datetime
import hashlib
import json
import os
import struct
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial fehlt: pip install pyserial")

VID, PID = 0x0483, 0x5740          # STM32 Virtual COM Port (D890UV)
BAUD = 115200
FRAME = 16                         # Payload-Bytes pro Read/Write-Frame
ERASE_UNIT = 0x40000
UNIT_TAIL_BLOCKS = (0x3FBF0, 0x3FFF0)   # Sektor-Management — NIEMALS schreiben

MAGIC = b"D890IMG1"

# Firmware-Whitelist fuer WRITE-Operationen (read-only-Pfade sind firmware-
# unschaedlich). Hintergrund: die Memory-Map wurde gegen Revision V100
# vermessen (qdmr-Fork, verifiziert auf Hardware); die CPS-Gate
# Mod_DV13_Load_File.bas:845 akzeptiert zwar V100/V101/V102, aber V101/V102
# sind unverifiziert. Ein Write mit umgebauter Memory-Map (kuenftige FW)
# kann die Config zerstoeren — daher harte Weigerung statt Warnung.
KNOWN_WRITE_FW = {"V100"}

# ---------------------------------------------------------------- Memory-Map
# Feste Segment-Spannen (16-aligned, grosszuegig gerundet; Over-Read ist
# read-only harmlos). Bitmap-getriebene Segmente kommen in backup() dazu.
FIXED_SEGMENTS = [
    (0x03400000, 0x2100, "FM-Rundfunk-Kanaele + FM-VFO + FM-Bitmap"),
    (0x03480000, 0x3400, "5T/2T-IDs+Settings, DTMF-Settings, Bitmaps (Kanal/Zone/Scan/ID @0x3482a00+), Alarm, AutoRepeater-Offsets"),
    (0x03500000, 0x2600, "General/Boot-Settings, ZoneA/B-ChannelList, DTMF-ID-Liste, APRS, GPS-Info, GPS-Roaming"),
    (0x03580000, 0x5680, "AES/ARC4/DMR-Encryption-Keys + Key-Bitmaps"),
    (0x02980000, 0x0900, "SMS-Indexliste + Message-Bytemap (@0x2980800)"),
    (0x03600000, 0x3E80, "Zonennamen (250 x 0x40)"),
    (0x03680000, 0x4060, "RadioIDs (250 x 0x40) + PrimaryID + Trailer"),
    (0x03700000, 0x1540, "AnalogQuickCalls, StatusMessages, HotKeys, GroupList-Bitmap (@0x3701510)"),
    (0x03703900, 0x0020, "OneKey-Trailer (preserved, qdmr allocateUpdated)"),
    (0x03880000, 0xA000, "Airband-Kanaele (256) + Airband-Zonen (16)"),
    (0x02080000, 0x9000, "Roaming-Kanaele + Roaming-Bitmaps + Roaming-Zonen"),
    (0x01F81000, 0x0200, "VFO A/B Kanal-Records"),
    (0x04A80000, 0x2000, "Satelliten-Config (25 Sats, Kepler-Elemente)"),
    # Bewusst NICHT: Callsign-DB @0x07000000+ (riesig, optional) — siehe Doku.
]

BITMAP_ADDR = {
    "channels":   (0x03482A00, 4000, False),   # Bit gesetzt = belegt
    "zones":      (0x03482C00,  250, False),
    "radio_ids":  (0x03482C40,  250, False),
    "scanlists":  (0x03482C60,  250, False),   # nur Slots 0..99 valide
    "contacts":   (0x03980000, 10000, True),   # INVERTIERT: Bit gesetzt = frei
    "groupLists": (0x03701510,  250, False),
}

REC_SIZE = {"channels": 0x80, "scanlists": 0x200, "groupLists": 0x200}
REC_BASE = {"channels": 0x01000000, "scanlists": 0x02100000, "groupLists": 0x03780000}
ZONE_LIST_BASE, ZONE_LIST_SIZE, ZONE_LIST_STRIDE = 0x02000000, 0x200, 0x200
CONTACT_BASE, CONTACT_BANK_STRIDE, CONTACT_REC = 0x03A00000, 0x80000, 0xC8
CONTACTS_PER_BANK = 1000
CONTACT_MAP_BASE = 0x03F00000      # ContactMap: 8B je Eintrag + Terminator


# ---------------------------------------------------------------- Transport
class ProtoError(Exception):
    pass


class D890UV:
    """Serielle Verbindung zum Geraet im PROGRAM-Modus."""

    def __init__(self, port=None):
        if port is None:
            port = self.detect()
        self.port_name = port
        self.ser = serial.Serial(port, BAUD, bytesize=8, parity="N",
                                 stopbits=1, timeout=1.0)
        self.info = None
        self._enter_program()
        self._identify()

    @staticmethod
    def detect():
        for p in list_ports.comports():
            if p.vid == VID and p.pid == PID:
                return p.device
        raise ProtoError(
            "Kein D890UV gefunden (VID:PID %04x:%04x). Geraet angeschlossen "
            "und eingeschaltet? Unter Linux: /dev/ttyACM*, Nutzer in Gruppe "
            "'dialout'." % (VID, PID))

    # -- primitive ------------------------------------------------------
    def _xfer(self, cmd, rlen):
        self.ser.reset_input_buffer()
        self.ser.write(cmd)
        self.ser.flush()
        buf = b""
        deadline = time.time() + 5.0
        while len(buf) < rlen:
            chunk = self.ser.read(rlen - len(buf))
            if chunk:
                buf += chunk
            elif time.time() > deadline:
                raise ProtoError(
                    "Timeout: %d/%d Bytes empfangen" % (len(buf), rlen))
        return buf

    def _enter_program(self):
        resp = self._xfer(b"PROGRAM", 3)
        if resp != b"QX\x06":
            raise ProtoError("PROGRAM-Handshake fehlgeschlagen: %r" % resp)

    def _identify(self):
        resp = self._xfer(b"\x02", 16)
        if resp[0:1] != b"I" or resp[15] != 0x06:
            raise ProtoError("Identify fehlgeschlagen: %r" % resp)
        model = resp[1:8].split(b"\0")[0].decode("ascii", "replace").strip()
        bands = resp[8]
        version = resp[9:15].split(b"\0")[0].decode("ascii", "replace").strip()
        if model != "D890UV":
            raise ProtoError("Unerwartetes Geraet: %r (erwartet D890UV)" % model)
        self.info = {"model": model, "bands": bands, "version": version}

    def read_block(self, addr):
        req = b"R" + struct.pack(">I", addr) + bytes([FRAME])
        resp = self._xfer(req, 24)
        if resp[0:1] != b"W":
            raise ProtoError("Read@%08x: cmd %r" % (addr, resp[0:1]))
        if struct.unpack(">I", resp[1:5])[0] != addr:
            raise ProtoError("Read@%08x: falsche Echo-Adresse" % addr)
        if resp[5] != FRAME:
            raise ProtoError("Read@%08x: size %d" % (addr, resp[5]))
        if sum(resp[1:22]) % 256 != resp[22]:
            raise ProtoError("Read@%08x: Checksumme falsch" % addr)
        if resp[23] != 0x06:
            raise ProtoError("Read@%08x: ACK %02x" % (addr, resp[23]))
        return resp[6:22]

    def read(self, addr, nbytes, progress=None):
        if addr % FRAME or nbytes % FRAME:
            raise ProtoError("Read: addr/size muessen 16-aligned sein")
        out = bytearray()
        for off in range(0, nbytes, FRAME):
            out += self.read_block(addr + off)
            if progress and off % 0x1000 == 0:
                progress(addr + off, nbytes)
        return bytes(out)

    def write_block(self, addr, data16):
        if len(data16) != FRAME:
            raise ProtoError("Write: genau 16 Bytes pro Frame")
        unit_off = addr % ERASE_UNIT
        if unit_off in UNIT_TAIL_BLOCKS:
            raise ProtoError(
                "Write@%08x VERWEIGERT: Sektor-Management-Block "
                "(+%05x der Erase-Unit). Schreiben hier resettet das "
                "Geraet auf Werkseinstellungen!" % (addr, unit_off))
        frame = bytearray(b"W" + struct.pack(">I", addr) + bytes([FRAME])
                          + data16)
        frame.append(sum(frame[1:22]) % 256)
        frame.append(0x06)
        ack = self._xfer(bytes(frame), 1)
        if ack != b"\x06":
            raise ProtoError("Write@%08x: ACK %r" % (addr, ack))

    def write(self, addr, data, progress=None):
        if addr % FRAME or len(data) % FRAME:
            raise ProtoError("Write: addr/size muessen 16-aligned sein")
        for off in range(0, len(data), FRAME):
            self.write_block(addr + off, data[off:off + FRAME])
            if progress and off % 0x1000 == 0:
                progress(addr + off, len(data))

    def close(self, reboot=True):
        if reboot and self.ser.is_open:
            try:
                self._xfer(b"END", 1)     # Geraet rebootet danach
            except ProtoError as e:
                print("WARN: END/Reboot: %s" % e, file=sys.stderr)
        self.ser.close()

    # -- Bitmaps ---------------------------------------------------------
    @staticmethod
    def bitmap_bits(buf, count, inverted):
        bits = []
        for i in range(count):
            bit = (buf[i // 8] >> (i % 8)) & 1
            bits.append((not bit) if inverted else bool(bit))
        return bits


# ------------------------------------------------------------- Segment-Plan
def build_segment_plan(dev, status=lambda m: None):
    """Liest die Bitmaps und baut die volle Segmentliste (fest + belegt)."""
    fixed = list(FIXED_SEGMENTS)
    bm = {}
    for name, (addr, count, inverted) in BITMAP_ADDR.items():
        size = ((count + 7) // 8 + 15) // 16 * 16
        bm[name] = dev.bitmap_bits(dev.read(addr, size), count, inverted)

    segs = list(fixed)

    ch = bm["channels"]
    nch = sum(ch)
    for i, used in enumerate(ch):
        if used:
            addr = (REC_BASE["channels"] + (i // 128) * 0x80000
                    + (i % 128) * REC_SIZE["channels"])
            segs.append((addr, REC_SIZE["channels"], "channel[%d]" % i))
    status("%d Kanaele belegt" % nch)

    nc = sum(bm["contacts"])
    for bank in range(10):
        bn = sum(bm["contacts"][bank * CONTACTS_PER_BANK:
                                (bank + 1) * CONTACTS_PER_BANK])
        if bn:
            size = (bn * CONTACT_REC + 15) // 16 * 16
            segs.append((CONTACT_BASE + bank * CONTACT_BANK_STRIDE, size,
                         "contacts bank %d (%d)" % (bank, bn)))
    if nc:
        size = ((1 + nc) * 8 + 15) // 16 * 16
        segs.append((CONTACT_MAP_BASE, size, "contactIdTable (%d)" % nc))
    status("%d Kontakte belegt" % nc)

    for i, used in enumerate(bm["zones"]):
        if used:
            segs.append((ZONE_LIST_BASE + i * ZONE_LIST_STRIDE,
                         ZONE_LIST_SIZE, "zonech[%d]" % i))
    status("%d Zonen belegt" % sum(bm["zones"]))

    for i, used in enumerate(bm["scanlists"][:100]):
        if used:
            segs.append((REC_BASE["scanlists"] + i * REC_SIZE["scanlists"],
                         REC_SIZE["scanlists"], "scanlist[%d]" % i))
    status("%d Scanlisten belegt" % sum(bm["scanlists"][:100]))

    for i, used in enumerate(bm["groupLists"]):
        if used:
            segs.append((REC_BASE["groupLists"] + i * REC_SIZE["groupLists"],
                         REC_SIZE["groupLists"], "grouplist[%d]" % i))
    status("%d RX-Gruppen belegt" % sum(bm["groupLists"]))

    segs.sort(key=lambda s: s[0])
    return segs, bm


# ------------------------------------------------------------ Image-Format
BACKUP_DIR = os.path.join("export", "geraet-backups")


def auto_backup(dev, reason=""):
    """Pflicht-Backup vor jedem Write/Restore (Good-Practice-Regel).

    Name automatisch: YYYY-MM-DD_HHMMSS_D890UV_<fw>[_reason].img unter
    export/geraet-backups/ (export/ ist gitignored). Liefert den Pfad.
    """
    ver = (dev.info or {}).get("version", "unbekannt")
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    name = "%s_D890UV_%s%s.img" % (ts, ver,
                                   ("_" + reason) if reason else "")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    path = os.path.join(BACKUP_DIR, name)
    print("Pflicht-Backup vor dem Schreiben ->", path)
    backup(dev, path)
    return path


def image_addr_map(segs):
    """addr->byte-Map ueber alle Segmente (fuer Diffs)."""
    m = {}
    for addr, data, _ in segs:
        for i, b in enumerate(data):
            m[addr + i] = b
    return m


def diff_report(label_a, segs_a, label_b, segs_b, limit=10):
    """Vergleicht zwei Segmentlisten byteweise; gibt Zusammenfassung."""
    ma, mb = image_addr_map(segs_a), image_addr_map(segs_b)
    keys = set(ma) | set(mb)
    diff = sorted(k for k in keys if ma.get(k) != mb.get(k))
    only_a = sum(1 for k in keys if k in ma and k not in mb)
    only_b = sum(1 for k in keys if k in mb and k not in ma)
    print("Diff %s vs %s: %d Bytes unterschiedlich "
          "(nur %s: %d, nur %s: %d)"
          % (label_a, label_b, len(diff), label_a, only_a, label_b, only_b))
    for k in diff[:limit]:
        print("    0x%08x: %s -> %s"
              % (k, ma.get(k), mb.get(k)))
    return len(diff)


def verify_ranges(dev, ranges):
    """Re-Read-Verifikation nach dem Schreiben: Geraet == geschriebene Daten.

    ranges: Liste (addr, bytes). Sektor-Tail-Bloecke wurden nicht
    geschrieben und werden hier uebersprungen."""
    bad = 0
    checked = 0
    for addr, data in ranges:
        for off in range(0, len(data), FRAME):
            a = addr + off
            if a % ERASE_UNIT in UNIT_TAIL_BLOCKS:
                continue
            got = dev.read_block(a)
            checked += 1
            if got != data[off:off + FRAME]:
                bad += 1
                if bad <= 5:
                    print("    MISMATCH 0x%08x: geraet=%s soll=%s"
                          % (a, got.hex(), data[off:off + FRAME].hex()))
    print("Verifikation: %d Bloecke geprueft, %d Mismatches"
          % (checked, bad))
    return bad


def backup(dev, path):
    segs, bm = build_segment_plan(dev, lambda m: print("  " + m))
    total = sum(s[1] for s in segs)
    print("  %d Segmente, %.1f KB zu lesen" % (len(segs), total / 1024))
    payload = bytearray()
    manifest = {
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "tool": "anytone_proto.py",
        "model": dev.info["model"], "version": dev.info["version"],
        "bands": dev.info["bands"],
        "segments": [],
    }
    t0 = time.time()
    for n, (addr, size, desc) in enumerate(segs):
        data = dev.read(addr, size)
        payload += data
        manifest["segments"].append(
            {"addr": addr, "size": size, "desc": desc,
             "sha256": hashlib.sha256(data).hexdigest()[:16]})
        if n % 20 == 0:
            print("  [%3d/%d] 0x%08x +%#x %s" % (n, len(segs), addr, size, desc))
    js = json.dumps(manifest, indent=1).encode()
    with open(path, "wb") as f:
        f.write(MAGIC + struct.pack("<I", len(js)) + js + payload)
    dt = time.time() - t0
    print("  fertig: %s (%d B) in %.0f s" % (path, 12 + len(js) + len(payload), dt))


def load_image(path):
    import hashlib
    raw = open(path, "rb").read()
    if raw[:8] != MAGIC:
        raise ProtoError("Kein D890IMG1-Image: %s" % path)
    jlen = struct.unpack("<I", raw[8:12])[0]
    manifest = json.loads(raw[12:12 + jlen])
    payload = raw[12 + jlen:]
    off = 0
    out = []
    for s in manifest["segments"]:
        data = payload[off:off + s["size"]]
        if hashlib.sha256(data).hexdigest()[:16] != s["sha256"]:
            raise ProtoError("Image korrupt: Segment 0x%08x hash mismatch"
                             % s["addr"])
        out.append((s["addr"], data, s.get("desc", "")))
        off += s["size"]
    return manifest, out


def restore(dev, path, dry_run=False):
    manifest, segs = load_image(path)
    print("  Image: %s v%s, %s, %d Segmente"
          % (manifest["model"], manifest["version"],
             manifest["created"], len(segs)))
    total = sum(len(d) for _, d, _ in segs)
    print("  %.1f KB zu schreiben%s" % (total / 1024,
                                        " (DRY RUN)" if dry_run else ""))
    t0 = time.time()
    written = skipped = 0
    for n, (addr, data, desc) in enumerate(segs):
        if n % 20 == 0:
            print("  [%3d/%d] 0x%08x +%#x %s" % (n, len(segs), addr,
                                               len(data), desc))
        for off in range(0, len(data), FRAME):
            a = addr + off
            if a % ERASE_UNIT in UNIT_TAIL_BLOCKS:
                skipped += 1          # Sektor-Management nie schreiben
                continue
            if not dry_run:
                dev.write_block(a, data[off:off + FRAME])
            written += 1
    dt = time.time() - t0
    print("  fertig: %d Bloecke geschrieben, %d Sektor-Tail-Bloecke "
          "uebersprungen, %.0f s" % (written, skipped, dt))


# ----------------------------------------------------------------------- CLI
def _progress(addr, total):
    print("    … 0x%08x" % addr)


def fw_guard(dev, force=False):
    """Verweigert Writes auf unverifizierten Firmware-Revisionen.

    Read-only-Pfade (info/read/backup) sind firmware-unschaedlich und
    laufen ohne Guard. --force ist der dokumentierte Notausgang."""
    ver = (dev.info or {}).get("version", "?")
    if ver in KNOWN_WRITE_FW:
        return
    msg = ("Firmware-Revision %r ist nicht in der Write-Whitelist %s — die "
           "Memory-Map ist nur gegen diese verifiziert. Write VERWEIGERT. "
           "(--force auf eigene Gefahr; vorher Map gegen CPS-Captures "
           "verifizieren!)" % (ver, sorted(KNOWN_WRITE_FW)))
    if force:
        print("WARNUNG: Firmware-Guard per --force uebersteuert:", msg,
              file=sys.stderr)
        return
    raise ProtoError(msg)


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[1]
    args = [a for a in argv[2:] if not a.startswith("--")]
    opts = {a[2:] for a in argv[2:] if a.startswith("--")}
    port = None
    for a in argv[2:]:
        if a.startswith("--port="):
            port = a.split("=", 1)[1]
    if "--port" in opts:
        i = argv.index("--port")
        port = argv[i + 1]

    if cmd == "segments":
        for addr, size, desc in FIXED_SEGMENTS:
            print("0x%08x +%#06x  %s" % (addr, size, desc))
        print("+ bitmap-getrieben: channels/contacts/contactMap/zonelisten/"
              "scanlisten/grouplists")
        return 0

    dev = D890UV(port)
    try:
        print("Geraet: %s v%s (bands=0x%02x) an %s"
              % (dev.info["model"], dev.info["version"], dev.info["bands"],
                 dev.port_name))
        if cmd == "info":
            pass
        elif cmd == "read":
            addr, size, out = int(args[0], 0), int(args[1], 0), args[2]
            data = dev.read(addr, (size + 15) // 16 * 16, _progress)
            open(out, "wb").write(data[:size])
            print("  %s geschrieben (%d B)" % (out, size))
        elif cmd == "write":
            addr, inp = int(args[0], 0), args[1]
            data = open(inp, "rb").read()
            if len(data) % FRAME:
                raise ProtoError("Write-Daten muessen 16-aligned sein")
            if "--force" not in opts:
                print("Raw-Write ohne Image-Kontext — nur mit --force.")
                return 1
            fw_guard(dev, force=True)
            auto_backup(dev, "pre-write")
            dev.write(addr, data, _progress)
            print("  geschrieben.")
            if verify_ranges(dev, [(addr, data)]):
                print("!!! VERIFIKATION FEHLGESCHLAGEN — Backup liegt bereit.")
                return 1
        elif cmd == "backup":
            backup(dev, args[0])
        elif cmd == "restore":
            if "--dry-run" in opts:
                restore(dev, args[0], dry_run=True)
                return 0
            fw_guard(dev, force="--force" in opts)
            ref = auto_backup(dev, "pre-restore")
            _, ref_segs = load_image(ref)
            _, img_segs = load_image(args[0])
            print("Referenz-Gegenpruefung (frisches Backup vs. Image):")
            diff_report("geraet-jetzt", ref_segs, "image-ziel", img_segs)
            restore(dev, args[0])
            if verify_ranges(dev, [(a, d) for a, d, _ in img_segs]):
                print("!!! VERIFIKATION FEHLGESCHLAGEN — Backup: " + ref)
                return 1
            print("Restore verifiziert. Pre-Write-Backup: " + ref)
        else:
            print("Unbekanntes Kommando: %s" % cmd)
            return 1
    finally:
        dev.close(reboot=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
