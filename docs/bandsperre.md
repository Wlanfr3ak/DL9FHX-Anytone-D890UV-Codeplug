# Bandsperre / Mode-Wechsel am AnyTone D890UV

Stand: 2026-12-11 – verifiziert am eigenen Gerät.

## Symptome

- **„TX Freq Error"** am Gerät beim PTT-Drücken auf Kanälen außerhalb
  der EU-Amateurbänder (bei uns: NZ-PRS 476–477 MHz, ZL-Relais-Eingänge
  146.05–147.975 MHz, Seefunk 156–162 MHz).
- **„Band Error!"** in der CPS beim *Write To Radio*, wenn der Codeplug
  eine andere Band-Mode trägt als das Gerät.

## Grundlagen: Wo die Bandsperre sitzt

- Die Band-Mode liegt **im Gerät** (separater Config-Bereich), nicht im
  Codeplug-File. Sie definiert die erlaubten TX-Bereiche; RX geht weiter.
- `Model → Model Information` in der CPS ändert nur die **Band des
  geladenen Dokuments** (geschützt durch Passwort `890#`, hardcoded in der
  CPS-Exe @0x54f04). Auswirkung aufs Gerät: **keine**
  (AnyTone/BridgeCom: „Changing the Band Mode in the CPS does not change
  the Band Mode in the radio").
- Beim *Write To Radio* prüft das Gerät: File-Band == Geräte-Band.
  Mismatch → „Band Error!", Schreiben wird verweigert.
- ⇒ Zum Ändern der Geräte-Band: **Test-Mode am Gerät** (unten), oder das
  AnyTone-Dealer-Tool **AT-Options** (bzw. Web-Variante cps.aes.app,
  unterstützt die D890UV).

## Mode-Wechsel am Gerät (Test-Mode)

> Achtung Tasten: gemeint ist die **„1" auf dem Ziffernblock/Keypad des
> Geräts** (die Tastatur mit den Zahlen 0–9 auf der Gerätefront), NICHT
> eine der Seiten-/Funktionstasten außen am Gerät (P1, P2, PF-Tasten o. ä.).

1. Vorher **Codeplug sichern** (CPS: Program → Read From Radio → Save As).
   Die Initialisierung löscht Kanäle, Zonen, Scanlisten und Settings.
   **Kalibrierungsdaten bleiben erhalten** – sie liegen in einem eigenen
   Factory-Flashbereich, den weder CPS noch Init antasten.
2. Gerät **ausschalten**.
3. **PTT + Zifferntaste „1"** (Keypad) gedrückt halten und Gerät
   **einschalten**. Halten, bis das Display **„TEST MODE"** zeigt,
   dann loslassen und booten lassen.
4. Display-Zeile unten zeigt **„MODE 0000x"** (aktueller Mode;
   bei uns 00003 = Amateur Europe).
5. **Kanal-Drehknopf** drehen → Ziel-Mode wählen (s. Tabelle unten).
   Sind Wunsch-Modi nicht auswählbar, verlangt das Gerät ein
   4-stelliges Passwort: beliebige Zifferntaste drücken →
   Passwortfeld erscheint → 4 Zeichen eingeben.
6. Bei der Auswahl erscheint „are you sure you want to initializing
   the radio" → **Ja** → Gerät initialisiert und bootet neu.
7. Kontrolle: `Settings → Device Info → Freq Range` zeigt die neuen
   Bereiche (bei Mode 0: `136-174 / 400-480`).

## Mode-Tabelle (aus CPS-Exe-Strings, D890UV FW 1.04)

| Mode | Name | TX-Bereiche (lt. Band-Strings) |
|---|---|---|
| 00000 | Commercial Europe | `UHF{400-480} VHF{136-174}` — TX = voller RX-Bereich |
| 00001 | Commercial US | – |
| 00002 | (Mode) | – |
| 00003 | **Amateur Europe** (Auslieferung EU) | VHF Tx 144–146, UHF Tx 430–440 |
| 00004 | Band4 | – |
| 00005 | Band5 | – |
| 00007 | Amateur US | VHF Tx 144–148, UHF Tx 420–450 |
| 00008 | Commercial | – |
| 00010 | Amateur Australia/Canada | VHF Tx 144–148, UHF Tx 420–450 |
| 00011 | Mode 0011 | `UHF{400-520} VHF{136-174}` |
| 00013 | Commercial | – |
| 00014 | Maintenance | Triband inkl. 220 MHz, weiteste Grenzen |
| 00016 | Amateur Thailand | – |
| 00017 | Commercial Thailand | UHF{Rx 430–440, Tx Off} … |
| 00018 | Mode | – |

Am Gerät waren nur einige Modi wählbar (z. B. 0, nicht 11/14).

**Für NZ gewählt: Mode 0 (Commercial Europe)** — deckt VHF 136–174
(ZL-Relais 146–148, Seefunk 156–162) und UHF 400–480 (PRS 476–477,
70cm-Relais) komplett ab.

## Danach: passenden Codeplug schreiben

Der Codeplug muss **dieselbe Band** tragen wie das Gerät:

1. CPS: `Model → Model Information` → Passwort `890#` → Band wählen
   (hier: Band 0) → OK → „Frequency data will be cleared" bestätigen.
   Dokument ist danach leer mit neuer Band (Titelzeile prüfen).
2. `Tool → Import → Import From File &List` → `1.LST` (alle CSVs).
3. `File → Save As` → .rdt.
4. Scanlisten per `tools/rdt_scanlist.py` injizieren.
5. Datei laden → `Program → Write To Radio` → „Write Data Completed."

## Verifikation am Gerät

- PTT auf PRS/ZL-Relais/Seefunk → kein „TX Freq Error" mehr.
- `Settings → Device Info → Freq Range` zeigt Mode-Bereich.
- Kalibrierung unverändert (eigener Flash-Bereich).

## Nachtrag 2026-12-11: authoritative Firmware-Tabelle

codeplug-studio (`band-code.md`) hat die Band-Tabelle aus der Stock-
Firmware selbst gelesen — dort liegt der Code in **LocalInfo+0x03**
(`0x04F80003`); das Identify-Byte 8 ist die sanitisierte Kopie. Volle
Tabelle 0–18 mit TX/RX-Grenzen + CPS-Captions: **`docs/versionen.md` §3**.
Wichtig: TX wird an PTT erzwungen (RX immer voll), die CPS kann die Range
nie schreiben (kein Codeplug-Wert — nur LocalInfo-Write), und ein
Range-Change wiped beim nächsten Boot Kanäle/Zonen/Scanlisten/Settings —
exakt unser damaliges Verhalten.
