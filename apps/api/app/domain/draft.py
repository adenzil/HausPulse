from zoneinfo import ZoneInfo

symptoms = {
    "hot_water": "Fehlendes Warmwasser",
    "heating": "Heizung",
    "lift": "Aufzug",
    "leak": "Wasseraustritt",
    "other": "Sonstige Störung",
}


def render(name, category, evidence):
    start = evidence["firstSeen"].astimezone(ZoneInfo("Europe/Berlin"))
    return (
        f"Prüfauftrag – {name}\n"
        f"Gemeldete Störung: {symptoms[category]}\n"
        f"Erste Meldung: {start:%d.%m.%Y um %H:%M} Uhr\n"
        f"Anzahl der Meldungen: {evidence['reports']}\n"
        f"Betroffene Wohnungen laut Meldungen: {evidence['unitCount']}\n\n"
        "Die Ursache ist noch unklar. Bitte prüfen Sie die gemeldete Störung und teilen Sie uns den nächsten möglichen Termin mit."
    )
