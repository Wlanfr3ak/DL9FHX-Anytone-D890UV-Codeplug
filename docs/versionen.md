# Versionslandschaft & Risiken: AnyTone AT-D890UV

Stand: 2026-12-11. Auswertung externer Quellen (Firmware-Changelogs, CPS-
Versionen, Drittprojekte, öffentliche Codeplugs) — Ziel: wissen, welche
Versionen existieren, was beim Mischen schiefgeht, und wo unsere eigenen
Annahmen geprüft werden können.

**Projekt-Constraint: unser Gerät bleibt auf FW 1.04** (Absprache mit dem
Verkäufer — keine Firmware-Updates). Alle Erkenntnisse unten respektieren
das: Firmware-Flash-Protokolle sind dokumentiert, werden aber von unserem
Tooling nie ausgelöst.

## 1. Drei verschiedene „Versionen" — nie vermischen

| Namespace | Beispiele | Wo geprüft | Bedeutung |
|---|---|---|---|
| **Firmware/Hardware-Revision** | `V100` (FW 1.03/1.04), V101/V102 | Identify-Bytes 9–12 im PROGRAM-Handshake | Memory-Map & Protokoll gelten pro Revision; qdmr/codeplug-studio vermessen **nur gegen V100** |
| **Firmware-Release** | 1.03 / **1.04 (unser)** / 1.05 / 1.06c β | Menü → Device Info | Feature-Set & Bugfixes (s. Tabelle unten) |
| **.rdt-Dateiformat** | V1220, V1230, V1231–V1260/61, **V1320** | Offset 0 + Trailer der .rdt | CPS-Version-spezifisch; CPS 1.03/1.04/1.05 speichern **verschiedene** Formate; Ghidra: `FUN_0090d870` akzeptiert exakt die Liste oben |

Die CPS-Gate (`Mod_DV13_Load_File.bas:845`) nimmt exakt V100/V101/V102 —
CPS und Firmware sind gekoppelt. Eine CPS-Version ≠ Firmware-Version ≠
Dateiformat-Version.

## 2. Firmware-Releases (Quelle: W9JAM-Changelog-PDF, anytoneusa.com, anytone.net)

| Release | Datum | Highlights | Relevanz für uns |
|---|---|---|---|
| 1.03 | 2025-12-25 | Vendor-Changelog: NOAA ins Hauptmenü; ARC4-Fix; MDC1200-Deviations-Fix; TX-Preamble CPS↔Gerät; **Fix „CPS can't show scan list correctly when read a big scan list"** (erklärt unseren ScanList.CSV-Crash); CPS-1.03; Paket enthält als einziges BT-UFW+OTA-APK, Manuals, VCP-Treiber; NR **V110**; binär-diff in `firmware-1.05-diff.md` | – |
| **1.04** | 2026-03-07 | Vendor-Changelog: Freq-Step-Taste; APRS/NR-Versionsinfo; APRS-Prompt-Fix; SubSpk-in-TX-Mute; VHF-RX bei AM-Fix; APRSDroid-Beacon-Fix; Auto-Backlight im Scan; **„Last Call shows callsign"-Fix**; UTC+0-Datum-Fix; NXDN-SMS-Reply-Delay; eigener AM-Freq-Step; Repeater-Whitelist-Option. NR-Board V112, Icon V1.01, SCT3288 V3_01_01A6, BT 10024 | **fest pinnt** |
| 1.05 stable | 2026-05-21 | DMR-only; Scan-Groups 50→**100**; analog APRS-RX; TZ +9:30/+10:30 ergänzt (NZ-relevant!); DTMF VFO B; NR-Board-Recovery PF1+PF3; **binär verifiziert**: Sprach-Swap Türkisch→Russisch, Action-Enum identisch, +0x300 Image — vollständiger Diff in `firmware-1.05-diff.md` | Memory-Map offenbar gleich (dmr-tools v1.05-Map matcht qdmr), Flash-Adressen +Shift (Registry 0x0813ffc4→0x081405a0) → Write-Whitelist bleibt V100-only |
| 1.06c β | 2026-09-21 | DMR+NXDN; CPS „Tool → JSON Data Import/Export" für Optional Settings über D878UV/878UVII/D578UV/D168UV/D890UV | Beta; NXDN nur mit passender Hardware |

Nach jedem FW-Update ist ein MCU-Reset Pflicht (PTT+PF1 beim Power-On,
„Are you sure you want to Initialize Radio") — **löscht die komplette
Konfiguration**. Für uns irrelevant (kein Update geplant), aber erklärt,
warum Fremd-Backups von anderen FW-Ständen nicht 1:1 portable sind.

**Firmware-Flash-Protokoll** (nur dokumentiert, nie genutzt): Update-Modus
= PTT+PF3 beim Einschalten (rote LED blinkt, Screen dunkel) — **gleiche
USB-ID 0483:5740**, Unterscheidung nur per Ident-Byte 8 (Bootloader `0x00`
vs. Normal-Mode = Band-Code). Frames: 40 B (`01`+addr LE32+32 data+sum16+`06`),
921600 baud. Quelle: codeplug-studio `firmware.md` + MM9PDY-Projekt.
`anytone_proto.py` sendet niemals UPDATE-Frames.

## 3. Band-/Mode-Codes (LocalInfo+0x03, Ident-Byte 8) — die „Bandsperre"

Vollständige Firmware-Tabelle (codeplug-studio `band-code.md`, aus der
Stock-V1.05-Firmware gelesen; TX wird **an PTT** erzwungen, RX immer voll):

| Code | CPS-Caption | TX UHF / VHF |
|---|---|---|
| **0** | **Commercial Europe** | **400–480 / 136–174** ← unser Stand |
| 1 | Commercial US | 400–480 / 136–174 |
| 2 | Mode 000002 | 430–440 / 144–146 |
| 3 | Amateur Europe | 430–440 / 144–146 |
| 7 | Amateur US | 420–450 / 144–148 |
| 10 | Amateur Australia/Canada | 430–450 / 144–148 |
| 14 | Maintenance (Password `890#` nötig, sonst →0) | 400–520/136–174 + 220–225 |
| 18 | Mode 000018 | 420–450 / 144–148 (+220 RX) |
| … | (volle Tabelle 0–18 in band-code.md bzw. docs/bandsperre.md) | |

- CPS speichert den Code **in der .rdt** und verweigert den Write bei
  Mismatch mit „Band Error!" (schliesst den Port **ohne END**) — exakt das
  Verhalten, das wir beim ersten Schreibversuch sahen.
- **Range-Change wiped beim nächsten Boot**: Kanäle, Zonen, Scanlisten,
  Zonennamen, komplette Settings-Unit — deckt sich 1:1 mit unserer
  Mode-0-Umstellung (danach war alles leer).
- Die CPS selbst kann die Range **nie** schreiben (kein Codeplug-Wert) —
  nur LocalInfo-Writes (AT-Options-Tool, codeplug-studio Danger-Zone).

## 4. Drittprojekte & was wir von ihnen übernommen haben

| Projekt | URL/Stand | Nutzen für uns |
|---|---|---|
| **qdmr-Fork** `ranzbak/qdmr` @ `d890uv-support` | geklont: `C:\Users\fabia\qdmr-ref` | Wire-Protokoll + Memory-Map, usbmon-verifiziert |
| **codeplug-studio** (pskillen) | geklont: `C:\Users\fabia\cps-studio-ref` | **tiefste Quelle**: Emulator-Läufe der echten V1.05-Firmware → Session-Semantik (R-nach-W-Hazard, END-Commit-Walk, A/B-Hälften), Vital-Backup-Konzept, Band-Tabelle, Write-Verifikation cross-session |
| **dmr-tools.github.io** | `codeplugs/d890uv_1.05.html` | komplette v1.05-Memory-Map-Doku — matcht qdmr-Offsets (Cross-Check ✓) |
| **AesApp WebCPS** | cps.aes.app | unterstützt FW 1.03/1.04/1.05; .rdt-Import je CPS-Version unterschieden — wrong format wird erkannt & benannt; 16 öffentliche Codeplugs zum Vergleich |
| **MM9PDY-Firmware** (`anytone-d890-firmware`, privat) | via codeplug-studio zitiert | Mod-Firmware mit eigenem Settings-Store; JSON-Patch-Format für Releases; beweist: Felder wandern zwischen Firmware-Ständen (z. B. TZ-Renummerierung bei 878UVII FW 4.00) |

## 5. Öffentliche Codeplugs / Referenz-Backups

- **anytoneusa.com**: Sample-Codeplugs Mode 07 (PapaSys v1.03, SNARS v1.03) — CPS-1.03-Format
- **AesApp cps.aes.app**: 16 öffentliche Plugs (z. B. `890_v1_05_mode_10_Basic_BC_DMR`, NEDECN 1487 Kanäle, KV4TN) — v1.05-Format
- **Unsere eigenen**: CPS-Export `geraet-backup/` + binäres .rdt (58.692 B) + ab jetzt `.img`-Vollbackups inkl. Vital-Regionen

**Vorsicht beim Vergleich**: CPS-1.03-Plugs sind V1220/V123x-Format, unsere
CPS 1.04 schreibt V1320 — nicht direkt austauschbar. Fremde .rdt niemals
ungelesen aufs Gerät schreiben (Band-Code-Mismatch → „Band Error!"; falsche
Format-Version → CPS verweigert oder misinterpretiert).

## 6. Risikomatrix — was kann schiefgehen

| Risiko | Auslöser | Schutz |
|---|---|---|
| Factory-Reset „Program error please initialise the radio!" | (a) Write der Sektor-Marker +0x3fbf0/+0x3fff0; (b) Kanal-Kontakt-Index 0xFFFFFFFF; (c) Codeplug mit Kanälen aber **0 Zonen** | (a) hard refuse im Tool ✓ (b/c) kommen aus unserem Generator nicht vor; CPS-Restore als Recovery-Pfad |
| **Writes nie committed** | `R` nach erstem `W` in derselben Session → END überspringt den Commit-Walk | Tool liest in Schreib-Sessions nie; Verify erst nach END+Reboot in neuer Session ✓ |
| Falsche Verify (grün, obwohl nichts geschrieben) | In-Session-Reads liefern Flash, nicht Write-Stand | cross-session Verify ✓ |
| Oversized Write-Frames | len ≠ 0x10 → Radio desynchronisiert (Hardware-belegt) | Write fest 16 B ✓ |
| Kalibrierung verloren | Tune-Unit-Rewrite erased 261.057 von 262.144 Bytes; werksindividuell, **unwiederbringlich** | Vital-Backup (4×256 KiB, doppelt gelesen, Hash-verglichen) in jedem Auto-Backup ✓; Vital wird nie geschrieben |
| Stun/Kill-Flag + END | END löscht Flag und erased/rewrites LocalInfo | Guard vor jeder Session; bei gesetztem Flag Port ohne END schließen → Power-Cycle ✓ |
| Band-Mismatch .rdt ↔ Gerät | CPS „Band Error!" | Wir schreiben binär direkt; Band-Code wird beim Identify gemeldet (Byte 8) |
| Falsche FW-Revision | Memory-Map nur gegen V100 vermessen | Write-Whitelist `KNOWN_WRITE_FW={"V100"}` ✓ |
| Fremde .rdt / ältere CPS-Formate | V1220/123x vs. V1320; CPS verweigert oder fehlinterpretiert | Nur eigene erzeugte/backupte Images verwenden |
| Range-Change | wiped Config beim nächsten Boot | wir ändern die Range nicht mehr (Mode 0 steht); Backups liegen bereit |
| Pipelining | >2 KiB in flight / parallele W-Frames verlieren ACKs | lock-step writes ✓ |

## 7. Firmware-Hinweis NZ-Betrieb (Info, keine Aufforderung)

FW 1.05 ergänzt die Timezones **+9:30/+10:30** und hebt Scan-Groups auf 100.
Für NZ (UTC+12/+13) ist 1.04 ausreichend (+12/+13 existieren); Scanlisten
mit ≤50 Mitgliedern bleiben wir ohnehin innerhalb der 1.04-Grenzen. Die
Verkäufer-Absprache (1.04 bleibt) kollidiert mit nichts in unserem Setup.

## 8. Verifizierte vs. unverifizierte Annahmen

- **HW-verifiziert (fremd)**: Protokoll & Map (qdmr usbmon), Session-
  Semantik (codeplug-studio Emulator + Hardware-Runs), Sektor-Marker-
  Konsequenz, oversized-write-Desync, 0xf0-Reads (~2,3 s/256 KiB).
- **Erster eigener Backup-Lauf 2026-12-11: PASS** (918 Segmente,
  1,5 MB in 20 s, Vital doppelt gelesen & stabil, geflashter v0.20.0-
  Stand vollständig dekodierbar — Details in `protokoll.md`
  „Verifikationsstand").
- **FW-1.04-Spezifikum gefunden**: `vital-tune-b` (`0x04F40000`) liefert
  auf unserem Gerät **eigene Bytes**, nicht die LocalInfo-Umlenkung, die
  codeplug-studio auf V1.05 beobachtete; `vital-local-info` ==
  `vital-local-info-b`. Belegt empirisch, was die Risikomatrix sagt:
  Details unterscheiden sich je Firmware-Stand — deshalb Backup vor
  allem und Write-Whitelist eng.
