"""Kleinregion zu einer Koordinate finden (ohne externe Bibliotheken)."""

from __future__ import annotations

from datetime import date
from typing import Any


def in_bbox(lat: float, lon: float, bbox: tuple[float, float, float, float]) -> bool:
    """bbox = (lat_min, lon_min, lat_max, lon_max)."""
    return bbox[0] <= lat <= bbox[2] and bbox[1] <= lon <= bbox[3]


def _in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    j = len(ring) - 1
    for i, point in enumerate(ring):
        xi, yi = point[0], point[1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _polygons(geometry: dict[str, Any]) -> list[list[list[list[float]]]]:
    if geometry.get("type") == "Polygon":
        return [geometry.get("coordinates") or []]
    if geometry.get("type") == "MultiPolygon":
        return geometry.get("coordinates") or []
    return []


def _is_current(properties: dict[str, Any], today: date) -> bool:
    """Regionsgrenzen ändern sich: nur heute gültige Regionen verwenden."""
    start, end = properties.get("start_date"), properties.get("end_date")
    try:
        if start and date.fromisoformat(start) > today:
            return False
        if end and date.fromisoformat(end) <= today:
            return False
    except ValueError:
        return True
    return True


def feature_center(feature: dict[str, Any]) -> tuple[float, float] | None:
    """Mitte (lat, lon) des umschließenden Rechtecks einer Region."""
    points = [
        point
        for polygon in _polygons(feature.get("geometry") or {})
        if polygon
        for point in polygon[0]
    ]
    if not points:
        return None
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    return (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2


def current_region_ids(features: list[dict[str, Any]], today: date) -> list[str]:
    """IDs aller heute gültigen Kleinregionen."""
    return [
        f["properties"]["id"]
        for f in features
        if f.get("properties", {}).get("id") and _is_current(f["properties"], today)
    ]


def find_region(
    features: list[dict[str, Any]], lat: float, lon: float, today: date
) -> str | None:
    """ID der Kleinregion, in der die Koordinate liegt."""
    for feature in features:
        properties = feature.get("properties") or {}
        if not properties.get("id") or not _is_current(properties, today):
            continue
        for polygon in _polygons(feature.get("geometry") or {}):
            if not polygon or not _in_ring(lon, lat, polygon[0]):
                continue
            if any(_in_ring(lon, lat, hole) for hole in polygon[1:]):
                continue
            return properties["id"]
    return None
