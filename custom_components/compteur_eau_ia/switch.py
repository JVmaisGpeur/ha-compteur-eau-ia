"""Interrupteur « Mode réglage » : flash allumé et aperçu en direct pendant 10 min au plus."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMeterConfigEntry
from .entity import WaterMeterEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WaterMeterConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([SetupModeSwitch(entry.runtime_data)])


class SetupModeSwitch(WaterMeterEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:camera-iris"

    def __init__(self, manager) -> None:
        super().__init__(manager, "setup_mode")

    @property
    def is_on(self) -> bool:
        return self.manager.setup_active

    @property
    def extra_state_attributes(self) -> dict:
        return {"remaining_seconds": self.manager.setup_remaining}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_setup(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_setup(False)
