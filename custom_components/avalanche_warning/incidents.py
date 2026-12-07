"""Lawinenereignisse (Incidents) der Warndienste mit ALBINA-Plattform.

Die Warndienste in Österreich und Bayern veröffentlichen gemeldete Lawinenabgänge
(Ort, Größe, Auslöser, beteiligte Personen, Fotos) je Saison über ihre eigene API,
z. B. https://lawine.salzburg.at/daten/lawinenereignisse.
"""

from __future__ import annotations

from datetime import date
from typing import Any

# API je Warndienst (wie in der App der Warndienste)
INCIDENT_APIS: dict[str, str] = {
    "AT-02": "https://avalanche.report/api",
    "AT-03": "https://at-03.lawinen-warnung.eu/api",
    "AT-04": "https://at-04.lawinen-warnung.eu/api",
    "AT-05": "https://at-05.lawinen-warnung.eu/api",
    "AT-06": "https://at-06.lawinen-warnung.eu/api",
    "AT-07": "https://avalanche.report/api",
    "AT-08": "https://at-08.lawinen-warnung.eu/api",
    "DE-BY": "https://de-by.lawinen-warnung.eu/api",
}
INCIDENTS_URL = "{api}/incidents?region={provider}&seasonYear={season}"
ATTACHMENT_URL = "{api}/incidents/{incident}/attachment/{attachment}"
# Detailseite in der App des Warndienstes
DETAIL_URL = "{site}/incidents?incident={incident}"

_IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")


def season_year(today: date) -> int:
    """Erstes Jahr der Saison: ab September die neue (Dezember 2026 → 2026/27)."""
    return today.year if today.month >= 9 else today.year - 1


def _int(value: Any) -> int | None:
    try:
        return int(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    try:
        return float(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


def parse_incidents(payload: Any, provider: str) -> list[dict[str, Any]]:
    """Die Ereignisse eines Warndienstes für die Dashboard-Karte (neueste zuerst).

    Ereignisse ohne Koordinaten fehlen, weil sie nicht auf die Karte passen.
    """
    api = INCIDENT_APIS[provider]
    site = api.removesuffix("/api")
    result: list[dict[str, Any]] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("publicData"), dict):
            continue
        data = item["publicData"]
        incident_id = item.get("id")
        lat, lon = _float(data.get("latitude")), _float(data.get("longitude"))
        if not incident_id or lat is None or lon is None:
            continue
        persons = data.get("involvementsFatalitiesBurials") or {}
        photos = [
            ATTACHMENT_URL.format(api=api, incident=incident_id, attachment=a["id"])
            for a in data.get("attachments") or []
            if isinstance(a, dict)
            and a.get("id")
            and a.get("public") is not False
            and (a.get("mediaType") or "image/jpeg") in _IMAGE_TYPES
        ]
        result.append(
            {
                "id": incident_id,
                "provider": provider,
                "time": data.get("dateTime"),
                "time_accuracy": data.get("timeAccuracy"),
                "location": (data.get("location") or "").strip(),
                "lat": lat,
                "lon": lon,
                "region": data.get("avalancheRegion") or "",
                "size": data.get("avalancheSize"),
                "type": data.get("avalancheType"),
                "trigger": data.get("trigger"),
                "aspect": data.get("startZoneAspect"),
                "elevation": _int(data.get("startZoneElevation")),
                "incline": _int(data.get("startZoneIncline")),
                "moisture": data.get("startZoneMoisture"),
                "danger": data.get("dangerRating"),
                "problem": data.get("relevantAvalancheProblem"),
                "involved": _int(persons.get("numberInvolved")) or 0,
                "fully_buried": _int(persons.get("fullyBuried")) or 0,
                "partly_buried": sum(
                    _int(persons.get(key)) or 0
                    for key in (
                        "partlyBuried",
                        "partlyBuriedHeadCovered",
                        "partlyBuriedHeadUncovered",
                    )
                ),
                "injured": _int(persons.get("injuredSurvivors")) or 0,
                "fatalities": _int(persons.get("fatalities")) or 0,
                "person_involvement": data.get("personInvolvement"),
                "comment": (data.get("generalInformationComment") or "").strip(),
                "photos": photos,
                "url": DETAIL_URL.format(site=site, incident=incident_id),
                "source": data.get("author") or "",
            }
        )
    result.sort(key=lambda incident: incident["time"] or "", reverse=True)
    return result
