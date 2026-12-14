# Bedienprüfungen für den MC3000

Im Stammverzeichnis des Projekts mit Python 3.12 in einer isolierten Testumgebung ausführen.

```sh
python -m pip install playwright
python -m playwright install --with-deps chromium webkit
python tools/browser/check_bulk.py
python tools/browser/check_forms.py
python tools/browser/matrix.py
bash tools/browser/check_release.sh
```

Die Tests verwenden simulierte Antworten und senden keine Aufträge an einen Lader. Die Gerätematrix lädt ausschließlich lokale Dateien. Die beiden Einzeltests decken die ursprünglichen Fehler bei 360 und 1280 Pixeln sowie Smartphone und Desktop ab. Die Matrix prüft die Karte im Hochformat auf TouchKio und iPhone 12 mini. Auf iPhone 16 Pro, iPad Pro M4 13″ quer, Smartphone und Desktop kommt das vollständige Panel hinzu.

WebKit simuliert die Bildschirmmaße und Touchbedienung. Tatsächliche Bildschirmtastatur, Bildschirmränder, Home-Assistant-App, Themes und Bluetooth sind separat auf Hardware zu prüfen. Der Speichertest vergleicht den belegten JavaScript-Speicher in Chromium nach zwei Serien mit je sechs Ansichtswechseln und Speicherbereinigung. Der Toleranzwert von 4 MiB dient als Warnschwelle für auffälliges Wachstum. Er ist kein RAM-Budget für den Raspberry Pi.

Bei einem Fehler speichert die Matrix ein Bildschirmfoto der Simulation. Im privaten Projekt bewahrt GitHub es sieben Tage auf. Der Probelauf zum Release erzeugt einen absichtlichen Testfehler und verwendet ausschließlich temporäre Dateien als Ersatz für Tag und Veröffentlichung. Er prüft die letzte Sperre vor dem Veröffentlichungsbefehl. Die Freigabe durch den Projektinhaber bleibt erforderlich.
