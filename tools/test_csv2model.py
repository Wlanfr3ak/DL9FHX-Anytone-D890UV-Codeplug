#!/usr/bin/env python3
"""Tests fuer csv2model.py — CPS-CSV -> flashimg-Modell (Phase 2b).

Zwei Ebenen:
  1. Synthetische Unit-Tests (immer, ohne Geraet)
  2. Golden-Test: CSV->Modell->encode == CPS-geschriebenes Geraete-Backup
     — skipt, wenn das Backup nicht vorhanden ist (export/ ist gitignored).
"""
import os
import struct
import tempfile
import unittest
from pathlib import Path

from csv2model import parse_import_set, cmd_goldendiff

GOLDEN = os.path.join(os.path.dirname(__file__), "..", "export",
                      "geraet-backups", "2026-12-11_nach-v0270-flash.img")
GOLDEN_CSVS = os.path.join(os.path.dirname(__file__), "..", "export",
                           "codeplug-nz", "import-set")


def qline(fields):
    return '"' + '","'.join(str(f) for f in fields) + '"\r\n'


CH_HDR = ["No.", "Channel Name", "Receive Frequency", "Transmit Frequency",
          "Channel Type", "Transmit Power", "Band Width", "CTCSS/DCS Decode",
          "CTCSS/DCS Encode", "Contact/Talk Group",
          "Contact/Talk Group Call Type", "Contact/Talk Group TG/DMR ID",
          "Radio ID", "Busy Lock/TX Permit", "Squelch Mode",
          "Optional Signal", "DTMF ID", "2Tone ID", "5Tone ID", "PTT ID",
          "RX Color Code", "Slot", "Scan List", "Receive Group List",
          "PTT Prohibit", "Reverse", "Digital Duplex", "Slot Suit",
          "AES Digital Encryption", "Digital Encryption",
          "Call Confirmation", "Talk Around(Simplex)", "Work Alone",
          "Custom CTCSS"]


def write_set(dirpath, ch_rows):
    """Minimales Import-Set fuer Tests schreiben. Zonen-/Scanlisten-Member
    werden aus den tatsaechlichen Kanalnamen (ohne VFOs) abgeleitet."""
    ix = {h: i for i, h in enumerate(CH_HDR)}
    names = [r[ix["Channel Name"]] for r in ch_rows
             if int(r[ix["No."]]) <= 4000]
    rxs = [r[ix["Receive Frequency"]] for r in ch_rows
           if int(r[ix["No."]]) <= 4000]
    txs = [r[ix["Transmit Frequency"]] for r in ch_rows
           if int(r[ix["No."]]) <= 4000]
    members = "|".join(names) + "|"
    rxpipe = "|".join(rxs) + "|"
    txpipe = "|".join(txs) + "|"
    first = names[0] if names else ""
    files = {
        "DMRTalkGroups.CSV":
            (["No.", "Radio ID", "Name", "Call Type", "Call Alert"],
             [[1, 262, "TG262 DL", "Group Call", "None"],
              [2, 9, "TG9 Lokal", "Group Call", "None"]]),
        "RadioIDList.CSV":
            (["No.", "Radio ID", "Name"], [[1, 2622581, "DL9FHX"]]),
        "ScanList.CSV":
            (["No.", "Scan List Name", "Scan Channel Member",
              "Scan Channel Member RX Frequency",
              "Scan Channel Member TX Frequency", "Scan Mode",
              "Priority Channel Select", "Priority Channel 1",
              "Priority Channel 1 RX Frequency",
              "Priority Channel 1 TX Frequency", "Priority Channel 2",
              "Priority Channel 2 RX Frequency",
              "Priority Channel 2 TX Frequency", "Revert Channel",
              "Look Back Time A[s]", "Look Back Time B[s]",
              "Dropout Delay Time[s]", "Dwell Time[s]"],
             [[1, "TEST SC", members, rxpipe, txpipe,
               "Off", "Off", first, rxs[0] if rxs else "", txs[0] if txs else "",
               first, rxs[0] if rxs else "", txs[0] if txs else "", "Selected",
               "1.5", "2.5", "2.9", "2.9"]]),
        "DMRReceiveGroupCallList.CSV":
            (["No.", "Group Name", "Contact", "Contact TG/DMR ID"],
             [[1, "RX TEST", "TG262 DL|TG9 Lokal", "262|9"]]),
        "DMRZone.CSV":
            (["No.", "Zone Name", "Zone Channel Member",
              "Zone Channel Member RX Frequency",
              "Zone Channel Member TX Frequency", "A Channel",
              "A Channel RX Frequency", "A Channel TX Frequency",
              "B Channel", "B Channel RX Frequency",
              "B Channel TX Frequency", "Zone Hide "],
             [[1, "TEST", members, rxpipe, txpipe,
               first, rxs[0] if rxs else "", txs[0] if txs else "",
               first, rxs[0] if rxs else "", txs[0] if txs else "", "0"]]),
        "Channel.CSV": (CH_HDR, ch_rows),
    }
    for name, (hdr, rows) in files.items():
        with open(dirpath / name, "w", encoding="utf-8", newline="") as fh:
            fh.write(qline(hdr))
            for r in rows:
                fh.write(qline(r))


def ch_row(no, name, rx, tx, ctype="D-Digital", power="Turbo", slot=2,
           cc=1, scan="TEST SC", rxg="RX TEST", contact="TG262 DL",
           ptt="Off", ct_enc="Off"):
    r = ["Off"] * len(CH_HDR)
    ix = {h: i for i, h in enumerate(CH_HDR)}
    r[ix["No."]] = no
    r[ix["Channel Name"]] = name
    r[ix["Receive Frequency"]] = rx
    r[ix["Transmit Frequency"]] = tx
    r[ix["Channel Type"]] = ctype
    r[ix["Transmit Power"]] = power
    r[ix["Band Width"]] = "12.5K"
    r[ix["CTCSS/DCS Decode"]] = "Off"
    r[ix["CTCSS/DCS Encode"]] = ct_enc
    r[ix["Contact/Talk Group"]] = contact
    r[ix["Radio ID"]] = "DL9FHX"
    r[ix["Squelch Mode"]] = "Carrier"
    r[ix["RX Color Code"]] = cc
    r[ix["Slot"]] = slot
    r[ix["Scan List"]] = scan
    r[ix["Receive Group List"]] = rxg
    r[ix["PTT Prohibit"]] = ptt
    r[ix["Custom CTCSS"]] = "131.8"
    return r


class TestParse(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, rows):
        write_set(self.dir, rows)
        return parse_import_set(self.dir)

    def test_basic_channel(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000")])
        ch = m["channels"][0]
        self.assertEqual(ch["rx_hz"], 439650000)
        self.assertEqual(ch["tx_hz"], 434650000)
        self.assertEqual(ch["mode"], 1)
        self.assertEqual(ch["power"], 3)
        self.assertEqual(ch["timeslot"], 1)      # Slot 2 -> ts 1
        self.assertEqual(ch["contact_index"], 0)  # TG262 DL ist Kontakt 0
        self.assertEqual(ch["scanlist_index"], 0)
        self.assertEqual(ch["grouplist_index"], 0)
        self.assertFalse(ch["rx_only"])

    def test_power_levels(self):
        rows = [ch_row(1, "P-LOW", "439.65000", "439.65000", power="Low"),
                ch_row(2, "P-MID", "439.65000", "439.65000", power="Mid"),
                ch_row(3, "P-HIGH", "439.65000", "439.65000", power="High"),
                ch_row(4, "P-TURBO", "439.65000", "439.65000", power="Turbo")]
        m = self.build(rows)
        self.assertEqual([c["power"] for c in m["channels"]], [0, 1, 2, 3])

    def test_ptt_prohibit_maps_rxonly(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000",
                               ptt="On")])
        self.assertTrue(m["channels"][0]["rx_only"])

    def test_ctcss_off_is_zero(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000")])
        self.assertEqual(m["channels"][0]["tx_ctcss"], 0)
        self.assertEqual(m["channels"][0]["rx_ctcss"], 0)

    def test_ctcss_tone_index(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000",
                               ct_enc="67.0")])
        self.assertEqual(m["channels"][0]["tx_ctcss"], 1)

    def test_trailing_space_stripped(self):
        # CPS strippt trailing Leerzeichen beim Import (empirisch)
        m = self.build([ch_row(1, "ABC ", "439.65000", "434.65000")])
        self.assertEqual(m["channels"][0]["name"], "ABC")

    def test_member_resolution_with_padding(self):
        # Zonen-Memberliste referenziert den ungestrippten Namen
        rows = [ch_row(1, "ABC ", "439.65000", "434.65000")]
        write_set(self.dir, rows)
        # Zone umschreiben: Member mit Padding
        with open(self.dir / "DMRZone.CSV", "w", encoding="utf-8",
                  newline="") as fh:
            fh.write(qline(["No.", "Zone Name", "Zone Channel Member",
                            "Zone Channel Member RX Frequency",
                            "Zone Channel Member TX Frequency", "A Channel",
                            "A Channel RX Frequency",
                            "A Channel TX Frequency", "B Channel",
                            "B Channel RX Frequency",
                            "B Channel TX Frequency", "Zone Hide "]))
            fh.write(qline([1, "TEST", "ABC |", "439.65000|", "434.65000|",
                            "ABC ", "439.65000", "434.65000", "ABC ",
                            "439.65000", "434.65000", "0"]))
        m = parse_import_set(self.dir)
        self.assertEqual(m["zones"][0]["members"], [0])

    def test_scanlist_prio_and_times(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000")])
        s = m["scanlists"][0]
        vals = struct.unpack("<7H", s["prio"])
        # scanmode 0, prio1/2 = chidx+1 = 1, times x10
        self.assertEqual(vals, (0, 1, 1, 15, 25, 29, 29))
        self.assertEqual(s["revert"], 0xFF)
        self.assertEqual(s["members"], [0])

    def test_vfo_indices(self):
        rows = [ch_row(1, "TEST-1", "439.65000", "434.65000"),
                ch_row(4001, "Channel VFO A", "433.07500", "433.07500",
                       ctype="A-Analog", slot=1),
                ch_row(4002, "Channel VFO B", "433.07500", "433.07500",
                       ctype="A-Analog", slot=1)]
        m = self.build(rows)
        self.assertEqual(len(m["channels"]), 1)
        self.assertEqual(len(m["vfos"]), 2)
        self.assertEqual(m["vfos"][0]["name"], "Channel VFO A")
        self.assertEqual(m["vfos"][1]["name"], "Channel VFO B")

    def test_rxgroup_members_are_contact_indices(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000")])
        self.assertEqual(m["grouplists"][0]["members"], [0, 1])

    def test_contact_and_radioid(self):
        m = self.build([ch_row(1, "TEST-1", "439.65000", "434.65000")])
        self.assertEqual(m["contacts"][0]["number"], 262)
        self.assertEqual(m["contacts"][0]["type"], 1)
        self.assertEqual(m["radioids"][0]["name"], "DL9FHX")
        self.assertEqual(m["radioids"][0]["number"], 2622581)


@unittest.skipUnless(os.path.exists(GOLDEN) and os.path.isdir(GOLDEN_CSVS),
                     "CPS-Golden-Backup/CSVs nicht vorhanden (export/ lokal)")
class TestGoldenCsvPath(unittest.TestCase):
    """Der Phase-2b-Golden-Test: CSV->Modell->encode == CPS-Bytes."""

    def test_zero_mismatch(self):
        self.assertEqual(cmd_goldendiff(GOLDEN_CSVS, GOLDEN), 0)

    def test_counts(self):
        m = parse_import_set(GOLDEN_CSVS)
        self.assertEqual(len(m["channels"]), 798)
        self.assertEqual(len(m["zones"]), 46)
        self.assertEqual(len(m["scanlists"]), 12)
        self.assertEqual(len(m["contacts"]), 43)
        self.assertEqual(len(m["grouplists"]), 41)
        self.assertEqual(len(m["vfos"]), 2)
        # RX-Banken (Onboarding 2)
        self.assertEqual(len(m["fm"]), 32)
        self.assertEqual(len(m["amair"]), 25)   # No. 257 (VFO) gefiltert
        self.assertEqual(len(m["amzones"]), 1)
        self.assertEqual(len(m["amzones"][0]["members"]), 25)
        self.assertEqual(m["amzones"][0]["a_pos"], 0)
        self.assertEqual(m["fm"][0]["name"], "SKIFM-WGU")
        # Roaming (Onboarding 3)
        self.assertEqual(len(m["roamchs"]), 30)
        self.assertEqual(len(m["roamzones"]), 30)
        self.assertEqual(m["roamchs"][0]["name"], "RM ZL2JA")
        self.assertEqual(m["roamchs"][0]["rx_hz"], 439237500)
        self.assertEqual(m["roamchs"][0]["tx_hz"], 434237500)
        self.assertEqual(m["roamchs"][0]["colorcode"], 1)
        self.assertEqual(m["roamchs"][0]["slot"], 1)
        self.assertEqual(m["roamzones"][0]["members"], [0])
        self.assertEqual(m["roamzones"][29]["members"], [29])
        self.assertEqual(m["fm"][0]["rx_hz"], 93600000)
        self.assertEqual(m["amair"][0]["name"], "WU MBZ RIVER")
        self.assertEqual(m["amair"][0]["rx_hz"], 120200000)


if __name__ == "__main__":
    unittest.main()
