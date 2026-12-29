"""Zusammenhängende Grundstruktur und redundanzfreie Ergänzung mit Backtracking."""

import random
import time

from .graph import erreichbarkeit_berechnen, erzeugt_redundanz, grade_berechnen, struktur_zaehlen
from .profile import MAX_SUCHSTELLUNGEN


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
