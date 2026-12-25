# SkyRC MC3000 · Bedienungsanleitung · 2.0.0b5

[Zur Projektübersicht](../README.md)

## Inhalt

1. [Erste Schritte](#c01) · Vom Einrichten bis zum ersten Start
1. [Lader](#c02) · Schächte, Programmwahl, Messwerte und Ladeende
1. [Akkus](#c03) · Nummern, Serien, Gesundheitswerte und Verlauf
1. [Akkutypen](#c04) · Kürzel, Akkuchemie, Grenzwerte und eigene Programme
1. [Programme & Regeln](#c05) · Standardprogramme, Programmwahl, Zeitlimit und Innenwiderstand
1. [Erinnerungen](#c06) · Fälligkeiten, offene Hinweise und Wiederholung
1. [Einstellungen](#c07) · Chemien, Nachrichten, Signaltöne, Steckdose und Export
1. [Dashboard-Karte](#c08) · Karte hinzufügen, Ansicht und automatische Rückkehr
1. [Häufige Fragen und Probleme](#c09) · Verbindung, Programmwahl, Messwerte und Nachrichten

<a name="kapitel-1"></a>
<a name="c01"></a>

## Erste Schritte

Vom Einrichten bis zum ersten Start

<a name="s054"></a>

### Sicher laden

Lege nur wiederaufladbare Akkus ein. Normale Batterien können beim Laden auslaufen oder platzen. Lade auf einer nicht brennbaren Unterlage und bleib in der Nähe. Lade keine Akkus mit Beulen, Rost, ausgelaufener Flüssigkeit oder beschädigter Hülle. Wird ein Akku ungewöhnlich heiß, riecht oder bläht sich auf, trenne den Strom, solange das gefahrlos möglich ist.

Prüfe vor jedem Start, ob Akkunummer und Aufdruck zusammenpassen. Mit der falschen Akkuchemie kann ein Akku überladen werden und in Brand geraten. Die Spannung allein unterscheidet die Chemien nicht sicher.

Tiefentladene Lithium-Akkus startet die Integration nicht. Unter ihrer Mindestspannung können sie innen beschädigt sein und beim Laden gefährlich werden. Gib solche Akkus im Zweifel bei einer Batteriesammelstelle ab.

Die Integration prüft Grenzwerte und überwacht den Vorgang über Bluetooth. Fällt Home Assistant oder die Verbindung aus, arbeitet nur noch die Abschaltung des Ladegeräts selbst. Zeigt die Karte keine Verbindung, prüfe den Zustand am Gerät.

<a name="s002"></a>

### Verbindung herstellen

Schalte den MC3000 ein und schließe die SkyRC-App. Der Lader lässt nur eine Bluetooth-Verbindung zu. Öffne in Home Assistant „Einstellungen → Geräte & Dienste“ und bestätige den gefundenen Lader. Falls er fehlt, wähle „Integration hinzufügen“ und suche nach SkyRC MC3000.

Du brauchst Home Assistant ab 2025.6 und Bluetooth in Reichweite. Ein ESPHome-Proxy muss aktive Verbindungen unterstützen. Öffne danach „SkyRC Ladegerät“ in der Seitenleiste. Ist Home Assistant nicht auf Deutsch eingestellt, heißt der Eintrag „SkyRC Charger“.

Karte und Panel folgen der Sprache deines Benutzerkontos in Home Assistant. Handy-Nachrichten, Meldungen unter Benachrichtigungen und der Name in der Seitenleiste folgen der Sprache des Systems. Verfügbar sind Deutsch, Englisch, Spanisch, Französisch, Italienisch und Ukrainisch, alle anderen Sprachen zeigen Englisch. Diese Anleitung gibt es auf Deutsch und Englisch.

<a name="s003"></a>

### Mehrere Ladegeräte oder ein neues Gerät

Mehrere Ladegeräte sind eine Betafunktion. Sie ist nur mit simulierten Geräten geprüft. Schreib uns auf GitHub, wie es bei dir läuft.

Ein weiteres Ladegerät fügst du unter „Einstellungen → Geräte & Dienste“ hinzu und gibst ihm dabei einen Namen. Oben in den Tabs „Lader“ und „Einstellungen“ wechselst du dann zwischen den Geräten. Der Umschalter zeigt auch, wo gerade Schächte laufen und wo es eine Fehlermeldung gibt.

Akkus, Verlauf, Akkutypen, Programme, Regeln, Erinnerungen und Empfänger gelten für alle Ladegeräte. Name, smarte Steckdose und Geräteeinstellungen gehören zum einzelnen Gerät. Läuft ein Akku schon in einem Ladegerät, lässt er sich im anderen nicht starten. Das gilt auch, wenn das erste Gerät gerade nicht erreichbar oder in Home Assistant deaktiviert ist, denn es lädt dann selbst weiter. Verbinde oder aktiviere es wieder, dann beendet die Integration den Vorgang. Nur wenn das Gerät dauerhaft ausfällt, lösche seinen Eintrag. Danach ist der Akku frei. Die Akkudaten bleiben, die Zuordnung der Steckdose und offene Meldungen dieses Geräts gehen verloren. Nachrichten nennen das Ladegerät im Titel. In den Diensten „Laden starten“ und „Stoppen“ musst du bei mehreren Geräten eines auswählen.

Waren weitere Einträge bisher pausiert, starten sie nach dem Update. Ihre Akkus kommen in die gemeinsame Liste. Bei doppelten Nummern gilt der Eintrag, den du zuerst eingerichtet hast. Den anderen Akku legt die Integration beiseite, der Tab „Akkus“ weist darauf hin.

Für einen Gerätetausch beende alle Vorgänge und gib beim Eintrag unter „Neu konfigurieren“ die Bluetooth-Adresse des neuen MC3000 ein. Akkus und Verlauf bleiben erhalten, auch wenn du ein Ladegerät löschst.

<a name="s004"></a>

### Vier Akkus einrichten

Aktiviere unter „Einstellungen → Akkuchemien“ die passende Chemie und speichere. Prüfe unter „Akkutypen“, ob dein Modell schon vorhanden ist. Fehlt es, wähle „Typ hinzufügen“, trage die Daten des Herstellers ein und speichere.

Beispiel mit dem Kürzel AA. Wähle unter „Akkus → Serie anlegen“ den Typ AA, die Anzahl 4 und als erste Nummer 1. Prüfe die Vorschau, tippe auf „Anlegen“ und beschrifte die Akkus mit AA01 bis AA04.

![Vier Akkus einrichten](assets/anleitung-serie.svg)

<a name="s005"></a>

### Ersten Ladevorgang starten

Wähle unter „Einstellungen → Benachrichtigungen“ das Handy für Fertigmeldungen und Fehler. Speichere die Auswahl. Lege AA01 ein und wähle unter „Lader“ den passenden Schacht.

Tippe auf „Akkunummern eingeben“, wähle AA und gib 01 ein. Wähle das gewünschte Programm. Gleiche Schacht, Akku und Werte mit der Zusammenfassung ab, bevor du auf „Starten“ tippst. Lade nur unter Aufsicht.

![Ersten Ladevorgang starten](assets/anleitung-slots.svg)

<a name="s001"></a>

### Diagnose herunterladen

Öffne unter „Einstellungen → Geräte & Dienste“ den Eintrag SkyRC MC3000 und wähle im Menü „Diagnose herunterladen“. Die Datei enthält, soweit verfügbar, Firmware, Hardware, Verbindungsstatus und die letzte gemeldete Signalstärke in dBm mit Uhrzeit. Während der Verbindung sendet das Ladegerät kein Signal zum Messen, dann gilt der Wert von kurz davor. Der Empfänger (lokal oder Proxy) bezieht sich auf das zuletzt empfangene Bluetooth-Signal. Der tatsächliche Verbindungsweg kann abweichen. Zeitpunkte in UTC, Abbrüche und bis zu zehn aktuelle Fehler der Statusabfrage und des Laders gelten seit dem letzten Laden der Integration. Startet ein Programm nicht, steht dort auch der letzte Fehlversuch mit Schacht, Akkuchemie, gesendeten Programmwerten, den Bestätigungen des Laders und seinen Messwerten davor und danach. Dieselben Angaben stehen dort für den letzten erfolgreichen Start. Namen, Adressen, Notizen und Akkunummern werden vom Integrationsbericht ausgelassen. Prüfe die gesamte Datei vor der Weitergabe.

<a name="kapitel-2"></a>
<a name="c02"></a>

## Lader

Schächte, Programmwahl, Messwerte und Ladeende

<a name="s006"></a>

### Schächte auswählen

Unter „Für“ wählst du einen oder mehrere freie Schächte mit eingelegtem Akku. „Alle“ markiert die verfügbaren Schächte. Im Bild sind 1 und 3 ausgewählt. Die Nummern bezeichnen die Position im Lader, unabhängig von der Akkunummer. Auf schmalen Anzeigen wie Handy oder Wanddisplay zeigen Schächte ohne laufenden Vorgang nur Nummer, Spannung und Zustand. Fertige Schächte und Schächte mit Fehler behalten alle Angaben.

Tippe auf einen belegten Schacht in der Übersicht, um seine Details zu lesen. Die Schachtauswahl für neue Vorgänge findest du separat unter „Für“.

![Ersten Ladevorgang starten](assets/anleitung-slots.svg)

<a name="s007"></a>

### Mit oder ohne Nummer laden

Bei „Akkunummern eingeben“ führt dich die Karte der Reihe nach durch die gewählten Schächte. Prüfe jeweils die angezeigte Schachtnummer, wähle das Kürzel und bestätige die Ziffern des Aufklebers. Auf schmalen Anzeigen werden die Schachtkacheln bis zum Start oder Abbruch zu einer Leiste mit Nummer und Spannung. So bleibt mehr Platz für Kürzel und Ziffern.

Bei „Ohne Nummer laden“ wählst du den Akkutyp. Die Integration kann den Vorgang dann keinem einzelnen Akku zuordnen. In dessen Verlauf und Teststatistik erscheint er daher nicht. Abgeschlossene Vorgänge ohne Nummer zählt die Statistik „Vorgänge ohne Nummer“ unter „Einstellungen“ je Programm. Dort lässt sie sich nach einer Rückfrage zurücksetzen.

![Mit oder ohne Nummer laden](assets/anleitung-code.svg)

<a name="s008"></a>

### Warum ein Programm vorgeschlagen wird

Bei einem noch nie getesteten Akku, einem fälligen Test oder einer erreichten Ladungsgrenze schlägt die Karte einen Kapazitätstest vor. Bei mehreren Schächten erscheint dieser Vorschlag nur, wenn er für alle ausgewählten Akkus gilt. Sonst bevorzugt die Karte „Schonend laden“, sofern verfügbar.

Du entscheidest, welches gemeinsame Programm du startest. Für verschiedene Programme startest du die Schächte getrennt.

<a name="s009"></a>

### Programme und Startprüfung

„Schonend laden“, „Normal laden“ und „Schnell laden“ verwenden unterschiedliche Stromregeln. „Kapazitätstest“ lädt, entlädt und lädt erneut. „Lagerspannung“ bringt unterstützte Akkus auf die eingestellte Zielspannung. Direkt sichtbar sind die drei Ladeprogramme und der Kapazitätstest. „Lagerspannung“, „Entladen“, „Zyklus“ und „Break-in“ liegen zunächst hinter „•••“. Tippe darauf, um sie einzublenden. Reihenfolge und Auswahl stellst du je Akkuchemie unter „Programme & Regeln → Programmwahl“ ein. Ein vorgeschlagenes Programm ist markiert.

Lies vor dem Start jede Schachtzeile. Bei „Wird nicht gestartet“ steht der Grund direkt daneben. „Starten“ kann für andere Schächte weiterhin aktiv sein. Bei einer unpassenden Spannung prüfe zuerst Nummer, Zuordnung und Akku. Die Spannungsprüfung kann die Chemie nicht eindeutig erkennen.

<a name="s010"></a>

### Messwerte und Diagramme

In der Schachtansicht siehst du je nach Zustand Spannung, Strom, geladene oder entladene Menge, Temperatur, Innenwiderstand und Laufzeit. Ein fehlender Wert ist keine Nullmessung. Bei veralteten Daten wartet die Karte auf neue Werte.

Im Diagramm liest du die Spannung über die Zeit ab. Mit „Menge“ oder „Strom“ wechselst du die zweite Skala zwischen mAh und A. In der breiten Panelansicht stehen die Kurven neben den Schächten.

![Messwerte und Diagramme](assets/anleitung-curve.svg)

<a name="s011"></a>

### Was „ca.“ und „spätestens“ bedeuten

Für Li-Ion 4,2 V schätzt die Integration den Ladezustand aus der Spannung und berücksichtigt die Schlussphase des Ladens. „ca.“ kann sich während des Vorgangs ändern.

Bei NiMH mit Akkunummer zeigt die Karte nach einigen Minuten zusätzlich „Ca.“ an, wenn mindestens drei vergleichbare Ladekurven desselben Akkutyps zum aktuellen Spannungsverlauf passen. Diese Zeit erscheint erst ab höchstens 30 Minuten geschätzter Restzeit, weil frühere Schätzungen bei unbekannter Anfangsladung oft zu früh liegen. Vorher siehst du nur die späteste Zeit. Passt der Spannungsverlauf vorübergehend nicht eindeutig, verschwindet „Ca.“ und kommt mit der nächsten passenden Schätzung wieder. Auch die letzte Ladung nach dem Entladen beim Kapazitätstest zählt als Vergleichskurve. Während dieser letzten Ladung rechnet die Integration mit der gerade gemessenen Kapazität und zeigt „Ca.“ schon nach einigen Minuten, sobald drei Tests desselben Akkutyps mit ähnlichem Ladestrom vorliegen. Ab drei eigenen passenden Kurven fließen die Erfahrungen mit diesem Akku stärker ein, ab fünf haben sie Vorrang. Neuere Messungen zählen mehr.

Bei zu großer Streuung, ohne Akkunummer oder während der ersten Phasen eines Kapazitätstests bleibt es bei der bisherigen Zeitangabe. Der Home-Assistant-Sensor für das Ladeende zeigt bei NiMH weiterhin den spätesten berechneten Zeitpunkt. Die Schätzung steuert den Lader nicht.

Bei NiMH ist die Anfangsladung unbekannt. „Spätestens“, in der Schachtübersicht kurz „bis“, orientiert sich an der Kapazitätsgrenze. Ein teilweise geladener Akku kann deutlich früher fertig sein. Diese Prognose ist unabhängig vom Sicherheitszeitlimit.

<a name="s012"></a>

### Stoppen und Meldungen bestätigen

Sind auf dem Handy die Details eines Schachts geöffnet, schließe sie zuerst. Wähle in der Karte oder im Tab „Lader“ die Nummer eines laufenden oder pausierten Schachts. Damit wechselst du zur Stopp-Auswahl. Tippe auf weitere Nummern oder „Alle“. Wenn nur laufende Schächte verfügbar sind, kannst du direkt „Alle“ wählen. Tippe unten auf „Stopp“, prüfe die Schachtnummern und bestätige. Mit „Abbrechen“ laufen die Vorgänge weiter. Prüfe anschließend den Schachtstatus am Gerät. Ist das Ladegerät gerade nicht erreichbar, merkt sich die Integration den Stopp und wiederholt ihn, sobald die Verbindung wieder steht. Bis dahin steht im Schacht „Stopp vorgemerkt“, danach bestätigt eine Meldung den Stopp. Der Vorgang gilt dann als gestoppt, auch wenn er inzwischen fertig war. Ladung oder Test zählen in diesem Fall nicht. Das gilt nur für Vorgänge, die du in Home Assistant gestartet hast. Starte in dieser Zeit nichts direkt am Ladegerät, der Stopp würde auch das beenden. Muss es sofort sein, stoppe am Gerät. „Abbrechen“ in der Startvorschau verwirft lediglich die geplante Aktion.

Fehlermeldungen bleiben in der Karte sichtbar, bis du sie bestätigst. Das Bestätigen schließt die Meldung. Prüfe die Ursache vor dem nächsten Start. Fehlermeldungen erscheinen auch unter Benachrichtigungen in Home Assistant und als Nachricht auf dem Handy. Bestätigst du sie an einer Stelle, verschwinden sie auch an den anderen. Eine weggewischte Handy-Nachricht bestätigt die Meldung nur auf Android, das iPhone meldet das Wegwischen nicht. Tippst du in der Nachricht auf „Ladegerät ausschalten“, gilt sie auch auf dem iPhone als bestätigt. Nachrichten an Gruppen von Benachrichtigungsdiensten und Nachrichten aus Versionen vor 2.0 verschwinden beim Bestätigen nicht von selbst. Eine alte Nachricht wegzuwischen, bestätigt die Meldung auch auf Android nicht.

Fertigmeldungen erscheinen unter Benachrichtigungen nur, wenn du im Panel unter „Einstellungen“ bei den Benachrichtigungen den Dienst „persistent_notification“ als Empfänger einträgst. Schließt du ihren Banner in der Karte oder im Panel mit „×“, verschwindet die Meldung auch dort und auf den Handys. Löschst du sie unter Benachrichtigungen oder wischst sie auf Android weg, schließt sich auch der Banner. Fällt der Banner von selbst weg, etwa nach einem Neustart von Home Assistant oder wenn mehr als zehn Meldungen anstehen, bleibt die Nachricht auf den Handys stehen. Unter Benachrichtigungen bleibt sie bis zum nächsten Neustart. Nachrichten an Gruppen und aus Versionen vor 2.0 verschwinden nicht von selbst.

<a name="kapitel-3"></a>
<a name="c03"></a>

## Akkus

Nummern, Serien, Gesundheitswerte und Verlauf

<a name="s013"></a>

### Nummer auf dem Aufkleber lesen

Bei EneAA07 ist EneAA das Kürzel und 07 die laufende Nummer. Endet das Kürzel mit einer Ziffer, setzt die Integration einen Bindestrich vor die Nummer. Aus LaddaAA2450 und 7 wird LaddaAA2450-07.

Nimm die Nummer aus der Vorschau für den Aufkleber. So bleibt der Verlauf auch dann eindeutig, wenn du den Akku in einem anderen Schacht lädst.

![Mit oder ohne Nummer laden](assets/anleitung-code.svg)

<a name="s014"></a>

### Einzelnen Akku oder Serie anlegen

Für „Akku anlegen“ brauchst du Typ und Nummer. Prüfe die vorbelegte Nennkapazität und ergänze bei Bedarf eine Notiz, etwa das Kaufdatum. Bei „Serie anlegen“ gibst du zusätzlich die Anzahl an.

Die erste Nummer gehört zur Serie. Vier Akkus ab 7 ergeben 07 bis 10. Nummern reichen von 01 bis 99. Prüfe den Bereich auf bereits vergebene Nummern und bestätige mit „Anlegen“.

![Vier Akkus einrichten](assets/anleitung-serie.svg)

<a name="s015"></a>

### Akkus gruppieren, sortieren und löschen

Im Tab „Akkus“ siehst du beim ersten Öffnen alle Akkutypen aufgeklappt. Tippe auf den Namen, um eine Gruppe zu schließen oder wieder zu öffnen. „Alle öffnen“ und „Alle schließen“ gelten für alle angezeigten Gruppen. Home Assistant merkt sich die Ansicht und die geschlossenen Gruppen für dein Benutzerkonto.

Neben jedem Typ steht die Anzahl seiner Akkus. Die fünf Zähler zeigen von links nach rechts Grün (unauffällig), Gelb (eingeschränkt verwendbar), Orange (Nachprüfung empfohlen), Rot (Ausmustern empfohlen) und Grau (Bewertung noch nicht möglich). Die Zahlen bleiben bei geschlossener Gruppe sichtbar.

Suche und Filter berücksichtigen auch geschlossene Gruppen. Passende Gruppen öffnen sich und die Zähler zeigen nur die Treffer. Solange du filterst, gilt das Auf- und Zuklappen bis zur nächsten Filteränderung. Wenn du alle Filter zurücksetzt, siehst du wieder die gespeicherten Gruppen.

„Kapazitätsvorschlag“ unter der Akkunummer zeigt den vorgeschlagenen Wert für die Stromberechnung. Öffne den Akku, um den Vorschlag anzunehmen oder abzulehnen. Die Nennkapazität für die Gesundheitsbewertung bleibt gleich.

Die Sortierung gilt innerhalb jedes Akkutyps. Tippe auf „Gesamtliste“, um alle Akkus zusammen zu sortieren. Mit „Nach Akkutyp gruppieren“ kehrst du zu den Gruppen zurück. Öffne einen Akku für die Details. Unter der Akkunummer erscheint gegebenenfalls ein Änderungsvorschlag. Danach folgen Verlauf, Gesundheitseinschätzung und Einstellwerte. Beide Kapazitätsfelder findest du unter „Einstellwerte“. Beim Speichern bleibt die Ansicht an deiner Stelle. Die Bestätigung erscheint unter den Tabs. Mit „Zurück“ gelangst du an die bisherige Stelle in der Liste.

Unter „Sortieren nach“ stehen acht Kriterien zur Wahl. Die Liste beginnt mit der Akkunummer in aufsteigender Reihenfolge. Die Pfeiltaste neben dem Auswahlfeld kehrt die Reihenfolge um. Home Assistant merkt sich beides für dein Benutzerkonto. Auf einem anderen Gerät siehst du die Auswahl beim nächsten Öffnen des Tabs.

Du kannst auch nach Akkutyp, Gesundheitszustand, Innenwiderstand, gemessener Kapazität, Anteil an der Nennkapazität, Ladezyklen oder letzter Verwendung sortieren. Beim Gesundheitszustand siehst du aufsteigend zuerst Akkus mit der Empfehlung „Ausmustern“, dann „Nachprüfung“, „Eingeschränkt verwendbar“ und „Unauffällig“. Akkus ohne Bewertung bleiben am Ende.

Für „Gemessene Kapazität“ zählt der letzte Test nur bei direkter Messung. Die Prozentansicht berücksichtigt auch gekennzeichnete Schätzungen. Als letzte Verwendung zählt das Ende des letzten Vorgangs, auch nach Stopp, Fehler oder Abbruch. Fehlt der Abschluss, zählt der letzte bekannte Ladezeitpunkt. Fehlende Werte stehen immer am Ende. Bei Gleichstand entscheidet die Akkunummer.

„Alle sichtbaren Akkus auswählen“ erfasst nur eingeblendete Zeilen. Beim Filtern und Einklappen bleiben bestehende Markierungen erhalten. Prüfe vor dem Löschen beide Listen. Auch ausgeblendete markierte Akkus verlieren dauerhaft alle Messwerte, Testergebnisse und den Verlauf. „Abbrechen“ behält die Auswahl. „Auswahl aufheben“ entfernt alle Markierungen.

Wechselst du den Tab, obwohl Änderungen noch nicht gespeichert sind, fragt das Panel nach. Dasselbe gilt für „← Zurück“ in den Akkudetails. Mit „Hier bleiben“ behältst du deine Eingaben. „Abbrechen“ unter den Feldern verwirft sie ohne Rückfrage.

<a name="s016"></a>

### Nennkapazität und Berechnungskapazität

Die Nennkapazität laut Hersteller bleibt der Bezug für die Gesundheit. Die Kapazität für die Berechnung bestimmt unter anderem die aus C-Raten abgeleiteten Ströme.

Liegt der letzte Test unter 90 % der Berechnungskapazität, bietet die Detailansicht eine Anpassung an. Beispiel mit 2000 mAh und einem Testergebnis von 1740 mAh. Die Schwelle liegt bei 1800 mAh. Der Vorschlag wird auf 1750 mAh gerundet. Bei genau 1800 mAh erscheint er nicht.

Wähle „Anpassen“, prüfe die Vorschau und speichere. „Nein“ merkt sich deine Entscheidung sofort für diesen Akku und diesen Test. Beide Kapazitätswerte bleiben unverändert. Nach einem neuen Test kann die Meldung wieder erscheinen. Die Programme des Akkutyps rechnen danach mit der neuen Kapazität.

Nach einer Verbindungsunterbrechung gleicht das Panel die Akkudetails erneut ab. Hast du dasselbe Feld inzwischen auf zwei Geräten unterschiedlich geändert, bleibt „Speichern“ gesperrt. Kopiere deine Eingaben, öffne den Akku erneut und prüfe die aktuellen Werte.

<a name="s017"></a>

### Gesundheit und schwache Akkus

Öffne unter „Akkus“ die Legende „Symbole und Status erklären“. Der Balken zeigt die Kapazität im Verhältnis zum Nennwert. Türkis bedeutet, dass keine Warnregel ausgelöst hat. Orange steht für „schwach“. „Schacht“ zeigt einen laufenden Vorgang, „jetzt“ eine fällige Pflege. IR steht für Innenwiderstand in Milliohm (mΩ), „Lad.“ für Ladungen.

„Kapazitätsvorschlag“ erscheint unter der Akkunummer, wenn der letzte Test weniger als 90 % der Berechnungskapazität ergab. Bei 2.693 mAh von 3.000 mAh Nennkapazität stehen in den Details 89,8 %. Auch wenn du die Berechnungskapazität auf 2.700 mAh änderst, bleiben die 89,8 % erhalten. Für die Warnschwelle zählt der auf ganze Prozent gerundete Wert, hier 90 %.

„ok“ bedeutet nur, dass keine Warnregel ausgelöst hat. Auch bei guter Kapazität kann der Innenwiderstand auffallen. Dann kann unter Last die Spannung einbrechen oder der Akku warm werden. Prüfe Kontakte, Temperatur und Ladezustand. Ein einzelner Ausreißer rechtfertigt keine Ausmusterung.

Öffne einen Akku für die Einschätzung. Grau bedeutet, dass Daten fehlen oder nur eine Schätzung vorliegt. Grün steht für einen unauffälligen direkten Test mit auswertbarem IR-Vergleich. Beides ist keine Sicherheitsfreigabe. Bei RAM gibt es keinen Kapazitätstest.

Orange empfiehlt eine Nachprüfung, etwa bei einem einzelnen niedrigen Test, einer niedrigen Schätzung oder auffälligem IR. Gelb bedeutet eingeschränkte Verwendung. Zwei aufeinanderfolgende vergleichbare Entladetests liegen unter der Grenze. Die Laufzeit ist kürzer. Prüfe bei fehlendem IR-Vergleich zuerst die Belastbarkeit.

Rot empfiehlt das Ausmustern. Zusätzlich zu den beiden niedrigen Tests muss eine IR-Warnregel mit mindestens zwei auffälligen Messwerten erfüllt sein. Nimm den Akku aus dem regulären Einsatz und gib ihn an einer Batteriesammelstelle ab. Die Integration löscht keine Akkus automatisch.

Bei Beschädigung, Aufblähen, Auslaufen oder ungewöhnlicher Hitze den Akku weder verwenden noch laden oder testen. Kontaktiere vor dem Transport die Rücknahmestelle. Akkus gehören nie in den Hausmüll.

Neue Tests speichern die eingestellten Ströme, Spannungsgrenzen, Pausen und die erste verfügbare Temperatur beim Entladen. Vergleiche bei ähnlicher Temperatur. Für Ladestrom, Entladestrom und Ladeschlussstrom sind jeweils bis zu 10 % Unterschied bezogen auf den höheren Strom zulässig. Geänderte Programmarten, Spannungsgrenzen, Pausen, Temperaturgrenzen oder Regeln für die Zeit- und Kapazitätsabschaltung verhindern die gemeinsame Bestätigung. Bei älteren Messungen ohne vollständige Angaben setzt die Integration dasselbe Programm voraus. Schätzungen zählen nie als Bestätigung.

![Gesundheit und schwache Akkus](assets/anleitung-health.svg)

<a name="s018"></a>

### Verlauf, Zyklen und Energie

Die Übersicht zeigt die Zyklenzahl und die nächste Fälligkeit. Öffne einen Akku und tippe im Verlauf auf einen Messpunkt. Mit den Pfeilen wechselst du zwischen den Zeitpunkten. Über die beiden Schaltflächen blendest du die Messreihen einzeln ein und aus. Ein Ladevorgang zählt als Zyklus, wenn er mindestens 20 % der Nennkapazität nachlädt. Bei Zyklus, Break-in und Kapazitätstest zählt jede Ladung nach einer Entladung. Entladen zählt nicht, auch nicht auf Lagerspannung. Für die Fälligkeit des Kapazitätstests gilt dieselbe Grenze von 20 %.

Links liest du die Kapazität in mAh ab. Die gestrichelte Linie zeigt die Nennkapazität. Geschätzte Testergebnisse sind gekennzeichnet. Die orangefarbenen Kreise zeigen den Innenwiderstand in mΩ auf der rechten Skala. Nach drei gültigen Messungen desselben Akkus erscheint der erste Median. Dafür zählt jeweils der mittlere der letzten drei Werte.

Als Datum gilt das Ende des erfolgreichen Vorgangs. Ältere Widerstandswerte ohne eindeutiges Datum bleiben für die Bewertung erhalten. Bei fehlenden Zeitangaben zeigt ein weiteres Diagramm alle Widerstände nach Messfolge. Die Linien in den Diagrammen markieren Referenzen und Grenzwerte. Wähle einen Kapazitätswert aus, um die gespeicherten Testbedingungen zu sehen.

Unter „Letzter beendeter Vorgang“ siehst du das Ergebnis für diesen Akku. Es bleibt sichtbar, bis der nächste Vorgang endet. Auch ein Stopp, ein Abbruch oder ein Fehler ersetzt den bisherigen Eintrag. Der Kapazitätsverlauf bleibt erhalten. „Mit anderen“ bei einem Energiewert bedeutet, dass weitere Schächte gleichzeitig liefen. Die Steckdose misst den gesamten Lader. Addiere solche Werte nicht als getrennte Einzelverbräuche.

<a name="kapitel-4"></a>
<a name="c04"></a>

## Akkutypen

Kürzel, Akkuchemie, Grenzwerte und eigene Programme

<a name="s019"></a>

### Typ hinzufügen

Wähle „Typ hinzufügen“. Vergib eine lesbare Bezeichnung und ein eindeutiges Kürzel mit höchstens zwölf Buchstaben oder Ziffern. Ein gemischtes Kürzel muss mit einem Buchstaben beginnen. Rein numerische Kürzel sind möglich. Leerzeichen, Umlaute und Sonderzeichen sind nicht erlaubt. Passt das Kürzel nicht, steht der Grund direkt unter dem Feld.

Ordne die passende Akkuchemie zu. Für Eneloop und LADDA ist „NiMH (Eneloop-Typ)“ vorgesehen, für herkömmliche NiMH-Akkus „NiMH“. Fehlt eine Option, prüfe die aktivierten Akkuchemien.

![Mit oder ohne Nummer laden](assets/anleitung-code.svg)

<a name="s020"></a>

### Kapazität, maximaler Ladestrom und Testende

Die Kapazität in mAh dient als Startwert für neu angelegte Akkus. Der maximale Ladestrom in mA begrenzt alle Ladestufen. Trage die Vorgabe aus dem Datenblatt ein. Das Gerät begrenzt zusätzlich auf 3000 mA.

„Testende (mV)“ legt die Entladeschlussspannung beim Test fest. Ein leeres Feld übernimmt den Wert der Chemie. Achte auf die Einheit. 1,00 V entsprechen 1000 mV.

<a name="s021"></a>

### Verwendete Typen ändern

Die Spalte „Akkus“ zeigt, wie viele Akkus den Typ verwenden. Solange mindestens einer zugeordnet ist, kannst du die Bezeichnung ändern. Kürzel, Akkuchemie und Löschen sind gesperrt.

Prüfe Änderungen an Stromgrenze und Testende vor dem nächsten Start. „Verwerfen“ nimmt ungespeicherte Eingaben zurück.

<a name="s052"></a>

### Programme eines Akkutyps

Tippe in der Liste der Akkutypen auf „Programme“. Für jede Funktion wählst du „Standardprogramm“, „Eigenes Programm“ oder, sobald es ein eigenes Programm gibt, „Nicht anbieten“.

Ein eigenes Programm übernimmt beim Anlegen die Werte des Standardprogramms. Gib ihm einen Namen und trage die Werte aus dem Datenblatt ein. Ströme stehen in C. Daneben zeigt das Panel, wie viel mA das bei der Kapazität des Typs sind. Bei Lithium-Akkus sendet ein eigenes Programm den eingetragenen Ladeschluss-Strom genau so an den Lader, höchstens aber die Hälfte des Ladestroms. Vorausgefüllt ist, was das Standardprogramm bei der Kapazität des Typs senden würde.

Sobald ein Typ ein eigenes Programm hat, bietet er nur noch seine eigenen und die übernommenen Standardprogramme an. Das Panel nennt die Programme, die dann wegfallen, und bietet „Übrige Standardprogramme übernehmen“ an. Ist der Typ schon bei Akkus im Einsatz, fragt es vor dem Speichern nach. Ohne Kapazitätstest entfallen für diese Akkus Testvorschlag und Test-Erinnerung.

Mit „Als Vorlage für“ nimmst du ein Programm als Grundlage für eine andere Funktion. „Kopieren nach Akkutyp“ überträgt es auf einen anderen Typ derselben Akkuchemie. Ist dort schon etwas festgelegt, fragt das Panel vorher.

Jeder Akku des Typs bekommt diese Programme. Die Ströme rechnet die Integration mit der Kapazität des einzelnen Akkus um. In den Akkudetails zeigt „Programme für diesen Akku“ die Werte, die beim Start gesendet werden. Max. Ladestrom und Testende des Typs bleiben Obergrenze und Untergrenze. Ohne Akkunummer gelten immer die Standardprogramme der Akkuchemie. Fehlt Break-in, nennt der Programmbereich den Grund.

<a name="kapitel-5"></a>
<a name="c05"></a>

## Programme & Regeln

Standardprogramme, Programmwahl, Zeitlimit und Innenwiderstand

<a name="s022"></a>

### Welche Einstellung gilt?

Öffne unter „Programme & Regeln“ die Akkuchemie. Dort stehen die Standardprogramme. Speichern ändert sie für alle Akkus ohne eigenes Programm. Eigene Programme eines Akkutyps bleiben unverändert.

Das Testende eines Akkutyps ist eine feste Grenze. Kein Programm entlädt einen Akku dieses Typs tiefer.

Bis Version 1.5 gab es feste Werte je Akku. Sie werden nicht mehr verwendet. Nach dem Update meldet Home Assistant einmal, wie viele Akkus betroffen sind. Die Werte stehen unter „Akkutypen → Frühere Werte je Akku“, bis du die Liste löschst. Dann verschwindet auch die Meldung in Home Assistant. Wer danach wieder Version 1.5 installiert, verliert diese Liste und die eigenen Programme. Den Rückweg bietet nur das Home-Assistant-Backup von vor dem Update.

<a name="s023"></a>

### Ladestrom aus der C-Rate berechnen

Multipliziere die Berechnungskapazität in mAh mit der C-Rate. Die Integration rundet den Strom auf 50 mA und begrenzt ihn auf mindestens 50 mA sowie höchstens das kleinere Limit aus Typ und Gerät. Das Gerät erlaubt bis zu 3000 mA Ladestrom und 2000 mA Entladestrom.

Beispiel mit NiMH und 2000 mAh. Die Vorgaben 0,5 C, 0,75 C und 1 C ergeben 1000, 1500 und 2000 mA. Bei einer Typgrenze von 1500 mA liefern „Normal“ und „Schnell“ denselben Strom.

Für Li-Ion 4,2 V sind 0,3 C, 0,5 C und 1 C voreingestellt. Prüfe bei abweichenden Werten zuerst die aktive Chemie und die eigenen Programme des Akkutyps.

![Ladestrom aus der C-Rate berechnen](assets/anleitung-rates.svg)

<a name="s024"></a>

### Spannungen und Abschaltung

„Ladeschluss“ und „Entladeschluss“ gelten für die gewählte Chemie. Bei NiMH ist für die Spannungsabnahme ΔV zunächst 0 mV eingestellt. Für Li-Ion 4,2 V liegt das voreingestellte Testende bei 3000 mV, für NiMH bei 1000 mV.

Bei Li-Ion 4,2 V nimmt die Integration als Abschaltstrom den größeren Wert aus der eingestellten Untergrenze und einem Zehntel des Ladestroms, höchstens den halben Ladestrom. Bei 1500 mA und 100 mA Untergrenze ergibt das 150 mA.

„Lagerspannung“ hat eine eigene Zielspannung. Für Li-Ion 4,2 V sind 3800 mV voreingestellt. Das Programm erscheint nur für dafür vorgesehene Chemien.

„Start ab Akkuspannung“ gibt es nur bei NiZn. Liegt ein Akku darunter, startet kein Programm. Voreingestellt sind 1100 mV, möglich sind 500 bis 1500 mV. Richte dich nach dem Datenblatt deiner Akkus.

<a name="s025"></a>

### Kapazitätstest und Pausen

Beim Test lädt der MC3000, entlädt und lädt erneut. Die Entladephase liefert die Testkapazität. Für NiMH nutzt die Integration „Refresh“, für Li-Ion „Cycle“ mit einem Durchlauf.

Die Testregel bestimmt den Entladestrom. Bei 2000 mAh und 0,2 C sind das 400 mA. Die Ladephasen nutzen den schonenden Ladestrom, ein eigenes Programm kann ihn ändern. Die eingestellte Pause gilt zweimal, nach dem ersten Laden und nach dem Entladen. Bei 60 Minuten pro Pause kommen zwei Stunden hinzu.

![Kapazitätstest und Pausen](assets/anleitung-test.svg)

<a name="s026"></a>

### Temperatur und Kapazitätsgrenze

Unter „Allgemein“ stellst du die Temperaturabschaltung zwischen 20 und 50 °C ein. Voreingestellt sind 45 °C. Die Kapazitätsgrenze ergibt sich aus der Berechnungskapazität mal Faktor. Der Faktor reicht von 1,0 bis 1,5. Mit der Vorgabe 1,2 ergeben 2000 mAh eine Grenze von 2400 mAh.

Diese Werte sind Abschaltgrenzen. Für die Gesundheitsanzeige zählt weiterhin das Testergebnis im Verhältnis zur Nennkapazität.

<a name="s027"></a>

### Zeitlimit und die 24-Stunden-Grenze

Für eine Ladung rechnet die Integration mit Kapazität in mAh geteilt durch Strom in mA mal 60 Minuten. Beim Test addiert sie zwei Ladezeiten, eine Entladezeit und beide Pausen. Bei Lagerspannung zählt die längere der beiden Zeiten für Laden und Entladen.

Die erwartete Dauer wird mit dem Zeitfaktor multipliziert. Dann kommen 30 Minuten hinzu. Das Ergebnis wird auf volle Minuten aufgerundet. Beispiel mit 2000 mAh, 1000 mA und Faktor 1,5. Aus 120 Minuten werden 210 Minuten Zeitlimit.

Der Faktor ist von 1,1 bis 3,0 einstellbar. Übersteigt das Ergebnis 1440 Minuten, laufen Kapazitätstest und Zyklus ohne Zeitabschaltung, wie es das Handbuch für lange Zyklen vorsieht. Break-in läuft immer ohne Zeitabschaltung. Bei anderen Programmen gelten höchstens 1440 Minuten. Temperatur- und Kapazitätsgrenzen bleiben aktiv.

<a name="s051"></a>

### Entladen, Zyklus und Break-in

„Entladen“ entlädt einmal mit dem Teststrom bis zum Testende des Akkutyps, ohne eigenes Testende bis zum Entladeschluss der Akkuchemie. Danach ist der Akku leer. Das zählt nicht als Ladung. Lade Lithium-Akkus danach bald wieder, mindestens auf Lagerspannung. Leer gelagert können sie tiefentladen und dauerhaft Schaden nehmen.

„Zyklus“ lädt und entlädt im Wechsel. Unter „Programme & Regeln → Zyklus und Break-in“ wählst du Ablauf und Anzahl der Zyklen von 1 bis 99. Vorgabe ist Laden > Entladen > Laden mit 3 Zyklen. Der Lader setzt das Muster abwechselnd fort, aus 3 Zyklen werden sieben Schritte. Geladen wird mit dem schonenden Strom, entladen mit dem Teststrom. Zwischen den Schritten gilt die Pause des Kapazitätstests. Bei einem Eneloop AA dauert das rund 30 Stunden.

„Break-in“ gibt es für NiMH und NiCd ab 500 mAh Nennkapazität, wenn der max. Ladestrom des Akkutyps mindestens 0,1 C erlaubt. Es folgt der Norm IEC 61951: entladen mit 0,2 C bis 1,0 V, 16 Stunden mit 0,1 C laden, eine Stunde Pause, wieder entladen mit 0,2 C. Die Ströme rechnet die Integration aus der Nennkapazität und lässt sie nicht ändern. In einem eigenen Programm des Akkutyps kannst du den Entladeschluss zwischen 0,9 und 1,1 V einstellen. 1,0 V entspricht der Norm. Der Ablauf dauert 28 Stunden und mehr und endet mit leerem Akku. Alternativ wählst du Laden > Entladen > Laden als Formierladung, die voll endet und 39 Stunden und mehr dauert.

Beide Programme zählen auch als Kapazitätstest. Es gilt die letzte Entladung, die nach einer Ladung im selben Ablauf vollständig mitgelesen wurde. Verpasst Home Assistant das Ende einer Entladung, zählt diese nicht. Bleibt keine sichere Messung übrig, steht das in der Fertigmeldung. Beim Ablauf Entladen > Laden > Entladen zählt also die zweite Entladung. In den Akkudetails steht hinter dem Messwert „Zyklus“ oder „Break-in“. Test und Zyklus bestätigen sich in der Bewertung nicht gegenseitig, weil sich die Abläufe unterscheiden. Vorgänge aus älteren Versionen zählen nicht nachträglich. Die Messkurven von Zyklus und Break-in werden nicht dauerhaft gespeichert.

<a name="s053"></a>

### Programmwahl einstellen

Im Feld jeder Akkuchemie unter „Programme & Regeln“ steht die „Programmwahl“. Mit ↑ und ↓ legst du die Reihenfolge in Karte und Panel fest. Ohne Haken bei „direkt anzeigen“ liegt ein Programm hinter „•••“ und bleibt wählbar. Mindestens eins bleibt direkt sichtbar.

Ein vorgeschlagenes Programm bleibt an seinem Platz und ist farbig markiert. Liegt es hinter „•••“, steht es am Ende der sichtbaren Reihe. Ein eigenes Programm steht an der Stelle seiner Funktion.

<a name="s028"></a>

### Wann gilt ein Akku als schwach?

Ein einziger erfüllter Grund reicht. Für die Kapazität vergleicht die Integration den gerundeten Gesundheitswert mit der Grenze der Chemie. Voreingestellt sind 75 % für NiMH und 80 % für Li-Ion 4,2 V. Genau auf der Grenze löst dieser Vergleich keinen Hinweis aus.

Für den eigenen Innenwiderstand braucht die Integration mindestens sechs gültige Messungen. Sie vergleicht die gerundeten Mediane der ersten und letzten drei Werte. Bei 40 mΩ Ausgangswert und 50 % erlaubtem Anstieg löst erst ein Wert über 60 mΩ den Hinweis aus.

<a name="s029"></a>

### Vergleich mit anderen Akkus desselben Typs

Für den Typvergleich braucht es mindestens drei andere Akkus mit Messwerten. Pro Akku zählt der Median der bis zu drei letzten gültigen Messungen. Aus diesen Werten bildet die Integration erneut den Median.

Beispiel mit 36, 40 und 48 mΩ. Der Typ-Median ist 40 mΩ. Bei 50 % Aufschlag liegt die Grenze bei 60 mΩ. Von 58, 61 und 64 mΩ liegen zwei darüber. Damit ist die Vorgabe „2 der letzten 3“ erfüllt. Du kannst einen bis drei Treffer verlangen.

<a name="kapitel-6"></a>
<a name="c06"></a>

## Erinnerungen

Fälligkeiten, offene Hinweise und Wiederholung

<a name="s030"></a>

### Wann wird ein Test fällig?

Öffne „Einstellungen → Benachrichtigungen“ und klappe unter „Pflege planen“ die Akkuchemie auf. Für Eneloop gilt ein Test nach 20 Ladungen oder 365 Tagen, je nachdem, was zuerst eintritt. Für klassische NiMH und NiCd sind es 10 Ladungen oder 365 Tage. Es zählen nur Ladungen ab 20 % der Nennkapazität.

Für NiZn, Li-Ion, LiHV, LiFePO₄ und Na-Ion sind 365 Tage voreingestellt, für LTO 730 Tage. Für RAM gibt es keinen Kapazitätstest. Die Frist beginnt mit dem letzten Test oder dem Anlegen des Akkus. Sind beide Fristen erreicht, erscheint nur ein Testhinweis.

Für Tests kannst du 30 bis 1825 Tage und bei Nickel-Akkus 1 bis 100 Ladungen wählen. 0 schaltet das jeweilige Intervall aus. Mit „Standardwerte einsetzen“ stellst du die Vorgaben für eine Chemie wieder her. Speichere danach. Die Erinnerungen starten kein Programm.

![Wann wird ein Test fällig?](assets/anleitung-due.svg)

<a name="s031"></a>

### Weitere Hinweise zur Akkupflege

Die Lagerprüfung zählt ab der letzten erfolgreichen Ladung oder dem Anlegen des Akkus. Voreingestellt sind 90 Tage für NiZn und LiHV, 180 Tage für Li-Ion, LiFePO₄, Na-Ion und RAM sowie 365 Tage für LTO. Du kannst 7 bis 730 Tage wählen oder mit 0 abschalten. Prüfe den Zustand nach Datenblatt. Die Frist allein sagt nichts über den tatsächlichen Ladezustand.

Beim Update bleiben frühere Fristen erhalten, die von den alten Vorgaben abweichen. Bei den bisherigen Standardwerten setzt die Integration die neuen Vorgaben je Chemie ein. Prüfe die Werte einmal, wenn du früher bewusst 10 Ladungen, 180 oder 365 Tage gewählt hast.

Der Tab „Erinnerungen“ zeigt auch auffällige Akkus. „Öffnen“ führt zu den Akkudetails. Hinweise zu laufenden Vorgängen pausieren, bis der Schacht fertig ist. Wie viele Vorgänge ohne Akkunummer fertig wurden, zeigt die Statistik „Vorgänge ohne Nummer“ unter „Einstellungen“, je Programm und seit dem letzten Zurücksetzen. Abbrüche und Fehler zählen nicht.

<a name="s032"></a>

### Wann verschwindet eine Erinnerung?

Die Liste wird aus den gespeicherten Daten berechnet. Ein neuer Test setzt den Bezugstermin für die Testfrist, eine neue Ladung den für die Ladefrist. Der Hinweis „Schwach“ bleibt, solange mindestens ein Kriterium zutrifft. Das Öffnen des Akkus quittiert die Fälligkeit nicht.

Offene Hinweise kommen nach sieben Tagen erneut. Bis zu acht Hinweise liest du direkt in der Nachricht. Bei mehr Hinweisen siehst du die Anzahl je Anlass und die Zahl der betroffenen Akkus. Ein Akku kann mehrere Hinweise haben. Die vollständige Liste findest du im Tab „Erinnerungen“.

In der Push-Nachricht der Companion App gelten „Morgen erinnern“ und „7 Tage pausieren“ für alle Empfänger und auch für neue Pflegehinweise. Halte die Nachricht auf dem iPhone gedrückt, um die Tasten zu sehen. Bei anderen Benachrichtigungsdiensten stehen diese Tasten möglicherweise nicht zur Verfügung.

Im Tab „Erinnerungen“ kannst du die gemeinsame Pause starten, um weitere sieben Tage verlängern oder beenden. Am nächsten vorgesehenen Termin kommen nur noch offene Hinweise. Fertig- und Fehlermeldungen bleiben sofort aktiv. Wird Home Assistant während des Termins ausgeschaltet, erfolgt die Prüfung beim nächsten regulären Termin.

Direkt unter einem einzelnen Hinweis verschieben „Morgen erinnern“ und „In 7 Tagen erinnern“ nur diesen Hinweis. Eine gemeinsame Pause hat Vorrang. Ein späterer Einzeltermin bleibt erhalten.

„Löschen“ entfernt einen einzelnen Hinweis, bis sein Anlass neu entsteht. Bei Lagerung und Kapazitätstest beginnt die Frist ab heute neu, als wäre geprüft worden. Ein schwacher Akku meldet sich erst wieder, wenn sich seine Bewertung ändert. Sind alle Hinweise einer Pflege-Nachricht gelöscht oder erledigt, etwa weil der Akku getestet, geladen oder entfernt wurde, verschwindet sie meist innerhalb einer Minute auch auf den Handys und unter Benachrichtigungen. Löschst du dort nur die Nachricht, bleiben die Hinweise im Tab „Erinnerungen“ offen.

<a name="kapitel-7"></a>
<a name="c07"></a>

## Einstellungen

Chemien, Nachrichten, Signaltöne, Steckdose und Export

<a name="s033"></a>

### Akkuchemien ein- und ausblenden

Setze die Häkchen für die verwendeten Chemien und speichere. Die Auswahl steuert die sichtbaren Regeln, die Programmwahl und das Anlegen von Akkus und Typen.

Vorhandene Akkus einer deaktivierten Chemie bleiben in der Liste. Zum Starten musst du die Chemie wieder einschalten. Die gespeicherten Regeln bleiben beim Ausblenden erhalten.

Passt die gemessene Spannung zu mehreren eingeschalteten Chemien, warnt die Karte vor dem Start. Für Akkus mit Nummer kannst du diese Warnung hier abschalten. Tu das nur, wenn du Aufkleber und Nummer immer vergleichst, denn mit der falschen Chemie kann ein Akku überladen werden. Beim Laden ohne Nummer erscheint die Warnung immer.

<a name="s034"></a>

### Benachrichtigungen und Zielseite

Wähle die Empfänger für „Akku fertig“ und Fehler getrennt von den Empfängern für Akkupflege. Fehlt ein Handy, prüfe die Anmeldung der Home-Assistant-App und ob der zugehörige Benachrichtigungsdienst verfügbar ist.

Tippe unter der gewünschten Liste auf „Testnachricht senden“. Der Test geht an die gerade angehakten Empfänger, auch vor dem Speichern. Beim Antippen öffnet die App die zuletzt gespeicherte Zielseite. „Auftrag angenommen“ bestätigt nur die Übergabe an den Dienst. Prüfe den Empfang am Handy. Der Test funktioniert auch während der Pflegepause und ändert keine Fristen.

Unter „Antippen öffnet“ wählst du das Panel oder ein Dashboard. Der Standardpfad für das Panel ist /mc3000. Unter „Pflege planen“ ist 19:00 Uhr in der Zeitzone von Home Assistant voreingestellt. Ändere bei Bedarf die Uhrzeit und speichere. Ohne fällige Hinweise gibt es keine Nachricht.

<a name="s035"></a>

### Geräteeinstellungen und Zurücksetzen

Öffne „Geräteeinstellungen“. Die Integration liest die Werte vom MC3000. Firmware und Hardware kannst du nur ansehen. Temperaturanzeige, Signaltöne, Displaymodus, Bildschirmschoner, Lüftersteuerung und Eingangsspannung kannst du ändern.

Für Display und Lüfter siehst du die Nummern aus dem Gerät. Kläre vor einer Änderung am MC3000, welcher Einstellung die Nummer entspricht. Für Firmware 1.27 sind Displaywerte von 0 bis 5, Lüfterwerte von 0 bis 9 und eine Eingangsspannung von 10.000 bis 13.000 mV dokumentiert. Das sind zulässige Eingaben, keine empfohlenen Einstellungen.

Warte, bis alle vier Schächte inaktiv sind. Das gilt auch für den Schalter der Signaltöne in Home Assistant. Mit „Am Gerät speichern“ überträgst du die Änderungen gemeinsam. Die Integration liest die Werte zur Kontrolle erneut. Falls inzwischen jemand am Lader etwas geändert hat, siehst du die aktuellen Werte und kannst deine Auswahl erneut treffen.

Mit „Vom Gerät lesen“ verwirfst du noch nicht gespeicherte Eingaben für das Gerät. Prüfe bei unklarem Ergebnis zuerst die angezeigten Einstellungen am Lader.

Unter „Zurücksetzen“ findest du Werkseinstellungen und Kalibrierung. Eigene Programme am Lader können beim Werksreset verloren gehen. Ein Zurücksetzen der Kalibrierung kann die Messgenauigkeit verändern. Deine Akkudaten in Home Assistant bleiben erhalten.

Warte, bis alle Schächte inaktiv sind. Lies die Auswirkungen und bestätige mit „Weiter“. Gib innerhalb von zwei Minuten den angezeigten Begriff ein und bestätige den gewählten Reset ein zweites Mal. Abbrechen, Schließen und ein Sprachwechsel beenden den Dialog. Prüfe das Ergebnis direkt am Lader. Bei unklarer Rückmeldung den Befehl nicht auf Verdacht wiederholen.

<a name="s036"></a>

### Smarte Steckdose zuordnen

Suche den Schalter nach Name, Gerät, Bereich oder Entitäts-ID. Leistung und Energie sind optional. Bei genau einem passenden Sensor je Messgröße kann die Integration ihn vorauswählen. Prüfe die Zuordnung und speichere.

In der Laderkarte kannst du die Steckdose schalten und die Messwerte ablesen. Leistung in W ist der momentane Verbrauch. In den Akkudetails siehst du den Verbrauch während des letzten beendeten Vorgangs, sofern die Steckdose ihn gemessen hat.

Mit „Stopp“ beendest du nur die ausgewählten Schächte. Der rote Pilztaster „NOT-AUS“ in der Karte und im Tab „Lader“ betrifft alle Schächte. Erst wenn du am anderen Bildschirmrand „Sofort ausschalten“ wählst, schickt Home Assistant den Ausschaltbefehl an die Steckdose. Die Integration wartet dabei weder auf Bluetooth noch auf das Speichern der Ergebnisse.

Meldet die Steckdose „aus“, zählt ein laufender Vorgang als abgebrochen. Am Taster steht „NOT-AUS AKTIV“. Die Integration sperrt das Einschalten auch nach einem Neustart. Tippe auf den Taster und bestätige „Entriegeln“. Die Steckdose bleibt aus, bis du sie wieder einschaltest.

Fehlt die Rückmeldung, kann der Lader noch laufen. Prüfe die Stromversorgung vor Ort. Mit „ERNEUT AUS“ kannst du die Abschaltung nach Bestätigung wiederholen. Die Sperre gilt nur in dieser Integration. Andere Bedienelemente und Automationen können die Steckdose weiterhin einschalten.

Die Anzeige beruht auf dem Schaltzustand in Home Assistant. Sie beweist keine Spannungsfreiheit. Bei Ausfall von Home Assistant, Netzwerk oder Steckdose kann die Abschaltung scheitern. Die Funktion ersetzt keinen zertifizierten Not-Aus.

Unter „Einstellungen → Smarte Steckdose“ kannst du den Knopf „NOT-AUS“ ausblenden. Das gilt für Karte und Tab „Lader“ zugleich. Zum Abschalten bleibt „Ausschalten“ oben in der Karte. Es fragt nach, solange ein Schacht läuft, und wartet auf das Speichern der Ergebnisse. Der Not-Aus wartet nicht. Ausgeblendet erscheint der Knopf nirgends, bis du ihn wieder einblendest. Meldet die Steckdose keinen Zustand, fehlt auch „Ausschalten“. Trenne den Strom dann vor Ort. Ist der Not-Aus beim Ausblenden ausgelöst, bleibt das Einschalten gesperrt. Blende den Knopf zum Entriegeln wieder ein.

Bei mehreren Ladegeräten braucht jedes eine eigene Steckdose. Eine gemeinsame lässt sich nicht zuordnen, weil das Abschalten nach einem Vorgang auch das andere Gerät träfe.

![Smarte Steckdose zuordnen](assets/anleitung-plug.svg)

<a name="s037"></a>

### Automatisch ausschalten oder anlassen

Aktiviere die Abschaltung und wähle die Wartezeit. Die Vorgabe beträgt zwei Minuten. Erst wenn alle Schächte fertig und ihre Daten gespeichert sind, kann die Abschaltung erfolgen. Das gilt auch nach einem Fehler.

Die Karte nennt den geplanten Ausschaltzeitpunkt. Mit „Anlassen“ hebst du die Abschaltung auf. Läuft noch ein Schacht oder ist das Speichern fehlgeschlagen, bleibt der Lader an.

Bei Fehlern oder Verbindungsabbruch kann die App „Ladegerät ausschalten“ anbieten. Diese Schaltfläche erfordert einen direkten Dienst der Companion-App und erscheint bei Gruppen nicht. Prüfe vor dem Ausschalten alle Schächte.

<a name="s038"></a>

### Messdaten als JSON herunterladen

Unter „Messdaten“ wählst du „Messdaten herunterladen (JSON)“. Pro Akku speichert die Integration bis zu zehn Ladekurven und fünf Testkurven. Eine neue Kurve enthält höchstens 150 Messpunkte. Ist die jeweilige Grenze erreicht, ersetzt die nächste Kurve die älteste derselben Art.

Die Datei enthält die Messkurven, die Kapazitätstests und die Innenwiderstände. Bei älteren Messungen kann das Datum fehlen. Für eine vollständige Sicherung der Akkudaten brauchst du weiterhin ein Home-Assistant-Backup.

Beim Umstieg sichert die Integration den bisherigen Datenstand einmalig. Die Sicherung enthält auch ältere Vorgangseinträge. Sie bleibt erhalten, wenn du später Akkus löschst. Wenn du sie wiederherstellst, fehlen die seitdem erfassten Messungen.

Ab Version 2.0 liegen Akkus, Verlauf und gemeinsame Einstellungen in einem gemeinsamen Speicher. Sie bleiben erhalten, auch wenn du das Ladegerät aus Home Assistant entfernst, und sind beim erneuten Einrichten wieder da. Entferne und richte es dafür mit Version 2.0 oder neuer ein. Die smarte Steckdose und das automatische Ausschalten gehören zum Ladegerät, stelle sie danach neu ein. Möchtest du ganz neu anfangen, lösche die Akkus im Panel.

Lege vor dem Update auf 2.0 ein Backup an. Den Weg findest du in Home Assistant unter „Einstellungen → System → Backups“. Die Dateien der bisherigen Version bleiben beim Umzug unverändert liegen. Gehst du auf eine Version vor 2.0 zurück, siehst du den Stand vom Tag des Umzugs, spätere Ladungen und Tests fehlen dort. Wechsle nur, wenn kein Schacht läuft. Änderst du in der alten Version Akkus, Typen oder Einstellungen oder schließt sie einen Vorgang ab, gelten beim erneuten Update deren Daten. Die mit 2.0 erfassten Ladungen und Tests fehlen dann. Haben sich mehrere Ladegeräte die Akkuliste geteilt, gelten immer die Daten aus 2.0. Meldet Home Assistant, dass die Akkudaten beschädigt sind oder fehlen, spiele ein Backup ein.

<a name="kapitel-8"></a>
<a name="c08"></a>

## Dashboard-Karte

Karte hinzufügen, Ansicht und automatische Rückkehr

<a name="s039"></a>

### Karte einrichten

Öffne dein Dashboard im Bearbeitungsmodus. Wähle „Karte hinzufügen → SkyRC MC3000“. Wähle das Ladegerät, trage den Titel ein und speichere die Karte.

Über die Karte bedienst du die Schächte direkt. Für Akkuliste, Regeln und Einstellungen öffnest du das Seitenleisten-Panel. In der schmalen Ansicht findest du den Verlauf in den Schachtdetails.

Bei mehreren Ladegeräten wählst du im Karteneditor unter „Ladegerät“ das passende aus. Ohne Auswahl zeigt die Karte das zuerst eingerichtete. Für jedes Gerät kannst du eine eigene Karte anlegen. Löschst du dieses Gerät und richtest es neu ein, steht es hinten. Wähle es dann in der Karte aus.

![Ersten Ladevorgang starten](assets/anleitung-slots.svg)

<a name="s040"></a>

### Zurück zur Übersicht nach

Im Karteneditor stellst du die Zeit ohne Berührung in Sekunden ein. 0 schaltet die Rückkehr aus. Möglich sind bis zu 600 Sekunden in Schritten von fünf Sekunden.

Für ein Wanddisplay kannst du 15 Sekunden ausprobieren. Die Rückkehr betrifft die Ansicht. Laufende Programme bleiben aktiv.

<a name="kapitel-9"></a>
<a name="c09"></a>

## Häufige Fragen und Probleme

Verbindung, Programmwahl, Messwerte und Nachrichten

<a name="s041"></a>

### Warum verbindet sich der MC3000 nicht?

Schließe die SkyRC-App auch auf anderen Geräten. Der Lader nimmt nur eine Bluetooth-Verbindung an. Prüfe Stromversorgung, Reichweite und in Home Assistant die Bluetooth-Verfügbarkeit. Bei einem Proxy brauchst du aktive Verbindungen. Ein reiner Empfangsproxy reicht nicht.

<a name="s042"></a>

### Warum kann ich einen Schacht nicht auswählen?

Prüfe am Gerät, ob der Akku erkannt wird und der Schacht frei ist. Wenn „Kein freier Schacht mit Akku“ erscheint, kontrolliere auch, ob noch ein Programm läuft. Die Nummerneingabe braucht eine Verbindung und mindestens einen ausgewählten Schacht.

<a name="s043"></a>

### Warum wird die Akkunummer nicht erkannt?

Suche den Akku in der Liste. Prüfe Kürzel, Bindestrich und laufende Nummer. Ein angelegter Akkutyp allein erzeugt noch keine einzelnen Akkus. Kontrolliere außerdem, ob die zugehörige Chemie eingeschaltet ist.

Nennt der Tab „Akkus“ nicht lesbare Akkus, sind ihre gespeicherten Daten beschädigt oder ihr Akkutyp fehlt. Die Daten bleiben erhalten. Fehlt nur der Typ, lege ihn mit demselben Kürzel und derselben Akkuchemie wieder an und starte Home Assistant neu. Danach sind die Akkus wieder da. Bei einer anderen Akkuchemie bleiben sie zur Sicherheit beiseitegelegt. Ist die frühere Chemie bekannt, nennt der Tab sie. Ist sie nicht mehr lesbar, kommen die Akkus nicht zurück und du musst sie neu anlegen. Lege die Akkus selbst vorher nicht neu an, sonst bleiben die alten Daten beiseitegelegt. Der Tab weist dann darauf hin. Löschst du den neuen Akku und startest Home Assistant neu, kommt der alte zurück.

<a name="s044"></a>

### Warum fehlt ein Programm oder bleibt „Starten“ gesperrt?

Wähle zunächst nur einen Schacht. Bei mehreren Akkus zeigt die Karte die gemeinsamen Programme. Prüfe die aktive Chemie und lies den Grund in der Startvorschau. Bleibt die Spannung unplausibel, brich ab und prüfe die Zuordnung am Gerät.

<a name="s045"></a>

### Warum wird ein Test vorgeschlagen?

Öffne den Akku und prüfe, ob es bereits einen Test gibt. Vergleiche das letzte Testdatum und bei NiMH auch die Ladungen seit dem Test mit deinen Erinnerungsgrenzen. Ein Vorschlag startet kein Programm von selbst.

<a name="s046"></a>

### Warum weicht der Strom ab?

Prüfe in dieser Reihenfolge das Programm des Akkutyps, die Berechnungskapazität, die C-Rate und das Typmaximum. Berücksichtige die Rundung auf 50 mA und die Gerätegrenze. Vergleiche die Startvorschau mit dem Sollwert. Der gemessene Momentanstrom kann je nach Phase abweichen.

<a name="s047"></a>

### Warum ist der Akku trotz guter Kapazität schwach?

Öffne den Akku und lies die Begründung oberhalb der Eingabefelder. Ein Anstieg gegenüber den ersten Messungen oder häufig erhöhte Werte gegenüber anderen Akkus desselben Typs reichen aus. Prüfe beide Grenzwerte unter „Innenwiderstand“.

<a name="s048"></a>

### Warum fehlen Restzeit oder Verlauf?

Prüfe Verbindung und Schachtstatus. Eine Prognose braucht aktuelle Messwerte und Angaben zum laufenden Programm. Öffne den Schacht erneut, sobald neue Daten vorliegen. Für die persönliche Historie muss der Vorgang einer Akkunummer zugeordnet sein.

Antwortet ein einzelner Schacht, dessen Vorgang du in Home Assistant gestartet hast, zwei Minuten lang nicht, erscheint eine Fehlermeldung. Seine Werte sind dann veraltet. Prüfe den Schacht am Gerät.

<a name="s049"></a>

### Warum kommt keine Nachricht?

Nach dem Start steht in der Karte nur dann „Du bekommst eine Nachricht“, wenn ein Empfänger eingerichtet ist. Prüfe die Empfänger für die betreffende Nachrichtenart. Öffne die Companion-App und kontrolliere die Mitteilungsrechte des Handys. Bei wiederholten Pflegehinweisen gilt außerdem die Frist von sieben Tagen.

<a name="s050"></a>

### Warum bleibt die Steckdose an?

Prüfe die Zuordnung des Schalters, die automatische Abschaltung und die Wartezeit. Kontrolliere alle Schächte und achte auf Speicherfehler. Falls „Anlassen“ gewählt wurde, ist der angekündigte Ausschalttermin aufgehoben.
