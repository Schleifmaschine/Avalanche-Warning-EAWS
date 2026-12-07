"""Sensoren: Gefahrenstufe, Lawinenprobleme, Tendenz und der Bericht selbst."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfSpeed,
    UnitOfTemperature,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .bulletin import (
    Bulletin,
    danger_text,
    describe_level,
    describe_problem,
    format_bound,
    render_markdown,
)
from .const import DANGER_RATINGS, DOMAIN, LABELS, PROBLEM_TYPES, PROFILE_DAYS, TENDENCIES
from .coordinator import LawinenConfigEntry, LawinenCoordinator, StationCoordinator
from .entity import LawinenEntity
from .profiles import SnowProfile

MAX_STATE_LENGTH = 255

# Lange Texte gehören nicht in die Datenbank des Recorders
LONG_ATTRIBUTES = frozenset(
    {
        "assessment",
        "snowpack",
        "weather",
        "travel_advisory",
        "tendency_text",
        "problems",
        "markdown",
    }
)


def _local_time(moment: datetime) -> str:
    return dt_util.as_local(moment).strftime("%d.%m. %H:%M")


def _iso(moment: datetime | None) -> str | None:
    return dt_util.as_local(moment).isoformat() if moment else None


def _validity(bulletin: Bulletin, expired: bool) -> dict[str, Any]:
    return {
        "valid_from": _iso(bulletin.valid_from),
        "valid_until": _iso(bulletin.valid_until),
        "main_date": bulletin.main_date,
        "expired": expired,
    }


def _level_attributes(bulletin: Bulletin, lang: str, expired: bool) -> dict[str, Any]:
    bound = bulletin.elevation_bound
    return {
        "rating": danger_text(bulletin.level(), lang),
        "description": describe_level(bulletin, lang),
        "level_above": bulletin.level("above"),
        "level_below": bulletin.level("below"),
        "elevation_bound": bound,
        "elevation_bound_text": format_bound(bound, lang),
        "level_morning": bulletin.level(period="earlier"),
        "level_afternoon": bulletin.level(period="later"),
        "daytime_change": bulletin.has_daytime_change,
        "region": bulletin.region_name,
        "region_id": bulletin.region_id,
        **_validity(bulletin, expired),
    }


def _band_attributes(band: str) -> Callable[[Bulletin, str, bool], dict[str, Any]]:
    def attributes(bulletin: Bulletin, lang: str, expired: bool) -> dict[str, Any]:
        return {
            "rating": danger_text(bulletin.level(band), lang),
            "elevation_bound": bulletin.elevation_bound,
            "level_morning": bulletin.level(band, "earlier"),
            "level_afternoon": bulletin.level(band, "later"),
        }

    return attributes


def _problem_attributes(bulletin: Bulletin, lang: str, expired: bool) -> dict[str, Any]:
    problems = [describe_problem(problem, lang) for problem in bulletin.problems]
    return {
        "count": len(problems),
        "names": [problem["name"] for problem in problems],
        "problems": problems,
    }


def _tendency_attributes(bulletin: Bulletin, lang: str, expired: bool) -> dict[str, Any]:
    return {
        "tendency": LABELS[lang]["tendency"].get(bulletin.tendency or "", bulletin.tendency),
        "tendency_text": bulletin.tendency_text,
    }


def _report_attributes(bulletin: Bulletin, lang: str, expired: bool) -> dict[str, Any]:
    return {
        "headline": bulletin.headline,
        "general_headline": bulletin.general_headline,
        "danger_level": bulletin.level(),
        "danger_description": describe_level(bulletin, lang),
        "assessment": bulletin.assessment,
        "problems": [describe_problem(problem, lang) for problem in bulletin.problems],
        "snowpack": bulletin.snowpack,
        "weather": bulletin.weather,
        "travel_advisory": bulletin.travel_advisory,
        "tendency": LABELS[lang]["tendency"].get(bulletin.tendency or "", bulletin.tendency),
        "tendency_text": bulletin.tendency_text,
        "markdown": render_markdown(bulletin, lang, expired=expired, time_format=_local_time),
        "published": _iso(bulletin.published),
        "unscheduled": bulletin.unscheduled,
        "language": bulletin.lang,
        "source": bulletin.provider_name,
        "url": bulletin.provider_url,
        "region": bulletin.region_name,
        "region_id": bulletin.region_id,
        **_validity(bulletin, expired),
    }


def _report_state(bulletin: Bulletin) -> str | None:
    text = bulletin.headline or bulletin.general_headline
    if text and len(text) > MAX_STATE_LENGTH:
        text = text[: MAX_STATE_LENGTH - 1].rstrip() + "…"
    return text


def _elevation_bound(bulletin: Bulletin) -> int | None:
    bound = bulletin.elevation_bound
    return bound if isinstance(bound, int) else None


def _known(value: str | None, options: list[str]) -> str | None:
    return value if value in options else None


@dataclass(frozen=True, kw_only=True)
class LawinenSensorDescription(SensorEntityDescription):
    """Sensorbeschreibung mit Wert- und Attributfunktion."""

    value_fn: Callable[[Bulletin], Any]
    attr_fn: Callable[[Bulletin, str, bool], dict[str, Any]] | None = None


SENSORS: tuple[LawinenSensorDescription, ...] = (
    LawinenSensorDescription(
        key="danger_level",
        translation_key="danger_level",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda b: b.level(),
        attr_fn=_level_attributes,
    ),
    LawinenSensorDescription(
        key="danger_rating",
        translation_key="danger_rating",
        device_class=SensorDeviceClass.ENUM,
        options=DANGER_RATINGS,
        value_fn=lambda b: _known(b.rating, DANGER_RATINGS),
    ),
    LawinenSensorDescription(
        key="danger_level_above",
        translation_key="danger_level_above",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda b: b.level("above"),
        attr_fn=_band_attributes("above"),
    ),
    LawinenSensorDescription(
        key="danger_level_below",
        translation_key="danger_level_below",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda b: b.level("below"),
        attr_fn=_band_attributes("below"),
    ),
    LawinenSensorDescription(
        key="elevation_bound",
        translation_key="elevation_bound",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_display_precision=0,
        value_fn=_elevation_bound,
        attr_fn=lambda b, lang, expired: {
            "treeline": b.elevation_bound == "treeline",
            "text": format_bound(b.elevation_bound, lang),
        },
    ),
    LawinenSensorDescription(
        key="avalanche_problem",
        translation_key="avalanche_problem",
        device_class=SensorDeviceClass.ENUM,
        options=PROBLEM_TYPES,
        value_fn=lambda b: _known(b.problems[0].type, PROBLEM_TYPES) if b.problems else None,
        attr_fn=_problem_attributes,
    ),
    LawinenSensorDescription(
        key="tendency",
        translation_key="tendency",
        device_class=SensorDeviceClass.ENUM,
        options=TENDENCIES,
        value_fn=lambda b: _known(b.tendency, TENDENCIES),
        attr_fn=_tendency_attributes,
    ),
    LawinenSensorDescription(
        key="report",
        translation_key="report",
        value_fn=_report_state,
        attr_fn=_report_attributes,
    ),
    LawinenSensorDescription(
        key="published",
        translation_key="published",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda b: b.published,
    ),
    LawinenSensorDescription(
        key="valid_until",
        translation_key="valid_until",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda b: b.valid_until,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LawinenConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Sensoren der Kleinregion anlegen."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(LawinenSensor(coordinator, description) for description in SENSORS),
            SnowProfileSensor(coordinator),
        ]
    )
    if stations := coordinator.stations:
        async_add_entities(
            StationSensor(stations, coordinator, key, description)
            for key in stations.keys
            for description in STATION_SENSORS
            if _station_has(stations, key, description.key)
        )


class LawinenSensor(LawinenEntity, SensorEntity):
    """Ein Wert aus dem aktuellen Lawinenbericht."""

    entity_description: LawinenSensorDescription
    _unrecorded_attributes = LONG_ATTRIBUTES

    def __init__(
        self, coordinator: LawinenCoordinator, description: LawinenSensorDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.region_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        bulletin = self.coordinator.data.bulletin
        if bulletin is None:
            return None
        return self.entity_description.value_fn(bulletin)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        data = self.coordinator.data
        attr_fn = self.entity_description.attr_fn
        if data.bulletin is None or attr_fn is None:
            return None
        return attr_fn(data.bulletin, self.coordinator.language, data.expired)


def profile_attributes(profile: SnowProfile, lang: str) -> dict[str, Any]:
    """Die Eckdaten eines Schneeprofils als Attribute."""
    labels = LABELS[lang]
    return {
        "id": profile.profile_id,
        "location": profile.location,
        "date": _iso(profile.moment),
        "elevation": profile.elevation,
        "aspect": labels["aspect"].get(profile.aspect or "", profile.aspect),
        "slope": profile.slope,
        "snow_height": profile.snow_height,
        "stability": labels["profile_stability"][profile.stability],
        "tests": list(profile.tests),
        "latitude": profile.latitude,
        "longitude": profile.longitude,
        "image_url": profile.image_url(lang),
    }


class SnowProfileSensor(LawinenEntity, SensorEntity):
    """Anzahl der Schneeprofile der letzten Wochen in der eigenen Kleinregion."""

    _attr_translation_key = "snow_profiles"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"latest", "profiles"})

    def __init__(self, coordinator: LawinenCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.region_id}_snow_profiles"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.region_profiles)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        lang = self.coordinator.language
        profiles = self.coordinator.data.region_profiles
        return {
            "days": PROFILE_DAYS,
            "latest": profile_attributes(profiles[0], lang) if profiles else None,
            "profiles": [profile_attributes(profile, lang) for profile in profiles[:10]],
        }


# Messgrößen der Messstationen; seltener gebrauchte sind anfangs ausgeschaltet
STATION_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="snow_depth",
        translation_key="station_snow_depth",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="snow_change_24h",
        translation_key="station_snow_change_24h",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="snow_change_48h",
        translation_key="station_snow_change_48h",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="snow_change_72h",
        translation_key="station_snow_change_72h",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="air_temperature",
        translation_key="station_air_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    SensorEntityDescription(
        key="surface_temperature",
        translation_key="station_surface_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="humidity",
        translation_key="station_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="wind_speed",
        translation_key="station_wind_speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="wind_gust",
        translation_key="station_wind_gust",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="wind_direction",
        translation_key="station_wind_direction",
        native_unit_of_measurement=DEGREE,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="precipitation_24h",
        translation_key="station_precipitation_24h",
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="radiation",
        translation_key="station_radiation",
        device_class=SensorDeviceClass.IRRADIANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfIrradiance.WATTS_PER_SQUARE_METER,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
)

# Ohne Messwerte beim Start (Quelle nicht erreichbar): die üblichen Größen anlegen
_STATION_FALLBACK = ("snow_depth", "snow_change_24h", "air_temperature")

_STATION_DEVICE = {"de": "Messstation {name}", "en": "Weather station {name}"}
_STATION_DATA = {"de": "Messdaten: {source}", "en": "Measurements: {source}"}
_STATION_SOURCE = {"de": "Lawinenwarndienste", "en": "avalanche warning services"}


def _station_has(stations: StationCoordinator, key: str, measurement: str) -> bool:
    station = (stations.data or {}).get(key)
    if station is None:
        return measurement in _STATION_FALLBACK
    return measurement in station.values


class StationSensor(CoordinatorEntity[StationCoordinator], SensorEntity):
    """Ein Messwert einer Messstation; älter als 3 Stunden gilt er als unbekannt."""

    _attr_has_entity_name = True

    def __init__(
        self,
        stations: StationCoordinator,
        region: LawinenCoordinator,
        key: str,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(stations)
        self.entity_description = description
        self._key = key
        entry = stations.config_entry
        station = (stations.data or {}).get(key)
        name = station.name if station else key.split("/", 1)[-1]
        lang = region.language if region.language in _STATION_DEVICE else "en"
        self._attr_unique_id = f"{region.region_id}_station_{key}_{description.key}"
        operator = station.operator if station else ""
        source = operator or _STATION_SOURCE[lang]
        self._attr_attribution = _STATION_DATA[lang].format(source=source)
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, f"{entry.entry_id}_station_{key}")},
            name=_STATION_DEVICE[lang].format(name=name),
            manufacturer=operator or None,
            model=f"{station.elevation} m" if station and station.elevation is not None else None,
            configuration_url=station.link if station else None,
            via_device=(DOMAIN, entry.entry_id),
        )

    @property
    def available(self) -> bool:
        return super().available and self._key in (self.coordinator.data or {})

    @property
    def native_value(self) -> float | None:
        station = (self.coordinator.data or {}).get(self._key)
        if station is None or not station.current(dt_util.utcnow()):
            return None
        return station.values.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        station = (self.coordinator.data or {}).get(self._key)
        if station is None:
            return None
        return {
            "measured": _iso(station.time),
            "elevation": station.elevation,
            "station": station.name,
            "region": station.region,
        }
