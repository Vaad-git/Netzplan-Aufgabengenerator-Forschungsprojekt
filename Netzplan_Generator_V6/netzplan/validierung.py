"""Abschlussprüfung für generierte Netzpläne und Vorlagen."""

from .graph import erreichbarkeit_berechnen, grade_berechnen, topologisch_sortieren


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

    ziele = {name: [] for name in knoten}
    for von, nach in kanten:
        ziele[von].append(nach)
    sortiert = topologisch_sortieren(vorgaenger, ziele)

    # Ein alternativer Pfad enthält mindestens einen Zwischenvorgang.
    erreichbar = erreichbarkeit_berechnen(sortiert, kanten)
    for von, nach in kanten:
        if any(zwischen != nach and nach in erreichbar[zwischen]
               for zwischen in erreichbar[von]):
            raise ValueError(f"Die Kante {von} -> {nach} ist transitiv redundant.")

    # In einem endlichen DAG liegt jeder Knoten auf einem Weg von einem
    # Start zu einem Ende. Zusätzlich muss das gesamte Netz zusammenhängen.
    nachbarn = {name: set() for name in knoten}
    for von, nach in kanten:
        nachbarn[von].add(nach)
        nachbarn[nach].add(von)

    verbunden = {knoten[0]}
    offen = [knoten[0]]
    while offen:
        for name in nachbarn[offen.pop()] - verbunden:
            verbunden.add(name)
            offen.append(name)
    if len(verbunden) != len(knoten):
        raise ValueError("Der Netzplan besteht aus mehreren unverbundenen Teilen.")

    # Jeder Vorgang muss genau einer berechneten Ebene zugeordnet sein.
    stufen_vorgaenge = [name for stufe in netzplan["stufen"] for name in stufe]
    if len(stufen_vorgaenge) != len(knoten) or set(stufen_vorgaenge) != set(knoten):
        raise ValueError("Die Ebenenzuordnung ist unvollständig.")
