"""Gefahrenkarte des Warndienstes als Bild (SVG)."""

from __future__ import annotations

from functools import partial
from typing import Any

from homeassistant.components.image import Image, ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import LABELS
from .coordinator import LawinenConfigEntry, LawinenCoordinator
from .entity import LawinenEntity
from .map import map_revision, render_map
from .sensor import profile_attributes


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LawinenConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Die Karte der Kleinregion anlegen."""
    coordinator = entry.runtime_data
    async_add_entities([LawinenMap(hass, coordinator), LatestSnowProfile(hass, coordinator)])


class LawinenMap(LawinenEntity, ImageEntity):
    """Alle Kleinregionen des Warndienstes, gefärbt nach Gefahrenstufe."""

    _attr_content_type = "image/svg+xml"
    _attr_translation_key = "danger_map"
    # Bei der Österreich-Karte über 140 Einträge: nicht bei jeder Änderung in die Datenbank
    _unrecorded_attributes = frozenset({"levels"})

    def __init__(self, hass: HomeAssistant, coordinator: LawinenCoordinator) -> None:
        super().__init__(coordinator)
        ImageEntity.__init__(self, hass)
        self._attr_unique_id = f"{coordinator.region_id}_danger_map"
        self._svg: bytes | None = None
        # Zählt die Zeichenaufträge; ein überholter Auftrag schreibt nichts mehr
        self._render_job = 0

    async def async_added_to_hass(self) -> None:
        """Die erste Karte zeichnen, bevor der Zustand geschrieben wird."""
        await super().async_added_to_hass()
        await self._async_render()

    async def _async_render(self) -> bool:
        """Die Karte im Executor neu zeichnen; der Zeitstempel ändert sich nur bei neuem Inhalt.

        Gibt False zurück, wenn inzwischen ein neuerer Auftrag läuft.
        """
        self._render_job += 1
        job = self._render_job
        coordinator = self.coordinator
        data = coordinator.data
        labels = LABELS[coordinator.language]
        if data.bulletin and data.bulletin.valid_until:
            until = dt_util.as_local(data.bulletin.valid_until).strftime("%d.%m. %H:%M")
            key = "map_expired" if data.expired else "map_valid"
            subtitle = labels[key].format(until=until)
        else:
            subtitle = labels["map_none"]
        # Alle Grenzpunkte zu durchlaufen dauert; nicht im Event-Loop
        svg = await self.hass.async_add_executor_job(
            partial(
                render_map,
                coordinator.features or [],
                data.levels,
                highlight=coordinator.region_id,
                title=labels["map_title"].format(area=coordinator.map_area_name),
                subtitle=subtitle,
                lang=coordinator.language,
                today=dt_util.now().date(),
                names=coordinator.names,
            )
        )
        if job != self._render_job:
            return False
        content = svg.encode("utf-8") if svg else None
        if content != self._svg:
            self._svg = content
            self._attr_image_last_updated = dt_util.utcnow() if content else None
        return True

    async def _async_render_and_write(self) -> None:
        if await self._async_render():
            super()._handle_coordinator_update()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Erst neu zeichnen, dann den Zustand schreiben."""
        self.coordinator.config_entry.async_create_background_task(
            self.hass, self._async_render_and_write(), f"{self.entity_id} render map"
        )

    @property
    def available(self) -> bool:
        return super().available and self._svg is not None

    async def async_image(self) -> bytes | None:
        return self._svg

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        return {
            "levels": data.levels,
            # Ändert sich bei jedem neuen Bericht; die interaktive Karte lädt dann neu
            "revision": map_revision(data.regions, data.expired_regions, data.profiles),
        }


class LatestSnowProfile(LawinenEntity, ImageEntity):
    """Die Zeichnung des neuesten Schneeprofils in der eigenen Kleinregion."""

    _attr_translation_key = "latest_snow_profile"

    def __init__(self, hass: HomeAssistant, coordinator: LawinenCoordinator) -> None:
        super().__init__(coordinator)
        ImageEntity.__init__(self, hass)
        self._attr_unique_id = f"{coordinator.region_id}_latest_snow_profile"
        self._update()

    def _update(self) -> None:
        profiles = self.coordinator.data.region_profiles
        url = profiles[0].image_url(self.coordinator.language) if profiles else None
        if url != self._attr_image_url:
            self._attr_image_url = url
            self._cached_image = None
            self._attr_image_last_updated = dt_util.utcnow() if url else None

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return super().available and bool(self._attr_image_url)

    async def _async_load_image_from_url(self, url: str) -> Image | None:
        """Das Profil laden; den Zeichensatz aus dem Typ entfernen.

        Der Server liefert "image/svg+xml; charset=utf-8", und mit einem Zeichensatz
        im Typ kann Home Assistant das Bild nicht ausliefern.
        """
        image = await super()._async_load_image_from_url(url)
        if image is None:
            return None
        return Image(content_type=image.content_type.split(";", 1)[0].strip(), content=image.content)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        profiles = self.coordinator.data.region_profiles
        if not profiles:
            return None
        return profile_attributes(profiles[0], self.coordinator.language)
