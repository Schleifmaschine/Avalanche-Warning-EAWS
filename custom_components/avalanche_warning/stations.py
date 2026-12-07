"""Automatische Messstationen (Schnee, Temperatur, Wind) der Lawinenwarndienste.

Dieselben Dateien wie die Wetterstationen auf lawinen.report und den Seiten der
Warndienste mit ALBINA-Plattform: je Warndienst ein GeoJSON mit dem letzten Messwert
jeder Station, in SI-Einheiten (Kelvin, Meter, m/s, Anteil 0–1).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.util import dt as dt_util

from .api import LawinenClient, LawinenError

_LOGGER = logging.getLogger(__name__)

_LAWINEN_AT = "https://lawinen.at/smet/{key}/stations_{key}.geojson"

# Dateien je Warndienst; Tirol hat zusätzlich das Messnetz des LWD Tirol
STATION_SOURCES: dict[str, tuple[str, ...]] = {
    "AT-02": (_LAWINEN_AT.format(key="ktn"),),
    "AT-03": (_LAWINEN_AT.format(key="noe"),),
    "AT-04": (_LAWINEN_AT.format(key="ooe"),),
    "AT-05": (_LAWINEN_AT.format(key="sbg"),),
    "AT-06": (_LAWINEN_AT.format(key="stm"),),
    "AT-07": (
        "https://static.avalanche.report/weather_stations/linea.geojson.gz",
        _LAWINEN_AT.format(key="tir"),
    ),
    "AT-08": (_LAWINEN_AT.format(key="vor"),),
    "DE-BY": (_LAWINEN_AT.format(key="bay"),),
    "SI": (_LAWINEN_AT.format(key="slo"),),
}

# Die Dateien werden etwa alle 10 Minuten neu geschrieben
STATION_REFRESH = timedelta(minutes=10)
# Ältere Messwerte gelten nicht mehr als aktuell
STATION_MAX_AGE = timedelta(hours=3)


def _kelvin(value: float) -> float:
    # Einzelne Quellen liefern schon °C
    return round(value - 273.15 if value > 150 else value, 1)


def _metre_to_cm(value: float) -> float:
    return round(value * 100)


def _snow_depth(value: float) -> float:
    # Aperer Boden misst leicht unter null
    return max(0, _metre_to_cm(value))


def _fraction_to_percent(value: float) -> float:
    return round(value * 100 if value <= 1.0 else value)


def _ms_to_kmh(value: float) -> float:
    return round(value * 3.6, 1)


def _round(value: float) -> float:
    return round(value, 1)


# Messgröße -> (Feld in der Datei, Umrechnung)
MEASUREMENTS: dict[str, tuple[str, Any]] = {
    "snow_depth": ("HS", _snow_depth),
    "snow_change_24h": ("HSD_24", _metre_to_cm),
    "snow_change_48h": ("HSD_48", _metre_to_cm),
    "snow_change_72h": ("HSD_72", _metre_to_cm),
    "air_temperature": ("TA", _kelvin),
    "surface_temperature": ("TSS", _kelvin),
    "humidity": ("RH", _fraction_to_percent),
    "wind_speed": ("VW", _ms_to_kmh),
    "wind_gust": ("VW_MAX", _ms_to_kmh),
    "wind_direction": ("DW", round),
    "precipitation_24h": ("PSUM_24", _round),
    "radiation": ("ISWR", round),
}


@dataclass(frozen=True)
class Station:
    """Eine Messstation mit ihren letzten Messwerten."""

    key: str  # z. B. "AT-05/SCHM2"
    provider: str
    name: str
    operator: str
    link: str | None
    latitude: float
    longitude: float
    elevation: int | None
    region: str | None
    time: datetime | None
    values: dict[str, float] = field(default_factory=dict)

    def current(self, now: datetime) -> bool:
        """Ist der letzte Messwert jung genug?"""
        return self.time is not None and now - self.time <= STATION_MAX_AGE

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "name": self.name,
            "operator": self.operator,
            "link": self.link,
            "lat": self.latitude,
            "lon": self.longitude,
            "elevation": self.elevation,
            "region": self.region,
            "time": self.time.isoformat() if self.time else None,
            "values": self.values,
        }


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    moment = dt_util.parse_datetime(value.replace(" ", "T", 1))
    if moment is None:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=dt_util.UTC)


def parse_stations(payload: Any, provider: str) -> list[Station]:
    """Die Stationen einer Datei; ohne Koordinaten oder Namen fehlen sie."""
    features = payload.get("features") if isinstance(payload, dict) else None
    result: list[Station] = []
    for feature in features if isinstance(features, list) else []:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties")
        coords = (feature.get("geometry") or {}).get("coordinates")
        if not isinstance(props, dict) or not isinstance(coords, list) or len(coords) < 2:
            continue
        lon, lat = _number(coords[0]), _number(coords[1])
        name = str(props.get("name") or "").strip()
        code = props.get("shortName") or props.get("plot") or feature.get("id")
        if lat is None or lon is None or not name or not code:
            continue
        elevation = _number(coords[2]) if len(coords) > 2 else None
        values: dict[str, float] = {}
        for key, (source, convert) in MEASUREMENTS.items():
            number = _number(props.get(source))
            if number is not None:
                values[key] = convert(number)
        region = str(props.get("microRegionID") or "").split(" ")[0] or None
        result.append(
            Station(
                key=f"{provider}/{code}",
                provider=provider,
                name=name,
                operator=str(props.get("operator") or "").strip(),
                link=props.get("operatorLink") or None,
                latitude=lat,
                longitude=lon,
                elevation=round(elevation) if elevation is not None else None,
                region=region,
                time=_time(props.get("date")),
                values=values,
            )
        )
    return result


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Entfernung auf der Kugel."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


class StationStore:
    """Gemeinsamer Zwischenspeicher aller Einträge: jede Datei höchstens alle 10 Minuten."""

    def __init__(self) -> None:
        self._cache: dict[str, tuple[datetime, list[Station]]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def _load(self, client: LawinenClient, provider: str, url: str) -> list[Station]:
        lock = self._locks.setdefault(url, asyncio.Lock())
        async with lock:
            now = dt_util.utcnow()
            cached = self._cache.get(url)
            if cached and now - cached[0] < STATION_REFRESH:
                return cached[1]
            try:
                stations = parse_stations(await client.stations(url), provider)
            except LawinenError as err:
                _LOGGER.debug("Messstationen %s nicht geladen: %s", url, err)
                if cached:
                    return cached[1]
                raise
            self._cache[url] = (now, stations)
            return stations

    async def async_stations(
        self, client: LawinenClient, providers: tuple[str, ...] | list[str], *, strict: bool = False
    ) -> list[Station]:
        """Alle Stationen der Warndienste; doppelte Schlüssel nur einmal.

        strict: einen Abruffehler weiterreichen statt die Datei auszulassen.
        """
        jobs = [
            (provider, url)
            for provider in dict.fromkeys(providers)
            for url in STATION_SOURCES.get(provider, ())
        ]
        results = await asyncio.gather(
            *(self._load(client, provider, url) for provider, url in jobs),
            return_exceptions=True,
        )
        stations: dict[str, Station] = {}
        for result in results:
            if isinstance(result, BaseException):
                # Nur Abruffehler auslassen; alles andere ist ein Fehler im Code
                if strict or not isinstance(result, LawinenError):
                    raise result
                continue
            for station in result:
                stations.setdefault(station.key, station)
        return list(stations.values())
