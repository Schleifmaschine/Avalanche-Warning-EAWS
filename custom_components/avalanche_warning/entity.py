"""Gemeinsame Basis für alle Entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN, PROVIDERS
from .coordinator import LawinenCoordinator

# Gerätename je Sprache des Berichts; daraus entstehen die Entity-IDs
_DEVICE = {
    "de": ("Lawinenwarnung {region}", "Lawinenwarndienst {provider}", "Kleinregion {id}"),
    "en": ("Avalanche warning {region}", "Avalanche warning service {provider}", "Micro-region {id}"),
}


class LawinenEntity(CoordinatorEntity[LawinenCoordinator]):
    """Basis-Entity mit Device-Info (ein Service-Device pro Kleinregion)."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: LawinenCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        lang = coordinator.language if coordinator.language in _DEVICE else "en"
        provider = PROVIDERS.get(coordinator.provider, {})
        name, manufacturer, model = _DEVICE[lang]
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer=manufacturer.format(provider=provider.get(lang, coordinator.provider)),
            model=model.format(id=coordinator.region_id),
            name=name.format(region=coordinator.region_name),
            configuration_url=provider.get("url"),
        )
