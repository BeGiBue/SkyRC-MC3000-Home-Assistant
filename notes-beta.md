**Erstelle vor dem Update ein vollständiges Home-Assistant-Backup.** Installiere die Beta zwischen zwei Ladevorgängen.

### Notabschaltung in Karte und Lader

Bei eingerichteter Steckdose öffnet der rote Pilztaster eine Rückfrage. Erst „Sofort ausschalten“ am anderen Bildschirmrand sendet den Ausschaltbefehl an Home Assistant. Die Integration wartet weder auf Bluetooth noch auf das Speichern von Ergebnissen. Die Abschaltung betrifft alle vier Schächte. Für einzelne Schächte verwende „Stopp“.

Meldet die Steckdose „aus“, erfasst die Integration laufende Vorgänge als abgebrochen. „NOT-AUS AKTIV“ sperrt das Einschalten in der Integration auch nach einem Neustart. Bestätige das Entriegeln separat. Die Steckdose bleibt dabei aus.

**Kein zertifizierter Not-Aus.** Home Assistant meldet den Schaltzustand, die Anzeige beweist keine Spannungsfreiheit. Bei fehlender Bestätigung kann der Lader weiterlaufen. Prüfe die Stromversorgung vor Ort. Ein früherer Einschaltbefehl kann verspätet eintreffen. Die Integration versucht dann erneut abzuschalten, solange sie den Befehl noch verfolgt. Nach Abschluss des Einschaltbefehls wartet sie bis zu acht Sekunden auf die Rückmeldung. Bei einem später gemeldeten Wiederanlauf warnt die Karte, ohne erneut abzuschalten. Externe Schalter und Automationen können die Sperre umgehen. Bei Ausfall von Home Assistant oder Netzwerk kann die Abschaltung scheitern.

### Beim Wechsel von einer Version vor 1.5.0b2

Die Integration sichert die bisherigen Akkudaten und Kurven vor der Umstellung. Pro Akku zeigt sie nur den letzten beendeten Vorgang. Auch ein Stopp, Fehler oder Abbruch ersetzt diesen Eintrag. Kapazitätstests, Innenwiderstände und Zähler bleiben erhalten. Die Sicherung bleibt auch nach dem Löschen von Akkus bestehen. Für eine Rückkehr stelle das vollständige Backup von vor dem Update wieder her. Spätere Messungen fehlen in diesem Stand.
