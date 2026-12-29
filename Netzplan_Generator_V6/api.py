"""REST-Schnittstelle für die Erzeugung von Netzplanaufgaben."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess

from netzplan.generator import SCHWIERIGKEITSPROFILE, netzplan_generieren
from netzplan.aufgabenstellung import (
    aufgabenstellung_generieren,
    grafischen_arbeitsauftrag_anfuegen,
)
from netzplan.ki_aufgabenstellung import (
    aufgabenstellung_mit_ki_generieren,
    bezeichnungen_mit_ki_generieren,
)
from netzplan.aladin_bewertung import aladin_antwort_bewerten
from netzplan.musterloesung import musterloesung_berechnen
from netzplan.netzplan_ausgabe import netzplan_ausgeben, netzplan_dot_beschreibung

PROJEKTORDNER = Path(__file__).resolve().parent
AUSGABE_DATEI = PROJEKTORDNER / "ausgaben" / "netzplan.svg"
AUSGABE_DATEI.parent.mkdir(parents=True, exist_ok=True)
ALADIN_TABELLENSPALTEN = [
    {"name": "name", "label": "Vorgang", "field": "name"},
    {"name": "dauer", "label": "Dauer", "field": "dauer"},
    {"name": "FAZ", "label": "FAZ", "field": "FAZ"},
    {"name": "FEZ", "label": "FEZ", "field": "FEZ"},
    {"name": "SAZ", "label": "SAZ", "field": "SAZ"},
    {"name": "SEZ", "label": "SEZ", "field": "SEZ"},
    {"name": "GP", "label": "Puffer", "field": "GP"},
]


def netzplan_daten_erstellen(
    schwierigkeitsgrad="Einfach", ki_bezeichnungen=False, aufgabentyp="zeitwerte",
    *, ki_aufgabenstellung=False,
):
    """Erzeugt die vollständigen strukturierten Netzplandaten ohne Bilddatei."""

    if not isinstance(schwierigkeitsgrad, str):
        raise ValueError("Der Schwierigkeitsgrad muss als Text angegeben werden.")
    if not isinstance(ki_bezeichnungen, bool):
        raise ValueError("ki_bezeichnungen muss true oder false sein.")
    if not isinstance(ki_aufgabenstellung, bool):
        raise ValueError("ki_aufgabenstellung muss true oder false sein.")
    if aufgabentyp not in {"zeitwerte", "graphisch"}:
        raise ValueError("Der Aufgabentyp muss 'zeitwerte' oder 'graphisch' sein.")

    if ki_aufgabenstellung and aufgabentyp != "graphisch":
        raise ValueError("Eine KI-Aufgabenstellung ist nur für Aufgabentyp 2 verfügbar.")

    plan = netzplan_generieren(schwierigkeitsgrad)
    if ki_aufgabenstellung:
        ki_ergebnis = aufgabenstellung_mit_ki_generieren(plan)
        bezeichnungen = ki_ergebnis["bezeichnungen"]
        aufgabenstellung = grafischen_arbeitsauftrag_anfuegen(ki_ergebnis["aufgabenstellung"])
    else:
        bezeichnungen = bezeichnungen_mit_ki_generieren(plan) if ki_bezeichnungen else {}
        if aufgabentyp == "graphisch":
            aufgabenstellung = aufgabenstellung_generieren(plan, bezeichnungen, aufgabentyp="graphisch")
        else:
            aufgabenstellung = aufgabenstellung_generieren(plan, bezeichnungen)
    return {
        **plan,
        "aufgabentyp": aufgabentyp,
        "bezeichnungen": bezeichnungen,
        "aufgabenstellung": aufgabenstellung,
        "dotDescription": netzplan_dot_beschreibung(plan, bezeichnungen),
    }


def netzplan_antwort_erstellen(
    schwierigkeitsgrad="Einfach", ki_bezeichnungen=False, aufgabentyp="zeitwerte",
    *, ki_aufgabenstellung=False,
):
    """Erzeugt Netzplan und Aufgabenstellung samt lokaler SVG-Testgrafik."""

    netzplan = netzplan_daten_erstellen(
        schwierigkeitsgrad, ki_bezeichnungen, aufgabentyp,
        ki_aufgabenstellung=ki_aufgabenstellung,
    )
    netzplan_ausgeben(netzplan, AUSGABE_DATEI, bezeichnungen=netzplan["bezeichnungen"])
    musterloesung = musterloesung_berechnen(netzplan)
    return {
        **netzplan,
        "solutionDotDescription": netzplan_dot_beschreibung(
            netzplan, musterloesung=musterloesung
        ),
        "svg_url": "/api/v1/netzplan.svg",
    }

def aladin_item_antwort_erstellen(params):
    """Erzeugt ItemContent im HTTP-Workflow-Format von ALADIN."""

    if not isinstance(params, dict):
        raise ValueError("params muss ein JSON-Objekt sein.")

    erlaubte_parameter = {"schwierigkeitsgrad", "ki_bezeichnungen", "aufgabentyp", "ki_aufgabenstellung"}
    unbekannte_parameter = sorted(set(params) - erlaubte_parameter)
    if unbekannte_parameter:
        raise ValueError(
            f"Unbekannte Parameter: {', '.join(unbekannte_parameter)}"
        )

    netzplan = netzplan_daten_erstellen(
        params.get("schwierigkeitsgrad", "Einfach"),
        params.get("ki_bezeichnungen", False),
        params.get("aufgabentyp", "zeitwerte"),
        ki_aufgabenstellung=params.get("ki_aufgabenstellung", False),
    )
    musterloesung = musterloesung_berechnen(netzplan)
    solution_dot_description = netzplan_dot_beschreibung(
        netzplan, musterloesung=musterloesung
    )
    tabellenzeilen = []
    zeilennamen = sorted(netzplan["vorgaenge"])
    if netzplan["aufgabentyp"] == "graphisch":
        profil = SCHWIERIGKEITSPROFILE[netzplan["schwierigkeitsgrad"]]
        zeilennamen = [chr(ord("A") + index) for index in range(profil["vorgangszahl"][1])]
    for name in zeilennamen:
        vorgang = netzplan["vorgaenge"].get(name)
        tabellenzeilen.append(
            {
                "rowKey": name,
                "name": name if vorgang else "",
                "dauer": vorgang["dauer"] if vorgang else "",
                "FAZ": "",
                "FEZ": "",
                "SAZ": "",
                "SEZ": "",
                "GP": "",
            }
        )

    return {
        "stimuli": {
            "netzplan": netzplan,
            "answerTable": {
                "columns": ALADIN_TABELLENSPALTEN,
                "rows": tabellenzeilen,
            },
        },
        "solutions": {
            "referenceSolution": musterloesung,
            "dotDescription": solution_dot_description,
        },
    }


class APIHandler(BaseHTTPRequestHandler):
    """Verarbeitet die REST-Endpunkte des Entwicklungsprototyps."""

    def do_GET(self):
        if self.path == "/health":
            self.json_antwort({"status": "ok"})
        elif self.path == "/api/v1/profile":
            self.json_antwort(SCHWIERIGKEITSPROFILE)
        elif self.path == "/api/v1/netzplan.svg":
            self.svg_antwort()
        else:
            self.json_antwort({"fehler": "Endpunkt nicht gefunden."}, 404)

    def do_POST(self):
        if self.path not in ("/api/v1/aladin/items", "/api/v1/aladin/grade", "/api/v1/netzplaene"):
            self.json_antwort({"fehler": "Endpunkt nicht gefunden."}, 404)
            return

        try:
            laenge = int(self.headers.get("Content-Length", "0"))
            if not 0 <= laenge <= 65536:
                self.json_antwort({"fehler": "Die Anfrage ist zu groß oder ungültig."}, 413)
                return
            text = self.rfile.read(laenge).decode("utf-8")
            daten = json.loads(text) if text else {}
            if not isinstance(daten, dict):
                raise ValueError("Der Anfrageinhalt muss ein JSON-Objekt sein.")
            antwort = self._post_verarbeiten(daten)
        except (UnicodeDecodeError, json.JSONDecodeError) as fehler:
            self.json_antwort({"fehler": f"Ungültiger JSON-Anfrageinhalt: {fehler}"}, 400)
        except ValueError as fehler:
            self.json_antwort({"fehler": str(fehler)}, 400)
        except RuntimeError as fehler:
            if self.path == "/api/v1/aladin/grade":
                raise
            self.json_antwort({"fehler": str(fehler)}, 502)
        except Exception as fehler:
            if self.path == "/api/v1/netzplaene":
                self.json_antwort({"fehler": "Die Netzplanaufgabe konnte nicht erstellt werden."}, 500)
            elif self.path == "/api/v1/aladin/items" and isinstance(fehler, (OSError, subprocess.SubprocessError)):
                self.json_antwort({"fehler": f"Die Netzplanaufgabe konnte nicht erstellt werden: {fehler}"}, 500)
            else:
                raise
        else:
            self.json_antwort(antwort)

    def _post_verarbeiten(self, daten):
        if self.path == "/api/v1/aladin/items":
            return aladin_item_antwort_erstellen(daten.get("params", {}))
        if self.path == "/api/v1/aladin/grade":
            return aladin_antwort_bewerten(daten)
        return netzplan_antwort_erstellen(
            daten.get("schwierigkeitsgrad", "Einfach"),
            daten.get("ki_bezeichnungen", False),
            daten.get("aufgabentyp", "zeitwerte"),
            ki_aufgabenstellung=daten.get("ki_aufgabenstellung", False),
        )

    def svg_antwort(self):
        """Gibt die zuletzt erzeugte SVG-Datei zurück."""

        if not AUSGABE_DATEI.exists():
            self.json_antwort({"fehler": "Es wurde noch kein Netzplan erzeugt."}, 404)
            return

        inhalt = AUSGABE_DATEI.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
        self.send_header("Content-Length", str(len(inhalt)))
        self.end_headers()
        self.wfile.write(inhalt)

    def json_antwort(self, daten, status=200):
        inhalt = json.dumps(daten, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(inhalt)))
        self.end_headers()
        self.wfile.write(inhalt)

    def log_message(self, format_string, *args):
        """Unterdrückt Standard-Zugriffslogs des einfachen Entwicklungsservers."""

        return


if __name__ == "__main__":
    print("Netzplangenerator-API: http://localhost:8000")
    HTTPServer(("0.0.0.0", 8000), APIHandler).serve_forever()
