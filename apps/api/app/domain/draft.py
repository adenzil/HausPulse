from typing import Any
from zoneinfo import ZoneInfo

from app.domain.report import SYMPTOMS, Category


def render(name: str, category: Category, evidence: dict[str, Any]) -> str:
    start = evidence["firstSeen"].astimezone(ZoneInfo("Europe/Berlin"))
    return (
        f"Prüfauftrag – {name}\n"
        f"Gemeldete Störung: {SYMPTOMS[category]}\n"
        f"Erste Meldung: {start:%d.%m.%Y um %H:%M} Uhr\n"
        f"Anzahl der Meldungen: {evidence['reports']}\n"
        f"Betroffene Wohnungen laut Meldungen: {evidence['unitCount']}\n\n"
        "Die Ursache ist noch unklar. Bitte prüfen Sie die gemeldete Störung und teilen Sie uns den nächsten möglichen Termin mit."
    )
