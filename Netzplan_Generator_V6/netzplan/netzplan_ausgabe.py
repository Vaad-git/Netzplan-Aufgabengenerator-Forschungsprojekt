"""Erstellt eine SVG-Grafik mit dem Graphviz-Programm 'dot'."""

from html import escape as html_escape
import json
from pathlib import Path
import subprocess


def netzplan_dot_beschreibung(netzplan, bezeichnungen=None, musterloesung=None, vergleich=None):
    """Erzeugt die Aufgaben- oder Musterloesungsansicht als Graphviz-DOT."""

    bezeichnungen = bezeichnungen or netzplan.get("bezeichnungen", {})
    loesungswerte = (musterloesung or {}).get("vorgaenge", {})
    ist_musterloesung = musterloesung is not None
    # The grade endpoint also accepts plans without layout metadata.
    vorgaenge = set(netzplan["vorgaenge"])
    starts = set(netzplan["startvorgaenge"]) if "startvorgaenge" in netzplan else (
        vorgaenge - {kante["nachfolger"] for kante in netzplan["kanten"]}
    )
    enden = set(netzplan["endvorgaenge"]) if "endvorgaenge" in netzplan else (
        vorgaenge - {kante["vorgaenger"] for kante in netzplan["kanten"]}
    )
    zeilen = [
        "digraph Netzplan {",
        '  graph [rankdir="LR", bgcolor="white", nodesep="0.55", ranksep="0.85", pad="0.2"];',
        '  node [shape="plain", fontname="Arial"];',
        '  edge [arrowsize="0.8", penwidth="1.2"];',
    ]

    def dot_name(name):
        return json.dumps(name, ensure_ascii=False)

    def wertfarbe(wertname):
        if vergleich is None:
            return None
        zeile = vergleich.get("vorgaenge", {}).get(name, {}).get("werte", {}).get(wertname)
        if zeile and zeile.get("folgefehler"):
            return "#1d4ed8"
        return "#15803d" if zeile and zeile.get("richtig") else "#991b1b"

    def wertfeld(label, wert, farbe=None):
        anzeige = "&#160;" if wert is None else html_escape(str(wert), quote=True)
        farbe = farbe or "#0f172a"
        return (
            '<TD WIDTH="76" BGCOLOR="#ffffff">'
            f'<FONT POINT-SIZE="9" COLOR="#64748b">{label}</FONT><BR/>'
            f'<FONT POINT-SIZE="14" COLOR="{farbe}"><B>{anzeige}</B></FONT></TD>'
        )

    for stufe in netzplan.get("stufen", []):
        zeilen.append(
            "  { rank=same; " + "; ".join(dot_name(name) for name in stufe) + "; }"
        )

    for name, daten in netzplan["vorgaenge"].items():
        if name in starts:
            kopffarbe = "#e8f5ec"
        elif name in enden:
            kopffarbe = "#fff1df"
        else:
            kopffarbe = "#f1f5f9"

        werte = loesungswerte.get(name, {})
        bezeichnung = html_escape(str(bezeichnungen.get(name, "")), quote=True)
        vorgangsname = (
            f'<BR/><FONT POINT-SIZE="10" COLOR="#334155">{bezeichnung}</FONT>'
            if bezeichnung
            else ""
        )
        mitte = (
            '<TD WIDTH="150" BGCOLOR="'
            f'{kopffarbe}"><FONT POINT-SIZE="15"><B>{html_escape(str(name), quote=True)}</B></FONT>'
            f'{vorgangsname}<BR/><FONT POINT-SIZE="9" COLOR="#64748b">Dauer: '
            f'{html_escape(str(daten["dauer"]), quote=True)}</FONT></TD>'
        )
        faz = werte.get("FAZ") if ist_musterloesung else None
        fez = werte.get("FEZ") if ist_musterloesung else None
        saz = werte.get("SAZ") if ist_musterloesung else None
        sez = werte.get("SEZ") if ist_musterloesung else None
        gp = werte.get("GP") if ist_musterloesung else None

        label = (
            '<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" '
            'CELLPADDING="7" COLOR="#94a3b8">'
            "<TR>"
            f"{wertfeld('FAZ', faz, wertfarbe('FAZ'))}{mitte}{wertfeld('FEZ', fez, wertfarbe('FEZ'))}"
            "</TR><TR>"
            f"{wertfeld('SAZ', saz, wertfarbe('SAZ'))}"
            f"{wertfeld('GP (Gesamtpuffer)', gp, wertfarbe('GP'))}"
            f"{wertfeld('SEZ', sez, wertfarbe('SEZ'))}"
            "</TR></TABLE>>"
        )
        zeilen.append(f"  {dot_name(name)} [label={label}];")

    kritische_kanten = set()
    if ist_musterloesung:
        for kante in netzplan["kanten"]:
            von = kante["vorgaenger"]
            nach = kante["nachfolger"]
            werte_von = loesungswerte.get(von, {})
            werte_nach = loesungswerte.get(nach, {})
            if (
                werte_von.get("GP") == 0
                and werte_nach.get("GP") == 0
                and werte_von.get("FEZ") == werte_nach.get("FAZ")
            ):
                kritische_kanten.add((von, nach))

    for kante in netzplan["kanten"]:
        von = kante["vorgaenger"]
        nach = kante["nachfolger"]
        if ist_musterloesung:
            kritisch = (von, nach) in kritische_kanten
            farbe = "#d97706" if kritisch else "#64748b"
            dicke = ', penwidth="2.6"' if kritisch else ""
        else:
            farbe = "#2563eb" if kante["art"] == "Strukturergaenzung" else "#475569"
            dicke = ""
        zeilen.append(
            f"  {dot_name(von)} -> {dot_name(nach)} [color=\"{farbe}\"{dicke}];"
        )

    zeilen.append("}")
    return "\n".join(zeilen)


def netzplan_ausgeben(
    netzplan,
    dateiname="ausgaben/netzplan.svg",
    bezeichnungen=None,
    musterloesung=None,
):
    """Schreibt die DOT-Beschreibung und laesst Graphviz die SVG erzeugen."""

    dot_text = netzplan_dot_beschreibung(
        netzplan,
        bezeichnungen=bezeichnungen,
        musterloesung=musterloesung,
    )
    ziel = Path(dateiname)

    # Relative Ausgabepfade beziehen sich auf den V6-Projektordner.
    if not ziel.is_absolute():
        projektordner = Path(__file__).resolve().parent.parent
        ziel = projektordner / ziel

    ziel.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["dot", "-Tsvg", "-o", str(ziel)],
        input=dot_text,
        text=True,
        check=True,
        capture_output=True,
    )
    return ziel
