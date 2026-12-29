"""HTTP-Vertrag der lokalen API und der ALADIN-Endpunkte."""

import json
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import unittest
from unittest.mock import patch

import api
from netzplan.musterloesung import WERTE


class HTTPTests(unittest.TestCase):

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
            with patch("api.aufgabenstellung_mit_ki_generieren", side_effect=RuntimeError(
                "Gemini konnte keine gültige Fließtext-Aufgabenstellung erstellen."
            )):
                with self.assertRaises(HTTPError) as kontext:
                    post("/api/v1/aladin/items", {"params": {"aufgabentyp": "graphisch", "ki_aufgabenstellung": True}})
                with kontext.exception as antwort:
                    self.assertEqual(antwort.code, 502)
                    self.assertIn("Gemini", json.load(antwort)["fehler"])

            for name, profil in profile.items():
                with self.subTest(profil=name), TemporaryDirectory() as ordner:
                    with patch("api.AUSGABE_DATEI", Path(ordner) / "netzplan.svg"):
                        klassisch = post("/api/v1/netzplaene", {"schwierigkeitsgrad": name})
                        self.assertEqual(klassisch["schwierigkeitsgrad"], name)
                        self.assertIn("digraph", klassisch["solutionDotDescription"])
                        with urlopen(url + klassisch["svg_url"], timeout=5) as response:
                            self.assertIn(b"<svg", response.read())

                    for typ in ("zeitwerte", "graphisch"):
                        self._aufgabe_pruefen(post, name, profil, typ)
        finally:
            server.shutdown()
            server_thread.join()
            server.server_close()


    def _aufgabe_pruefen(self, post, name, profil, typ):
        with patch(
            "netzplan.ki_aufgabenstellung._gemini_anfragen",
            side_effect=gemini_antwort,
        ) as fliesstext_ki:
            item = post("/api/v1/aladin/items", {
                "params": {"schwierigkeitsgrad": name, "aufgabentyp": typ,
                           "ki_aufgabenstellung": typ == "graphisch"},
            })
        self.assertEqual(fliesstext_ki.call_count, int(typ == "graphisch"))
        netzplan = item["stimuli"]["netzplan"]
        self.assertEqual(netzplan["schwierigkeitsgrad"], name)
        self.assertEqual(netzplan["aufgabentyp"], typ)
        if typ == "graphisch":
            self.assertEqual(set(netzplan["bezeichnungen"]), set(netzplan["vorgaenge"]))
            self.assertEqual(netzplan["aufgabenstellung"].count("\n\nAufgabe:\n"), 1)
            self.assertIn("\n\nFür die", netzplan["aufgabenstellung"])
        tabelle = item["stimuli"]["answerTable"]
        erwartete_zeilen = (
            profil["vorgangszahl"][1] if typ == "graphisch" else len(netzplan["vorgaenge"])
        )
        self.assertEqual(len(tabelle["rows"]), erwartete_zeilen)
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


def gemini_antwort(_modell, _system_prompt, user_prompt, _schema, **_optionen):
    vorgaenge = json.loads(user_prompt.split("\n", 1)[1])
    namen = {
        v["id"]: f'Prüfung der Komponente {v["id"].lower()}' for v in vorgaenge
    }
    saetze = []
    for v in vorgaenge:
        einheit = "Zeiteinheit" if v["dauer"] == 1 else "Zeiteinheiten"
        saetze.append(
            f'Für die {namen[v["id"]]} ({v["id"]}) sind {v["dauer"]} {einheit} eingeplant.'
        )
    return SimpleNamespace(text=json.dumps({
        "bezeichnungen": namen,
        "aufgabenstellung": "\n\n".join(saetze),
    }))

if __name__ == "__main__":
    unittest.main(verbosity=2)
