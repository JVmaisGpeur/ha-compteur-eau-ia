"""Base des entités : un appareil Home Assistant par compteur."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import CONF_IMAGE_URL, CONF_SOURCE_TYPE, DOMAIN, MANUFACTURER, SOURCE_URL
from .manager import WaterMeterManager


class WaterMeterEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: WaterMeterManager, key: str) -> None:
        self.manager = manager
        entry = manager.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        # Champs rassemblés avant de créer DeviceInfo : depuis Home Assistant
        # 2026.12, DeviceInfo n'est plus modifiable comme un dictionnaire.
        fields: dict = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": entry.title,
            "manufacturer": MANUFACTURER,
            "model": "Compteur d'eau lu par IA",
        }
        cfg = manager.cfg
        if cfg.get(CONF_SOURCE_TYPE) == SOURCE_URL and cfg.get(CONF_IMAGE_URL, "").startswith("http"):
            fields["configuration_url"] = "/".join(cfg[CONF_IMAGE_URL].split("/", 3)[:3])
        self._attr_device_info = DeviceInfo(**fields)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.manager.add_listener(self.async_write_ha_state))

    async def async_set_index(self, value: float) -> None:
        """Action compteur_eau_ia.set_index (acceptée sur n'importe quelle entité du compteur)."""
        await self.manager.async_set_index(value)

    async def async_read_with_response(self) -> dict:
        return await self.manager.async_read_and_report()

    async def async_measure_start(self, name: str, read: bool = True) -> dict:
        return await self.manager.async_measure_start(name, read)

    async def async_measure_stop(self, name: str, read: bool = True) -> dict:
        return await self.manager.async_measure_stop(name, read)
