"""Diagnosedaten für Avalanche Warning (EAWS)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import LawinenConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LawinenConfigEntry
) -> dict[str, Any]:
    """Konfiguration und den zuletzt geladenen Bericht ausgeben."""
    data = entry.runtime_data.data
    return {
        "data": dict(entry.data),
        "options": dict(entry.options),
        "expired": data.expired,
        "bulletin": asdict(data.bulletin) if data.bulletin else None,
    }
