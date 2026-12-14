"""WebSocket-Abfrage: Karte und Berichte aller Kleinregionen für die Dashboard-Karte."""

from __future__ import annotations

from functools import partial
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN, LABELS
from .geo import current_region_ids
from .incidents import INCIDENT_APIS, season_year
from .map import map_payload
from .stations import STATION_SOURCES


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_map)
    websocket_api.async_register_command(hass, ws_incidents)
    websocket_api.async_register_command(hass, ws_stations)


def _coordinator(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> Any:
    """Den Coordinator zur Entität der Anfrage; sonst Fehler senden und None."""
    entity = er.async_get(hass).async_get(msg["entity_id"])
    entry = (
        hass.config_entries.async_get_entry(entity.config_entry_id)
        if entity and entity.config_entry_id
        else None
    )
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "Keine Entität der Lawinenwarnung")
        return None
    if entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_loaded", "Die Lawinenwarnung ist nicht geladen")
        return None

    return entry.runtime_data


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/map",
        vol.Required("entity_id"): cv.entity_id,
        # Kartengebiet; ohne Angabe das in der Integration eingestellte
        vol.Optional("area"): str,
    }
)
@websocket_api.async_response
async def ws_map(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Kartendaten zu einer Entität der Integration liefern."""
    coordinator = _coordinator(hass, connection, msg)
    if coordinator is None:
        return
    areas = coordinator.available_areas()
    area = msg.get("area") or coordinator.map_area
    if area not in {key for key, _ in areas}:
        area = coordinator.map_area
    # Ein Gebiet außerhalb des eingestellten Kartengebiets beim ersten Aufruf nachladen
    await coordinator.async_ensure_area(area)
    data = coordinator.data
    labels = LABELS[coordinator.language]
    features = coordinator.area_features(area)
    region_ids = set(current_region_ids(features, dt_util.now().date()))
    # Die Karte zu berechnen dauert bei großen Gebieten; nicht im Event-Loop
    payload = await hass.async_add_executor_job(
        partial(
            map_payload,
            features,
            {rid: bulletin for rid, bulletin in data.regions.items() if rid in region_ids},
            data.expired_regions & region_ids,
            names=coordinator.names,
            selected=coordinator.region_id,
            lang=coordinator.language,
            today=dt_util.now().date(),
            time_format=lambda moment: dt_util.as_local(moment).strftime("%d.%m. %H:%M"),
            shapes={rid: shape for rid, shape in coordinator.shapes.items() if rid in region_ids},
            profiles=coordinator.area_profiles(area),
        )
    )
    if payload is None:
        connection.send_error(msg["id"], "no_map", "Die Regionsgrenzen sind nicht geladen")
        return

    payload["title"] = labels["map_title"].format(area=coordinator.area_name(area))
    payload["area"] = area
    payload["areas"] = [
        {"id": key, "name": coordinator.area_name(key), "group": group} for key, group in areas
    ]
    connection.send_result(msg["id"], payload)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/incidents",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("area"): str,
        # Erstes Jahr der Saison (2025 = 2025/26); ohne Angabe die laufende
        vol.Optional("season"): vol.Coerce(int),
    }
)
@websocket_api.async_response
async def ws_incidents(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Gemeldete Lawinenereignisse im Kartengebiet für die Dashboard-Karte."""
    coordinator = _coordinator(hass, connection, msg)
    if coordinator is None:
        return
    area = msg.get("area") or coordinator.map_area
    if area not in {key for key, _ in coordinator.available_areas()}:
        area = coordinator.map_area
    current = season_year(dt_util.now().date())
    season = msg.get("season", current)
    if not current - 10 <= season <= current:
        season = current
    supported = any(p in INCIDENT_APIS for p in coordinator.area_providers(area))
    incidents = await coordinator.async_incidents(area, season) if supported else []
    connection.send_result(
        msg["id"],
        {
            "area": area,
            "supported": supported,
            "season": season,
            "seasons": [current, current - 1] if supported else [],
            "incidents": incidents,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/stations",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("area"): str,
    }
)
@websocket_api.async_response
async def ws_stations(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Messstationen mit ihren letzten Werten im Kartengebiet für die Dashboard-Karte."""
    coordinator = _coordinator(hass, connection, msg)
    if coordinator is None:
        return
    area = msg.get("area") or coordinator.map_area
    if area not in {key for key, _ in coordinator.available_areas()}:
        area = coordinator.map_area
    supported = any(p in STATION_SOURCES for p in coordinator.area_providers(area))
    stations = await coordinator.async_stations(area) if supported else []
    now = dt_util.utcnow()
    connection.send_result(
        msg["id"],
        {
            "area": area,
            "supported": supported,
            "stations": [
                {**station.as_dict(), "current": station.current(now)} for station in stations
            ],
        },
    )
