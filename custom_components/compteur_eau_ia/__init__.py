"""Compteur d'eau IA : l'IA de Home Assistant lit l'index d'un compteur d'eau sur une photo."""
from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, PLATFORMS
from .manager import WaterMeterManager

type WaterMeterConfigEntry = ConfigEntry[WaterMeterManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
FRONTEND = Path(__file__).parent / "frontend"
CARD = "compteur-eau-ia-card.js"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Carte fournie avec l'intégration : servie et chargée automatiquement, sans installation séparée."""
    integration = await async_get_integration(hass, DOMAIN)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"/{DOMAIN}/{CARD}", str(FRONTEND / CARD), cache_headers=False)]
    )
    add_extra_js_url(hass, f"/{DOMAIN}/{CARD}?v={integration.version}")
    return True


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
