from typing import Literal

Category = Literal["hot_water", "heating", "lift", "leak", "other"]

SYMPTOMS: dict[Category, str] = {
    "hot_water": "Fehlendes Warmwasser",
    "heating": "Heizung",
    "lift": "Aufzug",
    "leak": "Wasseraustritt",
    "other": "Sonstige Störung",
}


def pending(state: str = "pending") -> dict[str, object]:
    return dict(state=state, mode=None, category="other", candidates=[])
