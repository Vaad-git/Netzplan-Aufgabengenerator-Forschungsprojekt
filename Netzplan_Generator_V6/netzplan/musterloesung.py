
"""Berechnet die Musterlösung und vergleicht sie mit einer Schülerlösung."""

# Die fünf Werte, die für jeden Vorgang berechnet und verglichen werden.
WERTE = ("FAZ", "FEZ", "SAZ", "SEZ", "GP")


# ============================================================
# 1. MUSTERLÖSUNG BERECHNEN
# ============================================================

def musterloesung_berechnen(netzplan):
    """Berechnet FAZ, FEZ, SAZ, SEZ und Gesamtpuffer für alle Vorgänge."""

    return _netzplan_berechnen(netzplan["vorgaenge"], _netzstruktur(netzplan), {})


def _netzstruktur(netzplan):
    vorgaenge = netzplan["vorgaenge"]
    kanten = netzplan["kanten"]

    if not vorgaenge:
        raise ValueError("Der Netzplan enthält keine Vorgänge.")

    # Für jeden Vorgang seine direkten Vorgänger und Nachfolger sammeln.
    vorgaenger = {name: [] for name in vorgaenge}
    nachfolger = {name: [] for name in vorgaenge}
    vorhandene_kanten = set()

    for kante in kanten:
        von = kante["vorgaenger"]
        nach = kante["nachfolger"]

        if von not in vorgaenge or nach not in vorgaenge or von == nach:
            raise ValueError("Der Netzplan enthält eine ungültige Kante.")

        if (von, nach) in vorhandene_kanten:
            raise ValueError("Der Netzplan enthält eine doppelte Kante.")

        vorhandene_kanten.add((von, nach))
        nachfolger[von].append(nach)
        vorgaenger[nach].append(von)

    # Prüfen, ob alle Vorgangsdauern gültige Zahlen sind.
    for name, daten in vorgaenge.items():
        dauer = daten["dauer"]

        if not isinstance(dauer, int) or dauer < 0:
            raise ValueError(
                f"Die Dauer von Vorgang {name} muss eine nichtnegative ganze Zahl sein."
            )

    # Eine topologische Reihenfolge der Vorgänge erstellen.
    # Dazu werden zuerst alle Vorgänge ohne Vorgänger aufgenommen.
    rest_vorgaenger = {
        name: len(vorgaenger[name]) for name in vorgaenge
    }

    warteschlange = [
        name for name in vorgaenge
        if rest_vorgaenger[name] == 0
    ]

    reihenfolge = []

    while warteschlange:
        aktuell = warteschlange.pop(0)
        reihenfolge.append(aktuell)

        for nach in nachfolger[aktuell]:
            rest_vorgaenger[nach] -= 1

            if rest_vorgaenger[nach] == 0:
                warteschlange.append(nach)

    # Wenn nicht alle Vorgänge aufgenommen wurden, liegt ein Kreislauf vor.
    if len(reihenfolge) != len(vorgaenge):
        raise ValueError("Der Netzplan enthält einen gerichteten Kreislauf.")

    return vorgaenger, nachfolger, reihenfolge


def _netzplan_berechnen(vorgaenge, struktur, vorgaben):
    """Prüfwerte vor der Übernahme eingegebener Zwischenwerte berechnen."""
    vorgaenger, nachfolger, reihenfolge = struktur
    wirksame_werte = {name: {} for name in reihenfolge}
    pruefwerte = {name: {} for name in reihenfolge}

    def wert_speichern(name, feld, berechnet):
        pruefwerte[name][feld] = berechnet
        wirksam = vorgaben.get((name, feld), berechnet)
        wirksame_werte[name][feld] = wirksam
        return wirksam

    for name in reihenfolge:
        faz = max(
            (wirksame_werte[von]["FEZ"] for von in vorgaenger[name]),
            default=0,
        )
        wirksamer_faz = wert_speichern(name, "FAZ", faz)
        wert_speichern(name, "FEZ", wirksamer_faz + vorgaenge[name]["dauer"])

    projektdauer = max(
        wirksame_werte[name]["FEZ"] for name in reihenfolge if not nachfolger[name]
    )

    for name in reversed(reihenfolge):
        sez = min(
            (wirksame_werte[nach]["SAZ"] for nach in nachfolger[name]),
            default=projektdauer,
        )
        wirksamer_sez = wert_speichern(name, "SEZ", sez)
        wirksamer_saz = wert_speichern(name, "SAZ", wirksamer_sez - vorgaenge[name]["dauer"])
        pruefwerte[name]["GP"] = wirksamer_saz - wirksame_werte[name]["FAZ"]

    return {"projektdauer": projektdauer, "vorgaenge": pruefwerte}


# ============================================================
# 2. SCHÜLERLÖSUNG VERGLEICHEN
# ============================================================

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
