#!/usr/bin/env python3
"""test_settings.py — Tests fuer den Settings-Codec (Region-Onboarding 1).

Golden-Referenz: Geraete-Backup 2026-12-11_034340 (pre-minwrite, exakt der
Stand nach den ersten zwei erfolgreichen HW-Writes)."""

import os
import unittest

from flashimg import Image
from settings import (SETTINGS_BASE, SETTINGS_LEN, FIELD_LAYOUT,
                      NEVER_PATCH_MAIN_OFFSETS, ALLOWED_WRITE_OFFSETS,
                      decode_settings, encode_settings, apply_overrides,
                      build_settings_writes, assert_settings_write_permitted,
                      SettingsGuardError)

GOLDEN = os.path.join(os.path.dirname(__file__), os.pardir,
                      "export", "geraet-backups",
                      "2026-12-11_034340_D890UV_V100_pre-minwrite.img")


def golden_seg():
    img = Image(GOLDEN)
    return img.read(SETTINGS_BASE, SETTINGS_LEN)


@unittest.skipUnless(os.path.exists(GOLDEN), "Golden-Backup nicht vorhanden")
class TestGolden(unittest.TestCase):
    def setUp(self):
        self.seg = golden_seg()
        self.model = decode_settings(self.seg)

    def test_roundtrip_byte_exact(self):
        self.assertEqual(encode_settings(self.model), self.seg)

    def test_double_roundtrip_stable(self):
        enc = encode_settings(self.model)
        self.assertEqual(encode_settings(decode_settings(enc)), enc)

    def test_decode_power_on_lines(self):
        self.assertEqual(self.model["power_on_line1"], "WELCOME")
        self.assertEqual(self.model["power_on_line2"], "ANYTONE")
        self.assertEqual(self.model["password_digits"], "")
        self.assertFalse(self.model["fields"]["powerOnPasswordEnabled"])

    def test_decode_aprs_hw_values(self):
        a = self.model["aprs"]
        self.assertEqual(a["manual_tx_interval"], 40)      # CPS-CSV: 40
        self.assertEqual(a["auto_tx_seconds"], 0)          # aus
        self.assertEqual(a["fixed_location_beacon"], 1)
        self.assertEqual((a["fix_lat_deg"], a["fix_lat_min"]), (39, 55))
        self.assertEqual((a["fix_lon_deg"], a["fix_lon_min"]), (175, 3))
        # 8 Slots auf VFO-A (CPS-No. 4001 -> wire 4000), TG 5057, private
        for s in a["slots"]:
            self.assertEqual(s["channel"], 4000)
            self.assertEqual(s["channel_name"], "VFO-A")
            self.assertEqual(s["tg"], 5057)
            self.assertEqual(s["call_type"], 0)
            self.assertEqual(s["timeslot"], 0)

    def test_decode_gps_roam_hw_values(self):
        # GPSRoaming.CSV Zeile 1: Zone 1, 39°55.95'S 175°3.12'E, 15000 m.
        # Geraet rundet Minuten auf Ganze (55.95 -> 56, 3.12 -> 3).
        g = self.model["gps_roam"][0]
        self.assertEqual((g["on"], g["zone"]), (1, 1))
        self.assertEqual((g["lat_deg"], g["lat_min"], g["lat_ns"]), (39, 56, 1))
        self.assertEqual((g["lon_deg"], g["lon_min"], g["lon_ew"]), (175, 3, 0))
        self.assertEqual(g["radius_m"], 15000)
        self.assertEqual(sum(1 for r in self.model["gps_roam"] if r["on"]), 30)

    def test_decode_filters_hw_values(self):
        # CPS-CSV: alle 32 Filter aus, SSID 16, kein Callsign
        for f in self.model["filters"]:
            self.assertEqual((f["enabled"], f["callsign"], f["ssid"]), (0, "", 16))


class TestEncoder(unittest.TestCase):
    def setUp(self):
        self.seg = golden_seg() if os.path.exists(GOLDEN) else None
        if self.seg is None:
            self.skipTest("Golden-Backup nicht vorhanden")
        self.model = decode_settings(self.seg)

    def test_mutation_line1_roundtrip(self):
        apply_overrides(self.model, {"line1": "DMR-NZ"})
        enc = encode_settings(self.model)
        self.assertEqual(decode_settings(enc)["power_on_line1"], "DMR-NZ")
        # nur die Line1-Spanne darf sich unterscheiden
        assert_settings_write_permitted(self.seg, enc)
        diffs = [i for i in range(SETTINGS_LEN) if self.seg[i] != enc[i]]
        self.assertTrue(all(0x0900 <= i < 0x0920 for i in diffs))

    def test_mutation_aprs_slot(self):
        apply_overrides(self.model, {"aprs.slot1.tg": 262994})
        enc = encode_settings(self.model)
        self.assertEqual(decode_settings(enc)["aprs"]["slots"][0]["tg"], 262994)
        assert_settings_write_permitted(self.seg, enc)

    def test_mutation_main_field_masked(self):
        apply_overrides(self.model, {"showTimeSlot": True})
        enc = encode_settings(self.model)
        m2 = decode_settings(enc)
        self.assertTrue(m2["fields"]["showTimeSlot"])
        # Nachbarbits in +0x110 unberuehrt
        self.assertEqual(m2["fields"]["showChannelType"],
                         self.model["fields"]["showChannelType"])

    def test_noop_override_writes_nothing(self):
        apply_overrides(self.model, {"line1": "WELCOME"})
        self.assertEqual(encode_settings(self.model), self.seg)

    def test_password_pairing_rule(self):
        with self.assertRaises(SettingsGuardError):
            apply_overrides(self.model, {"password": "1234"})
        with self.assertRaises(SettingsGuardError):
            apply_overrides(self.model, {"powerOnPasswordEnabled": True})
        with self.assertRaises(SettingsGuardError):
            apply_overrides(self.model, {"powerOnPasswordEnabled": True,
                                         "password": ""})
        apply_overrides(self.model, {"powerOnPasswordEnabled": True,
                                     "password": "12345678"})
        enc = encode_settings(self.model)
        m2 = decode_settings(enc)
        self.assertEqual(m2["password_digits"], "12345678")
        self.assertTrue(m2["fields"]["powerOnPasswordEnabled"])

    def test_unknown_override_refused(self):
        with self.assertRaises(SettingsGuardError):
            apply_overrides(self.model, {"noSuchField": 1})

    def test_u8_range_validated(self):
        apply_overrides(self.model, {"maxVolume": 300})
        with self.assertRaises(ValueError):
            encode_settings(self.model)


class TestWriteGuards(unittest.TestCase):
    def setUp(self):
        self.seg = golden_seg() if os.path.exists(GOLDEN) else None
        if self.seg is None:
            self.skipTest("Golden-Backup nicht vorhanden")

    def test_layout_disjoint_from_never_patch(self):
        for entry in FIELD_LAYOUT:
            self.assertNotIn(entry[1], NEVER_PATCH_MAIN_OFFSETS)

    def test_zoneab_not_writable(self):
        # ZoneA/B-Tabellen (+0x400..+0x800) gehoeren zum Codeplug-Write
        for off in (0x400, 0x600, 0x7FF):
            self.assertNotIn(off, ALLOWED_WRITE_OFFSETS)

    def test_guard_rejects_state_byte_forgery(self):
        # Simuliere einen Encoder-Fehler: Never-Patch-Byte +0x15 veraendert
        forged = bytearray(self.seg)
        forged[0x15] ^= 0x01
        with self.assertRaises(SettingsGuardError):
            assert_settings_write_permitted(self.seg, bytes(forged))

    def test_guard_rejects_zoneab_write(self):
        forged = bytearray(self.seg)
        forged[0x400] = 0x01
        with self.assertRaises(SettingsGuardError):
            assert_settings_write_permitted(self.seg, bytes(forged))

    def test_guard_accepts_clean_encode(self):
        model = decode_settings(self.seg)
        apply_overrides(model, {"line2": "D890UV", "aprs.manual_tx_interval": 30})
        assert_settings_write_permitted(self.seg, encode_settings(model))

    def test_build_writes_single_region(self):
        model = decode_settings(self.seg)
        writes = build_settings_writes(model)
        self.assertEqual(len(writes), 1)
        addr, data = writes[0]
        self.assertEqual(addr, SETTINGS_BASE)
        self.assertEqual(len(data), SETTINGS_LEN)
        # komplett in Erase-Unit 0x3500000
        self.assertEqual(addr // 0x40000, (addr + len(data) - 1) // 0x40000)

    def test_write_model_end_to_end_simulation(self):
        """write_model mit Settings-Overrides gegen ein Fake-Geraet, das mit
        dem Golden-Backup-Stand initialisiert ist: nur Unit 0x3500000 wird
        beruehrt, Verify ist byte-exakt, Session-Semantik eingehalten."""
        from test_minwrite import FakeDev
        from minwrite import write_model, verify_units, touched_units
        from flashimg import build_regions
        img = Image(GOLDEN)
        dev = FakeDev()
        # echtes Modell aus dem Import-Set (gleicher Stand wie die CSVs,
        # mit denen das Geraet geflasht wurde)
        import_set = os.path.join(os.path.dirname(__file__), os.pardir,
                                  "export", "codeplug-nz", "import-set")
        if not os.path.isdir(import_set):
            self.skipTest("Import-Set nicht vorhanden")
        from csv2model import parse_import_set
        model = parse_import_set(import_set)
        # Fake-Flash: alle vom Modell beruehrten Units + Settings-Unit mit
        # dem echten Backup seeden -> Codeplug-Regionen diffen zu null,
        # nur die Settings-Aenderung bleibt uebrig
        seed = set(touched_units(build_regions(model))) | {0x3500000}
        for ub in seed:
            for off in range(0, 0x40000, 16):
                blk = img.read(ub + off, 16)
                if blk is not None:
                    dev.flash[ub + off] = blk
        blocks = write_model(dev, model,
                             settings_overrides={"line1": "DMR-NZ"})
        units = {b[0] // 0x40000 * 0x40000 for b in blocks}
        # Settings-Unit zwingend dabei; 0x3600000/0x3980000 diffen gegen
        # genau dieses Backup legitimerweise (Verschleisszelle Zone-8-Name
        # + Backup ist PRE-Bitmap-Polaritaetsfix)
        self.assertIn(0x3500000, units)
        self.assertLessEqual(units, {0x3500000, 0x3600000, 0x3980000})
        bad, _noise = verify_units(dev, blocks)
        self.assertEqual(bad, [])
        # Ziel-Bytes im Fake-Flash: "DMR-NZ" UTF-16LE @ 0x3500900
        got = dev.read(0x3500900, 16)
        self.assertEqual(got[:12], "DMR-NZ".encode("utf-16-le"))
        # Co-Resident erhalten: Power-On-Line2 unveraendert
        self.assertEqual(dev.read(0x3500920, 16)[:14],
                         "ANYTONE".encode("utf-16-le"))


if __name__ == "__main__":
    unittest.main()
