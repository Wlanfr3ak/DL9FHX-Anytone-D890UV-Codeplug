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

Wire-Protokoll (USB CDC ACM, VID:PID 0483:5740; Baud ist bei nativem CDC
ohne Belang — anytone-cps nutzt 921600, qdmr 115200, wir 115200):
  1. Host -> "PROGRAM"          Geraet -> "QX\\x06"         (Programm-Modus)
  2. Host -> "\\x02"            Geraet -> 'I'+model[7]+band+version+trailer
                                (16 B: "ID890UV\\x00" + Byte8=Band/Mode-Code
                                + "V100" + 00 00 + 06)
  3. Read: Host -> 'R'+addr(BE u32)+len(1B, 0x10..0xf0)
           Geraet -> 'W'+addr(BE)+len+data[len]+sum+0x06  (len+8 B)
           len wird beim Connect ausgehandelt: bis 0xf0 (240 B), Fallback
           0x10 (codeplug-studio #793). Write bleibt IMMER 0x10 — breitere
           Write-Frames desynchronisieren das Geraet (Hardware-belegegt).
  4. Write je 16B: Host -> 'W'+addr(BE)+0x10+data[16]+sum+0x06 (24 B)
                    Geraet -> 0x06 (1 B ACK); lock-step, nie pipelinen
  5. Host -> "END"              Geraet -> 0x06, dann Reboot; USB enumeriert
                                nach ~20+ s Boot neu
  sum = Summe der Bytes addr+size+data mod 256 (ohne Opcode/Trailer).

SESSION-SEMANTIK (codeplug-studio, aus Emulator-Laeufen der echten
V1.05-Firmware — flash-sectors.md / protocol.md):
  - Erstes 'W' in eine Erase-Unit loescht deren NICHT-live Haelfte; END
    promoted markierte Haelften zu live. Es gibt KEIN explizites Commit.
  - Ein 'R' nach dem ersten 'W' verhindert die Markierung der Unit; ein 'R'
    als letzter Befehl vor END laesst END den Commit-Walk komplett
    ueberspringen. Daher: in einer Schreib-Session NIEMALS lesen.
  - In-Session-Reads liefern FLASH (Pre-Write-Bytes) — Readback-Verify in
    derselben Session ist per Konstruktion ungueltig. Verify laeuft in
    einer NEUEN Session nach END + Reboot + Re-Enumeration.
  - Ein 'W' auf dieselbe Adresse wie das vorherige wird ACKed+ignoriert;
    'W' unter 0x01000000 wird ACKed+fallengelassen (Ausnahme: der spezielle
    LocalInfo-Pfad 0x04F80000 — nur fuer Range-Change, hier nicht genutzt).

WRITE-SAFETY (qdmr D890UV-PORT-PLAN.md + codeplug-studio i001, Hardware-belegegt):
  - Die zwei 16B-Bloecke an +0x3fbf0 und +0x3fff0 jeder 0x40000-Erase-Unit
    sind Sektor-Management-Metadaten des Geraets. Sie zu schreiben liess ein
    reales Geraet sich mit "Program error please initialise the radio!"
    WERKSRUECKSETZEN. Dieses Tool verweigert solche Writes hart.
  - Dieselbe Brick-Meldung hat weitere Ursachen: Kontakt-Index 0xFFFFFFFF
    im Kanal-Record (+0x14), ein Codeplug mit Kanaelen aber null Zonen
    (bei raw restore nicht erreichbar — der Zustand kam vom Geraet).
  - Vital-Regionen (Kalibrierung/LocalInfo, 0x04F00000-0x04FFFFFF) werden
    gelesen, aber NIEMALS geschrieben — restore() ueberspringt sie hart.

CLI:
  python tools/anytone_proto.py info     [--port COM3]
  python tools/anytone_proto.py backup   out.img [--port ...]
  python tools/anytone_proto.py restore  in.img  [--port ...] [--dry-run]
  python tools/anytone_proto.py read     0x3500000 0x200 out.bin
  python tools/anytone_proto.py write    0x3500000 in.bin [--force]
  python tools/anytone_proto.py segments          (Segmenttabelle anzeigen)
  python tools/anytone_proto.py contacts-info     (ID-Datenbank: count/end)
  python tools/anytone_proto.py contacts-write DMRDigitalContactList.CSV
                                       [--dry-run]  (ID-Bank CPS-frei flashen)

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
FRAME = 16                         # Payload-Bytes pro Write-Frame (fest!)
READ_SIZE_MAX = 0xF0               # Read-Frames bis 240 B (ausgehandelt)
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
    (0x03980000, 0x0500, "Kontakt-Bitmap (INVERTIERT: Bit=frei) — ohne sie ist die Bitmap ein Golden-Blindspot"),
    (0x02080000, 0x9000, "Roaming-Kanaele + Roaming-Bitmaps + Roaming-Zonen"),
    (0x01F81000, 0x0200, "VFO A/B Kanal-Records"),
    (0x04A80000, 0x2000, "Satelliten-Config (25 Sats, Kepler-Elemente)"),
    (0x04B00000, 0x1000, "NXDN-Settings/Keys/StateMSG (+0x000/+0x200/+0x400; CPS liest sie)"),
    (0x04B80000, 0x4000, "NXDN-RX-Group-Listen + Bitmap (@0x4BA0000)"),
    (0x18000000, 0x1000, "NXDN-TG/Kontaktliste Kopf (Index/Set/Records/Order @0x18000000+)"),
    # Bewusst NICHT: Callsign-DB @0x07000000+ (riesig, optional) — siehe Doku.
]

# Vital-Regionen: werkseitige RF-Kalibrierung + Identitaet. UNWIEDERBRINGLICH
# wenn verloren — deshalb in jedem Backup doppelt gelesen und verglichen.
# READ-ONLY fuer immer: restore() ueberspringt diese Adressen hart.
# (codeplug-studio backup-restore.md / calibration.md, Issue #1288)
VITAL_UNITS = [
    (0x04F00000, "vital-tune-a",      "Kalibrierung/Tune-Bank (live)"),
    (0x04F40000, "vital-tune-b",      "Tune obere Unit — Geraet lenkt auf LocalInfo um (as-returned)"),
    (0x04F80000, "vital-local-info",  "LocalInfo (live): Serial +0x30, Band/Range-Code +0x03, Stun/Kill +0x00/+0x01"),
    (0x04FC0000, "vital-local-info-b","LocalInfo obere Unit"),
]
VITAL_SIZE = ERASE_UNIT          # je 256 KiB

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

# ------------------------------------------------- Digitale ID-Datenbank
# Die Anrufer-ID-Datenbank (DMRDigitalContactList) liegt in einer eigenen,
# riesigen Bank ab 0x07000000 — NICHT Teil der Bitmap-Segmente und daher
# nicht im normalen Backup. Layout (codeplug-studio memory-layout.md +
# digital-contacts.md, gegen echte V1.05-Firmware im Emulator verifiziert;
# Record-Format auf unserem Geraet bestaetigt: BCD 02622581 + UTF-16LE):
#   Meta  @0x07000000 (0x10 B): u32LE count @+0, u32LE end-adresse @+4
#         (end = physische, gehoppte Adresse HINTER dem letzten Datenbyte)
#   Order @0x07080000: 8 B/Eintrag (u32LE key = BCD-BE-int x 2, u32LE
#         linearer Datenoffset), sortiert, dedupliziert; ungerade Anzahl
#         -> ein FFx8-Pad. Block-Hopping: block 0x3e800, stride 0x80000.
#   Data  @0x07900000: variable Records back-to-back. Block-Hopping:
#         block 0x30d40, stride 0x80000.
#   Record: [callType(0=private), callAlert(0=none), BCD-ID 4B] + sechs
#         UTF-16LE-Strings, je mit 00 00 terminiert:
#         name(16), city(15), callsign(8), state(16), country(16), remark(16)
# Hop-Mapping: logisch i -> phys base + floor(i/blocklen)*stride + i%blocklen
# Die Bloecke sitzen am Anfang der A-Haelfte je Erase-Unit; Sektor-Marker
# (+0x3fbf0/+0x3fff0) liegen dahinter und werden nie beruehrt. Die CPS
# schreibt die Bank aus einem Zero-Buffer und liest sie nie — ungeschriebene
# Bytes in beruehrten Units lesen FF. Verhalten identisch hier.
IDC_META = 0x07000000
IDC_ORDER_BASE, IDC_ORDER_BLOCK, IDC_ORDER_STRIDE = 0x07080000, 0x3E800, 0x80000
IDC_DATA_BASE, IDC_DATA_BLOCK, IDC_DATA_STRIDE = 0x07900000, 0x30D40, 0x80000
IDC_FIELD_CAPS = (16, 15, 8, 16, 16, 16)   # name, city, callsign, state, country, remark


# ---------------------------------------------------------------- Transport
class ProtoError(Exception):
    pass


class StunKillError(ProtoError):
    """LocalInfo Stun/Kill-Flag gesetzt: END darf NICHT gesendet werden
    (END wuerde das Flag loeschen und LocalInfo loeschen/umschreiben).
    Port wird ohne END geschlossen; Nutzer muss das Geraet power-cyclen."""


class D890UV:
    """Serielle Verbindung zum Geraet im PROGRAM-Modus."""

    def __init__(self, port=None):
        if port is None:
            port = self.detect()
        self.port_name = port
        self.ser = serial.Serial(port, BAUD, bytesize=8, parity="N",
                                 stopbits=1, timeout=1.0)
        self.info = None
        self.read_size = FRAME
        self._enter_program()
        self._identify()
        self._negotiate_read_size()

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
        bands = resp[8]   # Band-/Mode-Code (sanitisierte Kopie von
                          # LocalInfo+0x03; 0=Commercial Europe …)
        version = resp[9:15].split(b"\0")[0].decode("ascii", "replace").strip()
        if model != "D890UV":
            raise ProtoError("Unerwartetes Geraet: %r (erwartet D890UV)" % model)
        self.info = {"model": model, "bands": bands, "version": version}

    def _read_frame(self, addr, size):
        """Ein Read-Frame mit size Bytes Payload (0x10..0xf0)."""
        if not (FRAME <= size <= READ_SIZE_MAX) or size % FRAME:
            raise ProtoError("Read-Framegroesse %d unzulaessig" % size)
        req = b"R" + struct.pack(">I", addr) + bytes([size])
        resp = self._xfer(req, size + 8)
        if resp[0:1] != b"W":
            raise ProtoError("Read@%08x: cmd %r" % (addr, resp[0:1]))
        if struct.unpack(">I", resp[1:5])[0] != addr:
            raise ProtoError("Read@%08x: falsche Echo-Adresse" % addr)
        if resp[5] != size:
            raise ProtoError("Read@%08x: size %d != %d" % (addr, resp[5], size))
        if sum(resp[1:size + 6]) % 256 != resp[size + 6]:
            raise ProtoError("Read@%08x: Checksumme falsch" % addr)
        if resp[size + 7] != 0x06:
            raise ProtoError("Read@%08x: ACK %02x" % (addr, resp[size + 7]))
        return resp[6:size + 6]

    def _negotiate_read_size(self):
        """Read-Framegroesse aushandeln: 0xf0 probieren, Fallback 0x10.

        Probe gegen eine 16B-Baseline am LocalInfo-Start (codeplug-studio
        #793). Bei jedem Fehler konservativ 0x10."""
        self.read_size = FRAME
        try:
            base = self._read_frame(0x04F80000, FRAME)
            big = self._read_frame(0x04F80000, READ_SIZE_MAX)
            if big[:FRAME] == base:
                self.read_size = READ_SIZE_MAX
        except ProtoError:
            pass

    def read_block(self, addr):
        return self._read_frame(addr, FRAME)

    def read(self, addr, nbytes, progress=None):
        if addr % FRAME or nbytes % FRAME:
            raise ProtoError("Read: addr/size muessen 16-aligned sein")
        out = bytearray()
        off = 0
        while off < nbytes:
            n = min(self.read_size, nbytes - off)
            out += self._read_frame(addr + off, n)
            off += n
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

    def abandon(self):
        """Port schliessen OHNE END (Stun/Kill-Guard oder abgebrochene
        Schreib-Session). Markierte Units bleiben pending, bis eine spaetere
        Schreib-Session mit END sie committed — kein Datenverlust."""
        self.ser.close()

    # -- Bitmaps ---------------------------------------------------------
    @staticmethod
    def bitmap_bits(buf, count, inverted):
        bits = []
        for i in range(count):
            bit = (buf[i // 8] >> (i % 8)) & 1
            bits.append((not bit) if inverted else bool(bit))
        return bits


def reconnect(port=None, timeout=90):
    """Nach END/Reboot: auf USB-Re-Enumeration warten (~20+ s Boot) und eine
    frische PROGRAM-Session aufbauen."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if port is None:
                port = D890UV.detect()
            return D890UV(port)
        except (ProtoError, serial.SerialException, OSError):
            time.sleep(2)
    raise ProtoError("Geraet nach Reboot nicht wieder enumeriert "
                     "(%ds Timeout)" % timeout)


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


def stun_kill_guard(dev):
    """LocalInfo +0x00/+0x01 pruefen (Stun/Kill-Flags). Wenn gesetzt: END
    wuerde das Flag loeschen und LocalInfo loeschen/umschreiben — Session
    muss OHNE END enden (Power-Cycle durch den Nutzer).
    (codeplug-studio backup-restore.md, Issue #1288)"""
    li = dev.read_block(0x04F80000)
    if li[0] or li[1]:
        raise StunKillError(
            "LocalInfo Stun/Kill-Flag gesetzt (+0x00=%02x +0x01=%02x). "
            "Session wird OHNE END beendet — bitte Geraet aus- und wieder "
            "einschalten." % (li[0], li[1]))


def backup(dev, path, with_vital=True):
    stun_kill_guard(dev)
    segs, bm = build_segment_plan(dev, lambda m: print("  " + m))
    if with_vital:
        segs += [(addr, VITAL_SIZE, "vital:%s — %s" % (name, desc))
                 for addr, name, desc in VITAL_UNITS]
    total = sum(s[1] for s in segs)
    print("  %d Segmente, %.1f KB zu lesen (read-size %d B)"
          % (len(segs), total / 1024, dev.read_size))
    vital_first = {}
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
        if desc.startswith("vital:"):
            # Vital = unwiederbringlich: zweites Lesen, Mismatch = laut fail
            again = dev.read(addr, size)
            if again != data:
                raise ProtoError(
                    "Vital-Unit 0x%08x instabil (zwei Reads verschieden) — "
                    "KEIN Backup geschrieben!" % addr)
            vital_first[addr] = hashlib.sha256(data).hexdigest()
        payload += data
        manifest["segments"].append(
            {"addr": addr, "size": size, "desc": desc,
             "sha256": hashlib.sha256(data).hexdigest()[:16]})
        if n % 20 == 0:
            print("  [%3d/%d] 0x%08x +%#x %s" % (n, len(segs), addr, size, desc))
    if with_vital:
        for addr, name, _ in VITAL_UNITS:
            print("  vital %-19s sha256=%s"
                  % (name, vital_first.get(addr, "?")))
    js = json.dumps(manifest, indent=1).encode()
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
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
    vital_skipped = 0
    write_segs = []
    for addr, data, desc in segs:
        if 0x04F00000 <= addr < 0x05000000 or desc.startswith("vital:"):
            vital_skipped += 1      # Kalibrierung/LocalInfo NIEMALS schreiben
            continue
        write_segs.append((addr, data, desc))
    if vital_skipped:
        print("  %d Vital-Segmente uebersprungen (read-only: Kalibrierung/"
              "LocalInfo werden nie geschrieben)" % vital_skipped)
    total = sum(len(d) for _, d, _ in write_segs)
    print("  %.1f KB zu schreiben%s" % (total / 1024,
                                        " (DRY RUN)" if dry_run else ""))
    t0 = time.time()
    written = skipped = 0
    written_ranges = []
    for n, (addr, data, desc) in enumerate(write_segs):
        if n % 20 == 0:
            print("  [%3d/%d] 0x%08x +%#x %s" % (n, len(write_segs), addr,
                                                 len(data), desc))
        for off in range(0, len(data), FRAME):
            a = addr + off
            if a % ERASE_UNIT in UNIT_TAIL_BLOCKS:
                skipped += 1          # Sektor-Management nie schreiben
                continue
            if not dry_run:
                dev.write_block(a, data[off:off + FRAME])
            written += 1
        written_ranges.append((addr, data))
    dt = time.time() - t0
    print("  fertig: %d Bloecke geschrieben, %d Sektor-Tail-Bloecke "
          "uebersprungen, %.0f s" % (written, skipped, dt))
    return written_ranges


# ------------------------------------------------- Digitale ID-Datenbank
def bcd32(value):
    """AnyTone-BCD-as-hex: Dezimalziffern 0-padding auf 8, je Paar ein
    Byte. 2622581 -> 02 62 25 81 (auf Geraet verifiziert)."""
    digits = "%08d" % max(0, int(value))
    return bytes(int(digits[i * 2:i * 2 + 2], 16) for i in range(4))


def _wide(text, cap):
    """UTF-16LE (UCS-2: nur BMP, Rest gestrichen) + 00 00-Terminator,
    auf cap Zeichen gekuerzt."""
    text = "".join(ch for ch in str(text or "") if ord(ch) <= 0xFFFF
                   and ord(ch) >= 0x20)[:cap]
    return text.encode("utf-16-le", "replace") + b"\x00\x00"


def encode_idc_record(row):
    """row = (dmr_id, callsign, name, city, state, country, remark)."""
    dmr_id = row[0]
    hdr = bytes((0, 0)) + bcd32(dmr_id)      # private call, no alert
    # Reihenfolge im Record: name, city, callsign, state, country, remark
    fields = (row[2], row[3], row[1], row[4], row[5], row[6])
    return hdr + b"".join(_wide(t, c) for t, c in zip(fields, IDC_FIELD_CAPS))


def hop_addr(base, linear_off, block_len, stride):
    return (base + (linear_off // block_len) * stride
            + (linear_off % block_len))


def pack_idc(rows):
    """rows: Liste (dmr_id, callsign, name, city, state, country, remark).
    Liefert (meta[16], order_linear, data_linear, write_chunks) —
    write_chunks: Liste (phys_addr, bytes) 16-aligned, aufsteigend."""
    order = []
    parts = []
    off = 0
    for row in rows:
        if not (0 < int(row[0]) <= 99999999):
            continue
        rec = encode_idc_record(row)
        key = struct.unpack(">I", bcd32(row[0]))[0] * 2   # private -> +0
        order.append((key, off))
        parts.append(rec)
        off += len(rec)
    order.sort(key=lambda e: e[0])
    uniq = []
    for e in order:
        if not uniq or uniq[-1][0] != e[0]:
            uniq.append(e)
    order_lin = b"".join(struct.pack("<II", k, o) for k, o in uniq)
    if len(order_lin) % 16:
        order_lin += b"\xff" * 8            # ungerade Anzahl -> FFx8-Pad
    data_lin = b"".join(parts)

    end = (hop_addr(IDC_DATA_BASE, len(data_lin), IDC_DATA_BLOCK,
                    IDC_DATA_STRIDE) if data_lin else IDC_DATA_BASE)
    meta = struct.pack("<II", len(uniq), end) + b"\x00" * 8

    chunks = [(IDC_META, meta)]
    for base, lin, blen, stride in (
            (IDC_ORDER_BASE, order_lin, IDC_ORDER_BLOCK, IDC_ORDER_STRIDE),
            (IDC_DATA_BASE, data_lin, IDC_DATA_BLOCK, IDC_DATA_STRIDE)):
        aligned = (len(lin) + FRAME - 1) // FRAME * FRAME
        for o in range(0, aligned, FRAME):
            frag = lin[o:o + FRAME]
            if len(frag) < FRAME:
                frag = frag + b"\xff" * (FRAME - len(frag))  # letzter Block FF
            chunks.append((hop_addr(base, o, blen, stride), frag))
    chunks.sort(key=lambda c: c[0])
    return meta, order_lin, data_lin, chunks


def read_idc_bank(dev):
    """Meta + Order + Data linear zuruecklesen (Verify/Inspektion).
    Rueckgabe: (count, end, order_linear, data_linear)."""
    meta = dev.read(IDC_META, 0x10)
    count, end = struct.unpack("<II", meta[:8])
    if count == 0:
        return 0, end, b"", b""
    order_len = (count * 8 + 15) // 16 * 16
    order_lin = bytearray()
    for o in range(0, order_len, IDC_ORDER_BLOCK):
        n = min(IDC_ORDER_BLOCK, order_len - o)
        n = (n + 15) // 16 * 16
        order_lin += dev.read(hop_addr(IDC_ORDER_BASE, o, IDC_ORDER_BLOCK,
                                       IDC_ORDER_STRIDE), n)
    # data: end ist die physische Endadresse -> linear length rueckrechnen
    rel = end - IDC_DATA_BASE
    blocks, rem = divmod(rel, IDC_DATA_STRIDE)
    data_len = blocks * IDC_DATA_BLOCK + rem
    data_lin = bytearray()
    for o in range(0, data_len, IDC_DATA_BLOCK):
        n = min(IDC_DATA_BLOCK, data_len - o)
        n = (n + 15) // 16 * 16
        data_lin += dev.read(hop_addr(IDC_DATA_BASE, o, IDC_DATA_BLOCK,
                                      IDC_DATA_STRIDE), n)
    return count, end, bytes(order_lin[:count * 8]), bytes(data_lin[:data_len])


def parse_idc_csv(path):
    """DMRDigitalContactList.CSV (CPS-Format) -> rows."""
    import csv
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        for r in rd:
            try:
                dmr_id = int((r.get("Radio ID") or "0").strip())
            except ValueError:
                continue
            rows.append((dmr_id,
                         (r.get("Callsign") or "").strip(),
                         (r.get("Name") or "").strip(),
                         (r.get("City") or "").strip(),
                         (r.get("State") or "").strip(),
                         (r.get("Country") or "").strip(),
                         (r.get("Remarks") or "").strip()))
    return rows


def contacts_write(dev, csv_path, port, dry_run=False):
    """Kompletter Bank-Write: packen -> schreiben -> END/Reboot ->
    Re-Connect -> vollstaendige Verifikation (Meta+Order+Data)."""
    fw_guard(dev)
    stun_kill_guard(dev)
    rows = parse_idc_csv(csv_path)
    meta, order_lin, data_lin, chunks = pack_idc(rows)
    count = struct.unpack("<I", meta[:4])[0]
    print("  %d IDs aus CSV, %d eindeutig sortiert" % (len(rows), count))
    print("  order %d B, data %d B (~%.1f MB), %d Write-Frames"
          % (len(order_lin), len(data_lin), len(data_lin) / 1048576,
             len(chunks)))
    if dry_run:
        print("  DRY RUN — nichts geschrieben")
        return True
    t0 = time.time()
    for n, (addr, frag) in enumerate(chunks):
        dev.write_block(addr, frag)
        if n % 4000 == 0:
            dt = time.time() - t0
            print("  [%6d/%d] 0x%08x (%.0f fps)"
                  % (n, len(chunks), addr, (n + 1) / max(dt, 0.001)))
    print("  fertig: %d Frames in %.0f s" % (len(chunks), time.time() - t0))
    print("  END+Reboot — Geraet kopiert intern (Display), darf nicht "
          "gestoert werden: Zwangspause vor Re-Connect")
    dev.close(reboot=True)
    time.sleep(20)          # interner Commit/Copy + Boot — nicht zugreifen!
    dev2 = reconnect(port, timeout=120)
    try:
        count2, end2, order2, data2 = read_idc_bank(dev2)
        ok = (count2 == count
              and end2 == struct.unpack("<I", meta[4:8])[0]
              and order2 == order_lin[:count * 8]
              and data2 == data_lin)
        print("  Verify: count %d==%d %s, order %s, data %s"
              % (count2, count, "OK" if count2 == count else "FAIL",
                 "OK" if order2 == order_lin[:count * 8] else "FAIL",
                 "OK" if data2 == data_lin else "FAIL"))
        return ok
    finally:
        dev2.close(reboot=True)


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


def parse_cli(argv):
    """Zerlegt argv in (cmd, args, opts, port). opts enthaelt Optionsnamen
    OHNE fuehrende '--' — Checks muessen 'dry-run'/'force' schreiben."""
    cmd = argv[1] if len(argv) > 1 else None
    args = [a for a in argv[2:] if not a.startswith("--")]
    opts = {a[2:] for a in argv[2:] if a.startswith("--")}
    port = None
    for a in argv[2:]:
        if a.startswith("--port="):
            port = a.split("=", 1)[1]
    if "port" in opts:
        i = argv.index("--port")
        port = argv[i + 1]
    return cmd, args, opts, port


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args, opts, port = parse_cli(argv)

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
            if "force" not in opts:
                print("Raw-Write ohne Image-Kontext — nur mit --force.")
                return 1
            fw_guard(dev, force=True)
            auto_backup(dev, "pre-write")
            dev.write(addr, data, _progress)
            print("  geschrieben. END+Reboot — Verify laeuft in einer NEUEN "
                  "Session (In-Session-Reads waeren ungueltig und ein R "
                  "nach W verhindert den Commit!):")
            dev.close(reboot=True)
            dev = reconnect(port)
            if verify_ranges(dev, [(addr, data)]):
                print("!!! VERIFIKATION FEHLGESCHLAGEN — Backup liegt bereit.")
                return 1
        elif cmd == "backup":
            backup(dev, args[0])
        elif cmd == "contacts-info":
            count, end, order2, data2 = read_idc_bank(dev)
            print("  ID-Datenbank: count=%d, end=0x%08x, order %d B, data %d B"
                  % (count, end, len(order2), len(data2)))
            if count:
                # ersten Record dekodieren als Plausibilitaet
                rec = data2
                call_type, call_alert = rec[0], rec[1]
                bcd = rec[2:6].hex()
                name = rec[6:].split(b"\x00\x00")[0].decode(
                    "utf-16-le", "replace")
                print("  erster Eintrag: id-bcd=%s type=%d alert=%d name=%r"
                      % (bcd, call_type, call_alert, name))
        elif cmd == "contacts-write":
            ok = contacts_write(dev, args[0], port,
                                dry_run="dry-run" in opts)
            if not ok:
                print("!!! KONTAKT-VERIFIKATION FEHLGESCHLAGEN")
                return 1
        elif cmd == "restore":
            if "dry-run" in opts:   # opts enthaelt die Namen OHNE '--'
                restore(dev, args[0], dry_run=True)
                return 0
            fw_guard(dev, force="force" in opts)
            ref = auto_backup(dev, "pre-restore")
            _, ref_segs = load_image(ref)
            _, img_segs = load_image(args[0])
            print("Referenz-Gegenpruefung (frisches Backup vs. Image):")
            diff_report("geraet-jetzt", ref_segs, "image-ziel", img_segs)
            written_ranges = restore(dev, args[0])
            print("  END+Reboot — Verify in neuer Session:")
            dev.close(reboot=True)
            dev = reconnect(port)
            if verify_ranges(dev, written_ranges):
                print("!!! VERIFIKATION FEHLGESCHLAGEN — Backup: " + ref)
                return 1
            print("Restore verifiziert. Pre-Write-Backup: " + ref)
        else:
            print("Unbekanntes Kommando: %s" % cmd)
            return 1
    except StunKillError as e:
        print("!!! %s" % e, file=sys.stderr)
        dev.abandon()               # KEIN END — Nutzer power-cyclet
        return 2
    finally:
        dev.close(reboot=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
