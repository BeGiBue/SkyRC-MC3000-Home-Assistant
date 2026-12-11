<img src="docs/assets/logo-160.png" alt="" width="160">

# SkyRC MC3000

[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-0a6070.svg)](https://www.home-assistant.io/integrations/marketplace)
[![Validierung](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/BeGiBue/SkyRC-MC3000-Home-Assistant?color=0a6070)](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/releases)

Steuerung des Akkuladegeräts SkyRC MC3000 für Home Assistant, mit Akkuverwaltung.

<img src="docs/assets/screenshot-card.png" alt="Dashboard-Karte mit vier Schächten" width="420">

Die Integration steuert den Lader per Bluetooth. Jeder Akku bekommt eine Nummer, die Integration wählt Strom und Spannung passend zum Akku, verfolgt seine Kapazität und meldet, wenn er fertig ist.

Frühe Version, getestet am MC3000 mit Firmware 1.25. Den ersten Ladevorgang bitte beaufsichtigen.

## Was es kann

Auf der Dashboard-Karte tippst du die Akkunummer ein (z. B. EneAA07), wählst die Aktion und bestätigst. Vor dem Start prüft die Karte die Spannung jedes Schachts, ein 18650 mit 3,7 V wird also nie mit einem Eneloop-Profil gestartet. Nach dem Start vergleicht die Integration Akkutyp, Modus und Strom mit dem Profil und stoppt den Schacht, wenn etwas nicht passt.

Im Panel „SkyRC Ladegerät“ in der Seitenleiste (nur für Admins) bedienst du den Lader wie mit der Karte, legst Akkus an, änderst Ströme pro Akku und siehst Kapazitätsverlauf, Innenwiderstand und wann der nächste Test fällig ist. Karte und Panel übernehmen Farben und Hell/Dunkel aus deinem Theme.

<img src="docs/assets/screenshot-wide.png" alt="Breite Laderansicht: Schächte und Infotafel links, je Schacht ein Verlaufsdiagramm rechts">

<img src="docs/assets/screenshot-cells.png" alt="Akkuverwaltung: Liste der Akkus mit Gesundheit, Innenwiderstand, Zyklen und Fälligkeit">

Benachrichtigungen kommen, wenn ein Akku fertig ist oder ein Fehler auftritt, dazu Erinnerungen zur Akkupflege, etwa wenn ein Li-Ion-Akku sechs Monate nicht geladen wurde.

Hängt das Ladegerät an einer smarten Steckdose, schaltest du es in der Karte ein und aus und siehst Leistung und Verbrauch. Auf Wunsch schaltet die Steckdose ab, sobald alle Schächte fertig und die Daten gespeichert sind. Bei einem Fehler oder Verbindungsabbruch bietet die Nachricht in der HA-App das Ausschalten an.

## Voraussetzungen

Home Assistant 2025.6 oder neuer mit Bluetooth. Steht der Lader weit vom Home-Assistant-Rechner entfernt, reicht ein ESPHome-Bluetooth-Proxy in der Nähe, der aktive Verbindungen erlaubt (`bluetooth_proxy: active: true`, bei ESP32 voreingestellt). Proxys von Shelly-Geräten funktionieren nicht, weil sie nur mithören. Den Scan-Modus der Proxys kannst du auf „Auto“ lassen.

Der MC3000 nimmt nur eine Bluetooth-Verbindung an. Solange Home Assistant verbunden ist, kommt die SkyRC-App nicht auf den Lader.

## Installation

1. Repository im Marketplace öffnen und „SkyRC MC3000“ installieren:

   [![Repository im Marketplace öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=BeGiBue&repository=SkyRC-MC3000-Home-Assistant&category=integration)

   Ohne Button: Einstellungen → Marketplace, oben rechts „Add from link“ und `BeGiBue/SkyRC-MC3000-Home-Assistant` eintragen. Der Marketplace braucht dafür eine Verbindung zu GitHub. Vor Home Assistant 2026.11 führt derselbe Button zu HACS.
2. Home Assistant neu starten, wenn der Marketplace unter Reparaturen dazu auffordert.
3. Lader einschalten, SkyRC-App schließen. Home Assistant findet den Lader meist selbst. Sonst die Integration hinzufügen, notfalls mit der Bluetooth-Adresse von Hand:

   [![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=skyrc_mc3000)
4. Im Panel „SkyRC Ladegerät“ unter Einstellungen die Handys für Benachrichtigungen auswählen.
5. Unter Akkutypen die Kürzel festlegen, dann unter Akkus mit „Serie anlegen“ die Akkus anlegen, z. B. 16 × AA ab AA01.
6. Karte ins Dashboard einfügen: Dashboard bearbeiten, „Karte hinzufügen“, „SkyRC MC3000“. Im Editor stellst du Titel und „Zurück zur Übersicht nach“ ein. Auf einem Wanddisplay springt die Karte mit z. B. 15 Sekunden ohne Berührung in die Übersicht zurück.

In YAML:

```yaml
type: custom:mc3000-card
title: Ladegerät
reset_after: 15   # optional, Sekunden, 0 = aus
```

Ist die Karte breiter als etwa 760 px, etwa in einer Panel-Ansicht, zeigt sie wie der Tab „Lader“ ein Diagramm je Schacht.

## Akkunummern

Die Nummer auf dem Aufkleber beginnt mit dem Kürzel eines Akkutyps, zum Beispiel EneAA07. Endet das Kürzel auf eine Ziffer, steht ein Bindestrich davor: LaddaAA2450-07. Groß- und Kleinschreibung spielt keine Rolle.

Akkutypen legst du im Panel unter „Akkutypen“ fest: Kürzel, Bezeichnung, Ladertyp, Kapazität als Startwert, maximaler Ladestrom aus dem Datenblatt und auf Wunsch das Testende. Für Eneloop und IKEA LADDA nimmst du „NiMH (Eneloop-Typ)“. Unbeschriftete Akkus lädst du über „Ohne Nummer laden“. LiFePO4 wird derzeit nicht unterstützt.

## Ladeprofile

Aus der Kapazität des Akkus ergeben sich:

| | Li-Ion | NiMH (Eneloop, LADDA) |
|---|---|---|
| Schonend laden | 0,3 C bis 4,20 V | 0,5 C bis 1,65 V |
| Schnell laden | 0,5 C | 0,75 C |
| Superschnell laden | 1 C | 1 C |
| Lagerspannung | 3,80 V | – |
| Kapazitätstest | laden, mit 0,2 C bis 3,00 V entladen, laden | dasselbe bis 1,00 V |

Kein Ladestrom liegt über dem Maximum des Akkutyps und über 3 A, dem Maximum des MC3000. Der mitgelieferte Typ „18650 Li-Ion“ lädt mit höchstens 1,5 A. Der Lader schaltet bei 45 °C ab, bei 120 % der Kapazität und nach einem Zeitlimit. Erhaltungsladung ist aus. Jeden Wert kannst du pro Akku überschreiben, die Regeln selbst stehen im Panel unter „Profile & Regeln“.

## Zustand der Akkus

Die Kapazität stammt nur aus Kapazitätstests. Als schwach gilt ein Li-Ion-Akku unter 80 % und ein NiMH-Akku unter 75 % der Nennkapazität. Ein Akku gilt auch als schwach, wenn sein Innenwiderstand um mehr als 50 % gestiegen ist oder deutlich über dem der anderen Akkus desselben Typs liegt. Schwache Akkus lassen sich weiter laden, die Karte weist darauf hin.

## Automationen

Ereignisse: `skyrc_mc3000_slot_finished`, `skyrc_mc3000_slot_error`, `skyrc_mc3000_reminder`.

Dienste: `skyrc_mc3000.start` (Schächte, Aktion, Akkunummern) und `skyrc_mc3000.stop`.

Entitäten je Schacht: Status, Akkunummer und „fertig um“. Bei NiMH ist „fertig um“ die späteste Zeit, weil der Ladestand vor dem Start unbekannt ist. Dazu „Verbunden“ und der Schalter „Signaltöne“, etwa um nachts stumm zu schalten. Spannung, Strom, Kapazität, Temperatur und Innenwiderstand gibt es auch als Sensoren. Sie sind deaktiviert, damit die Datenbank nicht alle 5 Sekunden neue Werte bekommt, und lassen sich in den Entitätseinstellungen einschalten.

## Lizenz

Unabhängiges Community-Projekt, nicht von SkyRC. [AGPL-3.0-only](LICENSE). Das Bluetooth-Protokoll stammt aus [mc3000-mcp](https://github.com/nietonchique/mc3000-mcp) (Apache-2.0), siehe [NOTICE](NOTICE).
