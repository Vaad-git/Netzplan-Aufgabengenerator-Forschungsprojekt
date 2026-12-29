"""Bereitet Netzplandaten auf und erzeugt Namen oder Projekttexte mit Gemini."""

import json

from .gemini import GEMINI_MODELL, _gemini_anfragen
from .ki_validierung import (
    _bezeichnungen_validieren,
    _fliesstext_validieren,
    _json_objekt_ohne_doppelte_schluessel,
)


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


def _bezeichnungsschema(vorgangsnamen):
    """Erlaubt genau die vorhandenen Vorgangskennungen als Schlüssel."""
    return {
        "type": "object",
        "properties": {name: {"type": "string"} for name in vorgangsnamen},
        "required": vorgangsnamen,
        "additionalProperties": False,
    }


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
