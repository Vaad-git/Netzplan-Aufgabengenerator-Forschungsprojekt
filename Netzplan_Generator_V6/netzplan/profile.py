"""Profilbereiche, Suchgrenzen und notwendige Bedingungen für die Zielauswahl."""

import math


SCHWIERIGKEITSPROFILE = {
    "Einfach": {
        "vorgangszahl": (6, 8),
        "dauer": (1, 5),
        "startvorgaenge": (1, 2),
        "endvorgaenge": (1, 2),
        "verzweigungen": (1, 2),
        "zusammenfuehrungen": (1, 2),
        "max_vorgaenger": 3,
        "max_nachfolger": 3,
    },
    "Mittel": {
        "vorgangszahl": (9, 12),
        "dauer": (1, 10),
        "startvorgaenge": (1, 3),
        "endvorgaenge": (1, 3),
        "verzweigungen": (2, 4),
        "zusammenfuehrungen": (2, 4),
        "max_vorgaenger": 3,
        "max_nachfolger": 3,
    },
    "Schwer": {
        "vorgangszahl": (13, 16),
        "dauer": (1, 15),
        "startvorgaenge": (2, 4),
        "endvorgaenge": (2, 4),
        "verzweigungen": (4, 6),
        "zusammenfuehrungen": (4, 6),
        "max_vorgaenger": 4,
        "max_nachfolger": 4,
    },
}

# Je Suchphase und Anlauf begrenzt, damit ungünstige Zustände nicht
# den gesamten Generierungslauf blockieren.
MAX_SUCHSTELLUNGEN = 256
MAX_ANLAEUFE = 1000
MAX_SUCHZEIT = 2.0


def parameter_sind_moeglich(anzahl, startzahl, endzahl, verzweigungen, zusammenfuehrungen,
                            max_vorgaenger, max_nachfolger):
    """Prüft einfache mathematische Bedingungen für die Profilwerte."""

    if startzahl + endzahl > anzahl:
        return False
    if verzweigungen > min(anzahl - endzahl, anzahl - 2):
        return False
    if zusammenfuehrungen > min(anzahl - startzahl, anzahl - 2):
        return False
    if startzahl > 1 and max_vorgaenger < 2:
        return False
    if endzahl > 1 and max_nachfolger < 2:
        return False
    if verzweigungen > 0 and max_nachfolger < 2:
        return False
    if zusammenfuehrungen > 0 and max_vorgaenger < 2:
        return False

    # Mehrere Enden benötigen genügend Verzweigungen.
    minimum_verzweigungen = math.ceil((endzahl - 1) / (max_nachfolger - 1)) if endzahl > 1 else 0
    # Mehrere Starts benötigen genügend Zusammenführungen.
    minimum_zusammenfuehrungen = math.ceil((startzahl - 1) / (max_vorgaenger - 1)) if startzahl > 1 else 0

    if verzweigungen < minimum_verzweigungen:
        return False
    if zusammenfuehrungen < minimum_zusammenfuehrungen:
        return False

    # Notwendige Grad-Bedingung für einen zusammenhängenden gerichteten Graphen.
    kleinster_unterschied = verzweigungen - zusammenfuehrungen * (max_vorgaenger - 1)
    groesster_unterschied = verzweigungen * (max_nachfolger - 1) - zusammenfuehrungen
    benoetigter_unterschied = endzahl - startzahl

    if not kleinster_unterschied <= benoetigter_unterschied <= groesster_unterschied:
        return False

    # Ein zusammenhängendes Netz braucht mindestens n - 1 Kanten.
    maximale_kantenzahl = min(
        anzahl - endzahl + verzweigungen * (max_nachfolger - 1),
        anzahl - startzahl + zusammenfuehrungen * (max_vorgaenger - 1),
    )
    return maximale_kantenzahl >= anzahl - 1
