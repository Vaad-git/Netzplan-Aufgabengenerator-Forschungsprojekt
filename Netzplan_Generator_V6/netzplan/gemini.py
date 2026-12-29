"""Gemeinsamer Gemini-Zugriff für Namen und Projekttexte."""

import os


GEMINI_MODELL = "gemini-3.5-flash-lite"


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
