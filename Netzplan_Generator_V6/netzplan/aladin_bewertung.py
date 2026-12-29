"""Verarbeitet die Zeitwerttabelle und erzeugt Bewertungsdaten für ALADIN."""

from .musterloesung import WERTE, folgefehler_bewerten, loesung_vergleichen, musterloesung_berechnen
from .netzplan_ausgabe import netzplan_dot_beschreibung


def zeitwert_normalisieren(wert):
    """Konvertiert numerische UI-Strings vor dem bestehenden Soll-Ist-Vergleich."""

    if isinstance(wert, str) and wert.strip():
        try:
            return int(wert.strip())
        except ValueError:
            return wert
    return wert


def _antwort_lesen(daten):
    """Prüft die Pflichtfelder vor dem Auslesen der Antworttabelle."""

    if not isinstance(daten, dict):
        raise ValueError("Der Anfrageinhalt muss ein JSON-Objekt sein.")
    netzplan = daten.get("netzplan")
    answer_table = daten.get("answerTable")
    if not isinstance(netzplan, dict) or not isinstance(answer_table, dict):
        raise ValueError("netzplan und answerTable müssen JSON-Objekte sein.")
    rows = answer_table.get("rows")
    vorgaenge = netzplan.get("vorgaenge")
    kanten = netzplan.get("kanten")
    if (
        not isinstance(rows, list)
        or not isinstance(vorgaenge, dict)
        or not isinstance(kanten, list)
    ):
        raise ValueError(
            "netzplan.vorgaenge, netzplan.kanten und answerTable.rows sind erforderlich."
        )
    if any(
        not isinstance(name, str)
        or not isinstance(vorgang, dict)
        or not isinstance(vorgang.get("dauer"), int)
        for name, vorgang in vorgaenge.items()
    ):
        raise ValueError("netzplan.vorgaenge enthält ungültige Vorgänge.")
    if any(
        not isinstance(kante, dict)
        or not isinstance(kante.get("vorgaenger"), str)
        or not isinstance(kante.get("nachfolger"), str)
        for kante in kanten
    ):
        raise ValueError("netzplan.kanten enthält ungültige Kanten.")

    return netzplan, rows


def _zeitwerte_auslesen(rows):
    schueler_vorgaenge = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"Tabellenzeile {index + 1} muss ein JSON-Objekt sein.")
        name = row.get("name")
        hat_eingaben = any(row.get(wert) not in (None, "") for wert in WERTE)
        if not isinstance(name, str) or not name.strip():
            if not hat_eingaben:
                continue
            name = f"Zusätzliche Zeile {index + 1}"
        elif name in schueler_vorgaenge:
            name = f"{name} (doppelt)"
        schueler_vorgaenge[name] = {wert: zeitwert_normalisieren(row.get(wert)) for wert in WERTE}

    return schueler_vorgaenge


def aladin_antwort_bewerten(daten):
    """Bewertet die Zeitwerte und liefert beide DOT-Ansichten der Musterlösung."""
    netzplan, rows = _antwort_lesen(daten)
    schueler_vorgaenge = _zeitwerte_auslesen(rows)
    musterloesung = musterloesung_berechnen(netzplan)
    solution_dot_description = netzplan_dot_beschreibung(
        netzplan,
        bezeichnungen=netzplan.get("bezeichnungen", {}),
        musterloesung=musterloesung,
    )
    ergebnis = loesung_vergleichen(
        musterloesung,
        {"vorgaenge": schueler_vorgaenge},
    )
    feedback_text = (
        "Alle Werte sind korrekt."
        if ergebnis["alles_korrekt"]
        else (
            f'{ergebnis["anzahl_richtig"]} von {ergebnis["anzahl_werte"]} '
            f'Werten richtig ({ergebnis["prozent_richtig"]} %).'
        )
    )
    grade = ergebnis["prozent_richtig"]
    if netzplan.get("aufgabentyp") == "zeitwerte":
        folgefehler_bewerten(netzplan, ergebnis)
        grade = ergebnis["prozent_mit_folgefehlern"]
        if ergebnis["anzahl_folgefehler"]:
            feedback_text = (
                f'{ergebnis["punkte"]:g} von {ergebnis["anzahl_werte"]} Punkten '
                f'({grade:g} %). Folgefehler mit Teilpunkten: {ergebnis["anzahl_folgefehler"]}.'
            )
    return {
        "feedbackText": feedback_text,
        "grade": grade,
        "details": ergebnis,
        "solutionDotDescription": solution_dot_description,
        "comparisonDotDescription": netzplan_dot_beschreibung(
            netzplan,
            musterloesung=musterloesung,
            vergleich=ergebnis,
        ),
    }
