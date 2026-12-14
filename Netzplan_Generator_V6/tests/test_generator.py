"""Wenige grundlegende Tests für den Netzplangenerator."""

import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from netzplan.generator import (
    SCHWIERIGKEITSPROFILE,
    collections_zusammenfuehren,
    grade_berechnen,
    netzplan_generieren,
    netzplan_validieren,
    parameter_sind_moeglich,
)
from netzplan.netzplan_ausgabe import netzplan_ausgeben


class NetzplanTests(unittest.TestCase):
    def test_generierung_aller_profile(self):
        for name, profil in SCHWIERIGKEITSPROFILE.items():
            unterschiedliche_kantenmengen = set()
            with self.subTest(profil=name), patch("netzplan.generator.random", random.Random(42)):
                for _ in range(35):
                    plan = netzplan_generieren(name)
                    netzplan_validieren(plan)
                    kanten = [(k["vorgaenger"], k["nachfolger"]) for k in plan["kanten"]]
                    vorgaenger, nachfolger = grade_berechnen(plan["vorgaenge"], kanten)
                    werte = {
                        "vorgangszahl": len(plan["vorgaenge"]),
                        "startvorgaenge": sum(wert == 0 for wert in vorgaenger.values()),
                        "endvorgaenge": sum(wert == 0 for wert in nachfolger.values()),
                        "verzweigungen": sum(wert >= 2 for wert in nachfolger.values()),
                        "zusammenfuehrungen": sum(wert >= 2 for wert in vorgaenger.values()),
                    }
                    self.assertEqual(plan["schwierigkeitsgrad"], name)
                    self.assertEqual(plan["vorgangszahl"], werte["vorgangszahl"])
                    for parameter, wert in werte.items():
                        minimum, maximum = profil[parameter]
                        self.assertTrue(minimum <= wert <= maximum, (parameter, wert))
                        if parameter != "vorgangszahl":
                            self.assertEqual(wert, plan[f"soll_{parameter}"])
                    self.assertLessEqual(max(vorgaenger.values()), profil["max_vorgaenger"])
                    self.assertLessEqual(max(nachfolger.values()), profil["max_nachfolger"])
                    for vorgang in plan["vorgaenge"].values():
                        self.assertTrue(profil["dauer"][0] <= vorgang["dauer"] <= profil["dauer"][1])
                    unterschiedliche_kantenmengen.add(frozenset(kanten))
                self.assertGreater(len(unterschiedliche_kantenmengen), 1)

    def test_unmoegliche_parameterkombinationen(self):
        self.assertFalse(parameter_sind_moeglich(6, 4, 3, 1, 1, 4, 4))
        self.assertFalse(parameter_sind_moeglich(6, 1, 3, 4, 2, 4, 4))
        self.assertFalse(parameter_sind_moeglich(6, 3, 1, 2, 4, 4, 4))
        self.assertTrue(parameter_sind_moeglich(16, 4, 4, 6, 6, 4, 4))

    def test_grundstruktur_mit_einem_start_und_ende(self):
        rang = {name: index for index, name in enumerate("CBADEFGHI")}
        kanten = collections_zusammenfuehren(sorted(rang), rang, 1, 1, 4, 4, 3, 3)
        self.assertEqual(kanten, list(zip("CBADEFGH", "BADEFGHI")))

    def test_graphviz_ausgabe_aller_profile(self):
        with TemporaryDirectory() as ordner:
            for name in SCHWIERIGKEITSPROFILE:
                with self.subTest(profil=name):
                    plan = netzplan_generieren(name)
                    datei = netzplan_ausgeben(plan, Path(ordner) / f"{name}.svg")
                    svg = datei.read_text(encoding="utf-8")
                    self.assertIn("<svg", svg)
                    for kennung in plan["vorgaenge"]:
                        self.assertIn(f"<title>{kennung}</title>", svg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
