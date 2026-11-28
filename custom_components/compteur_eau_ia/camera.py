"""Caméra « Dernière photo » : la photo envoyée à l'IA."""
from __future__ import annotations

from homeassistant.components.camera import Camera
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterMeterConfigEntry
from .entity import WaterMeterEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WaterMeterConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([LastPhotoCamera(entry.runtime_data), PreviewCamera(entry.runtime_data)])


class LastPhotoCamera(WaterMeterEntity, Camera):
    """Dernière photo envoyée à l'IA (recadrée selon le cadre de lecture)."""

    _attr_content_type = "image/jpeg"

    def __init__(self, manager) -> None:
        WaterMeterEntity.__init__(self, manager, "last_photo")
        Camera.__init__(self)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.manager.camera_entity_id = self.entity_id

    async def async_will_remove_from_hass(self) -> None:
        self.manager.camera_entity_id = None
        await super().async_will_remove_from_hass()

    @property
    def available(self) -> bool:
        return self.manager.image is not None

    @property
    def extra_state_attributes(self) -> dict:
        t = self.manager.image_time
        return {"taken_at": t.isoformat() if t else None}

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        return self.manager.image


class PreviewCamera(WaterMeterEntity, Camera):
    """Aperçu : image complète avec le cadre de lecture et les mesures (en direct en mode réglage)."""

    _attr_content_type = "image/jpeg"
    _attr_frame_interval = 1.0

    def __init__(self, manager) -> None:
        WaterMeterEntity.__init__(self, manager, "preview")
        Camera.__init__(self)

    @property
    def available(self) -> bool:
        return self.manager.preview is not None

    @property
    def extra_state_attributes(self) -> dict:
        t = self.manager.preview_time
        return {"taken_at": t.isoformat() if t else None, "setup_mode": self.manager.setup_active}

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        return self.manager.preview
