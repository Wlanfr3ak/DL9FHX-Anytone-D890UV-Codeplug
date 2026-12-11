# Ghidra Reverse-Engineering: D890UV.exe (CPS 1.04)

Stand: 2026-12-11. Projekt dauerhaft unter
`C:\Users\fabia\ghidra-projects\D890UV` gespeichert.

## Setup

- CPS: `C:\Program Files (x86)\D890UV_1.04\D890UV.exe`, 5,4 MB,
  **VB6-Native-Code** (MSVBVM60.DLL, `VB5!`-Signatur) — kein .NET,
  Dekompilierung entsprechend grob (riesige Monolith-Funktionen).
- Ghidra 12.2 (`C:\Users\fabia\Tools\ghidra_12.2_PUBLIC`), JDK 25
  (`C:\Program Files\Eclipse Adoptium\jdk-25.*` via `JAVA_HOME`).
- Headless-Aufruf (Leerzeichen-freie Pfade nötig!):
  `analyzeHeadless.bat C:\Users\fabia\ghidra-projects D890UV
   -import C:\Users\fabia\D890UV.exe
   -postScript C:\Users\fabia\ghidra-scripts\<Skript>.java`
  Ergebnis-Log: `…\devin.exe-overflows\shell-b86c36-…\content.txt` (~1 MB).

## Verifizierte Fundstellen

| String/Adresse | Funktion | Bedeutung |
|---|---|---|
| `V1320` @0x43c48c | `FUN_0090d870`, `FUN_009185d0` | .rdt-**Open/Validate**; akzeptierte Versionsstrings (vollständig extrahiert 2026-12-11): `FUN_0090d870`: **V1220, V1230, V1231–V1260, V1320** · `FUN_009185d0`: **V1220, V1230, V1231–V1261, V1320**. Strings „Soft FileVersion:"/„Open FileVersion:"/„IsFileData_Ver_Error!" — die CPS vergleicht Datei- gegen Software-Version und lehnt fremde ab. Für einen eigenen .rdt-Writer: **V1320 an Offset 0 + als Trailer** ist Pflicht (CPS 1.04). **Achtung Namespace-Falle** (qdmr PORT-PLAN F1): diese V12xx/V13xx sind **Dateiformat**-Versionen, keine Firmware! Die Firmware-Revision ist V100/V101/V102, geprüft in `Mod_DV13_Load_File.bas:845` (Model `DV13M`). |
| `V1320` ×3 | `FUN_00751630` (~440 Zeilen, voll decompiliert) | **.rdt-Save-Serializer** — schreibt V1320 dreimal (Header @0, Trailer am Dateiende, s. `docs/rdt-format.md`); massiver `vbaStrCmp`/`vbaStrCat`-Einsatz bestätigt das ASCII-zentrische, variabel lange Record-Format |
| `Scan_Pri_Current` @0x452d40 | `FUN_00703fe0` (~14.000 Zeilen!) | Feld-Dispatcher: CSV-Spaltenname → Struct-Offset (OptionalSetting-Parsing) |
| `ScanList` @0x458f60 | `FUN_008d3a90` | CSV-Spaltenparser: Feldname → typisierter Offset (`I2Str`/`R8Str`/`UI1Str`/`LsetFixstr`) |
| `890#` @0x54f04 | Model-Information-Dialog | Passwort für Band-Auswahl (Doc-Ebene) |
| `Band 0`–`Band 18` @0x54a2c+ | Mode-Tabelle | 19 Band-Modi, siehe `docs/bandsperre.md` |
| `UHF{400-520 MHz}…` @0x47454+ | Titel-/Band-Strings | Band-Masken für den Fenstertitel |
| `SetCommDataBy{Channel,Zone,Scan,…}Error`, `GetXxxFromCommData_Error` @0x47e88+ | Serialisierer-Familie | Benennungsschema der Comm-Write/Read-Routinen |

Decompile-Timeouts (120 s) betrafen die großen VB6-Monolithen
(Write/Read-Pfade) — gezielt mit höherem Timeout nachholbar.

## Relevanz für Automatisierung

Die Analyse dokumentiert Format und Interna — sie automatisiert selbst
nichts. Was sie ermöglicht:

- **.rdt-Layout**: Header/Sektionen verifizierbar (`docs/rdt-format.md`),
  Scanlisten-Injektion ist damit bewiesen byte-korrekt.
- **CSV↔Struct-Mapping**: der Dispatcher zeigt, wie jede CSV-Spalte im
  binären Record landet → Grundlage für einen eigenen .rdt-Writer,
  der die CPS komplett umgeht.
- **Serielles Protokoll**: `SetCommDataByXxx`/`GetXxxFromCommData` sind
  die Read/Write-Primitives Richtung Gerät.

## Wege zu „echtem" Flashen ohne CPS-UI — Stand 2026-12-11 (gelöst)

1. **`tools/anytone_proto.py` (eigenes Tool, fertig)**: das COM-Protokoll
   musste NICHT mühsam aus `SetCommDataByXxx` rekonstruiert werden — der
   qdmr-Fork `ranzbak/qdmr` (Branch `d890uv-support`) hatte es bereits
   per usbmon-Captures der CPS vermessen **und die Adressen gegen
   `ModComm.bas`-Gates im CPS-Binary kreuzverifiziert** (z. B.
   SetCommDataBy5Tone gate 0x0092f022 → 5-Tone-Liste @0x03480000,
   SetCommDataBy2Tone gate 0x0092f020, SetCommDataByOneKey gate
   0x0092f030, SetCommDataByAlarm gate 0x0092f024). Protokoll +
   Memory-Map + Write-Safety: `docs/protokoll.md`. Reines Python +
   pyserial — läuft unter Linux/macOS/Windows.
2. **qdmr selbst** (Linux/macOS/Win, Qt): der Fork kann den Codeplug
   logisch lesen/schreiben (inkl. NXDN „Digital Protocol"); als
   Referenzimplementierung geklont unter `C:\Users\fabia\qdmr-ref`
   (nicht Teil dieses Repos).
3. **CPS unter Wine**: weiterhin theoretisch möglich, aber obsolet —
   `anytone_proto.py` deckt Transport-Ebene nativ ab.
4. **Web AT Options** (cps.aes.app): Mode/Band-Wechsel über WebSerial —
   OS-unabhängig, unterstützt die D890UV (Account nötig).

**Was Ghidra weiterhin einzigartig liefert** (nicht in qdmr): das
**.rdt-Dateiformat** — CPS-intern, nicht das Geraete-Memory-Layout.
Verbleibendes lohnendes Ziel: `FUN_00751630` vollständig mappen →
rein-pythonischer .rdt-Writer, der die CPS komplett umgeht (Generator
→ fertige .rdt ohne CPS-Import). Die Dispatcher `FUN_00703fe0`
(OptionalSetting) / `FUN_008d3a90` (ScanList) zeigen bereits das
CSV-Spalte→Struct-Offset-Mapping.

Aktueller Stand der Vollautomatisierung (Windows): komplette Pipeline
`tools/cps_auto.py` — Öffnen, 1.LST-Import, Save, Model/Band-Set,
Optional-Setting-Edit (SQL), Write To Radio — alles ferngesteuert.
