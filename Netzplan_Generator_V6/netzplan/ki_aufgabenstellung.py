"""Erzeugt Vorgangsbezeichnungen und Aufgabentexte mit der Gemini Developer API."""

import json
import os
import re


# Dieses Modell ist laut aktueller Google-Preisseite im kostenlosen Tarif verfügbar.
GEMINI_MODELL = "gemini-3.5-flash-lite"


def _netzplan_fuer_ki_aufbereiten(netzplan):
    """Bereitet Vorgänge, Dauern, Ebenen und direkte Abhängigkeiten für die KI auf."""

    vorgaenge = netzplan["vorgaenge"]
    vorgaenger = {name: [] for name in vorgaenge}
    nachfolger = {name: [] for name in vorgaenge}

    for kante in netzplan["kanten"]:
        von = kante["vorgaenger"]
        nach = kante["nachfolger"]
        vorgaenger[nach].append(von)
        nachfolger[von].append(nach)

    daten = []

    for name, vorgang in vorgaenge.items():
        daten.append({
            "id": name,
            "dauer": vorgang["dauer"],
            "ebene": vorgang.get("ebene"),
            "direkte_vorgaenger": sorted(vorgaenger[name]),
            "direkte_nachfolger": sorted(nachfolger[name]),
        })

    return daten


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


def _bezeichnungsschema(vorgangsnamen):
    """Erlaubt genau die vorhandenen Vorgangskennungen als Schlüssel."""
    return {
        "type": "object",
        "properties": {name: {"type": "string"} for name in vorgangsnamen},
        "required": vorgangsnamen,
        "additionalProperties": False,
    }


def _gemini_anfragen(modell, system_prompt, user_prompt, json_schema,
                    *, max_output_tokens=1024, zeitlimit_ms=None):
    """Verwendet dieselbe Gemini-Anbindung für beide Aufgabentypen."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Der Gemini-API-Schlüssel fehlt. Setze die Umgebungsvariable "
            "GEMINI_API_KEY. Die Einrichtung steht in KI_SETUP.md."
        )

    try:
        from google import genai
        from google.genai import types
    except ImportError as fehler:
        raise RuntimeError(
            "Das Gemini-Python-Paket fehlt. Installiere es mit: "
            "python -m pip install -r requirements.txt"
        ) from fehler

    optionen = {}
    if zeitlimit_ms is not None:
        optionen["http_options"] = types.HttpOptions(
            timeout=zeitlimit_ms,
            retry_options=types.HttpRetryOptions(attempts=1),
        )

    try:
        # Der Client wird nach der Anfrage wieder geschlossen.
        with genai.Client(api_key=api_key, **optionen) as client:
            return client.models.generate_content(
                model=modell,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_json_schema=json_schema,
                    temperature=0.3,
                    max_output_tokens=max_output_tokens,
                ),
            )
    except Exception as fehler:
        raise RuntimeError(
            "Die Anfrage an die Gemini API ist fehlgeschlagen. "
            "Prüfe den API-Schlüssel, das Modell, die Erreichbarkeit und das API-Kontingent."
        ) from fehler


def bezeichnungen_mit_ki_generieren(netzplan, modell=GEMINI_MODELL):
    """Erzeugt für jeden Vorgang einen passenden Namen mit der Gemini API.

    Die KI darf ausschließlich die Bezeichnungen erzeugen. Vorgangs-IDs,
    Dauern und Abhängigkeiten des eigentlichen Netzplans bleiben unverändert.
    Der API-Schlüssel wird aus der Umgebungsvariable GEMINI_API_KEY gelesen.
    """

    vorgangsdaten = _netzplan_fuer_ki_aufbereiten(netzplan)
    vorgangsnamen = list(netzplan["vorgaenge"])
    json_schema = _bezeichnungsschema(vorgangsnamen)

    system_prompt = (
        "Du bist ein Experte für Projektplanung und formulierst präzise, "
        "natürliche deutsche Vorgangsbezeichnungen. "
        "Diese Bezeichnungen sollen bitte konkret sein, nicht nur allgemeine Bezichnungen."
        "Du erhältst einen bereits feststehenden Netzplan. "
        "Erfinde keine Vorgänge und ändere keine Abhängigkeiten oder Dauern. "
        "Gib jedem vorhandenen Vorgang genau eine kurze, eindeutige und "
        "inhaltlich sinnvolle Bezeichnung mit ungefähr 2 bis 5 Wörtern. "
        "Verwende möglichst eine Tätigkeit mit einem passenden Objekt, "
        "zum Beispiel 'Materialbestand prüfen' oder 'Maschinen vorbereiten'. "
        "Alle Bezeichnungen müssen zu EINEM gemeinsamen, realistischen "
        "Projekt passen und inhaltlich zueinander passen. "
        "Berücksichtige Dauer, Ebene sowie direkte Vorgänger und Nachfolger. "
        "Startvorgänge beschreiben vorbereitende oder initiale Tätigkeiten, "
        "niemals bereits den Projektabschluss. Endvorgänge beschreiben "
        "passende abschließende Tätigkeiten. Zwischenschritte müssen zum "
        "Ablauf passen. Die Bezeichnungen müssen untereinander verschieden sein. "
        "Liefere ausschließlich ein JSON-Objekt mit den vorgegebenen IDs "
        "als Schlüsseln und den Bezeichnungen als Textwerten. Keine Erklärung."
    )

    user_prompt = (
        "Erzeuge passende Bezeichnungen für diesen Netzplan. "
        "Die Daten enthalten die tatsächlichen direkten Abhängigkeiten:\n"
        + json.dumps(vorgangsdaten, ensure_ascii=False, indent=2)
    )

    antwort = _gemini_anfragen(modell, system_prompt, user_prompt, json_schema)

    try:
        if not antwort.text:
            raise ValueError("Die Gemini-Antwort enthält keinen Text.")
        ki_bezeichnungen = json.loads(antwort.text)
        return _bezeichnungen_validieren(ki_bezeichnungen, vorgangsnamen)
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError) as fehler:
        raise RuntimeError(
            f"Gemini hat keine gültigen Vorgangsbezeichnungen geliefert: {fehler}"
        ) from fehler


# Die erste Erwähnung verbindet den Namen mit der eindeutigen Kennung und Dauer.
_VORGANGSANGABE = re.compile(r"\(([A-Z]),[ \t]+([1-9][0-9]*)[ \t]+(Zeiteinheit(?:en)?)\)")
_KENNUNG = re.compile(r"(?<![\w-])[A-Z](?![\w-])|\[(\w+)\]|\(([A-Z][A-Z0-9]+)\s*,")
_LISTENZEILE = re.compile(r"^\s*(?:[-*+\u2022#>]\s|\d+[.)]\s|[|]|```)", re.MULTILINE)
_LOESUNGSBEGRIFF = re.compile(
    r"\b(?:FAZ|FEZ|SAZ|SEZ|GP|Gesamtpuffer|kritische[rnms]?\s+Pfad\w*)\b", re.IGNORECASE
)
_GLEICHZEITIGKEIT = re.compile(
    r"\b(?:gleichzeitig\w*|zeitgleich\w*|synchron\w*|zur selben Zeit|am selben Tag)\b",
    re.IGNORECASE,
)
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


def _fliesstext_validieren(text, vorgaenge, bezeichnungen):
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

    angaben = {}
    wiederholungen = []
    for treffer in _VORGANGSANGABE.finditer(text):
        kennung, dauer, einheit = treffer.groups()
        if kennung not in vorgaenge:
            raise ValueError(f"Unbekannte Vorgangsangabe ({kennung}).")
        solldauer = vorgaenge[kennung]["dauer"]
        solleinheit = "Zeiteinheit" if solldauer == 1 else "Zeiteinheiten"
        if dauer != str(solldauer) or einheit != solleinheit:
            raise ValueError(f"Falsche Dauerangabe für Vorgang {kennung}.")
        vorher = " ".join(text[:treffer.start()].split())
        bezeichnung = re.escape(bezeichnungen[kennung])
        if not re.search(rf"""(?<!\w){bezeichnung}["“”»«]?$""", vorher, re.IGNORECASE):
            raise ValueError(f"Die Vorgangsbezeichnung für {kennung} fehlt vor der Dauerangabe.")
        if kennung in angaben:
            # Gleiche Angabe stehen lassen würde die Dauer im Text unnötig wiederholen.
            anfang = len(text[:treffer.start()].rstrip(" \t"))
            wiederholungen.append((anfang, treffer.end()))
        else:
            angaben[kennung] = treffer.start()

    if angaben.keys() != vorgaenge.keys():
        raise ValueError("Im Aufgabentext fehlen Vorgänge mit Kennung und Dauer.")

    for treffer in _KENNUNG.finditer(text):
        kennung = treffer.group(1) or treffer.group(2) or treffer.group()
        if kennung not in angaben or treffer.start() < angaben[kennung]:
            raise ValueError("Der Aufgabentext enthält eine unbekannte oder vorzeitig verwendete Kennung.")

    ohne_dauern = _VORGANGSANGABE.sub("", text)
    if re.search(r"\d|\bZeiteinheit(?:en)?\b", ohne_dauern, re.IGNORECASE):
        raise ValueError("Außerhalb der Vorgangsangaben stehen weitere Zahlen oder Dauern.")
    if not re.search(r"[.!?](?:\s|$)", ohne_dauern):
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

    for anfang, ende in reversed(wiederholungen):
        text = text[:anfang] + text[ende:]
    return text


def aufgabenstellung_mit_ki_generieren(netzplan, modell=GEMINI_MODELL):
    """Erzeugt für Typ 2 Vorgangsnamen und einen deutschen Fließtext."""
    vorgaenge = netzplan["vorgaenge"]
    json_schema = {
        "type": "object",
        "properties": {
            "bezeichnungen": _bezeichnungsschema(list(vorgaenge)),
            "aufgabenstellung": {"type": "string"},
        },
        "required": ["bezeichnungen", "aufgabenstellung"],
        "additionalProperties": False,
    }
    system_prompt = (
        "Verfasse eine deutsche Textaufgabe zur Netzplantechnik. Die gelieferten Vorgänge, "
        "Dauern und direkten Kanten sind verbindlich. Entwirf ein gemeinsames, realistisches "
        "Projekt und gib jedem Vorgang eine kurze, eindeutige und konkrete Bezeichnung "
        "aus ungefähr zwei bis fünf Wörtern, etwa 'Vermessung des Grundstücks' statt eines "
        "Infinitivs, der sich schwer in einen Satz einfügt. Wähle sinnvolle Tätigkeiten für den jeweiligen "
        "Projektabschnitt. Vorgänge ohne Vorgänger sind vorbereitende Tätigkeiten, Vorgänge "
        "ohne Nachfolger sinnvolle Abschlüsse. Schreibe einen natürlichen Fließtext mit kurzer "
        "Einleitung und bei Bedarf mehreren Absätzen. Verbinde die Tätigkeiten sprachlich, "
        "verwende keine Überschriften, Aufzählungen, Tabellen oder expliziten Vorgängerlisten.\n\n"
        "Beschreibe für jeden Vorgang vollständig und eindeutig genau seine direkten "
        "Abhängigkeiten. Jede gelieferte Kante muss im Text ausdrücklich erkennbar sein, "
        "auch wenn zwischen denselben Vorgängen zusätzlich ein indirekter Weg existiert. "
        "Benenne bei Zusammenführungen alle direkten Vorgänger gemeinsam in der Bedingung für "
        "den Nachfolger. Zum Beispiel beginnt die Freigabe erst, wenn sowohl die Abnahme als auch "
        "die Dokumentation abgeschlossen sind. Verteile diese Bedingung nicht auf Aussagen über "
        "verschiedene Startzeitpunkte desselben Vorgangs. "
        "Mehrere Startvorgänge können unabhängig voneinander beginnen, mehrere Endvorgänge "
        "schließen ihre jeweiligen Arbeitszweige ab. Leite weder aus gleicher Ebene noch aus "
        "der Reihenfolge im Text weitere Kanten ab. Für unabhängige Vorgänge verwende etwa "
        "'unabhängig voneinander' und vermeide Wörter wie 'gleichzeitig' oder 'zeitgleich'. "
        "Erfinde keine zusätzlichen Tätigkeiten, Fristen, Zeitabstände "
        "oder Dauern. Die Ebene dient nur zur Orientierung und gehört nicht in den Text.\n\n"
        "Führe jeden Vorgang genau einmal mit der unveränderten Bezeichnung aus dem JSON-Feld "
        "ein, unmittelbar gefolgt von '(B, 3 Zeiteinheiten)' beziehungsweise '(B, 1 Zeiteinheit)' "
        "mit der jeweils tatsächlichen Kennung und Dauer. Verwende diese Klammern exakt so. "
        "Vermeide unklare Rückverweise wie 'nach der Vorbereitung', wenn mehrere Tätigkeiten "
        "gemeint sein könnten. Verweise später über den eindeutigen Namen "
        "oder eine verständliche Umschreibung und wiederhole keine Dauer. Benutze sonst keine "
        "Ziffern oder weiteren Zeitangaben. Liefere nur die Projektbeschreibung ohne Arbeitsauftrag, "
        "Musterlösung, Zeitwerte, Gesamtpuffer oder kritischen Pfad. Gib ausschließlich die "
        "beiden JSON-Felder bezeichnungen und aufgabenstellung zurück."
    )
    user_prompt = (
        "Formuliere die Projektbeschreibung aus diesen Netzplandaten:\n"
        + json.dumps(_netzplan_fuer_ki_aufbereiten(netzplan), ensure_ascii=False)
    )

    # Nur eine formal ungültige Antwort erneut anfragen. Transportfehler werden direkt gemeldet.
    for versuch in range(2):
        antwort = _gemini_anfragen(
            modell, system_prompt, user_prompt, json_schema,
            max_output_tokens=4096, zeitlimit_ms=20000,
        )
        try:
            if not isinstance(antwort.text, str) or not antwort.text.strip():
                raise ValueError("Die Gemini-Antwort enthält keinen Text.")
            daten = json.loads(
                antwort.text, object_pairs_hook=_json_objekt_ohne_doppelte_schluessel
            )
            if not isinstance(daten, dict) or set(daten) != {"bezeichnungen", "aufgabenstellung"}:
                raise ValueError("Die KI-Antwort muss Bezeichnungen und Aufgabentext enthalten.")
            bezeichnungen = _bezeichnungen_validieren(daten["bezeichnungen"], list(vorgaenge))
            text = _fliesstext_validieren(daten["aufgabenstellung"], vorgaenge, bezeichnungen)
            return {"bezeichnungen": bezeichnungen, "aufgabenstellung": text}
        except ValueError as fehler:
            if versuch == 1:
                raise RuntimeError(
                    "Gemini konnte keine gültige Fließtext-Aufgabenstellung erstellen. "
                    f"{fehler}"
                ) from fehler
            user_prompt += "\nDie vorige Antwort war formal ungültig. " + str(fehler)
