"""Réglages en direct : intensité et délai du flash, cadre de lecture."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMeterConfigEntry
from .const import (
    SET_CROP_HEIGHT,
    SET_CROP_LEFT,
    SET_CROP_TOP,
    SET_CROP_WIDTH,
    SET_FLASH_BRIGHTNESS,
    SET_FLASH_DELAY,
)
from .entity import WaterMeterEntity
from .manager import WaterMeterManager


@dataclass(frozen=True)
class Setting:
    key: str
    min: float
    max: float
    step: float
    unit: str | None
    icon: str
    mode: NumberMode = NumberMode.SLIDER


SETTINGS = (
    Setting(SET_FLASH_BRIGHTNESS, 1, 100, 1, PERCENTAGE, "mdi:flash"),
    Setting(SET_FLASH_DELAY, 0, 10, 0.5, UnitOfTime.SECONDS, "mdi:timer-sand", NumberMode.BOX),
    Setting(SET_CROP_LEFT, 0, 99, 1, PERCENTAGE, "mdi:arrow-collapse-right"),
    Setting(SET_CROP_TOP, 0, 99, 1, PERCENTAGE, "mdi:arrow-collapse-down"),
    Setting(SET_CROP_WIDTH, 1, 100, 1, PERCENTAGE, "mdi:arrow-expand-horizontal"),
    Setting(SET_CROP_HEIGHT, 1, 100, 1, PERCENTAGE, "mdi:arrow-expand-vertical"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: WaterMeterConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(SettingNumber(entry.runtime_data, s) for s in SETTINGS)


class SettingNumber(WaterMeterEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: WaterMeterManager, setting: Setting) -> None:
        super().__init__(manager, setting.key)
        self._key = setting.key
        self._attr_native_min_value = setting.min
        self._attr_native_max_value = setting.max
        self._attr_native_step = setting.step
        self._attr_native_unit_of_measurement = setting.unit
        self._attr_icon = setting.icon
        self._attr_mode = setting.mode

    @property
    def native_value(self) -> float:
        return self.manager.setting(self._key)

    async def async_set_native_value(self, value: float) -> None:
        await self.manager.async_set_setting(self._key, value)
