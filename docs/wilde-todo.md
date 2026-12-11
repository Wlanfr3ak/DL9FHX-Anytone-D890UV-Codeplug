# Wilde ToDo-Liste

Blauer Himmel, halb verrückt, technisch ehrlich bewertet. Nichts hier ist
Teil der Roadmap — alles optional, sortiert nach „je weiter unten, desto
verrückter". Diskutiert am 2026-12-11/12 (RS41-/DMR-Thread).

## In Scope erweiterbar (konfigurationsseitig, machbar)

- [ ] **SONDE-Zone mit vollem RS41-Kanalraster** verfeinern: 400,0x–406 MHz
      in 12,5/25-kHz-Schritten, RX-only, damit das D890UV als
      Monitoring-Empfänger zum Finden/Mithören dient. (In Scope — gehört
      eigentlich in die normale Roadmap.)
- [ ] **APRS-Konfiguration optimieren** (Pfad, Beacon-Rate, SmartBeaconing)
      — Region-Onboarding 1.
- [ ] **QRV-Seite für Sondemissionen**: Frequenzen aktiver deutscher
      RS41-Starts (DWD Patsch etc.) als dedizierte Zone.

## Externe Hardware (die richtige Antwort auf RS41/DMR-Dekodierung)

- [ ] **RTL-SDR (~30 €) + radiosonde_auto_rx** — vollständige RS41-
      Dekodierung (Position, Temp, Humidity, Druck), speist sondehub.org.
      Standardweg, eine Stunde Arbeit.
- [ ] **dsd-fme auf demselben SDR** — DMR/P25/NXDN/dPMR komplett in
      Software dekodieren (inkl. dessen, was der SCT3288 im Funkgerät
      intern tut — nur offen).
- [ ] **RS41HUP**: eine Sonde, die man physisch besitzt, selbst auf APRS
      umflashen → das D890UV dekodiert sie dann nativ. Nur für eigene
      Ballonflüge; fremde DWD-Sonden sind Einweggeräte.

## Grenzpfade (physikalisch knapp, experimentell)

- [ ] **Earphone→Soundkarte-Experiment**: Analog-Audio des D890UV in
      fsk_demod/RS41-Decoder füttern. Erwartung: marginal bis
      unbrauchbar — Voice-Filter ~300 Hz–3 kHz vs. 4800 baud RS41
      (Bitperiode 208 µs vs. Flankenzeit ~110 µs bei 3 kHz). Wert: ein
      einmaliger Empirie-Nachweis der Bandbreitenmauer. Kosten: ein
      Klinkenkabel.
- [ ] **NAND-Recording-RE**: „500 Hour Record" — Aufzeichnungsformat
      reverse-engineeren (AMBE? PCM? Header-Struktur in den FF-Regionen
      des logischen Raums). Voraussetzung: einmal eine Aufzeichnung auf
      dem Gerät erzeugen, dann Forensik-Dump-Diff. Selbst wenn geknackt:
      die Aufzeichnung passierte denselben Voice-Filter — RS41 bleibt
      bandbreitenlimitiert. Wert: Formatverständnis + eigene Sprach-
      aufzeichnungen extrahieren können.

## Verrückt / niemals im Projekt, aber intellektuell ehrlich

- [ ] **Firmware-Binary-Patching**: RS41-Decoder direkt in den STM32U575
      einbauen. Benötigt: vollständiges RE der RF-Chip-Ansteuerung
      (WX4818N), DSP-Kette, uC/OS-II-Integration, UI — Multi-Monats-
      Projekt, Brick-Risiko, verstößt gegen die harte FW-1.04-Vorgabe.
      Steht hier, damit es dokumentiert ist, *warum* wir es nie tun.
- [ ] **Diskriminator-Hardware-Tap**: Diskriminator-Signal vor dem
      Voice-Filter auf der Platine abgreifen und rausführen (klassischer
      9k6-Packet-Trick). Löst die Bandbreitenmauer physisch — aber:
      Garantieverlust, Lötarbeit an einem Gerät, das wir nie bricken
      dürfen. Nein.
- [ ] **SCT3288-Firmware-RE**: den DMR-Baseband-Chip selbst analysieren
      (eigener Update-Pfad existiert!). Reine Wissenschaft — kein
      praktischer Nutzen für den Codeplug.

## Bewertete Sackgassen (dokumentiert, damit nie wieder gefragt)

- ~~RS41 über den Sprach-Audio-Pfad dekodieren~~ — Bandbreite reicht
  nicht (s. oben); APRS funktioniert nur, weil 1200 baud AFSK durch
  3 kHz passt, RS41 ist 4× zu schnell.
- ~~DMR-Pipeline intern umbiegen~~ — Fixed-Function-Silizium (SCT3288QD),
  keine Rohschnittstelle.
