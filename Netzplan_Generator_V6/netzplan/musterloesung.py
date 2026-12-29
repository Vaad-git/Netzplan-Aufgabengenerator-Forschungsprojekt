"""Berechnet die Musterlösung und vergleicht sie mit einer Schülerlösung."""

from .zeitrechnung import _netzplan_berechnen, _netzstruktur

# Die fünf Werte, die für jeden Vorgang berechnet und verglichen werden.
WERTE = ("FAZ", "FEZ", "SAZ", "SEZ", "GP")


def musterloesung_berechnen(netzplan):
    """Berechnet FAZ, FEZ, SAZ, SEZ und Gesamtpuffer für alle Vorgänge."""

    return _netzplan_berechnen(netzplan["vorgaenge"], _netzstruktur(netzplan), {})


def _eingabewert_normalisieren(wert):
    """Wandelt eine Zahl als Text in eine ganze Zahl um."""

    if isinstance(wert, str):
        try:
            return int(wert.strip())
        except ValueError:
            return None

    return wert


def loesung_vergleichen(musterloesung, schuelerloesung):
    """Vergleicht jeden Schülerwert einzeln mit der Musterlösung."""

    muster_vorgaenge = musterloesung["vorgaenge"]
    schueler_vorgaenge = schuelerloesung.get("vorgaenge", {})

    ergebnisse = {}
    anzahl_richtig = 0
    anzahl_werte = len(muster_vorgaenge) * len(WERTE)

    # Alle Vorgänge der Musterlösung durchgehen.
    for name, musterwerte in muster_vorgaenge.items():

        # Falls ein Vorgang fehlt, ist seine Schülerlösung zunächst leer.
        schuelerwerte = schueler_vorgaenge.get(name, {})

        wert_ergebnisse = {}
        vorgang_richtig = 0

        # Jeden der fünf Werte einzeln vergleichen.
        for wert in WERTE:

            musterwert = musterwerte[wert]
            schuelerwert = _eingabewert_normalisieren(
                schuelerwerte.get(wert)
            )

            richtig = schuelerwert == musterwert

            wert_ergebnisse[wert] = {
                "muster": musterwert,
                "schueler": schuelerwert,
                "richtig": richtig
            }

            if richtig:
                anzahl_richtig += 1
                vorgang_richtig += 1

        ergebnisse[name] = {
            "werte": wert_ergebnisse,
            "anzahl_richtig": vorgang_richtig,
            "anzahl_werte": len(WERTE)
        }

    # Prüfen, ob der Schüler zusätzliche, unbekannte Vorgänge eingetragen hat.
    zusaetzliche_vorgaenge = sorted(
        set(schueler_vorgaenge) - set(muster_vorgaenge)
    )

    # Anteil der richtigen Werte berechnen.
    prozent = (
        round(anzahl_richtig / anzahl_werte * 100, 2)
        if anzahl_werte else 0.0
    )

    return {
        "vorgaenge": ergebnisse,
        "anzahl_richtig": anzahl_richtig,
        "anzahl_werte": anzahl_werte,
        "prozent_richtig": prozent,
        "zusaetzliche_vorgaenge": zusaetzliche_vorgaenge,
        "alles_korrekt": (
            anzahl_richtig == anzahl_werte
            and not zusaetzliche_vorgaenge
        )
    }



def folgefehler_bewerten(netzplan, vergleich):
    """Ergänzt den exakten Vergleich für den vorgegebenen Netzplan um Teilpunkte."""
    zeitfelder = {"FAZ", "FEZ", "SAZ", "SEZ"}
    eingaben = {
        (name, feld): zeile
        for name, vorgang in vergleich["vorgaenge"].items()
        for feld, zeile in vorgang["werte"].items()
        if type(zeile["schueler"]) is int
    }
    fehler = {position: zeile for position, zeile in eingaben.items() if not zeile["richtig"]}
    ursachen = [position for position in fehler if position[1] in zeitfelder]
    folgefehler = set()

    if ursachen:
        struktur = _netzstruktur(netzplan)
        vorgaenge = netzplan["vorgaenge"]

        def prueflauf(vorgaben, ursache=None):
            pruefwerte = _netzplan_berechnen(vorgaenge, struktur, vorgaben)["vorgaenge"]
            for position, zeile in fehler.items():
                name, feld = position
                if position != ursache and pruefwerte[name][feld] == zeile["schueler"]:
                    folgefehler.add(position)

        # Erst jede Ursache isoliert bis zum Ende verfolgen. Ein Tippfehler auf
        # dem Rechenweg überschreibt dabei keine bereits plausible Fortsetzung.
        for ursache in ursachen:
            prueflauf({ursache: fehler[ursache]["schueler"]}, ursache)

        # Danach die tatsächlich eingetragenen Zwischenwerte gemeinsam prüfen.
        # Das erfasst neue Ursachen und das Zusammenlaufen mehrerer Rechenwege.
        # Jeder Wert wird geprüft, bevor er als Vorgabe für spätere Werte gilt.
        prueflauf({
            position: zeile["schueler"]
            for position, zeile in eingaben.items()
            if position[1] in zeitfelder
        })

    for name, feld in folgefehler:
        vergleich["vorgaenge"][name]["werte"][feld]["folgefehler"] = True

    vergleich["anzahl_folgefehler"] = len(folgefehler)
    punkte = vergleich["anzahl_richtig"] + 0.5 * len(folgefehler)
    vergleich["punkte"] = punkte
    vergleich["prozent_mit_folgefehlern"] = (
        round(punkte / vergleich["anzahl_werte"] * 100, 2)
        if vergleich["anzahl_werte"] else 0.0
    )
    return vergleich
