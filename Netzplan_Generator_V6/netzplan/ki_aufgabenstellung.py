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
        "Schreibe eine natürlich klingende deutsche Projektbeschreibung für eine Netzplanaufgabe. "
        "Erkläre kurz, worum es im Projekt geht, und gruppiere zusammengehörige Arbeiten in "
        "thematischen Absätzen. Trenne diese im JSON-Textfeld mit doppelten Zeilenumbrüchen. "
        "Schreibe bei einem großen Netzplan vier bis sechs Absätze mit unterschiedlichen Satzanfängen "
        "und Übergängen. Erzähle nach Arbeitsbereichen "
        "oder Teilergebnissen. Vermeide eine Folge gleich gebauter Sätze, Überschriften, Stichpunkte, "
        "Tabellen und explizite Vorgängerlisten.\n\n"
        "Die tatsächlichen Netzplandaten aus der Anfrage sind verbindlich. Beschreibe jede direkte "
        "Abhängigkeit einmal eindeutig, auch wenn zwischen denselben Vorgängen zusätzlich ein "
        "indirekter Weg existiert. Verknüpfe Verzweigungen und Zusammenführungen mit dem Projekt. "
        "Benenne bei Zusammenführungen alle direkten Vorgänger als gemeinsame Voraussetzung. "
        "Ersetze einen direkten Vorgänger nie durch einen früheren Vorgang desselben Arbeitszweigs. "
        "Wenn mehrere Vorgänge im vorigen Satz stehen, benenne den gemeinten Vorgänger konkret. "
        "Verteile mehrere unabhängige Startvorgänge auf verschiedene Absätze. Führe im ersten Absatz "
        "einen Arbeitsbereich ein und stelle davon unabhängige Starttätigkeiten erst in späteren "
        "Absätzen zusammen mit ihrem jeweiligen Arbeitsbereich vor. Ordne sie weiterhin eindeutig "
        "dem Projektbeginn zu. 'Unabhängig von den technischen Vorbereitungen kann der Einkauf "
        "schon mit … beginnen' ist eine mögliche Formulierung. Die Reihenfolge im Text erzeugt "
        "keine Abhängigkeit. Stelle mögliche Überschneidungen als Möglichkeit dar. Formuliere "
        "ausdrücklich, dass Vorgänge ohne Vorgänger schon ab Projektbeginn möglich sind. "
        "Erfinde keine Tätigkeiten, Fristen, Zeitabstände oder Kanten.\n\n"
        "Verwende im JSON-Feld bezeichnungen kurze, eindeutige Nominalgruppen wie "
        "'Beschaffung des Materials' oder 'Prüfung der Leitungen'. Schreibe den Projekttext "
        "in grammatikalisch korrektem Deutsch mit passenden Artikeln, Fällen und Umlauten. "
        "Du kannst die Tätigkeit etwa als 'Das Team beschafft anschließend das Material' "
        "oder als 'Die Beschaffung des Materials setzt voraus, dass …' formulieren. "
        "Die Tätigkeit muss wiedererkennbar bleiben. "
        "Setze die Kennung bei der ersten Erwähnung einmal in Klammern, etwa (B). In dieser Klammer "
        "steht nur die Kennung. Nenne die Dauer einmal in Zeiteinheiten und integriere sie sprachlich "
        "in den Satz, etwa 'wofür das Team drei Zeiteinheiten benötigt' oder 'für die Arbeit sind "
        "3 Zeiteinheiten vorgesehen'. Bei mehreren Vorgängen im selben Satz folgt die jeweilige "
        "Dauer in der Reihenfolge der Kennungen. Zu einem einzelnen Vorgang darf die Dauer auch im "
        "unmittelbaren Folgesatz stehen, wenn dort kein weiterer Vorgang eingeführt wird. Verwende "
        "Ziffern oder Zahlwörter. Formulierungen wie 'beginnt nach drei Zeiteinheiten' sind unzulässig, "
        "denn die Dauer ist keine Wartezeit. Gib im Feld "
        "aufgabenstellung nur die Projektbeschreibung ohne Arbeitsauftrag und ohne Lösungswerte zurück.\n\n"
        "Stilbeispiel, keine Eingabedaten: A Erfassung der Projektanforderungen, 2, kein Vorgänger; "
        "B Entwurf der Benutzeroberfläche, 3, nach A; C Konzeption der Datenbank, 4, nach A; "
        "D Implementierung der Benutzeroberfläche, 2, nach B; E Umsetzung der Datenbank, 3, nach C; "
        "F Abschließende Systemintegration, 1, nach D und E.\n\n"
        "Ein Unternehmen plant die Entwicklung einer neuen internen Softwarelösung. Zu Beginn müssen "
        "die Projektanforderungen erfasst werden (A), wofür zwei Zeiteinheiten vorgesehen sind.\n\n"
        "Sobald die Anforderungen vollständig vorliegen, können zwei Arbeitsbereiche unabhängig "
        "voneinander starten. Während ein Team die Benutzeroberfläche entwirft (B) und dafür drei "
        "Zeiteinheiten benötigt, beschäftigt sich ein anderes Team mit der Konzeption der Datenbank "
        "(C), die vier Zeiteinheiten in Anspruch nimmt.\n\n"
        "Auf Grundlage des fertigen Oberflächenentwurfs erfolgt die Implementierung der "
        "Benutzeroberfläche (D) innerhalb von zwei Zeiteinheiten. Die Umsetzung der Datenbank (E) "
        "setzt den Abschluss ihrer Konzeption voraus und benötigt drei Zeiteinheiten.\n\n"
        "Erst wenn sowohl die Benutzeroberfläche als auch die Datenbank vollständig implementiert "
        "sind, kann die abschließende Systemintegration (F) beginnen. Für diese ist eine weitere "
        "Zeiteinheit eingeplant.\n\n"
        "Übernimm aus dem Beispiel weder das Projekt noch seine Vorgänge, Kennungen, Dauern, "
        "Abhängigkeiten oder Satzmuster. Entwirf anhand der separat übergebenen Netzplandaten eine "
        "neue Aufgabe mit eigener Formulierung und eigener Absatzstruktur."
    )
    vorgangsdaten = _netzplan_fuer_ki_aufbereiten(netzplan)
    startvorgaenge = [vorgang["id"] for vorgang in vorgangsdaten if not vorgang["direkte_vorgaenger"]]
    user_prompt = (
        "Formuliere die Projektbeschreibung aus diesen Netzplandaten:\n"
        + json.dumps(vorgangsdaten, ensure_ascii=False)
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
            text = _fliesstext_validieren(
                daten["aufgabenstellung"], vorgaenge, bezeichnungen, startvorgaenge
            )
            return {"bezeichnungen": bezeichnungen, "aufgabenstellung": text}
        except ValueError as fehler:
            if versuch == 1:
                raise RuntimeError(
                    "Gemini konnte keine gültige Fließtext-Aufgabenstellung erstellen. "
                    f"{fehler}"
                ) from fehler
            user_prompt += "\nDie vorige Antwort war formal ungültig. " + str(fehler)
