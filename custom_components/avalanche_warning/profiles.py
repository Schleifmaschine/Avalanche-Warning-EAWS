"""Schneeprofile der Lawinenwarndienste (Liste von avalanche.report) einlesen.

Ohne Home-Assistant-Importe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import re
from typing import Any

from .const import PROFILE_SVG_URL, STABILITIES

# Die ID wandert in eine Adresse – nur harmlose Zeichen zulassen
_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


@dataclass(frozen=True)
class SnowProfile:
    """Ein aufgenommenes Schneeprofil mit dem Ergebnis der Stabilitätstests."""

    profile_id: str
    moment: datetime
    latitude: float
    longitude: float
    region_id: str | None
    region_name: str | None
    location: str
    elevation: int | None
    aspect: str | None
    slope: int | None
    snow_height: int | None
    stability: str
    tests: tuple[str, ...]
    last_edit: str | None

    def image_url(self, lang: str) -> str:
        """Adresse der Profilzeichnung (SVG)."""
        return PROFILE_SVG_URL.format(id=self.profile_id, lang=lang)


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _whole(value: Any) -> int | None:
    number = _number(value)
    return None if number is None else round(number)


def _text(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def parse_profiles(payload: Any, prefix: str) -> list[SnowProfile]:
    """Die Profile eines Warndienstes (Regions-ID beginnt mit `prefix`), neueste zuerst."""
    profiles: list[SnowProfile] = []
    for raw in payload if isinstance(payload, list) else []:
        if not isinstance(raw, dict):
            continue
        profile_id = raw.get("id")
        region_id = _text(raw.get("regionId"))
        moment = _moment(raw.get("dateTime"))
        latitude, longitude = _number(raw.get("latitude")), _number(raw.get("longitude"))
        if (
            not isinstance(profile_id, str)
            or not _ID.match(profile_id)
            or not region_id
            or not (region_id == prefix or region_id.startswith(f"{prefix}-"))
            or moment is None
            or latitude is None
            or longitude is None
            or not (-90 <= latitude <= 90 and -180 <= longitude <= 180)
        ):
            continue
        stability = raw.get("stability")
        tests = tuple(
            part.strip()
            for key in ("ectScore", "rbScore", "kbtScore")
            for part in (raw.get(key) or "").split(",")
            if isinstance(raw.get(key), str) and part.strip()
        )
        profiles.append(
            SnowProfile(
                profile_id=profile_id,
                moment=moment,
                latitude=latitude,
                longitude=longitude,
                region_id=region_id,
                region_name=_text(raw.get("region")),
                location=_text(raw.get("location")) or profile_id,
                elevation=_whole(raw.get("elevation")),
                aspect=_text(raw.get("aspect")),
                slope=_whole(raw.get("slopeAngleDeg")),
                snow_height=_whole(raw.get("snowHeight")),
                stability=stability if stability in STABILITIES else "no-test",
                tests=tests,
                last_edit=_text(raw.get("lastEdit")),
            )
        )
    profiles.sort(key=lambda profile: profile.moment, reverse=True)
    return profiles


def in_region(profile: SnowProfile, region_id: str) -> bool:
    """Liegt das Profil in der Kleinregion (oder einer ihrer Unterregionen)?"""
    return bool(profile.region_id) and (
        profile.region_id == region_id or profile.region_id.startswith(f"{region_id}-")
    )
