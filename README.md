# Netzplan-Aufgabengenerator V6

Forschungsprojekt zur dynamischen Erzeugung und Bewertung von Netzplanaufgaben für VocationALADIN. Der aktuelle Entwicklungsstand liegt in [Netzplan_Generator_V6](Netzplan_Generator_V6/).

| Aufgabentyp in Carpet | Eingabe und Bewertung |
| --- | --- |
| **Typ 1 · Zeitwerte berechnen** | Vorgegebenen Netzplan lesen, FAZ, FEZ, SAZ, SEZ und Gesamtpuffer eintragen und kritische Verbindungen als gerichtete Paare angeben. Exakte Zeitwerte zählen einen Punkt, nachvollziehbare Folgefehler einen halben Punkt. |
| **Typ 2 · Netzplan selbst erstellen** | Vorgänge, Dauern, Werte und gerichtete Kanten im LOOM-Editor erfassen. ALADIN bewertet die Struktur und den kritischen Pfad. Für Zeitwerte gilt der direkte Sollvergleich. |

Der Generator erzeugt einen gerichteten, kreislauffreien Netzplan samt Aufgabenstellung und Musterlösung. Die Stufen **Einfach**, **Mittel** und **Schwer** umfassen 6–8, 9–12 bzw. 13–16 Vorgänge. Mit der Stufe steigen auch die Zielzahlen für Verzweigungen und Zusammenführungen. Typ 1 verwendet eine strukturierte Aufgabenstellung mit optionalen KI-Bezeichnungen. Typ 2 bietet zusätzlich optional einen deutschen Fließtext aus Gemini an. Bei eingeschaltetem Fließtext werden auch KI-Bezeichnungen verwendet. V6 stellt die Daten und den Zeitwertvergleich über HTTP bereit. Die Aufgabenbearbeitung und Gesamtbewertung entstehen im Zusammenspiel mit ALADIN, Carpet und LOOM.

## Versionsstände

| Stand | Inhalt |
| --- | --- |
| [V5-Archiv](old/Netzplan_Generator_V5/) | Veröffentlichter Generatorstand von GitHubs Hauptbranch vor der ALADIN-Anbindung. Er enthält optionale KI-Bezeichnungen, lokale SVG-Ausgabe und den direkten Soll-Ist-Vergleich. |
| [V6](Netzplan_Generator_V6/) | Aktiver Generator mit ALADIN-Anbindung für beide Aufgabentypen und Folgefehlerbewertung bei Typ 1. |

Der [V5-Quellstand auf GitHub](https://github.com/Vaad-git/Netzplan-Aufgabengenerator-Forschungsprojekt/tree/c3d79bdb147d20376a4d1bcd3413dae245412fd1/Netzplan_Generator_V5) ist im Archiv unverändert erhalten. Die ALADIN-Endpunkte und die Folgefehlerbewertung gehören zum aktuellen Generator V6.

## Lokal starten

Docker Desktop starten und aus dem Repository-Hauptverzeichnis ausführen:

~~~powershell
cd Netzplan_Generator_V6
docker compose up --build
~~~

Die Generator-API ist anschließend unter http://127.0.0.1:8000/health erreichbar. Für die Benutzeroberfläche muss der lokale ALADIN-/Carpet-Stack separat laufen. Falls ein alter V5-Container noch Port 8000 belegt, siehe die Projektanleitung.

## Dokumentation und Archiv

- [Projektanleitung](Netzplan_Generator_V6/README.md) mit Start, Schnittstellen und den Bewertungsregeln beider Aufgabentypen
- [Projektkonzept V6](konzept-netzplangenerator-v6.adoc) mit fachlichem Modell, Umsetzung und offenen Punkten
- [Technische Ablaufübersicht](Netzplan_Generator_V6/docs/Netzplan_Generator_V6_Ablaufuebersicht.adoc)
- [Gemini-Einrichtung](Netzplan_Generator_V6/docs/KI_SETUP.md)
- [V5-Archiv](old/) · [V3 und V4 in der Git-Historie](https://github.com/Vaad-git/Netzplan-Aufgabengenerator-Forschungsprojekt/tree/0729463596733e29726bdd300d18b15e450a1eb8/old)

Die lokale Datei .env und erzeugte SVG-Dateien sind vom Git-Stand ausgeschlossen.
