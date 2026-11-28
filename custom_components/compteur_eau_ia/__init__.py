"""Compteur d'eau IA : l'IA de Home Assistant lit l'index d'un compteur d'eau sur une photo."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .manager import WaterMeterManager

type WaterMeterConfigEntry = ConfigEntry[WaterMeterManager]


async def async_setup_entry(hass: HomeAssistant, entry: WaterMeterConfigEntry) -> bool:
    manager = WaterMeterManager(hass, entry)
    await manager.async_load()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    manager.start()
    entry.async_on_unload(manager.stop)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: WaterMeterConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: WaterMeterConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: WaterMeterConfigEntry) -> None:
    await WaterMeterManager(hass, entry).async_remove_store()
