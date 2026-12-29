"""Lokaler Testlauf: Netzplan, Aufgabenstellung und Lösungsvergleich."""

import argparse

from netzplan.konsole import schuelerloesung_auswaehlen, vergleichsergebnis_ausgeben
from netzplan.generator import SCHWIERIGKEITSPROFILE, netzplan_generieren
from netzplan.netzplan_ausgabe import netzplan_ausgeben
from netzplan.aufgabenstellung import (
    aufgabenstellung_generieren,
    grafischen_arbeitsauftrag_anfuegen,
)
from netzplan.ki_aufgabenstellung import (
    aufgabenstellung_mit_ki_generieren,
    bezeichnungen_mit_ki_generieren,
)
from netzplan.musterloesung import (
    musterloesung_berechnen,
    loesung_vergleichen,
)


def main(aufgabentyp="zeitwerte"):
    """Führt einen vollständigen lokalen Testlauf durch."""

    # 1. Netzplan einmal erzeugen.
    profile = list(SCHWIERIGKEITSPROFILE)
    print("SCHWIERIGKEITSGRAD")
    for nummer, profil in enumerate(profile, start=1):
        print(f"{nummer} - {profil}")
    nummern = {str(nummer) for nummer in range(1, len(profile) + 1)}
    while True:
        auswahl = input("Auswahl [1/2/3, Enter = Einfach]: ").strip() or "1"
        if auswahl in nummern:
            break
        print("Ungültige Auswahl. Erlaubte Eingaben: 1, 2 oder 3.")
    plan = netzplan_generieren(profile[int(auswahl) - 1])

    if aufgabentyp == "graphisch":
        print("KI formuliert die Projektbeschreibung ...")
        ki_ergebnis = aufgabenstellung_mit_ki_generieren(plan)
        print("\n" + grafischen_arbeitsauftrag_anfuegen(ki_ergebnis["aufgabenstellung"]))
        return

    # 2. Vorgangsbezeichnungen über die Gemini API erzeugen.
    print("KI erstellt passende Vorgangsbezeichnungen ...")
    try:
        bezeichnungen = bezeichnungen_mit_ki_generieren(plan)
        print("KI-Bezeichnungen wurden erfolgreich erstellt.")
    except RuntimeError as fehler:
        # Der restliche Prototyp bleibt auch ohne laufende KI testbar.
        bezeichnungen = {}
        print("\nHINWEIS: KI-Namensgebung war nicht verfügbar.")
        print(fehler)
        print("Die Aufgabenstellung verwendet stattdessen die IDs A, B, C usw.\n")

    # 3. Grafik, Aufgabenstellung und Musterlösung aus demselben Netzplan erstellen.
    datei = netzplan_ausgeben(plan, bezeichnungen=bezeichnungen)
    aufgabenstellung = aufgabenstellung_generieren(plan, bezeichnungen)
    musterloesung = musterloesung_berechnen(plan)

    print("\nNETZPLAN WURDE ERZEUGT")
    print("Schwierigkeitsgrad:", plan["schwierigkeitsgrad"])
    print("Vorgänge:", plan["vorgangszahl"])
    print("Kanten:", plan["anzahl_kanten"])
    print("Grafik:", datei.resolve())

    print("\n" + aufgabenstellung)
    print("\nSVG-Grafik vor der Eingabe öffnen. Danach die Vorgangswerte erfassen.")

    # 4. Schülerlösung manuell oder über einen Testmodus erstellen.
    schuelerloesung, _ = schuelerloesung_auswaehlen(
        plan, musterloesung, bezeichnungen
    )

    # 5. Schülerlösung mit der Musterlösung vergleichen.
    vergleich = loesung_vergleichen(musterloesung, schuelerloesung)

    # 6. Einzel- und Gesamtergebnis anzeigen.
    vergleichsergebnis_ausgeben(vergleich, bezeichnungen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aufgabentyp", choices=("zeitwerte", "graphisch"), default="zeitwerte")
    argumente = parser.parse_args()
    try:
        main(argumente.aufgabentyp)
    except RuntimeError as fehler:
        parser.exit(1, f"{fehler}\n")
