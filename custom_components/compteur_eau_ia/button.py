"""Bouton « Lire maintenant »."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMeterConfigEntry
from .entity import WaterMeterEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WaterMeterConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ReadNowButton(entry.runtime_data)])


class ReadNowButton(WaterMeterEntity, ButtonEntity):
    def __init__(self, manager) -> None:
        super().__init__(manager, "read_now")

    async def async_press(self) -> None:
        # Le cycle peut durer plusieurs minutes (confirmation) : on ne bloque pas l'interface.
        self.hass.async_create_task(self.manager.async_read())
