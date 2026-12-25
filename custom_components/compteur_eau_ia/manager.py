"""Gestionnaire : prise de photo, lecture par l'IA de Home Assistant, contrôles et mémorisation."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import os
import re
from typing import Any

import aiohttp

from homeassistant.components import camera
from homeassistant.components.persistent_notification import async_create as notify_create
from homeassistant.components.persistent_notification import async_dismiss as notify_dismiss
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_call_later,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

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
    DARK_BRIGHTNESS,
    DECREASE_STREAK_NOTIFY,
    DEFAULTS,
    DOMAIN,
    SET_CROP_HEIGHT,
    SET_CROP_LEFT,
    SET_CROP_TOP,
    SET_CROP_WIDTH,
    SET_FLASH_BRIGHTNESS,
    SET_FLASH_DELAY,
    SETTING_DEFAULTS,
    SETUP_PAUSE,
    SETUP_TIMEOUT,
    EVENT_ACCEPTED,
    EVENT_MEASURE,
    EVENT_REJECTED,
    SOURCE_URL,
    STATUS_CHECKING,
    STATUS_DARK,
    STATUS_DECREASE,
    STATUS_ERROR,
    STATUS_OK,
    STATUS_READING,
    STATUS_TOO_HIGH,
    STATUS_UNREADABLE,
    STATUS_WAITING,
)
from .imaging import process as process_image
from .logic import (
    Verdict,
    average_flow_l_h,
    build_instructions,
    rebuild_whole,
    check,
    parse_index,
    readings_agree,
    too_dark,
)

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
FIRST_READ_DELAY = 60  # s après le démarrage
HTTP_TIMEOUT = 40  # s : un ESP32-CAM peut être lent
DISCARD_PAUSE = 0.3  # s entre l'image jetée et la vraie photo

_VERDICT_STATUS = {
    Verdict.UNREADABLE: STATUS_UNREADABLE,
    Verdict.NEED_CONFIRM: STATUS_UNREADABLE,
    Verdict.DECREASE: STATUS_DECREASE,
    Verdict.TOO_HIGH: STATUS_TOO_HIGH,
}


class Reading:
    """Une tentative de lecture."""

    def __init__(
        self,
        image: bytes | None,
        raw: str | None,
        readable: bool,
        value: float | None,
        when: datetime,
        dark: bool = False,
        rebuilt: bool = False,
    ) -> None:
        self.rebuilt = rebuilt  # m³ recomposés d'après les décimales (v1.2.0)
        self.image = image
        self.raw = raw
        self.readable = readable
        self.value = value
        self.when = when
        self.dark = dark  # photo trop sombre : pas envoyée à l'IA


# Noms donnés par l'intégration aux photos rejetées : rien d'autre n'est effacé à la suppression
_REJECTED_FILE = re.compile(rf"\d{{8}}_\d{{6}}_({'|'.join(v.value for v in Verdict)})_\d+\.(jpg|txt)")


def _remove_rejected(folder: str) -> None:
    """Efface les photos rejetées d'un compteur, puis les dossiers restés vides."""
    if not os.path.isdir(folder):
        return
    for name in os.listdir(folder):
        if _REJECTED_FILE.fullmatch(name):
            os.remove(os.path.join(folder, name))
    for path in (folder, os.path.dirname(folder)):
        if os.listdir(path):
            break
        os.rmdir(path)


class WaterMeterManager:
    """Pilote les lectures d'un compteur."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._lock = asyncio.Lock()
        self._stopped = False  # arrêtée : une lecture encore en cours n'écrit plus rien (v1.2.0)
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []

        self.camera_entity_id: str | None = None
        self.index: float | None = None
        self.index_time: datetime | None = None
        self.average_flow: float | None = None
        self.status: str = STATUS_WAITING
        self.last_raw: str | None = None
        self.last_value: float | None = None
        self.last_attempt: datetime | None = None
        self.last_error: str | None = None
        self.image: bytes | None = None  # image (recadrée) envoyée à l'IA
        self.image_time: datetime | None = None
        self.preview: bytes | None = None  # image complète avec le cadre et les mesures
        self.preview_time: datetime | None = None
        self.sharpness: float | None = None
        self.brightness: float | None = None
        self.glare: float | None = None
        self.settings: dict[str, float] = {}
        self.sessions: dict[str, dict[str, Any]] = {}  # mesures en cours (lave-linge…)
        self.setup_active = False
        self._setup_task: asyncio.Task | None = None
        self._setup_deadline: datetime | None = None
        self.decrease_streak = 0
        self.rejected_count = 0
        self.day_start_index: float | None = None
        self.day_start: str | None = None  # date locale (AAAA-MM-JJ) du début de journée

    # ------------------------------------------------------------ réglages
    @property
    def cfg(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.entry.data, **self.entry.options}

    @property
    def int_digits(self) -> int:
        return int(self.cfg[CONF_INT_DIGITS])

    @property
    def dec_digits(self) -> int:
        return int(self.cfg[CONF_DEC_DIGITS])

    def setting(self, key: str) -> float:
        if key in self.settings:
            return float(self.settings[key])
        if key == SET_FLASH_BRIGHTNESS:
            return float(self.cfg[CONF_FLASH_BRIGHTNESS])
        if key == SET_FLASH_DELAY:
            return float(self.cfg[CONF_FLASH_DELAY])
        return float(SETTING_DEFAULTS[key])

    def _crop(self) -> tuple[float, float, float, float]:
        return (
            self.setting(SET_CROP_LEFT),
            self.setting(SET_CROP_TOP),
            self.setting(SET_CROP_WIDTH),
            self.setting(SET_CROP_HEIGHT),
        )

    async def async_set_setting(self, key: str, value: float) -> None:
        """Réglage modifié depuis une entité « nombre » : appliqué tout de suite."""
        self.settings[key] = float(value)
        await self._save()
        if self.setup_active and key == SET_FLASH_BRIGHTNESS and self.cfg.get(CONF_FLASH_ENTITY):
            await self._flash(self.cfg[CONF_FLASH_ENTITY], True)
        self._notify()

    # ------------------------------------------------------------ cycle de vie
    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.settings = {k: float(v) for k, v in (data.get("settings") or {}).items()}
        self.sessions = dict(data.get("sessions") or {})
        if data.get("index") is not None:
            self.index = float(data["index"])
            self.index_time = dt_util.parse_datetime(data["time"]) if data.get("time") else None
            self.average_flow = data.get("average_flow")
            self.day_start_index = data.get("day_start_index")
            self.day_start = data.get("day_start")
            self.status = STATUS_OK
        elif self.cfg.get(CONF_INITIAL_INDEX) not in (None, ""):
            self.index = round(float(self.cfg[CONF_INITIAL_INDEX]), self.dec_digits)
            self.index_time = dt_util.utcnow()
            await self._save()

    @callback
    def start(self) -> None:
        interval = timedelta(minutes=max(1, int(self.cfg[CONF_INTERVAL])))
        self._unsubs.append(async_track_time_interval(self.hass, self._scheduled, interval))
        self._unsubs.append(async_call_later(self.hass, FIRST_READ_DELAY, self._scheduled))
        self._unsubs.append(async_track_time_change(self.hass, self._midnight, hour=0, minute=0, second=5))

    @callback
    def stop(self) -> None:
        self._stopped = True
        while self._unsubs:
            self._unsubs.pop()()
        if self._setup_task:
            self._setup_task.cancel()
            self._setup_task = None
        if self.setup_active and self.cfg.get(CONF_FLASH_ENTITY):
            self.hass.async_create_task(self._flash(self.cfg[CONF_FLASH_ENTITY], False))
        self.setup_active = False

    async def async_clean_up(self) -> None:
        """Compteur supprimé : données, notification et photos rejetées partent aussi (v1.2.0)."""
        await self._store.async_remove()
        notify_dismiss(self.hass, self._decrease_notification)
        folder = self._rejected_dir()
        others = self.hass.config_entries.async_entries(DOMAIN)
        if any(WaterMeterManager(self.hass, e)._rejected_dir() == folder for e in others if e is not self.entry):
            return  # un autre compteur du même nom range ses photos au même endroit
        try:
            await self.hass.async_add_executor_job(_remove_rejected, folder)
        except OSError as err:
            _LOGGER.warning("Photos rejetées non effacées : %s", err)

    @property
    def _decrease_notification(self) -> str:
        return f"{DOMAIN}_{self.entry.entry_id}_decrease"

    @callback
    def add_listener(self, cb: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(cb)

        @callback
        def _remove() -> None:
            if cb in self._listeners:
                self._listeners.remove(cb)

        return _remove

    @callback
    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    async def _save(self) -> None:
        if self._stopped:
            return
        await self._store.async_save(
            {
                "index": self.index,
                "time": self.index_time.isoformat() if self.index_time else None,
                "average_flow": self.average_flow,
                "day_start_index": self.day_start_index,
                "day_start": self.day_start,
                "settings": self.settings,
                "sessions": self.sessions,
            }
        )

    # ------------------------------------------------------------ consommation du jour
    @property
    def today_liters(self) -> float | None:
        if self.index is None:
            return None
        if self.day_start != dt_util.now().date().isoformat() or self.day_start_index is None:
            return 0.0
        return round(max(0.0, self.index - self.day_start_index) * 1000, 1)

    def _ensure_day(self) -> None:
        today = dt_util.now().date().isoformat()
        if self.day_start != today and self.index is not None:
            self.day_start, self.day_start_index = today, self.index

    async def _midnight(self, _now: datetime) -> None:
        self._ensure_day()
        await self._save()
        self._notify()

    # ------------------------------------------------------------ actions
    async def _scheduled(self, _now: datetime | None = None) -> None:
        if self.setup_active:
            _LOGGER.debug("Mode réglage actif : lecture programmée reportée")
            return
        await self.async_read()

    async def async_read(self) -> None:
        """Lance un cycle de lecture (ignoré si un cycle est déjà en cours)."""
        if self._lock.locked():
            _LOGGER.debug("Lecture déjà en cours, demande ignorée")
            return
        async with self._lock:
            try:
                await self._cycle()
            except Exception as err:  # noqa: BLE001 - on ne veut jamais casser la planification
                self.status = STATUS_ERROR
                self.last_error = str(err) or err.__class__.__name__
                _LOGGER.warning("Lecture du compteur impossible : %s", self.last_error)
            finally:
                self._notify()

    # ------------------------------------------------------------ lecture à la demande
    async def async_read_and_report(self) -> dict[str, Any]:
        """Lecture immédiate qui renvoie son résultat (pour les automatisations).

        Si une lecture est déjà en cours, on attend sa fin et on renvoie son résultat.
        """
        asked = dt_util.utcnow()
        if self._lock.locked():
            async with self._lock:
                pass
        else:
            await self.async_read()
        return self.report(asked)

    def report(self, asked: datetime | None = None) -> dict[str, Any]:
        # « fresh » : une lecture faite après la demande a confirmé l'index (même inchangé).
        fresh = bool(
            asked and self.status == STATUS_OK and self.last_attempt and self.last_attempt >= asked
        )
        return {
            "index": self.index,
            "validated_at": self.index_time.isoformat() if self.index_time else None,
            # True si l'index vient de cette lecture ; False si c'est le dernier index validé auparavant
            "fresh": fresh,
            "status": self.status,
            "ai_reading": self.last_raw,
            "error": self.last_error,
        }

    async def async_measure_start(self, name: str, read: bool = True) -> dict[str, Any]:
        """Début d'une mesure nommée (ex. « lave_linge ») : mémorise l'index de départ."""
        rep = await self.async_read_and_report() if read else self.report()
        if self.index is None:
            raise HomeAssistantError("aucun index validé : mesure impossible")
        self.sessions[name] = {
            "index": self.index,
            "time": dt_util.utcnow().isoformat(),
            "fresh": rep.get("fresh", False),
        }
        await self._save()
        return {"name": name, "start_index": self.index, "fresh": rep.get("fresh", False), "status": self.status}

    async def async_measure_stop(self, name: str, read: bool = True) -> dict[str, Any]:
        """Fin d'une mesure : renvoie les litres consommés depuis le début."""
        session = self.sessions.get(name)
        if session is None:
            raise HomeAssistantError(f"aucune mesure « {name} » en cours")
        rep = await self.async_read_and_report() if read else self.report()
        start = float(session["index"])
        started = dt_util.parse_datetime(session["time"])
        now = dt_util.utcnow()
        end = self.index if self.index is not None else start
        result = {
            "name": name,
            "liters": round(max(0.0, end - start) * 1000, 1),
            "start_index": start,
            "end_index": end,
            "duration_minutes": round((now - started).total_seconds() / 60, 1) if started else None,
            # Fiable si les deux index viennent de lectures faites au début et à la fin.
            "reliable": bool(session.get("fresh")) and rep.get("fresh", False),
            "status": self.status,
        }
        self.sessions.pop(name, None)
        await self._save()
        self.hass.bus.async_fire(EVENT_MEASURE, {"entry_id": self.entry.entry_id, **result})
        return result

    async def async_set_index(self, value: float) -> None:
        """Correction manuelle de l'index."""
        self._ensure_day()
        new = round(float(value), self.dec_digits)
        if self.index is not None and self.day_start_index is not None:
            # La correction ne doit pas fausser la consommation du jour.
            self.day_start_index = round(self.day_start_index + new - self.index, self.dec_digits + 3)
        self.index = new
        self.index_time = dt_util.utcnow()
        self.decrease_streak = 0
        self.status = STATUS_OK
        await self._save()
        self._notify()

    # ------------------------------------------------------------ lecture
    def _hours_since_index(self, when: datetime) -> float | None:
        if self.index_time is None:
            return None
        return (when - self.index_time).total_seconds() / 3600

    def _check(self, reading: Reading) -> Verdict:
        value = reading.value if reading.readable else None
        return check(
            value,
            self.index,
            self._hours_since_index(reading.when),
            float(self.cfg[CONF_MAX_FLOW]),
            self.dec_digits,
        )

    async def _cycle(self) -> None:
        self.status = STATUS_READING
        self.last_error = None
        self._notify()

        first = await self._read_once()
        verdict = self._check(first)
        # Une hausse recomposée (m³ mal lus) n'est retenue qu'après une seconde photo concordante :
        # quand l'IA se trompe sur les m³, elle peut aussi se tromper sur les décimales.
        if verdict == Verdict.STABLE or (verdict == Verdict.OK and not first.rebuilt):
            await self._conclude(verdict, first)
            return

        # Lecture douteuse : seconde photo un peu plus tard pour confirmer.
        self.status = STATUS_CHECKING
        self._notify()
        await asyncio.sleep(float(self.cfg[CONF_CONFIRM_DELAY]))
        second = await self._read_once()
        verdict2 = self._check(second)

        if verdict == Verdict.NEED_CONFIRM and verdict2 == Verdict.NEED_CONFIRM:
            # Premier index : deux lectures concordantes exigées.
            if readings_agree(first.value, second.value, self.dec_digits):
                await self._accept(max(first.value, second.value), second)  # type: ignore[type-var]
                return
            await self._reject(Verdict.UNREADABLE, [first, second])
            return

        if verdict2 == Verdict.STABLE or (
            verdict2 == Verdict.OK
            and (
                not second.rebuilt
                or (first.rebuilt and verdict == Verdict.OK and readings_agree(first.value, second.value, self.dec_digits))
            )
        ):
            await self._conclude(verdict2, second)
            return

        if (
            verdict == verdict2 == Verdict.DECREASE
            and readings_agree(first.value, second.value, self.dec_digits)
        ):
            self.decrease_streak += 1
        await self._reject(verdict2, [first, second])

    async def _conclude(self, verdict: Verdict, reading: Reading) -> None:
        self.decrease_streak = 0
        if verdict == Verdict.OK:
            await self._accept(reading.value, reading)  # type: ignore[arg-type]
            return
        # Index inchangé (ou à peine plus bas : incertitude du dernier rouleau) : pas de consommation.
        self.status = STATUS_OK
        self.average_flow = 0.0
        if reading.value == self.index:
            self.index_time = reading.when
        await self._save()

    async def _accept(self, value: float, reading: Reading) -> None:
        self._ensure_day()
        old, old_time = self.index, self.index_time
        if old is not None and old_time is not None:
            hours = (reading.when - old_time).total_seconds() / 3600
            self.average_flow = average_flow_l_h(value, old, hours)
        self.index = value
        self.index_time = reading.when
        self.status = STATUS_OK
        await self._save()
        self.hass.bus.async_fire(
            EVENT_ACCEPTED,
            {"entry_id": self.entry.entry_id, "index": value, "previous": old},
        )

    async def _reject(self, verdict: Verdict, readings: list[Reading]) -> None:
        self.status = _VERDICT_STATUS.get(verdict, STATUS_UNREADABLE)
        if readings and readings[-1].dark:
            self.status = STATUS_DARK
        self.rejected_count += 1
        await self._save_rejected(readings, verdict)
        self.hass.bus.async_fire(
            EVENT_REJECTED,
            {
                "entry_id": self.entry.entry_id,
                "reason": self.status,
                "index": self.index,
                "readings": [r.raw for r in readings],
            },
        )
        if self.decrease_streak == DECREASE_STREAK_NOTIFY and not self._stopped:
            notify_create(
                self.hass,
                (
                    f"**{self.entry.title}** : depuis {DECREASE_STREAK_NOTIFY} lectures, l'IA lit "
                    f"`{readings[-1].raw}`, plus bas que l'index enregistré `{self.index}`.\n\n"
                    "Si la photo confirme cette valeur, corrigez l'index avec l'action "
                    f"`{DOMAIN}.set_index`.\n\n"
                    f"*{self.entry.title}: the AI has read `{readings[-1].raw}` {DECREASE_STREAK_NOTIFY} "
                    f"times, below the stored index `{self.index}`. If the photo agrees, use the "
                    f"`{DOMAIN}.set_index` action.*"
                ),
                title="Compteur d'eau IA",
                notification_id=self._decrease_notification,
            )

    async def _read_once(self) -> Reading:
        when = dt_util.utcnow()
        full = await self._capture()
        image = await self._process(full, when)
        self.image, self.image_time = image, when
        self._notify()  # les caméras se mettent à jour
        if too_dark(self.brightness, DARK_BRIGHTNESS):
            # Inutile de dépenser une requête d'IA sur une photo noire.
            _LOGGER.debug("Photo trop sombre (%s %%) : pas envoyée à l'IA", self.brightness)
            self.last_raw, self.last_value, self.last_attempt = None, None, when
            return Reading(image, None, False, None, when, dark=True)
        raw, readable = await self._ask_ai()
        value = parse_index(raw, self.int_digits, self.dec_digits)
        rebuilt = rebuild_whole(
            value, self.index, self._hours_since_index(when), float(self.cfg[CONF_MAX_FLOW]), self.dec_digits
        )
        fixed = rebuilt != value
        if fixed:
            _LOGGER.debug("m³ mal lus par l'IA : %s corrigé en %s d'après les décimales", value, rebuilt)
            value = rebuilt
        self.last_raw = raw
        self.last_value = value
        self.last_attempt = when
        _LOGGER.debug("Lecture IA : %r (lisible=%s) -> %s", raw, readable, value)
        return Reading(image, raw, readable and value is not None, value, when, rebuilt=fixed)

    async def _process(self, full: bytes, when: datetime, label: str | None = None) -> bytes:
        """Recadre l'image, calcule les mesures et prépare l'aperçu ; renvoie l'image pour l'IA."""
        res = await self.hass.async_add_executor_job(process_image, full, *self._crop(), label)
        self.preview, self.preview_time = res.preview, when
        self.sharpness, self.brightness, self.glare = res.sharpness, res.brightness, res.glare
        return res.cropped

    # ------------------------------------------------------------ mode réglage
    async def async_set_setup(self, on: bool) -> None:
        """Mode réglage : flash allumé en continu et aperçu rafraîchi toutes les secondes."""
        if on == self.setup_active:
            return
        flash = self.cfg.get(CONF_FLASH_ENTITY)
        if on:
            self.setup_active = True
            self._setup_deadline = dt_util.utcnow() + timedelta(seconds=SETUP_TIMEOUT)
            if flash:
                await self._flash(flash, True)
            self._setup_task = self.hass.async_create_background_task(
                self._setup_loop(), f"{DOMAIN}_setup_{self.entry.entry_id}"
            )
        else:
            self.setup_active = False
            if self._setup_task:
                self._setup_task.cancel()
                self._setup_task = None
            if flash:
                await self._flash(flash, False)
        self._notify()

    @property
    def setup_remaining(self) -> int | None:
        if not self.setup_active or self._setup_deadline is None:
            return None
        return max(0, int((self._setup_deadline - dt_util.utcnow()).total_seconds()))

    async def _setup_loop(self) -> None:
        errors = 0
        try:
            while self.setup_active and dt_util.utcnow() < self._setup_deadline:  # type: ignore[operator]
                if not self._lock.locked():  # une lecture en cours a la priorité
                    try:
                        when = dt_util.utcnow()
                        full = await self._capture()
                        await self._process(full, when, label="REGLAGE")
                        errors = 0
                        self.last_error = None
                    except Exception as err:  # noqa: BLE001
                        errors += 1
                        self.last_error = str(err) or err.__class__.__name__
                        if errors >= 5:
                            _LOGGER.warning("Mode réglage arrêté : %s", self.last_error)
                            break
                    self._notify()
                await asyncio.sleep(SETUP_PAUSE)
        except asyncio.CancelledError:
            return
        self._setup_task = None
        await self.async_set_setup(False)

    # ------------------------------------------------------------ photo
    async def _capture(self) -> bytes:
        cfg = self.cfg
        # En mode réglage, le flash reste allumé : on ne le bascule pas à chaque image.
        flash = None if self.setup_active else cfg.get(CONF_FLASH_ENTITY)
        if flash:
            await self._flash(flash, True)
            await asyncio.sleep(self.setting(SET_FLASH_DELAY))
        try:
            if cfg[CONF_SOURCE_TYPE] == SOURCE_URL:
                return await self._fetch_url(cfg[CONF_IMAGE_URL])
            if not self.setup_active:
                # Beaucoup de caméras (ESP32-CAM) renvoient d'abord l'image gardée en mémoire,
                # prise avant le flash : on la jette et on en demande une nouvelle.
                await camera.async_get_image(self.hass, cfg[CONF_CAMERA_ENTITY], timeout=HTTP_TIMEOUT)
                await asyncio.sleep(DISCARD_PAUSE)
            img = await camera.async_get_image(self.hass, cfg[CONF_CAMERA_ENTITY], timeout=HTTP_TIMEOUT)
            return img.content
        finally:
            if flash:
                await self._flash(flash, False)

    async def _flash(self, entity_id: str, on: bool) -> None:
        domain = entity_id.split(".", 1)[0]
        data: dict[str, Any] = {"entity_id": entity_id}
        if on and domain == "light":
            data["brightness_pct"] = int(self.setting(SET_FLASH_BRIGHTNESS))
        service = "turn_on" if on else "turn_off"
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.warning("Flash %s : %s", entity_id, err)

    async def _fetch_url(self, url: str) -> bytes:
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT)) as resp:
                resp.raise_for_status()
                data = await resp.read()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise HomeAssistantError(f"photo inaccessible ({url}) : {err}") from err
        if not data.startswith(b"\xff\xd8"):
            raise HomeAssistantError(f"la réponse de {url} n'est pas une image JPEG")
        return data

    # ------------------------------------------------------------ IA
    async def _ask_ai(self) -> tuple[str | None, bool]:
        if not self.camera_entity_id:
            raise HomeAssistantError("caméra « Dernière photo » pas encore prête")
        cfg = self.cfg
        payload: dict[str, Any] = {
            "task_name": f"{self.entry.title} - lecture de l'index",
            "instructions": build_instructions(
                self.int_digits, self.dec_digits, cfg.get(CONF_EXTRA_INSTRUCTIONS, ""), self.index
            ),
            "structure": {
                "index": {
                    "description": "Water meter index, digits with a dot before the decimals",
                    "required": True,
                    "selector": {"text": {}},
                },
                "readable": {
                    "description": "false only if a digit is hidden, cut, blurred or covered by glare; a wheel between two digits is still readable",
                    "required": True,
                    "selector": {"boolean": {}},
                },
            },
            "attachments": [
                {
                    "media_content_id": f"media-source://camera/{self.camera_entity_id}",
                    "media_content_type": "image/jpeg",
                }
            ],
        }
        if cfg.get(CONF_AI_TASK_ENTITY):
            payload["entity_id"] = cfg[CONF_AI_TASK_ENTITY]
        resp = await self.hass.services.async_call(
            "ai_task", "generate_data", payload, blocking=True, return_response=True
        )
        data = (resp or {}).get("data")
        if isinstance(data, dict):
            raw = data.get("index")
            readable = data.get("readable", True)
            if isinstance(readable, str):
                readable = readable.strip().lower() in ("true", "yes", "oui", "1")
            return (None if raw is None else str(raw)), bool(readable)
        if isinstance(data, str):  # IA qui ignore la structure demandée
            return data, True
        return None, False

    # ------------------------------------------------------------ historique des rejets
    def _rejected_dir(self) -> str:
        dirs = self.hass.config.media_dirs or {}
        base = dirs.get("local") or next(iter(dirs.values()), None) or self.hass.config.path("media")
        return os.path.join(base, DOMAIN, slugify(self.entry.title) or self.entry.entry_id)

    async def _save_rejected(self, readings: list[Reading], verdict: Verdict) -> None:
        keep = int(self.cfg[CONF_KEEP_IMAGES])
        if keep <= 0 or self._stopped:
            return
        folder = self._rejected_dir()
        index, items = self.index, [(r.when, r.image, r.raw) for r in readings]

        def _write() -> None:
            os.makedirs(folder, exist_ok=True)
            for n, (when, image, raw) in enumerate(items, 1):
                stamp = dt_util.as_local(when).strftime("%Y%m%d_%H%M%S")
                name = f"{stamp}_{verdict.value}_{n}"
                if image:
                    with open(os.path.join(folder, f"{name}.jpg"), "wb") as fh:
                        fh.write(image)
                with open(os.path.join(folder, f"{name}.txt"), "w", encoding="utf-8") as fh:
                    fh.write(f"IA : {raw!r}\nIndex enregistré : {index}\nMotif : {verdict.value}\n")
            photos = sorted(f for f in os.listdir(folder) if f.endswith(".jpg"))
            for old in photos[: max(0, len(photos) - keep)]:
                for ext in (".jpg", ".txt"):
                    path = os.path.join(folder, old[:-4] + ext)
                    if os.path.exists(path):
                        os.remove(path)

        try:
            await self.hass.async_add_executor_job(_write)
        except OSError as err:
            _LOGGER.warning("Enregistrement des photos rejetées impossible : %s", err)
