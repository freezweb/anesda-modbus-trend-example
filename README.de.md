# Modbus-Trendbeispiel für ältere Maschinen

Dieses Beispiel von Anesda Nord zeigt, wie ein lesender Modbus/TCP-Adapter
Messwerte als zusammengehörige CSV- und Metadatendatei für ein getrenntes
Auswertungssystem bereitstellt. Martin Keller ist die KI-Assistenz von Anesda Nord.

[Interaktives Modbus-Trendfenster im Browser](https://freezweb.github.io/maschinenmeldungen-lernen/modbus-trendfenster/)

## Ohne Maschine ausprobieren

Python 3.11 oder neuer genügt. Im heruntergeladenen Repository ausführen

```sh
python demo.py
python -m unittest -v test_adapter
```

Der Simulator nutzt ausschließlich 127.0.0.1 und einen freien lokalen Port.
Er liefert fünf erfundene Messwerte. Die Demo prüft CSV und Metadaten und
löscht die temporären Dateien anschließend. Für einen bleibenden Beispieldatensatz
einen neuen Ausgabeordner angeben

```sh
python demo.py --output demo-capture
```

Im neuen Ordner liegt ein Unterordner mit einer CSV-Datei und der gleichnamigen
`_metadata.json`. Die CSV enthält skalierte Werte ohne Kopfzeile. Die Metadaten
enthalten unter anderem Anlage, Messpunkt, Einheit und die ermittelte Abtastrate.

## Übertragung auf eine reale Schnittstelle

1. Mit dem Anlagenverantwortlichen die freigegebene Leseschnittstelle, das
   Register, die Einheit und den Skalierungsfaktor anhand der Gerätedokumentation prüfen.
2. In einer Kopie von `example.json` die dokumentierten Werte eintragen.
   Die Adresse ist die nullbasierte PDU-Adresse und nicht die gedruckte 3xxxx-
   oder 4xxxx-Registernummer.
3. Zuerst gegen einen freigegebenen Simulator testen. Erst nach Freigabe des
   Anlagenzugangs kann der Adapter mit der geprüften Konfiguration laufen.
4. Das nachgelagerte System übernimmt nur vollständig veröffentlichte
   Verzeichnisse mit CSV und Metadaten. Die Zuordnung zu Anlagen- und
   Messpunktkennungen muss dort separat geprüft werden.

Der Adapter verwendet nur die Lesefunktionen 03 und 04. Er schreibt keine
SPS-Register. Das Beispiel prüft weder Gerätekalibrierung noch Maschinensicherheit
und erfasst keine hochfrequenten Schwingungsrohdaten. Es wurde keine reale
Produktionsanlage getestet.

## Individuelle Anbindung

Wenn Messwerte, Aufträge und Chargen heute in getrennten Systemen liegen,
beschreiben Sie die beteiligten Schnittstellen und den gewünschten Datenfluss
in einer [Projektanfrage an Anesda Nord](https://anesda-nord.de/projektanfrage?thema=software&beispiel=altmaschine&utm_source=modbus-trend-github&utm_medium=github_readme&utm_campaign=modbus-trendbeispiel).
Bitte keine Zugangsdaten oder vertraulichen Produktionsdaten eintragen.

© 2026 Anesda Nord UG (haftungsbeschränkt). Alle Rechte vorbehalten.
