"""Configuration : source de la photo, flash, IA, chiffres du compteur et contrôles."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_AI_TASK_ENTITY,
    CONF_CAMERA_ENTITY,
    CONF_CONFIRM_DELAY,
    CONF_DEC_DIGITS,
    CONF_EXTRA_INSTRUCTIONS,
    CONF_FLASH_BRIGHTNESS,
    CONF_FLASH_DELAY,
    CONF_FLASH_ENTITY,
    CONF_IMAGE_URL,
    CONF_INITIAL_INDEX,
    CONF_INT_DIGITS,
    CONF_INTERVAL,
    CONF_KEEP_IMAGES,
    CONF_MAX_FLOW,
    CONF_SOURCE_TYPE,
    DEFAULTS,
    DOMAIN,
    SOURCE_CAMERA,
    SOURCE_URL,
)

CONF_NAME = "name"
ADV = "advanced"  # section « Réglages avancés », repliée

# Réglages modifiables ensuite dans les options (tout sauf le nom et le type de source).
OPTION_KEYS = (
    CONF_CAMERA_ENTITY,
    CONF_IMAGE_URL,
    CONF_FLASH_ENTITY,
    CONF_AI_TASK_ENTITY,
    CONF_INT_DIGITS,
    CONF_DEC_DIGITS,
    CONF_INTERVAL,
    CONF_MAX_FLOW,
    CONF_CONFIRM_DELAY,
    CONF_KEEP_IMAGES,
    CONF_EXTRA_INSTRUCTIONS,
)
INT_KEYS = (CONF_FLASH_BRIGHTNESS, CONF_INT_DIGITS, CONF_DEC_DIGITS, CONF_INTERVAL, CONF_CONFIRM_DELAY, CONF_KEEP_IMAGES)


def _num(min_: float, max_: float, step: float, unit: str | None = None) -> NumberSelector:
    # Pas d'unité vide : l'interface refuse unit_of_measurement=None (formulaire impossible à afficher).
    config = NumberSelectorConfig(min=min_, max=max_, step=step, mode=NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _opt(key: str, values: dict[str, Any]) -> vol.Optional:
    """Champ facultatif pré-rempli sans valeur imposée (entités, texte)."""
    value = values.get(key)
    return vol.Optional(key, description={"suggested_value": value} if value not in (None, "") else None)


def _source_schema(source_type: str, v: dict[str, Any], flash_settings: bool = True) -> dict:
    schema: dict = {}
    if source_type == SOURCE_URL:
        schema[vol.Required(CONF_IMAGE_URL, default=v.get(CONF_IMAGE_URL, "http://"))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        )
    else:
        schema[vol.Required(CONF_CAMERA_ENTITY, default=v.get(CONF_CAMERA_ENTITY, vol.UNDEFINED))] = EntitySelector(
            EntitySelectorConfig(domain="camera")
        )
    schema[_opt(CONF_FLASH_ENTITY, v)] = EntitySelector(EntitySelectorConfig(domain=["light", "switch"]))
    if not flash_settings:
        # Intensité et délai se règlent ensuite en direct (entités du mode réglage).
        return schema
    adv = {
        vol.Required(CONF_FLASH_BRIGHTNESS, default=v.get(CONF_FLASH_BRIGHTNESS, DEFAULTS[CONF_FLASH_BRIGHTNESS])): _num(1, 100, 1, "%"),
        vol.Required(CONF_FLASH_DELAY, default=v.get(CONF_FLASH_DELAY, DEFAULTS[CONF_FLASH_DELAY])): _num(0, 10, 0.5, "s"),
    }
    schema[vol.Required(ADV)] = section(vol.Schema(adv), {"collapsed": True})
    return schema


def _reading_schema(v: dict[str, Any], with_initial: bool, include_advanced: bool = True) -> dict:
    """Champs indispensables en clair ; le reste dans « Réglages avancés », replié."""
    d = {**DEFAULTS, **v}
    schema: dict = {
        _opt(CONF_AI_TASK_ENTITY, v): EntitySelector(EntitySelectorConfig(domain="ai_task")),
        vol.Required(CONF_INT_DIGITS, default=d[CONF_INT_DIGITS]): _num(1, 8, 1),
        vol.Required(CONF_DEC_DIGITS, default=d[CONF_DEC_DIGITS]): _num(0, 4, 1),
    }
    if with_initial:
        schema[_opt(CONF_INITIAL_INDEX, v)] = _num(0, 99999999, 0.001, "m³")
    if include_advanced:
        schema[vol.Required(ADV)] = section(vol.Schema(_reading_advanced(v)), {"collapsed": True})
    return schema


def _reading_advanced(v: dict[str, Any]) -> dict:
    d = {**DEFAULTS, **v}
    return {
        vol.Required(CONF_INTERVAL, default=d[CONF_INTERVAL]): _num(5, 1440, 1, "min"),
        vol.Required(CONF_MAX_FLOW, default=d[CONF_MAX_FLOW]): _num(0.1, 50, 0.1, "m³/h"),
        vol.Required(CONF_CONFIRM_DELAY, default=d[CONF_CONFIRM_DELAY]): _num(10, 900, 10, "s"),
        vol.Required(CONF_KEEP_IMAGES, default=d[CONF_KEEP_IMAGES]): _num(0, 1000, 1),
        _opt(CONF_EXTRA_INSTRUCTIONS, v): TextSelector(TextSelectorConfig(multiline=True)),
    }


def _flat(data: dict[str, Any]) -> dict[str, Any]:
    """Aplatit la section « Réglages avancés »."""
    out = {k: v for k, v in data.items() if k != ADV}
    out.update(data.get(ADV) or {})
    return out


def _clean(data: dict[str, Any]) -> dict[str, Any]:
    out = _flat(data)
    for key in INT_KEYS:
        if key in out and out[key] is not None:
            out[key] = int(out[key])
    for key in (CONF_FLASH_ENTITY, CONF_AI_TASK_ENTITY, CONF_EXTRA_INSTRUCTIONS):
        out.setdefault(key, "")
    return out


async def _test_url(hass, url: str) -> str | None:
    """Renvoie une clé d'erreur, ou None si l'adresse donne bien une image JPEG."""
    try:
        session = async_get_clientsession(hass)
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=40)) as resp:
            if resp.status != 200:
                return "cannot_connect"
            head = await resp.content.read(4)
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
        return "cannot_connect"
    return None if head.startswith(b"\xff\xd8") else "not_image"


class CompteurEauIAConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CompteurEauIAOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_source()
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default="Compteur d'eau"): str,
                vol.Required(CONF_SOURCE_TYPE, default=SOURCE_CAMERA): SelectSelector(
                    SelectSelectorConfig(
                        options=[SOURCE_CAMERA, SOURCE_URL],
                        mode=SelectSelectorMode.LIST,
                        translation_key=CONF_SOURCE_TYPE,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_source(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        source_type = self._data[CONF_SOURCE_TYPE]
        if user_input is not None:
            if source_type == SOURCE_URL:
                if err := await _test_url(self.hass, user_input[CONF_IMAGE_URL]):
                    errors[CONF_IMAGE_URL] = err
            if not errors:
                key = user_input.get(CONF_IMAGE_URL) or user_input.get(CONF_CAMERA_ENTITY)
                await self.async_set_unique_id(f"{source_type}:{key}")
                self._abort_if_unique_id_configured()
                self._data.update(_flat(user_input))
                return await self.async_step_reading()
        values = {**self._data, **(user_input or {})}
        return self.async_show_form(
            step_id=f"source_{source_type}",
            data_schema=vol.Schema(_source_schema(source_type, values)),
            errors=errors,
        )

    # Les deux variantes de l'écran « source » partagent le même traitement.
    async_step_source_camera = async_step_source
    async_step_source_url = async_step_source

    async def async_step_reading(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data.update(_flat(user_input))
            data = _clean(self._data)
            name = data.pop(CONF_NAME)
            return self.async_create_entry(title=name, data=data)
        return self.async_show_form(
            step_id="reading", data_schema=vol.Schema(_reading_schema(self._data, with_initial=True))
        )


class CompteurEauIAOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = {**self.config_entry.data, **self.config_entry.options}
        source_type = current[CONF_SOURCE_TYPE]
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = _flat(user_input)
            if source_type == SOURCE_URL and user_input[CONF_IMAGE_URL] != current.get(CONF_IMAGE_URL):
                if err := await _test_url(self.hass, user_input[CONF_IMAGE_URL]):
                    errors[CONF_IMAGE_URL] = err
            if not errors:
                # Un champ facultatif vidé est absent de user_input : _clean le remet à "".
                return self.async_create_entry(data=_clean({k: v for k, v in user_input.items() if k in OPTION_KEYS}))
        values = {**current, **(user_input or {})}
        schema = {
            **_source_schema(source_type, values, flash_settings=False),
            **_reading_schema(values, with_initial=False, include_advanced=False),
            vol.Required(ADV): section(vol.Schema(_reading_advanced(values)), {"collapsed": True}),
        }
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema), errors=errors)
