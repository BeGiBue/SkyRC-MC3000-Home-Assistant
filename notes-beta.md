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

**Hinweis zum Stoppen:** Prüfe den Status am Lader. Bei direkt am Gerät gestarteten Vorgängen kann ein schneller Wechsel im selben Schacht zwischen zwei Meldungen unerkannt bleiben. Prüfe beim Gerätetausch die Bluetooth-Adresse sorgfältig. Die Integration prüft das Format, die Erreichbarkeit erst beim Verbindungsaufbau.
