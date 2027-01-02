# Changelog

## 2.0.0b7

- Vor dem Update ein Backup anlegen, falls noch 1.9 oder älter läuft (Einstellungen → System → Backups)
- Eigene Meldung, wenn ein Akku zum Entladen schon leer ist
- Fertiger Schacht zeigt Akkunummer und Programm, bis der Akku entnommen wird
- Endzeit mit Wochentag wird im Schacht nicht mehr abgeschnitten
- Akkudetails: Innenwiderstand im Diagramm mit Komma statt Punkt
- **Mehrere Ladegeräte sind eine Betafunktion.** Bitte [meldet uns](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft

## 2.0.0b6

- Vor dem Update ein Backup anlegen, falls noch 1.9 oder älter läuft (Einstellungen → System → Backups)
- Entladen, „Lagerspannung“, Break-in und Zyklen mit Entladung am Anfang werden bei höherem Entladestrom nicht mehr kurz nach dem Start gestoppt (#9)
- **Mehrere Ladegeräte sind eine Betafunktion.** Bitte [meldet uns](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft

## 2.0.0b5

- Vor dem Update ein Backup anlegen, falls noch 1.9 oder älter läuft (Einstellungen → System → Backups)
- Oberfläche, Nachrichten und Einrichtung auf Spanisch, Französisch, Italienisch und Ukrainisch, die Anleitung erscheint dort auf Englisch
- Die neuen Übersetzungen hat noch kein Muttersprachler gelesen, Korrekturen sind willkommen
- **Mehrere Ladegeräte sind eine Betafunktion.** Bitte [meldet uns](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft

## 2.0.0b4

- Vor dem Update ein Backup anlegen, falls noch 1.9 oder älter läuft (Einstellungen → System → Backups)
- „Akkutypen“: ungültiges Kürzel, zum Beispiel mit Leerzeichen, nennt den Grund direkt am Feld, andere Fehler stehen neben „Speichern“
- Meldungen beim Speichern bleiben in allen Tabs auch beim Scrollen sichtbar, „Programme & Regeln“ nennt das betroffene Feld
- NiZn: Start ab 1,1 V statt 1,3 V, einstellbar von 0,5 bis 1,5 V unter „Programme & Regeln“ (#6)
- **Mehrere Ladegeräte sind eine Betafunktion.** Bitte [meldet uns](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft

## 2.0.0b3

- Vor dem Update ein Backup anlegen, falls noch 1.9 oder älter läuft (Einstellungen → System → Backups)
- Mehrere Ladegeräte: gemeinsame Akkuliste, Programme, Regeln und Erinnerungen, Umschalter oben in den Tabs „Lader“ und „Einstellungen“
- Name, smarte Steckdose und Geräteeinstellungen je Ladegerät, Nachrichten nennen das Ladegerät
- Ein Akku lässt sich nicht in zwei Ladegeräten zugleich starten
- Weitere Ladegeräte, die bisher pausiert waren, starten nach dem Update. Ihre Akkus kommen in die gemeinsame Liste, bei doppelten Nummern gilt der zuerst eingerichtete Eintrag
- Dashboard-Karte je Ladegerät
- NiZn: andere Programmnummern für Kapazitätstest, „Zyklus“ und „Entladen“ zum Ausprobieren, bitte Rückmeldung (#6)
- Lädt der Lader bei „Entladen“ oder entlädt er beim Laden, wird der Vorgang gestoppt und gemeldet
- Diagnosedatei: auch der letzte erfolgreiche Start und die gesendete Programmnummer
- **Eigene Automationen anpassen**, sobald ein zweites Ladegerät eingerichtet ist: „Laden starten“ und „Stoppen“ brauchen dann die Geräteauswahl
- **Mehrere Ladegeräte sind eine Betafunktion.** Bitte [meldet uns](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft

## 2.0.0b2

- Vor dem Update ein Backup anlegen, falls noch 1.9 oder älter läuft (Einstellungen → System → Backups)
- NiZn: Kapazitätstest startet nicht, geänderter Wert in allen NiZn-Programmen zum Ausprobieren (#6)
- „Lagerspannung“: Zielspannung geht jetzt wie in den Programmen von SkyRC als Ladeschluss an den Lader
- Diagnosedatei: letzter fehlgeschlagener Start mit gesendeten Werten, Bestätigungen und Antworten des Laders (#6)
- **Mehrere Ladegeräte sind eine Betafunktion.** Noch nicht nutzbar, bitte nur eines aktivieren. Der Umschalter folgt in einer späteren Beta, danach bitten wir um [Rückmeldung](https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant/issues), wie es läuft

## 2.0.0b1

- **Vor dem Update ein Backup anlegen** (Einstellungen → System → Backups). Zurück auf 1.9 ist möglich, dort fehlen dann alle Ladungen und Tests seit dem Update
- Gemeinsamer Speicher für Akkus, Verlauf und Einstellungen, bleibt beim Entfernen des Ladegeräts erhalten. Smarte Steckdose danach neu zuordnen
- **Eigene Automationen anpassen:** neue Kennungen der Nachrichten je Ladegerät statt `skyrc_mc3000_error_…` und `skyrc_mc3000_done_…`
- Handy-Nachrichten von vor dem Update einmal von Hand löschen
- Beiseitegelegte Akkus kommen nur mit derselben Akkuchemie zurück
- Mehrere Ladegeräte: Umschalter folgt in der nächsten Beta

## 1.9.0

- Zyklus und Break-in zählen als Kapazitätstest
- NiMH: genauere Zeitangabe während der letzten Ladung im Kapazitätstest (#4)
- NiMH: „Ca.“ beim normalen Laden erst ab 30 Minuten geschätzter Restzeit (#4)
- Kapazitätstest: alter Zählerstand des Laders verfälscht den Messwert nicht mehr
- NiMH: auch lange Kapazitätstests dienen als Vergleichskurven (#4)

## 1.8.0

- Not-Aus-Knopf ausblendbar, gemeinsam für Karte und Panel (#7)
- Spannungswarnung für Akkus mit Nummer abschaltbar (#5)
- Schacht zeigt „Stopp vorgemerkt“, Meldung nach ausgeführtem Stopp
- Fehlermeldung, wenn ein einzelner Schacht nicht mehr antwortet
- Rückfrage beim Tabwechsel und bei „Zurück“ in den Akkudetails mit ungespeicherten Änderungen
- Hinweis im Panel auf nicht lesbare Akkudaten, Akkus kommen mit ihrem Akkutyp zurück
- „Du bekommst eine Nachricht“ nur mit eingerichtetem Empfänger
- Diagnose: letzte Signalstärke mit Uhrzeit
- Name in der Seitenleiste auf Englisch, wenn das System nicht deutsch ist
- Anleitung und Bildschirmfotos aktualisiert

## 1.7.2

- Ladekurven: Werte beim Berühren und Überfahren wieder sichtbar, Stopp und Start danach nicht mehr blockiert (#8)
- Nur noch ein Stopp-Knopf, „Stoppen“ in den Schachtdetails entfällt
- Not-Aus-Rückfrage auf jedem Design lesbar
- Lader antwortet nicht: Anzeige „nicht verbunden“ und neuer Verbindungsaufbau
- Kontrolle des gestarteten Programms wird nach einem Neuladen nachgeholt
- Entladen auf Lagerspannung zählt nicht mehr als Ladung
- Nachladungen unter 20 % zählen nicht mehr für die Testfrist
- Schwache Akkus: gleiche Bewertung beim Start wie in den Akkudetails
- Englisch: Meldungen zu abgebrochenen Starts, schwachen Tests und Programmwerten vollständig übersetzt
- Beschädigte gespeicherte Daten und ungültige Messwerte blockieren Karte und Steckdose nicht mehr
- Strengere Prüfung von Sprachdateien und Programmwerten
- Anleitung: Abschnitt „Sicher laden“

## 1.7.1

- Im Panel gelöschte Meldungen verschwinden auch an der Glocke
- Fertigmeldung an der Glocke oder auf Android gelöscht: Banner in der Karte schließt sich
- Fehlermeldungen an der Glocke nicht mehr doppelt
- Pflege-Nachricht verschwindet an Glocke und Handys, wenn alle ihre Hinweise gelöscht oder erledigt sind

## 1.7.0

- Gelöschte Fertigmeldung verschwindet auch auf den Handys
- Erinnerungen einzeln löschen; sie kommen erst wieder, wenn der Anlass neu entsteht
- Erinnerung „Ladungen ohne Nummer“ ersetzt durch Statistik „Vorgänge ohne Nummer“ je Programm unter „Einstellungen“
- Übersetzungen als eigene Sprachdateien, die nur bei Bedarf geladen werden
- Sprachen ohne eigene Übersetzung zeigen Karte und Anleitung auf Englisch statt Deutsch
- Panel auf Englisch, Meldungen in Karte und Panel auf Englisch
- Handy-Nachrichten und Einträge an der Glocke in der Systemsprache von Home Assistant (Deutsch oder Englisch)

## 1.6.0

- Vor dem Update ein Home-Assistant-Backup erstellen: Feste Werte je Akku werden umgestellt, eine Rückkehr auf 1.5 verwirft eigene Programme und die Liste der früheren Werte
- Neue Programme: Entladen, Zyklus (1–99 Zyklen, Ablauf wählbar) und Break-in nach IEC 61951 für NiMH und NiCd
- Break-in ab 500 mAh und wenn der max. Ladestrom 0,1 C erlaubt, sonst nennt der Programmbereich den Grund
- Eigene Programme je Akkutyp, Standardprogramme gezielt übernehmen, kopieren
- Eigene Programme: Ladeschluss-Strom wird genau wie eingetragen gesendet
- Programmwahl je Akkuchemie sortierbar, direkt nur die drei Ladeprogramme und der Kapazitätstest, weitere hinter „•••“
- Tab „Profile & Regeln“ heißt „Programme & Regeln“
- Feste Werte je Akku entfallen, die bisherigen Werte bleiben als Liste unter „Akkutypen“, einmalige Meldung nach dem Update
- Testende des Akkutyps ist feste Untergrenze für alle Programme
- Ohne Kapazitätstest im Akkutyp entfallen Testvorschlag und Test-Erinnerung
- Ladezyklen zählen ab 20 % der Nennkapazität
- Hinweis „Lagerzustand prüfen“ bleibt nach dem Entladen bestehen
- Start-Aktion in Home Assistant kennt die neuen Programme
- Fehlermeldungen auch unter Benachrichtigungen in Home Assistant, Bestätigen gleicht Karte, Home Assistant und Handy ab
- Ladersteuerung auf schmalen Anzeigen (TouchKio, Handy) kompakter
- Bluetooth-Erkennung nur noch für Geräte mit dem Dienst des MC3000 und seiner Artikelnummer oder seinem Namen
- Akkudetails: Verlauf vor Gesundheitsbewertung und Einstellwerten
- Rückfragen im Panel ohne Browserfenster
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
