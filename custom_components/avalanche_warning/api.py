"""Schlanker async Client für die EAWS-Lawinenberichte und -Regionen."""

from __future__ import annotations

import asyncio
from datetime import date
import gzip
import json
import logging
from typing import Any

import aiohttp

from .const import BULLETIN_URL, PROFILES_URL, REGION_GEOJSON_URL, REGION_NAMES_URL
from .incidents import INCIDENT_APIS, INCIDENTS_URL

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=30)
# Reicht für Berichte (heute, morgen), Grenzen und Namen aller Warndienste
_CACHE_SIZE = 128


class LawinenError(Exception):
    """Fehler beim Abruf der Lawinendaten."""


class LawinenClient:
    """Zugriff auf Berichte (CAAMLv6) sowie Namen und Grenzen der Kleinregionen."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        # URL -> (ETag, Daten): unveränderte Berichte werden nicht neu übertragen
        self._cache: dict[str, tuple[str, Any]] = {}

    async def _get_json(self, url: str, *, missing_ok: bool = False) -> Any:
        headers = {}
        if cached := self._cache.get(url):
            headers["If-None-Match"] = cached[0]
        try:
            async with self._session.get(url, headers=headers, timeout=TIMEOUT) as resp:
                if resp.status == 304 and cached:
                    return cached[1]
                if resp.status == 404 and missing_ok:
                    return None
                resp.raise_for_status()
                body = await resp.read()
                # Manche Dateien liegen gepackt als .gz (nicht als Content-Encoding)
                if body[:2] == b"\x1f\x8b":
                    body = gzip.decompress(body)
                data = json.loads(body)
                if etag := resp.headers.get("ETag"):
                    self._cache.pop(url, None)
                    self._cache[url] = (etag, data)
                    while len(self._cache) > _CACHE_SIZE:
                        self._cache.pop(next(iter(self._cache)))
                return data
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, OSError, EOFError) as err:
            raise LawinenError(f"Fehler beim Abruf von {url}: {err}") from err

    async def bulletin(self, provider: str, day: date, lang: str) -> dict[str, Any] | None:
        """Berichtsdatei eines Warndienstes für einen Tag; None, wenn es (noch) keine gibt.

        Gibt es keine Fassung in der gewünschten Sprache, kommt die Standardfassung.
        """
        for suffix in (f".{lang}", ""):
            url = BULLETIN_URL.format(date=day.isoformat(), provider=provider, suffix=suffix)
            data = await self._get_json(url, missing_ok=True)
            if isinstance(data, dict):
                return data
        return None

    async def region_names(self, lang: str) -> dict[str, str]:
        """Namen aller Regionen: ID -> Name."""
        data = await self._get_json(REGION_NAMES_URL.format(lang=lang))
        if not isinstance(data, dict):
            raise LawinenError("Unerwartetes Format der Regionsnamen")
        return data

    async def region_features(self, provider: str) -> list[dict[str, Any]]:
        """Grenzen der Kleinregionen eines Warndienstes (GeoJSON-Features)."""
        data = await self._get_json(REGION_GEOJSON_URL.format(provider=provider))
        if not isinstance(data, dict) or not isinstance(data.get("features"), list):
            raise LawinenError(f"Unerwartetes Format der Regionen von {provider}")
        return data["features"]

    async def profiles(self, start: date, end: date) -> list[dict[str, Any]]:
        """Alle Schneeprofile im Zeitraum (alle Warndienste)."""
        data = await self._get_json(
            PROFILES_URL.format(start=start.isoformat(), end=end.isoformat())
        )
        if not isinstance(data, list):
            raise LawinenError("Unerwartetes Format der Schneeprofile")
        return data

    async def stations(self, url: str) -> dict[str, Any]:
        """Eine Datei mit den letzten Messwerten der Messstationen (GeoJSON)."""
        data = await self._get_json(url)
        if not isinstance(data, dict) or not isinstance(data.get("features"), list):
            raise LawinenError(f"Unerwartetes Format der Messstationen ({url})")
        return data

    async def incidents(self, provider: str, season: int) -> list[dict[str, Any]]:
        """Gemeldete Lawinenereignisse eines Warndienstes in einer Saison (Rohdaten)."""
        url = INCIDENTS_URL.format(api=INCIDENT_APIS[provider], provider=provider, season=season)
        data = await self._get_json(url)
        if not isinstance(data, list):
            raise LawinenError(f"Unerwartetes Format der Lawinenereignisse von {provider}")
        return data
