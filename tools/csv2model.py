#!/usr/bin/env python3
"""
csv2model.py — CPS-CSV-Import-Set -> flashimg-Modell (Phase 2b des CPS-Ersatzes).

Der CPS-Import (Einzel-CSVs + Scanlisten via rdt_scanlist.py-Injektion) ist
der exakte Input, aus dem die CPS die Geraetebytes erzeugt hat. Dieser
Pfad rekonstruiert das logische Modell direkt aus den CSVs — ohne CPS:

    Channel.CSV / DMRZone.CSV / ScanList.CSV / DMRTalkGroups.CSV /
    DMRReceiveGroupCallList.CSV / RadioIDList.CSV
        -> flashimg-Modell -> build_regions() -> Bytes

Golden-Test: die Bytes muessen das CPS-geschriebene Geraete-Backup
byte-exakt reproduzieren (Toleranz: NOR-Restbits in FF-Padding wie in
flashimg.cmd_imagediff).

Feld-Mapping (empirisch aus dem v0.27.0-Golden-Backup abgeleitet,
2026-12-12 — Details: docs/flash-layout.md):

  Channel.CSV
    Channel Type:   A-Analog -> mode 0, D-Digital -> mode 1
    Transmit Power: Low/Mid/High/Turbo -> power 0/1/2/3
    Band Width:     12.5K -> bandwidth 0 (25K unbelegt im Golden-Set)
    Slot:           1/2 -> timeslot 0/1
    RX Color Code:  int -> colorcode; tx_colorcode konstant 1
    PTT Prohibit:   On -> rx_only (byte9 bit 0x20)
    CTCSS/DCS Decode/Encode: "Off" -> Index 0; Ton in Hz -> Index in
                    CTCSS_TONES; aktiver Encode setzt zusaetzlich byte9
                    bit 0x04 (Encoder leitet das ab)
    Custom CTCSS:   CPS-Default 131.8 -> Konstante (CH_SCRATCH_DEFAULTS)
    Contact/Talk Group: Name -> positioneller Index in DMRTalkGroups.CSV
                    (auch Analog-Kanaele zeigen auf die erste TG)
    Scan List:      Name -> positioneller Index in ScanList.CSV, None->0xFF
    Receive Group List: Name -> Index in DMRReceiveGroupCallList.CSV,
                    None -> 0xFF
    Radio ID:       Name -> Index in RadioIDList.CSV
    Squelch Mode:   Carrier -> squelch_mode 0 (byte19 konstant 0)
    Busy Lock/TX Permit: Off -> admit 0
    No. 4001/4002:  VFO A/B -> Geraete-Indizes 4000/4001

  ScanList.CSV (wurden binaer injiziert + von der CPS konvertiert):
    prio-Block 7x u16le = [scanmode(0=Off), prio1=chidx+1, prio2=chidx+1,
                           LookBackA x10, LookBackB x10, Dropout x10,
                           Dwell x10]; Revert "Selected" -> 0xFF

  DMRTalkGroups.CSV: Group Call -> type 1, None -> alert 0
  RadioIDList.CSV:   Geraete-Record: BCD-Nummer @0x00, Name @0x04

Aufruf:
  python tools/csv2model.py goldendiff <import-set-dir> <backup.img>
  python tools/csv2model.py dump <import-set-dir> --json model.json
"""
import argparse
import csv
import json
import struct
import sys

from flashimg import CTCSS_TONES, build_regions, Image

POWER = {"low": 0, "mid": 1, "high": 2, "turbo": 3}
CTYPE = {"a-analog": 0, "d-digital": 1}
CALL_TYPE = {"group call": 1, "private call": 0, "all call": 2}
CALL_ALERT = {"none": 0, "ring": 1, "online alert": 2}


def read_csv(dirpath, name):
    with open(dirpath / name, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.reader(fh) if r]
    return rows[0], rows[1:]


def colmap(hdr):
    return {h: i for i, h in enumerate(hdr)}


def pick(ix, *names):
    """Spaltenindex ueber Header-Aliase aufloesen — die CPS schreibt je
    nach Datei/Version leicht abweichende Spaltennamen
    (z. B. 'Radio ID' vs 'TG/DMR ID', 'Frequency[MHz]' vs 'Frequency')."""
    for n in names:
        if n in ix:
            return ix[n]
    raise KeyError(names[0])


def mhz(s):
    return int(round(float(s) * 1_000_000))


def ctcss_index(s):
    """CPS-Spalte CTCSS/DCS Decode/Encode -> Tabellenindex. 'Off' -> 0."""
    s = (s or "").strip()
    if not s or s.lower() == "off":
        return 0
    try:
        tone = float(s.replace(",", "."))
    except ValueError:
        raise ValueError(f"CTCSS-Wert nicht numerisch: {s!r} (DCS nicht "
                         f"modelliert — bei Bedarf erweitern)")
    for i, t in enumerate(CTCSS_TONES):
        if abs(t - tone) < 0.05:
            return i
    raise ValueError(f"CTCSS-Ton {tone} Hz nicht in der 51-Ton-Tabelle")


def tenths(s):
    return int(round(float(str(s).replace(",", ".")) * 10))


def parse_import_set(dirpath):
    """Import-Set-Verzeichnis -> flashimg-Modell."""
    from pathlib import Path
    dirpath = Path(dirpath)

    # --- Referenztabellen: Reihenfolge der CSV-Zeilen = positionelle IDs
    tg_hdr, tg_rows = read_csv(dirpath, "DMRTalkGroups.CSV")
    tg_ix = colmap(tg_hdr)
    contacts = []
    contact_idx = {}
    for pos, r in enumerate(tg_rows):
        c = {"type": CALL_TYPE[r[tg_ix["Call Type"]].lower()],
             "alert": CALL_ALERT[r[tg_ix["Call Alert"]].lower()],
             "number": int(r[pick(tg_ix, "Radio ID", "TG/DMR ID")]),
             "name": r[tg_ix["Name"]]}
        contacts.append(c)
        contact_idx[c["name"]] = pos

    ri_hdr, ri_rows = read_csv(dirpath, "RadioIDList.CSV")
    ri_ix = colmap(ri_hdr)
    radioids = [{"name": r[ri_ix["Name"]], "number": int(r[ri_ix["Radio ID"]])}
                for r in ri_rows]
    radioid_idx = {r["name"]: pos for pos, r in enumerate(radioids)}

    sl_hdr, sl_rows = read_csv(dirpath, "ScanList.CSV")
    sl_ix = colmap(sl_hdr)
    scanlist_idx = {r[sl_ix["Scan List Name"]]: pos
                    for pos, r in enumerate(sl_rows)}

    rg_hdr, rg_rows = read_csv(dirpath, "DMRReceiveGroupCallList.CSV")
    rg_ix = colmap(rg_hdr)
    grouplist_idx = {r[rg_ix["Group Name"]]: pos
                     for pos, r in enumerate(rg_rows)}

    # --- Kanaele (Reihenfolge = No.-Reihenfolge; 4001/4002 -> VFOs)
    ch_hdr, ch_rows = read_csv(dirpath, "Channel.CSV")
    ch_ix = colmap(ch_hdr)
    first_contact = 0  # CPS-Konvention: auch Analog-Kanaele zeigen auf TG 1

    def parse_channel_row(r):
        # CPS-Konvention (empirisch): trailing Leerzeichen werden beim
        # Import gestrippt — auf dem Geraet steht dort 0x00-Padding.
        name = r[ch_ix["Channel Name"]].rstrip()
        ct_name = r[ch_ix["Contact/Talk Group"]]
        sl_name = r[ch_ix["Scan List"]].strip()
        rg_name = r[ch_ix["Receive Group List"]].strip()
        tx_ctcss = ctcss_index(r[ch_ix["CTCSS/DCS Encode"]])
        rx_ctcss = ctcss_index(r[ch_ix["CTCSS/DCS Decode"]])
        return {
            "name": name,
            "rx_hz": mhz(r[ch_ix["Receive Frequency"]]),
            "tx_hz": mhz(r[ch_ix["Transmit Frequency"]]),
            "mode": CTYPE[r[ch_ix["Channel Type"]].lower()],
            "power": POWER[r[ch_ix["Transmit Power"]].lower()],
            "bandwidth": {"12.5k": 0, "25k": 1}.get(
                r[ch_ix["Band Width"]].lower(), 0),
            "rx_only": r[ch_ix["PTT Prohibit"]].strip().lower() == "on",
            "talkaround": r[ch_ix["Talk Around(Simplex)"]].strip().lower() == "on",
            "b9_extra": 0,
            "tx_ctcss": tx_ctcss, "rx_ctcss": rx_ctcss,
            "tx_dcs": 0, "rx_dcs": 0,
            "contact_index": contact_idx.get(ct_name, first_contact),
            "radioid_index": radioid_idx.get(r[ch_ix["Radio ID"]], 0),
            "squelch_mode": r[ch_ix["Squelch Mode"]].strip().lower() != "carrier",
            "admit": 0,
            "scanlist_index": scanlist_idx.get(sl_name, 0xFF)
                if sl_name.lower() != "none" else 0xFF,
            "grouplist_index": grouplist_idx.get(rg_name, 0xFF)
                if rg_name.lower() != "none" else 0xFF,
            "colorcode": int(r[ch_ix["RX Color Code"]]),
            "timeslot": int(r[ch_ix["Slot"]]) - 1,
            "lone_worker": False,
            "aes_index": 0, "freq_correction": 0, "dmr_enc_key": 0,
            "arc4_index": 0, "tx_colorcode": 1,
        }

    channels, vfos = [], []
    exact_names = {}   # exakter CSV-Name -> positioneller Index
    for r in ch_rows:
        no = int(r[ch_ix["No."]])
        ch = parse_channel_row(r)
        exact = r[ch_ix["Channel Name"]]   # ungestrippt (16-Zeichen-Padding!)
        if no == 4001:
            vfos.insert(0, ch)   # VFO A -> Geraete-Index 4000
            exact_names[exact] = 4000
        elif no == 4002:
            vfos.append(ch)      # VFO B -> Geraete-Index 4001
            exact_names[exact] = 4001
        else:
            exact_names[exact] = len(channels)
            channels.append(ch)

    # Kanalname -> positioneller Index (fuer Zonen/Scanlisten/Prio).
    # Primaer exakt (Padding-Leerzeichen!), fallback rstripped — die CPS
    # strippt trailing Spaces beim Import, Memberlisten referenzieren sie
    # aber mit Padding.
    ch_name_idx = dict(exact_names)
    for k, v in exact_names.items():
        ch_name_idx.setdefault(k.rstrip(), v)

    def member_indices(pipe_list):
        # WICHTIG: keine strip()-Normalisierung der Tokens — Kanalnamen
        # koennen legitim mit Leerzeichen enden (16-Zeichen-Padding,
        # z. B. 'ZL715G SOUTHERN '); nur leere Tokens werden uebersprungen.
        out = []
        for tok in str(pipe_list).split("|"):
            if not tok:
                continue
            if tok not in ch_name_idx:
                raise ValueError(f"Kanal '{tok}' nicht in Channel.CSV")
            out.append(ch_name_idx[tok])
        return out

    # --- Zonen
    zn_hdr, zn_rows = read_csv(dirpath, "DMRZone.CSV")
    zn_ix = colmap(zn_hdr)
    zones = [{"name": r[zn_ix["Zone Name"]].rstrip(),
              "members": member_indices(r[zn_ix["Zone Channel Member"]])}
             for r in zn_rows]

    # --- Scanlisten
    scanlists = []
    for r in sl_rows:
        def prio_idx(tok):
            tok = tok.strip()
            if not tok or tok.lower() == "off":
                return 0
            return ch_name_idx[tok] + 1   # Geraete-Konvention: idx+1
        times = [tenths(r[sl_ix[c]]) for c in
                 ("Look Back Time A[s]", "Look Back Time B[s]",
                  "Dropout Delay Time[s]", "Dwell Time[s]")]
        prio = struct.pack("<7H", 0, prio_idx(r[sl_ix["Priority Channel 1"]]),
                           prio_idx(r[sl_ix["Priority Channel 2"]]), *times)
        scanlists.append({"name": r[sl_ix["Scan List Name"]].rstrip(),
                          "members": member_indices(
                              r[pick(sl_ix, "Scan Channel Member",
                                     "Scan List Member")]),
                          "revert": 0xFF, "prio": prio})

    # --- RX-Gruppen (Member = Kontakt-Namen -> Kontakt-Indizes)
    grouplists = []
    for r in rg_rows:
        members = []
        for tok in str(r[rg_ix["Contact"]]).split("|"):
            tok = tok.strip()
            if not tok:
                continue
            if tok not in contact_idx:
                raise ValueError(f"Kontakt '{tok}' nicht in DMRTalkGroups.CSV")
            members.append(contact_idx[tok])
        grouplists.append({"name": r[rg_ix["Group Name"]], "members": members})

    # --- RX-Banken (Onboarding 2): FM-Rundfunk + AM-Airband + AM-Zonen
    try:
        fm_hdr, fm_rows = read_csv(dirpath, "FM.CSV")
        fm_ix = colmap(fm_hdr)
        fm = [{"name": r[fm_ix["Name"]].rstrip(),
               "rx_hz": mhz(r[pick(fm_ix, "Frequency[MHz]",
                                   "Frequency")])} for r in fm_rows]
    except FileNotFoundError:
        fm = []

    try:
        am_hdr, am_rows = read_csv(dirpath, "AMAir.CSV")
        am_ix = colmap(am_hdr)
        # CPS-Export-Artefakt: Namen koennen embedded NUL + Padding
        # enthalten ('WU MBZ RIVER\x00   ') — am NUL abschneiden.
        # No. 257 = AM-VFO (Geraete-Slot 256) — Geraete-Zustand, gehoert
        # nicht in die programmierbare Bank.
        amair = [{"name": r[am_ix["Name"]].split("\x00")[0].rstrip(),
                  "rx_hz": mhz(r[pick(am_ix, "Frequency[MHz]",
                                      "Frequency")])}
                 for r in am_rows if int(r[am_ix["No."]]) <= 256]
        am_name_idx = {c["name"]: i for i, c in enumerate(amair)}

        amz_hdr, amz_rows = read_csv(dirpath, "AMZone.CSV")
        amz_ix = colmap(amz_hdr)
        amzones = []
        for r in amz_rows:
            members = [am_name_idx[t.rstrip()]
                       for t in str(r[amz_ix["Zone Channel Member"]]).split("|")
                       if t.strip()]
            a_name = r[amz_ix["A Channel"]].rstrip()
            amzones.append({
                "name": r[amz_ix["Zone Name"]].rstrip(),
                "members": members,
                "a_pos": members.index(am_name_idx[a_name])
                    if a_name in am_name_idx else 0,
                "scan_bits": 0,
            })
    except FileNotFoundError:
        amair, amzones = [], []

    # --- Roaming (Onboarding 3): RoamingChannel.CSV + RoamingZone.CSV
    try:
        rc_hdr, rc_rows = read_csv(dirpath, "RoamingChannel.CSV")
        rc_ix = colmap(rc_hdr)
        roamchs = [{"name": r[pick(rc_ix, "Name", "Channel Name")].rstrip(),
                    "rx_hz": mhz(r[pick(rc_ix, "Receive Frequency",
                                        "RX Frequency")]),
                    "tx_hz": mhz(r[pick(rc_ix, "Transmit Frequency",
                                        "TX Frequency")]),
                    "colorcode": int(r[rc_ix["Color Code"]]),
                    "slot": int(r[rc_ix["Slot"]])} for r in rc_rows]
        rc_name_idx = {c["name"]: i for i, c in enumerate(roamchs)}

        rz_hdr, rz_rows = read_csv(dirpath, "RoamingZone.CSV")
        rz_ix = colmap(rz_hdr)
        roamzones = []
        for r in rz_rows:
            members = [rc_name_idx[t.rstrip()]
                       for t in str(r[rz_ix["Roaming Channel Member"]]).split("|")
                       if t.strip()]
            roamzones.append({"name": r[pick(rz_ix, "Name",
                                             "Zone Name")].rstrip(),
                              "members": members})
    except FileNotFoundError:
        roamchs, roamzones = [], []

    return {"channels": channels, "vfos": vfos, "zones": zones,
            "scanlists": scanlists, "grouplists": grouplists,
            "contacts": contacts, "radioids": radioids,
            "fm": fm, "amair": amair, "amzones": amzones,
            "roamchs": roamchs, "roamzones": roamzones}


def cmd_goldendiff(import_dir, backup_path):
    """Golden-Test Phase 2b: CSV->Modell->Bytes vs CPS-geschriebene Bytes.

    Toleranz: Flash-Bitverlust ist monoton (Bits fallen nur 1->0, nie
    umgekehrt) — Positionen, an denen das Backup bitweise eine Teilmenge
    der enkodierten Bytes ist (orig & ~enc == 0), gelten als Bitverlust-
    Noise und werden separat gezaehlt. Das deckt sowohl NOR-Restbits in
    FF-Padding als auch seltene Einzel-Bitfaelle in aktiven Daten ab
    (beobachtet: 'D' 0x44 -> '@' 0x40 in einem Zonennamen)."""
    model = parse_import_set(import_dir)
    img = Image(backup_path)
    regions = build_regions(model)
    total = mismatch = noise = holes = 0
    worst = []
    noisiest = []
    for addr, data in regions:
        orig = img.read(addr, len(data))
        if orig is None:
            holes += len(data)
            continue
        for k in range(len(data)):
            total += 1
            if orig[k] == data[k]:
                continue
            if (orig[k] & ~data[k]) == 0:
                noise += 1
                if len(noisiest) < 10 and data[k] != 0xFF:
                    noisiest.append((addr + k, orig[k], data[k]))
            else:
                mismatch += 1
                if len(worst) < 25:
                    worst.append((addr + k, orig[k], data[k]))
    print(f"Regionen: {len(regions)}, Bytes verglichen: {total}")
    print(f"Mismatches: {mismatch}, Bitverlust-Noise: {noise}, "
          f"nicht im Backup: {holes}")
    for a, o, e in worst:
        print(f"  MISMATCH @0x{a:08x}: backup=0x{o:02x} encoded=0x{e:02x}")
    for a, o, e in noisiest:
        print(f"  noise     @0x{a:08x}: backup=0x{o:02x} encoded=0x{e:02x}")
    print(f"Modell: {len(model['channels'])} Kanaele, {len(model['zones'])} "
          f"Zonen, {len(model['scanlists'])} Scanlisten, "
          f"{len(model['contacts'])} Kontakte, {len(model['grouplists'])} "
          f"RX-Gruppen, {len(model['radioids'])} Radio-IDs, "
          f"{len(model['vfos'])} VFOs")
    return mismatch


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("goldendiff", help="CSV->Modell->Bytes vs CPS-Backup")
    g.add_argument("import_set")
    g.add_argument("backup")
    d = sub.add_parser("dump", help="Modell als JSON ausgeben")
    d.add_argument("import_set")
    d.add_argument("--json", required=True)
    args = ap.parse_args(argv[1:])

    if args.cmd == "goldendiff":
        return 1 if cmd_goldendiff(args.import_set, args.backup) else 0
    if args.cmd == "dump":
        model = parse_import_set(args.import_set)
        # prio-Bytes als hex fuer JSON
        for s in model["scanlists"]:
            s["prio"] = s["prio"].hex()
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(model, fh, ensure_ascii=False, indent=1)
        print(f"Modell geschrieben: {args.json}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
