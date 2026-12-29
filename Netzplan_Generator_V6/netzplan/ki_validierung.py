"""Formale Prüfung von KI-Bezeichnungen, Fließtexten und Dauerangaben."""

import re


def _bezeichnungen_validieren(bezeichnungen, vorgangsnamen):
    """Prüft, ob die KI genau einen eindeutigen Namen pro Vorgang geliefert hat."""

    if not isinstance(bezeichnungen, dict):
        raise ValueError("Die KI-Antwort ist kein JSON-Objekt.")

    if set(bezeichnungen) != set(vorgangsnamen):
        raise ValueError("Die KI-Antwort enthält fehlende oder zusätzliche Vorgangs-IDs.")

    ergebnis = {}
    bereits_verwendete_namen = set()

    for name in vorgangsnamen:
        bezeichnung = bezeichnungen[name]

        if not isinstance(bezeichnung, str):
            raise ValueError(f"Die Bezeichnung für Vorgang {name} ist kein Text.")

        bezeichnung = " ".join(bezeichnung.strip().split())

        if not bezeichnung:
            raise ValueError(f"Die Bezeichnung für Vorgang {name} ist leer.")

        if len(bezeichnung) > 70:
            raise ValueError(f"Die Bezeichnung für Vorgang {name} ist zu lang.")

        vergleichsname = bezeichnung.casefold()
        if vergleichsname in bereits_verwendete_namen:
            raise ValueError("Die KI hat eine Vorgangsbezeichnung mehrfach vergeben.")

        bereits_verwendete_namen.add(vergleichsname)
        ergebnis[name] = bezeichnung

    return ergebnis


# Die Profile nutzen derzeit Vorgangsdauern zwischen eins und fünfzehn.
_ZAHLWOERTER = {
    wort: wert
    for wert, wort in enumerate(
        ("null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht",
         "neun", "zehn", "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn")
    )
}
_ZAHLWOERTER.update(dict.fromkeys(("ein", "eine", "einen", "einem", "einer", "eines"), 1))
_VORGANGSKENNUNG = re.compile(r"\(([A-Z])\)")
_DAUERANGABE = re.compile(
    rf"(?<!\w)([+-]?\d+|{'|'.join(_ZAHLWOERTER)})\s+"
    r"(?:(?:weitere[nmrs]?|volle[nmrs]?)\s+)?(Zeiteinheit(?:en)?)\b",
    re.IGNORECASE,
)
_LISTENZEILE = re.compile(r"^\s*(?:[-*+\u2022#>]\s|\d+[.)]\s|[|]|```)", re.MULTILINE)
_LOESUNGSBEGRIFF = re.compile(
    r"\b(?:FAZ|FEZ|SAZ|SEZ|GP|Gesamtpuffer|kritische[rnms]?\s+Pfad\w*)\b", re.IGNORECASE
)
_GLEICHZEITIGKEIT = re.compile(
    r"\b(?:muss|müssen|soll|sollen|nur)\b[^.!?;]*"
    r"\b(?:gleichzeitig|zeitgleich|synchron|zur selben Zeit|am selben Tag)\b",
    re.IGNORECASE,
)
_ABSATZTRENNER = re.compile(r"\n[^\S\n]*\n+")
_ARBEITSAUFTRAG = re.compile(r"^\s*(?:Aufgabe|Arbeitsauftrag|Musterlösung)\s*:", re.MULTILINE)
_EINDEUTIGE_STARTBEDINGUNG = re.compile(
    r"\b(?:wenn|sobald|nachdem)\s+([^.!?;,]+),\s+(?:beginnt|startet|folgt|erfolgt)\s+([^.!?;]+)",
    re.IGNORECASE,
)


def _json_objekt_ohne_doppelte_schluessel(paare):
    ergebnis = dict(paare)
    if len(ergebnis) != len(paare):
        raise ValueError("Die KI-Antwort enthält doppelte JSON-Schlüssel.")
    return ergebnis


def _fliesstext_validieren(text, vorgaenge, bezeichnungen, startvorgaenge=()):
    """Prüft die formalen Angaben. Die Bedeutung freier Sätze bleibt unbewertet."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Der Aufgabentext fehlt oder ist leer.")
    text = text.strip().replace("\r\n", "\n").replace("\r", "\n")
    if _LISTENZEILE.search(text) or re.search(r"\|.*\||</?[A-Za-z][^>]*>", text):
        raise ValueError("Die Aufgabenstellung muss aus Fließtext bestehen.")
    if _LOESUNGSBEGRIFF.search(text) or _ARBEITSAUFTRAG.search(text):
        raise ValueError("Die Aufgabenstellung greift Lösungsangaben oder den Arbeitsauftrag vor.")
    if _GLEICHZEITIGKEIT.search(text):
        raise ValueError("Beschreibe unabhängige Abläufe ohne Gleichzeitigkeit vorzugeben.")

    kennungen = _VORGANGSKENNUNG.findall(text)
    if set(kennungen) - vorgaenge.keys():
        raise ValueError("Der Aufgabentext enthält unbekannte Vorgangskennungen.")
    if set(kennungen) != vorgaenge.keys():
        raise ValueError("Im Aufgabentext fehlen Vorgangskennungen in Klammern.")
    ohne_kennungen = _VORGANGSKENNUNG.sub("", text)
    if re.search(r"[()\[\]]", ohne_kennungen):
        raise ValueError("In Klammern darf nur die technische Kennung stehen, z. B. (B).")

    absaetze = _ABSATZTRENNER.split(text)
    if len(vorgaenge) >= 13 and len(absaetze) < 3:
        raise ValueError("Gliedere den großen Netzplan in mindestens drei thematische Absätze.")
    if len(startvorgaenge) > 1 and set(startvorgaenge) <= set(_VORGANGSKENNUNG.findall(absaetze[0])):
        raise ValueError("Führe weitere unabhängige Startvorgänge in späteren Absätzen ein.")
    _dauerangaben_validieren(absaetze, vorgaenge)
    ohne_dauern = _DAUERANGABE.sub("", ohne_kennungen)
    if re.search(r"\d|\bZeiteinheit(?:en)?\b", ohne_dauern, re.IGNORECASE):
        raise ValueError("Neben den zugeordneten Vorgangsdauern stehen weitere Zahlen oder Dauern.")
    if not re.search(r"[.!?](?:\s|$)", text):
        raise ValueError("Die Aufgabenstellung enthält keinen ausformulierten Satz.")

    # Bei einer klaren Wenn-dann-Formulierung darf ein Vorgang sich nicht
    # selbst voraussetzen. Andere Satzformen bleiben der fachlichen Prüfung überlassen.
    for bedingung, folge in _EINDEUTIGE_STARTBEDINGUNG.findall(ohne_dauern):
        for bezeichnung in bezeichnungen.values():
            name = rf"\b{re.escape(bezeichnung)}\b"
            if (
                re.search(name, bedingung, re.IGNORECASE)
                and re.match(rf"(?:die |der |das )?{name}", folge, re.IGNORECASE)
            ):
                raise ValueError("Eine Startbedingung setzt denselben Vorgang bereits voraus.")

    return text


def _dauerangaben_validieren(absaetze, vorgaenge):
    """Ordnet Zeitangaben den ersten Vorgangsnennungen eines Satzes zu."""
    bereits_genannt = set()
    for absatz in absaetze:
        offene_kennung = None
        for satz in re.split(r"(?<=[.!?])\s+", absatz):
            kennungen = []
            for kennung in _VORGANGSKENNUNG.findall(satz):
                if kennung not in bereits_genannt:
                    kennungen.append(kennung)
                    bereits_genannt.add(kennung)
            angaben = list(_DAUERANGABE.finditer(satz))
            for angabe in angaben:
                davor = satz[:angabe.start()]
                if re.search(r"\b(?:je|jeweils)\s+$", davor, re.IGNORECASE):
                    raise ValueError("Nenne die Dauer für den einzelnen Vorgang ohne 'jeweils'.")
                if re.search(r"\b(?:beginnt|startet|kann|folgt)\b[^,;]*\bnach\s+$",
                             davor, re.IGNORECASE):
                    raise ValueError("Die Zeiteinheiten bezeichnen die Vorgangsdauer und keine Wartezeit.")

            # Auch ein kurzer Folgesatz zum selben Vorgang ist zulässig,
            # sofern darin kein weiterer Vorgang eingeführt wird.
            if offene_kennung is not None:
                if kennungen or len(angaben) != 1:
                    raise ValueError(f"Vorgang {offene_kennung} hat keine eindeutig zugeordnete Dauer.")
                kennungen = [offene_kennung]
                offene_kennung = None
            elif len(kennungen) == 1 and not angaben:
                offene_kennung = kennungen[0]
                continue

            if len(kennungen) != len(angaben):
                raise ValueError(
                    "Nenne pro Vorgang genau eine Dauer im selben Satz oder eindeutigen Folgesatz."
                )
            for kennung, angabe in zip(kennungen, angaben):
                zahl, einheit = angabe.groups()
                zahl = zahl.lower()
                dauer = _ZAHLWOERTER[zahl] if zahl in _ZAHLWOERTER else int(zahl)
                soll = vorgaenge[kennung]["dauer"]
                solleinheit = "zeiteinheit" if soll == 1 else "zeiteinheiten"
                if dauer != soll or einheit.lower() != solleinheit:
                    raise ValueError(f"Falsche Dauer für Vorgang {kennung}. Erwartet: {soll}.")
        if offene_kennung is not None:
            raise ValueError(f"Vorgang {offene_kennung} hat keine eindeutig zugeordnete Dauer.")
