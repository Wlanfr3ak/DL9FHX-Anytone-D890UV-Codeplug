#!/usr/bin/env python3
"""
cpsgen.py – Codeplug-Generator für Anytone D890UV (FW 1.04)

Subcommands:
  fetch    Region recherchieren -> export/candidates.json + export/review.html
  build    Auswahl -> CPS-CSV-Dateien nach export/YYYY-MM-DD-codeplug/
  listregions   Bundesland-Zentroiden anzeigen

Aufruf (im Projektroot):
  python tools/cpsgen.py fetch --region "Nürnberg" --radius-km 60
  python tools/cpsgen.py build --selection export/selection.json
"""
import argparse, csv, html, io, json, math, os, re, shutil, sys, unicodedata
from pathlib import Path
from urllib.parse import quote

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent


def _factory_dir():
    """Neuestes CPS-Werksexport-Verzeichnis unter 'Factory Config/'
    (Ordner sind datumspräfixiert YYYY-MM-DD -> lexikographisch sortierbar).
    Fallback: der ursprünglich dokumentierte Pfad."""
    base = ROOT / "Factory Config"
    if base.exists():
        cands = sorted(p for p in base.iterdir()
                       if p.is_dir() and "factory-settings" in p.name)
        if cands:
            return cands[-1]
    return base / "2026-09-25-export-all-factory-settings"


FACTORY_DIR = _factory_dir()
DATA_DIR = ROOT / "data"
EXPORT_DIR = ROOT / "export"
CONFIG_PATH = ROOT / "config" / "codeplug.yaml"

RELAIS_URL = "https://relaislisten.darc.de/cgi-bin/relais.pl"
RADIOID_RPTRS_URL = "https://radioid.net/static/rptrs.json"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
# Offizielle NZ-Amateurfunk-Lizenzen (vhf.nz; taeglich aus RSM generiert).
# DARC-Ersatzquelle fuer dxcc=zl: relaislisten.darc.de ist meldebasiert
# und fuer NZ veraltet (u. a. das am 3.1.2024 abgeschaltete analoge
# National-System-Relais "Wanganui 9875" 439.875 MHz -> heute ZL-TRBO-DMR
# 439.2375 MHz) bzw. liefert der CGI-Endpunkt fuer fremde dxcc aktuell
# nur die DE-Default-Liste.
LICENCES_NZ_URL = "https://vhf.nz/maps/licences.csv"

# dxcc -> Laendername(n) im Feld "country" von radioid.net (lowercase).
# radioid.net ist weltweit und hat keine Koordinaten -> der Laenderfilter
# ist die einzige Vorselektion, bevor die Staedte geokodiert werden.
DXCC_COUNTRY = {
    "dl": ["germany"], "oe": ["austria"], "hb9": ["switzerland"],
    "on": ["belgium"], "pa": ["netherlands"], "lx": ["luxembourg"],
    "f": ["france"], "i": ["italy"], "g": ["united kingdom", "england"],
    "sm": ["sweden"], "oh": ["finland"], "oz": ["denmark"],
    "la": ["norway"], "sp": ["poland"], "ok": ["czech republic"],
    "zl": ["new zealand"], "vk": ["australia"],
}

# Nominatim-Geocoding-Cache (radioid.net liefert keine Koordinaten);
# regenerierbar, liegt im gitignorierten export/-Ordner.
GEOCACHE_PATH = EXPORT_DIR / ".geocache.json"
UA = {"User-Agent": "d890uv-codeplug-tool/0.4 (amateur radio codeplug generator)"}

# Bundesland -> ungefaehrer Mittelpunkt (lat, lon) fuer Umkreissuche
BUNDESLAND_CENTER = {
    "bayern": (49.0, 11.4), "baden-württemberg": (48.7, 9.4), "baden-wuerttemberg": (48.7, 9.4),
    "nordrhein-westfalen": (51.4, 7.6), "niedersachsen": (52.7, 9.3), "hessen": (50.6, 9.0),
    "rheinland-pfalz": (50.0, 7.3), "sachsen": (51.0, 13.4), "sachsen-anhalt": (51.9, 11.7),
    "thüringen": (50.9, 11.0), "thueringen": (50.9, 11.0), "brandenburg": (52.4, 13.0),
    "berlin": (52.52, 13.4), "hamburg": (53.55, 10.0), "schleswig-holstein": (54.2, 9.7),
    "mecklenburg-vorpommern": (53.8, 12.7), "saarland": (49.4, 6.9), "bremen": (53.08, 8.8),
}

# DMR-Default-TGs, die pro DMR-Relais als Kanal erzeugt werden
DMR_TS1_TG = 262   # TG262 = Deutschlandweit
DMR_TS2_TG = 9     # TG9 = Lokal

# Config-Wert (power) -> CPS-Spalte "Transmit Power"
POWER = {"low": "Low", "mid": "Mid", "high": "High", "turbo": "Turbo"}

BANDS = [(144.0, 148.0, "2m"), (430.0, 440.0, "70cm")]


# ---------------------------------------------------------------- helpers

def locator_to_latlon(loc):
    """4-/6-stelliger Maidenhead-Locator -> (lat, lon) Feldmitte."""
    loc = (loc or "").strip().upper()
    if len(loc) < 4:
        return None, None
    A = ord("A")
    lon = (ord(loc[0]) - A) * 20 - 180 + int(loc[2]) * 2 + 1.0
    lat = (ord(loc[1]) - A) * 10 - 90 + int(loc[3]) + 0.5
    if len(loc) >= 6:
        lon += (ord(loc[4]) - A) / 12.0 - 1.0 + 1.0 / 24
        lat += (ord(loc[5]) - A) / 24.0 - 0.5 + 1.0 / 48
    return lat, lon


def latlon_to_locator(lat, lon):
    """lat/lon -> 6-stelliger Maidenhead-Locator."""
    lon += 180.0; lat += 90.0
    c = "ABCDEFGHIJKLMNOPQRSTUVWX"
    field_lon = int(lon / 20); field_lat = int(lat / 10)
    sq_lon = int((lon - field_lon * 20) / 2); sq_lat = int((lat - field_lat * 10) / 1)
    sub_lon = int((lon - field_lon * 20 - sq_lon * 2) * 12)
    sub_lat = int((lat - field_lat * 10 - sq_lat * 1) * 24)
    return (c[field_lon] + c[field_lat] + str(sq_lon) + str(sq_lat)
            + c[sub_lon] + c[sub_lat])


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def dms_to_deg(s):
    """'49&deg;33'N' -> 49.55 ; '00&deg;00'N' -> None."""
    s = html.unescape(s).strip()
    m = re.match(r"(\d+)°(\d+)'([NSEW])", s)
    if not m:
        return None
    d = int(m.group(1)) + int(m.group(2)) / 60.0
    if m.group(3) in "SW":
        d = -d
    if d == 0.0:
        return None
    return round(d, 5)


def de_freq(s):
    """'439,125' -> 439.125 ; '431,5250' -> 431.525"""
    s = s.strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def geocode(name):
    """Stadt/Bundesland -> (lat, lon) via Nominatim; Bundesland-Tabelle zuerst."""
    key = name.strip().lower()
    if key in BUNDESLAND_CENTER:
        return BUNDESLAND_CENTER[key], "bundesland-tabelle"
    r = requests.get(NOMINATIM_URL,
                     params={"q": name, "countrycodes": "de", "format": "json", "limit": 1},
                     headers=UA, timeout=20)
    r.raise_for_status()
    res = r.json()
    if not res:
        raise SystemExit(f"Geocoding fehlgeschlagen für '{name}' – "
                         f"ggf. in der Config regions[].locator setzen.")
    return (float(res[0]["lat"]), float(res[0]["lon"])), "nominatim"


def norm_name(s, maxlen=16):
    s = html.unescape(str(s)).upper()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Z0-9 .\-/]", "", s).replace("/", "-")
    return s.strip()[:maxlen] or "CH"


# ---------------------------------------------------------------- fetch

def fetch_darc(locator, radius_km, dxcc="dl"):
    """relaislisten.darc.de -> Liste analoger + DMR-Relais."""
    params = {
        "sel": "gridsq", "gs": locator, "kmmls": str(radius_km), "dxcc": dxcc,
        "printas": "csv", "maxgateways": "500",
        "type_fr": "1", "type_dm": "1", "type_ds": "0", "type_el": "0",
        "type_il": "0", "type_ho": "0", "type_fhs": "0", "type_ws": "0",
        "type_baken": "0", "type_dl3el": "1", "quelle": "y",
    }
    # Die DB wird stuendlich ~5 Min. nach der vollen Stunde neu aufgebaut und
    # ist dann kurz nicht erreichbar -> Retry mit Backoff.
    import time
    last_err = None
    for attempt, wait in enumerate([0, 20, 60]):
        if wait:
            print(f"  Retry {attempt} in {wait}s (DB-Refresh-Fenster?)")
            time.sleep(wait)
        try:
            r = requests.get(RELAIS_URL, params=params, headers=UA, timeout=120)
            r.raise_for_status()
            break
        except requests.RequestException as ex:
            last_err = ex
    else:
        raise SystemExit(f"relaislisten.darc.de nicht erreichbar: {last_err}")
    r = r  # noqa
    # Antwort ist Latin-1/cp1252 mit gemischten HTML-Entities.
    # WICHTIG: erst html.unescape (Entities wie &#252; enthalten ';'),
    # dann erst nach ';' splitten, sonst verschieben sich die Spalten.
    r.encoding = "cp1252"
    out = []
    for line in r.text.splitlines()[1:]:
        line = html.unescape(line.replace("<br>", "")).strip().strip('"')
        if not line:
            continue
        f = [x.strip() for x in line.split(";")]
        if len(f) < 11:
            continue
        call, qrg, inp, loc, info = f[0], de_freq(f[1]), de_freq(f[2]), f[3], f[4]
        lat, lon = dms_to_deg(f[5]), dms_to_deg(f[6])
        ctcss_or_cc, node, flag = f[7].strip(), f[8].strip(), (f[10] if len(f) > 10 else "")
        if qrg is None:
            continue
        band = next((b for lo, hi, b in BANDS if lo <= qrg <= hi), None)
        if not band:
            continue  # Geraet ist VHF/UHF only
        is_dmr = bool(re.match(r"^CC\d+", ctcss_or_cc)) or flag == "M"
        entry = {
            "service": "dmr" if is_dmr else "analog",
            "callsign": call, "rx_freq": qrg,
            "tx_freq": inp if inp is not None else qrg,
            "city": info, "locator": loc, "lat": lat, "lon": lon,
            "band": band, "flag": flag, "verified": True, "note": "",
        }
        if is_dmr:
            m = re.match(r"^CC(\d+)", ctcss_or_cc)
            entry["color_code"] = int(m.group(1)) if m else 1
            bm = re.search(r"BM#(\d+)", node)
            entry["bm_id"] = int(bm.group(1)) if bm else None
            entry["network"] = ("BrandMeister" if bm else
                                "DMRplus" if re.search(r"DM#\d+", node) else "")
        else:
            # DARC-Format: "67,0Hz" (Komma-Dezimal); viele Relais ohne Ton
            m = re.match(r"^(\d+(?:[,.]\d+)?)\s*Hz", ctcss_or_cc)
            entry["ctcss"] = m.group(1).replace(",", ".") if m else ""
            if node:
                entry["note"] = node
        out.append(entry)
    return out


# Namensmarken digitaler Relais in der NZ-Lizenzliste (die Liste kodiert
# den Betriebsmode NICHT). DMR/TRBO/MMDVM/NXDN usw. sind rein digital;
# "Voice & D-Star"- / P25-Mischrelais bleiben als Analog-Kanal nutzbar.
DIGITAL_NAME_RE = re.compile(
    r"(dmr|trbo|mmdvm|nxdn|m17|fusion|pocsag|digital)", re.I)
DIGITAL_VOICELESS_RE = re.compile(r"(d-?star|dstar|p25)", re.I)


def fetch_licences_nz(lat, lon, radius_km):
    """Offizielle NZ-Lizenzliste (vhf.nz licences.csv) -> analoge Relais.

    Ersatz fuer relaislisten.darc.de bei dxcc=zl: Die DARC-Liste ist
    meldebasiert und fuer NZ veraltet - u. a. fuehrte sie das analoge
    National-System-Relais "Wanganui 9875" (439.875 MHz, Landguard
    Bluff) weiter, das am 3.1.2024 durch das ZL-TRBO-DMR-Relais
    (439.2375 MHz) ersetzt wurde. licences.csv enthaelt nur aktuell
    lizenzierte Standorte inkl. Koordinaten -> abgeschaltete Relais
    fehlen automatisch, die Umkreissuche laeuft lokal.

    Digital-Systeme werden nicht als Analog-Kanal uebernommen:
    a) Namensfilter (DMR/TRBO/MMDVM/NXDN/..., D-Star/P25 nur ohne
       "Voice"-Bestandteil) und b) Abgleich mit radioid.net: gleiche
       QRG UND Standortnaehe <= 45 km -> dasselbe System; dessen
       DMR-Kanaele liefert fetch_radioid sauber mit CC/Netz/TGs.
       Analog-Link-Verbunde ("Linked to ...") bleiben ausdruecklich
       analog, auch wenn ein gleichfrequentes DMR-System existiert.
    """
    r = requests.get(LICENCES_NZ_URL, headers=UA, timeout=120)
    r.raise_for_status()
    dmr_by_freq = {}
    for e in fetch_radioid("zl"):
        dmr_by_freq.setdefault(e["rx_freq"], []).append(e)
    out = []
    for row in csv.DictReader(io.StringIO(r.text)):
        if (row.get("Type") or "").strip() != "Amateur Repeater":
            continue  # Beacons, Digipeater (APRS), ATV
        try:
            qrg = float((row.get("Frequency") or "").strip())
        except ValueError:
            continue
        band = next((b for lo, hi, b in BANDS if lo <= qrg <= hi), None)
        if not band:
            continue  # Geraet ist VHF/UHF only (6 m/33 cm/23 cm/HF raus)
        try:
            rlat, rlon = float(row["Latitude"]), float(row["Longitude"])
        except (TypeError, ValueError):
            continue
        d = haversine_km(lat, lon, rlat, rlon) if lat is not None else None
        if d is not None and d > radius_km:
            continue
        name = (row.get("Name") or "").strip()
        if DIGITAL_NAME_RE.search(name):
            continue
        if DIGITAL_VOICELESS_RE.search(name) and \
                not re.search(r"voice|analog|fm", name, re.I):
            continue
        notes = (row.get("Notes") or "")
        if qrg in dmr_by_freq and "linked" not in notes.lower():
            digital = False
            for de in dmr_by_freq[qrg]:
                if de.get("lat") is None:
                    pos = geocode_place(
                        f"{de['city'].split(',')[0]}, new zealand")
                    if pos:
                        de["lat"], de["lon"] = pos
                if de.get("lat") is not None and \
                        haversine_km(rlat, rlon, de["lat"], de["lon"]) <= 45:
                    digital = True
                    break
            if digital:
                continue
        try:
            off = float((row.get("Offset") or "0").replace(",", "."))
        except ValueError:
            off = 0.0
        tx = round(qrg + off, 5)
        site = re.sub(r"\s*\((amateur|nzart site)\)", "",
                      (row.get("Site Name") or "").strip(),
                      flags=re.I).title()
        notes = notes.replace("No info record available", "").strip()
        out.append({
            "service": "analog",
            "callsign": (row.get("Callsign") or "").strip() or name,
            "rx_freq": round(qrg, 5), "tx_freq": tx,
            "city": site, "locator": latlon_to_locator(rlat, rlon),
            "lat": rlat, "lon": rlon,
            "dist_km": round(d, 1) if d is not None else None,
            "band": band, "flag": "", "verified": True,
            "ctcss": (row.get("CTCSS Tone") or "").strip(),
            "note": f"vhf.nz Lizenz {row.get('Number', '')}"
                    + (f" | {notes}" if notes else ""),
        })
    return out


_radioid_raw = None
_geocache = None


def fetch_radioid_raw():
    """rptrs.json einmal laden und im Speicher halten (~6 MB, weltweit)."""
    global _radioid_raw
    if _radioid_raw is None:
        r = requests.get(RADIOID_RPTRS_URL, headers=UA, timeout=120)
        r.raise_for_status()
        data = r.json()
        _radioid_raw = data.get("rptrs", []) if isinstance(data, dict) else data
    return _radioid_raw


def norm_network(s):
    """Freitext-Netzwerkname (radioid ipsc_network) -> kanonischer Kurzname.
    Wichtig fuer ZL-TRBO: das Netz ist DMR-MARC/cBridge (kein BrandMeister)
    und bekommt ein eigenes TG-Profil (dmr_channels_by_network)."""
    t = (s or "").lower()
    if "trbo" in t:
        return "ZL-TRBO"
    if "marc" in t:
        return "DMR-MARC"
    if "brandmeister" in t or re.search(r"\bbm\b", t):
        return "BrandMeister"
    if "dmr+" in t or "dmrplus" in t or "dmr-plus" in t:
        return "DMRplus"
    if "free" in t and "dmr" in t:
        return "FreeDMR"
    return (s or "").strip()


def is_dmr_capable(network):
    """radioid listet auch reine D-STAR-Systeme im Repeater-Verzeichnis
    (identity_type ist dort immer 'DMR') - die sind kein DMR Tier II und
    muessen raus. Gemischte Systeme (z. B. 'BM,DMR+,YSF') bleiben."""
    return "dstar" not in (network or "").lower()


def fetch_radioid(dxcc):
    """radioid.net-DMR-Relais als Ergaenzung zur DARC-Liste.

    Hintergrund: relaislisten.darc.de ist meldebasiert und kennt z. B. das
    neuseelaendische ZL-TRBO-Netz komplett nicht (u. a. ZL2JA Whanganui
    439.2375 MHz -5 MHz CC1, seit 3.1.2024 Nachfolger des National-System-
    Relais in Wanganui). radioid.net listet diese Relais inkl. Netz und
    TS-Belegung. Filter: country (per dxcc), status=ACTIVE, Geraeteband.
    Koordinaten fehlen in rptrs.json -> lat/lon = None (Geocoding erfolgt
    spaeter in build_candidates)."""
    countries = DXCC_COUNTRY.get(dxcc)
    if not countries:
        return []
    out = []
    for r in fetch_radioid_raw():
        if str(r.get("identity_type", "DMR")) != "DMR":
            continue
        if str(r.get("status", "")).upper() != "ACTIVE":
            continue
        if str(r.get("country", "")).strip().lower() not in countries:
            continue
        if not is_dmr_capable(r.get("ipsc_network")):
            continue  # reine D-STAR-Systeme sind kein DMR Tier II
        try:
            qrg = float(r.get("frequency") or 0)
        except ValueError:
            continue
        band = next((b for lo, hi, b in BANDS if lo <= qrg <= hi), None)
        if not band:
            continue  # z. B. ZL-TRBO auf 927 MHz (33cm) oder HF-Links
        try:
            off = float(str(r.get("offset") or "0").replace(",", "."))
        except ValueError:
            off = 0.0
        cc = r.get("color_code")
        by_slot = {}
        for t in r.get("talkgroups") or []:
            if t.get("talkgroup") and t.get("timeslot"):
                by_slot.setdefault(int(t["timeslot"]), set()).add(int(t["talkgroup"]))
        ts_info = " ".join(f"TS{ts}:TG{','.join(str(x) for x in sorted(v))}"
                           for ts, v in sorted(by_slot.items()))
        out.append({
            "service": "dmr",
            "callsign": str(r.get("callsign", "")).strip(),
            "rx_freq": round(qrg, 5),
            "tx_freq": round(qrg + off, 5),
            "city": ", ".join(x for x in [str(r.get("city") or "").strip(),
                                          str(r.get("state") or "").strip()]
                              if x),
            "locator": "", "lat": None, "lon": None,
            "band": band, "flag": "M", "verified": True,
            "color_code": int(cc) if cc is not None and str(cc) != "" else 1,
            "bm_id": None,
            "network": norm_network(r.get("ipsc_network")),
            "note": "radioid.net" + (f" | {ts_info}" if ts_info else ""),
        })
    return out


def _load_geocache():
    global _geocache
    if _geocache is None:
        _geocache = {}
        if GEOCACHE_PATH.exists():
            try:
                _geocache = json.loads(GEOCACHE_PATH.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
    return _geocache


def geocode_place(query):
    """'Stadt, Land' -> (lat, lon) via Nominatim, persistent gecacht.
    Fair-Use: max. 1 live Request/s; Fehlschlaege werden als None gecacht,
    damit wiederholte fetch-Laeufe nicht erneut fragen."""
    key = query.strip().lower()
    cache = _load_geocache()
    if key in cache:
        v = cache[key]
        return (v[0], v[1]) if v else None
    import time
    time.sleep(1.1)
    pos = None
    try:
        r = requests.get(NOMINATIM_URL,
                         params={"q": query, "format": "json", "limit": 1},
                         headers=UA, timeout=20)
        r.raise_for_status()
        res = r.json()
        if res:
            pos = (float(res[0]["lat"]), float(res[0]["lon"]))
    except requests.RequestException:
        pass
    cache[key] = list(pos) if pos else None
    GEOCACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    GEOCACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=0),
                             encoding="utf-8")
    return pos


def load_static_csv(fname):
    p = DATA_DIR / fname
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_static_glob(pattern):
    """Alle data/<pattern>-Dateien zusammengefuehrt (z. B. airband_*.csv ->
    airband_de.csv + airband_nz.csv). Distanz-/Bundesland-Filterung
    passiert danach je Zeile."""
    rows = []
    for p in sorted(DATA_DIR.glob(pattern)):
        rows.extend(load_static_csv(p.name))
    return rows


def build_candidates(regions, cfg):
    cands, seen = [], set()

    def add(e):
        key = (e["service"], e.get("callsign") or e["name"], e["rx_freq"])
        if key in seen:
            return
        seen.add(key)
        e["id"] = len(cands)
        cands.append(e)

    for reg in regions:
        rname, blat = reg["name"], reg.get("bundesland", "")
        services = reg.get("services", ["dmr", "analog_repeater", "fm_broadcast",
                                        "airband", "marine", "license_free"])
        radius = int(reg.get("radius_km", 60))
        dxcc = (reg.get("dxcc") or "dl").lower()
        if reg.get("locator"):
            locator = reg["locator"].upper()
            geo_src = "config locator"
            # lat/lon optional in Config (fuer dist_km/limits ausserhalb DE)
            lat, lon = reg.get("lat"), reg.get("lon")
            lat = float(lat) if lat is not None else None
            lon = float(lon) if lon is not None else None
        else:
            (lat, lon), geo_src = geocode(rname if not blat else rname)
            locator = latlon_to_locator(lat, lon)
        print(f"[{rname}] Geocoding: {geo_src} -> Locator {locator}, Radius {radius} km")

        if {"dmr", "analog_repeater", "nxdn"} & set(services):
            if dxcc == "zl":
                # NZ: DARC ist meldebasiert/veraltet (u. a. totes
                # National-System-Relais "Wanganui 9875") und der
                # Endpunkt ignoriert fremde dxcc -> offizielle
                # Lizenzliste vhf.nz als Quelle fuer analoge Relais.
                # DMR kommt wie gehabt per radioid.net dazu.
                rlat, rlon = lat, lon
                if rlat is None and locator:
                    rlat, rlon = locator_to_latlon(locator)
                try:
                    relais = fetch_licences_nz(rlat, rlon, radius) \
                        if "analog_repeater" in services else []
                except requests.RequestException as ex:
                    print(f"  vhf.nz Lizenzliste nicht erreichbar: {ex} "
                          f"- Fallback relaislisten.darc.de")
                    relais = fetch_darc(locator, radius, dxcc)
            else:
                relais = fetch_darc(locator, radius, dxcc)
            for e in relais:
                if lat and e.get("lat") and e.get("lon"):
                    d = haversine_km(lat, lon, e["lat"], e["lon"])
                    if d > radius:
                        # Server ignoriert den Locator bei manchen dxcc
                        # (z. B. zl) und liefert das ganze Land -> selbst filtern
                        continue
                    e["dist_km"] = round(d, 1)
                e["region"] = rname
                e["name"] = norm_name(e["callsign"] + " " + e["city"].split(",")[0])
                add(e)

            # Ergaenzung radioid.net (nur DMR): Netze, die der meldebasierten
            # DARC-Liste fehlen - z. B. das komplette ZL-TRBO-Netz in NZ mit
            # ZL2JA Whanganui 439.2375 MHz. Dedup ueber den add()-Key
            # (callsign, rx_freq); bereits bekannte DARC-Eintraege werden
            # vorab ueber `seen` uebersprungen (spart Geocoding-Requests).
            # rptrs.json hat keine Koordinaten -> Stadt per Nominatim
            # geokodieren (Cache); nicht lokalisierbare Eintraege kommen
            # ohne Distanz in die Maske (sortieren in limits zuletzt).
            if "dmr" in services:
                n_new = 0
                for e in fetch_radioid(dxcc):
                    if (e["service"], e["callsign"], e["rx_freq"]) in seen:
                        continue
                    # Grob-Vorfilter vor dem (teuren) Geocoding: bei
                    # Regionen mit Bundesland nur Eintraege desselben
                    # Bundeslandes verarbeiten - radioid traegt dt.
                    # Bundesland-Namen im state-Feld (city enthaelt es als
                    # ", <State>"). Sonst wuerden landesweit hunderte Orte
                    # geokodiert, obwohl der Radius ohnehin fast alle
                    # verwerfen wuerde. Grenznahe Nachbar-BL-Relais kommen
                    # ohnehin ueber die DARC-Umkreissuche rein.
                    if blat and ", " in e["city"] and \
                            e["city"].split(",")[-1].strip().lower() != blat.lower():
                        continue
                    if lat and not e.get("lat"):
                        pos = geocode_place(
                            f"{e['city'].split(',')[0]}, {DXCC_COUNTRY[dxcc][0]}")
                        if pos:
                            e["lat"], e["lon"] = pos
                    if lat and e.get("lat") and e.get("lon"):
                        d = haversine_km(lat, lon, e["lat"], e["lon"])
                        if d > radius:
                            continue
                        e["dist_km"] = round(d, 1)
                    else:
                        e["note"] += " | Position unbekannt"
                    e["region"] = rname
                    e["name"] = norm_name(e["callsign"] + " " +
                                          e["city"].split(",")[0])
                    add(e)
                    n_new += 1
                if n_new:
                    print(f"[{rname}] radioid.net: +{n_new} DMR-Relais "
                          f"(zusaetzlich zur Analog-/Relaisliste)")

        for svc, pattern, conv in [
            ("fm_broadcast", "fm_broadcast_*.csv", lambda r_: {
                "service": "fm_broadcast", "name": norm_name(r_["name"]),
                "callsign": "", "rx_freq": float(r_["freq_mhz"]), "tx_freq": None,
                "city": r_.get("region", ""), "verified": r_.get("verified") == "true",
                "note": r_.get("note", ""), "bundesland": r_.get("bundesland", "")}),
            ("airband", "airband_*.csv", lambda r_: {
                "service": "airband", "name": norm_name(r_["name"]),
                "callsign": r_.get("icao", ""), "rx_freq": float(r_["freq_mhz"]),
                "tx_freq": None, "city": r_.get("bundesland", ""),
                "verified": r_.get("verified") == "true",
                "note": (r_.get("art", "") + " " + r_.get("note", "")).strip(),
                "bundesland": r_.get("bundesland", "")}),
        ]:
            if svc in services:
                # Reichweiten-Faktor: Airband (Flugzeug hoch) >> UKW-Rundfunk
                maxdist = {"airband": radius * 1.5,
                           "fm_broadcast": min(radius, 120)}.get(svc, radius)
                for row in load_static_glob(pattern):
                    dist = None
                    try:
                        rlat, rlon = float(row.get("lat") or 0), float(row.get("lon") or 0)
                    except ValueError:
                        rlat = rlon = 0
                    if lat and rlat and rlon:
                        dist = haversine_km(lat, lon, rlat, rlon)
                        if dist > maxdist:
                            continue
                    elif row.get("bundesland", "") and blat and \
                         row["bundesland"].lower() != blat.lower():
                        continue
                    e = conv(row)
                    if dist is not None:
                        e["dist_km"] = round(dist, 1)
                    e["region"] = rname; add(e)

        if "marine" in services:
            for row in load_static_csv("marine.csv"):
                e = {"service": "marine", "name": norm_name(row["name"]),
                     "callsign": "", "rx_freq": float(row["freq_mhz"]),
                     "tx_freq": None, "city": "", "verified": True,
                     "duplex": row.get("duplex") == "true",
                     "note": row.get("note", ""), "region": rname}
                add(e)

        lf = cfg.get("license_free") or {}
        want = {s for s, v in lf.items() if isinstance(v, dict) and v.get("enabled")}
        # "license_free" in services ohne explizite Config -> alle Dienste
        if "license_free" in services and not want:
            want = {"freenet", "pmr446", "lpd433"}
        # TX auf Lizenzfrei-/Seefunk-Kanaelen frei: das Geraet ist per
        # TEST MODE bandoffen (docs/bandsperre.md), die Freigabe liegt
        # beim Betreiber -> kein PTT Prohibit. Optional Sendeleistung
        # je Dienst (z. B. PRS-Limit ~5W).
        lf_pwr = {s: POWER.get(str(v.get("power", "")).lower())
                  for s, v in lf.items() if isinstance(v, dict)}
        if "license_free" in services or want:
            for row in load_static_csv("license_free.csv"):
                if row["service"] not in want:
                    continue
                e = {"service": row["service"], "name": norm_name(row["name"]),
                     "callsign": "", "rx_freq": float(row["freq_mhz"]),
                     "tx_freq": float(row["freq_mhz"]), "city": "",
                     "verified": True,
                     "power": lf_pwr.get(row["service"]),
                     "note": row.get("note", ""), "region": rname}
                add(e)

        # Satelliten: global, unabhaengig von services[] der Region
        # (Dedup ueber add()-Key verhindert Mehrfach-Eintraege bei
        # mehreren Regionen)
        if (cfg.get("satellites") or {}).get("enabled"):
            for row in load_static_csv("satellites.csv"):
                tx = float(row["tx_freq"]) if row.get("tx_freq") else None
                e = {"service": "satellite", "name": norm_name(row["name"]),
                     "callsign": "", "rx_freq": float(row["rx_freq"]),
                     "tx_freq": tx, "city": "", "tone": row.get("tone_hz", ""),
                     "verified": row.get("verified") == "true",
                     "note": row.get("note", ""), "region": rname}
                add(e)

        # Wettersonden (400.15-406 MHz, Met-Aids-Band): global, RX-only.
        # Ein Kanal je dokumentierter Frequenz eines Startorts – zum
        # Hoeren/Peilen (Sonden senden GFSK-Daten, in FM als
        # "Brubbeln" hoerbar). Daten: data/radiosonde.csv
        if (cfg.get("radiosonde") or {}).get("enabled"):
            for row in load_static_csv("radiosonde.csv"):
                e = {"service": "radiosonde", "name": norm_name(row["name"]),
                     "callsign": "", "rx_freq": float(row["freq_mhz"]),
                     "tx_freq": None, "city": row.get("country", ""),
                     "verified": row.get("verified") == "true",
                     "note": (row.get("country", "") + " " +
                              row.get("note", "")).strip(),
                     "region": rname}
                add(e)

    return cands


# ---------------------------------------------------------------- mask (HTML)

MASK_TEMPLATE = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<title>Codeplug-Auswahlmaske – D890UV</title>
<style>
 body{font-family:Consolas,monospace;margin:20px;background:#111;color:#ddd}
 h1{font-size:1.3em} h2{margin-top:1.6em;border-bottom:1px solid #555;font-size:1.05em}
 table{border-collapse:collapse;width:100%}
 th,td{border:1px solid #444;padding:3px 6px;font-size:.85em;text-align:left}
 th{background:#222;position:sticky;top:0}
 tr:hover{background:#1c1c22}
 .unv{color:#ffb347;font-weight:bold}
 .rx{color:#7fd4ff} .grp{background:#182018}
 button{margin:4px 6px 4px 0;padding:6px 14px;cursor:pointer}
 input.nm{width:13em;background:#000;color:#9f9;border:1px solid #444;padding:1px 4px}
 .warn{color:#ff7b72}
</style></head><body>
<h1>Auswahlmaske – Kandidaten f&uuml;r den Codeplug</h1>
<p>Haken setzen/entfernen, Namen bei Bedarf anpassen, dann <b>Auswahl speichern</b>
&rarr; <code>selection.json</code> nach <code>export/</code> legen und
<code>python tools/cpsgen.py build --selection export/selection.json</code> ausf&uuml;hren.
<span class="unv">&#9888; = unverifizierter Eintrag (Datenquelle pr&uuml;fen!)</span>
<span class="warn">RX-only-Dienste erhalten automatisch eine TX-Sperre.</span></p>
<div>
 <button onclick="save()">Auswahl speichern (selection.json)</button>
 <button onclick="all(true)">Alle anw&auml;hlen</button>
 <button onclick="all(false)">Alle abw&auml;hlen</button>
</div>
__SECTIONS__
<script>
const CANDS = __CANDS__;
function all(v){document.querySelectorAll('input[type=checkbox].c').forEach(c=>c.checked=v)}
function grp(g,v){document.querySelectorAll('input[type=checkbox].'+g).forEach(c=>c.checked=v)}
function save(){
  const sel=[], names={};
  document.querySelectorAll('input[type=checkbox].c').forEach(c=>{
    if(c.checked){sel.push(+c.dataset.id);
      const nm=document.getElementById('nm'+c.dataset.id);
      if(nm) names[c.dataset.id]=nm.value;}});
  const blob=new Blob([JSON.stringify({selected:sel,names:names},null,1)],
    {type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);
  a.download='selection.json';a.click();
}
</script></body></html>
"""


def cand_row(e):
    dmr_info = ""
    if e["service"] == "dmr":
        dmr_info = f"CC{e.get('color_code','?')}"
        if e.get("network"):
            dmr_info += f" | {e['network']}"
        if e.get("bm_id"):
            dmr_info += f" | BM#{e['bm_id']}"
    elif e["service"] == "analog":
        dmr_info = f"CTCSS {e.get('ctcss') or '-'}"
    tx = f"{e['tx_freq']:.5f}" if e.get("tx_freq") else "–"
    flag = "" if e.get("verified", True) else " <span class='unv'>&#9888;</span>"
    dist = f"{e.get('dist_km','?')} km" if e.get("dist_km") is not None else ""
    return (
        f"<tr><td><input class='c {e['service']}' type='checkbox' checked "
        f"data-id='{e['id']}'></td>"
        f"<td><input class='nm' id='nm{e['id']}' value='{e['name']}'></td>"
        f"<td>{e.get('callsign','')}</td><td class='rx'>{e['rx_freq']:.5f}</td>"
        f"<td>{tx}</td><td>{dmr_info}</td><td>{html.escape(str(e.get('city','')))}</td>"
        f"<td>{e.get('locator','')}</td><td>{dist}</td>"
        f"<td>{html.escape(str(e.get('note','')))}{flag}</td></tr>")


def write_mask(cands, out_html):
    groups = {}
    order = ["prs", "lpd433", "freenet", "pmr446", "marine", "satellite",
             "radiosonde", "analog", "dmr", "fm_broadcast", "airband"]
    titles = {"analog": "Analoge Relais", "dmr": "DMR-Relais",
              "fm_broadcast": "UKW-Rundfunk (nur RX)", "airband": "Flugfunk AM (nur RX)",
              "marine": "Seefunk (nur RX)", "freenet": "Freenet (nur RX)",
              "satellite": "Satelliten (Duplex/RX)",
              "radiosonde": "Wettersonden 403 MHz (nur RX, Peilen)",
              "pmr446": "PMR446 (nur RX)", "lpd433": "LPD433 69 Kanaele (nur RX)",
              "prs": "NZ PRS/UHF-CB 80 Kanaele 476 MHz (nur RX)"}
    for e in cands:
        groups.setdefault(e["service"], []).append(e)
    secs = []
    for g in order:
        if g not in groups:
            continue
        rows = "".join(cand_row(e) for e in groups[g])
        secs.append(f"<h2 class='grp'>{titles[g]} ({len(groups[g])}) "
                    f"<button onclick=\"grp('{g}',true)\">alle</button>"
                    f"<button onclick=\"grp('{g}',false)\">keine</button></h2>"
                    "<table><tr><th>&#10003;</th><th>Kanalname</th><th>Call/ICAO</th>"
                    "<th>RX MHz</th><th>TX MHz</th><th>CC/CTCSS/TS</th><th>Ort</th>"
                    "<th>Locator</th><th>Entf.</th><th>Info</th></tr>"
                    + rows + "</table>")
    out_html.write_text(
        MASK_TEMPLATE.replace("__SECTIONS__", "".join(secs))
                     .replace("__CANDS__", json.dumps(cands, ensure_ascii=False)),
        encoding="utf-8")
    print(f"Maske geschrieben: {out_html}")


# ---------------------------------------------------------------- CSV write

def qline(fields):
    return '"' + '","'.join(str(f) for f in fields) + '"\r\n'


def load_factory(name):
    """(header, rows) der Werksdatei; [] falls nicht vorhanden."""
    p = FACTORY_DIR / name
    if not p.exists():
        return None, []
    txt = p.read_text(encoding="utf-8")
    rows = [r for r in csv.reader(io.StringIO(txt)) if r]
    return rows[0], rows[1:]


def fmt5(x):
    return f"{x:.5f}"


def load_dmr_id_db(idb_cfg, cache_dir):
    """DMR-ID-Datenbank von radioid.net (users.json), gefiltert auf die
    Laender aus der Config. Cache: cache_dir/.radioid-users.json mit TTL
    max_age_days (Default 7). Rueckgabe: Zeilen fuer
    DMRDigitalContactList.CSV (No., Radio ID, Callsign, Name, City,
    State, Country, Remarks, Call Type, Call Alert)."""
    import time as _time
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir / ".radioid-users.json"
    ttl = int(idb_cfg.get("max_age_days", 7)) * 86400
    if cache.exists() and _time.time() - cache.stat().st_mtime < ttl:
        data = json.loads(cache.read_text(encoding="utf-8"))
        src = "cache"
    else:
        r = requests.get("https://www.radioid.net/static/users.json",
                         timeout=180, headers={"User-Agent": "cpsgen"})
        r.raise_for_status()
        cache.write_bytes(r.content)
        data = r.json()
        src = "fetch"
    users = data.get("users") or data.get("results") or []
    countries = set(idb_cfg.get("countries") or [])
    seen, rows = set(), []
    for u in sorted(users, key=lambda x: int(x.get("radio_id") or 0)):
        if countries and (u.get("country") or "") not in countries:
            continue
        rid = u.get("radio_id") or u.get("id")
        cs = (u.get("callsign") or "").strip()
        if not rid or not cs or str(u.get("has_valid_callsign", "1")) != "1":
            continue
        if rid in seen:
            continue
        seen.add(rid)
        name = (u.get("name") or "").strip() or " ".join(
            x for x in [(u.get("fname") or "").strip(),
                        (u.get("surname") or "").strip()] if x)
        rows.append([len(rows) + 1, rid, cs, name,
                     u.get("city") or "", u.get("state") or "",
                     u.get("country") or "", "", "Private Call", "None"])
    print(f"  DMR-ID-DB: {len(rows)} Eintraege ({src}, "
          f"Laender: {', '.join(sorted(countries))})")
    return rows


def gen_csvs(selected, cfg, outdir):
    """Erzeugt alle CPS-CSVs. Nicht-generierte Dateien werden 1:1 aus der
    Werksvorlage kopiert (Defaults passthrough)."""
    outdir.mkdir(parents=True, exist_ok=True)

    # --- Vorlagen laden
    ch_hdr, ch_rows = load_factory("Channel.CSV")
    ch_tmpl = ch_rows[0] if ch_rows else []
    ch_idx = {h: i for i, h in enumerate(ch_hdr)}

    zn_hdr, _ = load_factory("DMRZone.CSV")
    sl_hdr, _ = load_factory("ScanList.CSV")
    ri_hdr, ri_rows = load_factory("RadioIDList.CSV")
    tg_hdr, _ = load_factory("DMRTalkGroups.CSV")
    rg_hdr, _ = load_factory("DMRReceiveGroupCallList.CSV")
    fm_hdr, _ = load_factory("FM.CSV")
    am_hdr, _ = load_factory("AMAir.CSV")
    az_hdr, _ = load_factory("AMZone.CSV")

    # --- Radio IDs
    radio_ids = cfg.get("radio_ids") or [{"id": 12345678, "name": "My Radio"}]
    rid_name = radio_ids[0]["name"]

    # --- Kontakte (Config + Defaults)
    contacts = {}
    for c in cfg.get("contacts") or []:
        contacts[c["name"]] = c
    for tg, nm in [(DMR_TS1_TG, "TG262 DL"), (DMR_TS2_TG, "TG9 Lokal")]:
        contacts.setdefault(nm, {"id": tg, "name": nm, "call_type": "group_call",
                                 "call_alert": "none"})

    # DMR-Kanalprofil je Relais: slot -> [Kontaktname, ...] aus Config;
    # optional netz- (dmr_channels_by_network, z. B. ZL-TRBO) oder
    # regionsspezifisch (dmr_channels_by_region) ueberschrieben.
    # Netz vor Region vor Default: MARC/cBridge-TGs passen nicht auf
    # BrandMeister-Relais und umgekehrt.
    dmr_prof = cfg.get("dmr_channels") or {1: ["TG262 DL"], 2: ["TG9 Lokal"]}
    dmr_prof_by_reg = cfg.get("dmr_channels_by_region") or {}
    dmr_prof_by_net = cfg.get("dmr_channels_by_network") or {}
    NET_TAG = {"ZL-TRBO": "TRBO", "BrandMeister": "BM", "DMRplus": "DMRP",
               "DMR-MARC": "MARC", "FreeDMR": "FDMR"}

    def ch_row(no, name, rx, tx, ctype, **kw):
        r = list(ch_tmpl)
        def setcol(col, val):
            if col in ch_idx and ch_idx[col] < len(r):
                r[ch_idx[col]] = str(val)
        setcol("No.", no); setcol("Channel Name", name)
        setcol("Receive Frequency", fmt5(rx)); setcol("Transmit Frequency", fmt5(tx))
        setcol("Channel Type", ctype)
        setcol("Transmit Power", kw.get("power", "Turbo"))
        setcol("Band Width", kw.get("bw", "12.5K"))
        setcol("CTCSS/DCS Decode", kw.get("ct_dec", "Off"))
        setcol("CTCSS/DCS Encode", kw.get("ct_enc", "Off"))
        # CPS-Referenzkonvention (aus FW-1.03-Export AFUNDR verifiziert):
        # unbenutzte Referenzen stehen als "None", nicht leer; Contact zeigt
        # auch bei Analog-Kanaelen auf eine echte TG (dort 'lokal'/TG9).
        ct = kw.get("contact") or next(iter(contacts.values()))["name"]
        ctg_id = kw.get("tgid") or next(iter(contacts.values()))["id"]
        setcol("Contact/Talk Group", ct)
        setcol("Contact/Talk Group Call Type", kw.get("call_type", "Group Call"))
        setcol("Contact/Talk Group TG/DMR ID", ctg_id)
        setcol("Radio ID", rid_name)
        setcol("Squelch Mode", "Carrier")
        setcol("RX Color Code", kw.get("cc", 1))
        setcol("Slot", kw.get("slot", 1))
        setcol("Scan List", kw.get("scan_list") or "None")
        setcol("Receive Group List", kw.get("rx_group") or "None")
        setcol("PTT Prohibit", "On" if kw.get("rx_only") else "Off")
        setcol("Digital Encryption", "Off")
        setcol("AES Digital Encryption", "Normal Encryption")
        return r

    chan_rows = []
    no = 1
    # Lizenzfreie Dienste stehen immer am Anfang der Kanalliste –
    # LPD433 wortwoertlich ab Kanal 1 ("LPD ist immer mit dabei am Anfang")
    SERVICE_ORDER = ["prs", "lpd433", "freenet", "pmr446", "marine", "satellite",
                     "radiosonde", "analog", "dmr"]
    SERVICE_ZONE = {"analog": "ANALOG", "dmr": "DMR", "marine": "SEEFUNK",
                    "freenet": "FREENET", "pmr446": "PMR446", "lpd433": "LPD433",
                    "prs": "PRS", "satellite": "SATELLIT", "radiosonde": "SONDE"}
    SCAN_MAX = 50   # Kanaele je Scanliste (CPS-Import crasht sonst: err 9)

    # 1) Gruppen sammeln: zname -> {svc, members:[{name,rx,tx,ctype,kw}]}
    #    Reihenfolge = Einfuegereihenfolge (SERVICE_ORDER via Schleife)
    groups = {}
    rx_groups = {}   # rxg-name -> set(kontaktnamen)
    used_names = set()

    def uniq_name(name, rx):
        # CPS referenziert Kanaele ueber den Namen -> muss eindeutig sein.
        # Bei Kollision (z. B. gleiches Rufzeichen auf 2m+70cm oder FM+DMR)
        # Frequenz-Suffix aus den letzten 3 kHz-Stellen anhaengen.
        # '/' wird sanitizied (CPS-Import-Sicherheit, falls der Name in
        # der Maske manuell editiert wurde).
        name = name.replace("/", "-")
        n = name[:16]
        if n not in used_names:
            used_names.add(n)
            return n
        khz3 = f"{int(round(rx * 1000)) % 1000:03d}"
        n = f"{name[:12]}-{khz3}"[:16]
        i = 2
        while n in used_names:
            n = f"{name[:10]}-{khz3}{i}"[:16]
            i += 1
        used_names.add(n)
        return n

    def add_ch(svc, zname, name, rx, tx, ctype, sl=None,
               scan_in=True, **kw):
        groups.setdefault(zname, {"svc": svc, "members": []})
        groups[zname]["members"].append(
            {"name": uniq_name(name, rx), "rx": rx, "tx": tx,
             "ctype": ctype, "sl": sl or zname, "scan_in": scan_in,
             "kw": kw})

    for svc in SERVICE_ORDER:
        for e in [x for x in selected if x["service"] == svc]:
            if svc == "analog":
                ct = e.get("ctcss") or ""
                z = norm_name(f"{e.get('region','')} ANALOG".strip())[:13]
                add_ch(svc, z, e["name"], e["rx_freq"], e["tx_freq"],
                       "A-Analog", ct_dec=ct or "Off", ct_enc=ct or "Off",
                       rx_only=e.get("rx_only") or False)
            elif svc == "dmr":
                # eine Zone je Relais, alle TG-Kanaele aus dmr_channels-Profil;
                # RX-Gruppe je Relais, damit ein Kanal alle seine TGs hoert.
                # Zonenname = Rufzeichen + Ort (z. B. "ZL2JA WANGANUI") -
                # 16-Zeichen-Budget, Ort wird gekuerzt; Locator-Anhaenge
                # ("Hamilton RF72pe") werden aus dem Ort entfernt.
                # Scanliste je Region+Netz (z. B. "NZ-NORD TRBO" vs.
                # "NZ-NORD BM"): Netze nicht im selben Scan mischen.
                call = e.get("callsign") or e["name"]
                city = re.sub(r"\s*[a-zA-Z]{2}\d{2}[a-zA-Z]{2}$", "",
                              (e.get("city") or "").strip())
                z = norm_name(f"{call} {city}".strip())[:16]
                net_tag = NET_TAG.get(e.get("network") or "", "")
                sl = norm_name(f"{e.get('region','')} {net_tag or 'DMR'}".strip())[:13]
                rxg = norm_name(f"RX {call}")[:16]
                rx_groups.setdefault(rxg, set())
                first_ch = True  # nur ein Kanal je Relais in die Scanliste
                prof = dmr_prof_by_net.get(e.get("network")) or \
                    dmr_prof_by_reg.get(e.get("region")) or dmr_prof
                for slot in (1, 2):
                    for tgname in prof.get(slot) or []:
                        c = contacts.get(tgname)
                        if not c:
                            continue
                        rx_groups[rxg].add(tgname)
                        ct_name = {"group_call": "Group Call",
                                   "private_call": "Private Call",
                                   "all_call": "All Call"}[
                                       c.get("call_type", "group_call")]
                        cname = norm_name(f"{e.get('callsign') or e['name']}-{c['id']}")[:16]
                        add_ch(svc, z, cname, e["rx_freq"], e["tx_freq"],
                               "D-Digital", sl=sl, scan_in=first_ch,
                               contact=c["name"],
                               call_type=ct_name, tgid=c["id"],
                               cc=e.get("color_code", 1), slot=slot,
                               rx_group=rxg)
                        first_ch = False
                # Heimat-Zone "<CALL>-DL": BM-Relais machen beliebige TGs
                # dynamisch auf -> DL/SH-TGs auch auf NZ-Relais nutzbar
                # ("nachhause funken"). Auf ZL-TRBO nicht moeglich (statisch
                # provisioniert) -> nur fuer Netze in dmr_channels_home.
                home = cfg.get("dmr_channels_home") or {}
                if (home.get("enabled") and
                        (e.get("network") or "") in
                        set(home.get("networks") or [])):
                    zdl = norm_name(
                        f"{call}{home.get('zone_suffix', '-DL')} {city}".strip())[:16]
                    rxgdl = norm_name(f"RX {call}{home.get('zone_suffix', '-DL')}")[:16]
                    rx_groups.setdefault(rxgdl, set())
                    slot_h = home.get("slot", 1)
                    for tgname in home.get("talkgroups") or []:
                        c = contacts.get(tgname)
                        if not c:
                            continue
                        rx_groups[rxgdl].add(tgname)
                        ct_name = {"group_call": "Group Call",
                                   "private_call": "Private Call",
                                   "all_call": "All Call"}[
                                       c.get("call_type", "group_call")]
                        # Kanalname kompakt aus Rufzeichen+Suffix (zdl
                        # enthaelt den Ort -> wuerde die TG-Nr. abschneiden)
                        zbase = norm_name(f"{call}{home.get('zone_suffix', '-DL')}")
                        cname = norm_name(f"{zbase}-{c['id']}")[:16]
                        # kein Scan: DL-Zone nur fuer gezieltes QSO
                        add_ch(svc, zdl, cname, e["rx_freq"], e["tx_freq"],
                               "D-Digital", scan_in=False,
                               contact=c["name"],
                               call_type=ct_name, tgid=c["id"],
                               cc=e.get("color_code", 1), slot=slot_h,
                               rx_group=rxgdl)
            elif svc == "satellite":
                # Duplex: Downlink RX / Uplink TX (Crossband); CTCSS auf Uplink.
                # Ohne Uplink (NOAA usw.) -> reiner RX-Kanal.
                tone = e.get("tone") or "Off"
                rx_only = not e.get("tx_freq")
                add_ch(svc, SERVICE_ZONE[svc], e["name"], e["rx_freq"],
                       e.get("tx_freq") or e["rx_freq"], "A-Analog",
                       ct_enc=tone, rx_only=rx_only, bw="12.5K")
            elif svc == "radiosonde":
                # RX-only NFM; Sonden sind GFSK-Daten (~5 kHz Hub),
                # in FM als charakteristisches "Brubbeln" zu hoeren.
                add_ch(svc, SERVICE_ZONE[svc], e["name"], e["rx_freq"],
                       e["rx_freq"], "A-Analog", rx_only=True, bw="12.5K")
            elif svc in ("marine", "freenet", "pmr446", "lpd433", "prs"):
                # TX frei (bandoffenes Geraet) - kein PTT Prohibit
                add_ch(svc, SERVICE_ZONE[svc], e["name"], e["rx_freq"],
                       e.get("tx_freq") or e["rx_freq"], "A-Analog",
                       bw="12.5K", power=e.get("power") or "Turbo")
            # fm_broadcast/airband -> eigene Dateien

    # DMR-Hotspot(s) (Pi-Star/MMDVM): je Eintrag eine eigene Zone, minimale
    # Leistung, jede gewaehlte TG als eigener Kanal auf der Hotspot-
    # Frequenz. Keine Scanliste (ein Hotspot reicht). rx_group_all buendelt
    # alle TGs einer Zone in einer RX-Gruppe, damit man auf jedem Kanal
    # alles hoert. `hotspot` darf Einzel-Objekt ODER Liste sein (z. B.
    # zweite Zone mit Heimat-TGs auf derselben Hotspot-Frequenz).
    hs_cfgs = cfg.get("hotspot") or []
    if isinstance(hs_cfgs, dict):
        hs_cfgs = [hs_cfgs]
    for hs in hs_cfgs:
        if not hs.get("enabled"):
            continue
        hs_name = norm_name(hs.get("name") or "HOTSPOT")[:13]
        hs_rx = float(hs["rx_freq"])
        hs_tx = float(hs.get("tx_freq") or hs["rx_freq"])
        hs_pwr = POWER.get(str(hs.get("power", "low")).lower(), "Low")
        hs_rxg = norm_name(f"RX {hs_name}")[:16]
        rx_group_all = hs.get("rx_group_all", True)
        for slot in hs.get("slots") or [2]:
            for tgname in hs.get("talkgroups") or []:
                c = contacts.get(tgname)
                if not c:
                    print(f"  Hinweis: Hotspot-TG '{tgname}' nicht in "
                          f"contacts[] - uebersprungen")
                    continue
                if rx_group_all:
                    rx_groups.setdefault(hs_rxg, set()).add(tgname)
                cname = norm_name(f"{hs_name}-{c['id']}")[:16]
                add_ch("dmr", hs_name, cname, hs_rx, hs_tx, "D-Digital",
                       scan_in=False,
                       contact=c["name"],
                       call_type={"group_call": "Group Call",
                                  "private_call": "Private Call",
                                  "all_call": "All Call"}[
                                      c.get("call_type", "group_call")],
                       tgid=c["id"], cc=int(hs.get("color_code", 1)),
                       slot=int(slot),
                       rx_group=hs_rxg if rx_group_all else None,
                       power=hs_pwr)

    # 2) Scanlisten je DIENST (nicht je Zone!): DMR-Relais teilen sich
    #    eine Liste – die CPS crasht sonst beim Import (err 9), weil ihr
    #    internes Scanlisten-Array fix dimensioniert ist.
    sl_groups = {}
    for zname, g in groups.items():
        for m in g["members"]:
            if m["scan_in"]:
                sl_groups.setdefault(m["sl"], []).append(m)
    sl_rows = []
    sl_no = 0
    used_sl = set()
    for sl_base, members in sl_groups.items():
        chunks = [members[i:i + SCAN_MAX]
                  for i in range(0, len(members), SCAN_MAX)]
        for ci, chunk in enumerate(chunks):
            # Scanlisten-Name max. 15 Zeichen: im .rdt-Record kracht die
            # CPS sonst beim Oeffnen (Get File Data Error) - das Namensfeld
            # ist kleiner als das 16-Zeichen-Feld der Kanalnamen.
            # Basis so kuerzen, dass " SC" + Chunk-Suffix erhalten bleiben.
            suf = "" if len(chunks) == 1 else f"-{ci + 1}"
            base = sl_base[:15 - len(suf) - 3]
            sname = norm_name(base + suf + " SC")[:15]
            if sname in used_sl:
                sname = norm_name(f"{sname[:11]}-{sl_no + 1}")[:15]
            used_sl.add(sname)
            names = "|".join(m["name"] for m in chunk) + "|"
            rxs = "|".join(fmt5(m["rx"]) for m in chunk) + "|"
            txs = "|".join(fmt5(m["tx"]) for m in chunk) + "|"
            sl_no += 1
            sl_rows.append([sl_no, sname, names, rxs, txs, "Off", "Off",
                            chunk[0]["name"], fmt5(chunk[0]["rx"]),
                            fmt5(chunk[0]["tx"]),
                            chunk[0]["name"], fmt5(chunk[0]["rx"]),
                            fmt5(chunk[0]["tx"]),
                            "Selected", "1.5", "2.5", "2.9", "2.9"])
            for m in chunk:
                m["scan"] = sname

    # 3) Je Gruppe: Zone(n) + Kanaele
    zn_rows = []
    zn_no = 0
    for zname, g in groups.items():
        members = g["members"]

        # Zonen-Limit laut Handbuch: max. 160 Kanaele je Zone -> chunken
        ZONE_MAX = 160
        zchunks = [members[i:i + ZONE_MAX]
                   for i in range(0, len(members), ZONE_MAX)]
        for zi, zchunk in enumerate(zchunks):
            zname_out = zname if len(zchunks) == 1 \
                else f"{zname[:13]}-{zi + 1}"
            zn_no += 1
            names = "|".join(m["name"] for m in zchunk) + "|"
            rxs = "|".join(fmt5(m["rx"]) for m in zchunk) + "|"
            txs = "|".join(fmt5(m["tx"]) for m in zchunk) + "|"
            zn_rows.append([zn_no, zname_out, names, rxs, txs,
                            zchunk[0]["name"], fmt5(zchunk[0]["rx"]),
                            fmt5(zchunk[0]["tx"]),
                            zchunk[0]["name"], fmt5(zchunk[0]["rx"]),
                            fmt5(zchunk[0]["tx"]), "0"])

        for m in members:
            chan_rows.append(ch_row(no, m["name"], m["rx"], m["tx"], m["ctype"],
                                    scan_list=m.get("scan", "None"),
                                    **m["kw"]))
            no += 1

    # VFO-Kanaele (Pflicht): 4001/4002 – die Werks-Referenzen ('Scan List 1',
    # 'Contact1', 'GGrroouupp  LLii') existieren im Export nicht -> auf
    # vorhandene Objekte umbiegen, nie leer lassen
    first_sl = sl_rows[0][1] if sl_rows else ""
    first_ct = next(iter(contacts.values()))
    for vfo in (4001, 4002):
        r = list(ch_tmpl)
        r[ch_idx["No."]] = str(vfo)
        r[ch_idx["Channel Name"]] = "Channel VFO " + ("A" if vfo == 4001 else "B")
        r[ch_idx["Scan List"]] = first_sl
        r[ch_idx["Receive Group List"]] = "None"
        r[ch_idx["Contact/Talk Group"]] = first_ct["name"]
        r[ch_idx["Contact/Talk Group TG/DMR ID"]] = str(first_ct["id"])
        r[ch_idx["Radio ID"]] = rid_name
        chan_rows.append(r)

    # --- RadioIDList
    ri_out = [[i, c["id"], c["name"]] for i, c in enumerate(radio_ids, 1)]

    # --- DMRTalkGroups
    tg_rows = [[i, c["id"], c["name"],
                {"group_call": "Group Call", "private_call": "Private Call",
                 "all_call": "All Call"}[c.get("call_type", "group_call")],
                {"none": "None", "ring": "Ring", "online_alert": "Online Alert"}
                [c.get("call_alert", "none")]]
               for i, c in enumerate(contacts.values(), 1)]

    # Sammel-RX-Gruppe mit allen Kontakten: Fallback-Referenz fuer
    # Analog-/Lizenzfrei-Kanaele (CPS verlangt nicht-leere Referenzen)
    rx_groups.setdefault("RX ALLE", set(contacts.keys()))

    # --- RX-Gruppen: aus Config + auto-generierte je DMR-Relais
    rg_rows = []
    for i, g in enumerate(cfg.get("rx_group_lists") or [], 1):
        ids, names = [], []
        for m in g.get("members", []):
            if m in contacts:
                names.append(m); ids.append(str(contacts[m]["id"]))
        rg_rows.append([i, g["name"], "|".join(names), "|".join(ids)])
    for rxg, tgnames in rx_groups.items():
        names, ids = [], []
        for n in sorted(tgnames):
            names.append(n); ids.append(str(contacts[n]["id"]))
        rg_rows.append([len(rg_rows) + 1, rxg, "|".join(names), "|".join(ids)])

    # --- FM.CSV (max. 100 Speicherplaetze -> naechste Sender zuerst)
    fm_rows = []
    fm_sel = [e for e in selected if e["service"] == "fm_broadcast"]
    fm_sel.sort(key=lambda e: (e.get("dist_km") is None, e.get("dist_km", 0)))
    for i, e in enumerate(fm_sel[:100], 1):
        fm_rows.append([i, f"{e['rx_freq']:.3f}", "Add", e["name"]])
    if len(fm_sel) > 100:
        print(f"  Hinweis: FM.CSV auf 100 von {len(fm_sel)} Sendern begrenzt")

    # --- AMAir.CSV + AMZone.CSV
    # Werksformat: Namen mit '\x00' + Spaces auf 16 Zeichen gepaddet
    am_rows, az_rows = [], []
    am_sel = [e for e in selected if e["service"] == "airband"]

    def ampad(n):
        n = n[:15]
        return (n + "\x00").ljust(16)

    for i, e in enumerate(am_sel, 1):
        am_rows.append([i, f"{e['rx_freq']:.4f}", ampad(e["name"])])
    if am_sel:
        am_rows.append([257, f"{am_sel[0]['rx_freq']:.4f}", ampad(am_sel[0]["name"])])
        # AMZone referenziert die Namen ungepaddet (Werksformat)
        names = "|".join(e["name"].strip() for e in am_sel)
        az_rows.append([1, "AIRBAND", names, am_sel[0]["name"].strip(), ""])

    # --- APRS.CSV: 1 Zeile (200+ Spalten) aus der Werksvorlage befuellen
    ap_hdr, ap_rows_f = load_factory("APRS.CSV")
    aprs_rows = []
    aprs = cfg.get("aprs") or {}
    if aprs.get("enabled") and ap_rows_f:
        r = list(ap_rows_f[0])

        def apcol(name, val, nth=0):
            idxs = [i for i, h in enumerate(ap_hdr) if h == name]
            if len(idxs) > nth and idxs[nth] < len(r):
                r[idxs[nth]] = str(val)

        freq = aprs.get("freq_mhz", 144.800)
        apcol("Your Call Sign", aprs.get("callsign", rid_name))
        apcol("Your SSID", aprs.get("ssid", 7))
        apcol("APRS Map Icon", aprs.get("icon", ">"))
        apcol("APRS Symbol Table", aprs.get("symbol_table", "/"))
        apcol("Digipeater Path", aprs.get("digi_path", "WIDE1-1"))
        apcol("Enter Your Sending Text", aprs.get("comment", ""))
        apcol("TOCALL", aprs.get("tocall", "APAT51"))
        apcol("Manual TX Interval[s]", aprs.get("manual_tx_interval_s", 40))
        apcol("APRS Auto TX Interval[s]", aprs.get("auto_tx_interval_s", 0))
        apcol("Transmission Frequency [MHz]", freq)
        apcol("APRS TG", aprs.get("dmr_aprs_tg", 262994))
        # vom Geraet verifizierte Werte (manuell eingestellt + rueckgelesen):
        apcol("Transmit Power", aprs.get("tx_power", 0))
        msgtypes = aprs.get("message_types") or [
            "POSITION", "MIC-E", "OBJECT", "ITEM", "MESSAGE",
            "WX REPORT", "NMEA REPORT", "STATUS REPORT", "OTHER"]
        for mt in ("POSITION", "MIC-E", "OBJECT", "ITEM", "MESSAGE",
                   "WX REPORT", "NMEA REPORT", "STATUS REPORT", "OTHER"):
            apcol(mt, 1 if mt in msgtypes else 0)
        if aprs.get("fixed_location"):
            apcol("Fixed Location Beacon", 1)
            la, lo = float(aprs.get("lat", 0)), float(aprs.get("lon", 0))
            la_m, lo_m = abs(la) % 1 * 60, abs(lo) % 1 * 60
            apcol("LatiDegree", int(abs(la)))
            apcol("LatiMinInt", int(la_m))
            apcol("LatiMinMark", f"{int(round(la_m % 1 * 100)):02d}")
            apcol("North or South", 0 if la >= 0 else 1)
            apcol("LongtiDegree", int(abs(lo)))
            apcol("LongtiMinInt", int(lo_m))
            apcol("LongtiMinMark", f"{int(round(lo_m % 1 * 100)):02d}")
            apcol("East or West Hemisphere", 0 if lo >= 0 else 1)
        else:
            apcol("Fixed Location Beacon", 0)
        # die 8 per-Kanal TX-Frequenzen am Zeilenende
        for i, h in enumerate(ap_hdr):
            if h.startswith("Transmission Frequency") and "[MHz]" not in h \
                    and i < len(r):
                r[i] = str(freq)
        aprs_rows.append(r)

    # --- Roaming + GPS-Roaming: naechste DMR-Relais je Zone
    rc_hdr, _ = load_factory("RoamingChannel.CSV")
    rz_hdr, _ = load_factory("RoamingZone.CSV")
    gr_hdr, _ = load_factory("GPSRoaming.CSV")
    roam_ch, roam_zn, gps_rows = [], [], []
    groam = cfg.get("gps_roaming") or {}
    if groam.get("enabled"):
        dmr_r = [e for e in selected
                 if e["service"] == "dmr" and e.get("lat") and e.get("lon")]
        dmr_r.sort(key=lambda e: e.get("dist_km", 99999))
        maxz = min(int(groam.get("max_zones", 32)), 32)
        radius = int(groam.get("radius_m", 15000))
        used_rm = set()
        for i, e in enumerate(dmr_r[:maxz], 1):
            base = norm_name(e.get("callsign") or e["name"])[:16]
            cname = norm_name(f"RM {base}")[:16]
            while cname in used_rm:
                cname = norm_name(f"RM{len(used_rm)} {base}")[:16]
            used_rm.add(cname)
            roam_ch.append([i, fmt5(e["rx_freq"]), fmt5(e["tx_freq"]),
                            e.get("color_code", 1), 1, cname])
            # Werksformat: Header hat 4. (leere) Spalte -> mitschreiben
            roam_zn.append([i, base, cname + "|", ""])
            la, lo = e["lat"], e["lon"]
            la_m, lo_m = abs(la) % 1 * 60, abs(lo) % 1 * 60
            la_s, lo_s = f"{la_m:.2f}", f"{lo_m:.2f}"
            gps_rows.append([1, i, int(abs(la)), 0 if la >= 0 else 1,
                             int(abs(lo)), 0 if lo >= 0 else 1,
                             la_s, la_s, lo_s, lo_s, radius])
        # GPSRoaming ist fest 32 Zeilen -> mit Nullzeilen auffuellen
        while len(gps_rows) < 32:
            gps_rows.append([0, 0, 0, 0, 0, 0, "00.00", "00.00",
                             "00.00", "00.00", 0])

    # --- Dateien schreiben / kopieren
    written = {}
    def emit(fname, header, rows):
        with open(outdir / fname, "w", encoding="utf-8", newline="") as fh:
            fh.write(qline(header))
            for r in rows:
                fh.write(qline(r))
        written[fname] = len(rows)

    # --- DMR-ID-Datenbank (Anruferanzeige) ------------------------------
    # radioid.net users.json, Laenderfilter aus Config. Datenschutz: die
    # generierte CSV enthaelt personenbezogene Daten Dritter -> bleibt in
    # gitignoriertem export/, wird NIEMALS ins Repo committet.
    idb = cfg.get("dmr_id_db") or {}
    if idb.get("enabled"):
        idb_rows = load_dmr_id_db(idb, outdir.parent)
        if idb_rows:
            idb_hdr, _ = load_factory("DMRDigitalContactList.CSV")
            emit("DMRDigitalContactList.CSV", idb_hdr, idb_rows)

    emit("Channel.CSV", ch_hdr, chan_rows)
    emit("DMRZone.CSV", zn_hdr, zn_rows)
    emit("ScanList.CSV", sl_hdr, sl_rows)
    emit("RadioIDList.CSV", ri_hdr, ri_out)
    emit("DMRTalkGroups.CSV", tg_hdr, tg_rows)
    emit("DMRReceiveGroupCallList.CSV", rg_hdr, rg_rows)
    emit("FM.CSV", fm_hdr, fm_rows)
    emit("AMAir.CSV", am_hdr, am_rows)
    emit("AMZone.CSV", az_hdr, az_rows)
    if aprs_rows:
        emit("APRS.CSV", ap_hdr, aprs_rows)
    if roam_ch:
        emit("RoamingChannel.CSV", rc_hdr, roam_ch)
        emit("RoamingZone.CSV", rz_hdr, roam_zn)
        emit("GPSRoaming.CSV", gr_hdr, gps_rows)

    # Rest: Werksvorlage kopieren (Defaults passthrough)
    copied = []
    for p in FACTORY_DIR.glob("*.CSV"):
        if p.name not in written:
            (outdir / p.name).write_bytes(p.read_bytes())
            copied.append(p.name)
    if (FACTORY_DIR / "1.LST").exists():
        (outdir / "1.LST").write_bytes((FACTORY_DIR / "1.LST").read_bytes())

    # Import-Set: .LST-Listenimport ist in CPS 1.04 defekt -> Einzelimport.
    # Nur geaenderte Dateien, in Abhaengigkeitsreihenfolge.
    imp_order = ["RadioIDList.CSV", "DMRTalkGroups.CSV",
                 "DMRDigitalContactList.CSV",
                 "DMRReceiveGroupCallList.CSV", "Channel.CSV",
                 "DMRZone.CSV", "ScanList.CSV",
                 "FM.CSV", "AMAir.CSV", "AMZone.CSV",
                 "APRS.CSV", "RoamingChannel.CSV", "RoamingZone.CSV",
                 "GPSRoaming.CSV"]
    imp_dir = outdir.parent / "import-set"
    imp_dir.mkdir(exist_ok=True)
    for old in imp_dir.glob("*.CSV"):
        old.unlink()
    imp_files = []
    # CPS-"Neu" enthaelt keine Daten -> ALLE generierten Dateien gehoeren
    # ins Import-Set, auch wenn sie mit dem Werksexport identisch sind
    # (sonst fehlt z. B. die RadioID im Ziel-Codeplug und die CPS
    # verweigert das Laden/Schreiben).
    for name in imp_order:
        src = outdir / name
        if src.exists():
            shutil.copy2(src, imp_dir / name)
            imp_files.append(name)
    # Kuratierte 1.LST fuer den CPS-Listenimport (funktioniert mit DIESEM
    # Set, anders als der Werkslisten-Import). ScanList.CSV wird absichtlich
    # weggelassen — der CPS-Import crasht (runtime error 9/13), Scanlisten
    # werden binaer via rdt_scanlist.py injiziert. Indizes aus der Werks-
    # 1.LST, Reihenfolge wie das bewaehrte manuelle Set.
    lst_order = ["Channel.CSV", "RadioIDList.CSV", "DMRZone.CSV",
                 "DMRTalkGroups.CSV", "DMRDigitalContactList.CSV",
                 "FM.CSV", "DMRReceiveGroupCallList.CSV",
                 "RoamingChannel.CSV", "RoamingZone.CSV", "APRS.CSV",
                 "GPSRoaming.CSV", "AMAir.CSV", "AMZone.CSV"]
    idx_map = {}
    if (FACTORY_DIR / "1.LST").exists():
        for ln in (FACTORY_DIR / "1.LST").read_text(
                encoding="utf-8", errors="replace").splitlines()[1:]:
            m = re.match(r'(\d+),\s*"(.*)"', ln.strip())
            if m:
                idx_map[m.group(2)] = int(m.group(1))
    lst_entries = [n for n in lst_order if n in imp_files]
    # WICHTIG: als Bytes schreiben — write_text() im Textmodus verdoppelt
    # unter Windows CR (\r\n -> \r\r\n) und die CPS lehnt die Liste mit
    # "ImportFromFileListError" ab.
    (imp_dir / "1.LST").write_bytes(
        ("\r\n".join([str(len(lst_entries))]
                     + [f'{idx_map.get(n, 0)},"{n}"' for n in lst_entries])
         + "\r\n").encode("utf-8"))
    anleitung = ["IMPORT-ANLEITUNG – AnyTone CPS 1.04 (D890UV)", "",
                 "Der '.LST'-Listenimport FUNKTIONIERT mit dieser 1.LST",
                 "(sauberes CRLF; Texteditor-Speichern kann CR verdoppeln",
                 "und erzeugt dann 'ImportFromFileListError').", "",
                 "1. CPS -> Datei -> Neu (leerer Codeplug) oder",
                 "   'Read From Radio' (frische Basis)",
                 "2. Werkzeuge -> Import -> Button 'Import From File List'",
                 "3. Diese 1.LST auswaehlen - sie importiert:", ""]
    anleitung += [f"   {i+1:2}. {n}" for i, n in enumerate(lst_entries)]
    anleitung += ["", "ScanList.CSV fehlt absichtlich: Import crasht die CPS",
                  "(runtime error 9/13) - Scanlisten werden binaer per",
                  "rdt_scanlist.py ins .rdt injiziert.",
                  "DMRDigitalContactList.CSV importiert zwar, aber die CPS",
                  "laedt die Kontakte nicht aus dem .rdt zurueck und schreibt",
                  "eine LEERE Kontaktbank (count=0). Die ID-Datenbank wird",
                  "deshalb direkt geflasht:",
                  "  python tools/anytone_proto.py contacts-write \\",
                  "      export/<config>/import-set/DMRDigitalContactList.CSV",
                  "OptionalSetting.CSV fehlt absichtlich (darf laut",
                  "AnyTone-Anleitung nicht re-importiert werden).",
                  "Roaming-Dateien sind optional/vermutlich am",
                  "fehleranfaelligsten - ggf. weglassen."]
    (imp_dir / "00-ANLEITUNG.txt").write_text(
        "\r\n".join(anleitung) + "\r\n", encoding="utf-8")

    return written, copied, imp_files


# ---------------------------------------------------------------- main

def config_path_for(args):
    """Config-Pfad aus --config (Default: config/codeplug.yaml)."""
    p = getattr(args, "config", None)
    return Path(p) if p else CONFIG_PATH


def export_dir_for(args):
    """Export-Verzeichnis je Config: Standard-Config -> export/, parallele
    Presets (z. B. codeplug-nz.yaml) -> export/<config-name>/, damit sich
    die Generierungen nicht ueberschreiben."""
    cp = config_path_for(args)
    try:
        if cp.resolve() == CONFIG_PATH.resolve():
            return EXPORT_DIR
    except OSError:
        pass
    return EXPORT_DIR / cp.stem


def _load_dotenv():
    """Liest ROOT/.env (KEY=VALUE je Zeile, gitignored) ohne externe
    Dependency. Liefert dict; fehlende Datei -> {}."""
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def _resolve_env_refs(node, env, path="config"):
    """Ersetzt rekursiv Strings der Form 'env:KEY' durch den Wert aus
    Umgebungsvariable oder .env. Fehlende Keys -> klarer Fehler.
    Rein numerische Ergebnisse werden zu int (z. B. DMR-IDs)."""
    if isinstance(node, dict):
        return {k: _resolve_env_refs(v, env, f"{path}.{k}") for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve_env_refs(v, env, f"{path}[]") for v in node]
    if isinstance(node, str) and node.startswith("env:"):
        key = node[4:]
        val = os.environ.get(key) or env.get(key)
        if val is None:
            raise SystemExit(
                f"Config-Platzhalter '{node}' ({path}) nicht aufgeloest: "
                f"'{key}' weder als Umgebungsvariable noch in .env gesetzt. "
                f"Vorlage: .env.example")
        return int(val) if val.isdigit() else val
    return node


def load_config(args):
    cpath = config_path_for(args)
    if cpath.exists():
        cfg = yaml.safe_load(cpath.read_text(encoding="utf-8")) or {}
        return _resolve_env_refs(cfg, _load_dotenv())
    return {}


def cmd_fetch(args):
    cfg = load_config(args)
    regions = cfg.get("regions") or []
    if args.region:
        regions = [{"name": args.region, "bundesland": args.bundesland or "",
                    "radius_km": args.radius_km,
                    "locator": args.locator or ""}]
    if not regions:
        raise SystemExit("Keine Region angegeben (--region oder Config).")
    out_dir = export_dir_for(args)
    out_dir.mkdir(parents=True, exist_ok=True)
    cands = build_candidates(regions, cfg)
    (out_dir / "candidates.json").write_text(
        json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cands)} Kandidaten -> {out_dir / 'candidates.json'}")
    write_mask(cands, out_dir / "review.html")


def cmd_build(args):
    cfg = load_config(args)
    out_dir = export_dir_for(args)
    sel = json.loads(Path(args.selection).read_text(encoding="utf-8"))
    cands = json.loads((out_dir / "candidates.json").read_text(encoding="utf-8"))
    names = sel.get("names", {})
    selected = []
    for e in cands:
        if e["id"] in sel.get("selected", []):
            if str(e["id"]) in names:
                e["name"] = names[str(e["id"])]
            selected.append(e)
    # Obergrenzen pro Dienst (limits in codeplug.yaml), naechste zuerst -
    # je REGION, sonst wuerden weit entfernte Regionen (z. B. NZ) von der
    # naeheren Hauptregion komplett verdrängt.
    limits = cfg.get("limits") or {}
    for svc, mx in limits.items():
        by_reg = {}
        for e in selected:
            if e["service"] == svc:
                by_reg.setdefault(e.get("region", ""), []).append(e)
        for reg_name, es in by_reg.items():
            if len(es) > mx:
                es.sort(key=lambda x: x.get("dist_km") or 9e9)
                drop = set(id(e) for e in es[mx:])
                selected = [e for e in selected if id(e) not in drop]
                print(f"  Limit {svc} [{reg_name}]: {len(es)} -> {mx} (naechste zuerst)")
    from datetime import date
    outdir = out_dir / f"{date.today():%Y-%m-%d}-codeplug"
    written, copied, imp_files = gen_csvs(selected, cfg, outdir)
    print(f"Export -> {outdir}")
    for k, v in written.items():
        print(f"  generiert: {k} ({v} Zeilen)")
    print(f"  kopiert (Werks-Defaults): {len(copied)} Dateien")
    print(f"  Import-Set -> {out_dir / 'import-set'} "
          f"({len(imp_files)} Dateien, siehe 00-ANLEITUNG.txt)")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="Region recherchieren")
    f.add_argument("--region"); f.add_argument("--bundesland", default="")
    f.add_argument("--locator", default="")
    f.add_argument("--radius-km", type=int, default=60)
    f.add_argument("--config", help="Pfad zur Config "
                                   "(Default: config/codeplug.yaml)")
    f.set_defaults(fn=cmd_fetch)
    b = sub.add_parser("build", help="CSV-Export aus Auswahl erzeugen")
    b.add_argument("--selection", required=True)
    b.add_argument("--config", help="Pfad zur Config "
                                   "(Default: config/codeplug.yaml)")
    b.set_defaults(fn=cmd_build)
    l = sub.add_parser("listregions", help="Bundesland-Zentroiden")
    l.set_defaults(fn=lambda a: [print(k) for k in sorted(BUNDESLAND_CENTER)])
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
