"""Avalanche Warning (EAWS) – aktuelle Gefahrenstufe und Lawinenbericht der Lawinenwarndienste."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import CONF_STATIONS, DOMAIN
from .coordinator import LawinenConfigEntry, LawinenCoordinator, StationCoordinator
from .websocket import async_register_websocket

_LOGGER = logging.getLogger(__name__)

PLATFORMS = (Platform.IMAGE, Platform.SENSOR)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_FILE = "avalanche-warning-map-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILE}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Abfrage für die Kartendaten und die Dashboard-Karte bereitstellen."""
    async_register_websocket(hass)
    try:
        await _async_register_card(hass)
    except Exception:  # noqa: BLE001 - die Sensoren sollen auch ohne Karte laufen
        _LOGGER.warning(
            "Die interaktive Lawinenkarte konnte nicht registriert werden", exc_info=True
        )
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Die Karte ausliefern und in jedem Dashboard automatisch laden."""
    # Der ganze Ordner: die Karte selbst und die mitgelieferte Kartenbibliothek Leaflet
    folder = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"/{DOMAIN}", str(folder), cache_headers=False)]
    )
    if "frontend" not in hass.config.components:
        return
    from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415

    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")


async def async_setup_entry(hass: HomeAssistant, entry: LawinenConfigEntry) -> bool:
    """Config Entry einrichten."""
    coordinator = LawinenCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    if keys := entry.options.get(CONF_STATIONS):
        # Fehlen die Messwerte beim Start, sind nur die Stationssensoren nicht verfügbar
        coordinator.stations = StationCoordinator(hass, entry, coordinator.client, keys)
        await coordinator.stations.async_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LawinenConfigEntry) -> bool:
    """Config Entry entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: LawinenConfigEntry) -> None:
    """Nach Änderung der Optionen neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)
