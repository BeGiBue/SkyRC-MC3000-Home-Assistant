<img src="docs/assets/logo-160.png" alt="" width="160">

# SkyRC MC3000

[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-0a6070.svg)](https://www.home-assistant.io/integrations/marketplace)
[![Validierung](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/BeGiBue/SkyRC-MC3000-Home-Assistant?color=0a6070)](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/releases)

Inoffizielle Steuerung des Akkuladegeräts SkyRC MC3000 für Home Assistant, mit Akkuverwaltung.

> [!IMPORTANT]
> Privates Community-Projekt ohne Verbindung zu SkyRC. Es nutzt ein Bluetooth-Protokoll, das SkyRC nicht dokumentiert. „SkyRC“ und „MC3000“ sind Marken ihrer Inhaber. Nutzung auf eigene Gefahr, Akkus nie unbeaufsichtigt laden.

<img src="docs/assets/screenshot-card.png" alt="Dashboard-Karte mit vier Schächten" width="420">

**[Bedienungsanleitung öffnen](docs/Anleitung.md)** · **[English user guide](docs/Anleitung.en.md)** · Neun Kapitel mit Illustrationen. Im Panel kannst du die Anleitung auch ohne Internet durchsuchen.

## Was es kann

- Laden, Kapazitätstest und Lagerspannung per Bluetooth starten, mit einer Karte fürs Dashboard und einem Panel in der Seitenleiste
- Akkus mit Nummer verwalten: Strom und Spannung passen zum Akkutyp, Kapazität und Innenwiderstand werden verfolgt, schwache Akkus markiert
- Spannung vor dem Start prüfen, damit kein Akku mit dem falschen Profil lädt
- Acht Programme: drei Ladestufen, Kapazitätstest, Lagerspannung, Entladen, Zyklus und Break-in, dazu eigene Programme je Akkutyp
- Akkus nach Typ gruppieren und sortieren, mit Bewertung von „unauffällig“ bis „ausmustern“
- Nachrichten in der HA-App, wenn ein Akku fertig ist, bei Fehlern und zur Akkupflege
- Optional eine smarte Steckdose, die das Ladegerät nach dem Laden abschaltet; bei Fehlern geht das auch direkt aus der Nachricht. Dazu ein Not-Aus-Knopf, der sich ausblenden lässt
- Oberfläche und Nachrichten auf Deutsch, Englisch, Spanisch, Französisch, Italienisch und Ukrainisch, Anleitung auf Deutsch und Englisch

<img src="docs/assets/screenshot-wide.png" alt="Breite Laderansicht: Schächte und Infotafel links, je Schacht ein Verlaufsdiagramm rechts">

<img src="docs/assets/screenshot-cells.png" alt="Akkuverwaltung: Liste der Akkus mit Gesundheit, Innenwiderstand, Zyklen und Fälligkeit">

## Voraussetzungen

- Home Assistant 2025.6 oder neuer mit Bluetooth, bei Bedarf ein ESPHome-Bluetooth-Proxy mit aktiven Verbindungen (bei ESP32 voreingestellt). Shelly-Proxys reichen nicht.
- Der MC3000 nimmt nur eine Bluetooth-Verbindung an. Solange Home Assistant verbunden ist, kommt die SkyRC-App nicht auf den Lader.
- Getestet mit Firmware 1.25.

## Installation

1. Im Marketplace installieren:

   [![Repository im Marketplace öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=BeGiBue&repository=SkyRC-MC3000-Home-Assistant&category=integration)
2. Lader einschalten, SkyRC-App schließen. Home Assistant findet den Lader meist selbst, sonst:

   [![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=skyrc_mc3000)
3. Im Panel „SkyRC Ladegerät“ die Handys für Nachrichten wählen, Akkutypen anlegen und Akkus nummerieren, z. B. 16 × AA ab AA01.
4. Karte „SkyRC MC3000“ ins Dashboard einfügen.

### Mehrere Ladegeräte oder ein neues Gerät

Mehrere Ladegeräte sind eine **Betafunktion**, bitte [meldet uns](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft. Alle teilen sich Akkus, Programme und Regeln. Im Panel wechselst du oben zwischen den Geräten, jede Dashboard-Karte zeigt eines davon. Für einen Gerätetausch beende alle Vorgänge und gib beim Eintrag unter „Neu konfigurieren“ die Bluetooth-Adresse des neuen MC3000 ein. Akkus und Verlauf bleiben erhalten.

## Akkunummern

Die Nummer auf dem Aufkleber beginnt mit dem Kürzel des Akkutyps, z. B. EneAA07. Endet das Kürzel auf eine Ziffer, kommt ein Bindestrich dazu: LaddaAA2450-07. Unbeschriftete Akkus lädst du über „Ohne Nummer laden“. Welche Akkuchemien verfügbar sind, siehst du unter „Einstellungen → Akkuchemien“.

## Ladeprofile

| | Li-Ion | NiMH (Eneloop, LADDA) |
|---|---|---|
| Schonend laden | 0,3 C | 0,5 C |
| Normal laden | 0,5 C | 0,75 C |
| Schnell laden | 1 C | 1 C |
| Lagerspannung | 3,80 V | – |
| Kapazitätstest | laden, mit 0,2 C bis 3,00 V entladen, laden | dasselbe bis 1,00 V |

Kein Strom liegt über dem Maximum des Akkutyps oder den 3 A des MC3000. Die Standardwerte lassen sich im Panel unter „Programme & Regeln“ ändern, eigene Programme je Akkutyp unter „Akkutypen“.

## Automationen

- Ereignisse: `skyrc_mc3000_slot_finished`, `skyrc_mc3000_slot_error`, `skyrc_mc3000_reminder`
- Dienste: `skyrc_mc3000.start`, `skyrc_mc3000.stop`
- Entitäten je Schacht: Status, Akkunummer, „fertig um“; dazu „Verbunden“ und „Signaltöne“. Messwerte als Sensoren sind abgeschaltet und lassen sich einschalten.

## Quellen

- Bluetooth-Protokoll: [nietonchique/mc3000-mcp](https://github.com/nietonchique/mc3000-mcp) (Apache-2.0), dort aus der offiziellen SkyRC-App ermittelt. Kein Code der SkyRC-App ist enthalten.
- Ladeparameter: Panasonic [eneloop](https://www.panasonic.com/global/consumer/battery/eneloop/en/technologies.html), [Datenblatt NiMH AAA 800 mAh](https://www.farnell.com/datasheets/2875373.pdf), Samsung SDI [INR18650-30Q](https://old.nkon.nl/sk/k/30q-specs.pdf). Die Li-Ion-Kennlinie der Prognose ist eine eigene Näherung.
- Home Assistant: [Developer-Dokumentation](https://developers.home-assistant.io/), [Companion-App-Benachrichtigungen](https://companion.home-assistant.io/docs/notifications/notifications-basic/), [HACS](https://www.hacs.xyz/docs/publish/include/)

## Lizenz

[AGPL-3.0-only](LICENSE). Die Protokollangaben aus mc3000-mcp stehen unter Apache-2.0, siehe [NOTICE](NOTICE).

## Diagnose herunterladen

Unter **Einstellungen → Geräte & Dienste → SkyRC MC3000** im Menü des Eintrags „Diagnose herunterladen“ wählen. Der Verbindungssensor zeigt weiterhin den aktuellen Zustand.
