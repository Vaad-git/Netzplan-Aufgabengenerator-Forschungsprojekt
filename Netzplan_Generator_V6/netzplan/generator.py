"""Steuert Zielauswahl, Suchanläufe, Vorlagen und Aufbau des fertigen Netzplans."""

import logging
import random
import time

from .graph import ebenen_ableiten, struktur_zaehlen
from .profile import MAX_ANLAEUFE, MAX_SUCHZEIT, SCHWIERIGKEITSPROFILE, parameter_sind_moeglich
from .struktur import collections_zusammenfuehren, struktur_ergaenzen
from .validierung import netzplan_validieren
from .vorlagen import VORLAGEN

logger = logging.getLogger(__name__)


def netzplan_generieren(schwierigkeitsgrad="Einfach"):
    """Erzeugt einen Netzplan anhand des gewählten Schwierigkeitsprofils."""

    if schwierigkeitsgrad not in SCHWIERIGKEITSPROFILE:
        raise ValueError("Unbekannter Schwierigkeitsgrad.")

    profil = SCHWIERIGKEITSPROFILE[schwierigkeitsgrad]

    anzahl = random.randint(*profil["vorgangszahl"])
    startzahl = random.randint(*profil["startvorgaenge"])
    endzahl = random.randint(*profil["endvorgaenge"])
    moegliche_zielwerte = []
    for verzweigungen in range(profil["verzweigungen"][0], profil["verzweigungen"][1] + 1):
        for zusammenfuehrungen in range(profil["zusammenfuehrungen"][0], profil["zusammenfuehrungen"][1] + 1):
            if parameter_sind_moeglich(
                anzahl, startzahl, endzahl, verzweigungen, zusammenfuehrungen,
                profil["max_vorgaenger"], profil["max_nachfolger"]
            ):
                moegliche_zielwerte.append((verzweigungen, zusammenfuehrungen))

    if not moegliche_zielwerte:
        raise ValueError("Keine zulässigen Strukturparameter für dieses Profil.")
    zielwerte = (anzahl, startzahl, endzahl, *random.choice(moegliche_zielwerte))
    return _netzplan_mit_zielwerten(schwierigkeitsgrad, zielwerte)


def _netzplan_mit_zielwerten(schwierigkeitsgrad, zielwerte):
    """Wiederholt nur den Strukturaufbau. Die einmal gezogenen Ziele bleiben fest."""
    profil = SCHWIERIGKEITSPROFILE[schwierigkeitsgrad]
    anzahl, startzahl, endzahl, soll_verzweigungen, soll_zusammenfuehrungen = zielwerte
    knoten = [chr(ord("A") + i) for i in range(anzahl)]
    frist = time.monotonic() + MAX_SUCHZEIT
    for _ in range(MAX_ANLAEUFE):
        if time.monotonic() >= frist:
            break
        # Die topologische Reihenfolge wird zufällig festgelegt.
        rangfolge = knoten.copy()
        random.shuffle(rangfolge)
        rang = {name: index for index, name in enumerate(rangfolge)}

        # Zuerst die einzelnen Collections zu einer gemeinsamen Collection verbinden.
        grundkanten = collections_zusammenfuehren(
            knoten, rang, startzahl, endzahl,
            soll_verzweigungen, soll_zusammenfuehrungen,
            profil["max_vorgaenger"], profil["max_nachfolger"]
        )

        if grundkanten is None:
            continue

        kanten = struktur_ergaenzen(
            knoten, grundkanten, rang, startzahl, endzahl,
            soll_verzweigungen, soll_zusammenfuehrungen,
            profil["max_vorgaenger"], profil["max_nachfolger"], frist
        )

        if kanten is None:
            continue

        return _netzplan_erstellen(schwierigkeitsgrad, zielwerte, rang, grundkanten, kanten)

    grund = "Zeitlimit" if time.monotonic() >= frist else "Anlauflimit"
    return _netzplan_aus_vorlage(schwierigkeitsgrad, grund)


def _netzplan_aus_vorlage(schwierigkeitsgrad, grund):
    """Verwendet erst nach erschöpfter Suche eine Struktur desselben Profils."""
    vorlagen = VORLAGEN[schwierigkeitsgrad]
    vorlage = random.choice(vorlagen)
    reihenfolge, verbindungen = vorlage
    rang = {name: index for index, name in enumerate(reihenfolge)}
    knoten = sorted(rang)
    kanten = [(von, nach) for von, nach in verbindungen]
    if len(knoten) != len(reihenfolge) or any(rang[von] >= rang[nach] for von, nach in kanten):
        raise ValueError("Ungültige Vorgangsreihenfolge in der Netzplanvorlage.")

    verzweigungen, zusammenfuehrungen, vorgaenger, nachfolger = struktur_zaehlen(knoten, kanten)
    zielwerte = (
        len(knoten), sum(wert == 0 for wert in vorgaenger.values()),
        sum(wert == 0 for wert in nachfolger.values()), verzweigungen, zusammenfuehrungen,
    )
    profil = SCHWIERIGKEITSPROFILE[schwierigkeitsgrad]
    parameter = ("vorgangszahl", "startvorgaenge", "endvorgaenge", "verzweigungen", "zusammenfuehrungen")
    if any(not profil[name][0] <= wert <= profil[name][1] for name, wert in zip(parameter, zielwerte)):
        raise ValueError("Die Netzplanvorlage liegt außerhalb des Schwierigkeitsprofils.")

    # Die ersten n - 1 Kanten stammen aus der ursprünglichen Collection-Phase.
    plan = _netzplan_erstellen(schwierigkeitsgrad, zielwerte, rang, kanten[:len(knoten) - 1], kanten)
    logger.warning("Netzplan-Fallback nach %s: Profil %s, Vorlage %d",
                   grund, schwierigkeitsgrad, vorlagen.index(vorlage) + 1)
    return plan


def _netzplan_erstellen(schwierigkeitsgrad, zielwerte, rang, grundkanten, kanten):
    """Erzeugt für beide Wege dieselben Metadaten und validiert vor der Dauervergabe."""
    profil = SCHWIERIGKEITSPROFILE[schwierigkeitsgrad]
    anzahl, startzahl, endzahl, soll_verzweigungen, soll_zusammenfuehrungen = zielwerte
    knoten = sorted(rang)
    verzweigungen, zusammenfuehrungen, vorgaenger, nachfolger = struktur_zaehlen(knoten, kanten)
    startvorgaenge = sorted(name for name in knoten if vorgaenger[name] == 0)
    endvorgaenge = sorted(name for name in knoten if nachfolger[name] == 0)
    stufen = ebenen_ableiten(knoten, kanten, rang)

    ebene = {name: nummer for nummer, stufe in enumerate(stufen, 1) for name in stufe}
    vorgaenge = {
        name: {
            "bezeichnung": name,
            "ebene": ebene[name],
        }
        for name in knoten
    }

    netzplan = {
        "schwierigkeitsgrad": schwierigkeitsgrad,
        "vorgangszahl": anzahl,
        "anzahl_kanten": len(kanten),
        "vorgaenge": vorgaenge,
        "kanten": [
            {
                "vorgaenger": von,
                "nachfolger": nach,
                "art": "Grundstruktur" if (von, nach) in grundkanten else "Strukturergaenzung",
            }
            for von, nach in kanten
        ],
        "startvorgaenge": startvorgaenge,
        "endvorgaenge": endvorgaenge,
        "anzahl_verzweigungen": verzweigungen,
        "anzahl_zusammenfuehrungen": zusammenfuehrungen,
        "soll_startvorgaenge": startzahl,
        "soll_endvorgaenge": endzahl,
        "soll_verzweigungen": soll_verzweigungen,
        "soll_zusammenfuehrungen": soll_zusammenfuehrungen,
        "max_vorgaenger": profil["max_vorgaenger"],
        "max_nachfolger": profil["max_nachfolger"],
        "stufen": stufen,
        "stufenzahl": len(stufen),
    }

    netzplan_validieren(netzplan)
    for vorgang in vorgaenge.values():
        vorgang["dauer"] = random.randint(*profil["dauer"])
    return netzplan
