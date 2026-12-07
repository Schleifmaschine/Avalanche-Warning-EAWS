"""Config Flow: Kleinregion über den Standort oder aus einer Liste wählen."""

from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    LocationSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.util import dt as dt_util

from .api import LawinenClient, LawinenError
from .const import (
    CONF_LANGUAGE,
    CONF_MAP_AREA,
    CONF_PROVIDER,
    CONF_REGION_ID,
    CONF_REGION_NAME,
    CONF_STATIONS,
    DEFAULT_LANGUAGE,
    DEFAULT_MAP_AREA,
    DOMAIN,
    LANGUAGES,
    MAP_AREA_PROVIDER,
    MAP_AREAS,
    PROVIDERS,
)
from .geo import current_region_ids, find_region, in_bbox
from .stations import STATION_SOURCES, distance_km

# Messstationen zur Auswahl: höchstens so weit von der Mitte der Kleinregion entfernt
STATION_RADIUS_KM = 40
STATION_CHOICES = 80

LANGUAGE_NAMES = {"de": "Deutsch", "en": "English"}


def _language_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=lang, label=LANGUAGE_NAMES[lang]) for lang in LANGUAGES
            ],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


class LawinenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Eine Kleinregion einrichten."""

    VERSION = 1

    def __init__(self) -> None:
        self._provider: str | None = None
        self._detected: str | None = None
        self._features: dict[str, list[dict[str, Any]]] = {}

    @property
    def _ui_language(self) -> str:
        lang = (self.hass.config.language or DEFAULT_LANGUAGE).split("-")[0]
        return lang if lang in LANGUAGES else "en"

    def _client(self) -> LawinenClient:
        return LawinenClient(async_get_clientsession(self.hass))

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Auswahl: Standort auf der Karte oder Region aus der Liste."""
        return self.async_show_menu(step_id="user", menu_options=["location", "provider"])

    async def async_step_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Die Kleinregion zu einem Punkt auf der Karte suchen."""
        errors: dict[str, str] = {}

        if user_input is not None:
            lat = user_input[CONF_LOCATION][CONF_LATITUDE]
            lon = user_input[CONF_LOCATION][CONF_LONGITUDE]
            candidates = [
                key for key, provider in PROVIDERS.items() if in_bbox(lat, lon, provider["bbox"])
            ]
            client = self._client()
            try:
                results = await asyncio.gather(
                    *(client.region_features(key) for key in candidates)
                )
            except LawinenError:
                errors["base"] = "cannot_connect"
            else:
                today = dt_util.now().date()
                for key, features in zip(candidates, results, strict=True):
                    self._features[key] = features
                    if region_id := find_region(features, lat, lon, today):
                        self._provider, self._detected = key, region_id
                        return await self.async_step_region()
                errors["base"] = "no_region"

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_LOCATION,
                    default={
                        CONF_LATITUDE: self.hass.config.latitude,
                        CONF_LONGITUDE: self.hass.config.longitude,
                    },
                ): LocationSelector(),
            }
        )
        return self.async_show_form(step_id="location", data_schema=schema, errors=errors)

    async def async_step_provider(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Den Lawinenwarndienst (Bundesland) wählen."""
        if user_input is not None:
            self._provider, self._detected = user_input[CONF_PROVIDER], None
            return await self.async_step_region()

        lang = self._ui_language
        options = sorted(
            (
                SelectOptionDict(value=key, label=provider[lang])
                for key, provider in PROVIDERS.items()
            ),
            key=lambda option: option["label"],
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_PROVIDER): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                ),
            }
        )
        return self.async_show_form(step_id="provider", data_schema=schema)

    async def async_step_region(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Die Kleinregion und die Sprache des Berichts festlegen."""
        assert self._provider is not None
        provider = self._provider
        client = self._client()
        try:
            if provider not in self._features:
                self._features[provider] = await client.region_features(provider)
            names_ui = await client.region_names(self._ui_language)
        except LawinenError:
            return self.async_abort(reason="cannot_connect")

        region_ids = current_region_ids(self._features[provider], dt_util.now().date())
        if not region_ids:
            return self.async_abort(reason="no_regions")

        if user_input is not None:
            region_id = user_input[CONF_REGION_ID]
            language = user_input[CONF_LANGUAGE]
            await self.async_set_unique_id(region_id)
            self._abort_if_unique_id_configured()
            names = names_ui
            if language != self._ui_language:
                try:
                    names = await client.region_names(language)
                except LawinenError:
                    names = names_ui
            name = (names.get(region_id) or names_ui.get(region_id) or region_id).strip()
            return self.async_create_entry(
                title=name,
                data={
                    CONF_REGION_ID: region_id,
                    CONF_REGION_NAME: name,
                    CONF_PROVIDER: provider,
                },
                options={CONF_LANGUAGE: language},
            )

        options = sorted(
            (
                SelectOptionDict(
                    value=region_id,
                    label=f"{(names_ui.get(region_id) or region_id).strip()} ({region_id})",
                )
                for region_id in region_ids
            ),
            key=lambda option: option["label"],
        )
        region_key: Any = vol.Required(CONF_REGION_ID)
        if self._detected in region_ids:
            region_key = vol.Required(CONF_REGION_ID, default=self._detected)
        schema = vol.Schema(
            {
                region_key: SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Required(
                    CONF_LANGUAGE,
                    default=self._ui_language if self._ui_language in LANGUAGES else "en",
                ): _language_selector(),
            }
        )
        return self.async_show_form(
            step_id="region",
            data_schema=schema,
            description_placeholders={"provider": PROVIDERS[provider][self._ui_language]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LawinenOptionsFlow()


def _map_area_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[MAP_AREA_PROVIDER, *MAP_AREAS],
            mode=SelectSelectorMode.DROPDOWN,
            translation_key=CONF_MAP_AREA,
        )
    )


class LawinenOptionsFlow(OptionsFlow):
    """Sprache des Berichts, Gebiet der Gefahrenkarte und Messstationen ändern."""

    async def _station_options(self) -> list[SelectOptionDict]:
        """Messstationen in der Nähe der Kleinregion, die nächsten zuerst."""
        from .coordinator import station_store  # noqa: PLC0415

        selected: list[str] = list(self.config_entry.options.get(CONF_STATIONS, []))
        coordinator = getattr(self.config_entry, "runtime_data", None)
        center = coordinator.region_center if coordinator else None
        if center is None:
            center = (self.hass.config.latitude, self.hass.config.longitude)
        lat, lon = center
        margin = 0.6
        providers = [
            key
            for key in STATION_SOURCES
            if in_bbox(
                lat,
                lon,
                (
                    PROVIDERS[key]["bbox"][0] - margin,
                    PROVIDERS[key]["bbox"][1] - margin,
                    PROVIDERS[key]["bbox"][2] + margin,
                    PROVIDERS[key]["bbox"][3] + margin,
                ),
            )
        ]
        stations = []
        if coordinator and providers:
            stations = await station_store(self.hass).async_stations(coordinator.client, providers)
        nearby = sorted(
            (
                (distance_km(lat, lon, station.latitude, station.longitude), station)
                for station in stations
            ),
            key=lambda item: item[0],
        )
        options: list[SelectOptionDict] = []
        for distance, station in nearby:
            if distance > STATION_RADIUS_KM and station.key not in selected:
                continue
            if len(options) >= STATION_CHOICES and station.key not in selected:
                continue
            parts = [station.name]
            if station.elevation is not None:
                parts.append(f"{station.elevation} m")
            parts.append(f"{distance:.0f} km")
            if (snow := station.values.get("snow_depth")) is not None:
                parts.append(f"❄ {snow:.0f} cm")
            options.append(SelectOptionDict(value=station.key, label=" · ".join(parts)))
        # Gewählte, die gerade fehlen, bleiben wählbar
        known = {option["value"] for option in options}
        options.extend(
            SelectOptionDict(value=key, label=key) for key in selected if key not in known
        )
        return options

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        fields: dict[Any, Any] = {
            vol.Required(
                CONF_LANGUAGE,
                default=self.config_entry.options.get(CONF_LANGUAGE, DEFAULT_LANGUAGE),
            ): _language_selector(),
            vol.Required(
                CONF_MAP_AREA,
                default=self.config_entry.options.get(CONF_MAP_AREA, DEFAULT_MAP_AREA),
            ): _map_area_selector(),
        }
        if station_options := await self._station_options():
            fields[
                vol.Optional(
                    CONF_STATIONS,
                    default=list(self.config_entry.options.get(CONF_STATIONS, [])),
                )
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=station_options,
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
