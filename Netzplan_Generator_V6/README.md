# Netzplangenerator V6

V6 ist ein Entwicklungsprototyp zur zufälligen Erzeugung gerichteter, kreislauffreier Netzpläne und zugehöriger Netzplanaufgaben. Der Prototyp umfasst die Netzplangenerierung, die strukturierte Aufgabenstellung für Typ 1 und den KI-Fließtext für Typ 2 mit der Gemini Developer API, die Berechnung einer Musterlösung sowie einen direkten Soll-Ist-Vergleich.

## Funktionsumfang

- Zufällige Netzpläne auf Grundlage vordefinierter Schwierigkeitsprofile
- Zusammenhängende Grundstruktur durch schrittweise Collection-Zusammenführung
- Ergänzung notwendiger Verzweigungen und Zusammenführungen
- Validierung der erzeugten Netzstruktur
- SVG-Ausgabe mit Graphviz
- Strukturierte Aufgabenstellung mit Vorgangsdauern und direkten Abhängigkeiten
- Optionale KI-Vorgangsbezeichnungen bei Typ 1, verpflichtender KI-Fließtext mit Vorgangsbezeichnungen bei Typ 2
- Berechnung von FAZ, FEZ, SAZ, SEZ und Gesamtpuffer
- Einzelvergleich von Zeitwerten und Musterlösung sowie Teilpunkte für Folgefehler bei Typ 1 in Carpet
- Lokaler Konsolentest und einfache REST-Schnittstelle

Der KI-Fließtext ist Teil des grafischen Aufgabentyps. Die Folgefehlerbewertung ist für Aufgabentyp 1 in Carpet verfügbar.

## Projektstruktur

```text
Netzplan_Generator_V6/
├── netzplan/                 # Fachlogik und Ausgabefunktionen
│   ├── generator.py          # Netzplangenerierung und Validierung
│   ├── musterloesung.py      # Zeitrechnung und direkter Lösungsvergleich
│   ├── aufgabenstellung.py   # Strukturierte Aufgabenstellung
│   ├── ki_aufgabenstellung.py# Gemini-Anbindung und Namensvalidierung
│   └── netzplan_ausgabe.py   # Graphviz-/SVG-Ausgabe
├── tests/                    # Automatisierte Tests
├── docs/                     # Technische Dokumentation und KI-Einrichtung
├── ausgaben/                 # Generierte SVG-Datei
├── api.py                    # REST-Einstiegspunkt
├── main.py                   # Lokaler Konsolen-Einstiegspunkt
├── Dockerfile                # Containerdefinition
├── docker-compose.yml        # Lokale Container-Orchestrierung
├── requirements.txt          # Python-Abhängigkeiten
└── README.md
```

## Voraussetzungen

Für den lokalen Betrieb werden benötigt:

- Python 3.10 oder neuer
- Graphviz als Systemprogramm; der Befehl `dot` muss im `PATH` verfügbar sein
- Für Typ 2 und die optionalen KI-Namen bei Typ 1: ein Gemini-API-Schlüssel und das Python-Paket `google-genai`

Die Python-Abhängigkeiten werden im Projektordner installiert:

```powershell
python -m pip install -r requirements.txt
```

## Gemini API

Bei Typ 1 ist die KI-Namensgebung optional. Bei Typ 2 sind Gemini und ein gültiger Schlüssel für die Projektbeschreibung erforderlich. Der API-Schlüssel wird über die Umgebungsvariable `GEMINI_API_KEY` bereitgestellt. Eine detaillierte Einrichtung, Hinweise zum kostenlosen Tarif und Datenschutz sowie Fehlerbehebung sind in [`docs/KI_SETUP.md`](docs/KI_SETUP.md) beschrieben.

PowerShell, nur für das aktuelle Terminal:

```powershell
$env:GEMINI_API_KEY = "API_SCHLUESSEL"
```

Der lokale Konsolentest für Typ 1 verwendet bei fehlendem API-Schlüssel die technischen Vorgangs-IDs.

## Schwierigkeitsstufen

| Parameter | Einfach | Mittel | Schwer |
|---|---:|---:|---:|
| Vorgangszahl | 6–8 | 9–12 | 13–16 |
| Vorgangsdauer in Zeiteinheiten | 1–5 | 1–10 | 1–15 |
| Startvorgänge | 1–2 | 1–3 | 2–4 |
| Endvorgänge | 1–2 | 1–3 | 2–4 |
| Verzweigungen | 1–2 | 2–4 | 4–6 |
| Zusammenführungen | 1–2 | 2–4 | 4–6 |
| Maximale direkte Vorgänger | 3 | 3 | 4 |
| Maximale direkte Nachfolger | 3 | 3 | 4 |

Eine Verzweigung ist ein Vorgang mit mindestens zwei direkten Nachfolgern. Eine Zusammenführung ist ein Vorgang mit mindestens zwei direkten Vorgängern. Der Generator prüft die gemeinsam gewählten Zielwerte und verwirft ungeeignete Anläufe. In der HTTP-API ist `Einfach` der Standardwert.

## Lokaler Konsolentest

Im Verzeichnis `Netzplan_Generator_V6`:

```powershell
python main.py
```

Zuerst wird die Schwierigkeitsstufe gewählt. Enter übernimmt `Einfach`. Anschließend erzeugt der Ablauf einen Netzplan, die SVG-Grafik und eine strukturierte Aufgabenstellung. Sofern ein API-Schlüssel verfügbar ist, werden zuvor KI-Bezeichnungen erzeugt. Anschließend stehen drei Eingabemodi zur Verfügung:

1. Manuelle Eingabe der fünf Zeitwerte je Vorgang
2. Automatische Übernahme der Musterlösung als Test
3. Automatische Übernahme der Musterlösung mit einem zufällig ausgewählten, um eins erhöhten Wert

Die SVG-Datei wird unter `ausgaben/netzplan.svg` gespeichert und bei einer neuen Generierung überschrieben. Für einen reinen Texttest von Typ 2 wählst du nach `python main.py --aufgabentyp graphisch` eine Schwierigkeitsstufe. Die Konsole zeigt das Szenario und den festen Arbeitsauftrag.

## Tests

Alle Tests werden aus dem Verzeichnis `Netzplan_Generator_V6` gestartet:

```powershell
python -m unittest discover -s tests -v
```

Die Tests für Datenaufbereitung, Antwortvalidierung, Musterlösung, Vergleich und API-Antwortaufbau benötigen keinen gültigen Gemini-API-Schlüssel. Ein echter API-Aufruf wird separat über `python main.py` oder die REST-Schnittstelle mit `ki_bezeichnungen: true` für Typ 1 beziehungsweise `aufgabentyp: "graphisch"` für Typ 2 geprüft.

## REST-Schnittstelle

Die REST-Schnittstelle wird lokal gestartet mit:

```powershell
python api.py
```

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/health` | Dienststatus |
| GET | `/api/v1/profile` | Alle drei Profile mit ihren Parameterbereichen und Gradgrenzen |
| POST | `/api/v1/netzplaene` | Netzplan und Aufgabenstellung erzeugen |
| POST | `/api/v1/aladin/items` | ALADIN-ItemContent für einen HTTP-Workflow erzeugen |
| POST | `/api/v1/aladin/grade` | Die fünf Zeit- und Pufferwerte anhand des Netzplans bewerten |
| GET | `/api/v1/netzplan.svg` | Zuletzt erzeugte SVG-Datei abrufen |

Beispiel für eine Anfrage ohne KI:

```json
{
  "schwierigkeitsgrad": "Einfach",
  "ki_bezeichnungen": false
}
```

Beispiel für eine Anfrage mit KI-Namensgebung:

```json
{
  "schwierigkeitsgrad": "Einfach",
  "ki_bezeichnungen": true
}
```

Der allgemeine Entwicklungsendpunkt `/api/v1/netzplaene` enthält weiterhin die lokale SVG-Testausgabe. Die ALADIN-Endpunkte liefern dagegen strukturierte Itemdaten und erzeugen keine SVG-Datei.

### Auswahl der Aufgabenstellung

`zeitwerte` verwendet die bisherige strukturierte Aufgabenstellung. `ki_bezeichnungen` entscheidet hier, ob Gemini zusätzlich die Tätigkeitstitel liefert. `graphisch` benötigt Gemini für den Fließtext und die Tätigkeitstitel. Bei diesem Typ bleibt `ki_bezeichnungen` für bestehende Aufrufer im Vertrag und beeinflusst den KI-Aufruf nicht. Beide Typen liefern weiterhin `aufgabenstellung` und `bezeichnungen`. Python ergänzt bei `graphisch` den festen Arbeitsauftrag unter dem Projekttext.

Gemini erhält Vorgänge, Dauern, Ebenen und direkte Kanten. Die Antwort muss zu jedem Vorgang genau eine gültige Bezeichnung sowie die passende Namens-, Kennungs- und Dauerangabe im Text liefern, zum Beispiel `Entwurf der Oberfläche (B, 3 Zeiteinheiten)`. Der Generator prüft das Format und offensichtliche Widersprüche. Freie Abhängigkeitssätze können trotz dieser Prüfungen eine Kante mehrdeutig beschreiben oder auslassen. Eine formal ungültige Antwort wird maximal einmal erneut angefordert. Fehlende Konfiguration, Transportfehler und eine erneut ungültige Antwort führen zu HTTP `502` mit einer Fehlermeldung. Bei Typ 2 wird kein Ersatztext ausgegeben.

### ALADIN und Carpet

Für die spätere Auswahl in Carpet sind `Mittel` und `Schwer` im ALADIN-Workflow `netzplan-item` sowohl in `paramSchema.properties.schwierigkeitsgrad.enum` als auch in der Enum-Liste des Formularfelds zu ergänzen. Bei bestehenden Installationen ist auch der gespeicherte Registry-Eintrag zu aktualisieren. Der Seed wird beim Start nur für fehlende Workflows geladen. Anschließend sollten beide Aufgabentypen mit größeren Tabellen und Graphen in Carpet geprüft werden.

Für die Umstellung des bestehenden Workflows auf den Fließtext sollte dessen `compatibilityVersion` im ALADIN-Seed und in der Registry erhöht werden, damit frühere grafische Aufgaben mit Stichpunkten nicht als neue Generierungen wiederverwendet werden. Carpet sollte bei Typ 2 die optionale KI-Auswahl ausblenden oder als verpflichtend kennzeichnen und eine fehlgeschlagene KI-Generierung verständlich anzeigen. Die bestehende LOOM-Textanzeige ist für erhaltene Zeilenumbrüche und automatische Höhe konfiguriert. Der Darstellungstest mit längeren Absätzen steht aus.

`POST /api/v1/aladin/items` erwartet `schwierigkeitsgrad`, `ki_bezeichnungen` und `aufgabentyp` in einem `params`-Objekt. `aufgabentyp` ist `zeitwerte` (Typ 1, Standard) oder `graphisch` (Typ 2). Die Antwort liefert `stimuli.netzplan` mit Aufgabenstellung, Vorgängen, Kanten und einer Graphviz-DOT-Beschreibung, `stimuli.answerTable` für die Zeitwerteingabe und `solutions.referenceSolution` mit der berechneten Musterlösung.

Die Antworttabelle enthält 8, 12 oder 16 Zeilen entsprechend der Profilobergrenze. Nicht belegte Zeilen kommen wie bisher als leere Reservezeilen mit eindeutiger `rowKey`. Unbenutzte Zeilen werden bei der Zeitwertbewertung übersprungen. Eingaben darin werden als zusätzliche Zeilen erkannt.

In Carpet zeigt Typ 1 den vorgegebenen Netzplan. Die Lernenden tragen ihre Zeitwerte in einer Tabelle ein und fügen beliebig viele Zeilen `Von → Nach` für kritische Kanten hinzu. Typ 2 öffnet einen grafischen Editor. Vorgänge, Dauern und Zeitwerte können im Editor oder in der gekoppelten Tabelle bearbeitet werden. Die Lernenden zeichnen gerichtete Verbindungen und markieren kritische Kanten im Editor.

`POST /api/v1/aladin/grade` erwartet `netzplan` und `answerTable`. In beiden Typen berechnet V6 die Referenzwerte für FAZ, FEZ, SAZ, SEZ und GP und vergleicht jeden Wert einzeln. Für Typ 2 wandelt der ALADIN-Worker den grafischen Zustand vor dem Aufruf in Tabellenzeilen um. Die übrigen Prüfungen und die Endpunktzahl berechnet ALADIN in `src/model/JobDelegator/IntermediateJobWorkers/Netzplan.ts`. Die Python-API liefert die Zeitwertergebnisse und die DOT-Beschreibungen für die normale sowie die farblich markierte Musterlösung. Die farbliche Vergleichsansicht im Graphen zeigt den Zeitwertvergleich. Carpet zeigt die einzelnen Struktur- und Pfadprüfungen in der Fehlerübersicht. Für die ALADIN-Endpunkte erzeugt V6 keine SVG-Datei.

### Bewertung in Carpet

**Für beide Typen** gilt: Jeder exakt passende Zeitwert bringt einen Punkt (`1/1`). Beim Typ 1 kann ein falsch eingetragener Wert einen halben Punkt als Folgefehler erhalten. Beim Typ 2 bleibt es beim direkten Sollvergleich. Eine Sollkante gilt als kritisch, wenn beide Vorgänge Gesamtpuffer null haben und der FEZ des Vorgängers dem FAZ des Nachfolgers entspricht.

**Typ 1 · Zeitwerte und kritischen Pfad angeben (`zeitwerte`)**

- Geprüft werden fünf Zeitwerte pro Sollvorgang und die Markierung jeder Sollkante. Eine kritische Sollkante muss genau einmal in der Liste stehen. Eine nicht kritische Sollkante darf nicht in der Liste stehen. Pro korrekter Zuordnung gibt es `1/1`, sonst `0/1`.
- Ganz leere Verbindungszeilen werden ignoriert. Teilweise ausgefüllte Zeilen und gerichtete Paare, die im Sollnetz fehlen, erscheinen als zusätzliche Prüfungen mit `0/1`. Doppelte Einträge für eine Sollkante machen deren Markierung falsch. Die Anzahl gewerteter Prüfungen kann durch zusätzliche ungültige Zeilen steigen.
- Das Ergebnis ist der Anteil erreichter Punkte an allen gewerteten Punkten, auf höchstens zwei Nachkommastellen gerundet.

**Folgefehler bei Typ 1.** Zuerst werden die exakten Treffer festgeschrieben. Danach rechnet V6 für jede falsch eingegebene ganze Zeit (FAZ, FEZ, SAZ oder SEZ) den gesamten Netzplan mit dieser einen Abweichung neu durch. Anschließend prüft ein gemeinsamer Lauf, welche Werte sich aus den jeweils eingegebenen Zwischenwerten ergeben. Leere Zeitfelder werden dabei rechnerisch überbrückt. Jeder Zeitwert wird geprüft, bevor er als Zwischenwert für weitere Berechnungen verwendet wird. So kann er sich seinen Punkt nicht selbst verschaffen. Der Gesamtpuffer wird aus den wirksamen Startzeiten berechnet und kann selbst keinen Folgefehler auslösen.

Ein passender abweichender Wert erhält höchstens einmal 0,5 Punkte, auch wenn ihn mehrere Prüfläufe erklären. Ausgangsfehler und fehlende Werte bleiben bei null. Alle Volltreffer behalten ihren Punkt. Carpet zeigt Folgefehler mit `0.5/1` an, und die Vergleichsansicht der Musterlösung färbt die betreffenden Sollwerte blau. Die Bewertung des kritischen Pfads bezieht sich weiterhin auf die unveränderte Musterlösung.

Beispiel: Dauert A zwei Einheiten und wird sein FAZ als 1 statt als 0 eingetragen, bleibt dieser FAZ bei null Punkten. Der daraus berechnete FEZ 3 und der nachfolgende FAZ 3 von B sind mit dem Fehler rechnerisch konsistent und bringen je 0,5 Punkte. Ein vereinzelter Tippfehler in B unterbricht den isolierten Prüflauf ab A nicht. Die Prüfung deckt isolierte Fehlerketten und konsistente Kombinationen tatsächlich eingegebener Zwischenwerte ab. Sie probiert nicht jede denkbare Kombination aus.

**Typ 2 · Netzplan grafisch erstellen (`graphisch`)**

| Kriterium | Wertung |
| --- | --- |
| Vorgangskennung, Dauer, FAZ, FEZ, SAZ, SEZ, GP | Je `1/1` bei Übereinstimmung, sonst `0/1`. Bei einem fehlenden Sollvorgang sind seine sieben Punkte nicht erreichbar. |
| Erwartete gerichtete Verbindung | `1/1`, wenn sie vorhanden ist, sonst `0/1`. |
| Pfadmarkierung auf einer vorhandenen Sollkante | `1/1` bei richtiger Markierung bzw. richtiger Nichtmarkierung. Eine fälschlich als kritisch markierte Sollkante erhält `0.5/1` mit einem Abzug von `0.5` gegenüber der richtigen Antwort. Eine fehlende notwendige Markierung erhält `0/1`. Fehlt die Sollkante selbst, ist auch ihr Pfadpunkt nicht erreichbar. |
| Falsche oder zusätzliche Verbindung mit mindestens einem relevanten Vorgang | Ein Abzug von `0.5` Punkten pro Kante. Das gilt auch für eine nicht vorgesehene Rückkante oder eine doppelte Verbindung. Die Kritisch-Markierung derselben falschen Kante führt zu keinem weiteren Abzug. |
| Zusätzliche Vorgänge und Kanten zwischen zwei nicht relevanten Vorgängen | Werden ignoriert, einschließlich ihrer Kritisch-Markierungen. |
| KI-Bezeichnung, Start- und Endmarkierung, Position im Editor | Ohne Punkte. |

Die **Maximalpunktzahl bei Typ 2** ergibt sich allein aus der Musterlösung: `7 × Anzahl Sollvorgänge + 2 × Anzahl Sollkanten`. Von den erreichten Punkten werden die Abzüge für falsche Verbindungen abgezogen. Das Ergebnis fällt höchstens auf null; der Prozentwert wird gerundet. Bei 16 möglichen Punkten führt eine ansonsten vollständig korrekte Lösung mit einer zusätzlichen falschen Kante und einer falsch gesetzten Kritisch-Markierung auf einer anderen, gültigen Kante zu **15 von 16 Punkten (94 %)**.

Die API verwendet derzeit den Python-Standardserver `HTTPServer`, verarbeitet Anfragen nacheinander und besitzt keine Authentifizierung. Sie ist daher als Entwicklungs- und Integrationsprototyp vorgesehen, nicht als produktiver öffentlicher Dienst.

## Docker

Docker installiert Graphviz und die in `requirements.txt` aufgeführten Python-Pakete. Für die KI-Funktionen kann `GEMINI_API_KEY` über die Umgebungsvariable oder eine lokale `.env`-Datei bereitgestellt werden.

```powershell
docker compose up --build
```

Die API ist anschließend unter `http://localhost:8000` erreichbar. Zum Beenden:

```powershell
docker compose down
```

### Umstieg von V5 auf V6

Der Projektordner heißt jetzt `Netzplan_Generator_V6`. Docker Compose vergibt bei einem Start aus dem neuen Ordner standardmäßig einen neuen Projektnamen. Falls der frühere Container noch Port 8000 belegt, im neuen Ordner zuerst das bisherige Projekt beenden und anschließend V6 starten:

~~~powershell
docker compose -p netzplan_generator_v5 down
docker compose up --build
~~~

Falls V5 mit einem eigenen Compose-Projektnamen gestartet wurde, diesen anstelle von `netzplan_generator_v5` verwenden. Die HTTP-Endpunkte behalten ihre API-Version und Port 8000. Eine vorhandene lokale `.env` kann in den neuen Ordner mitgenommen werden.

## Bekannte Einschränkungen

- Benutzerdefinierte Schwierigkeitsprofile sind eine spätere Erweiterung.
- Es werden ausschließlich Ende-Anfang-Abhängigkeiten verwendet.
- Die Strukturerweiterung verhindert doppelte identische Kanten, prüft aber keine transitive Redundanz.
- Die Zielzahlen für Verzweigungen und Zusammenführungen werden exakt eingehalten. Je Anlauf sind die Suchphasen auf je 256 untersuchte Zwischenstände begrenzt. Nach 200 erfolglosen Anläufen meldet die API einen Generierungsfehler.
- Typ 2 und der lokale Konsolentest verwenden den direkten Sollvergleich ohne Teilpunkte für Folgefehler.
- Die KI-Ausgabe wird formal validiert. Auch ein formal gültiger Text kann Abhängigkeiten auslassen oder falsch beschreiben. Die fachliche Prüfung der freien Formulierungen bleibt erforderlich.
