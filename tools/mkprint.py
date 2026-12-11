#!/usr/bin/env python3
"""mkprint.py - Druckfertige Uebersicht (PDF) des NZ-Codeplugs.

Erzeugt aus export/codeplug-nz/candidates.json eine HTML-Seite mit
Leaflet/OSM-Karte (Relais + Whanganui eingezeichnet) und sortierten
Tabellen (Entfernung Luftlinie ab Whanganui). Die PDF wird ueber
Chrome Headless gedruckt.

Aufruf:
    python tools/mkprint.py [--config config/codeplug-nz.yaml]
Ausgabe:
    export/codeplug-nz/print/codeplug-uebersicht.pdf (+ .html)
"""
import csv, json, math, re, sys, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "export" / "codeplug-nz" / "print"
HOME = (-39.93, 175.05)          # Whanganui (config: lat/lon)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

SERVICE_DE = {
    "analog": "Analoge Relais (FM)",
    "dmr": "DMR-Relais",
    "prs": "PRS (NZ UHF Citizen Band)",
    "marine": "Seefunk / Marine VHF (nur RX)",
    "airband": "Flugfunk Airband AM (nur RX)",
    "radiosonde": "Radiosonden (nur RX)",
    "satellite": "Satelliten (nur RX)",
    "fm_broadcast": "UKW-Rundfunk (nur RX)",
}
ORDER = ["analog", "dmr", "prs", "marine", "airband", "radiosonde",
         "satellite", "fm_broadcast"]

def dist_km(a, b):
    R = 6371.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = math.radians(b[0]-a[0]); dl = math.radians(b[1]-a[1])
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(h))

def esc(s):
    return (str(s) if s is not None else "").replace("&","&amp;").replace("<","&lt;")

def table(entries, cols):
    th = "".join(f"<th>{c}</th>" for c,_ in cols)
    trs = []
    for e in entries:
        tds = "".join(f"<td>{esc(f(e))}</td>" for _,f in cols)
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"

def main():
    cand = json.load(open(ROOT/"export/codeplug-nz/candidates.json",
                          encoding="utf-8"))
    sel = set(json.load(open(ROOT/"export/codeplug-nz/selection.json",
                             encoding="utf-8"))["selected"])
    # Nur die wirklich im Codeplug gelandeten Kanaele (Display-Namen!) -
    # inkl. der build-Limits (naechste zuerst je Dienst, wie cpsgen.py)
    import yaml
    sys.path.insert(0, str(Path(__file__).parent))
    from cpsgen import _resolve_env_refs, _load_dotenv
    cfg = _resolve_env_refs(
        yaml.safe_load(open(ROOT/"config/codeplug-nz.yaml", encoding="utf-8")),
        _load_dotenv())
    cand = [e for e in cand if e["id"] in sel]
    for svc, mx in (cfg.get("limits") or {}).items():
        es = sorted((e for e in cand if e["service"] == svc),
                    key=lambda x: x.get("dist_km") or 9e9)
        drop = set(id(e) for e in es[mx:])
        cand = [e for e in cand if id(e) not in drop]
    for e in cand:
        if e.get("lat") and e.get("lon") and not e.get("dist_km"):
            e["dist_km"] = round(dist_km(HOME, (e["lat"], e["lon"])), 1)

    by_svc = {}
    for e in cand:
        by_svc.setdefault(e["service"], []).append(e)

    # --- Relais durchnummerieren (Karten-Nr. = Tabellen-Nr.), ----------
    # analog 1..n, DMR n+1.. – jeweils nach Entfernung sortiert
    _no = 0
    for svc in ("analog", "dmr"):
        for e in sorted(by_svc.get(svc, []),
                        key=lambda x: (x.get("dist_km") or 9999, x.get("name",""))):
            _no += 1
            e["_no"] = _no

    # --- Marker JSON fuer Leaflet ------------------------------------
    marks = []
    color = {"analog": "#1565c0", "dmr": "#c62828", "prs": "#2e7d32"}
    for svc in ("analog", "dmr"):
        for e in by_svc.get(svc, []):
            if not e.get("lat"): continue
            marks.append({
                "lat": e["lat"], "lon": e["lon"],
                "c": color[svc], "n": e["_no"],
                "t": f"{esc(e.get('name',''))} – {esc(e.get('city',''))} "
                     f"RX {e.get('rx_freq')} / TX {e.get('tx_freq')} MHz, "
                     f"{e.get('dist_km','?')} km"})

    # --- Tabellen -----------------------------------------------------
    secs = []
    col_freq = [("Kanalname (Display)", lambda e: e["name"]),
                ("Standort", lambda e: e.get("city", "")),
                ("RX MHz", lambda e: f"{e.get('rx_freq',0):.4f}" if e.get("rx_freq") else ""),
                ("TX MHz", lambda e: f"{e.get('tx_freq',0):.4f}" if e.get("tx_freq") else ""),
                ("Band", lambda e: e.get("band", "")),
                ("CTCSS", lambda e: e.get("ctcss") or ""),
                ("km", lambda e: e.get("dist_km", ""))]
    for svc in ORDER:
        es = sorted(by_svc.get(svc, []),
                    key=lambda e: (e.get("dist_km") or 9999, e.get("name","")))
        if not es: continue
        if svc in ("analog", "dmr"):
            cols = [("#", lambda e: e.get("_no",""))] + col_freq
        elif svc == "prs":
            cols = [("Kanal", lambda e: e["name"]),
                    ("RX/TX MHz", lambda e: f"{e.get('rx_freq',0):.3f}"),
                    ("km", lambda e: e.get("dist_km", ""))]
        else:
            cols = [("Name", lambda e: e["name"]),
                    ("Ort/Info", lambda e: e.get("city") or e.get("note","")),
                    ("Freq MHz", lambda e: f"{e.get('rx_freq',0):.4f}" if e.get("rx_freq") else ""),
                    ("km", lambda e: e.get("dist_km", ""))]
        secs.append(f"<h2>{SERVICE_DE[svc]} <span class=n>({len(es)})</span></h2>"
                    + table(es, cols))

    # Mini-Tabelle: die naechsten 22 analogen Relais (Seite 1 neben Karte)
    near = sorted(by_svc.get("analog", []),
                  key=lambda e: (e.get("dist_km") or 9999))[:22]
    near_tbl = table(near, [
        ("#", lambda e: e.get("_no","")),
        ("Kanalname", lambda e: e["name"]),
        ("Standort", lambda e: e.get("city","")),
        ("RX MHz", lambda e: f"{e.get('rx_freq',0):.4f}"),
        ("km", lambda e: e.get("dist_km",""))])

    # --- DMR-Talkgroups im Codeplug -----------------------------------
    # getrennt: BrandMeister NZ / BrandMeister DE ("Nachhause", -DL-Zonen)
    # / ZL-TRBO NZ (statisch provisioniert). TG-Nr aus contacts[].
    tg_by_name = {}
    for c in cfg.get("contacts") or []:
        tg_by_name[c["name"]] = c["id"]

    def tg_rows(names, slot):
        return [{"tg": tg_by_name.get(n, "?"), "name": n, "slot": slot}
                for n in names]

    tg_cols = [("TG", lambda e: e["tg"]),
               ("Name (Display)", lambda e: e["name"]),
               ("Timeslot", lambda e: f"TS{e['slot']}")]

    tg_secs = []
    bm_nz = cfg.get("dmr_channels") or {}
    rows = tg_rows(bm_nz.get(1, []), 1) + tg_rows(bm_nz.get(2, []), 2)
    tg_secs.append("<h3>BrandMeister NZ <span class=n>(pro BM-Relais als "
                   "Kanäle; dynamisch aufmachbar)</span></h3>"
                   + table(rows, tg_cols))

    home = cfg.get("dmr_channels_home") or {}
    if home.get("enabled"):
        rows = tg_rows(home.get("talkgroups") or [], home.get("slot", 1))
        # -DL-Zonen = BrandMeister-Relais im gebauten Plug; Zonenname wie
        # im Generator: "<CALL>-DL <ORT>" (16 Zeichen, Ort gekuerzt)
        from cpsgen import norm_name as _norm_name
        sfx = home.get("zone_suffix", "-DL")
        bm_relays = sorted(
            {_norm_name(f"{(e.get('callsign') or e['name'].split()[0])}{sfx} "
                        f"{re.sub(r'[a-zA-Z]{2}\\d{2}[a-zA-Z]{2}$', '', (e.get('city') or '').strip())}".strip())[:16]
             for e in by_svc.get("dmr", [])
             if e.get("network") == "BrandMeister"})
        tg_secs.append("<h3>BrandMeister Deutschland – „Nachhause\"-Zonen "
                       "<span class=n>(je BM-Relais eine Zone "
                       "<code>&lt;CALL&gt;%s</code>, TS%d)</span></h3>"
                       % (sfx, home.get("slot", 1))
                       + table(rows, tg_cols)
                       + "<div class=tgnote>Zonen (%d): %s — zusätzlich "
                       "die Hotspot-Zone <b>PISTAR-DL</b> (eigener Pi-Star, "
                       "RX/TX 438.800 MHz, low power): dieselben TGs <i>plus</i> "
                       "TG265112 Notfunk, TG263112 HiOrg, TG263113 Wetter, "
                       "TG9112 EMCOM-EU, TAC1–4 (TG26200/26299/26233/26266)</div>"
                       % (len(bm_relays), ", ".join(bm_relays)))

    trbo = (cfg.get("dmr_channels_by_network") or {}).get("ZL-TRBO") or {}
    if trbo:
        rows = tg_rows(trbo.get(1, []), 1) + tg_rows(trbo.get(2, []), 2)
        trbo_relays = sorted({e.get("callsign") or e["name"].split()[0]
                              for e in by_svc.get("dmr", [])
                              if e.get("network") == "ZL-TRBO"})
        tg_secs.append("<h3>ZL-TRBO NZ <span class=n>(statisch provisioniert "
                       "– keine anderen TGs möglich!)</span></h3>"
                       + table(rows, tg_cols)
                       + "<div class=tgnote>TRBO-Relais im Plug (%d): %s</div>"
                       % (len(trbo_relays), ", ".join(trbo_relays)))
    tg_section = ("<h2>DMR-Talkgroups im Codeplug</h2>" + "".join(tg_secs))

    # --- Stufe 1: Karte als PNG rendern (Leaflet druckt nicht zuver-
    # laessig -> Screenshot im Headless-Modus, dann als <img> einbetten)
    OUT.mkdir(parents=True, exist_ok=True)
    map_html = OUT/"_map.html"
    map_png  = OUT/"_map.png"
    map_html.write_text(f"""<!doctype html><html><head><meta charset=utf-8>
<link rel=stylesheet href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body{{margin:0}}#map{{width:940px;height:1420px}}</style>
</head><body><div id=map></div><script>
var m = L.map('map', {{preferCanvas:true, zoomControl:false, attributionControl:false,
  zoomSnap:0.1, zoomDelta:0.1}}).setView([{HOME[0]},{HOME[1]}], 7);
L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(m);
var marks = {json.dumps(marks)};
// nur Nordinsel einrahmen (Suedinsel-Relais bleiben in den Tabellen)
m.fitBounds([[-34.2, 173.0], [-41.35, 178.85]]);
// Rest der Suedinsel im Bildausschnitt abdecken (Farewell-Golden-Bay-
// Zipfel liegt noerdlich der Cook-Strait-Linie -> mit Wasserfarbe uebermalen)
// Suedinsel abdecken (Farewell/Golden Bay bis Marlborough); das
// Gebiet liegt komplett im aeusseren Wasserton #aad3df
L.rectangle([[-40.3,171.5],[-41.5,174.45]],
            {{stroke:false,fillColor:'#aad3df',fillOpacity:1}}).addTo(m);
// Suedinsel-Marker ausblenden: westlich 174.3 & suedlich -40.8 raus
// (deckt Nelson/Marlborough/Golden Bay ab; Wellington 174.78 bleibt)
marks = marks.filter(function(p){{return p.lat > -40.8 || p.lon > 174.3;}});
// Ueberlappende Nummern-Marker entzerren: paarweise auseinander-
// schieben (Pixelraum), bis mind. 24px Abstand; Linie zur echten
// Position bleibt als Zuordnung sichtbar.
var pts = marks.map(function(p){{return m.latLngToLayerPoint([p.lat,p.lon]);}});
var orig = pts.map(function(p){{return L.point(p.x,p.y);}});
for (var it=0; it<120; it++) {{
  var moved=false;
  for (var i=0;i<pts.length;i++) for (var j=i+1;j<pts.length;j++) {{
    var dx=pts[j].x-pts[i].x, dy=pts[j].y-pts[i].y;
    var d=Math.sqrt(dx*dx+dy*dy);
    if (d<24) {{
      var ux = d>0.01 ? dx/d : Math.cos(i+j), uy = d>0.01 ? dy/d : Math.sin(i+j);
      var push=(24-d)/2+0.5;
      pts[i].x-=ux*push; pts[i].y-=uy*push;
      pts[j].x+=ux*push; pts[j].y+=uy*push;
      moved=true;
    }}
  }}
  if (!moved) break;
}}
marks.forEach(function(p,i){{
  var ll = m.layerPointToLatLng(pts[i]);
  if (pts[i].distanceTo(orig[i]) > 2)
    L.polyline([m.layerPointToLatLng(orig[i]), ll],
               {{color:'#444',weight:1,opacity:.7}}).addTo(m);
  L.marker(ll,{{icon:L.divIcon({{
    html:'<div style="width:20px;height:20px;border-radius:50%;'
        +'background:'+p.c+';border:1.5px solid #fff;color:#fff;'
        +'font:bold 9px/20px sans-serif;text-align:center;'
        +'box-shadow:0 0 2px #000">'+p.n+'</div>',
    iconSize:[20,20],iconAnchor:[10,10],className:''}})}}).addTo(m);
}});
// Home-QTH obendrauf
L.circleMarker([{HOME[0]},{HOME[1]}],{{radius:9,color:'#2e7d32',weight:4,
  fillOpacity:.9}}).addTo(m);
</script></body></html>""", encoding="utf-8")
    subprocess.run([CHROME, "--headless", "--disable-gpu",
                    "--virtual-time-budget=45000",
                    "--window-size=940,1420",
                    f"--screenshot={map_png}", str(map_html)],
                   timeout=120, check=False)
    import base64
    png64 = base64.b64encode(map_png.read_bytes()).decode()

    html = f"""<!doctype html><html lang=de><head><meta charset=utf-8>
<title>D890UV NZ-Codeplug – Whanganui</title>
<style>
 @page {{ size: A4 landscape; margin: 8mm; }}
 body {{ font: 8.5pt/1.25 "Segoe UI",Arial,sans-serif; margin:0; }}
 h1 {{ font-size:14pt; margin:0 0 2mm; }}
 .sub {{ color:#555; margin-bottom:4mm; font-size:8pt; }}
 h2 {{ font-size:10.5pt; margin:5mm 0 1.5mm; border-bottom:1.4px solid #1565c0; }}
 h2 .n {{ color:#777; font-weight:400; }}
 table {{ border-collapse:collapse; width:100%; }}
 th,td {{ border:0.6px solid #bbb; padding:1px 4px; text-align:left; }}
 th {{ background:#e8eef7; }}
 tbody tr:nth-child(even) td {{ background:#f4f7fb; }}
 #map {{ display:block; height:150mm; border:1px solid #999; margin:0 auto; }}
 .toprow {{ display:flex; gap:5mm; align-items:flex-start; }}
 .toprow .left {{ flex:1 1 auto; }}
 .toprow .right {{ flex:0 0 auto; }}
 .legend {{ font-size:8pt; margin-top:1mm; text-align:center; }}
 .sw {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin:0 4px 0 10px; vertical-align:-1px; }}
 h3 {{ font-size:9.5pt; margin:3mm 0 1mm; }}
 h3 .n {{ color:#777; font-weight:400; font-size:8pt; }}
 .tgnote {{ font-size:8pt; color:#444; margin:0.5mm 0 2mm; }}
 .tgbrk {{ break-before: page; }}
</style></head><body>
<h1>AnyTone D890UV – Codeplug Neuseeland Nordinsel</h1>
<div class=sub>DL9FHX · Standort Whanganui (RF70, −39.93/175.05) ·
Entfernungen = Luftlinie in km · Stand 2026-12-11 · Modus 0 (TX: VHF 136–174 / UHF 400–480 MHz)</div>
<div class=toprow>
<div class=left>
<h2 style="margin-top:0">Die nächsten Relais ab Whanganui</h2>
{near_tbl}
</div>
<div class=right>
<img id=map src="data:image/png;base64,{png64}">
<div class=legend>
 <span class=sw style="background:#1565c0"></span>analog
 <span class=sw style="background:#c62828"></span>DMR
 <span class=sw style="background:#2e7d32"></span>Whanganui
 · © OSM · Südinsel s. Tabellen
</div>
</div>
</div>
{''.join(secs)}
<div class=tgbrk></div>
{tg_section}
</body></html>"""

    hp = OUT/"codeplug-uebersicht.html"
    hp.write_text(html, encoding="utf-8")
    pdf = OUT/"codeplug-uebersicht.pdf"
    subprocess.run([CHROME, "--headless", "--disable-gpu",
                    "--virtual-time-budget=45000",
                    f"--print-to-pdf={pdf}",
                    "--no-pdf-header-footer", str(hp)],
                   timeout=120, check=False)
    print("MAP :", map_png, map_png.exists() and map_png.stat().st_size, "B")
    print("HTML:", hp)
    print("PDF :", pdf, pdf.exists() and pdf.stat().st_size, "B")

if __name__ == "__main__":
    main()
