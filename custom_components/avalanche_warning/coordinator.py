"""DataUpdateCoordinator: holt die Berichte und wählt den gerade gültigen aus."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import LawinenClient, LawinenError
from .bulletin import Bulletin, parse_bulletins, select_current
from .geo import current_region_ids, feature_center, in_bbox
from .incidents import INCIDENT_APIS, parse_incidents
from .map import region_shapes
from .profiles import SnowProfile, in_region, parse_profiles
from .stations import STATION_REFRESH, STATION_SOURCES, Station, StationStore
from .const import (
    CONF_LANGUAGE,
    CONF_MAP_AREA,
    CONF_PROVIDER,
    CONF_REGION_ID,
    CONF_REGION_NAME,
    DEFAULT_LANGUAGE,
    DEFAULT_MAP_AREA,
    DOMAIN,
    EXPIRED_GRACE,
    FEATURES_REFRESH,
    INCIDENTS_REFRESH,
    LANGUAGES,
    MAP_AREA_PROVIDER,
    MAP_AREAS,
    PROFILE_DAYS,
    PROVIDERS,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type LawinenConfigEntry = ConfigEntry[LawinenCoordinator]


def station_store(hass: HomeAssistant) -> StationStore:
    """Ein Zwischenspeicher der Messstationen für alle Einträge."""
    domain_data: dict[str, Any] = hass.data.setdefault(DOMAIN, {})
    if "stations" not in domain_data:
        domain_data["stations"] = StationStore()
    return domain_data["stations"]


def map_providers(provider: str, map_area: str) -> tuple[str, ...]:
    """Warndienste auf der Gefahrenkarte, der eigene zuerst."""
    area = MAP_AREAS.get(map_area)
    return tuple(dict.fromkeys((provider, *(area["providers"] if area else ()))))


def _provider_of(region_id: str, providers: tuple[str, ...]) -> str | None:
    """Warndienst einer Region; der längste passt (ES-CT-L-01 gehört zu ES-CT-L, nicht ES-CT)."""
    matches = [p for p in providers if region_id == p or region_id.startswith(f"{p}-")]
    return max(matches, key=len) if matches else None


def _in_area(feature: dict[str, Any], bbox: tuple[float, float, float, float] | None) -> bool:
    if bbox is None:
        return True
    center = feature_center(feature)
    return center is not None and in_bbox(*center, bbox)


def _current_regions(
    payloads: dict[str, list[Any]],
    region_ids: list[str],
    now: datetime,
    own: tuple[str, Bulletin | None, bool],
) -> tuple[dict[str, Bulletin | None], frozenset[str]]:
    """Den gültigen Bericht jeder Kleinregion wählen (läuft im Executor)."""
    own_id, own_bulletin, own_expired = own
    providers = tuple(payloads)
    regions: dict[str, Bulletin | None] = {}
    expired: set[str] = set()
    for region_id in region_ids:
        if region_id == own_id:
            bulletin, is_expired = own_bulletin, own_expired
        else:
            provider = _provider_of(region_id, providers)
            bulletins = [
                b
                for payload in (payloads[provider] if provider else [])
                for b in parse_bulletins(payload, region_id)
            ]
            bulletin, is_expired = select_current(bulletins, now, EXPIRED_GRACE)
        regions[region_id] = bulletin
        if bulletin and is_expired:
            expired.add(region_id)
    return regions, frozenset(expired)


@dataclass
class LawinenData:
    """Der aktuelle Bericht einer Kleinregion (None außerhalb der Saison)."""

    bulletin: Bulletin | None = None
    expired: bool = False
    # Aktueller Bericht aller Kleinregionen des Warndienstes (für die Karte)
    regions: dict[str, Bulletin | None] = field(default_factory=dict)
    expired_regions: frozenset[str] = frozenset()
    # Schneeprofile der letzten Wochen im Gebiet des Warndienstes, neueste zuerst
    profiles: tuple[SnowProfile, ...] = ()
    # … und davon jene in der eigenen Kleinregion
    region_profiles: tuple[SnowProfile, ...] = ()

    @property
    def levels(self) -> dict[str, int | None]:
        """Höchste Gefahrenstufe je Kleinregion."""
        return {rid: (b.level() if b else None) for rid, b in self.regions.items()}


class LawinenCoordinator(DataUpdateCoordinator[LawinenData]):
    """Lädt die Berichtsdateien von heute und morgen und wählt den gültigen Bericht."""

    config_entry: LawinenConfigEntry

    def __init__(self, hass: HomeAssistant, entry: LawinenConfigEntry) -> None:
        self.region_id: str = entry.data[CONF_REGION_ID]
        self.region_name: str = entry.data.get(CONF_REGION_NAME) or self.region_id
        self.provider: str = entry.data[CONF_PROVIDER]
        language = entry.options.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
        self.language: str = language if language in LANGUAGES else DEFAULT_LANGUAGE
        map_area = entry.options.get(CONF_MAP_AREA, DEFAULT_MAP_AREA)
        self.map_area: str = map_area if map_area in MAP_AREAS else DEFAULT_MAP_AREA
        # Warndienste auf der Gefahrenkarte; die Sensoren nutzen nur den eigenen
        self.map_providers: tuple[str, ...] = map_providers(self.provider, self.map_area)
        # Von Dashboard-Karten zusätzlich angeforderte Warndienste (bis zum Neustart)
        self._extra_providers: tuple[str, ...] = ()
        self._area_lock = asyncio.Lock()
        # (Warndienst, Saison) -> (Abrufzeit, Lawinenereignisse)
        self._incidents: dict[tuple[str, int], tuple[datetime, list[dict[str, Any]]]] = {}
        self.client = LawinenClient(async_get_clientsession(hass))
        # Grenzen der Kleinregionen des Warndienstes; None, solange sie nicht geladen sind
        self.features: list[dict[str, Any]] | None = None
        # … und alle geladenen Regionen, ohne Zuschnitt auf das Gebiet (für die Auswahl
        # kleinerer Gebiete in der Dashboard-Karte, z. B. ganz Frankreich bei „Alpen“)
        self.all_features: list[dict[str, Any]] = []
        self._provider_features: dict[str, list[dict[str, Any]]] = {}
        self.names: dict[str, str] = {}
        # Vereinfachte Grenzen in Längen-/Breitengraden für die Karte mit Hintergrund
        self.shapes: dict[str, dict[str, Any]] = {}
        self._profiles: tuple[SnowProfile, ...] = ()
        self._features_loaded: datetime | None = None
        # Gewählte Messstationen mit eigenem, kürzerem Abruftakt
        self.stations: StationCoordinator | None = None
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self.region_id}",
            update_interval=UPDATE_INTERVAL,
        )

    @property
    def map_area_name(self) -> str:
        """Name des Kartengebiets für Titel, z. B. „Salzburg“ oder „Österreich“."""
        return self.area_name(self.map_area)

    def area_name(self, area: str) -> str:
        info = MAP_AREAS.get(area) or PROVIDERS.get(area) or PROVIDERS.get(self.provider) or {}
        return info.get(self.language, area)

    def area_providers(self, area: str) -> tuple[str, ...]:
        """Warndienste eines Gebiets: der eigene, ein Land/Gebirge oder ein einzelner Dienst."""
        if area == self.map_area:
            return self.map_providers
        if area in MAP_AREAS:
            return tuple(MAP_AREAS[area]["providers"])
        if area in PROVIDERS:
            return (area,)
        return (self.provider,)

    @property
    def loaded_providers(self) -> tuple[str, ...]:
        """Warndienste, deren Berichte und Grenzen geladen werden, der eigene zuerst."""
        return tuple(dict.fromkeys((*self.map_providers, *self._extra_providers)))

    def available_areas(self) -> list[tuple[str, str]]:
        """Alle wählbaren Gebiete als (ID, Gruppe): Länder und Gebirge ("area"), dann die
        einzelnen Warndienste wie Bundesländer ("service"). Nicht geladene Gebiete lädt
        async_ensure_area bei Bedarf nach."""
        areas: list[str] = []
        covered = {(self.provider,)}
        for area, info in MAP_AREAS.items():
            providers = tuple(info["providers"])
            if providers in covered and area != self.map_area:
                continue
            areas.append(area)
            covered.add(providers)
        # Der eigene Warndienst (z. B. Salzburg) steht bei den Bundesländern
        singles = sorted(
            [MAP_AREA_PROVIDER, *(p for p in PROVIDERS if (p,) not in covered)],
            key=self.area_name,
        )
        return [(a, "area") for a in areas] + [(p, "service") for p in singles]

    async def async_ensure_area(self, area: str) -> None:
        """Die Warndienste eines Gebiets nachladen, falls sie noch fehlen."""
        async with self._area_lock:
            missing = [p for p in self.area_providers(area) if p not in self.loaded_providers]
            if not missing:
                return
            self._extra_providers = (*self._extra_providers, *missing)
            await self.async_refresh()

    def area_features(self, area: str) -> list[dict[str, Any]]:
        """Regionsgrenzen eines (geladenen) Kartengebiets."""
        if area == self.map_area:
            return self.features or []
        return self.area_features_unloaded(area)

    def area_features_unloaded(self, area: str) -> list[dict[str, Any]]:
        providers = self.area_providers(area)
        bbox = (MAP_AREAS.get(area) or {}).get("bbox")
        return [
            feature
            for provider in providers
            for feature in self._provider_features.get(provider, [])
            if provider == self.provider or _in_area(feature, bbox)
        ]

    def area_profiles(self, area: str) -> tuple[SnowProfile, ...]:
        """Schneeprofile im Kartengebiet."""
        providers = self.area_providers(area)
        bbox = (MAP_AREAS.get(area) or {}).get("bbox")
        loaded = self.loaded_providers
        return tuple(
            p
            for p in self.data.profiles
            if (owner := _provider_of(p.region_id or "", loaded)) in providers
            and (bbox is None or owner == self.provider or in_bbox(p.latitude, p.longitude, bbox))
        )

    async def async_incidents(self, area: str, season: int) -> list[dict[str, Any]]:
        """Lawinenereignisse eines Gebiets in einer Saison, neueste zuerst.

        Nur die Warndienste mit eigener Ereignis-Datenbank (Österreich, Bayern);
        abgerufen erst, wenn eine Dashboard-Karte sie zeigt, und eine Weile zwischengespeichert.
        """
        providers = [p for p in self.area_providers(area) if p in INCIDENT_APIS]
        now = dt_util.utcnow()

        async def load(provider: str) -> list[dict[str, Any]]:
            key = (provider, season)
            cached = self._incidents.get(key)
            if cached and now - cached[0] < INCIDENTS_REFRESH:
                return cached[1]
            try:
                incidents = parse_incidents(await self.client.incidents(provider, season), provider)
            except LawinenError as err:
                _LOGGER.debug("Lawinenereignisse von %s nicht geladen: %s", provider, err)
                return cached[1] if cached else []
            self._incidents[key] = (now, incidents)
            return incidents

        results = await asyncio.gather(*(load(p) for p in providers))
        bbox = (MAP_AREAS.get(area) or {}).get("bbox")
        incidents = [
            incident
            for provider, items in zip(providers, results, strict=True)
            for incident in items
            if bbox is None or provider == self.provider or in_bbox(incident["lat"], incident["lon"], bbox)
        ]
        incidents.sort(key=lambda incident: incident["time"] or "", reverse=True)
        return incidents

    @property
    def region_center(self) -> tuple[float, float] | None:
        """Mitte der eigenen Kleinregion (Breite, Länge)."""
        for feature in self.features or []:
            if (feature.get("properties") or {}).get("id") == self.region_id:
                return feature_center(feature)
        return None

    async def async_stations(self, area: str) -> list[Station]:
        """Messstationen eines Kartengebiets (nur Warndienste mit Messnetz-Dateien)."""
        providers = [p for p in self.area_providers(area) if p in STATION_SOURCES]
        stations = await station_store(self.hass).async_stations(self.client, providers)
        bbox = (MAP_AREAS.get(area) or {}).get("bbox")
        return [
            s
            for s in stations
            if bbox is None or s.provider == self.provider or in_bbox(s.latitude, s.longitude, bbox)
        ]

    async def _async_load_features(self) -> None:
        """Regionsgrenzen für die Karte laden; ein Fehler lässt die Sensoren unberührt.

        Fehlen die Grenzen eines anderen Warndienstes, fehlt er auf der Karte und wird
        beim nächsten Abruf erneut versucht.
        """
        now = dt_util.utcnow()
        providers = self.loaded_providers
        fresh = self._features_loaded and now - self._features_loaded < FEATURES_REFRESH
        # Frisch geladen: nur die Grenzen neu angeforderter Warndienste holen
        fetch = [p for p in providers if not fresh or p not in self._provider_features]
        if not fetch:
            return
        results = await asyncio.gather(
            *(self.client.region_features(p) for p in fetch),
            return_exceptions=True,
        )
        complete = True
        for provider, result in zip(fetch, results, strict=True):
            if isinstance(result, LawinenError):
                _LOGGER.debug("Regionsgrenzen von %s nicht geladen: %s", provider, result)
                complete = False
            elif isinstance(result, BaseException):
                raise result
            else:
                self._provider_features[provider] = result
        if self.provider not in self._provider_features:
            return
        if complete and not fresh:
            self._features_loaded = now
        self.all_features = [
            feature
            for provider in providers
            for feature in self._provider_features.get(provider, [])
        ]
        # Vom eigenen Warndienst alle Regionen, von den anderen nur die im Gebiet
        self.features = self.area_features_unloaded(self.map_area)
        self.shapes = await self.hass.async_add_executor_job(
            region_shapes, self.all_features, dt_util.now().date()
        )
        try:
            self.names = await self.client.region_names(self.language)
        except LawinenError as err:
            _LOGGER.debug("Regionsnamen nicht geladen: %s", err)

    async def _async_load_profiles(self, today: date) -> tuple[SnowProfile, ...]:
        """Schneeprofile laden; bei einem Fehler bleiben die zuletzt geladenen stehen."""
        try:
            payload = await self.client.profiles(today - timedelta(days=PROFILE_DAYS), today)
        except LawinenError as err:
            _LOGGER.debug("Schneeprofile nicht geladen: %s", err)
            oldest = dt_util.utcnow() - timedelta(days=PROFILE_DAYS + 1)
            self._profiles = tuple(p for p in self._profiles if p.moment >= oldest)
        else:
            # ES-CT umfasst als Präfix auch ES-CT-L: doppelte Profile nur einmal
            profiles = {
                p.profile_id: p
                for prefix in self.loaded_providers
                for p in parse_profiles(payload, prefix)
            }
            self._profiles = tuple(
                sorted(profiles.values(), key=lambda profile: profile.moment, reverse=True)
            )
        return self._profiles

    async def _async_payloads(self, provider: str, today: date) -> list[Any]:
        """Berichtsdateien von morgen und heute; ein Fehler wirft LawinenError."""
        # Der Bericht für morgen erscheint am späten Nachmittag und gilt ab dann.
        return [
            await self.client.bulletin(provider, day, self.language)
            for day in (today + timedelta(days=1), today)
        ]

    async def _async_other_payloads(self, provider: str, today: date) -> list[Any]:
        """Berichte eines anderen Warndienstes der Karte; bei einem Fehler keine."""
        try:
            return await self._async_payloads(provider, today)
        except LawinenError as err:
            _LOGGER.debug("Berichte von %s nicht geladen: %s", provider, err)
            return []

    async def _async_update_data(self) -> LawinenData:
        today = dt_util.now().date()
        now = dt_util.utcnow()
        others = self.loaded_providers[1:]
        try:
            own_payloads, *other_payloads = await asyncio.gather(
                self._async_payloads(self.provider, today),
                *(self._async_other_payloads(provider, today) for provider in others),
            )
        except LawinenError as err:
            raise UpdateFailed(str(err)) from err

        bulletin, expired = select_current(
            [b for payload in own_payloads for b in parse_bulletins(payload, self.region_id)],
            now,
            EXPIRED_GRACE,
        )
        if bulletin and not bulletin.region_name:
            bulletin.region_name = self.region_name

        await self._async_load_features()
        regions, expired_regions = await self.hass.async_add_executor_job(
            _current_regions,
            {self.provider: own_payloads, **dict(zip(others, other_payloads, strict=True))},
            # Alle geladenen Regionen, damit die Dashboard-Karte kleinere Gebiete zeigen kann
            current_region_ids(self.all_features, today),
            now,
            (self.region_id, bulletin, expired),
        )
        profiles = await self._async_load_profiles(today)
        return LawinenData(
            bulletin=bulletin,
            expired=expired,
            regions=regions,
            expired_regions=expired_regions,
            profiles=profiles,
            region_profiles=tuple(p for p in profiles if in_region(p, self.region_id)),
        )


class StationCoordinator(DataUpdateCoordinator[dict[str, Station]]):
    """Die letzten Messwerte der gewählten Messstationen, alle 10 Minuten."""

    config_entry: LawinenConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: LawinenConfigEntry, client: LawinenClient, keys: list[str]
    ) -> None:
        self.keys: tuple[str, ...] = tuple(dict.fromkeys(keys))
        self.client = client
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_REGION_ID]} stations",
            update_interval=STATION_REFRESH,
        )

    async def _async_update_data(self) -> dict[str, Station]:
        providers = tuple(dict.fromkeys(key.split("/", 1)[0] for key in self.keys))
        try:
            stations = await station_store(self.hass).async_stations(
                self.client, providers, strict=True
            )
        except LawinenError as err:
            raise UpdateFailed(str(err)) from err
        by_key = {station.key: station for station in stations}
        return {key: by_key[key] for key in self.keys if key in by_key}
