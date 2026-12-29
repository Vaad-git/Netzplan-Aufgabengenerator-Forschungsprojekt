# Netzplangenerator V6

V6 ist ein Entwicklungsprototyp zur zufälligen Erzeugung gerichteter, kreislauffreier Netzpläne und zugehöriger Netzplanaufgaben. Der Prototyp umfasst die Netzplangenerierung, die strukturierte Aufgabenstellung für Typ 1 und den KI-Fließtext für Typ 2 mit der Gemini Developer API, die Berechnung einer Musterlösung sowie einen direkten Soll-Ist-Vergleich.

## Funktionsumfang

- Zufällige Netzpläne auf Grundlage vordefinierter Schwierigkeitsprofile
- Zusammenhängende Grundstruktur durch schrittweise Collection-Zusammenführung
- Ergänzung von Kanten ohne transitive Redundanz
- Validierung der erzeugten Netzstruktur
- SVG-Ausgabe mit Graphviz
- Strukturierte Aufgabenstellung mit Vorgangsdauern und direkten Abhängigkeiten
- Optionale KI-Vorgangsbezeichnungen für beide Aufgabentypen sowie optionaler KI-Fließtext bei Typ 2
- Berechnung von FAZ, FEZ, SAZ, SEZ und Gesamtpuffer
- Einzelvergleich von Zeitwerten und Musterlösung sowie Teilpunkte für Folgefehler bei Typ 1 in Carpet
- Lokaler Konsolentest und einfache REST-Schnittstelle

Der KI-Fließtext ist Teil des grafischen Aufgabentyps. Die Folgefehlerbewertung ist für Aufgabentyp 1 in Carpet verfügbar.

## Projektstruktur

```text
Netzplan_Generator_V6/
├── netzplan/                 # Fachlogik und Ausgabefunktionen
│   ├── generator.py            # Zielauswahl, Neustarts, Fallback und Aufbau des fertigen Netzplans
│   ├── profile.py              # Schwierigkeitsgrade, Suchgrenzen und Parameterprüfung
│   ├── struktur.py             # Collection-Zusammenführung, Kantenergänzung und Backtracking
│   ├── graph.py                # Vorgänger, Grade, Ebenen, topologische Sortierung und Redundanzprüfung
│   ├── validierung.py          # Abschlussprüfung des gesamten Netzplans
│   ├── vorlagen.py             # Fünf geprüfte Ersatzstrukturen pro Profil
│   ├── zeitrechnung.py         # Netzstruktur und Vorwärts- und Rückwärtsrechnung mit Zwischenwerten
│   ├── musterloesung.py        # Musterlösung, Sollvergleich und Folgefehler bei Typ 1
│   ├── aladin_bewertung.py     # Tabelleneingaben, Zeitwertbewertung und DOT für ALADIN
│   ├── aufgabenstellung.py     # Strukturierte Texte und grafischer Arbeitsauftrag
│   ├── ki_aufgabenstellung.py  # KI-Eingaben, Prompts und Aufrufsteuerung
│   ├── ki_validierung.py       # Formale Prüfung der KI-Namen, Fließtexte und Dauerangaben
│   ├── gemini.py               # Gemini-Client und Modellkonfiguration
│   ├── konsole.py              # Eingabe, Testantworten und Ergebnisanzeige
│   └── netzplan_ausgabe.py     # DOT-Beschreibung und lokale SVG-Ausgabe über Graphviz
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
- Für KI-Namen oder KI-Fließtext: ein Gemini-API-Schlüssel und das Python-Paket `google-genai`

Die Python-Abhängigkeiten werden im Projektordner installiert:

```powershell
python -m pip install -r requirements.txt
```

## Gemini API

Bei beiden Aufgabentypen ist die KI-Namensgebung optional. Typ 2 kann zusätzlich mit einer KI-Projektbeschreibung erzeugt werden. Der Schlüssel ist für die aktivierten KI-Funktionen erforderlich. Der API-Schlüssel wird über die Umgebungsvariable `GEMINI_API_KEY` bereitgestellt. Eine detaillierte Einrichtung, Hinweise zum kostenlosen Tarif und Datenschutz sowie Fehlerbehebung sind in [`docs/KI_SETUP.md`](docs/KI_SETUP.md) beschrieben.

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

Eine Verzweigung ist ein Vorgang mit mindestens zwei direkten Nachfolgern. Eine Zusammenführung ist ein Vorgang mit mindestens zwei direkten Vorgängern. In der HTTP-API ist `Einfach` der Standardwert.

### Aufbau des Netzplans

V6 wählt die Vorgangszahl, die Anzahl der Starts und Enden sowie die zulässigen Zielzahlen für Verzweigungen und Zusammenführungen einmal pro Aufgabe. Die Grundstruktur verbindet die Collections mit jeweils einer Kante. Sie darf vorübergehend mehr Starts und Enden als vorgesehen haben. Eine Zusatzkante kann einem bisherigen Start einen Vorgänger oder einem bisherigen Ende einen Nachfolger geben.

V6 verwirft eine Zusatzkante, wenn zwischen ihren Endpunkten bereits ein gerichteter Pfad besteht oder wenn durch sie eine vorhandene Kante über einen Umweg erreichbar wird. Bei einer Sackgasse nimmt die Suche Kanten zurück und probiert Alternativen. Ein Neustart verwendet eine neue Grundstruktur mit denselben Zielwerten.

Je Anlauf sind beide Suchphasen auf jeweils 256 Suchstellungen begrenzt. Vor der Rückgabe prüft V6 den gesamten Netzplan auf Zusammenhang, Kreisläufe, Strukturziele, Gradgrenzen und transitive Redundanz.

**Rückfalllösung.** Erst wenn die Suche nach 1.000 Anläufen oder zwei Sekunden ohne Ergebnis endet, wählt V6 zufällig eine von fünf Strukturvorlagen des gewählten Profils. Die tatsächlichen Strukturwerte der Vorlage ersetzen dann die ursprünglich gezogenen Zielwerte. V6 protokolliert den Grund, das Profil und die Vorlagennummer. Nach der Prüfung zieht V6 neue Dauern und verarbeitet die Aufgabe wie gewohnt weiter. Ungültige Eingaben und andere Fehler werden weitergegeben.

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

Die Tests für Datenaufbereitung, Antwortvalidierung, Musterlösung, Vergleich und API-Antwortaufbau benötigen keinen gültigen Gemini-API-Schlüssel. Ein echter API-Aufruf wird separat über `python main.py` oder die REST-Schnittstelle mit `ki_bezeichnungen: true` beziehungsweise `aufgabentyp: "graphisch"` und `ki_aufgabenstellung: true` geprüft.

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

Beide Aufgabentypen verwenden standardmäßig strukturierten Text. `ki_bezeichnungen: true` ergänzt KI-Tätigkeitstitel. Bei `graphisch` wählt `ki_aufgabenstellung: true` den KI-Fließtext und verwendet automatisch die im selben Aufruf erzeugten KI-Bezeichnungen. Beide Schalter sind standardmäßig aus. Beide Typen liefern weiterhin `aufgabenstellung` und `bezeichnungen`. Python ergänzt bei `graphisch` den festen Arbeitsauftrag.

Gemini erhält Vorgänge, Dauern, Ebenen und direkte Kanten. Die Antwort liefert je Vorgang einen separaten Namen und nennt im Fließtext bei der ersten Erwähnung nur die Kennung in Klammern, zum Beispiel `Für den Entwurf der Oberfläche (B) sind drei Zeiteinheiten vorgesehen.` Der Generator prüft die Dauern pro Satz in Erwähnungsreihenfolge und erlaubt bei einem einzelnen Vorgang einen eindeutigen Folgesatz im selben Absatz. Die Namen können im Text grammatikalisch angepasst sein. Mehrere unabhängige Startvorgänge werden über verschiedene Absätze verteilt. Texte für schwere Netzpläne haben mindestens drei Absätze. Die Zuordnung ist eine sprachliche Heuristik und kann mehrdeutige freie Formulierungen nicht sicher auflösen. Freie Abhängigkeitssätze können trotz dieser Prüfungen eine Kante mehrdeutig beschreiben oder auslassen. Eine formal ungültige Antwort wird maximal einmal erneut angefordert. Fehlende Konfiguration, Transportfehler und eine erneut ungültige Antwort führen zu HTTP `502` mit einer Fehlermeldung. Bei Typ 2 wird kein Ersatztext ausgegeben.

### ALADIN und Carpet

Der ALADIN-Workflow `netzplan-item` verwendet für die neue Auswahl Kompatibilitätsversion 4. In Carpet steht bei Typ 1 der Schalter für KI-Bezeichnungen zur Verfügung. Typ 2 bietet zusätzlich den Fließtext-Schalter. Solange dieser eingeschaltet ist, bleiben die KI-Bezeichnungen aktiv. Die bestehende LOOM-Textanzeige erhält Zeilenumbrüche und passt die Höhe an.

`POST /api/v1/aladin/items` akzeptiert `schwierigkeitsgrad`, `ki_bezeichnungen`, `aufgabentyp` und `ki_aufgabenstellung` in einem `params`-Objekt. `aufgabentyp` ist `zeitwerte` (Typ 1, Standard) oder `graphisch` (Typ 2). Die Antwort liefert `stimuli.netzplan` mit Aufgabenstellung, Vorgängen, Kanten und einer Graphviz-DOT-Beschreibung, `stimuli.answerTable` für die Zeitwerteingabe und `solutions.referenceSolution` mit der berechneten Musterlösung.

Die Antworttabelle für Typ 1 enthält genau eine Zeile pro Vorgang. In Typ 2 zeigt der Editor die vom Lernenden angelegten Vorgänge.

In Carpet zeigt Typ 1 den vorgegebenen Netzplan. Die Lernenden tragen ihre Zeitwerte in einer Tabelle ein und fügen beliebig viele Zeilen `Von → Nach` für kritische Kanten hinzu. Typ 2 öffnet einen grafischen Editor. Vorgänge, Dauern und Zeitwerte können im Editor oder in der gekoppelten Tabelle bearbeitet werden. Die Lernenden zeichnen gerichtete Verbindungen und markieren kritische Kanten im Editor.

`POST /api/v1/aladin/grade` erwartet `netzplan` und `answerTable`. In beiden Typen berechnet V6 die Referenzwerte für FAZ, FEZ, SAZ, SEZ und GP und vergleicht jeden Wert einzeln. Für Typ 2 wandelt der ALADIN-Worker den grafischen Zustand vor dem Aufruf in Tabellenzeilen um. Die übrigen Prüfungen und die Endpunktzahl berechnet ALADIN in `src/model/JobDelegator/IntermediateJobWorkers/Netzplan.ts`. Die Python-API liefert die Zeitwertergebnisse und die DOT-Beschreibungen für die normale sowie die farblich markierte Musterlösung. Die farbliche Vergleichsansicht im Graphen zeigt den Zeitwertvergleich. Carpet zeigt die einzelnen Struktur- und Pfadprüfungen in der Fehlerübersicht. Für die ALADIN-Endpunkte erzeugt V6 keine SVG-Datei.

### Bewertung in Carpet

**Für beide Typen** gilt: Jeder exakt passende Zeitwert bringt einen Punkt (`1/1`). Beim Typ 1 kann ein falsch eingetragener Wert einen halben Punkt als Folgefehler erhalten. Beim Typ 2 bleibt es beim direkten Sollvergleich. Eine Sollkante gilt als kritisch, wenn beide Vorgänge Gesamtpuffer null haben und der FEZ des Vorgängers dem FAZ des Nachfolgers entspricht. Nur eine korrekt markierte kritische Sollkante bringt einen Pfadpunkt. Eine unmarkierte nicht kritische Kante zählt nicht in die Wertung. Eine falsche oder fehlende Markierung kostet 0,5 Punkte.

**Typ 1 · Zeitwerte und kritischen Pfad angeben (`zeitwerte`)**

- Die Maximalpunktzahl setzt sich aus fünf Zeitwerten je Sollvorgang und einem Pfadpunkt je kritischer Sollkante zusammen. Jeder korrekte Pfadeintrag muss genau einmal vorliegen.
- Leere Zeilen werden ignoriert. Teilweise ausgefüllte Zeilen und Paare, die im Sollnetz fehlen, gelten als falsche Markierungen. Zusätzliche oder doppelte Zeilen erhöhen die Maximalpunktzahl nicht.
- Das Ergebnis ist der Anteil erreichter Punkte an allen gewerteten Punkten, auf höchstens zwei Nachkommastellen gerundet.

**Folgefehler bei Typ 1.** Zuerst werden die exakten Treffer festgeschrieben. Danach rechnet V6 für jede falsch eingegebene ganze Zeit (FAZ, FEZ, SAZ oder SEZ) den gesamten Netzplan mit dieser einen Abweichung neu durch. Anschließend prüft ein gemeinsamer Lauf, welche Werte sich aus den jeweils eingegebenen Zwischenwerten ergeben. Leere Zeitfelder werden dabei rechnerisch überbrückt. Jeder Zeitwert wird geprüft, bevor er als Zwischenwert für weitere Berechnungen verwendet wird. So kann er sich seinen Punkt nicht selbst verschaffen. Der Gesamtpuffer wird aus den wirksamen Startzeiten berechnet und kann selbst keinen Folgefehler auslösen.

Ein passender abweichender Wert erhält höchstens einmal 0,5 Punkte, auch wenn ihn mehrere Prüfläufe erklären. Ausgangsfehler und fehlende Werte bleiben bei null. Alle Volltreffer behalten ihren Punkt. Carpet zeigt Folgefehler mit `0.5/1` an, und die Vergleichsansicht der Musterlösung färbt die betreffenden Sollwerte blau. Die Bewertung des kritischen Pfads bezieht sich weiterhin auf die unveränderte Musterlösung.

Beispiel: Dauert A zwei Einheiten und wird sein FAZ als 1 statt als 0 eingetragen, bleibt dieser FAZ bei null Punkten. Der daraus berechnete FEZ 3 und der nachfolgende FAZ 3 von B sind mit dem Fehler rechnerisch konsistent und bringen je 0,5 Punkte. Ein vereinzelter Tippfehler in B unterbricht den isolierten Prüflauf ab A nicht. Die Prüfung deckt isolierte Fehlerketten und konsistente Kombinationen tatsächlich eingegebener Zwischenwerte ab. Sie probiert nicht jede denkbare Kombination aus.

**Typ 2 · Netzplan grafisch erstellen (`graphisch`)**

| Kriterium | Wertung |
| --- | --- |
| Vorgangskennung, Dauer, FAZ, FEZ, SAZ, SEZ, GP | Je `1/1` bei Übereinstimmung, sonst `0/1`. Bei einem fehlenden Sollvorgang sind seine sieben Punkte nicht erreichbar. |
| Erwartete gerichtete Verbindung | `1/1`, wenn sie vorhanden ist, sonst `0/1`. |
| Pfadmarkierung auf einer vorhandenen Sollkante | `1/1` für eine korrekt markierte kritische Kante und `−0,5` für eine falsche oder fehlende Markierung. Fehlt die Sollkante selbst, entfällt ihr möglicher Pfadpunkt und es gibt keinen zusätzlichen Markierungsabzug. |
| Falsche oder zusätzliche Verbindung mit mindestens einem relevanten Vorgang | Ein Abzug von `0.5` Punkten pro Kante. Das gilt auch für eine nicht vorgesehene Rückkante oder eine doppelte Verbindung. Die Kritisch-Markierung derselben falschen Kante führt zu keinem weiteren Abzug. |
| Zusätzliche Vorgänge und Kanten zwischen zwei nicht relevanten Vorgängen | Werden ignoriert, einschließlich ihrer Kritisch-Markierungen. |
| KI-Bezeichnung, Start- und Endmarkierung, Position im Editor | Ohne Punkte. |

Die **Maximalpunktzahl bei Typ 2** ergibt sich aus der Musterlösung als `7 × Sollvorgänge + Sollkanten + kritische Sollkanten`. Abzüge für falsche Verbindungen oder fehlerhafte Markierungen werden von den erreichten Punkten abgezogen. Das Ergebnis fällt höchstens auf null. Der Prozentwert wird auf ganze Prozent gerundet.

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
- Typ 2 und der lokale Konsolentest verwenden den direkten Sollvergleich ohne Teilpunkte für Folgefehler.
- Die KI-Ausgabe wird formal validiert. Auch ein formal gültiger Text kann Abhängigkeiten auslassen oder falsch beschreiben. Die fachliche Prüfung der freien Formulierungen bleibt erforderlich.
