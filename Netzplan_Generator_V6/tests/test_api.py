"""Tests für die REST-Vorbereitung des Netzplangenerators."""

import json
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from urllib.request import Request, urlopen
import unittest
from unittest.mock import patch

import api
from netzplan.musterloesung import WERTE


class APIAntwortTests(unittest.TestCase):

    def setUp(self):
        self.plan = {
            "schwierigkeitsgrad": "Einfach",
            "vorgangszahl": 2,
            "anzahl_kanten": 1,
            "vorgaenge": {
                "A": {"bezeichnung": "A", "dauer": 2, "ebene": 1},
                "B": {"bezeichnung": "B", "dauer": 3, "ebene": 2},
            },
            "kanten": [
                {"vorgaenger": "A", "nachfolger": "B", "art": "Grundstruktur"}
            ],
            "startvorgaenge": ["A"],
            "endvorgaenge": ["B"],
            "stufen": [["A"], ["B"]],
        }

    @patch("api.netzplan_ausgeben")
    @patch("api.aufgabenstellung_generieren", return_value="Aufgabentext")
    @patch("api.netzplan_generieren")
    def test_antwort_ohne_ki(self, generator_mock, aufgabe_mock, svg_mock):
        generator_mock.return_value = self.plan

        antwort = api.netzplan_antwort_erstellen()

        self.assertEqual(antwort["bezeichnungen"], {})
        self.assertEqual(antwort["aufgabenstellung"], "Aufgabentext")
        self.assertEqual(antwort["svg_url"], "/api/v1/netzplan.svg")
        generator_mock.assert_called_once_with("Einfach")
        aufgabe_mock.assert_called_once_with(self.plan, {})
        svg_mock.assert_called_once()

    @patch("api.netzplan_ausgeben")
    @patch("api.aufgabenstellung_generieren", return_value="KI-Aufgabentext")
    @patch("api.bezeichnungen_mit_ki_generieren", return_value={"A": "Anlage prüfen", "B": "Produkt verpacken"})
    @patch("api.netzplan_generieren")
    def test_antwort_mit_ki(self, generator_mock, ki_mock, aufgabe_mock, svg_mock):
        generator_mock.return_value = self.plan

        antwort = api.netzplan_antwort_erstellen(ki_bezeichnungen=True)

        self.assertEqual(antwort["bezeichnungen"]["A"], "Anlage prüfen")
        self.assertEqual(antwort["aufgabenstellung"], "KI-Aufgabentext")
        ki_mock.assert_called_once_with(self.plan)
        aufgabe_mock.assert_called_once_with(self.plan, ki_mock.return_value)
        svg_mock.assert_called_once()

    def test_ungueltige_ki_option(self):
        with self.assertRaises(ValueError):
            api.netzplan_antwort_erstellen(ki_bezeichnungen="ja")

    @patch("api.netzplan_ausgeben")
    @patch("api.musterloesung_berechnen")
    @patch("api.aufgabenstellung_generieren", return_value="Aufgabentext")
    @patch("api.netzplan_generieren")
    def test_aladin_item_antwort(self, generator_mock, aufgabe_mock, muster_mock, svg_mock):
        generator_mock.return_value = self.plan
        muster_mock.return_value = {"vorgaenge": {}}

        antwort = api.aladin_item_antwort_erstellen(
            {"schwierigkeitsgrad": "Einfach", "ki_bezeichnungen": False}
        )

        stimuli = antwort["stimuli"]
        self.assertNotIn("netzplanSvg", stimuli)
        self.assertNotIn("svg_url", stimuli["netzplan"])
        self.assertIn('"A" -> "B"', stimuli["netzplan"]["dotDescription"])
        self.assertEqual(stimuli["netzplan"]["aufgabenstellung"], "Aufgabentext")
        self.assertEqual(len(stimuli["answerTable"]["rows"]), 8)
        self.assertEqual(antwort["solutions"]["referenceSolution"], muster_mock.return_value)
        generator_mock.assert_called_once_with("Einfach")
        aufgabe_mock.assert_called_once_with(self.plan, {})
        muster_mock.assert_called_once_with(stimuli["netzplan"])
        svg_mock.assert_not_called()

    def test_aladin_item_rejects_unknown_params(self):
        with self.assertRaisesRegex(ValueError, "Unbekannte Parameter"):
            api.aladin_item_antwort_erstellen({"unknown": True})

    def test_aladin_antwort_bewerten(self):
        netzplan = {
            "vorgaenge": {"A": {"dauer": 2}, "B": {"dauer": 3}},
            "kanten": [{"vorgaenger": "A", "nachfolger": "B"}],
        }
        answer_table = {
            "rows": [
                {"name": "A", "FAZ": 0, "FEZ": 2, "SAZ": 0, "SEZ": 2, "GP": 0},
                {"name": "B", "FAZ": 2, "FEZ": 5, "SAZ": 2, "SEZ": 5, "GP": 0},
                {"name": "", "FAZ": "", "FEZ": "", "SAZ": "", "SEZ": "", "GP": ""},
            ]
        }

        ergebnis = api.aladin_antwort_bewerten(
            {"netzplan": netzplan, "answerTable": answer_table}
        )

        self.assertTrue(ergebnis["details"]["alles_korrekt"])
        self.assertEqual(ergebnis["grade"], 100)
        self.assertEqual(ergebnis["feedbackText"], "Alle Werte sind korrekt.")

    def test_aladin_antwort_bewerten_akzeptiert_numerische_strings(self):
        netzplan = {
            "vorgaenge": {"A": {"dauer": 2}, "B": {"dauer": 3}},
            "kanten": [{"vorgaenger": "A", "nachfolger": "B"}],
        }
        answer_table = {
            "rows": [
                {"name": "A", "FAZ": "0", "FEZ": "2", "SAZ": "0", "SEZ": "2", "GP": "0"},
                {"name": "B", "FAZ": "2", "FEZ": "5", "SAZ": "2", "SEZ": "5", "GP": "0"},
            ]
        }

        ergebnis = api.aladin_antwort_bewerten(
            {"netzplan": netzplan, "answerTable": answer_table}
        )

        self.assertTrue(ergebnis["details"]["alles_korrekt"])
        self.assertEqual(ergebnis["grade"], 100)
    def test_folgefehler_nur_bei_zeitwerten(self):
        daten = {
            "netzplan": {**self.plan, "aufgabentyp": "zeitwerte"},
            "answerTable": {"rows": [
                {"name": "A", "FAZ": 1, "FEZ": 3},
                {"name": "B", "FAZ": 3, "FEZ": 6},
            ]},
        }
        ergebnis = api.aladin_antwort_bewerten(daten)
        self.assertEqual(ergebnis["details"]["punkte"], 1.5)
        self.assertEqual(ergebnis["grade"], 15)
        self.assertIn("#1d4ed8", ergebnis["comparisonDotDescription"])

        daten["netzplan"]["aufgabentyp"] = "graphisch"
        ergebnis = api.aladin_antwort_bewerten(daten)
        self.assertEqual(ergebnis["grade"], 0)
        self.assertNotIn("anzahl_folgefehler", ergebnis["details"])

    def test_aladin_antwort_bewerten_rejects_malformed_plan(self):
        with self.assertRaisesRegex(ValueError, "netzplan.vorgaenge"):
            api.aladin_antwort_bewerten(
                {
                    "netzplan": {"vorgaenge": {"A": {"dauer": 1}}},
                    "answerTable": {"rows": []},
                }
            )

    def test_aladin_antwort_bewerten_zaehlt_eingaben_in_leeren_zeilen(self):
        netzplan = {
            "vorgaenge": {"A": {"dauer": 2}},
            "kanten": [],
        }
        ergebnis = api.aladin_antwort_bewerten(
            {
                "netzplan": netzplan,
                "answerTable": {
                    "rows": [
                        {"name": "A", "FAZ": 0, "FEZ": 2, "SAZ": 0, "SEZ": 2, "GP": 0},
                        {"name": "", "FAZ": 1, "FEZ": "", "SAZ": "", "SEZ": "", "GP": ""},
                    ]
                },
            }
        )

        self.assertFalse(ergebnis["details"]["alles_korrekt"])
        self.assertEqual(
            ergebnis["details"]["zusaetzliche_vorgaenge"],
            ["Zusätzliche Zeile 2"],
        )

    def test_aladin_http_routes(self):
        expected_item = {"stimuli": {"netzplan": {}}, "solutions": {}}
        expected_grade = {"feedbackText": "0 von 5 Werten richtig (0.0 %)", "grade": 0}
        server = HTTPServer(("127.0.0.1", 0), api.APIHandler)
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.start()

        def post(path, payload):
            request = Request(
                f"http://127.0.0.1:{server.server_port}{path}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                return json.loads(response.read())

        try:
            with (
                patch("api.aladin_item_antwort_erstellen", return_value=expected_item),
                patch("api.aladin_antwort_bewerten", return_value=expected_grade),
            ):
                self.assertEqual(
                    post("/api/v1/aladin/items", {"params": {"schwierigkeitsgrad": "Einfach"}}),
                    expected_item,
                )
                self.assertEqual(
                    post("/api/v1/aladin/grade", {"netzplan": {}, "answerTable": {}}),
                    expected_grade,
                )

            url = f"http://127.0.0.1:{server.server_port}"
            with urlopen(f"{url}/api/v1/profile", timeout=5) as response:
                profile = json.load(response)
            self.assertEqual(
                {name: profil["vorgangszahl"] for name, profil in profile.items()},
                {"Einfach": [6, 8], "Mittel": [9, 12], "Schwer": [13, 16]},
            )
            for name, profil in profile.items():
                with self.subTest(profil=name), TemporaryDirectory() as ordner:
                    with patch("api.AUSGABE_DATEI", Path(ordner) / "netzplan.svg"):
                        klassisch = post("/api/v1/netzplaene", {"schwierigkeitsgrad": name})
                        self.assertEqual(klassisch["schwierigkeitsgrad"], name)
                        self.assertIn("digraph", klassisch["solutionDotDescription"])
                        with urlopen(url + klassisch["svg_url"], timeout=5) as response:
                            self.assertIn(b"<svg", response.read())

                    for typ in ("zeitwerte", "graphisch"):
                        item = post("/api/v1/aladin/items", {
                            "params": {"schwierigkeitsgrad": name, "aufgabentyp": typ},
                        })
                        netzplan = item["stimuli"]["netzplan"]
                        self.assertEqual(netzplan["schwierigkeitsgrad"], name)
                        self.assertEqual(netzplan["aufgabentyp"], typ)
                        tabelle = item["stimuli"]["answerTable"]
                        self.assertEqual(len(tabelle["rows"]), profil["vorgangszahl"][1])
                        self.assertEqual(
                            {row["name"] for row in tabelle["rows"] if row["name"]},
                            set(netzplan["vorgaenge"]),
                        )
                        self.assertEqual(len({row["rowKey"] for row in tabelle["rows"]}),
                                         len(tabelle["rows"]))
                        sollwerte = item["solutions"]["referenceSolution"]["vorgaenge"]
                        for row in tabelle["rows"]:
                            if row["name"]:
                                self.assertEqual(row["dauer"], netzplan["vorgaenge"][row["name"]]["dauer"])
                                row.update({wert: sollwerte[row["name"]][wert] for wert in WERTE})
                            else:
                                self.assertEqual(row["dauer"], "")
                                self.assertTrue(all(row[wert] == "" for wert in WERTE))

                        ergebnis = post("/api/v1/aladin/grade", {
                            "netzplan": netzplan, "answerTable": tabelle,
                        })
                        self.assertEqual(ergebnis["grade"], 100)
                        self.assertEqual(ergebnis["details"]["anzahl_richtig"], len(sollwerte) * len(WERTE))
        finally:
            server.shutdown()
            server_thread.join()
            server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
