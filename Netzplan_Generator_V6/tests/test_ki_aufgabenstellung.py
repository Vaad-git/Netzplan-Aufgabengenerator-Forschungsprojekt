"""Tests der Aufbereitung und Validierung für die KI-Namensgebung."""

from copy import deepcopy
import json
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from netzplan.ki_validierung import _bezeichnungen_validieren, _fliesstext_validieren
from netzplan.ki_aufgabenstellung import (
    _netzplan_fuer_ki_aufbereiten,
    aufgabenstellung_mit_ki_generieren,
    bezeichnungen_mit_ki_generieren,
)


class KINamensgebungTests(unittest.TestCase):

    def setUp(self):
        self.netzplan = {
            "vorgaenge": {
                "A": {"dauer": 5, "ebene": 1},
                "B": {"dauer": 2, "ebene": 2},
                "C": {"dauer": 4, "ebene": 2},
                "D": {"dauer": 3, "ebene": 3},
            },
            "kanten": [
                {"vorgaenger": "A", "nachfolger": "B"},
                {"vorgaenger": "A", "nachfolger": "C"},
                {"vorgaenger": "B", "nachfolger": "D"},
                {"vorgaenger": "C", "nachfolger": "D"},
            ],
        }

    def test_netplan_wird_mit_ebenen_und_abhaengigkeiten_aufbereitet(self):
        daten = _netzplan_fuer_ki_aufbereiten(self.netzplan)
        vorgang_d = next(item for item in daten if item["id"] == "D")

        self.assertEqual(vorgang_d["dauer"], 3)
        self.assertEqual(vorgang_d["ebene"], 3)
        self.assertEqual(vorgang_d["direkte_vorgaenger"], ["B", "C"])
        self.assertEqual(vorgang_d["direkte_nachfolger"], [])

    def test_gueltige_bezeichnungen(self):
        namen = {"A": "Anlage vorbereiten", "B": "Material prüfen"}
        ergebnis = _bezeichnungen_validieren(namen, ["A", "B"])
        self.assertEqual(ergebnis, namen)

    def test_fehlende_id_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            _bezeichnungen_validieren({"A": "Anlage vorbereiten"}, ["A", "B"])

    def test_doppelte_bezeichnung_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            _bezeichnungen_validieren(
                {"A": "Material prüfen", "B": "Material prüfen"},
                ["A", "B"],
            )

    def test_leere_bezeichnung_wird_abgelehnt(self):
        with self.assertRaises(ValueError):
            _bezeichnungen_validieren({"A": "   "}, ["A"])

    def test_fehlender_api_schluessel_wird_erkannt(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                bezeichnungen_mit_ki_generieren(self.netzplan)


class KIFliesstextTests(unittest.TestCase):
    def setUp(self):
        self.netzplan = {
            "vorgaenge": {
                "A": {"dauer": 2, "ebene": 1},
                "B": {"dauer": 1, "ebene": 2},
                "C": {"dauer": 3, "ebene": 2},
            },
            "kanten": [
                {"vorgaenger": "A", "nachfolger": "B"},
                {"vorgaenger": "A", "nachfolger": "C"},
            ],
        }
        self.bezeichnungen = {
            "A": "Gartenfläche vermessen",
            "B": "Beete anlegen",
            "C": "Wege pflastern",
        }
        self.text = (
            "Für einen Gemeinschaftsgarten vermisst das Team zunächst die Gartenfläche (A). "
            "Dafür sind zwei Zeiteinheiten vorgesehen.\n\n"
            "Sobald die Vermessung abgeschlossen ist, kann eine Gruppe in einer Zeiteinheit "
            "die Beete anlegen (B), während eine andere die Wege pflastert (C) "
            "und dafür 3 Zeiteinheiten braucht."
        )
        self.antwort = {"bezeichnungen": self.bezeichnungen.copy(), "aufgabenstellung": self.text}

    def test_gueltige_gemini_antwort_mit_schema_und_unveraendertem_plan(self):
        vorher = deepcopy(self.netzplan)
        generate_content = Mock(return_value=SimpleNamespace(text=json.dumps(self.antwort)))
        client = Mock()
        client.__enter__ = Mock(return_value=SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content)
        ))
        client.__exit__ = Mock()
        types = SimpleNamespace(
            GenerateContentConfig=dict, HttpOptions=dict, HttpRetryOptions=dict
        )
        genai = SimpleNamespace(Client=Mock(return_value=client), types=types)
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=True),
            patch.dict(sys.modules, {"google": SimpleNamespace(genai=genai), "google.genai": genai}),
        ):
            ergebnis = aufgabenstellung_mit_ki_generieren(self.netzplan)

        self.assertEqual(ergebnis, self.antwort)
        self.assertEqual(self.netzplan, vorher)
        generate_content.assert_called_once()
        konfiguration = generate_content.call_args.kwargs["config"]
        self.assertEqual(konfiguration["response_mime_type"], "application/json")
        self.assertGreater(konfiguration["max_output_tokens"], 1024)
        schema = konfiguration["response_json_schema"]
        self.assertEqual(set(schema["required"]), {"bezeichnungen", "aufgabenstellung"})
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["properties"]["bezeichnungen"]["required"], ["A", "B", "C"])
        self.assertFalse(schema["properties"]["bezeichnungen"]["additionalProperties"])
        self.assertIn('"direkte_vorgaenger": ["A"]', generate_content.call_args.kwargs["contents"])
        self.assertNotIn("musterloesung", generate_content.call_args.kwargs["contents"])
        self.assertIn("Stilbeispiel, keine Eingabedaten", konfiguration["system_instruction"])
        self.assertNotIn("Projektanforderungen erfassen", generate_content.call_args.kwargs["contents"])

    def test_unzulaessige_fliesstexte(self):
        faelle = {
            "leer": "",
            "Vorgang fehlt": self.text.replace(" (C)", ""),
            "Kennung unbekannt": self.text.replace("(C)", "(Z)"),
            "Kennung in Verweis unbekannt": self.text + " Danach kommt [ZZ].",
            "Altes Klammerformat": self.text.replace("(A)", "(A, 2 Zeiteinheiten)"),
            "Falsche Zahl": self.text.replace("3 Zeiteinheiten", "4 Zeiteinheiten"),
            "Falsches Zahlwort": self.text.replace("zwei Zeiteinheiten", "vierzehn Zeiteinheiten"),
            "Dauer fehlt": self.text.replace("Dafür sind zwei Zeiteinheiten vorgesehen.", ""),
            "Dauer verwechselt": self.text.replace(
                "in einer Zeiteinheit", "in drei Zeiteinheiten"
            ).replace("3 Zeiteinheiten", "eine Zeiteinheit"),
            "Dauer über Absatz hinweg": self.text.replace(
                "(A). Dafür", "(A).\n\nDafür"
            ),
            "Dauer bei Wiederholung": self.text + " Die Beete (B) brauchen eine Zeiteinheit.",
            "Dauer als Wartezeit": self.text.replace("in einer Zeiteinheit", "nach einer Zeiteinheit"),
            "Dauer fälschlich für mehrere Vorgänge": self.text.replace(
                "in einer Zeiteinheit", "in jeweils einer Zeiteinheit"
            ),
            "Selbstabhaengigkeit": self.text + " Wenn Beete anlegen beendet ist, beginnt Beete anlegen.",
            "Dauer widerspricht": self.text + " Das Pflastern dauert 4 Tage.",
            "Dauer widerspricht ohne Ziffer": self.text + " Das Pflastern dauert vier Zeiteinheiten.",
            "Stichpunkte": "- " + self.text,
            "Tabelle": "| Vorgang | Dauer |\n" + self.text,
            "Lösung": self.text + " Der kritische Pfad ist sofort klar.",
            "Arbeitsauftrag": self.text + "\n\nAufgabe: Zeichnen Sie das Ergebnis.",
            "Gleichzeitigkeit": self.text + " Beide Arbeiten müssen gleichzeitig beginnen.",
        }
        for fall, text in faelle.items():
            with self.subTest(fall=fall), self.assertRaises(ValueError):
                _fliesstext_validieren(text, self.netzplan["vorgaenge"], self.bezeichnungen)

    def test_unabhaengige_startvorgaenge_gehoeren_in_verschiedene_absaetze(self):
        vorgaenge = self.netzplan["vorgaenge"]
        startvorgaenge = ["A", "B"]
        self.assertEqual(
            _fliesstext_validieren(self.text, vorgaenge, self.bezeichnungen, startvorgaenge),
            self.text,
        )
        with self.assertRaisesRegex(ValueError, "späteren Absätzen"):
            _fliesstext_validieren(
                self.text.replace("\n\n", " "), vorgaenge, self.bezeichnungen, startvorgaenge
            )

    def test_bereits_erwaehnte_kennung_ist_ein_verweis(self):
        text = self.text + " Die Beete (B) sind Teil des Gemeinschaftsgartens."
        self.assertEqual(_fliesstext_validieren(text, self.netzplan["vorgaenge"], self.bezeichnungen), text)

    def test_dauer_vor_kennungen_und_ausgeschriebene_groessere_zahlen(self):
        vorgaenge = {
            "A": {"dauer": 15},
            "B": {"dauer": 12},
        }
        bezeichnungen = {"A": "Fläche vermessen", "B": "Beete anlegen"}
        text = (
            "Fünfzehn Zeiteinheiten nimmt die Vermessung der Fläche (A) in Anspruch.\n\n"
            "Anschließend folgt die Anlage der Beete (B). Dafür sind zwölf Zeiteinheiten eingeplant."
        )
        self.assertEqual(_fliesstext_validieren(text, vorgaenge, bezeichnungen), text)

    @patch("netzplan.ki_aufgabenstellung._gemini_anfragen")
    def test_formaler_fehler_kann_einmal_korrigiert_werden(self, gemini):
        gemini.side_effect = [
            SimpleNamespace(text="kein JSON"),
            SimpleNamespace(text=json.dumps(self.antwort)),
        ]
        self.assertEqual(aufgabenstellung_mit_ki_generieren(self.netzplan), self.antwort)
        self.assertEqual(gemini.call_count, 2)
        self.assertIn("formal ungültig", gemini.call_args.args[2])

    @patch("netzplan.ki_aufgabenstellung._gemini_anfragen")
    def test_wiederholt_ungueltige_antwort_wird_gemeldet(self, gemini):
        faelle = [
            {"bezeichnungen": self.bezeichnungen},
            {**self.antwort, "bezeichnungen": {"A": "Plan erstellen"}},
            {**self.antwort, "bezeichnungen": {**self.bezeichnungen, "X": "Test durchführen"}},
            {**self.antwort, "bezeichnungen": {**self.bezeichnungen, "B": self.bezeichnungen["A"]}},
            {**self.antwort, "bezeichnungen": {**self.bezeichnungen, "B": " "}},
            {**self.antwort, "aufgabenstellung": " "},
            {**self.antwort, "aufgabenstellung": None},
        ]
        antworten = [json.dumps(fall) for fall in faelle]
        antworten.extend(["", "kein JSON", json.dumps(self.antwort).replace(
            '"A":', '"A": "Andere Bezeichnung", "A":', 1
        )])
        for antwort in antworten:
            with self.subTest(antwort=antwort):
                gemini.reset_mock()
                gemini.return_value = SimpleNamespace(text=antwort)
                with self.assertRaisesRegex(RuntimeError, "Fließtext-Aufgabenstellung"):
                    aufgabenstellung_mit_ki_generieren(self.netzplan)
                self.assertEqual(gemini.call_count, 2)

    def test_fehlender_api_schluessel(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                aufgabenstellung_mit_ki_generieren(self.netzplan)

    def test_api_ausfall_wird_nicht_wiederholt(self):
        genai = SimpleNamespace(Client=Mock(side_effect=OSError("Verbindung unterbrochen")),
                                types=SimpleNamespace(HttpOptions=dict, HttpRetryOptions=dict))
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=True),
            patch.dict(sys.modules, {"google": SimpleNamespace(genai=genai), "google.genai": genai}),
            self.assertRaisesRegex(RuntimeError, "Gemini API ist fehlgeschlagen"),
        ):
            aufgabenstellung_mit_ki_generieren(self.netzplan)
        genai.Client.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
