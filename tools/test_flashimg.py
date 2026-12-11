#!/usr/bin/env python3
"""Tests fuer flashimg.py — Codec logisches Modell <-> Flash-Bytes.

Zwei Ebenen:
  1. Synthetische Unit-Tests (immer, ohne Geraet)
  2. Golden-Test gegen das CPS-geschriebene Geraete-Backup — skipt, wenn
     das Backup nicht vorhanden ist (export/ ist gitignored; der Test ist
     lokal reproduzierbar, solange das Backup existiert).
"""
import os
import struct
import unittest

from flashimg import (CH_SIZE, SCAN_SIZE, GRP_SIZE, TG_SIZE, ZONE_MEM_SIZE,
                      freq_decode, freq_encode, bcd_id_decode, bcd_id_encode,
                      wide_field, wide_decode, bitmap_bytes, le16,
                      decode_channel, encode_channel,
                      decode_scanlist, encode_scanlist,
                      decode_contact, encode_contact, encode_contact_id_table,
                      decode_fm, encode_fm, decode_amair, encode_amair,
                      decode_amzone, encode_amzone,
                      decode_roamch, encode_roamch,
                      decode_roamzone, encode_roamzone,
                      decode_satellite, encode_satellite, SAT_TAIL_MARKER,
                      build_regions, decode_image, cmd_imagediff, BM_CONTACT,
                      BM_AMAIR, BM_AMZONE, AMZONE_ACH, AMZONE_SCAN,
                      BM_ROAMCH, BM_ROAMZONE)

GOLDEN = os.path.join(os.path.dirname(__file__), "..", "export",
                      "geraet-backups", "2026-12-11_nach-v0270-flash.img")


class TestPrimitives(unittest.TestCase):
    def test_freq_hw_vector(self):
        # HW-verifiziert: PRS-01 auf dem Geraet = 476.425 MHz (NZ PRS)
        self.assertEqual(freq_decode(bytes.fromhex("47642500")), 476425000)
        self.assertEqual(freq_encode(476425000), bytes.fromhex("47642500"))

    def test_freq_roundtrip(self):
        for hz in (446006250, 439650000, 145800000, 600000):
            self.assertEqual(freq_decode(freq_encode(hz)), hz)

    def test_bcd_id_hw_vector(self):
        # HW-verifiziert: eigene ID im Geraete-Flash (protokoll.md)
        self.assertEqual(bcd_id_encode(2622581), bytes.fromhex("02622581"))
        self.assertEqual(bcd_id_decode(bytes.fromhex("02622581"), 0), 2622581)

    def test_wide_field(self):
        self.assertEqual(wide_field("AB", 16), b"A\x00B\x00" + b"\x00" * 28)
        self.assertEqual(len(wide_field("X" * 20, 16)), 32)  # hart gekappt
        self.assertEqual(wide_decode(wide_field("ZL2AB", 16), 0, 16), "ZL2AB")


def make_channel(**kw):
    base = dict(name="TEST-1", rx_hz=439650000, tx_hz=434650000, mode=1,
                power=2, bandwidth=0, rx_only=False, talkaround=False,
                b9_extra=0, tx_ctcss=0, rx_ctcss=0, tx_dcs=0, rx_dcs=0,
                contact_index=5, radioid_index=0, squelch_mode=False,
                admit=0, scanlist_index=0xFF, grouplist_index=0xFF,
                colorcode=1, timeslot=1, lone_worker=False, aes_index=0,
                freq_correction=0, dmr_enc_key=0, arc4_index=0,
                tx_colorcode=1)
    base.update(kw)
    return base


class TestChannel(unittest.TestCase):
    def test_roundtrip_semantic(self):
        ch = make_channel()
        rec = encode_channel(ch)
        self.assertEqual(len(rec), CH_SIZE)
        d = decode_channel(rec)
        for k in ("name", "rx_hz", "tx_hz", "mode", "power", "colorcode",
                  "timeslot", "contact_index", "scanlist_index"):
            self.assertEqual(d[k], ch[k], k)

    def test_tx_offset_semantics(self):
        # Repeater negativ: tx = rx - off (HW-verifiziert: ISS-Kanal)
        ch = make_channel(rx_hz=145800000, tx_hz=145200000)
        rec = encode_channel(ch)
        self.assertEqual(freq_decode(rec[4:8]), 600000)
        self.assertEqual((rec[8] >> 6) & 3, 2)

    def test_simplex_rx_copy_quirk(self):
        # CPS-Quirk (HW-verifiziert): Simplex schreibt RX-Kopie ins Offset-Feld
        ch = make_channel(rx_hz=446006250, tx_hz=446006250)
        rec = encode_channel(ch)
        self.assertEqual(rec[4:8], rec[0:4])
        self.assertEqual((rec[8] >> 6) & 3, 0)

    def test_brick_guard_b1(self):
        # B1: digitaler Kanal mit Kontakt-Index 0xFFFFFFFF ist verboten
        ch = make_channel(contact_index=0xFFFFFFFF)
        with self.assertRaises(ValueError):
            encode_channel(ch)

    def test_scratch_defaults(self):
        rec = encode_channel(make_channel())
        self.assertEqual(rec[0x10], 0x26)   # customCTCSS 131.8 Hz x10
        self.assertEqual(rec[0x34], 0x08)
        self.assertEqual(rec[0x66], 0x01)
        self.assertEqual(rec[0x6B], 0xFF)


class TestScanlist(unittest.TestCase):
    def test_padding_pattern(self):
        # HW-verifiziert: Slots 50..79 = 0x0000 Werksmuell, sonst 0xFFFF
        s = dict(name="SC", members=[10, 20], revert=0xFF,
                 prio=b"\x00" * 14)
        rec = encode_scanlist(s)
        self.assertEqual(struct.unpack_from("<H", rec, 0x30)[0], 10)
        self.assertEqual(struct.unpack_from("<H", rec, 0x30 + 2)[0], 20)
        for i in range(2, 50):
            self.assertEqual(struct.unpack_from("<H", rec, 0x30 + 2 * i)[0],
                             0xFFFF, i)
        for i in range(50, 80):
            self.assertEqual(struct.unpack_from("<H", rec, 0x30 + 2 * i)[0],
                             0x0000, i)
        for i in range(80, 100):
            self.assertEqual(struct.unpack_from("<H", rec, 0x30 + 2 * i)[0],
                             0xFFFF, i)
        self.assertEqual(rec[0xF9:], b"\xff" * (SCAN_SIZE - 0xF9))

    def test_decode_stops_at_terminator(self):
        s = dict(name="SC", members=[5, 6, 7], revert=0xFF, prio=b"\x00" * 14)
        d = decode_scanlist(encode_scanlist(s))
        self.assertEqual(d["members"], [5, 6, 7])
        self.assertEqual(d["name"], "SC")

    def test_channel_zero_is_valid_member(self):
        s = dict(name="SC", members=[0, 1], revert=0xFF, prio=b"\x00" * 14)
        d = decode_scanlist(encode_scanlist(s))
        self.assertEqual(d["members"], [0, 1])


class TestContact(unittest.TestCase):
    def test_record(self):
        c = dict(type=1, alert=0, number=262, name="DL/HH")
        rec = encode_contact(c)
        self.assertEqual(rec[0], 1)
        self.assertEqual(rec[2:6], bcd_id_encode(262))
        self.assertEqual(wide_decode(rec, 6, 16), "DL/HH")

    def test_contact_bitmap_inverted(self):
        # HW-belegegt 2026-12-11: Kontakt-Bitmap bit=1 heisst Slot FREI
        regions = dict((a, d) for a, d in build_regions(
            {"channels": [], "vfos": [], "zones": [], "scanlists": [],
             "grouplists": [], "radioids": [],
             "contacts": [dict(type=1, alert=0, number=262, name="A")]}))
        bm = regions[BM_CONTACT]
        self.assertEqual(bm[0] & 1, 0)            # Slot 0 belegt -> bit 0
        self.assertEqual(bm[0] & 2, 2)            # Slot 1 frei   -> bit 1

    def test_id_table_sorted(self):
        # HW-verifiziert (Golden-Backup): (bcd_id << 1) | isGroup @0,
        # Index @4, 8 B stride, sortiert nach ID, FFx8-Terminator
        contacts = [dict(type=1, alert=0, number=262, name="A"),
                    dict(type=0, alert=0, number=9, name="B"),
                    dict(type=1, alert=0, number=530, name="C")]
        tab = encode_contact_id_table(contacts)
        e0, e2 = tab[0:8], tab[16:24]
        # sortiert nach ID: 9, 262, 530
        v0, i0 = struct.unpack("<II", e0)
        v2, i2 = struct.unpack("<II", e2)
        # bcd_id_encode(9) = 00 00 00 09 -> int 9; type 0 = private -> bit 0
        self.assertEqual(v0, (9 << 1) | 0)
        self.assertEqual(i0, 1)
        # bcd_id_encode(530) = 00 00 05 30 -> int 0x530 = 1328
        self.assertEqual(v2, (0x530 << 1) | 1)  # type 1 = group -> bit 1
        self.assertEqual(i2, 2)
        self.assertEqual(tab[24:32], b"\xff" * 8)  # Terminator


class TestRxBanks(unittest.TestCase):
    """FM-Rundfunk + AM-Airband + AM-Zonen (Region-Onboarding 2).
    Byte-Muster HW-verifiziert gegen Backup 2026-12-11."""

    def test_fm_record(self):
        c = dict(name="SKIFM-WGU", rx_hz=93600000)
        rec = encode_fm(c)
        # 93.6 MHz in 100-Hz-BCD: bytes 00 93 60 00 (HW-verifiziert)
        self.assertEqual(rec[0:4], bytes([0x00, 0x93, 0x60, 0x00]))
        self.assertEqual(decode_fm(rec)["rx_hz"], 93600000)
        self.assertEqual(decode_fm(rec)["name"], "SKIFM-WGU")
        self.assertEqual(len(rec), 0x40)

    def test_fm_roundtrip_bytes(self):
        # encode(decode(hw-bytes)) == hw-bytes
        hw = bytes([0x00, 0x93, 0x60, 0x00]) + "SKIFM-WGU".encode(
            "utf-16-le") + b"\x00" * (0x40 - 4 - 18)
        self.assertEqual(encode_fm(decode_fm(hw), template=hw), hw)

    def test_amair_record(self):
        c = dict(name="WU MBZ RIVER", rx_hz=120200000)
        rec = encode_amair(c)
        # 120.2 MHz in 10-Hz-BCD: bytes 12 02 00 00 (HW-verifiziert)
        self.assertEqual(rec[0:4], bytes([0x12, 0x02, 0x00, 0x00]))
        self.assertEqual(decode_amair(rec)["rx_hz"], 120200000)
        self.assertEqual(decode_amair(rec)["name"], "WU MBZ RIVER")

    def test_amzone_record(self):
        z = dict(name="AIRBAND", members=list(range(25)))
        rec = encode_amzone(z)
        self.assertEqual(wide_decode(rec, 0, 17), "AIRBAND")
        self.assertEqual(le16(rec, 0x22), 0)          # Member 0
        self.assertEqual(le16(rec, 0x22 + 24 * 2), 24)
        self.assertEqual(le16(rec, 0x22 + 25 * 2), 0xFFFF)  # Terminator
        self.assertEqual(decode_amzone(rec)["members"], list(range(25)))

    def test_amzone_helper_tables_0x10_bytes(self):
        # CPS schreibt fix 0x10 Bytes je Hilfstabelle (HW-verifiziert)
        regions = dict((a, d) for a, d in build_regions(
            {"channels": [], "vfos": [], "zones": [], "scanlists": [],
             "grouplists": [], "radioids": [], "contacts": [],
             "fm": [], "amair": [dict(name="X", rx_hz=120000000)],
             "amzones": [dict(name="Z", members=[0], a_pos=0,
                              scan_bits=0)]}))
        self.assertEqual(len(regions[AMZONE_ACH]), 0x10)
        self.assertEqual(len(regions[AMZONE_SCAN]), 0x10)
        # positive Bitmaps: Bit 0 gesetzt = belegt
        self.assertEqual(regions[BM_AMAIR][0] & 1, 1)
        self.assertEqual(regions[BM_AMZONE][0] & 1, 1)


class TestRoaming(unittest.TestCase):
    """Roaming-Kanaele + -Zonen (Region-Onboarding 3).
    Byte-Muster HW-verifiziert gegen Backup 2026-12-11."""

    def test_roamch_record(self):
        c = dict(name="RM ZL2JA", rx_hz=439237500, tx_hz=434237500,
                 colorcode=1, slot=1)
        rec = encode_roamch(c)
        # HW-Bytes: 43 92 37 50 | 43 42 37 50 | 01 00 | Name
        self.assertEqual(rec[0:4], bytes([0x43, 0x92, 0x37, 0x50]))
        self.assertEqual(rec[4:8], bytes([0x43, 0x42, 0x37, 0x50]))
        self.assertEqual(rec[8], 1)          # Color Code
        self.assertEqual(rec[9], 0)          # Slot 1 -> wire 0
        d = decode_roamch(rec)
        self.assertEqual(d["rx_hz"], 439237500)
        self.assertEqual(d["tx_hz"], 434237500)
        self.assertEqual(d["slot"], 1)
        self.assertEqual(d["name"], "RM ZL2JA")
        self.assertEqual(len(rec), 0x40)

    def test_roamch_tx_full_freq(self):
        # TX steht als VOLLE Frequenz im Record (kein Offset) —
        # auch ueber 440 MHz normal kodiert (HW: 44 44 00 00 = 444.4 MHz)
        c = dict(name="X", rx_hz=439400000, tx_hz=444400000,
                 colorcode=2, slot=1)
        rec = encode_roamch(c)
        self.assertEqual(rec[4:8], bytes([0x44, 0x44, 0x00, 0x00]))

    def test_roamzone_record(self):
        z = dict(name="ZL1TPD", members=[29])
        rec = encode_roamzone(z)
        self.assertEqual(rec[0], 29)         # 0-basiger Kanalindex
        self.assertEqual(rec[1], 0xFF)       # Terminator
        self.assertEqual(wide_decode(rec, 0x40, 0x10), "ZL1TPD")
        self.assertEqual(len(rec), 0x80)     # kein Slice-Shrink
        self.assertEqual(decode_roamzone(rec)["members"], [29])

    def test_roaming_bitmaps_positive(self):
        regions = dict((a, d) for a, d in build_regions(
            {"channels": [], "vfos": [], "zones": [], "scanlists": [],
             "grouplists": [], "radioids": [], "contacts": [],
             "roamchs": [dict(name="R", rx_hz=439000000, tx_hz=434000000,
                              colorcode=1, slot=1)],
             "roamzones": [dict(name="Z", members=[0])]}))
        self.assertEqual(regions[BM_ROAMCH][0] & 1, 1)
        self.assertEqual(regions[BM_ROAMZONE][0] & 1, 1)


class TestSatellite(unittest.TestCase):
    """Satelliten-Keps (Region-Onboarding 4) — 0x200-B-Records @0x4a80000.
    Byte-Muster HW-verifiziert gegen Backup 2026-12-11 (AO-27-Record)."""

    # echte Geraete-Bytes, Satellit 0 (AO-27)
    HW_SAT0 = (
        b'AO-27\x00ka24205.55911311  .00000386 98.7863 258.7100 0007917'
        b' 339.8780  20.2089 14.3052826160781\x00\x00\x00'
        b'\x0c\x7f\x9a\x02\xa8\x8c\xde\x00\x00\x00\x00\x00\x00\x00\x00\x00'
        b'\x91\xf8\x05\x08\x00\x00\x00\x00')

    def test_decode_hw_bytes(self):
        rec = self.HW_SAT0 + b"\xff" * (0x200 - len(self.HW_SAT0))
        s = decode_satellite(rec)
        self.assertEqual(s["name"], "AO-27")   # NUL-terminiert, Stale 'ka' ignoriert
        self.assertEqual(s["epoch"], "24205.55911311")
        self.assertEqual(s["mm_deriv"], ".00000386")
        self.assertEqual(s["inclination"], "98.7863")
        self.assertEqual(s["raan"], "258.7100")
        self.assertEqual(s["eccentricity"], "0007917")
        self.assertEqual(s["arg_perigee"], "339.8780")
        self.assertEqual(s["mean_anomaly"], "20.2089")
        self.assertEqual(s["mean_motion"], "14.30528261")
        self.assertEqual(s["rev_number"], "60781")
        # 436.795 MHz / 145.85 MHz — stimmt mit AO-27-Publikdaten ueberein
        self.assertEqual(s["rx_hz"], 436795000)
        self.assertEqual(s["tx_hz"], 145850000)
        self.assertEqual(s["ctcss_enc"], 0)

    def test_encode_golden_template(self):
        # encode(decode(hw)) mit raw-Template == hw, inkl. Stale-Bytes
        rec = self.HW_SAT0 + b"\xff" * (0x200 - len(self.HW_SAT0))
        s = decode_satellite(rec)
        self.assertEqual(encode_satellite(s, template=s["raw"]), rec)

    def test_encode_fresh_ff_tail(self):
        # frischer Write: Bytes ab 0x78 bleiben FF (werden nie programmiert)
        s = dict(decode_satellite(self.HW_SAT0 + b"\xff" * (0x200 - 0x78)))
        s.pop("raw")
        rec = encode_satellite(s)
        self.assertEqual(rec[0x78:], b"\xff" * (0x200 - 0x78))
        self.assertEqual(rec[5:8], b"\x00\x00\x00")  # Name NUL-padded
        self.assertEqual(rec[0x70:0x78], SAT_TAIL_MARKER)

    def test_freq_deci_hz_le(self):
        # Frequenzen sind u32 LE in 10-Hz-Einheiten, KEIN BCD
        rec = self.HW_SAT0 + b"\xff" * (0x200 - 0x78)
        rx, tx = struct.unpack_from("<II", rec, 0x60)
        self.assertEqual(rx, 43679500)
        self.assertEqual(tx, 14585000)


class TestBitmaps(unittest.TestCase):
    def test_lsb_first(self):
        bm = bitmap_bytes(3, 250)
        self.assertEqual(bm[0], 0b00000111)
        self.assertEqual(bm[1], 0)

    def test_extra_bits(self):
        bm = bitmap_bytes(2, 4096, extra=(4000, 4001))
        self.assertTrue(bm[4000 // 8] & (1 << (4000 % 8)))
        self.assertTrue(bm[4001 // 8] & (1 << (4001 % 8)))

    def test_brick_guard_b2(self):
        # B2: Kanaele ohne Zonen sind ein Brick-Pfad
        model = dict(channels=[make_channel()], vfos=[], zones=[],
                     scanlists=[], grouplists=[], contacts=[], radioids=[])
        with self.assertRaises(ValueError):
            build_regions(model)


@unittest.skipUnless(os.path.exists(GOLDEN),
                     "CPS-Golden-Backup nicht vorhanden (export/ ist lokal)")
class TestGoldenImage(unittest.TestCase):
    """Der zentrale Golden-Test: decode(CPS-Geraete-Backup) -> build_regions
    reproduziert die CPS-geschriebenen Bytes byte-exakt."""

    def test_imagediff_zero_mismatch(self):
        self.assertEqual(cmd_imagediff(GOLDEN), 0)

    def test_decode_counts(self):
        m = decode_image(GOLDEN)
        self.assertEqual(len(m["channels"]), 798)
        self.assertEqual(len(m["zones"]), 46)
        self.assertEqual(len(m["scanlists"]), 12)
        self.assertEqual(len(m["contacts"]), 43)


if __name__ == "__main__":
    unittest.main()
