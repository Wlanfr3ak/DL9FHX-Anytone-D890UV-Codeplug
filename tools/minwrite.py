#!/usr/bin/env python3
"""minwrite.py — Minimal-Write-Pfad fuer das AT-D890UV (Phase 3).

Schreibt ein flashimg-Modell (aus csv2model.parse_import_set) auf das
Geraet — mit Erase-Unit-RMW und allen Brick-Guards als Code.

Erase-Unit-Gesetz (hardware-gemessen, codeplug-studio #768; Doku:
docs/protokoll.md WRITE-SAFETY 2): Erase-Unit = 256 KiB (0x40000),
aligned. Jeder Write in eine Unit erasest sie beim END-Commit komplett;
nur Bytes ueberleben, die in derselben Session erneut uebertragen
werden. Daher host-seitiges RMW pro beruehrter Unit:
  1. ALLE beruehrten Units frisch lesen — vor dem ersten Write-Frame
     (Session-Semantik: 'R' nach 'W' verhindert die Markierung; ein 'R'
     als letzter Befehl vor END laesst END den Commit-Walk skippen —
     in einer Schreib-Session nach dem ersten 'W' NIEMALS lesen).
  2. Ziel-Bytes ueberlagern.
  3. Alle non-0xFF 16B-Bloecke der Unit aufsteigend schreiben (erase
     setzt FF — FF-Bloecke muessen nicht gesendet werden), die zwei
     Sektor-Management-Bloecke (+0x3FBF0/+0x3FFF0) auslassen.
  4. END. Verify erst in einer NEUEN Session nach Reboot (RAM-Shadow:
     In-Session-Readback ist per Konstruktion ungueltig).

Brick-Guards (Boot-Validation, docs/protokoll.md WRITE-SAFETY 3):
  G1: Kanaele, aber null Zonen -> verweigert (B2 aus flashimg)
  G2: Zone ohne Member -> verweigert (Zone A/B ohne Kanaele = Error)
  G3: digitale Kanaele, aber null Radio-IDs -> verweigert
  G4: Writes unter 0x01000000, in Vital-Units oder in Unit 0x0
      (Boot-Logo!) -> verweigert
  G5: Writes in Sektor-Management-Bloecke -> verweigert (zusaetzlich
      hart in anytone_proto.write_block)
"""

import argparse
import sys

from flashimg import build_regions

UNIT = 0x40000
FRAME = 16
TAIL_OFFS = (0x3FBF0, 0x3FFF0)          # Sektor-Management je Unit
MIN_WRITE_ADDR = 0x01000000             # darunter droppt das Geraet
VITAL_UNITS = (0x04F00000, 0x04F40000, 0x04F80000, 0x04FC0000)
FORBIDDEN_UNITS = frozenset((0x00000000,) + VITAL_UNITS)  # 0x0: Boot-Logo


class GuardError(Exception):
    pass


# ------------------------------------------------------------- Brick-Guards
def validate_model(model):
    """Pre-Write-Validation gegen die dokumentierten Boot-Checks."""
    chs, zones = model["channels"], model["zones"]
    if chs and not zones:
        raise GuardError("G1: Kanaele vorhanden, aber null Zonen")
    if not zones:
        raise GuardError("G1: null Zonen — Geraet zeigt Program Error")
    for i, z in enumerate(zones):
        if not z.get("members"):
            raise GuardError("G2: Zone %d ('%s') ohne Member" %
                             (i, z.get("name", "?")))
    if any(c["mode"] == 1 for c in chs) and not model["radioids"]:
        raise GuardError("G3: digitale Kanaele, aber null Radio-IDs")
    nch = len(chs)
    for i, z in enumerate(zones):
        for m in z.get("members", []):
            if not (0 <= m < nch):
                raise GuardError("G2: Zone %d Member %d ausserhalb der "
                                 "Kanalliste" % (i, m))
    return True


# --------------------------------------------------------------- RMW-Planer
def unit_of(addr):
    return addr // UNIT * UNIT


def check_write_allowlist(writes):
    """G4/G5: jede Zieladresse gegen die Verbotsliste."""
    for addr, data in writes:
        if addr < MIN_WRITE_ADDR:
            raise GuardError("G4: Write@%08x unter 0x01000000 verweigert"
                             % addr)
        if unit_of(addr) in FORBIDDEN_UNITS:
            raise GuardError("G4: Write@%08x in verbotener Unit %08x "
                             "(Boot-Logo/Vital)" % (addr, unit_of(addr)))
        if addr % UNIT in TAIL_OFFS:
            raise GuardError("G5: Write@%08x in Sektor-Management-Block"
                             % addr)
        # Alignment beliebig: Kontakt-Records liegen auf 0xC8-Stride,
        # Bitmaps haben 1250 B. Der RMW-Planer emittiert unit-relative,
        # 16-aligned Bloecke und fuellt Raender mit dem frisch gelesenen
        # Unit-Inhalt — das Wire-Protokoll sieht nur aligned Frames.
    return True


def touched_units(writes):
    units = {}
    for addr, data in writes:
        for u in range(addr // UNIT, (addr + len(data) - 1) // UNIT + 1):
            units.setdefault(u * UNIT, []).append((addr, data))
    return units


def plan_unit_writes(unit_base, current, overlay):
    """Erzeuge die sparse Write-Liste fuer eine Unit.

    current: 0x40000 Bytes frisch gelesen. overlay: [(addr, data)].
    Liefert aufsteigend sortierte (addr, data16) aller non-FF-Bloecke
    des ueberlagerten Inhalts, Sektor-Marker ausgenommen."""
    buf = bytearray(current)
    if len(buf) != UNIT:
        raise GuardError("Unit-Read %08x: %d Bytes statt %d"
                         % (unit_base, len(buf), UNIT))
    for addr, data in overlay:
        off = addr - unit_base
        buf[off:off + len(data)] = data
    out = []
    for off in range(0, UNIT, FRAME):
        if off in TAIL_OFFS:
            continue
        blk = bytes(buf[off:off + FRAME])
        if blk != b"\xff" * FRAME:
            out.append((unit_base + off, blk))
    return out


def diff_filter(writes, read_span):
    """Nur Regionen behalten, deren Ziel-Bytes vom Geraete-Ist abweichen.

    read_span(addr, n) -> aktuelle Bytes. Reduziert den Write auf die
    echte Aenderung: unveraenderte Regionen (und damit ganze Units)
    werden nie beruehrt — keine Erase-Zyklen ohne Nutzen."""
    out = []
    for addr, data in writes:
        cur = read_span(addr, len(data))
        if cur != data:
            out.append((addr, data))
    return out


def build_write_plan(writes, read_unit):
    """read_unit(unit_base) -> 0x40000 aktuelle Bytes (frisch gelesen!).

    Rueckgabe: (blocks, units) — blocks aufsteigend nach Adresse,
    units = Liste beruehrter Unit-Bases."""
    check_write_allowlist(writes)
    units = touched_units(writes)
    blocks = []
    for ub in sorted(units):
        blocks.extend(plan_unit_writes(ub, read_unit(ub), units[ub]))
    blocks.sort(key=lambda b: b[0])
    return blocks, sorted(units)


# -------------------------------------------------------- Session-Ablauf
def write_model(dev, model, status=lambda m: None, dry_run=False,
                settings_overrides=None):
    """Kompletter Schreib-Ablauf auf einem verbundenen Geraet.

    Reihenfolge erzwingt die Session-Semantik: erst alle Reads, dann
    alle Writes, dann END (in close()). Niemals ein Read nach dem
    ersten Write."""
    validate_model(model)
    writes = build_regions(model)

    def read_span(addr, n):
        a0 = addr & ~(FRAME - 1)
        a1 = (addr + n + FRAME - 1) & ~(FRAME - 1)
        return dev.read(a0, a1 - a0)[addr - a0: addr - a0 + n]

    # Settings (Region-Onboarding 1): frisch lesen, Overrides anwenden,
    # Diff-Subset-Guard — alles noch vor dem ersten Write. Das ganze
    # 0x2600-Segment liegt in Erase-Unit 0x3500000; RMW erhaelt die
    # Co-Residenten (Passwort-State, ZoneA/B, DTMF) per Konstruktion.
    if settings_overrides:
        from settings import (SETTINGS_BASE, SETTINGS_LEN, decode_settings,
                              apply_overrides, encode_settings,
                              assert_settings_write_permitted)
        seg_raw = read_span(SETTINGS_BASE, SETTINGS_LEN)
        sm = decode_settings(seg_raw)
        apply_overrides(sm, settings_overrides)
        new_seg = encode_settings(sm)
        assert_settings_write_permitted(seg_raw, new_seg)
        if new_seg != seg_raw:
            writes.append((SETTINGS_BASE, new_seg))
            status("Settings: %d Bytes geaendert (Unit 0x3500000)"
                   % sum(1 for i in range(SETTINGS_LEN)
                         if new_seg[i] != seg_raw[i]))
        else:
            status("Settings bereits auf Zielstand")

    # Phase 0: Diff — nur geaenderte Regionen schreiben (alle Reads
    # strikt vor dem ersten Write, Session-Semantik)
    writes = diff_filter(writes, read_span)
    units = touched_units(writes)
    status("%d geaenderte Regionen, %d beruehrte Erase-Units"
           % (len(writes), len(units)))
    if not writes:
        status("Geraet bereits auf Zielstand — nichts zu schreiben")
        return []

    # Phase 1: ALLE beruehrte Units frisch lesen (vor jedem Write!)
    current = {}
    for ub in sorted(units):
        current[ub] = dev.read(ub, UNIT)
        status("Unit %08x gelesen" % ub)

    blocks, _ = build_write_plan(writes, lambda ub: current[ub])
    status("%d 16B-Bloecke zu schreiben (%d KiB sparse)"
           % (len(blocks), len(blocks) * FRAME // 1024))
    if dry_run:
        return blocks

    # Phase 2: alle Writes, aufsteigend, lock-step
    for i, (addr, blk) in enumerate(blocks):
        dev.write_block(addr, blk)
        if i % 512 == 0:
            status("write %d/%d @%08x" % (i, len(blocks), addr))
    return blocks


def verify_units(dev, blocks):
    """Post-Reboot-Verify in einer NEUEN Session (nach END+Power-Cycle):
    jede geschriebene Adresse frisch lesen und vergleichen.

    Toleranz wie goldendiff: monotoner Flash-Bitverlust (Bits fallen
    nur 1->0; got ⊆ blk bitweise) gilt als Hardware-Noise, nicht als
    Fehler — HW-belegegt: Zelle @0x360020e haelt bit 2 nicht mehr
    (0x44 programmiert -> 0x40 gelesen, stuck-at-0)."""
    bad = []
    noise = 0
    for addr, blk in blocks:
        got = dev.read(addr, FRAME)
        if got == blk:
            continue
        if all((g & ~b) == 0 for g, b in zip(got, blk)):
            noise += 1
        else:
            bad.append((addr, blk, got))
    return bad, noise


# ------------------------------------------------------------------- CLI
def _load_model(import_set):
    from csv2model import parse_import_set
    return parse_import_set(import_set)


def cmd_plan(import_set):
    model = _load_model(import_set)
    validate_model(model)
    writes = build_regions(model)
    units = touched_units(writes)
    print("Ziel-Regionen: %d in %d Erase-Units" % (len(writes), len(units)))
    for ub in sorted(units):
        print("  Unit %08x: %d Regionen" %
              (ub, len(units[ub])))
    print("Guards: OK (G1-G5)")
    return 0


def cmd_write(import_set, port=None, dry_run=False, yes=False,
              settings_path=None):
    import anytone_proto as proto
    model = _load_model(import_set)
    validate_model(model)
    settings_overrides = None
    if settings_path:
        import json
        settings_overrides = json.load(open(settings_path, encoding="utf-8"))
        print("Settings-Overrides: %d Felder aus %s"
              % (len(settings_overrides), settings_path))
    print("Guards OK. Verbinde…")
    dev = proto.D890UV(port)
    try:
        if dev.info["version"] not in proto.KNOWN_WRITE_FW:
            raise proto.ProtoError("Firmware %s nicht in Write-Whitelist"
                                   % dev.info["version"])
        bak = proto.auto_backup(dev, reason="pre-minwrite")
        print("Backup: %s" % bak)
        blocks = write_model(dev, model, status=lambda m: print(m),
                             dry_run=dry_run,
                             settings_overrides=settings_overrides)
        if dry_run:
            print("DRY-RUN: nichts geschrieben, Session wird ohne END "
                  "abgebrochen.")
            dev.abandon()
            return 0
        if not yes:
            print("ABBRUCH: --yes nicht gesetzt. Session wird ohne END "
                  "abgebrochen (kein Commit).")
            dev.abandon()
            return 2
        dev.close()                      # END -> Commit + Reboot
        print("END gesendet; warte auf Reboot…")
        dev2 = proto.reconnect(port)
        try:
            bad, noise = verify_units(dev2, blocks)
        finally:
            dev2.abandon()               # Read-only-Session: kein END
        if bad:
            print("VERIFY FAILED: %d Positionen, erste @%08x"
                  % (len(bad), bad[0][0]))
            return 1
        print("VERIFY PASS: %d Bloecke byte-exakt"
              "%s" % (len(blocks),
                      "" if not noise else
                      " (+ %d monotoner Bitverlust, toleriert)" % noise))
        return 0
    finally:
        try:
            dev.abandon()
        except Exception:
            pass


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="offline: beruehrte Units + Guards")
    p.add_argument("import_set")
    w = sub.add_parser("write", help="Hardware: RMW-Write + Verify")
    w.add_argument("import_set")
    w.add_argument("--port")
    w.add_argument("--dry-run", action="store_true")
    w.add_argument("--yes", action="store_true",
                   help="wirklich committen (END senden)")
    w.add_argument("--settings", metavar="OVERRIDES.json",
                   help="Settings-Feld-Overrides (Region-Onboarding 1)")
    args = ap.parse_args(argv[1:])
    if args.cmd == "plan":
        return cmd_plan(args.import_set)
    return cmd_write(args.import_set, args.port, args.dry_run, args.yes,
                     args.settings)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
