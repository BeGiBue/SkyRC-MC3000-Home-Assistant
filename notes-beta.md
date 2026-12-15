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
