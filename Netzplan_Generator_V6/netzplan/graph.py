"""Grade, Erreichbarkeit und Ebenen gerichteter Netzpläne."""

from collections import deque


def vorgaenger_ermitteln(netzplan):
    """Sammelt direkte Vorgänger in der Reihenfolge der übergebenen Kanten."""
    vorgaenger = {name: [] for name in netzplan["vorgaenge"]}
    for kante in netzplan["kanten"]:
        vorgaenger[kante["nachfolger"]].append(kante["vorgaenger"])
    return vorgaenger


def topologisch_sortieren(vorgaengerzahlen, nachfolger):
    """Verarbeitet einen Vorgang, sobald alle seine Vorgänger feststehen."""
    rest = vorgaengerzahlen.copy()
    offen = deque(name for name, anzahl in rest.items() if anzahl == 0)
    reihenfolge = []
    while offen:
        aktuell = offen.popleft()
        reihenfolge.append(aktuell)
        for nach in nachfolger[aktuell]:
            rest[nach] -= 1
            if rest[nach] == 0:
                offen.append(nach)

    if len(reihenfolge) != len(rest):
        raise ValueError("Der Netzplan enthält einen gerichteten Kreislauf.")
    return reihenfolge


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
