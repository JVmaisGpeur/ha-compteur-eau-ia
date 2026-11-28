"""Capteurs : index, débit moyen, état, dernière lecture de l'IA, dernière lecture validée."""
from __future__ import annotations

from datetime import datetime

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfVolume, UnitOfVolumeFlowRate
from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMeterConfigEntry
from .const import STATUS_OPTIONS
from .entity import WaterMeterEntity
from .manager import WaterMeterManager

SERVICE_SET_INDEX = "set_index"


async def async_setup_entry(
    hass: HomeAssistant, entry: WaterMeterConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    m = entry.runtime_data
    async_add_entities(
        [IndexSensor(m), TodaySensor(m), FlowSensor(m), StatusSensor(m), LastReadingSensor(m), LastValidSensor(m),
         ImageMeasure(m, "sharpness", None, "mdi:image-filter-center-focus"),
         ImageMeasure(m, "brightness", PERCENTAGE, "mdi:brightness-6"),
         ImageMeasure(m, "glare", PERCENTAGE, "mdi:flare")]
    )
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_SET_INDEX,
        {vol.Required("value"): vol.All(vol.Coerce(float), vol.Range(min=0))},
        "async_set_index",
    )
    platform.async_register_entity_service(
        "read", {}, "async_read_with_response", supports_response=SupportsResponse.OPTIONAL
    )
    session = {vol.Required("name"): cv.string, vol.Optional("read", default=True): cv.boolean}
    platform.async_register_entity_service(
        "measure_start", session, "async_measure_start", supports_response=SupportsResponse.OPTIONAL
    )
    platform.async_register_entity_service(
        "measure_stop", session, "async_measure_stop", supports_response=SupportsResponse.OPTIONAL
    )


class IndexSensor(WaterMeterEntity, SensorEntity):
    """Index du compteur, utilisable dans le tableau de bord Énergie (Eau)."""

    _attr_device_class = SensorDeviceClass.WATER
    # TOTAL et non TOTAL_INCREASING : une correction à la baisse ne compte pas comme une remise à zéro.
    _attr_state_class = SensorStateClass.TOTAL
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS

    def __init__(self, manager: WaterMeterManager) -> None:
        super().__init__(manager, "index")
        self._attr_suggested_display_precision = manager.dec_digits

    @property
    def native_value(self) -> float | None:
        return self.manager.index

    @property
    def extra_state_attributes(self) -> dict:
        t = self.manager.index_time
        return {"validated_at": t.isoformat() if t else None}


class TodaySensor(WaterMeterEntity, SensorEntity):
    """Consommation depuis minuit (pour les tableaux de bord ; le tableau Énergie utilise l'index)."""

    _attr_device_class = SensorDeviceClass.WATER
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfVolume.LITERS
    _attr_suggested_display_precision = 0

    def __init__(self, manager: WaterMeterManager) -> None:
        super().__init__(manager, "today")

    @property
    def native_value(self) -> float | None:
        return self.manager.today_liters


class FlowSensor(WaterMeterEntity, SensorEntity):
    """Débit moyen entre les deux dernières lectures validées."""

    _attr_device_class = SensorDeviceClass.VOLUME_FLOW_RATE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfVolumeFlowRate.LITERS_PER_HOUR
    _attr_suggested_display_precision = 0

    def __init__(self, manager: WaterMeterManager) -> None:
        super().__init__(manager, "average_flow")

    @property
    def native_value(self) -> float | None:
        return self.manager.average_flow


class StatusSensor(WaterMeterEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUS_OPTIONS

    def __init__(self, manager: WaterMeterManager) -> None:
        super().__init__(manager, "status")

    @property
    def native_value(self) -> str:
        return self.manager.status

    @property
    def extra_state_attributes(self) -> dict:
        m = self.manager
        return {
            "last_error": m.last_error,
            "rejected_count": m.rejected_count,
            "decrease_streak": m.decrease_streak,
        }


class LastReadingSensor(WaterMeterEntity, SensorEntity):
    """Texte brut renvoyé par l'IA à la dernière tentative."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, manager: WaterMeterManager) -> None:
        super().__init__(manager, "last_reading")

    @property
    def native_value(self) -> str | None:
        raw = self.manager.last_raw
        return raw[:255] if raw else raw

    @property
    def extra_state_attributes(self) -> dict:
        m = self.manager
        return {
            "parsed_value": m.last_value,
            "attempted_at": m.last_attempt.isoformat() if m.last_attempt else None,
        }


class LastValidSensor(WaterMeterEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, manager: WaterMeterManager) -> None:
        super().__init__(manager, "last_valid")

    @property
    def native_value(self) -> datetime | None:
        return self.manager.index_time


class ImageMeasure(WaterMeterEntity, SensorEntity):
    """Mesures de la zone de lecture : netteté (plus c'est haut, plus c'est net), luminosité, reflets."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager: WaterMeterManager, key: str, unit: str | None, icon: str) -> None:
        super().__init__(manager, key)
        self._key = key
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._attr_suggested_display_precision = 1 if key == "glare" else 0

    @property
    def native_value(self) -> float | None:
        return getattr(self.manager, self._key)
