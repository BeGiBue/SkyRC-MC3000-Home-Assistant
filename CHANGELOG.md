# Changelog

## 1.6.0b3

- Programmbereich im Akkutyp nennt den Grund, wenn Break-in fehlt
- Bluetooth-Erkennung nur noch für Geräte mit dem Dienst des MC3000 und seiner Artikelnummer oder seinem Namen
- Fehlermeldungen auch unter Benachrichtigungen in Home Assistant, Bestätigen gleicht Karte, Home Assistant und Handy ab
- Ladersteuerung auf schmalen Anzeigen (TouchKio, Handy) kompakter: flache Kacheln für Schächte ohne Vorgang, Schachtleiste während der Eingabe, Kopfzeile mit Ausschalten rechts

## 1.6.0b2

- Eigene Programme: Ladeschluss-Strom wird genau wie eingetragen gesendet
- Programmwahl: direkt nur die drei Ladeprogramme und der Kapazitätstest, Lagerspannung hinter „•••“
- Break-in erst ab 500 mAh und wenn der max. Ladestrom 0,1 C erlaubt
- Hinweis „Lagerzustand prüfen“ bleibt nach dem Entladen bestehen
- Rückfragen im Panel ohne Browserfenster

## 1.6.0b1

- Vor dem Update ein Home-Assistant-Backup erstellen: Feste Werte je Akku werden umgestellt, eine Rückkehr auf 1.5 verwirft eigene Programme und die Liste der früheren Werte
- Neue Programme: Entladen, Zyklus (1–99 Zyklen, Ablauf wählbar) und Break-in nach IEC 61951 für NiMH und NiCd
- Eigene Programme je Akkutyp, Standardprogramme gezielt übernehmen, kopieren
- Programmwahl je Akkuchemie sortierbar, selten genutzte Programme hinter „•••“
- Tab „Profile & Regeln“ heißt „Programme & Regeln“
- Feste Werte je Akku entfallen, die bisherigen Werte bleiben als Liste unter „Akkutypen“, einmalige Meldung nach dem Update
- Testende des Akkutyps ist feste Untergrenze für alle Programme
- Ohne Kapazitätstest im Akkutyp entfallen Testvorschlag und Test-Erinnerung
- Ladezyklen zählen ab 20 % der Nennkapazität
- Start-Aktion in Home Assistant kennt die neuen Programme
- Akkudetails: Verlauf vor Gesundheitsbewertung und Einstellwerten
- Karte, Bestätigungen und Anleitung auf Englisch

## 1.5.0

- Vor dem Update ein Home-Assistant-Backup erstellen: Akkudaten werden einmalig umgestellt und vorher gesichert
- Stopp einzelner oder aller Schächte mit Bestätigung in Karte und Lader-Tab
- Notabschaltung der Steckdose mit getrennter Bestätigung und Einschaltsperre
- Akkugesundheit in fünf Stufen mit Empfehlung zur weiteren Verwendung
- Kapazität und Innenwiderstand im Verlauf, Kurven je Akku
- Akkuübersicht nach Akkutyp gruppiert, acht Sortierungen, Ansicht pro Benutzer gespeichert
- Offene Kapazitätsvorschläge in der Übersicht markiert, „Nein“ wird gespeichert
- Pflegeerinnerungen gebündelt, mit Uhrzeit, Verschieben und gemeinsamer Pause
- Ladeende-Schätzung für nummerierte NiMH-Akkus (experimentell)
- Geräteeinstellungen im Panel, Werkseinstellungen und Kalibrierung mit zweifacher Bestätigung
- Push-Nachrichten in den Einstellungen testen
- Gerätetausch über „Neu konfigurieren“, nur ein aktiver Lader
- Diagnose-Download über Home Assistant
- Warnung vor dem Löschen ausgeblendeter Akkus
- Karte für TouchKio im Hochformat, stabilere Bedienung auf kleinen Bildschirmen
- Anleitung im Panel und auf GitHub aus einer Quelle

## 1.5.0b5

**Erstelle vor dem Update ein vollständiges Home-Assistant-Backup.** Installiere die Beta zwischen zwei Ladevorgängen. Ein Home-Assistant-Backup stellt keine Einstellungen oder Kalibrierungsdaten am Ladegerät wieder her.

### Akkus bearbeiten

Die Details öffnen oben bei der Akkunummer, auch wenn du auf einen Kapazitätsvorschlag tippst. Beim Speichern bleibt das Formular an seiner Position. „Zurück“ führt zur bisherigen Stelle in der Übersicht.

### Push-Nachrichten testen

Unter „Einstellungen“ kannst du die ausgewählten Empfänger für Sofortmeldungen und Akkupflege getrennt testen, auch vor dem Speichern. Prüfe den Empfang am Handy. Der Test ändert keine Pflegefristen oder Pausen.

### Ladeende bei NiMH

Bei nummerierten Akkus zeigt die Karte nach einigen Minuten eine zusätzliche Schätzung, wenn mindestens drei vergleichbare Kurven zum aktuellen Spannungsverlauf passen. Eigene Messungen erhalten mit der Zeit mehr Gewicht. Bei unsicherer Datenlage bleibt die bisherige Zeitangabe. Die Prognose ist experimentell und steuert den Lader nicht.

### Geräteeinstellungen und Resets

Temperaturanzeige, Signaltöne, Displaymodus, Bildschirmschoner, Lüfter und Eingangsspannung lassen sich gemeinsam speichern. Die Integration liest die Werte zur Kontrolle erneut. **Auch der separate Tonschalter setzt jetzt vier inaktive Schächte voraus.** Display und Lüfter zeigen numerische Gerätewerte. Prüfe deren Bedeutung am Lader vor einer Änderung.

Werkseinstellungen und Kalibrierung haben getrennte Dialoge mit zwei Bestätigungen und einem Eingabewort auf Deutsch oder Englisch. **Ein Reset kann Programme löschen oder die Messgenauigkeit verändern.** Für die Installation ist kein Reset erforderlich. Die Gerätefunktionen wurden simuliert. Prüfe bei unklarer Rückmeldung den Zustand am Lader und wiederhole den Befehl nicht auf Verdacht.

### Beim Wechsel von einer Version vor 1.5.0b2

Die Integration sichert die bisherigen Akkudaten und Kurven vor der Umstellung. Pro Akku zeigt sie nur den letzten beendeten Vorgang. Auch ein Stopp, Fehler oder Abbruch ersetzt diesen Eintrag. Kapazitätstests, Innenwiderstände und Zähler bleiben erhalten. Die Sicherung bleibt auch nach dem Löschen von Akkus bestehen. Für eine Rückkehr stelle das vollständige Backup von vor dem Update wieder her. Spätere Messungen fehlen in diesem Stand.

## 1.5.0b4

**Vor dem Update ein vollständiges Home-Assistant-Backup erstellen.** Die Beta zwischen zwei Ladevorgängen installieren.

### Akkus beurteilen und vergleichen

Die Akkudetails erklären die fünf Stufen der Gesundheitsbewertung und geben Hinweise zur weiteren Verwendung. Maßstab bleibt die Nennkapazität des Herstellers. Die Übersicht gruppiert Akkus nach Typ. Du kannst Gruppen zuklappen, die Gesamtliste einschalten und nach acht Kriterien sortieren. Beim Löschen zählen auch zuvor markierte, inzwischen ausgeblendete Akkus mit.
Unter der Akkunummer siehst du offene Kapazitätsvorschläge mit dem neuen Wert für die Stromberechnung.

### Pflege gemeinsam pausieren

Home Assistant bündelt fällige Pflegehinweise täglich zur eingestellten Ortszeit. Die Vorgabe ist 19 Uhr. „Morgen erinnern“ und „7 Tage pausieren“ gelten für alle Empfänger und auch für neu fällige Hinweise. Im Panel kannst du einzelne Hinweise verschieben. Sofortmeldungen bleiben aktiv.

Prüfe nach dem Update die Pflegefristen je Chemie. Für Eneloop gelten 20 Ladungen oder 365 Tage, je nachdem, was zuerst eintritt. Früher ausdrücklich gewählte Standardwerte lassen sich bei der Übernahme nicht von unveränderten Vorgaben unterscheiden.

### Bedienung

Bei eingerichteter Steckdose sitzt der rote NOT-AUS mittig unter der Bedienung. Die Bestätigung bleibt räumlich getrennt. Die Funktion ist kein zertifizierter Not-Aus. Prüfe den tatsächlichen Schaltzustand vor Ort.

### Beim Wechsel von einer Version vor 1.5.0b2

Die Integration sichert die bisherigen Akkudaten und Kurven vor der Umstellung. Pro Akku zeigt sie nur den letzten beendeten Vorgang. Auch ein Stopp, Fehler oder Abbruch ersetzt diesen Eintrag. Kapazitätstests, Innenwiderstände und Zähler bleiben erhalten. Die Sicherung bleibt auch nach dem Löschen von Akkus bestehen. Für eine Rückkehr stelle das vollständige Backup von vor dem Update wieder her. Spätere Messungen fehlen in diesem Stand.

## 1.5.0b3

**Erstelle vor dem Update ein vollständiges Home-Assistant-Backup.** Installiere die Beta zwischen zwei Ladevorgängen.

### Notabschaltung in Karte und Lader

Bei eingerichteter Steckdose öffnet der rote Pilztaster eine Rückfrage. Erst „Sofort ausschalten“ am anderen Bildschirmrand sendet den Ausschaltbefehl an Home Assistant. Die Integration wartet weder auf Bluetooth noch auf das Speichern von Ergebnissen. Die Abschaltung betrifft alle vier Schächte. Für einzelne Schächte verwende „Stopp“.

Meldet die Steckdose „aus“, erfasst die Integration laufende Vorgänge als abgebrochen. „NOT-AUS AKTIV“ sperrt das Einschalten in der Integration auch nach einem Neustart. Bestätige das Entriegeln separat. Die Steckdose bleibt dabei aus.

**Kein zertifizierter Not-Aus.** Home Assistant meldet den Schaltzustand, die Anzeige beweist keine Spannungsfreiheit. Bei fehlender Bestätigung kann der Lader weiterlaufen. Prüfe die Stromversorgung vor Ort. Ein früherer Einschaltbefehl kann verspätet eintreffen. Die Integration versucht dann erneut abzuschalten, solange sie den Befehl noch verfolgt. Nach Abschluss des Einschaltbefehls wartet sie bis zu acht Sekunden auf die Rückmeldung. Bei einem später gemeldeten Wiederanlauf warnt die Karte, ohne erneut abzuschalten. Externe Schalter und Automationen können die Sperre umgehen. Bei Ausfall von Home Assistant oder Netzwerk kann die Abschaltung scheitern.

### Beim Wechsel von einer Version vor 1.5.0b2

Die Integration sichert die bisherigen Akkudaten und Kurven vor der Umstellung. Pro Akku zeigt sie nur den letzten beendeten Vorgang. Auch ein Stopp, Fehler oder Abbruch ersetzt diesen Eintrag. Kapazitätstests, Innenwiderstände und Zähler bleiben erhalten. Die Sicherung bleibt auch nach dem Löschen von Akkus bestehen. Für eine Rückkehr stelle das vollständige Backup von vor dem Update wieder her. Spätere Messungen fehlen in diesem Stand.

## 1.5.0b2

**Bitte erstelle vor dem Update ein vollständiges Home-Assistant-Backup.** Installiere die Beta am besten zwischen zwei Ladevorgängen. Die stabile Version bleibt 1.4.0.

### Was sich beim ersten Start ändert

Die Integration sichert die bisherigen Akkudaten und Kurven vor der Umstellung. Pro Akku zeigt sie anschließend nur noch den letzten beendeten Vorgang. Auch ein Stopp, Fehler oder Abbruch ersetzt diesen Eintrag. Kapazitätstests, Innenwiderstände und Zähler bleiben erhalten.

Die automatische Sicherung bleibt auf der SSD, auch wenn du später Akkus löschst. Für eine Rückkehr zur vorherigen Version stelle das vollständige Backup von vor dem Update wieder her. Später erfasste Messwerte fehlen in diesem Stand.

### Neu in Beta 2

- In den Akkudetails siehst du Kapazität und Innenwiderstand auf zwei Skalen. Nach drei gültigen Widerstandsmessungen erscheint der erste Median. Ältere Werte ohne eindeutiges Datum zählen weiterhin für die Bewertung.
- Pro Akku bleiben bis zu zehn Lade- und fünf Testkurven gespeichert. Die Integration liest abgeschlossene Kurven bei Bedarf. Der vollständige Export kann kurzzeitig mehr Arbeitsspeicher benötigen.
- Die Gesundheitsbewertung nutzt dieselben Grenzwerte wie bisher. Ergebnisse werden je Akkutyp wiederverwendet.
- Karte und Panel laden weniger Daten. Bei einer Wiederverbindung gleicht das Panel die Akkudetails neu ab und warnt bei widersprüchlichen Änderungen desselben Felds.
- Auf kleinen Bildschirmen bleiben Tasten bei Messwertänderungen stabil. Die Karte verwirft offene Startbestätigungen bei Verbindungsverlust oder beim Entfernen aus der Ansicht. Wähle die Schächte anschließend neu aus.

Die Tests verwenden simulierte Akkus und Ladegeräte. Der Praxistest an echter Hardware und mit vorhandenen Akkubeständen steht noch aus. Ladeprofile und Programmregeln bleiben unverändert.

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
