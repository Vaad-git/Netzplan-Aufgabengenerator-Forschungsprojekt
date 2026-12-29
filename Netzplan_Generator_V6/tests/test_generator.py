"""Struktur-, Redundanz- und Ausgabetests für den Netzplangenerator."""

import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import api
from netzplan.generator import (
    VORLAGEN,
    SCHWIERIGKEITSPROFILE,
    _netzplan_mit_zielwerten,
    netzplan_generieren,
)
from netzplan.graph import erzeugt_redundanz, erreichbarkeit_berechnen, grade_berechnen
from netzplan.profile import parameter_sind_moeglich
from netzplan.validierung import netzplan_validieren
from netzplan.musterloesung import WERTE, musterloesung_berechnen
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

    def test_ein_start_und_ein_ende_mit_verzweigungen(self):
        with patch("netzplan.generator.random", random.Random(42)):
            plan = _netzplan_mit_zielwerten("Mittel", (9, 1, 1, 4, 4))
        netzplan_validieren(plan)
        self.assertEqual(len(plan["startvorgaenge"]), 1)
        self.assertEqual(len(plan["endvorgaenge"]), 1)
        self.assertEqual(plan["anzahl_verzweigungen"], 4)
        self.assertEqual(plan["anzahl_zusammenfuehrungen"], 4)
        self.assertTrue(any(k["art"] == "Strukturergaenzung" for k in plan["kanten"]))

    def test_zusatzkante_ist_selbst_redundant(self):
        kanten = [("A", "B"), ("B", "C"), ("C", "D")]
        erreichbar = erreichbarkeit_berechnen("ABCD", kanten)
        self.assertTrue(erzeugt_redundanz(kanten, erreichbar, "A", "D"))

    def test_zusatzkante_macht_bestehende_kante_redundant(self):
        kanten = [("A", "B"), ("A", "D"), ("C", "D")]
        erreichbar = erreichbarkeit_berechnen("ABCD", kanten)
        self.assertNotIn("C", erreichbar["B"])
        self.assertTrue(erzeugt_redundanz(kanten, erreichbar, "B", "C"))

    def test_zwei_getrennte_pfade_sind_zulaessig(self):
        kanten = [("A", "B"), ("A", "C"), ("B", "D")]
        erreichbar = erreichbarkeit_berechnen("ABCD", kanten)
        self.assertFalse(erzeugt_redundanz(kanten, erreichbar, "C", "D"))

    def test_validierung_erkennt_redundante_kante(self):
        kanten = [("A", "B"), ("B", "C"), ("C", "D"), ("A", "D")]
        plan = {
            "vorgaenge": dict.fromkeys("ABCD"),
            "vorgangszahl": 4,
            "anzahl_kanten": len(kanten),
            "kanten": [{"vorgaenger": v, "nachfolger": n} for v, n in kanten],
            "startvorgaenge": ["A"], "endvorgaenge": ["D"],
            "soll_startvorgaenge": 1, "soll_endvorgaenge": 1,
            "max_vorgaenger": 3, "max_nachfolger": 3,
            "anzahl_verzweigungen": 1, "soll_verzweigungen": 1,
            "anzahl_zusammenfuehrungen": 1, "soll_zusammenfuehrungen": 1,
            "stufen": [["A"], ["B"], ["C"], ["D"]],
        }
        with self.assertRaisesRegex(ValueError, "A -> D ist transitiv redundant"):
            netzplan_validieren(plan)

    def test_neustart_behaelt_alle_zielwerte(self):
        with patch("netzplan.generator.random", random.Random(42)), \
                patch("netzplan.generator.collections_zusammenfuehren", return_value=None) as aufbau, \
                patch("netzplan.generator.MAX_ANLAEUFE", 3):
            with self.assertLogs("netzplan.generator", "WARNING") as protokoll:
                plan = netzplan_generieren("Mittel")
        self.assertIn("Anlauflimit", protokoll.output[0])
        self.assertEqual(plan["schwierigkeitsgrad"], "Mittel")
        self.assertEqual(aufbau.call_count, 3)
        ziele = [aufruf.args[2:] for aufruf in aufbau.call_args_list]
        self.assertEqual(ziele, [ziele[0]] * 3)

    def test_zeitlimit_beendet_suche(self):
        with patch("netzplan.generator.time.monotonic", side_effect=[0, 3, 3]):
            with self.assertLogs("netzplan.generator", "WARNING") as protokoll:
                plan = netzplan_generieren("Einfach")
        self.assertIn("Zeitlimit", protokoll.output[0])
        self.assertEqual(plan["schwierigkeitsgrad"], "Einfach")
        netzplan_validieren(plan)

    def test_regulaere_suche_ohne_vorlage(self):
        with patch("netzplan.generator._netzplan_aus_vorlage") as fallback, \
                patch("netzplan.generator.random", random.Random(42)):
            for name in SCHWIERIGKEITSPROFILE:
                netzplan_validieren(netzplan_generieren(name))
        fallback.assert_not_called()

    def test_fehler_werden_nicht_durch_vorlagen_verdeckt(self):
        with patch("netzplan.generator._netzplan_aus_vorlage") as fallback:
            with self.assertRaises(ValueError):
                netzplan_generieren("Unbekannt")
            with patch("netzplan.generator.collections_zusammenfuehren",
                       side_effect=RuntimeError("Unerwarteter Fehler")):
                with self.assertRaisesRegex(RuntimeError, "Unerwarteter Fehler"):
                    netzplan_generieren()
        fallback.assert_not_called()

    def test_alle_vorlagen_ueber_regulaeren_einstieg(self):
        self.assertEqual(set(VORLAGEN), set(SCHWIERIGKEITSPROFILE))
        for name, vorlagen in VORLAGEN.items():
            profil = SCHWIERIGKEITSPROFILE[name]
            self.assertEqual(len(vorlagen), 5)
            self.assertEqual(len({frozenset(kanten) for _, kanten in vorlagen}), 5)
            for index, (folge, kanten) in enumerate(vorlagen):
                def auswahl(kandidaten):
                    return kandidaten[index] if kandidaten is vorlagen else kandidaten[0]

                with self.subTest(profil=name, vorlage=index + 1), \
                        patch("netzplan.generator.MAX_ANLAEUFE", 0), \
                        patch("netzplan.generator.random.choice", side_effect=auswahl), \
                        self.assertLogs("netzplan.generator", "WARNING") as protokoll:
                    plan = netzplan_generieren(name)
                    netzplan_validieren(plan)
                    self.assertIn(f"Profil {name}, Vorlage {index + 1}", protokoll.output[0])
                    self.assertEqual(plan["schwierigkeitsgrad"], name)
                    self.assertEqual(set(plan["vorgaenge"]), set(folge))
                    self.assertEqual([k["vorgaenger"] + k["nachfolger"] for k in plan["kanten"]], list(kanten))
                    self.assertEqual(sum(k["art"] == "Grundstruktur" for k in plan["kanten"]), len(folge) - 1)
                    for key in ("vorgangszahl", "startvorgaenge", "endvorgaenge",
                                "verzweigungen", "zusammenfuehrungen"):
                        wert = plan[key] if key == "vorgangszahl" else plan[f"soll_{key}"]
                        self.assertTrue(profil[key][0] <= wert <= profil[key][1])
                    for vorgang in plan["vorgaenge"].values():
                        self.assertTrue(profil["dauer"][0] <= vorgang["dauer"] <= profil["dauer"][1])

    def test_vorlage_bleibt_unveraendert_und_dauern_werden_neu_gezogen(self):
        vorlage = VORLAGEN["Einfach"][0]
        with patch("netzplan.generator.MAX_ANLAEUFE", 0), \
                patch("netzplan.generator.random.choice", side_effect=[(1, 1), vorlage] * 2), \
                patch("netzplan.generator.random.randint", side_effect=[6, 1, 1] + [1] * 6
                      + [6, 1, 1] + [5] * 6), self.assertLogs("netzplan.generator"):
            erster = netzplan_generieren()
            dauer = musterloesung_berechnen(erster)["projektdauer"]
            erster["kanten"][0]["nachfolger"] = "X"
            erster["vorgaenge"]["A"]["dauer"] = 99
            erster["stufen"][0].clear()
            zweiter = netzplan_generieren()
        netzplan_validieren(zweiter)
        self.assertEqual([k["vorgaenger"] + k["nachfolger"] for k in zweiter["kanten"]], list(vorlage[1]))
        self.assertEqual(musterloesung_berechnen(zweiter)["projektdauer"], 5 * dauer)

    def test_ungueltige_vorlage_wird_abgewiesen(self):
        with patch("netzplan.generator.MAX_ANLAEUFE", 0), \
                patch.dict(VORLAGEN, {"Einfach": (VORLAGEN["Schwer"][0],)}):
            with self.assertRaisesRegex(ValueError, "Schwierigkeitsprofil"):
                netzplan_generieren()

    def test_fallback_aufgabentypen_bewertung_und_graphviz(self):
        with patch("netzplan.generator.MAX_ANLAEUFE", 0), \
                patch("netzplan.generator.random", random.Random(42)), \
                self.assertLogs("netzplan.generator"), TemporaryDirectory() as ordner:
            for name in SCHWIERIGKEITSPROFILE:
                for typ in ("zeitwerte", "graphisch"):
                    with self.subTest(profil=name, typ=typ):
                        item = api.aladin_item_antwort_erstellen({"schwierigkeitsgrad": name, "aufgabentyp": typ})
                        plan = item["stimuli"]["netzplan"]
                        tabelle = item["stimuli"]["answerTable"]
                        muster = item["solutions"]["referenceSolution"]
                        self.assertEqual(plan["aufgabentyp"], typ)
                        self.assertEqual(muster, musterloesung_berechnen(plan))
                        for zeile in tabelle["rows"]:
                            if zeile["name"]:
                                werte = muster["vorgaenge"][zeile["name"]]
                                zeile.update({feld: werte[feld] for feld in WERTE})
                        ergebnis = api.aladin_antwort_bewerten({"netzplan": plan, "answerTable": tabelle})
                        self.assertEqual(ergebnis["grade"], 100)
                        # Die längsten vollständigen Pfade unabhängig von den Pufferwerten bestimmen.
                        pfade = [[start] for start in plan["startvorgaenge"]]
                        for stufe in plan["stufen"]:
                            for vorgang in stufe:
                                ziele = [k["nachfolger"] for k in plan["kanten"] if k["vorgaenger"] == vorgang]
                                if ziele:
                                    pfade = [pfad + [ziel] for pfad in pfade if pfad[-1] == vorgang
                                             for ziel in ziele] + [pfad for pfad in pfade if pfad[-1] != vorgang]
                        dauern = [sum(plan["vorgaenge"][v]["dauer"] for v in pfad) for pfad in pfade]
                        self.assertEqual(muster["projektdauer"], max(dauern))
                        kritisch = {kante for pfad, dauer in zip(pfade, dauern) if dauer == max(dauern)
                                   for kante in zip(pfad, pfad[1:])}
                        dot = item["solutions"]["dotDescription"]
                        for kante in plan["kanten"]:
                            von, nach = kante["vorgaenger"], kante["nachfolger"]
                            farbe = "#d97706" if (von, nach) in kritisch else "#64748b"
                            self.assertIn(f'"{von}" -> "{nach}" [color="{farbe}"', dot)
                        datei = netzplan_ausgeben(plan, Path(ordner) / "loesung.svg", musterloesung=muster)
                        self.assertIn("<svg", datei.read_text(encoding="utf-8"))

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
