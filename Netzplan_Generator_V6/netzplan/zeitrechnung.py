"""Netzstruktur und Vorwärts- und Rückwärtsrechnung mit optionalen Zwischenwerten."""


from .graph import topologisch_sortieren


def _netzstruktur(netzplan):
    """Prüft die übergebenen Vorgänge und ordnet sie für beide Rechenrichtungen."""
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

    anzahl = {name: len(liste) for name, liste in vorgaenger.items()}
    reihenfolge = topologisch_sortieren(anzahl, nachfolger)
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
