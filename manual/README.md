# Anleitung pflegen

Bearbeite die Texte parallel in de.json und en.json. Die Kürzel c01 und s001 bezeichnen ein Kapitel und einen Abschnitt. Behalte vorhandene IDs bei, auch wenn sich Titel oder Reihenfolge ändern. Jeder Abschnitt enthält Kapitel-ID, Titel, Absätze und eine optionale Bild-ID. Unter art stehen Alternativtexte und Bildbeschriftungen. Die SVG-Vorlagen in art verwenden nummerierte Platzhalter.

Der Befehl `python scripts/build_manual.py` erzeugt die Anleitung in docs und das Modul für den Reiter im Panel. Mit `python scripts/build_manual.py --check` prüfst du den Stand. Nimm die erzeugten Dateien in denselben Änderungsvorschlag auf. Home Assistant erzeugt keine Dateien.

Für eine weitere Sprache die deutsche Quelle mit denselben IDs vollständig übersetzen, etwa als fr.json. Die Bildvorlagen bleiben gemeinsam. Die Sprache von Home Assistant bestimmt die Anzeige. Fehlt eine Übersetzung, öffnet sich die deutsche Anleitung. Das Panel lädt beim Öffnen nur die gewählte Sprachfassung.
