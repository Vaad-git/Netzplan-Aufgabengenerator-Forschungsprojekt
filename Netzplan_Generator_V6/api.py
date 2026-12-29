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
from netzplan.musterloesung import folgefehler_bewerten, loesung_vergleichen, musterloesung_berechnen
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


def zeitwert_normalisieren(wert):
    """Konvertiert numerische UI-Strings vor dem bestehenden Soll-Ist-Vergleich."""

    if isinstance(wert, str) and wert.strip():
        try:
            return int(wert.strip())
        except ValueError:
            return wert
    return wert


def aladin_antwort_bewerten(daten):
    """Bewertet die Tabellenantwort mit der vorhandenen Musterlösungslogik."""

    if not isinstance(daten, dict):
        raise ValueError("Der Anfrageinhalt muss ein JSON-Objekt sein.")
    netzplan = daten.get("netzplan")
    answer_table = daten.get("answerTable")
    if not isinstance(netzplan, dict) or not isinstance(answer_table, dict):
        raise ValueError("netzplan und answerTable müssen JSON-Objekte sein.")
    rows = answer_table.get("rows")
    vorgaenge = netzplan.get("vorgaenge")
    kanten = netzplan.get("kanten")
    if (
        not isinstance(rows, list)
        or not isinstance(vorgaenge, dict)
        or not isinstance(kanten, list)
    ):
        raise ValueError(
            "netzplan.vorgaenge, netzplan.kanten und answerTable.rows sind erforderlich."
        )
    if any(
        not isinstance(name, str)
        or not isinstance(vorgang, dict)
        or not isinstance(vorgang.get("dauer"), int)
        for name, vorgang in vorgaenge.items()
    ):
        raise ValueError("netzplan.vorgaenge enthält ungültige Vorgänge.")
    if any(
        not isinstance(kante, dict)
        or not isinstance(kante.get("vorgaenger"), str)
        or not isinstance(kante.get("nachfolger"), str)
        for kante in kanten
    ):
        raise ValueError("netzplan.kanten enthält ungültige Kanten.")

    schueler_vorgaenge = {}
    zeitwerte = ("FAZ", "FEZ", "SAZ", "SEZ", "GP")
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"Tabellenzeile {index + 1} muss ein JSON-Objekt sein.")
        name = row.get("name")
        hat_eingaben = any(row.get(wert) not in (None, "") for wert in zeitwerte)
        if not isinstance(name, str) or not name.strip():
            if not hat_eingaben:
                continue
            name = f"Zusätzliche Zeile {index + 1}"
        elif name in schueler_vorgaenge:
            name = f"{name} (doppelt)"
        schueler_vorgaenge[name] = {wert: zeitwert_normalisieren(row.get(wert)) for wert in zeitwerte}

    musterloesung = musterloesung_berechnen(netzplan)
    solution_dot_description = netzplan_dot_beschreibung(
        netzplan,
        bezeichnungen=netzplan.get("bezeichnungen", {}),
        musterloesung=musterloesung,
    )
    ergebnis = loesung_vergleichen(
        musterloesung,
        {"vorgaenge": schueler_vorgaenge},
    )
    feedback_text = (
        "Alle Werte sind korrekt."
        if ergebnis["alles_korrekt"]
        else (
            f'{ergebnis["anzahl_richtig"]} von {ergebnis["anzahl_werte"]} '
            f'Werten richtig ({ergebnis["prozent_richtig"]} %).'
        )
    )
    grade = ergebnis["prozent_richtig"]
    if netzplan.get("aufgabentyp") == "zeitwerte":
        folgefehler_bewerten(netzplan, ergebnis)
        grade = ergebnis["prozent_mit_folgefehlern"]
        if ergebnis["anzahl_folgefehler"]:
            feedback_text = (
                f'{ergebnis["punkte"]:g} von {ergebnis["anzahl_werte"]} Punkten '
                f'({grade:g} %). Folgefehler mit Teilpunkten: {ergebnis["anzahl_folgefehler"]}.'
            )
    return {
        "feedbackText": feedback_text,
        "grade": grade,
        "details": ergebnis,
        "solutionDotDescription": solution_dot_description,
        "comparisonDotDescription": netzplan_dot_beschreibung(
            netzplan,
            musterloesung=musterloesung,
            vergleich=ergebnis,
        ),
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
        if self.path == "/api/v1/aladin/items":
            try:
                laenge = int(self.headers.get("Content-Length", "0"))
                if laenge < 0 or laenge > 65536:
                    self.json_antwort(
                        {"fehler": "Die Anfrage ist zu groß oder ungültig."},
                        413,
                    )
                    return

                text = self.rfile.read(laenge).decode("utf-8")
                daten = json.loads(text) if text else {}
                if not isinstance(daten, dict):
                    raise ValueError("Der Anfrageinhalt muss ein JSON-Objekt sein.")

                antwort = aladin_item_antwort_erstellen(daten.get("params", {}))
            except (UnicodeDecodeError, json.JSONDecodeError) as fehler:
                self.json_antwort(
                    {"fehler": f"Ungültiger JSON-Anfrageinhalt: {fehler}"},
                    400,
                )
                return
            except ValueError as fehler:
                self.json_antwort({"fehler": str(fehler)}, 400)
                return
            except RuntimeError as fehler:
                self.json_antwort({"fehler": str(fehler)}, 502)
                return
            except (OSError, subprocess.SubprocessError) as fehler:
                self.json_antwort(
                    {
                        "fehler": (
                            "Die Netzplanaufgabe konnte nicht erstellt werden: "
                            f"{fehler}"
                        )
                    },
                    500,
                )
                return

            self.json_antwort(antwort)
            return

        if self.path == "/api/v1/aladin/grade":
            try:
                laenge = int(self.headers.get("Content-Length", "0"))
                if laenge < 0 or laenge > 65536:
                    self.json_antwort(
                        {"fehler": "Die Anfrage ist zu groß oder ungültig."},
                        413,
                    )
                    return

                text = self.rfile.read(laenge).decode("utf-8")
                daten = json.loads(text) if text else {}
                antwort = aladin_antwort_bewerten(daten)
            except (UnicodeDecodeError, json.JSONDecodeError) as fehler:
                self.json_antwort(
                    {"fehler": f"Ungültiger JSON-Anfrageinhalt: {fehler}"},
                    400,
                )
                return
            except ValueError as fehler:
                self.json_antwort({"fehler": str(fehler)}, 400)
                return

            self.json_antwort(antwort)
            return

        if self.path != "/api/v1/netzplaene":
            self.json_antwort({"fehler": "Endpunkt nicht gefunden."}, 404)
            return

        try:
            laenge = int(self.headers.get("Content-Length", "0"))
            if laenge < 0 or laenge > 65536:
                self.json_antwort({"fehler": "Die Anfrage ist zu groß oder ungültig."}, 413)
                return

            text = self.rfile.read(laenge).decode("utf-8")
            daten = json.loads(text) if text else {}
            if not isinstance(daten, dict):
                raise ValueError("Der Anfrageinhalt muss ein JSON-Objekt sein.")

            schwierigkeitsgrad = daten.get("schwierigkeitsgrad", "Einfach")
            ki_bezeichnungen = daten.get("ki_bezeichnungen", False)
            antwort = netzplan_antwort_erstellen(
                schwierigkeitsgrad,
                ki_bezeichnungen,
                daten.get("aufgabentyp", "zeitwerte"),
                ki_aufgabenstellung=daten.get("ki_aufgabenstellung", False),
            )

        except (UnicodeDecodeError, json.JSONDecodeError) as fehler:
            self.json_antwort({"fehler": f"Ungültiger JSON-Anfrageinhalt: {fehler}"}, 400)
            return
        except ValueError as fehler:
            self.json_antwort({"fehler": str(fehler)}, 400)
            return
        except RuntimeError as fehler:
            self.json_antwort({"fehler": str(fehler)}, 502)
            return
        except Exception:
            self.json_antwort({"fehler": "Die Netzplanaufgabe konnte nicht erstellt werden."}, 500)
            return

        self.json_antwort(antwort)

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
