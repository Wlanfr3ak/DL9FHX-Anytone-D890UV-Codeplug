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
| `V1320` @0x43c48c | `FUN_0090d870`, `FUN_009185d0` | Datei-Versionsprüfung; akzeptiert V1231–V1261, V1220, V1230, **V1320** |
| `V1320` ×3 | `FUN_00751630` (~440 Zeilen, voll decompiliert) | Wahrscheinlich der **.rdt-Save-Serializer** |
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

## Wege zu „echtem" Flashen ohne CPS-UI

1. **qdmr** (github.com/hmatuschek/qdmr, Open Source, Linux/macOS/Win):
   implementiert das AnyTone-Seriell-Protokoll nativ für D868/878/578/
   D168; **D890UV-Support ist wegen Neuheit ggf. nur teilweise** —
   Status im Repo prüfen. Direktester Weg für Linux-Flash.
2. **Eigenes Flashtool**: das COM-Protokoll aus
   `SetCommDataByXxx`/`GetXxxFromCommData` rekonstruieren oder den
   COM-Verkehr mitschneiden (USBPcap/SerialMon während eines Writes)
   und in Python nachbauen. Machbar, aber der größte Aufwand.
3. **CPS unter Wine**: VB6 + COM-Port-Mapping auf `/dev/ttyUSB*` geht
   grundsätzlich; unsere pywinauto-UI-Automation läuft dort aber nicht.
4. **Web AT Options** (cps.aes.app): Mode/Band-Wechsel über WebSerial —
   OS-unabhängig, unterstützt die D890UV (Account nötig).

Aktueller Stand der Vollautomatisierung (Windows): komplette Pipeline
`tools/cps_auto.py` — Öffnen, 1.LST-Import, Save, Model/Band-Set,
Optional-Setting-Edit (SQL), Write To Radio — alles ferngesteuert.
