<img src="docs/assets/logo-160.png" alt="" width="160">

# SkyRC MC3000

[![HACS](https://img.shields.io/badge/HACS-Custom-0a6070.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validierung](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/BeGiBue/SkyRC-MC3000-Home-Assistant?color=0a6070)](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/releases)

Steuerung des Akkuladegeräts SkyRC MC3000 für Home Assistant, mit Akkuverwaltung.

<img src="docs/assets/screenshot-card.png" alt="Dashboard-Karte mit vier Schächten" width="420">

Die Integration steuert den Lader per Bluetooth aus Home Assistant. Die Akkus bekommen Nummern, die Integration wählt Strom und Spannung passend zum Akku, verfolgt die Kapazität jeder Zelle und meldet, wenn ein Akku fertig ist.

Unabhängiges Community-Projekt, nicht von SkyRC und ohne Verbindung zu Home Assistant. Lizenz: [AGPL-3.0-only](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/blob/main/LICENSE).

Status: frühe Version. Das Bluetooth-Protokoll ist am echten MC3000 (Firmware 1.25) getestet. Den ersten Ladevorgang bitte beaufsichtigen.

## Was es kann

Die Dashboard-Karte zeigt die vier Schächte und startet Ladevorgänge: Akkunummer eintippen (z. B. EneAA07), Aktion wählen, bestätigen. Vor dem Start prüft sie die Spannung jedes Schachts. Ein 18650 mit 3,7 V wird nie mit einem Eneloop-Profil gestartet.

Karte und Panel übernehmen Farben, Hell/Dunkel und Rahmen aus deinem Home-Assistant-Theme. Im Panel „Ladegerät“ in der Seitenleiste (nur für Admins) bedienst du den Lader wie mit der Karte, legst Akkus an, änderst Ströme pro Akku, siehst Kapazitätsverlauf und Innenwiderstand und stellst Benachrichtigungen ein.

Benachrichtigungen kommen, wenn ein Akku fertig ist oder ein Fehler auftritt. Dazu gibt es Erinnerungen zur Akkupflege, zum Beispiel wenn ein Li-Ion-Akku sechs Monate nicht geladen wurde.

## Voraussetzungen

Home Assistant 2025.6 oder neuer mit Bluetooth. Steht der Lader weit vom HA-Rechner entfernt, reicht ein ESPHome-Bluetooth-Proxy in der Nähe. Der Proxy muss aktive Verbindungen erlauben (`bluetooth_proxy: active: true`, bei ESP32 voreingestellt). Proxys von Shelly-Geräten funktionieren nicht, weil sie nur mithören.

Den Scan-Modus der Proxys kannst du auf „Auto“ lassen. Ab Home Assistant 2026.6 fordert die Integration für den Lader selbst aktives Scannen an, andere Geräte bleiben davon unberührt. Findet die Einrichtung den Lader trotzdem nicht, gibst du seine Bluetooth-Adresse von Hand ein. `tools/mc3000_test.py --scan` zeigt sie an.

Der MC3000 nimmt nur eine Bluetooth-Verbindung gleichzeitig an. Solange Home Assistant verbunden ist, kommt die SkyRC-App nicht auf den Lader.

## Installation

1. In HACS unter „Benutzerdefinierte Repositories“ diese Adresse als Typ „Integration“ eintragen, dann „SkyRC MC3000“ installieren. Ohne HACS `skyrc_mc3000.zip` aus dem neuesten Release nach `config/custom_components/skyrc_mc3000/` entpacken.
2. Home Assistant neu starten.
3. Lader einschalten, SkyRC-App schließen. HA findet den Lader meist selbst. Sonst unter Einstellungen → Geräte & Dienste → Integration hinzufügen → „SkyRC MC3000“.
4. Im Panel „Ladegerät“ unter Einstellungen die iPhones für Benachrichtigungen auswählen.
5. Unter Akkus mit „Serie anlegen“ die Akkus anlegen, z. B. 16 × AA ab AA01.
6. Karte ins Dashboard einfügen: Dashboard bearbeiten, „Karte hinzufügen“, „SkyRC MC3000“ wählen. Im Editor lassen sich Titel, Ladegerät (nur bei mehreren) und „Zurück zur Übersicht nach“ einstellen. Auf einem Wanddisplay wie TouchKio z. B. 15 Sekunden: Dann springt die Karte ohne Berührung in die Übersicht zurück.

In YAML:

```yaml
type: custom:mc3000-card
title: Ladegerät
reset_after: 15   # optional, Sekunden, 0 = aus
```

## Akkunummern

Die Nummer auf dem Aufkleber beginnt mit dem Kürzel eines Akkutyps, zum Beispiel EneAA07 oder LaddaAA2450-07. Endet das Kürzel auf eine Ziffer, steht ein Bindestrich vor der Nummer. Groß- und Kleinschreibung spielt bei der Eingabe keine Rolle.

Die Akkutypen legst du im Panel unter „Akkutypen“ selbst fest: Kürzel, Bezeichnung, Ladertyp und Kapazität als Startwert für neue Akkus. Für Eneloop und IKEA LADDA nimmst du den Ladertyp „NiMH (Eneloop-Typ)“. Mitgeliefert sind nur Beispieltypen (AA, AAP, AAA, AAAP, 18, 21), die du ändern oder löschen kannst, solange noch keine Akkus dazu angelegt sind.

Die Kapazität lässt sich pro Akku ändern. Unbeschriftete Akkus lädst du über „Ohne Nummer laden“. LiFePO4 unterstützt die Integration derzeit nicht, weil sich solche Zellen an der Spannung nicht sicher von Li-Ion unterscheiden lassen.

## Wie die Ströme entstehen

Beim Anlegen rechnet die Integration aus der Kapazität des Akkus:

| | Li-Ion | NiMH (Eneloop, LADDA) |
|---|---|---|
| Schonend laden | 0,3 C bis 4,20 V | 0,5 C bis 1,65 V, Ende bei 0dV (Spannungsspitze) |
| Schnell laden | 0,5 C | 0,75 C |
| Superschnell laden | 1 C | 1 C |
| Lagerspannung | 3,80 V | – |
| Kapazitätstest | Zyklus: laden, mit 0,2 C bis 3,00 V entladen, laden | Refresh: dasselbe bis 1,00 V |

Li-Ion hört bei 10 % des Ladestroms auf, wie das MC3000-Handbuch es als Standard nennt, aber nie unter 100 mA (Datenblatt Samsung 30Q). Der Starttyp „18650 Li-Ion“ ist auf 1,5 A begrenzt, weil verbreitete Zellen wie die Panasonic NCR18650B nicht mehr vertragen. Für Zellen mit höherer Freigabe legst du einen eigenen Typ an. Alle Ladestufen bleiben unter dem maximalen Ladestrom, den du beim Akkutyp aus dem Datenblatt einträgst, und unter 3 A, dem Maximum des MC3000. Das Testende lässt sich pro Akkutyp einstellen, etwa 2,50 V für die 30Q, um Werte wie im Datenblatt zu messen. Zwischen Laden und Entladen pausiert der Test je 60 Minuten, wie in der Voreinstellung des Handbuchs. Für NiMH nutzt die Integration den Modus Refresh, den das Handbuch für die Kapazitätsanalyse empfiehlt. NiMH-Akkus laden nie mit weniger als 0,5 C, weil der Lader sonst das Ende der Ladung schlechter erkennt.

Sicherheitsgrenzen nach dem MC3000-Handbuch (V1.20): Abschaltung bei 45 °C, bei 120 % der Kapazität und nach der 1,5-fachen erwarteten Ladezeit plus 30 Minuten. Würde das Zeitlimit über 24 Stunden liegen, bleibt es aus, weil der Lader höchstens einen Tag erlaubt. Erhaltungsladung ist aus: Panasonic schließt sie für NiMH aus, Li-Ion verträgt sie nicht. Jeden Wert kannst du pro Akku überschreiben. Überschriebene Werte bleiben fest, auch wenn du später die Kapazität änderst. Die Regeln selbst stehen im Panel unter „Profile & Regeln“.

Das MC3000-Handbuch nennt für den Akkutyp Eneloop keine eigenen Voreinstellungen, nur die Standardladung mit 0,5 C. Daher stammt die schonende Stufe.

## Zustand der Akkus

Die Kapazität stammt nur aus Kapazitätstests, weil eine normale Ladung von Ladestand abhängt. Innenwiderstand und Zyklen zählt jede abgeschlossene Ladung. Als schwach gilt ein Li-Ion-Akku unter 80 % und ein NiMH-Akku unter 75 % der Nennkapazität, oder ein Akku, dessen Innenwiderstand mehr als 50 % über den ersten Messungen liegt. Damit auch ein Akku auffällt, der schon schlecht angelegt wird, vergleicht die Integration den Innenwiderstand zusätzlich mit den anderen Akkus desselben Typs: Liegen zwei der letzten drei Messungen mehr als 50 % über deren Median, gilt er als schwach. Eine einzelne Ausreißer-Messung reicht nicht. Der Vergleich braucht mindestens drei andere Akkus des Typs mit Messwerten. Schwache Akkus lassen sich weiter laden, die Karte weist aber darauf hin.

## Automationen

Ereignisse: `skyrc_mc3000_slot_finished`, `skyrc_mc3000_slot_error`, `skyrc_mc3000_reminder`.

Dienste: `skyrc_mc3000.start` (Schächte, Aktion, Akkunummern) und `skyrc_mc3000.stop`.

Entitäten je Schacht: Status, Akkunummer und „fertig um“. Spannung, Strom, Kapazität, Temperatur und Innenwiderstand gibt es auch als Sensoren, sie sind aber standardmäßig deaktiviert, weil Karte und Panel ihre Werte direkt bekommen und die Sensoren die Datenbank sonst alle 5 Sekunden füllen. Bei Bedarf in den Entitätseinstellungen einschalten. Die Endzeit ist bei NiMH eine Obergrenze, weil der Ladestand vor dem Start unbekannt ist. Bei Li-Ion schätzt die Integration den Ladestand aus der Spannung und lernt je Akku, wie lange das Ende der Ladung dauert. Dazu „Verbunden“ und der Schalter „Signaltöne“, z. B. um nachts stumm zu schalten.

## Erster Test am Laptop

`tools/mc3000_test.py` findet den Lader ohne Home Assistant, liest alle Schächte und kann einen Schacht mit 0,5 A NiMH-Laden starten. Anleitung steht oben im Skript.

## Release erstellen

Neue Version in `custom_components/skyrc_mc3000/manifest.json` eintragen, in `CHANGELOG.md` einen Abschnitt `## <Version>` ergänzen und auf `main` pushen. Der Release-Workflow merkt, dass es zu dieser Version noch kein Release gibt. Er testet, prüft mit hassfest und der HACS-Prüfung, legt den Tag `v<Version>` an und veröffentlicht das Release mit `skyrc_mc3000.zip` und den Notizen aus dem Changelog. Pushes ohne neue Version lösen kein Release aus.

Von Hand geht es auch: Actions → Release → „Run workflow“.

## Protokoll

Das Bluetooth-Protokoll stammt aus dem Projekt [mc3000-mcp](https://github.com/nietonchique/mc3000-mcp) (Apache-2.0), das es aus der offiziellen Android-App rekonstruiert hat. Siehe `NOTICE`. SkyRC hat das Protokoll nie veröffentlicht. Nach jedem Profil liest die Integration den Schacht zurück und startet nur, wenn Akkutyp und Modus stimmen.

## Lizenz

[AGPL-3.0-only](LICENSE). Das Bluetooth-Protokoll folgt einem Apache-2.0-Projekt, siehe [NOTICE](NOTICE).
