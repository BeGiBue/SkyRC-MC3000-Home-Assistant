const source = `
#Erste Schritte|Vom Einrichten bis zum ersten Start
Verbindung herstellen|Schalte den MC3000 ein und schließe die SkyRC-App. Der Lader lässt nur eine Bluetooth-Verbindung zu. Öffne in Home Assistant „Einstellungen → Geräte & Dienste“ und bestätige den gefundenen Lader. Falls er fehlt, wähle „Integration hinzufügen“ und suche nach SkyRC MC3000.~Du brauchst Home Assistant ab 2025.6 und Bluetooth in Reichweite. Ein ESPHome-Proxy muss aktive Verbindungen unterstützen. Öffne danach „SkyRC Ladegerät“ in der Seitenleiste.
Vier Akkus einrichten|Aktiviere unter „Einstellungen → Akkuchemien“ die passende Chemie und speichere. Prüfe unter „Akkutypen“, ob dein Modell schon vorhanden ist. Fehlt es, wähle „Typ hinzufügen“, trage die Daten des Herstellers ein und speichere.~Beispiel mit dem Kürzel AA. Wähle unter „Akkus → Serie anlegen“ den Typ AA, die Anzahl 4 und als erste Nummer 1. Prüfe die Vorschau, tippe auf „Anlegen“ und beschrifte die Akkus mit AA01 bis AA04.|serie
Ersten Ladevorgang starten|Wähle unter „Einstellungen → Benachrichtigungen“ das Handy für Fertigmeldungen und Fehler. Speichere die Auswahl. Lege AA01 ein und wähle unter „Lader“ den passenden Schacht.~Tippe auf „Akkunummern eingeben“, wähle AA und gib 01 ein. Wähle das gewünschte Programm. Gleiche Schacht, Akku und Werte mit der Zusammenfassung ab, bevor du auf „Starten“ tippst. Lade nur unter Aufsicht.|slots
#Lader|Schächte, Programmwahl, Messwerte und Ladeende
Schächte auswählen|Unter „Für“ wählst du einen oder mehrere freie Schächte mit eingelegtem Akku. „Alle“ markiert die verfügbaren Schächte. Im Bild sind 1 und 3 ausgewählt. Die Nummern bezeichnen die Position im Lader, unabhängig von der Akkunummer.~Tippe auf einen belegten Schacht in der Übersicht, um seine Details zu lesen. Die Schachtauswahl für neue Vorgänge findest du separat unter „Für“.|slots
Mit oder ohne Nummer laden|Bei „Akkunummern eingeben“ führt dich die Karte der Reihe nach durch die gewählten Schächte. Prüfe jeweils die angezeigte Schachtnummer, wähle das Kürzel und bestätige die Ziffern des Aufklebers.~Bei „Ohne Nummer laden“ wählst du den Akkutyp. Die Integration kann den Vorgang dann keinem einzelnen Akku zuordnen. In dessen Verlauf und Teststatistik erscheint er daher nicht.|code
Warum ein Programm vorgeschlagen wird|Bei einem noch nie getesteten Akku, einem fälligen Test oder einer erreichten Ladungsgrenze schlägt die Karte einen Kapazitätstest vor. Bei mehreren Schächten erscheint dieser Vorschlag nur, wenn er für alle ausgewählten Akkus gilt. Sonst bevorzugt die Karte „Schonend laden“, sofern verfügbar.~Du entscheidest, welche gemeinsame Aktion du ausführst. Für verschiedene Programme startest du die Schächte getrennt.
Programme und Startprüfung|„Schonend laden“, „Normal laden“ und „Schnell laden“ verwenden unterschiedliche Stromregeln. „Kapazitätstest“ lädt, entlädt und lädt erneut. „Lagerspannung“ bringt unterstützte Akkus auf die eingestellte Zielspannung.~Lies vor dem Start jede Schachtzeile. Bei „Wird nicht gestartet“ steht der Grund direkt daneben. „Starten“ kann für andere Schächte weiterhin aktiv sein. Bei einer unpassenden Spannung prüfe zuerst Nummer, Zuordnung und Akku. Die Spannungsprüfung kann die Chemie nicht eindeutig erkennen.
Messwerte und Diagramme|In der Schachtansicht siehst du je nach Zustand Spannung, Strom, geladene oder entladene Menge, Temperatur, Innenwiderstand und Laufzeit. Ein fehlender Wert ist keine Nullmessung. Bei veralteten Daten wartet die Karte auf neue Werte.~Im Diagramm liest du die Spannung über die Zeit ab. Mit „Menge“ oder „Strom“ wechselst du die zweite Skala zwischen mAh und A. In der breiten Panelansicht stehen die Kurven neben den Schächten.|curve
Was „ca.“ und „spätestens“ bedeuten|Für Li-Ion 4,2 V schätzt die Integration den Ladezustand aus der Spannung und berücksichtigt die Schlussphase des Ladens. „ca.“ kann sich während des Vorgangs ändern.~Bei NiMH ist die Anfangsladung unbekannt. „Spätestens“ orientiert sich an der Kapazitätsgrenze. Ein teilweise geladener Akku kann deutlich früher fertig sein. Diese Prognose ist unabhängig vom Sicherheitszeitlimit.
Stoppen und Meldungen bestätigen|Öffne den laufenden Schacht, tippe auf „Stoppen“ und bestätige die Rückfrage. Prüfe anschließend den Schachtstatus am Gerät. „Abbrechen“ in der Startvorschau verwirft lediglich die geplante Aktion.~Fehlermeldungen bleiben in der Karte sichtbar, bis du sie bestätigst. Das Bestätigen schließt die Meldung. Prüfe die Ursache vor dem nächsten Start.
#Akkus|Nummern, Serien, Gesundheitswerte und Verlauf
Nummer auf dem Aufkleber lesen|Bei EneAA07 ist EneAA das Kürzel und 07 die laufende Nummer. Endet das Kürzel mit einer Ziffer, setzt die Integration einen Bindestrich vor die Nummer. Aus LaddaAA2450 und 7 wird LaddaAA2450-07.~Nimm die Nummer aus der Vorschau für den Aufkleber. So bleibt der Verlauf auch dann eindeutig, wenn du den Akku in einem anderen Schacht lädst.|code
Einzelnen Akku oder Serie anlegen|Für „Akku anlegen“ brauchst du Typ und Nummer. Prüfe die vorbelegte Nennkapazität und ergänze bei Bedarf eine Notiz, etwa das Kaufdatum. Bei „Serie anlegen“ gibst du zusätzlich die Anzahl an.~Die erste Nummer gehört zur Serie. Vier Akkus ab 7 ergeben 07 bis 10. Nummern reichen von 01 bis 99. Prüfe den Bereich auf bereits vergebene Nummern und bestätige mit „Anlegen“.|serie
Suchen, filtern und löschen|Nutze die Suche und grenze die Liste nach Typ und Zustand ein. Öffne einen Akku für Details. Für mehrere Einträge markierst du die Zeilen oder wählst die gefilterte Liste über das Kästchen im Tabellenkopf aus.~Kontrolliere vor dem Löschen die angezeigte Anzahl. „Auswahl aufheben“ entfernt die Markierungen. Wenn du das Löschen bestätigst, gehen auch Tests und Verlauf der ausgewählten Akkus verloren.
Nennkapazität und Berechnungskapazität|Die Nennkapazität laut Hersteller bleibt der Bezug für die Gesundheit. Die Kapazität für die Berechnung bestimmt unter anderem die aus C-Raten abgeleiteten Ströme.~Liegt der letzte Test unter 90 % der Berechnungskapazität, bietet die Detailansicht eine Anpassung an. Beispiel mit 2000 mAh und einem Testergebnis von 1740 mAh. Die Schwelle liegt bei 1800 mAh. Der Vorschlag wird auf 1750 mAh gerundet. Bei genau 1800 mAh erscheint er nicht.~Wähle „Anpassen“, prüfe die Vorschau und speichere. Mit „Nein“ behältst du die bisherigen Werte. Manuell festgelegte Ströme bleiben erhalten.
Gesundheit und schwache Akkus|Die Gesundheit ergibt sich aus dem letzten Kapazitätstest geteilt durch die Nennkapazität, multipliziert mit 100 und auf ganze Prozent gerundet. 1740 mAh von 2000 mAh ergeben 87 %. Ohne Test fehlt dieser Prozentwert.~Auch bei 87 % kann „Schwach“ erscheinen, wenn der Innenwiderstand auffällt. Öffne den Akku, um den konkreten Grund zu sehen. Die Grenzwerte findest du unter „Profile & Regeln“.|health
Verlauf, Zyklen und Energie|Die Übersicht zeigt die Zyklenzahl und die nächste Fälligkeit. In den Details findest du Tests mit Datum und Kapazität. Die gestrichelte Linie zeigt die Nennkapazität. Geschätzte Testergebnisse sind gekennzeichnet.~Im Verlauf stehen Aktion und Ergebnis je Vorgang. „Mit anderen“ bei einem Energiewert bedeutet, dass weitere Schächte gleichzeitig liefen. Die Steckdose misst den gesamten Lader. Addiere solche Werte nicht als getrennte Einzelverbräuche.
#Akkutypen|Kürzel, Ladertyp und Grenzwerte
Typ hinzufügen|Wähle „Typ hinzufügen“. Vergib eine lesbare Bezeichnung und ein eindeutiges Kürzel mit höchstens zwölf Buchstaben oder Ziffern. Ein gemischtes Kürzel muss mit einem Buchstaben beginnen. Rein numerische Kürzel sind möglich.~Ordne den passenden Ladertyp zu. Für Eneloop und LADDA ist „NiMH (Eneloop-Typ)“ vorgesehen, für herkömmliche NiMH-Akkus „NiMH“. Fehlt eine Option, prüfe die aktivierten Akkuchemien.|code
Kapazität, maximaler Ladestrom und Testende|Die Kapazität in mAh dient als Startwert für neu angelegte Akkus. Der maximale Ladestrom in mA begrenzt alle Ladestufen. Trage die Vorgabe aus dem Datenblatt ein. Das Gerät begrenzt zusätzlich auf 3000 mA.~„Testende (mV)“ legt die Entladeschlussspannung beim Test fest. Ein leeres Feld übernimmt den Wert der Chemie. Achte auf die Einheit. 1,00 V entsprechen 1000 mV.
Verwendete Typen ändern|Die Spalte „Akkus“ zeigt, wie viele Akkus den Typ verwenden. Solange mindestens einer zugeordnet ist, kannst du die Bezeichnung ändern. Kürzel, Ladertyp und Löschen sind gesperrt.~Prüfe Änderungen an Stromgrenze und Testende vor dem nächsten Start. „Verwerfen“ nimmt ungespeicherte Eingaben zurück.

#Profile & Regeln|Ströme, Zeitlimit, Prioritäten und Innenwiderstand
Welche Einstellung gilt?|Öffne unter „Profile & Regeln“ die Chemie des Akkus. Speichern ändert die Vorgaben für neue und bestehende Akkus. Für das Testende hat ein Wert am Akkutyp Vorrang vor der Chemie.~Unter „Akkus → Werte je Aktion“ kannst du einzelne Ströme und Spannungen je Programm festlegen. Diese Werte bleiben bei geänderter Kapazität erhalten. Lösche den Eintrag und speichere, um wieder den berechneten Wert zu verwenden. Die zulässigen Grenzen gelten auch bei manueller Eingabe.
Ladestrom aus der C-Rate berechnen|Multipliziere die Berechnungskapazität in mAh mit der C-Rate. Die Integration rundet den Strom auf 50 mA und begrenzt ihn auf mindestens 50 mA sowie höchstens das kleinere Limit aus Typ und Gerät. Das Gerät erlaubt bis zu 3000 mA Ladestrom und 2000 mA Entladestrom.~Beispiel mit NiMH und 2000 mAh. Die Vorgaben 0,5 C, 0,75 C und 1 C ergeben 1000, 1500 und 2000 mA. Bei einer Typgrenze von 1500 mA liefern „Normal“ und „Schnell“ denselben Strom.~Für Li-Ion 4,2 V sind 0,3 C, 0,5 C und 1 C voreingestellt. Prüfe bei abweichenden Werten zuerst die aktive Chemie und die individuellen Vorgaben.|rates
Spannungen und Abschaltung|„Ladeschluss“ und „Entladeschluss“ gelten für die gewählte Chemie. Bei NiMH ist für die Spannungsabnahme ΔV zunächst 0 mV eingestellt. Für Li-Ion 4,2 V liegt das voreingestellte Testende bei 3000 mV, für NiMH bei 1000 mV.~Bei Li-Ion 4,2 V nimmt die Integration als Abschaltstrom den größeren Wert aus der eingestellten Untergrenze und einem Zehntel des Ladestroms, höchstens den halben Ladestrom. Bei 1500 mA und 100 mA Untergrenze ergibt das 150 mA.~„Lagerspannung“ hat eine eigene Zielspannung. Für Li-Ion 4,2 V sind 3800 mV voreingestellt. Die Aktion erscheint nur für dafür vorgesehene Chemien.
Kapazitätstest und Pausen|Beim Test lädt der MC3000, entlädt und lädt erneut. Die Entladephase liefert die Testkapazität. Für NiMH nutzt die Integration „Refresh“, für Li-Ion „Cycle“ mit einem Durchlauf.~Die Testregel bestimmt den Entladestrom. Bei 2000 mAh und 0,2 C sind das 400 mA. Die Ladephasen nutzen ohne manuelle Änderung den schonenden Ladestrom. Die eingestellte Pause gilt zweimal, nach dem ersten Laden und nach dem Entladen. Bei 60 Minuten pro Pause kommen zwei Stunden hinzu.|test
Temperatur und Kapazitätsgrenze|Unter „Allgemein“ stellst du die Temperaturabschaltung zwischen 20 und 50 °C ein. Voreingestellt sind 45 °C. Die Kapazitätsgrenze ergibt sich aus der Berechnungskapazität mal Faktor. Der Faktor reicht von 1,0 bis 1,5. Mit der Vorgabe 1,2 ergeben 2000 mAh eine Grenze von 2400 mAh.~Diese Werte sind Abschaltgrenzen. Für die Gesundheitsanzeige zählt weiterhin das Testergebnis im Verhältnis zur Nennkapazität.
Zeitlimit und die 24-Stunden-Grenze|Für eine Ladung rechnet die Integration mit Kapazität in mAh geteilt durch Strom in mA mal 60 Minuten. Beim Test addiert sie zwei Ladezeiten, eine Entladezeit und beide Pausen. Bei Lagerspannung zählt die längere der beiden Zeiten für Laden und Entladen.~Die erwartete Dauer wird mit dem Zeitfaktor multipliziert. Dann kommen 30 Minuten hinzu. Das Ergebnis wird auf volle Minuten aufgerundet. Beispiel mit 2000 mAh, 1000 mA und Faktor 1,5. Aus 120 Minuten werden 210 Minuten Zeitlimit.~Der Faktor ist von 1,1 bis 3,0 einstellbar. Übersteigt das Ergebnis 1440 Minuten, läuft ein Kapazitätstest ohne Zeitabschaltung. Bei anderen Programmen gelten höchstens 1440 Minuten. Temperatur- und Kapazitätsgrenzen bleiben aktiv.
Wann gilt ein Akku als schwach?|Ein einziger erfüllter Grund reicht. Für die Kapazität vergleicht die Integration den gerundeten Gesundheitswert mit der Grenze der Chemie. Voreingestellt sind 75 % für NiMH und 80 % für Li-Ion 4,2 V. Genau auf der Grenze löst dieser Vergleich keinen Hinweis aus.~Für den eigenen Innenwiderstand braucht die Integration mindestens sechs gültige Messungen. Sie vergleicht die gerundeten Mediane der ersten und letzten drei Werte. Bei 40 mΩ Ausgangswert und 50 % erlaubtem Anstieg löst erst ein Wert über 60 mΩ den Hinweis aus.
Vergleich mit anderen Akkus desselben Typs|Für den Typvergleich braucht es mindestens drei andere Akkus mit Messwerten. Pro Akku zählt der Median der bis zu drei letzten gültigen Messungen. Aus diesen Werten bildet die Integration erneut den Median.~Beispiel mit 36, 40 und 48 mΩ. Der Typ-Median ist 40 mΩ. Bei 50 % Aufschlag liegt die Grenze bei 60 mΩ. Von 58, 61 und 64 mΩ liegen zwei darüber. Damit ist die Vorgabe „2 der letzten 3“ erfüllt. Du kannst einen bis drei Treffer verlangen.
#Erinnerungen|Fälligkeiten, offene Hinweise und Wiederholung
Wann wird ein Test fällig?|Unter „Einstellungen → Benachrichtigungen“ legst du die Fristen fest. Der Test zählt ab dem letzten Kapazitätstest, bei neuen Akkus ab dem Anlegen. Vorgabe sind 365 Tage, möglich sind 30 bis 1825 Tage.~Bei NiMH kann die Zahl der Ladungen früher einen Test auslösen. Voreingestellt sind 10 Ladungen seit dem letzten Test, einstellbar sind 1 bis 100. Ein Testvorschlag beim allerersten Start kann schon vor dem ersten Fälligkeitstermin erscheinen.|due
Weitere Hinweise zur Akkupflege|Für Lithium-Akkus zählt die Zeit seit der letzten Ladung oder seit dem Anlegen. Voreingestellt sind 180 Tage, möglich sind 7 bis 730. Außerdem erscheinen Hinweise auf schwache Akkus und auf Ladungen ohne Nummer in den vergangenen sieben Tagen.~Über „Öffnen“ gelangst du bei einem zugeordneten Hinweis zum Akku. Während ein Akku aktiv ist, setzt die Integration seine individuellen Hinweise aus.
Wann verschwindet eine Erinnerung?|Die Liste wird aus den gespeicherten Daten berechnet. Ein neuer Test setzt den Bezugstermin für die Testfrist, eine neue Ladung den für die Ladefrist. Der Hinweis „Schwach“ bleibt, solange mindestens ein Kriterium zutrifft. Das Öffnen des Akkus quittiert die Fälligkeit nicht.~Eine weiterhin offene Meldung wird nach mehr als sieben Tagen erneut zur Benachrichtigung berücksichtigt. Eine Nachricht enthält bis zu acht einzelne Hinweise. Die übrigen findest du im Panel.
#Einstellungen|Chemien, Nachrichten, Signaltöne, Steckdose und Export
Akkuchemien ein- und ausblenden|Setze die Häkchen für die verwendeten Chemien und speichere. Die Auswahl steuert die sichtbaren Regeln, die Programmwahl und das Anlegen von Akkus und Typen.~Vorhandene Akkus einer deaktivierten Chemie bleiben in der Liste. Zum Starten musst du die Chemie wieder einschalten. Die gespeicherten Regeln bleiben beim Ausblenden erhalten.
Benachrichtigungen und Zielseite|Wähle die Empfänger für „Akku fertig“ und Fehler getrennt von den Empfängern für Akkupflege. Fehlt ein Handy, prüfe die Anmeldung der Home-Assistant-App und ob der zugehörige Benachrichtigungsdienst verfügbar ist.~Unter „Antippen öffnet“ wählst du das Panel oder ein Dashboard. Der Standardpfad für das Panel ist /mc3000. Stelle darunter die drei Pflegefristen ein und speichere.
Signaltöne des Ladegeräts|Unter „Ladegerät“ siehst du, ob die Signaltöne an oder aus sind. Betätige den Schalter und prüfe den neuen Zustand. „Unbekannt“ bedeutet, dass der aktuelle Schaltzustand fehlt. Prüfe die Verbindung zum Lader.
Smarte Steckdose zuordnen|Suche den Schalter nach Name, Gerät, Bereich oder Entitäts-ID. Leistung und Energie sind optional. Bei genau einem passenden Sensor je Messgröße kann die Integration ihn vorauswählen. Prüfe die Zuordnung und speichere.~In der Laderkarte kannst du die Steckdose schalten und die Messwerte ablesen. Leistung in W ist der momentane Verbrauch. Der Energiewert im Akkuverlauf bezieht sich auf den Zeitraum des Vorgangs.|plug
Automatisch ausschalten oder anlassen|Aktiviere die Abschaltung und wähle die Wartezeit. Die Vorgabe beträgt zwei Minuten. Erst wenn alle Schächte fertig und ihre Daten gespeichert sind, kann die Abschaltung erfolgen. Das gilt auch nach einem Fehler.~Die Karte nennt den geplanten Ausschaltzeitpunkt. Mit „Anlassen“ hebst du die Abschaltung auf. Läuft noch ein Schacht oder ist das Speichern fehlgeschlagen, bleibt der Lader an.~Bei Fehlern oder Verbindungsabbruch kann die App „Ladegerät ausschalten“ anbieten. Diese Schaltfläche erfordert einen direkten Dienst der Companion-App und erscheint bei Gruppen nicht. Prüfe vor dem Ausschalten alle Schächte.
Messdaten als JSON herunterladen|Unter „Messdaten“ wählst du „Messdaten herunterladen (JSON)“. Die Integration hält je Akku die Kurven der letzten zwei Kapazitätstests und Ladungen mit jeweils höchstens 150 Messpunkten vor.~Die Datei enthält die Messkurven. Nutze sie zur Auswertung. Für eine vollständige Sicherung der Akkudaten brauchst du weiterhin ein Home-Assistant-Backup.
#Dashboard-Karte|Karte hinzufügen, Ansicht und automatische Rückkehr
Karte einrichten|Öffne dein Dashboard im Bearbeitungsmodus. Wähle „Karte hinzufügen → SkyRC MC3000“. Wähle das Ladegerät, trage den Titel ein und speichere die Karte.~Über die Karte bedienst du die Schächte direkt. Für Akkuliste, Regeln und Einstellungen öffnest du das Seitenleisten-Panel. In der schmalen Ansicht findest du den Verlauf in den Schachtdetails.|slots
Zurück zur Übersicht nach|Im Karteneditor stellst du die Zeit ohne Berührung in Sekunden ein. 0 schaltet die Rückkehr aus. Möglich sind bis zu 600 Sekunden in Schritten von fünf Sekunden.~Für ein Wanddisplay kannst du 15 Sekunden ausprobieren. Die Rückkehr betrifft die Ansicht. Laufende Programme bleiben aktiv.
#Häufige Fragen und Probleme|Verbindung, Programmwahl, Messwerte und Nachrichten
Warum verbindet sich der MC3000 nicht?|Schließe die SkyRC-App auch auf anderen Geräten. Der Lader nimmt nur eine Bluetooth-Verbindung an. Prüfe Stromversorgung, Reichweite und in Home Assistant die Bluetooth-Verfügbarkeit. Bei einem Proxy brauchst du aktive Verbindungen. Ein reiner Empfangsproxy reicht nicht.
Warum kann ich einen Schacht nicht auswählen?|Prüfe am Gerät, ob der Akku erkannt wird und der Schacht frei ist. Wenn „Kein freier Schacht mit Akku“ erscheint, kontrolliere auch, ob noch ein Programm läuft. Die Nummerneingabe braucht eine Verbindung und mindestens einen ausgewählten Schacht.
Warum wird die Akkunummer nicht erkannt?|Suche den Akku in der Liste. Prüfe Kürzel, Bindestrich und laufende Nummer. Ein angelegter Akkutyp allein erzeugt noch keine einzelnen Akkus. Kontrolliere außerdem, ob die zugehörige Chemie eingeschaltet ist.
Warum fehlt ein Programm oder bleibt „Starten“ gesperrt?|Wähle zunächst nur einen Schacht. Bei mehreren Akkus zeigt die Karte die gemeinsamen Aktionen. Prüfe die aktive Chemie und lies den Grund in der Startvorschau. Bleibt die Spannung unplausibel, brich ab und prüfe die Zuordnung am Gerät.
Warum wird ein Test vorgeschlagen?|Öffne den Akku und prüfe, ob es bereits einen Test gibt. Vergleiche das letzte Testdatum und bei NiMH auch die Ladungen seit dem Test mit deinen Erinnerungsgrenzen. Ein Vorschlag startet kein Programm von selbst.
Warum weicht der Strom ab?|Prüfe in dieser Reihenfolge den manuellen Wert für die gewählte Aktion, die Berechnungskapazität, die C-Rate und das Typmaximum. Berücksichtige die Rundung auf 50 mA und die Gerätegrenze. Vergleiche die Startvorschau mit dem Sollwert. Der gemessene Momentanstrom kann je nach Phase abweichen.
Warum ist der Akku trotz guter Kapazität schwach?|Öffne den Akku und lies die Begründung oberhalb der Eingabefelder. Ein Anstieg gegenüber den ersten Messungen oder häufig erhöhte Werte gegenüber anderen Akkus desselben Typs reichen aus. Prüfe beide Grenzwerte unter „Innenwiderstand“.
Warum fehlen Restzeit oder Verlauf?|Prüfe Verbindung und Schachtstatus. Eine Prognose braucht aktuelle Messwerte und Angaben zum laufenden Programm. Öffne den Schacht erneut, sobald neue Daten vorliegen. Für die persönliche Historie muss der Vorgang einer Akkunummer zugeordnet sein.
Warum kommt keine Nachricht?|Prüfe die Empfänger für die betreffende Nachrichtenart. Öffne die Companion-App und kontrolliere die Mitteilungsrechte des Handys. Bei wiederholten Pflegehinweisen gilt außerdem die Frist von mehr als sieben Tagen.
Warum bleibt die Steckdose an?|Prüfe die Zuordnung des Schalters, die automatische Abschaltung und die Wartezeit. Kontrolliere alle Schächte und achte auf Speicherfehler. Falls „Anlassen“ gewählt wurde, ist der angekündigte Ausschalttermin aufgehoben.
`;
const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)],
  blue = "#007eb5",
  green = "#087966",
  pale = "#dbeaf2",
  ink = "#29465a";
function art(key) {
  const rect = (x, y, w, h, c, r = 7) =>
      '<rect x="' +
      x +
      '" y="' +
      y +
      '" width="' +
      w +
      '" height="' +
      h +
      '" rx="' +
      r +
      '" fill="' +
      c +
      '"/>',
    label = (x, y, s, c = ink, n = 15) =>
      '<text x="' +
      x +
      '" y="' +
      y +
      '" font-size="' +
      n +
      '" text-anchor="middle" fill="' +
      c +
      '" font-weight="600">' +
      s +
      "</text>",
    repeat = (f) => [0, 1, 2, 3].map((i) => f(39 + i * 70, i)).join("");
  let a = "";
  if (key === "slots" || key === "serie")
    a =
      (key === "slots" ? rect(19, 15, 302, 129, ink, 16) : "") +
      repeat((x, i) => {
        let c = key === "serie" ? green : i % 2 ? pale : blue;
        return (
          rect(x + 15, 24, 22, 12, "#97afbd", 3) +
          rect(x, 32, 52, 98, c) +
          (key === "serie"
            ? rect(x, 60, 52, 34, "white", 0) + label(x + 26, 82, "AA0" + (i + 1))
            : label(x + 26, 92, i % 2 ? "" : "✓", "white", 32) + label(x + 26, 165, i + 1))
        );
      });
  if (key === "code")
    a =
      rect(297, 55, 18, 37, ink) +
      rect(25, 28, 277, 90, ink, 22) +
      rect(29, 32, 269, 82, pale, 18) +
      rect(65, 49, 133, 48, blue) +
      rect(201, 49, 60, 48, green) +
      label(131, 83, "EneAA", "white", 30) +
      label(231, 83, "07", "white", 30) +
      rect(130, 98, 2, 35, blue) +
      rect(230, 98, 2, 35, green) +
      label(131, 155, "Kürzel") +
      label(231, 155, "Nummer");
  if (key === "curve" || key === "health")
    a =
      rect(32, 25, 2, 112, ink) +
      rect(32, 136, 278, 2, ink) +
      '<path d="M35 42H306" stroke="#7995aa" stroke-dasharray="6 5"/><path d="' +
      (key === "curve" ? "M35 123 Q60 88 100 85 T195 53 T305 42" : "M35 48 L110 54 175 68 245 70 305 87") +
      '" fill="none" stroke="' +
      blue +
      '" stroke-width="5"/>' +
      label(170, 25, key === "curve" ? "Spannung" : "Nennkapazität") +
      label(170, 160, key === "curve" ? "Laufzeit →" : "Kapazitätstests →");
  if (key === "rates")
    a = ["Schonend", "Normal", "Schnell"]
      .map(
        (s, i) =>
          label(54, 44 + i * 49, s) +
          rect(103, 21 + i * 49, [130, 194, 194][i], 34, i ? green : blue) +
          label(156, 44 + i * 49, i ? "1500 mA" : "1000 mA", "white"),
      )
      .join("");
  if (["test", "due", "plug"].includes(key)) {
    let words = {
      test: ["Laden", "Entladen", "Laden"],
      due: ["Test", "10 × laden", "Test fällig"],
      plug: ["Steckdose", "MC3000", "Schächte"],
    }[key];
    a =
      words
        .map(
          (s, i) =>
            rect(10 + i * 112, 61, 96, 54, i === 1 ? green : blue, 12) +
            label(58 + i * 112, 93, s, "white", 14) +
            (i < 2 ? label(114 + i * 112, 94, "›", ink, 24) : ""),
        )
        .join("") +
      label(170, 39, { test: "Kapazitätstest", due: "NiMH · Beispiel", plug: "Stromversorgung" }[key]);
  }
  return (
    '<svg viewBox="0 0 340 178" aria-hidden="true">' + rect(0, 0, 340, 178, "#f2f8fb", 16) + a + "</svg>"
  );
}
export function mountManual(root) {
  root.innerHTML = `
<style>
#manual{line-height:1.5;overflow-wrap:anywhere}
#manual .card[hidden],#manual details[hidden]{display:none}
#manual .bar{justify-content:space-between}
#manual input{width:min(100%,420px);box-sizing:border-box}
#manual .fold summary span{flex:1 1 190px}
#manual p{max-width:76ch;margin:0 0 12px}
#manual figure{margin:0 0 12px}
#manual svg{display:block;width:100%;max-width:340px;margin:auto}
#manual figure button{background:transparent;width:100%;border:0;padding:0;cursor:zoom-in}
#manual dialog{background:var(--raised);border:none;border-radius:16px;width:min(90vw,800px);box-sizing:border-box}
#manual dialog svg{max-width:100%}
#manual dialog::backdrop{background:#071420ab}
@media(min-width:760px){#manual article:has(figure){display:grid;grid-template-columns:1.55fr 1fr;gap:20px;align-items:center}}
</style>
<div class="bar"><h2>Bedienungsanleitung</h2>
<input type="search" id="query" aria-label="Anleitung durchsuchen" placeholder="Suchen, z. B. Innenwiderstand"></div>
<div class="bar"><span class="muted" id="info" role="status"></span><button class="b" id="toggle">Alles aufklappen</button></div>
<div id="book"></div>
<dialog id="zoom" aria-label="Illustration"><form method="dialog"><button class="b">Schließen</button></form><div></div></dialog>`;
  const $ = (s) => root.querySelector(s),
    all = (s) => [...root.querySelectorAll(s)];
  const book = $("#book"),
    q = $("#query"),
    zoom = $("#zoom"),
    toggle = $("#toggle");
  let group;
  for (const line of source.trim().split("\n").filter(Boolean)) {
    const [name, body, key] = line.split("|"),
      d = document.createElement("details");
    if (name.startsWith("#")) {
      d.className = "fold sfold";
      d.innerHTML = "<summary><b>" + name.slice(1) + '</b><span class="muted">' + body + "</span></summary>";
      const card = document.createElement("div");
      card.className = "card";
      card.append(d);
      book.append(card);
      group = d;
    } else {
      d.className = "fold";
      d.innerHTML =
        "<summary><b>" +
        name +
        "</b></summary><article><div>" +
        body
          .split("~")
          .map((t) => "<p>" + t + "</p>")
          .join("") +
        "</div></article>";
      if (key) {
        const f = document.createElement("figure");
        f.innerHTML = '<button aria-label="Illustration vergrößern: ' + name + '"></button>';
        d.querySelector("article").append(f);
        d.ontoggle = () => {
          f.firstChild.innerHTML = d.open ? art(key) : "";
        };
        f.firstChild.onclick = () => {
          zoom.lastElementChild.innerHTML = art(key);
          zoom.showModal();
        };
      }
      group.append(d);
    }
  }
  const groups = all("#book .sfold"),
    topics = all("details details");
  const clean = (s) =>
    s.toLowerCase().replaceAll("ä", "ae").replaceAll("ö", "oe").replaceAll("ü", "ue").replaceAll("ß", "ss");
  const indexed = topics.map((t) => [
    t,
    clean(
      [...t.parentNode.firstChild.children, t.firstChild, ...t.querySelectorAll("p")]
        .map((n) => n.textContent)
        .join(" "),
    ),
  ]);
  let saved = null;
  function syncToggle() {
    toggle.textContent = all("details:not([hidden])").every((d) => d.open)
      ? "Alles zuklappen"
      : "Alles aufklappen";
  }
  function filter() {
    const words = clean(q.value.trim()).split(/\s+/).filter(Boolean);
    if (words.length && !saved) saved = new Set(all("details[open]"));
    for (const [t, value] of indexed) {
      t.hidden = !words.every((w) => value.includes(w));
      t.open = words.length ? !t.hidden : !!saved?.has(t);
    }
    for (const g of groups) {
      g.parentElement.hidden = g.hidden = !g.querySelector("details:not([hidden])");
      g.open = words.length ? !g.hidden : !!saved?.has(g);
    }
    if (!words.length) saved = null;
    const count = topics.filter((t) => !t.hidden).length;
    $("#info").textContent = words.length
      ? count
        ? count + " von " + topics.length + " Abschnitten"
        : "Keine Treffer. Versuche ein kürzeres Wort."
      : groups.length + " Kapitel · " + topics.length + " Abschnitte";
    toggle.hidden = !count;
    syncToggle();
  }
  q.oninput = filter;
  filter();
  root.addEventListener("toggle", syncToggle, true);
  toggle.onclick = () => {
    const visible = all("details:not([hidden])");
    const open = visible.some((d) => !d.open);
    visible.forEach((t) => (t.open = open));
    syncToggle();
  };
}
