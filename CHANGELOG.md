# Changelog

## 1.5.0b1

**1.5.0b1 ist eine Testversion.** Die stabile Version bleibt 1.4.0. Erstelle vor der Installation ein Home-Assistant-Backup.

- Neu in Karte und Lader-Tab. Wähle laufende oder pausierte Schächte aus, tippe unten auf „Stopp“ und bestätige die angezeigten Nummern. Bei gemischter Belegung wähle zuerst einen laufenden Schacht, dann bei Bedarf „Alle“.
- Beim Anlegen von Akkus bleibt die Eingabe erhalten. Schon der erste Klick speichert die Serie.
- Vor dem Löschen zeigt das Panel alle markierten Akkus an und warnt ausdrücklich vor ausgeblendeten Einträgen.
- „Nein“ beim Vorschlag zur Kapazitätsanpassung gilt dauerhaft für das jeweilige Testergebnis.
- Beim Gerätetausch kannst du die Bluetooth-Adresse über „Neu konfigurieren“ ändern. Akkus und Verlauf bleiben erhalten.
- Der Diagnose-Download von Home Assistant enthält Angaben zur Verbindung und zu den letzten Fehlern.
- Die Anleitung im Panel und auf GitHub stammt aus einer gemeinsamen Quelle. Der separate HTML-Download entfällt.

**Bei mehreren aktivierten MC3000-Einträgen** pausiert die Integration beim Start. Deaktiviere unter „Einstellungen → Geräte & Dienste“ alle bis auf den gewünschten Eintrag und starte Home Assistant neu. Lösche keine Einträge.

Die Tests verwenden simulierte Ladegeräte. Der Betrieb an echter Hardware und die Bedienung auf physischen Mobilgeräten stehen noch zur Prüfung aus. Ladeprofile und Programmregeln bleiben unverändert.

## 1.4.0

- Neuer Tab „Anleitung“ mit neun Kapiteln, Volltextsuche und vergrößerbaren Illustrationen
- Die Anleitung lädt erst beim Öffnen und ist auch bei Verbindungsproblemen mit dem Lader erreichbar.

## 1.3.0

- Neue Akkuchemien: NiCd, NiZn, RAM, Li-Ion 4,35 V, LiFePO4, LTO, Na-Ion (#2)
- Ladewerte und Spannungsbereiche nach Handbuch V1.30
- Warnhinweis vor dem Start, wenn die Spannung zu mehreren Chemien passt
- Einstellungen: Bereiche einklappbar

## 1.2.0

- Regeln je Akkuchemie
- Akkuchemien in den Einstellungen ein- und ausschaltbar
- Profile & Regeln: einklappbares Feld je Chemie mit Kurzübersicht

## 1.1.0

- Programmwahl mit Vorschlag: Kapazitätstest bei ungetesteten oder fälligen Akkus, sonst schonend laden

## 1.0.2

- Tiefentladene Li-Ion-Akkus: Sanftladung des Laders wird unterstützt
- Hinweis bei Li-Ion unter 2,5 V

## 1.0.1

- Steckdose: Suchfelder für Schalter, Leistung und Energie, Sensoren werden erkannt

## 1.0.0

- Kurze Fehlernachrichten, auf dem iPhone zeitkritisch
- „Akku fertig“ ohne Zahlen, Details im Verlauf

## 0.5.1

- Ladeprofile: Schonend, Normal, Schnell

## 0.5.0

- Akkuliste: Filter schwach, getestet, ungetestet, Test fällig
- Smarte Steckdose: Ein/Aus, Leistung, Energie, Verbrauch je Ladung
- Automatisches Abschalten nach dem Laden
- Ausschalten direkt aus der Fehlernachricht
- Fehler bleiben bis zur Bestätigung stehen
- Meldung bei Verbindungsabbruch
- Einstellbar, was eine Nachricht beim Antippen öffnet

## 0.4.9

- Panel: Tab-Leiste bleibt oben, Hintergrund bis unter die Statusleiste

## 0.4.8

- Panel heißt „SkyRC Ladegerät“, ohne Kopfzeile
- Stoppen wird bestätigt

## 0.4.7

- Installation über den Marketplace

## 0.4.6

- Karte frei vergrößerbar, breite Ansicht mit Diagrammen je Schacht

## 0.4.5

- Panel für das Handy
- Karteneditor

## 0.4.4

- Volle Theme-Unterstützung inklusive card-mod und Glas-Effekten

## 0.4.3

- Breite Ansicht im Verhältnis 40 zu 60

## 0.4.2

- Nur noch Farben aus dem Theme

## 0.4.1

- Hell/Dunkel aus dem Theme
- Diagramme im Stil von Home Assistant
- Breite Ansicht mit einem Diagramm je Schacht

## 0.4.0

- Prognose „fertig um“ und Sensor dazu (#1)
- Messkurven je Akku, Download im Panel
- Messwert-Sensoren standardmäßig aus

## 0.3.3

- LiFePO4 vorerst entfernt

## 0.3.2

- Breite Laderansicht im Panel
- Akku einzeln anlegen

## 0.3.1

- 18650-Typ mit 1,5 A

## 0.3.0

- Zeitlimit für jedes Profil
- NiMH: 0dV, keine Erhaltungsladung
- Kapazitätstest nach Handbuch
- Schwache Akkus auch am Innenwiderstand erkannt
- Verlaufsdiagramm je Schacht
- Spalte „Fällig“ in der Akkuliste
- Lizenz AGPL-3.0-only

## 0.2.3

- Startprüfung vergleicht auch den Strom

## 0.2.2

- Ladersteuerung als erster Tab im Panel

## 0.2.1

- Mehrfachauswahl in der Akkuliste

## 0.2.0

- Erste Version: Steuerung per Bluetooth, Akkuverwaltung, Karte, Panel, Benachrichtigungen
