
"""Tests für die Berechnung und den Vergleich der Musterlösung."""

import unittest

from netzplan.musterloesung import folgefehler_bewerten, musterloesung_berechnen, loesung_vergleichen


class FolgefehlerTests(unittest.TestCase):
    def bewerten(self, eingaben, dauern):
        namen = list(dauern)
        netzplan = {
            "vorgaenge": {name: {"dauer": dauer} for name, dauer in dauern.items()},
            "kanten": [
                {"vorgaenger": von, "nachfolger": nach}
                for von, nach in zip(namen, namen[1:])
            ],
        }
        vergleich = loesung_vergleichen(musterloesung_berechnen(netzplan), {"vorgaenge": eingaben})
        return folgefehler_bewerten(netzplan, vergleich)

    def test_vorwaertsrechnung_trotz_tippfehler_und_zweite_ursache(self):
        ergebnis = self.bewerten({
            "A": {"FAZ": 4, "FEZ": 6, "GP": 0},
            "B": {"FAZ": 6, "FEZ": 9},
            "C": {"FAZ": 99, "FEZ": 10},
            "D": {"FAZ": 10, "FEZ": 12},
            "E": {"FAZ": 20, "FEZ": 21},
        }, {"A": 2, "B": 3, "C": 1, "D": 2, "E": 1})
        werte = {name: vorgang["werte"] for name, vorgang in ergebnis["vorgaenge"].items()}
        self.assertEqual(ergebnis["anzahl_richtig"], 1)
        self.assertEqual(ergebnis["anzahl_folgefehler"], 7)
        self.assertEqual(ergebnis["punkte"], 4.5)
        for name, feld in [("A", "FAZ"), ("C", "FAZ"), ("E", "FAZ"), ("A", "SAZ")]:
            self.assertFalse(werte[name][feld].get("folgefehler", False))
        self.assertTrue(werte["A"]["GP"]["richtig"])
        self.assertEqual(werte["D"]["FAZ"]["muster"], 6)
        self.assertTrue(werte["D"]["FAZ"]["folgefehler"])

    def test_rueckwaertsrechnung_und_puffer(self):
        ergebnis = self.bewerten({
            "A": {"FAZ": 0, "SEZ": 4, "SAZ": 2, "GP": 2},
            "B": {"SEZ": 7, "SAZ": 4},
        }, {"A": 2, "B": 3})
        self.assertFalse(ergebnis["vorgaenge"]["B"]["werte"]["SEZ"].get("folgefehler", False))
        self.assertTrue(ergebnis["vorgaenge"]["A"]["werte"]["GP"]["folgefehler"])
        self.assertEqual(ergebnis["punkte"], 3.0)

    def test_puffer_aus_zwei_falschen_zwischenwerten(self):
        ergebnis = self.bewerten({
            "B": {"FAZ": 3, "SAZ": 6, "GP": 3},
        }, {"A": 2, "B": 3})
        self.assertTrue(ergebnis["vorgaenge"]["B"]["werte"]["GP"]["folgefehler"])
        self.assertEqual(ergebnis["punkte"], 0.5)


class MusterloesungTests(unittest.TestCase):

    def setUp(self):
        # Fest vorgegebener Netzplan zum Testen.
        self.netzplan = {
            "vorgaenge": {
                "A": {"dauer": 6},
                "B": {"dauer": 3},
                "C": {"dauer": 5},
                "D": {"dauer": 4},
                "E": {"dauer": 2},
                "F": {"dauer": 4},
                "G": {"dauer": 2},
            },
            "kanten": [
                {"vorgaenger": "A", "nachfolger": "C"},
                {"vorgaenger": "A", "nachfolger": "D"},
                {"vorgaenger": "B", "nachfolger": "E"},
                {"vorgaenger": "C", "nachfolger": "F"},
                {"vorgaenger": "D", "nachfolger": "F"},
                {"vorgaenger": "E", "nachfolger": "F"},
                {"vorgaenger": "F", "nachfolger": "G"},
            ]
        }

        # Die von Hand berechnete Musterlösung.
        self.erwartete_werte = {
            "A": {"FAZ": 0, "FEZ": 6, "SAZ": 0, "SEZ": 6, "GP": 0},
            "B": {"FAZ": 0, "FEZ": 3, "SAZ": 6, "SEZ": 9, "GP": 6},
            "C": {"FAZ": 6, "FEZ": 11, "SAZ": 6, "SEZ": 11, "GP": 0},
            "D": {"FAZ": 6, "FEZ": 10, "SAZ": 7, "SEZ": 11, "GP": 1},
            "E": {"FAZ": 3, "FEZ": 5, "SAZ": 9, "SEZ": 11, "GP": 6},
            "F": {"FAZ": 11, "FEZ": 15, "SAZ": 11, "SEZ": 15, "GP": 0},
            "G": {"FAZ": 15, "FEZ": 17, "SAZ": 15, "SEZ": 17, "GP": 0},
        }

        self.musterloesung = musterloesung_berechnen(self.netzplan)

    def test_musterloesung_berechnen(self):
        self.assertEqual(self.musterloesung["projektdauer"], 17)
        self.assertEqual(
            self.musterloesung["vorgaenge"],
            self.erwartete_werte
        )

    def test_alle_schuelerwerte_richtig(self):
        schuelerloesung = {
            "vorgaenge": {
                name: werte.copy()
                for name, werte in self.erwartete_werte.items()
            }
        }

        ergebnis = loesung_vergleichen(
            self.musterloesung,
            schuelerloesung
        )

        self.assertEqual(ergebnis["anzahl_richtig"], 35)
        self.assertEqual(ergebnis["anzahl_werte"], 35)
        self.assertTrue(ergebnis["alles_korrekt"])

    def test_ein_falscher_wert(self):
        schuelerloesung = {
            "vorgaenge": {
                name: werte.copy()
                for name, werte in self.erwartete_werte.items()
            }
        }

        # SAZ von Vorgang D absichtlich falsch eintragen.
        schuelerloesung["vorgaenge"]["D"]["SAZ"] = 6

        ergebnis = loesung_vergleichen(
            self.musterloesung,
            schuelerloesung
        )

        self.assertEqual(ergebnis["anzahl_richtig"], 34)
        self.assertFalse(
            ergebnis["vorgaenge"]["D"]["werte"]["SAZ"]["richtig"]
        )
        self.assertFalse(ergebnis["alles_korrekt"])

    def test_fehlender_wert(self):
        schuelerloesung = {
            "vorgaenge": {
                name: werte.copy()
                for name, werte in self.erwartete_werte.items()
            }
        }

        # FAZ von Vorgang A nicht eintragen.
        del schuelerloesung["vorgaenge"]["A"]["FAZ"]

        ergebnis = loesung_vergleichen(
            self.musterloesung,
            schuelerloesung
        )

        self.assertEqual(ergebnis["anzahl_richtig"], 34)
        self.assertFalse(
            ergebnis["vorgaenge"]["A"]["werte"]["FAZ"]["richtig"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
