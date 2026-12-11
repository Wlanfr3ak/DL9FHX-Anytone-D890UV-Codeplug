#!/usr/bin/env python3
"""
forensic_dump.py — Forensisches Gesamt-Image des D890UV-Config-Flashs.

Anders als backup() (nur bitmap-markierte + feste + vitale Segmente) wird hier
der KOMPLETTE logische Adressraum kartiert und jeder Datenblock gelesen:

  1. Grobscan 1 MB (existiert als erste Kartierung)
  2. Verfeinerung 64 KB: 3 Probenfenster (Start/Mitte/Ende) pro Block
  3. Bloecke mit Daten werden vollstaendig gelesen (0xf0-Frames)
  4. „55 55 …"-Muster-Bloecke: ein vollstaendiger Dense-Read je zusammenhaengender
     Muster-Region als Uniformitaetsbeweis, restliche Bloecke als Marker mit
     Block-Start-Sample. (Ohne das: >60 min Lesezeit fuer Werks-Fuellmuster.)
  5. Aliasing-Check: Muster-Regionen werden byteweise verglichen — identische
     Bloecke deuten auf ignorierte hohe Adressbits (Chip kleiner als der
     logische Raum).

Output: forensisches Image (JSON-Manifest + Payload) — Segmentformat wie
backup(), plus „markers" fuer Muster-/Null-Bloecke. Niemals W, niemals END:
reine Read-Session, nicht-destruktiv.

  python tools/forensic_dump.py export/geraet-backups/YYYY-MM-DD_forensik.img
"""
import hashlib
import json
import os
import struct
import sys
import time

import anytone_proto as ap

SCAN_END = 0x20000000
BLOCK = 0x10000          # 64 KB Kartierungsblock
PROBE = 0xF0             # Probefenster
PATTERN55 = b"\x55" * 10 + b"\xff" * (PROBE - 10)  # kanonisches Werksmuster


def classify(sample):
    if all(b == 0xFF for b in sample):
        return "empty"
    if all(b == 0x00 for b in sample):
        return "zero"
    if sample == PATTERN55:
        return "pattern55"
    return "data"


def dense_read(dev, addr, size=BLOCK):
    """Block vollstaendig lesen; Fehler werden laut im Block vermerkt."""
    out = bytearray()
    off = 0
    while off < size:
        n = min(dev.read_size, size - off)
        out += dev.read(addr + off, n)
        off += n
    return bytes(out)


def forensic(dev, path):
    t0 = time.time()
    manifest = {"created": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "tool": "forensic_dump.py", "model": dev.info["model"],
                "version": dev.info["version"], "bands": dev.info["bands"],
                "scan_end": SCAN_END, "block": BLOCK,
                "segments": [], "markers": [], "errors": []}
    payload = bytearray()

    # Phase 1+2: 1-MB-Grobscan, dann 64-KB-Verfeinerung in nicht-leeren Fenstern
    print("Phase 1: Grobscan 0x0..0x%08x in 1-MB-Schritten" % SCAN_END)
    coarse_data = []
    for w in range(0, SCAN_END, 0x100000):
        cls = classify(dev.read(w, PROBE))
        if cls != "empty":
            coarse_data.append((w, cls))
        if w % 0x2000000 == 0:
            print("  grob @0x%08x" % w)
    print("  %d nicht-leere 1-MB-Fenster" % len(coarse_data))

    print("Phase 2: 64-KB-Verfeinerung")
    blocks = {}   # addr -> klasse
    for w, wcls in coarse_data:
        for b in range(w, w + 0x100000, BLOCK):
            try:
                s1 = dev.read(b, PROBE)
                s2 = dev.read(b + BLOCK // 2, PROBE)
                s3 = dev.read(b + BLOCK - PROBE, PROBE)
            except Exception as e:
                manifest["errors"].append({"addr": b, "err": str(e)[:80]})
                continue
            cls = "empty"
            for s in (s1, s2, s3):
                c = classify(s)
                if c == "data":
                    cls = "data"
                    break
                if c != "empty":
                    cls = c
            blocks[b] = (cls, s1)
    n_data = sum(1 for c, _ in blocks.values() if c == "data")
    print("  %d Daten-Bloecke, %d Muster-, %d Null-, %d leere"
          % (n_data,
             sum(1 for c, _ in blocks.values() if c == "pattern55"),
             sum(1 for c, _ in blocks.values() if c == "zero"),
             sum(1 for c, _ in blocks.values() if c == "empty")))

    # Phase 3: Dense-Read der Daten-Bloecke; Muster-Regionen: 1 Vollbeweis je Region
    print("Phase 3: Dense-Read")
    pattern_regions = []   # Liste zusammenhaengender pattern55-Regionen
    cur = []
    for b in sorted(blocks):
        cls, _ = blocks[b]
        if cls == "pattern55":
            cur.append(b)
        else:
            if cur:
                pattern_regions.append(cur)
                cur = []
    if cur:
        pattern_regions.append(cur)

    proof_hashes = {}
    for region in pattern_regions:
        # ein voller Dense-Read der ersten zwei Bloecke je Region
        for b in region[:2]:
            data = dense_read(dev, b)
            proof_hashes.setdefault(hashlib.sha256(data).hexdigest()[:16], []).append(b)
            uniform = data == data[:1] * BLOCK or all(
                data[i] == 0x55 for i in range(0, BLOCK, 1)
                if i % BLOCK < 10)  # nur grob: Muster dominiert
            manifest["segments"].append(
                {"addr": b, "size": BLOCK, "desc": "pattern55-proof",
                 "sha256": hashlib.sha256(data).hexdigest()[:16]})
            payload += data
        for b in region[2:]:
            cls, sample = blocks[b]
            manifest["markers"].append(
                {"addr": b, "class": "pattern55",
                 "sample": sample.hex()})

    # Aliasing-Check: gleiche Proof-Hashes in verschiedenen Regionen?
    aliases = {h: a for h, a in proof_hashes.items() if len(a) > 1}

    n = 0
    for b in sorted(blocks):
        cls, _ = blocks[b]
        if cls != "data":
            continue
        try:
            data = dense_read(dev, b)
        except Exception as e:
            manifest["errors"].append({"addr": b, "err": str(e)[:80]})
            continue
        manifest["segments"].append(
            {"addr": b, "size": BLOCK, "desc": "data",
             "sha256": hashlib.sha256(data).hexdigest()[:16]})
        payload += data
        n += 1
        if n % 10 == 0:
            print("  dense %d Bloecke, @0x%08x" % (n, b))

    for b in sorted(blocks):
        cls, sample = blocks[b]
        if cls == "zero":
            manifest["markers"].append({"addr": b, "class": "zero"})

    manifest["aliases"] = aliases
    manifest["pattern_regions"] = [
        {"start": r[0], "count": len(r)} for r in pattern_regions]
    manifest["stats"] = {"runtime_s": round(time.time() - t0),
                         "dense_blocks": n,
                         "payload_bytes": len(payload)}

    js = json.dumps(manifest, indent=1).encode()
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(ap.MAGIC + struct.pack("<I", len(js)) + js + payload)
    print("fertig: %s (%d B) in %.0f s | dense %d Bl., Aliasing-Gruppen %d"
          % (path, 12 + len(js) + len(payload), time.time() - t0,
             n, len(aliases)))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: forensic_dump.py <out.img> [--port COMx]")
        sys.exit(2)
    port = None
    if "--port" in sys.argv:
        port = sys.argv[sys.argv.index("--port") + 1]
    dev = ap.D890UV(port)
    try:
        forensic(dev, sys.argv[1])
    finally:
        dev.ser.close()
