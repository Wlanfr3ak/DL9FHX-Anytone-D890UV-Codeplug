#!/usr/bin/env python3
"""Tests fuer minwrite.py — offline, ohne Hardware."""
import os
import unittest

import minwrite as mw
from minwrite import (GuardError, validate_model, check_write_allowlist,
                      touched_units, plan_unit_writes, build_write_plan,
                      write_model, verify_units, UNIT, FRAME, TAIL_OFFS)


def ch(name="T", mode=0, contact=0xFFFFFFFF):
    return {"name": name, "rx_hz": 145000000, "tx_hz": 145000000,
            "rx_ctcss": 0, "tx_ctcss": 0, "tx_dcs": 0, "rx_dcs": 0,
            "mode": mode, "power": 3, "bandwidth": 0,
            "scanlist_index": 0xFF, "grouplist_index": 0xFF,
            "contact_index": contact, "radioid_index": 0, "timeslot": 0,
            "admit": 0, "squelch": 0, "aes_index": 0, "freq_correction": 0,
            "dmr_enc_key": 0, "arc4_index": 0, "tx_colorcode": 1,
            "colorcode": 1}


def model_ok(digital=False):
    c = ch(mode=1 if digital else 0, contact=0 if digital else 0xFFFFFFFF)
    return {"channels": [c], "vfos": [],
            "zones": [{"name": "Z0", "members": [0]}],
            "scanlists": [], "grouplists": [], "contacts": [],
            "radioids": [{"number": 2622551, "name": "DL9FHX"}] if digital
            else [{"number": 2622551, "name": "DL9FHX"}]}


class TestGuards(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(validate_model(model_ok()))

    def test_g1_no_zones(self):
        m = model_ok(); m["zones"] = []
        with self.assertRaises(GuardError):
            validate_model(m)

    def test_g2_empty_zone(self):
        m = model_ok(); m["zones"] = [{"name": "Z", "members": []}]
        with self.assertRaises(GuardError):
            validate_model(m)

    def test_g2_member_range(self):
        m = model_ok(); m["zones"] = [{"name": "Z", "members": [7]}]
        with self.assertRaises(GuardError):
            validate_model(m)

    def test_g3_digital_no_radioid(self):
        m = model_ok(digital=True); m["radioids"] = []
        with self.assertRaises(GuardError):
            validate_model(m)


class TestAllowlist(unittest.TestCase):
    def w(self, addr, n=16):
        return [(addr, b"\x01" * n)]

    def test_below_min(self):
        with self.assertRaises(GuardError):
            check_write_allowlist(self.w(0x0FF0000))

    def test_forbidden_unit0(self):
        with self.assertRaises(GuardError):
            check_write_allowlist(self.w(0x0))

    def test_forbidden_vital(self):
        for u in mw.VITAL_UNITS:
            with self.assertRaises(GuardError):
                check_write_allowlist(self.w(u))

    def test_tail_blocks(self):
        for off in TAIL_OFFS:
            with self.assertRaises(GuardError):
                check_write_allowlist(self.w(0x02000000 + off))

    def test_alignment(self):
        # unaligned Adressen/Laengen sind ok (Kontakt-Stride 0xC8,
        # Bitmaps 1250 B) — der Planer emittiert aligned 16B-Bloecke
        check_write_allowlist([(0x02000004, b"\x01" * 16)])
        check_write_allowlist([(0x02000000, b"\x01" * 8)])

    def test_ok(self):
        check_write_allowlist(self.w(0x02000000))


class TestPlanner(unittest.TestCase):
    def test_touched_grouping(self):
        writes = [(0x02000000, b"\x01" * 16),
                  (0x0203FFF0, b"\x01" * 32)]   # ueber Unit-Grenze
        u = touched_units(writes)
        self.assertEqual(sorted(u), [0x02000000, 0x02040000])

    def test_plan_unit_sparse(self):
        cur = b"\xff" * UNIT
        overlay = [(0x02000000, b"\xaa" * 16)]
        blocks = plan_unit_writes(0x02000000, cur, overlay)
        self.assertEqual(blocks, [(0x02000000, b"\xaa" * 16)])

    def test_plan_unit_rmw_preserves(self):
        # non-FF-Bestand muss komplett mitgeschrieben werden (RMW!)
        cur = bytearray(b"\xff" * UNIT)
        cur[0x100:0x110] = b"\x42" * 16      # bestehender Inhalt
        overlay = [(0x02000000, b"\xaa" * 16)]
        blocks = plan_unit_writes(0x02000000, bytes(cur), overlay)
        addrs = [a for a, _ in blocks]
        self.assertIn(0x02000000, addrs)
        self.assertIn(0x02000100, addrs)     # unveraendert, aber mitgeschrieben
        self.assertTrue(all(b != b"\xff" * 16 for _, b in blocks))

    def test_plan_unit_never_tail(self):
        cur = bytearray(b"\xff" * UNIT)
        for off in TAIL_OFFS:
            cur[off:off + 16] = b"\x11" * 16  # waere non-FF
        blocks = plan_unit_writes(0x02000000, bytes(cur), [])
        for addr, _ in blocks:
            self.assertNotIn(addr % UNIT, TAIL_OFFS)

    def test_plan_unit_bad_len(self):
        with self.assertRaises(GuardError):
            plan_unit_writes(0x02000000, b"\xff" * 100, [])

    def test_build_plan_sorted(self):
        writes = [(0x03780000, b"\x01" * 16), (0x02000000, b"\x01" * 16)]
        blocks, units = build_write_plan(writes, lambda ub: b"\xff" * UNIT)
        self.assertEqual([a for a, _ in blocks],
                         sorted(a for a, _ in blocks))
        self.assertEqual(units, [0x02000000, 0x03780000])


class FakeDev:
    """Aufzeichnendes Fake-Geraet; liefert pro Unit vorgegebenen Inhalt."""
    def __init__(self, fill=0xFF):
        self.ops = []
        self.flash = {}

    def read(self, addr, nbytes):
        self.ops.append(("R", addr))
        out = bytearray()
        for off in range(0, nbytes, FRAME):
            out += self.flash.get(addr + off, b"\xff" * FRAME)
        return bytes(out)

    def write_block(self, addr, data16):
        self.ops.append(("W", addr))
        self.flash[addr] = bytes(data16)


class TestSession(unittest.TestCase):
    def test_reads_before_writes_and_verify(self):
        m = model_ok()
        dev = FakeDev()
        blocks = write_model(dev, m)
        # Session-Semantik: kein Read nach dem ersten Write
        first_w = next(i for i, op in enumerate(dev.ops) if op[0] == "W")
        self.assertFalse(any(op[0] == "R" for op in dev.ops[first_w:]))
        self.assertTrue(blocks)
        # Verify gegen dasselbe Fake-Geraet (Flash = geschriebene Bloecke)
        bad, noise = verify_units(dev, blocks)
        self.assertEqual(bad, [])
        self.assertEqual(noise, 0)

    def test_verify_detects_mismatch(self):
        dev = FakeDev()
        bad, _ = verify_units(dev, [(0x02000000, b"\xaa" * 16)])
        self.assertEqual(len(bad), 1)

    def test_verify_tolerates_monotonic_bitloss(self):
        dev = FakeDev()
        # geschrieben 0x44, gelesen 0x40 (stuck-at-0, HW-belegegt)
        dev.flash[0x02000000] = bytes([0x40] + [0xFF] * 15)
        bad, noise = verify_units(dev, [(0x02000000, bytes([0x44] + [0xFF] * 15))])
        self.assertEqual(bad, [])
        self.assertEqual(noise, 1)
        # umgekehrte Richtung (0->1) ist ein echter Fehler
        dev.flash[0x02000010] = bytes([0x44] + [0xFF] * 15)
        bad, _ = verify_units(dev, [(0x02000010, bytes([0x40] + [0xFF] * 15))])
        self.assertEqual(len(bad), 1)

    def test_dry_run_writes_nothing(self):
        dev = FakeDev()
        write_model(dev, model_ok(), dry_run=True)
        self.assertFalse(any(op[0] == "W" for op in dev.ops))

    def test_diff_filter(self):
        ff = b"\xff" * 16
        reads = {(0x02000000, 16): ff, (0x02000010, 16): b"\xaa" * 16}
        writes = [(0x02000000, ff), (0x02000010, b"\xaa" * 16),
                  (0x02000020, b"\xbb" * 16)]
        out = mw.diff_filter(writes, lambda a, n: reads.get((a, n), ff))
        self.assertEqual(out, [(0x02000020, b"\xbb" * 16)])

    def test_noop_writes_nothing(self):
        # Geraet bereits auf Zielstand: null Writes, null Unit-Reads
        m = model_ok()
        dev = FakeDev()
        blocks1 = write_model(dev, m)          # erster Write (FF-Flash)
        self.assertTrue(blocks1)
        dev2 = FakeDev()
        dev2.flash = dict(dev.flash)           # Zustand nach dem Write
        blocks2 = write_model(dev2, m)         # zweiter Write = No-op
        self.assertEqual(blocks2, [])
        self.assertFalse(any(op[0] == "W" for op in dev2.ops))


GOLDEN = "../export/geraet-backups/2026-12-11_nach-v0270-flash.img"
IMPORT_SET = "../export/codeplug-nz/import-set"


class TestGoldenNoop(unittest.TestCase):
    """No-op-Write-Simulation: Modell == CPS-Zustand (golden). FakeDev mit
    dem echten Backup als Flash: der Plan darf nur Bytes schreiben, die
    dem Backup entsprechen (monotoner Bitverlust-Noise toleriert), und
    verify muss passen."""

    def setUp(self):
        if not os.path.exists(GOLDEN):
            self.skipTest("kein lokales Golden-Backup (export/ gitignored)")

    def test_noop_write_golden(self):
        from csv2model import parse_import_set
        from flashimg import Image
        model = parse_import_set(IMPORT_SET)
        img = Image(GOLDEN)
        dev = FakeDev()
        # Fake-Flash mit den beruehrten Units aus dem Backup seeden
        writes = mw.touched_units(__import__("flashimg").build_regions(model))
        for ub in writes:
            for off in range(0, UNIT, FRAME):
                blk = img.read(ub + off, FRAME)
                if blk is not None:
                    dev.flash[ub + off] = blk
        pre = dict(dev.flash)           # Snapshot VOR den Writes
        blocks = write_model(dev, model)
        self.assertTrue(blocks)
        noise = mismatch = 0
        for addr, blk in blocks:
            orig = pre.get(addr)        # Backup-Inhalt (Pre-Write)
            if orig is None:
                continue
            for k in range(FRAME):
                if orig[k] == blk[k]:
                    continue
                if (orig[k] & ~blk[k]) == 0:
                    noise += 1
                else:
                    mismatch += 1
        print("  golden-noop: %d Bloecke, mismatch=%d, noise=%d"
              % (len(blocks), mismatch, noise))
        self.assertEqual(mismatch, 0)
        bad, _ = verify_units(dev, blocks)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
