#!/usr/bin/env python3
"""rdt_scanlist.py – Scanlisten direkt in eine AnyTone D890UV .rdt-Datei schreiben.

Der CPS-Einzelimport von ScanList.CSV ist defekt (VB6 runtime error 9/13),
daher wird die Scanlisten-Sektion binaer in ein vorhandenes .rdt injiziert.

Verifiziertes Format (docs/rdt-format.md):
  Die Scanlisten-Sektion (Count-Byte + Records) endet 9 Bytes vor dem
  ersten `10 d4 63`-Record; dazwischen liegen 4B Trailer
  `00 <u16> 00` und der 5B Folgeblock-Header `<id> <u16> <u16>`.
  Bei einer Datei ohne Scanlisten ist die Sektion nur das Count-Byte 00;
  es wird durch `Count + Records` ersetzt. Fallback fuer Dateien mit dem
  alten Layout (Sektion vor dem `10 d4 a3 cc`-Block): Signatur
  `11 02 00 06` (= Trailer-Datenbytes + Folgeblock-Start, nicht fix).
    u8    Listen-Anzahl
    u8    Padding (00)
  pro Liste (ab Position P):
    u8    Listen-Index (0-basiert)
    char* Name, ASCII, \0-terminiert
    u16   0000 (reserviert)
    u16LE Prio1 = Kanalindex+2   (0=Off, 1=Selected)
    u16LE Prio2 = Kanalindex+2
    u8    00
    4xu8  Timing x10: LookBackA, LookBackB, Dropout, Dwell
    3xu8  00
    u8    Member-Anzahl
    je Member 3 Bytes: u8 Flag(00) + u16LE Kanalindex

Existierende Scanlisten in der Datei werden ersetzt.
Header-Groessenfeld @5 wird aktualisiert (= Dateigroesse-14).

Aufruf:
  python tools/rdt_scanlist.py BASE.rdt ScanList.CSV OUT.rdt
"""
import csv
import re
import struct
import sys

ANCHOR = b'\x11\x02\x00\x06'
CH_REGION = (200, 340000)


def load_channels_by_name(data):
    """Name -> Kanalindex aus den eingebetteten Kanal-Records lesen.

    Namen sind auf 16 Zeichen gekappt; bei exakt 16 Zeichen fehlt die
    \\0-Terminierung (naechstes Feld folgt direkt, z. B. \\x01)."""
    m = {}
    for mo in re.finditer(rb'[\x20-\x7e]{3,16}[\x00\x01]', data[CH_REGION[0]:CH_REGION[1]]):
        N = CH_REGION[0] + mo.start()
        name = mo.group()[:-1]
        if len(name) < 16 and mo.group()[-1] != 0:
            continue  # nur volle 16-Zeichen-Namen duerfen unterminiert enden
        idx = struct.unpack_from('<H', data, N - 48)[0]
        if idx < 4000 and data[N - 42] <= 2:  # Kanaltyp-Feld als Sanity-Check (beobachtet: 0/1/2)
            m.setdefault(name.decode(), []).append(idx)
    return m


def parse_section(data, end):
    """Bestehende Scanlisten-Sektion vor Position `end` zuruecklesen."""
    # Alle Kandidaten-Starts rueckwaerts suchen: u8 count gefolgt von
    # parsbaren Records, die bei `end` enden. Validierung gegen
    # Fehl-Positive (Index-Bytes koennen wie ein count aussehen):
    # Record-Index muss streng monoton steigen (CPS vergibt Listen-IDs;
    # bei Fragmenten alter Listen sind sie NICHT nullbasiert, z. B. 4,5),
    # Name nur druckbares ASCII.
    # Gewaehlt wird der FRUEHESTE gueltige Start = echte Sektion.
    best = None
    for s in range(end - 3, max(0, end - 60000), -1):
        n = data[s]
        if not (1 <= n <= 100):
            continue
        p = s + 1  # count u8, Records folgen direkt
        ok = True
        last_idx = -1
        for i in range(n):
            try:
                if not (last_idx < data[p] <= 0xFE):
                    ok = False
                    break
                last_idx = data[p]
                z = data.index(0, p + 1)      # u8 idx + Name
                if z - p - 1 > 16 or not all(0x20 <= c < 0x7f for c in data[p + 1:z]):
                    ok = False
                    break
                p = z + 1 + 7 + 4 + 3          # felder+timing+pad
                cnt = data[p]
                p += 1 + 3 * cnt
            except (IndexError, ValueError):
                ok = False
                break
        if ok and end - 1 <= p <= end:
            best = (s, n, p)
    if best:
        return best
    return None, 0, None


def build_record(idx, name, members, prio1, prio2, times):
    # CPS lehnt Dateien mit Scanlisten-Namen >15 Zeichen beim Oeffnen ab
    name = name[:15]
    r = bytes([idx]) + name.encode('ascii', 'replace') + b'\x00'
    r += b'\x00\x00'
    r += struct.pack('<H', prio1) + struct.pack('<H', prio2) + b'\x00'
    r += bytes(times) + b'\x00\x00\x00'
    r += bytes([len(members)])
    r += b''.join(b'\x00' + struct.pack('<H', mi) for mi in members)
    return r


def prio_value(token, name2idx):
    """CSV-Prio-Feld -> gespeicherter Wert (idx+2; 0=Off, 1=Selected)."""
    token = token.strip()
    if not token or token == 'Off':
        return 0
    if token == 'Selected':
        return 1
    if token in name2idx:
        return name2idx[token] + 2
    print(f'WARN: Prio-Kanal nicht im .rdt: {token!r} -> Off')
    return 0


def tenths(s):
    return int(round(float(s.replace(',', '.')) * 10))


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 1
    base_path, csv_path, out_path = argv[1:]
    data = open(base_path, 'rb').read()

    # Primaerer Anker (verifiziert am CPS-Diff 2026-12-09.rdt vs.
    # 2026-12-09-manual.rdt): die Scanlisten-Sektion endet exakt 9 Bytes
    # vor dem ersten `10 d4 63`-Record – 4B Trailer `00 <u16> 00` + 5B
    # Folgeblock-Header `<id> <u16> <u16>`. Bei einer Datei ohne
    # Scanlisten ist die Sektion ein einzelnes Count-Byte 00.
    sec_start = sec_end = None
    p63 = data.find(b'\x10\xd4\x63')
    if p63 > 9:
        end = p63 - 9
        sec_start, old_count, sec_end = parse_section(data, end)
        if sec_start is not None:
            print(f'Sektion @{sec_start}-{sec_end}, ersetze {old_count} Liste(n)')
        elif data[end - 1] == 0:
            sec_start, sec_end = end - 1, end
            print(f'leere Scanlisten-Sektion @{sec_start}')
        else:
            sec_start = None

    # Fallback: altes Layout ohne `10 d4 63`-Nachfolger (z. B. Backup-
    # Dateien, bei denen die Sektion direkt vor dem `10 d4 a3 cc`-Block
    # liegt) – Signatur `11 02 00 06`.
    if sec_start is None:
        p_end = data.find(ANCHOR)
        if p_end < 0:
            print('FEHLER: Scanlisten-Position nicht gefunden '
                  '(kein 10 d4 63-Block, kein 11 02 00 06-Anker)')
            return 1
        sec_start, old_count, sec_end = parse_section(data, p_end)
        if sec_start is None:
            sec_start, sec_end = p_end - 2, p_end - 1
            print(f'Anker @{p_end}, keine alten Listen')
        else:
            print(f'Anker @{p_end}, ersetze {old_count} alte Liste(n)')

    name2idx = {k: v[0] for k, v in load_channels_by_name(data).items()}

    lists = []
    with open(csv_path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            name = row['Scan List Name'].strip()
            members = []
            missing = []
            for mname in row['Scan Channel Member'].split('|'):
                mname = mname.strip()
                if not mname:
                    continue
                if mname in name2idx:
                    members.append(name2idx[mname])
                else:
                    missing.append(mname)
            if missing:
                print(f'WARN {name}: {len(missing)} Member nicht im .rdt: {missing[:5]}')
            times = [tenths(row[c]) for c in (
                'Look Back Time A[s]', 'Look Back Time B[s]',
                'Dropout Delay Time[s]', 'Dwell Time[s]')]
            lists.append((name, members,
                          prio_value(row['Priority Channel 1'], name2idx),
                          prio_value(row['Priority Channel 2'], name2idx),
                          times))

    section = bytes([len(lists)])
    for i, (name, members, p1, p2, times) in enumerate(lists):
        rec = build_record(i, name, members, p1, p2, times)
        section += rec
        print(f'  Liste {i}: {name} ({len(members)} Member, {len(rec)} B)')

    out = data[:sec_start] + section + data[sec_end:]
    out = out[:5] + struct.pack('<I', len(out) - 14) + out[9:]
    open(out_path, 'wb').write(out)
    print(f'OK: {len(lists)} Scanlisten -> {out_path} ({len(out)} B)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
