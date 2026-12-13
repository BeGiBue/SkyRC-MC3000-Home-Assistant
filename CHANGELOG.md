# Changelog

## Unveröffentlicht

- Programmwahl: Ein Programm steht vorgeschlagen und hervorgehoben an erster Stelle. Für ungetestete Akkus und solche mit fälligem Test ist das der Kapazitätstest, sonst „Schonend laden“. Beim Test steht darunter stichpunktartig der Grund: „noch nie getestet“, „Test fällig seit …“ oder „20 Ladungen seit dem letzten Test“. Alle anderen Programme bleiben direkt wählbar.
- Startprüfung: Bei der Sanftladung liest die Integration weiter mit und stoppt den Schacht, wenn der Strom danach zu hoch ist.
- Der Button aus „Ladegerät nicht erreichbar“ verfällt, sobald die Verbindung wieder da ist. Ein Tippen auf „Ausschalten“, während gerade ein Schacht startet, schneidet diesen nicht mehr ab.
- Eine Steckdose, die beim Start von Home Assistant kurz „aus“ meldet, beendet keine laufenden Ladungen mehr.
- Leistung und Energie mit kleingeschriebenen Einheiten (w, kwh) werden wieder erkannt.
- Behoben: Das Feld „Antippen öffnet“ löste beim Tippen einen Fehler aus. In den Suchfeldern übernimmt Enter nur noch einen Treffer aus der sichtbaren Liste, und ein erneut gewählter Schalter löscht keine von Hand gewählten Sensoren.

## 1.0.2

- Behoben: Start eines tief entladenen Li-Ion-Akkus (unter 3,3 V) scheiterte an der Startprüfung, weil der Lader zuerst mit kleinem Strom vorlädt („Soft Charge“). Dieser kleinere Strom gilt jetzt als richtig.
- Li-Ion unter 2,5 V: Die Meldung weist darauf hin, dass die Zelle tiefentladen und vielleicht beschädigt ist und nicht automatisch geladen wird.

## 1.0.1

- Steckdose: Schalter, Leistung und Energie wählst du über Suchfelder (Name, Raum, Gerät oder Entität). Nach der Wahl des Schalters trägt die Integration Leistung und Energie ein, wenn das Gerät genau einen passenden Sensor hat, und sagt sonst, was fehlt oder mehrdeutig ist.

## 1.0.0

- Fehler- und Verbindungsnachrichten sind kürzer: Schacht und Fehler stehen im Titel, z. B. „Schacht 2: Akku zu heiß“ mit „AAA03 · Schacht 3 lädt noch. Ausschalten: lange drücken“. Auf dem iPhone sind sie „zeitkritisch“ und kommen durch einen Fokus-Modus. Den Hinweis zum langen Drücken bekommen Android-Geräte nicht, dort stehen die Buttons direkt da.
- Fertig-Nachrichten heißen immer „Akku fertig“ und nennen keine Kapazität und keinen Verbrauch mehr, nach einem Test nur Gesundheit in Prozent und ob der Akku schwach ist. Die Zahlen stehen im Verlauf des Akkus.

## 0.5.1

- Behoben: In Schacht 2 bis 4 meldete jeder Start „Lader hat das Profil abgelehnt“ (seit 0.4.8). Die Bestätigung des Laders enthält die Schachtmaske, das wurde als Ablehnung gelesen.
- Ladeprofile heißen jetzt „Schonend laden“, „Normal laden“ und „Schnell laden“ (vorher Schonend, Schnell, Superschnell).

## 0.5.0

- Akkus: Statusfilter mit „nur schwache“, „nur getestete“, „nur ungetestete“ und „Test fällig“ statt der Checkbox „nur schwache“. In der schmalen Ansicht steht er unter der Typauswahl.
- Smarte Steckdose (Einstellungen → Smarte Steckdose): Ladegerät in der Karte ein- und ausschalten, Leistung und Energie anzeigen, Verbrauch je Ladung im Verlauf des Akkus.
- Optional schaltet die Steckdose ab, wenn alle Schächte fertig sind (auch nach einem Fehler) und alle Daten gespeichert sind, nach einstellbarer Wartezeit. Läuft noch ein Schacht oder schlägt das Speichern fehl, bleibt sie an.
- Fehler und Verbindungsabbrüche während einer Ladung: Die Nachricht in der HA-App bietet „Ladegerät ausschalten“ an. Jeder Button gilt nur einmal und schneidet keinen später gestarteten Lauf ab.
- Fehler bleiben in der Karte stehen, auch über Neustarts, bis du sie bestätigst. Danach werden sie gelöscht.
- Steckdose ausgeschaltet, während Schächte laufen: Die Läufe werden als abgebrochen („Strom an der Steckdose abgeschaltet“) im Verlauf gespeichert.
- Einstellbar, welches Dashboard oder welche Seite eine Nachricht beim Antippen öffnet (Standard: das Panel).

## 0.4.9

- Panel auf dem iPhone: Der Theme-Hintergrund reicht bis unter die Statusleiste, wie bei den Dashboards. Der helle Streifen oben verschwindet.
- Panel: Die Tab-Leiste bleibt beim Scrollen oben stehen, in den Kopfzeilenfarben des Themes wie bei einem Dashboard.

## 0.4.8

- Die Karte springt beim Aktualisieren nicht mehr: Das Kartenelement bleibt erhalten, nur der Inhalt wird ersetzt, und unveränderter Inhalt wird gar nicht neu gezeichnet.
- Panel: Titel „SkyRC Ladegerät“, keine Kopfzeile mehr.
Korrekturen aus dem zweiten unabhängigen Review:

- Start: Jeder Fehler beim Prüfen nach dem Start stoppt die nicht geprüften Schächte. Bisher lief bei einem unerwarteten Fehler ein falsches Programm weiter.
- Start: Wird ein Schacht gestoppt, während ein Start noch Profile schreibt, läuft er nicht mehr an.
- Stoppen wird bestätigt: Die Integration liest den Schacht nach dem Stoppbefehl zurück und wiederholt den Befehl, bis er steht. Klappt das nicht, meldet sie es und versucht es weiter.
- Lehnt der Lader ein Profil ab, wird der Schacht nicht gestartet.
- Ein manueller Strom von 0 mA ergibt eine verständliche Fehlermeldung statt eines internen Fehlers.
- Regeln und Einstellungen werden nur zusammen gespeichert, wenn beide gültig sind.
- Die NiMH-Prognose „spätestens“ nutzt die eingestellte Kapazitätsgrenze statt fest 120 %.
- Nach einem Neuladen der Integration verbindet sich die Karte von selbst neu.
- Mit falscher Ladegerät-Auswahl versucht die Karte nur noch alle 30 Sekunden eine Verbindung.
- Die Diagramme aktualisieren sich nach Drehen des Tablets oder Tabwechsel im Panel weiter.
- Benachrichtigungsempfänger, deren App gerade abgemeldet ist, bleiben beim Speichern erhalten.
- Der Dienst `skyrc_mc3000.stop` stoppt alle genannten Schächte, auch wenn einer das Stoppen nicht bestätigt.
- Ein Schacht, dessen Stopp noch nicht bestätigt ist, lässt sich nicht neu starten; die Wiederholung des Stopps trifft keinen neuen Lauf mehr.
- Panel heißt in der Seitenleiste „SkyRC Ladegerät“ und hat keine Kopfzeile mehr; auf dem Handy sitzt der Menüknopf in der Tab-Leiste.

## 0.4.7

- README: Installation über den Marketplace mit Buttons, neue Screenshots, auf das Nötige gekürzt.
- Panel: Alle Tabs haben dieselbe Breite, und der Platz für die Bildlaufleiste ist fest reserviert. Tableiste und Inhalt springen beim Wechsel nicht mehr.

## 0.4.6

- Dashboard-Karte in der Abschnittsansicht: Vorschlag halbe Breite, frei vergrößerbar bis zur vollen Breite; die Karte füllt die eingestellte Fläche. Ab etwa 760 px Breite erscheint die breite Ansicht mit Diagrammen je Schacht.
- Diagramme: Achsenzahlen in normaler Textfarbe (im dunklen Theme besser lesbar), nur die Einheiten farbig. Die Prognose nimmt höchstens ein Drittel der bisherigen Laufzeit ein; liegt das Ende weiter weg, steht „Ende 00:30 →“ am Rand. Diagramme füllen immer die volle Breite, auch nach Größenänderungen.

## 0.4.5

- Panel auf dem Handy: Die Akkuliste zeigt eine kompakte Zeile je Akku statt der breiten Tabelle; Akkutypen und Verlauf eines Akkus werden zu einem Kasten je Zeile. Suche und Knöpfe brechen sauber um.
- Die Dashboard-Karte lässt sich im Karteneditor einstellen: Titel, Ladegerät (bei mehreren) und Rücksprung zur Übersicht nach Sekunden. In der Kartenauswahl erscheint eine Vorschau.

## 0.4.4

- Karte und Panelkarten sind jetzt echte `ha-card`-Elemente. Themes, card-mod-Regeln und Glas-Effekte (z. B. Frosted Glass) wirken damit wie bei jeder anderen Karte. Ohne `ha-card` (außerhalb von Home Assistant) bleibt eine Nachbildung aus den Theme-Variablen.
- Panel: Hintergrundbild des Themes (`lovelace-background`), durchscheinende Kopfzeile (`app-header-backdrop-filter`), Eingabefelder mit `ha-color-form-background`.

## 0.4.3

- Breite Ansicht: linke Spalte (Schächte, Bedienung, Infotafel) und Diagramme im festen Verhältnis 40 zu 60.

## 0.4.2

- Karte und Panel nutzen nur noch Farben aus dem Home-Assistant-Theme: Hauptfarbe, Hinweis-, Warn- und Fehlerfarbe, Diagrammfarben, Kopfzeile, Hintergründe und Rahmen. Eigene Markenfarben und das Logo im Panelkopf entfallen; die Marke bleibt für GitHub, HACS und das Symbol.

## 0.4.1

- Karte und Laderansicht folgen dem Home-Assistant-Theme: hell oder dunkel, Kartenhintergrund, Rahmen und Schrift aus dem Theme, die Markenfarben passen sich an.
- Neue Diagramme im Stil des Home-Assistant-Verlaufs: Achsen mit Beschriftung, Uhrzeit unten, Phasen (Laden, Pause, Entladen, Fertig) als Band oben, Prognose hell hinterlegt bis zum erwarteten Ende. Antippen oder Überfahren zeigt alle Werte zu diesem Zeitpunkt.
- Spannung links, rechts wahlweise Menge (Standard, mit Kapazität als Linie) oder Strom.
- Breite Ansicht: links Schächte, Bedienung und Infotafel, rechts ein Diagramm je Schacht untereinander, jedes auf seiner eigenen Zeitachse.

## 0.4.0

- Prognose, wann ein Lauf fertig ist, als Uhrzeit in der Kachel („ca. 18:40“, bei NiMH „bis 18:40“) und in den Schachtdetails. Neuer Sensor „Schacht N fertig um“ für Automationen.
  - NiMH: Der Ladestand vor dem Start ist unbekannt, deshalb wird bis zur Kapazitätsgrenze (120 %) gerechnet. Die Zeit ist eine Obergrenze, meist ist der Akku früher fertig.
  - Li-Ion: Ladestand aus der Spannung, dann die Konstantspannungsphase. Wie lange die dauert, lernt die Integration je Akku aus den letzten fünf Ladungen; bis dahin gelten 25 Minuten.
  - Kapazitätstest: Laden, Pausen, Entladen und zweites Laden werden eingerechnet.
- Messkurven je Akku: Die Verläufe der letzten zwei Kapazitätstests und Ladungen werden gespeichert (je höchstens 150 Punkte, eigene Datei, geschrieben nur am Ende eines Laufs). Download unter Einstellungen → Messdaten. Sie sind die Grundlage für eine genauere NiMH-Prognose.
- Sensoren für Spannung, Strom, Kapazität, Temperatur und Innenwiderstand je Schacht sind standardmäßig deaktiviert. Beim Update auf diese Version werden sie einmalig abgeschaltet. Karte und Panel brauchen sie nicht, sie haben nur die Datenbank alle 5 Sekunden beschrieben. Wer sie nutzt, schaltet sie in den Entitätseinstellungen wieder ein; danach bleiben sie an.
- Hinweistext unter der Akkuliste entfernt.

## 0.3.3

Korrekturen aus einem unabhängigen Review:

- Manuelle Ladeströme pro Akku dürfen den maximalen Ladestrom des Akkutyps nicht mehr überschreiten.
- Regeln und Einstellungen werden beim Speichern auf gültige Bereiche geprüft, etwa Temperaturgrenze 20–50 °C und Kapazitätsfaktor 1,0–1,5. Leere Felder bleiben unverändert, statt als 0 gespeichert zu werden.
- Kapazität und Nennkapazität eines Akkus müssen zwischen einem Viertel und dem Doppelten des Startwerts seines Typs liegen.
- Scheitert ein Start mittendrin, bleibt kein „Geisterlauf“ zurück, der den Akku blockiert. Ein Lauf, der nach 2 Minuten nicht angelaufen ist, wird verworfen.
- Ein „Fertig“ oder Fehler vom vorherigen Lauf beendet einen neuen Lauf nicht mehr und zählt nicht als erfolgreicher Start. Das verhindert falsche Kapazitätstests.
- Starts laufen nacheinander. Ein doppelter Tipp kann denselben Akku nicht mehr in zwei Schächten starten.
- Klappt das Stoppen nach einem fehlgeschlagenen Start nicht, steht das in der Meldung, und die Integration versucht es beim nächsten Abfragen erneut.
- Normale Ladungen, die länger als 24 Stunden dauern würden, behalten das Zeitlimit von 24 Stunden, statt ohne Zeitlimit zu laufen.
- Bei Li-Ion liegt der Abschaltstrom immer unter dem Ladestrom, auch bei manuell gesetztem kleinem Ladestrom.
- LiFePO4 ist vorerst entfernt, weil sich solche Zellen an der Spannung nicht sicher von Li-Ion unterscheiden lassen.

## 0.3.2

- Breite Darstellung im Panel-Tab „Lader“ (ab etwa 760 px Kartenbreite): links Schächte und Bedienung, rechts dauerhaft die Details eines Schachts mit Verlauf. Die Schachtkacheln zeigen zusätzlich Aktion, Strom, Temperatur, Innenwiderstand und Laufzeit. Schmale Displays und die Dashboard-Karte bleiben wie bisher.
- Laufen mehrere Schächte, liegen ihre Verläufe in einem Diagramm übereinander, eine Farbe je Schacht, Entladen gestrichelt. Der gewählte Schacht ist dicker gezeichnet.
- Akkuliste: Knopf „Akku anlegen“ für einen einzelnen Akku, vorgeschlagen wird die erste freie Nummer.

## 0.3.1

- Kapazitätstest Li-Ion: Das Laden endet jetzt wie beim normalen Laden bei 10 % des Ladestroms (mindestens 100 mA). Bisher stoppte es schon beim Übergang in die Konstantspannungsphase, der Akku war nur zu etwa 85–90 % voll und die gemessene Kapazität zu niedrig.
- Starttyp „18650 Li-Ion“ mit üblichen Werten: höchstens 1,5 A Ladestrom statt 3 A (Panasonic NCR18650B 1,625 A, Samsung 35E 2 A). Ein unveränderter alter Starttyp wird beim Start angepasst.

## 0.3.0

- Zeitlimit für jedes Profil: 1,5-fache erwartete Dauer plus 30 Minuten, aus bei mehr als 24 Stunden (MC3000-Handbuch V1.20).
- Keine Erhaltungsladung mehr für NiMH (Panasonic-Vorgabe, Handbuch: ab Werk aus).
- NiMH-Ladeende standardmäßig 0dV statt −ΔV 3 mV, wie im Handbuch empfohlen.
- Li-Ion-Ladeschluss bei 10 % des Ladestroms (Handbuch), mindestens 100 mA (Datenblatt).
- Kapazitätstest Li-Ion: Hat Home Assistant das Ende der Entladung verpasst, wird die Kapazität aus der letzten Ladung geschätzt und als „geschätzt“ markiert. Bei NiMH bleibt es bei „nicht sicher gemessen“, weil die Lademenge dort deutlich über der Kapazität liegt.
- Neues Logo: der Lader in der Draufsicht.
- Kapazitätstest nach Handbuch V1.20: Refresh für NiMH, Zyklus für Li-Ion, je 60 Minuten Pause, Li-Ion-Testende 3,00 V (pro Akkutyp änderbar). Erinnerung „Test fällig“ nach 10 Ladungen.
- Innenwiderstand im Vergleich zum Akkutyp: Liegen zwei der letzten drei Messungen mehr als 50 % über dem Median der anderen Akkus desselben Typs, gilt der Akku als schwach. So fallen auch Akkus auf, die schon schlecht angelegt werden. Der Akku-Editor nennt den Grund.
- Verlauf in der Schacht-Ansicht: Spannung, Strom und Lade- bzw. Entlademenge mit der Kapazität als Linie, Laden und Entladen farblich getrennt. Wird alle 30 Sekunden aktualisiert und bleibt nach dem Ende sichtbar, bis Home Assistant neu startet.
- „Ausmustern“ entfällt. Wer einen Akku nicht mehr nutzt, löscht ihn. Die Löschbestätigung weist darauf hin, dass Tests und Verlauf dabei verloren gehen. Schon ausgemusterte Akkus sind nach dem Update wieder normal startbar.
- Nennkapazität lässt sich in 10-mAh-Schritten einstellen.
- Spalte „Fällig“ in der Akkuliste: wann ein Li-Ion-Akku nachgeladen werden sollte und wann der nächste Kapazitätstest ansteht (bei NiMH auch nach wie vielen Ladungen).
- Lizenz AGPL-3.0-only wie die übrigen BeGiBue-Projekte. Der Apache-2.0-Hinweis für das Protokoll bleibt in NOTICE.

## 0.2.3

- Die Prüfung nach dem Start vergleicht jetzt auch den Strom. Hat der Lader das Profil ignoriert und läuft mit seinem gespeicherten Programm (am Gerät beobachtet: 950 statt 1250 mA), stoppt die Integration den Schacht.
- Gestaltung nach der BeGiBue-Marke: Logo, Icon in Home Assistant, Farben in Karte und Panel, README-Kopf.
- Neustart von Home Assistant während eines Ladevorgangs: Zähler werden regelmäßig gespeichert, und ein Lauf, der während des Neustarts fertig wird, schließt danach sauber ab.
- Ein Kapazitätstest zählt nur, wenn Home Assistant das Ende der Entladung mitbekommen hat. Sonst steht im Verlauf „nicht sicher gemessen“, und die Meldung bittet um Wiederholung.

## 0.2.2

- Das Panel „Ladegerät“ zeigt als ersten Reiter die Ladersteuerung, dieselbe wie die Dashboard-Karte.
- Karte und Panel laufen in eigenen Gültigkeitsbereichen und stören sich nicht, falls sie in einer Seite zusammen geladen werden.

## 0.2.1

- Mehrfachauswahl in der Akkuliste: mehrere Akkus auf einmal löschen, ausmustern oder reaktivieren.
- Löschen meldet jetzt, warum es nicht geht, statt still nichts zu tun. Akkus, die gerade laden, lassen sich erst nach dem Stoppen löschen.

## 0.2.0

Erste veröffentlichte Version.

- Steuert den SkyRC MC3000 per Bluetooth, direkt oder über einen ESPHome-Proxy. Für den Lader fordert die Integration aktives Scannen an (ab Home Assistant 2026.6). Die Adresse lässt sich auch von Hand eingeben.
- Akkuverwaltung mit selbst festgelegten Akkutypen und Kürzeln. Ströme werden pro Akku aus der Kapazität berechnet und lassen sich einzeln ändern.
- Aktionen: schonend, schnell und superschnell laden, Lagerspannung und Kapazitätstest. Pro Akkutyp lassen sich maximaler Ladestrom (aus dem Datenblatt) und das Testende einstellen. NiMH-Akkus wie Eneloop und LADDA laufen mit dem Ladertyp „Eneloop“.
- Nach dem Start prüft die Integration einige Sekunden lang Spannung, Akkutyp und Modus und stoppt den Schacht, wenn etwas nicht passt. Das ist nötig, weil der Lader im Standby veraltete Werte meldet.
- Dashboard-Karte im Geräte-Look mit Nummernblock und Bestätigung vor dem Start. Verwaltungs-Panel in der Seitenleiste für Akkus, Akkutypen, Regeln, Erinnerungen und Einstellungen.
- Benachrichtigungen bei „fertig“ und Fehlern, Erinnerungen zur Akkupflege, Schalter für die Signaltöne.
- Testskript für den Laptop (`tools/mc3000_test.py`).

Am echten Gerät (Firmware 1.25) getestet: Verbinden, Auslesen, Signaltöne, Laden und Kapazitätstest für NiMH, Starten und Stoppen. Noch nicht am Gerät getestet: Li-Ion-Profile und die höheren Ladestufen, die Integration selbst in Home Assistant.
