"""Einfacher Netzplangenerator mit Collection-Zusammenführung."""

import logging
import math
import random
import time

from .vorlagen import VORLAGEN


logger = logging.getLogger(__name__)


# ============================================================
# 1. SCHWIERIGKEITSPROFILE
# ============================================================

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


# ============================================================
# 2. HILFSFUNKTIONEN
# ============================================================


def grade_berechnen(knoten, kanten):
    """Zählt für jeden Vorgang die direkten Vorgänger und Nachfolger."""

    vorgaenger = {knotenname: 0 for knotenname in knoten}
    nachfolger = {knotenname: 0 for knotenname in knoten}

    for von, nach in kanten:
        nachfolger[von] += 1
        vorgaenger[nach] += 1

    return vorgaenger, nachfolger


def struktur_zaehlen(knoten, kanten):
    """Zählt Verzweigungs- und Zusammenführungsvorgänge."""

    vorgaenger, nachfolger = grade_berechnen(knoten, kanten)

    verzweigungen = sum(1 for wert in nachfolger.values() if wert >= 2)
    zusammenfuehrungen = sum(1 for wert in vorgaenger.values() if wert >= 2)

    return verzweigungen, zusammenfuehrungen, vorgaenger, nachfolger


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


# ============================================================
# 3. COLLECTIONS ZUSAMMENFÜHREN
# ============================================================


def collections_zusammenfuehren(knoten, rang, startzahl, endzahl,
                                 soll_verzweigungen, soll_zusammenfuehrungen,
                                 max_vorgaenger, max_nachfolger):
    """Verbindet alle einzelnen Collections zu einer gemeinsamen Collection.

    Jeder Vorgang startet in einer eigenen Collection. Pro Schritt werden
    zwei Collections durch genau eine gerichtete Kante verbunden und vereinigt.
    """

    # Starts und Enden können beim Ergänzen nur noch wegfallen.
    # Die Grundstruktur darf daher mehr als die Zielzahl enthalten.
    paare = [(von, nach) for von in knoten for nach in knoten if rang[von] < rang[nach]]
    vorgaenger, nachfolger = grade_berechnen(knoten, [])
    collections = {name: {name} for name in knoten}
    kanten = []
    restliche_suchstellungen = MAX_SUCHSTELLUNGEN

    def weiterbauen(starts, enden, verzweigungen, zusammenfuehrungen):
        nonlocal restliche_suchstellungen
        if len(kanten) == len(knoten) - 1:
            return kanten.copy()
        if restliche_suchstellungen == 0:
            return None
        restliche_suchstellungen -= 1
        kandidaten = []
        for von, nach in paare:
            if collections[von] is collections[nach]:
                continue
            if nachfolger[von] >= max_nachfolger or vorgaenger[nach] >= max_vorgaenger:
                continue
            if starts == startzahl and vorgaenger[nach] == 0:
                continue
            if enden == endzahl and nachfolger[von] == 0:
                continue
            if verzweigungen == soll_verzweigungen and nachfolger[von] == 1:
                continue
            if zusammenfuehrungen == soll_zusammenfuehrungen and vorgaenger[nach] == 1:
                continue
            kandidaten.append((von, nach))

        # Leicht bevorzugt werden bisher wenig verbundene Vorgänge. Das lässt
        # Platz für spätere Verzweigungen und reduziert vorläufige Starts/Enden.
        kandidaten.sort(key=lambda k: nachfolger[k[0]] + vorgaenger[k[1]] + random.random() * 4)
        for von, nach in kandidaten:
            if not restliche_suchstellungen:
                break
            links, rechts = collections[von], collections[nach]
            vereint = links | rechts
            for name in vereint:
                collections[name] = vereint
            kanten.append((von, nach))
            nachfolger[von] += 1
            vorgaenger[nach] += 1
            ergebnis = weiterbauen(
                starts - (vorgaenger[nach] == 1), enden - (nachfolger[von] == 1),
                verzweigungen + (nachfolger[von] == 2),
                zusammenfuehrungen + (vorgaenger[nach] == 2)
            )
            if ergebnis is not None:
                return ergebnis
            vorgaenger[nach] -= 1
            nachfolger[von] -= 1
            kanten.pop()
            for name in links:
                collections[name] = links
            for name in rechts:
                collections[name] = rechts
        return None

    return weiterbauen(len(knoten), len(knoten), 0, 0)


# ============================================================
# 4. STRUKTUR ERGÄNZEN UND TRANSITIVE REDUNDANZ VERMEIDEN
# ============================================================


def erreichbarkeit_berechnen(reihenfolge, kanten):
    """Ermittelt für jeden Vorgang alle direkt und indirekt erreichbaren Ziele."""
    nachfolger = {name: [] for name in reihenfolge}
    for von, nach in kanten:
        nachfolger[von].append(nach)
    erreichbar = {}
    for von in reversed(reihenfolge):
        ziele = set(nachfolger[von])
        for nach in nachfolger[von]:
            ziele.update(erreichbar[nach])
        erreichbar[von] = ziele
    return erreichbar


def erzeugt_redundanz(kanten, erreichbar, von, nach):
    """Prüft eine neue Kante in einem bisher redundanzfreien Graphen."""
    if nach in erreichbar[von]:
        return True

    # Der neue Umweg kann vor der Zusatzkante beginnen und erst nach ihr enden.
    # Eine bestehende Kante zwischen diesen beiden Endpunkten wäre redundant.
    return any(
        (anfang == von or von in erreichbar[anfang])
        and (ziel == nach or ziel in erreichbar[nach])
        for anfang, ziel in kanten
    )


def struktur_ergaenzen(knoten, kanten, rang, startzahl, endzahl,
                       soll_verzweigungen, soll_zusammenfuehrungen,
                       max_vorgaenger, max_nachfolger, frist):
    """Ergänzt Kanten, bis alle vier Zielzahlen gleichzeitig erreicht sind."""
    reihenfolge = sorted(knoten, key=rang.__getitem__)
    paare = [(von, nach) for von in knoten for nach in knoten if rang[von] < rang[nach]]
    verzweigungen, zusammenfuehrungen, vorgaenger, nachfolger = struktur_zaehlen(knoten, kanten)
    starts = sum(wert == 0 for wert in vorgaenger.values())
    enden = sum(wert == 0 for wert in nachfolger.values())
    aktuelle_kanten = kanten.copy()
    bereits_versuchte_stellungen = set()

    def suchen(starts, enden, verzweigungen, zusammenfuehrungen):
        if time.monotonic() >= frist or len(bereits_versuchte_stellungen) >= MAX_SUCHSTELLUNGEN:
            return None
        if (starts == startzahl and enden == endzahl
                and verzweigungen == soll_verzweigungen
                and zusammenfuehrungen == soll_zusammenfuehrungen):
            return aktuelle_kanten.copy()

        stellung = frozenset(aktuelle_kanten)
        if stellung in bereits_versuchte_stellungen:
            return None
        bereits_versuchte_stellungen.add(stellung)
        erreichbar = erreichbarkeit_berechnen(reihenfolge, aktuelle_kanten)
        kandidaten = []
        moegliche_quellen = set()
        moegliche_ziele = set()
        for von, nach in paare:
            if (von, nach) in stellung:
                continue
            if nachfolger[von] >= max_nachfolger or vorgaenger[nach] >= max_vorgaenger:
                continue
            start_entfaellt = vorgaenger[nach] == 0
            ende_entfaellt = nachfolger[von] == 0
            neue_verzweigung = nachfolger[von] == 1
            neue_zusammenfuehrung = vorgaenger[nach] == 1
            if starts - start_entfaellt < startzahl or enden - ende_entfaellt < endzahl:
                continue
            if (verzweigungen + neue_verzweigung > soll_verzweigungen
                    or zusammenfuehrungen + neue_zusammenfuehrung > soll_zusammenfuehrungen):
                continue
            fortschritt = start_entfaellt + ende_entfaellt + neue_verzweigung + neue_zusammenfuehrung
            if not fortschritt or erzeugt_redundanz(aktuelle_kanten, erreichbar, von, nach):
                continue
            kandidaten.append((fortschritt, von, nach))
            moegliche_quellen.add(von)
            moegliche_ziele.add(nach)

        # Weitere Kanten können blockierte Verbindungen nicht wieder freigeben.
        # Ein fehlender Start- oder Endabbau benötigt jeweils einen eigenen Vorgang.
        if sum(vorgaenger[z] == 0 for z in moegliche_ziele) < starts - startzahl:
            return None
        if sum(nachfolger[q] == 0 for q in moegliche_quellen) < enden - endzahl:
            return None
        if sum(vorgaenger[z] < 2 for z in moegliche_ziele) < soll_zusammenfuehrungen - zusammenfuehrungen:
            return None
        if sum(nachfolger[q] < 2 for q in moegliche_quellen) < soll_verzweigungen - verzweigungen:
            return None

        # Zuerst möglichst viele offene Ziele treffen, bei Gleichstand zufällig.
        random.shuffle(kandidaten)
        kandidaten.sort(key=lambda kandidat: kandidat[0], reverse=True)
        for _, von, nach in kandidaten:
            if time.monotonic() >= frist or len(bereits_versuchte_stellungen) >= MAX_SUCHSTELLUNGEN:
                break
            aktuelle_kanten.append((von, nach))
            nachfolger[von] += 1
            vorgaenger[nach] += 1
            ergebnis = suchen(
                starts - (vorgaenger[nach] == 1), enden - (nachfolger[von] == 1),
                verzweigungen + (nachfolger[von] == 2),
                zusammenfuehrungen + (vorgaenger[nach] == 2)
            )
            if ergebnis is not None:
                return ergebnis
            vorgaenger[nach] -= 1
            nachfolger[von] -= 1
            aktuelle_kanten.pop()
        return None

    return suchen(starts, enden, verzweigungen, zusammenfuehrungen)


def ebenen_ableiten(knoten, kanten, rang):
    """Berechnet die Ebenen ganz am Ende anhand des längsten Weges."""

    nachfolger = {name: [] for name in knoten}
    for von, nach in kanten:
        nachfolger[von].append(nach)

    sortierte_knoten = sorted(knoten, key=lambda name: rang[name])
    abstand = {name: 0 for name in knoten}

    for name in sortierte_knoten:
        for nach in nachfolger[name]:
            abstand[nach] = max(abstand[nach], abstand[name] + 1)

    stufen = [[] for _ in range(max(abstand.values()) + 1)]
    for name in knoten:
        stufen[abstand[name]].append(name)

    for stufe in stufen:
        stufe.sort()

    return stufen


def netzplan_validieren(netzplan):
    """Prüft die wichtigsten Regeln des fertigen Netzplans."""

    knoten = list(netzplan["vorgaenge"])
    kanten = [(k["vorgaenger"], k["nachfolger"]) for k in netzplan["kanten"]]

    if len(knoten) != netzplan["vorgangszahl"] or len(kanten) != netzplan["anzahl_kanten"]:
        raise ValueError("Die Vorgangs- oder Kantenzahl stimmt nicht mit dem Netzplan überein.")

    if len(kanten) != len(set(kanten)):
        raise ValueError("Doppelte Kanten sind nicht erlaubt.")

    for von, nach in kanten:
        if von not in knoten or nach not in knoten or von == nach:
            raise ValueError("Eine Kante ist ungültig.")

    vorgaenger, nachfolger = grade_berechnen(knoten, kanten)

    starts = sorted(name for name in knoten if vorgaenger[name] == 0)
    enden = sorted(name for name in knoten if nachfolger[name] == 0)

    if not starts or not enden:
        raise ValueError("Der Netzplan benötigt mindestens einen Start und ein Ende.")

    if starts != sorted(netzplan["startvorgaenge"]):
        raise ValueError("Die Startvorgänge stimmen nicht mit den Kanten überein.")
    if enden != sorted(netzplan["endvorgaenge"]):
        raise ValueError("Die Endvorgänge stimmen nicht mit den Kanten überein.")

    if any(wert > netzplan["max_vorgaenger"] for wert in vorgaenger.values()):
        raise ValueError("Die maximale Vorgängerzahl wurde überschritten.")
    if any(wert > netzplan["max_nachfolger"] for wert in nachfolger.values()):
        raise ValueError("Die maximale Nachfolgerzahl wurde überschritten.")

    if netzplan["anzahl_verzweigungen"] != sum(wert >= 2 for wert in nachfolger.values()):
        raise ValueError("Die Verzweigungsanzahl ist nicht korrekt.")
    if netzplan["anzahl_zusammenfuehrungen"] != sum(wert >= 2 for wert in vorgaenger.values()):
        raise ValueError("Die Zusammenführungsanzahl ist nicht korrekt.")
    if netzplan["anzahl_verzweigungen"] != netzplan["soll_verzweigungen"]:
        raise ValueError("Die gewünschte Verzweigungsanzahl wurde nicht erreicht.")
    if netzplan["anzahl_zusammenfuehrungen"] != netzplan["soll_zusammenfuehrungen"]:
        raise ValueError("Die gewünschte Zusammenführungsanzahl wurde nicht erreicht.")
    if len(starts) != netzplan["soll_startvorgaenge"]:
        raise ValueError("Die gewünschte Anzahl der Startvorgänge wurde nicht erreicht.")
    if len(enden) != netzplan["soll_endvorgaenge"]:
        raise ValueError("Die gewünschte Anzahl der Endvorgänge wurde nicht erreicht.")

    # Eine topologische Sortierung prüft, dass keine gerichteten Kreisläufe vorliegen.
    rest_vorgaenger = vorgaenger.copy()
    sortiert = []
    warteschlange = list(starts)
    while warteschlange:
        aktuell = warteschlange.pop(0)
        sortiert.append(aktuell)
        for von, nach in kanten:
            if von == aktuell:
                rest_vorgaenger[nach] -= 1
                if rest_vorgaenger[nach] == 0:
                    warteschlange.append(nach)
    if len(sortiert) != len(knoten):
        raise ValueError("Der Netzplan enthält einen gerichteten Kreislauf.")

    # Ein alternativer Pfad enthält mindestens einen Zwischenvorgang.
    erreichbar = erreichbarkeit_berechnen(sortiert, kanten)
    for von, nach in kanten:
        if any(zwischen != nach and nach in erreichbar[zwischen]
               for zwischen in erreichbar[von]):
            raise ValueError(f"Die Kante {von} -> {nach} ist transitiv redundant.")

    # Prüfen, ob alle Vorgänge von einem Start erreichbar sind.
    adjazenz = {name: [] for name in knoten}
    for von, nach in kanten:
        adjazenz[von].append(nach)

    erreichbar = set()
    warteschlange = list(starts)
    while warteschlange:
        aktuell = warteschlange.pop()
        if aktuell not in erreichbar:
            erreichbar.add(aktuell)
            warteschlange.extend(adjazenz[aktuell])

    if erreichbar != set(knoten):
        raise ValueError("Nicht alle Vorgänge sind von einem Startvorgang erreichbar.")

    # Prüfen, ob alle Vorgänge mindestens ein Ende erreichen.
    rueckwaerts = {name: [] for name in knoten}
    for von, nach in kanten:
        rueckwaerts[nach].append(von)

    erreichbar = set()
    warteschlange = list(enden)
    while warteschlange:
        aktuell = warteschlange.pop()
        if aktuell not in erreichbar:
            erreichbar.add(aktuell)
            warteschlange.extend(rueckwaerts[aktuell])

    if erreichbar != set(knoten):
        raise ValueError("Nicht alle Vorgänge führen zu einem Endvorgang.")

    # Die Collections müssen am Ende zu einem gemeinsamen Netz gehören.
    ungerichtet = {name: [] for name in knoten}
    for von, nach in kanten:
        ungerichtet[von].append(nach)
        ungerichtet[nach].append(von)

    verbunden = set()
    warteschlange = [knoten[0]]
    while warteschlange:
        aktuell = warteschlange.pop()
        if aktuell not in verbunden:
            verbunden.add(aktuell)
            warteschlange.extend(ungerichtet[aktuell])

    if verbunden != set(knoten):
        raise ValueError("Der Netzplan besteht aus mehreren unverbundenen Teilen.")

    # Jeder Vorgang muss genau einer berechneten Ebene zugeordnet sein.
    stufen_vorgaenge = [name for stufe in netzplan["stufen"] for name in stufe]
    if len(stufen_vorgaenge) != len(knoten) or set(stufen_vorgaenge) != set(knoten):
        raise ValueError("Die Ebenenzuordnung ist unvollständig.")


# ============================================================
# 6. ÖFFENTLICHE GENERATORFUNKTION
# ============================================================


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
    vorgaenger, nachfolger = grade_berechnen(knoten, kanten)
    startvorgaenge = sorted(name for name in knoten if vorgaenger[name] == 0)
    endvorgaenge = sorted(name for name in knoten if nachfolger[name] == 0)
    stufen = ebenen_ableiten(knoten, kanten, rang)

    vorgaenge = {
        name: {
            "bezeichnung": name,
            "ebene": next(index + 1 for index, stufe in enumerate(stufen) if name in stufe),
        }
        for name in knoten
    }

    verzweigungen, zusammenfuehrungen, _, _ = struktur_zaehlen(knoten, kanten)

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
