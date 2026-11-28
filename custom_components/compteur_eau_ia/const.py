"""Constantes de l'intégration Compteur d'eau IA."""
from __future__ import annotations

DOMAIN = "compteur_eau_ia"
MANUFACTURER = "JVmaisGpeur"
PLATFORMS = ["camera", "sensor", "button", "number", "switch"]

# Source de la photo
CONF_SOURCE_TYPE = "source_type"
SOURCE_CAMERA = "camera"
SOURCE_URL = "url"
CONF_CAMERA_ENTITY = "camera_entity"
CONF_IMAGE_URL = "image_url"

# Flash
CONF_FLASH_ENTITY = "flash_entity"
CONF_FLASH_BRIGHTNESS = "flash_brightness"
CONF_FLASH_DELAY = "flash_delay"

# IA et lecture
CONF_AI_TASK_ENTITY = "ai_task_entity"
CONF_INT_DIGITS = "int_digits"
CONF_DEC_DIGITS = "dec_digits"
CONF_EXTRA_INSTRUCTIONS = "extra_instructions"

# Contrôles et planning
CONF_INTERVAL = "interval_minutes"
CONF_CONFIRM_DELAY = "confirm_delay"
CONF_MAX_FLOW = "max_flow"
CONF_INITIAL_INDEX = "initial_index"
CONF_KEEP_IMAGES = "keep_images"

DEFAULTS = {
    CONF_FLASH_BRIGHTNESS: 40,
    CONF_FLASH_DELAY: 1.5,
    CONF_INT_DIGITS: 5,
    CONF_DEC_DIGITS: 3,
    CONF_INTERVAL: 15,
    CONF_CONFIRM_DELAY: 120,
    CONF_MAX_FLOW: 3.0,
    CONF_KEEP_IMAGES: 50,
    CONF_EXTRA_INSTRUCTIONS: "",
}

# États du capteur « État »
STATUS_WAITING = "waiting"
STATUS_READING = "reading"
STATUS_CHECKING = "checking"
STATUS_OK = "ok"
STATUS_UNREADABLE = "unreadable"
STATUS_DARK = "dark"
STATUS_DECREASE = "decrease"
STATUS_TOO_HIGH = "too_high"
STATUS_ERROR = "error"
STATUS_OPTIONS = [
    STATUS_WAITING,
    STATUS_READING,
    STATUS_CHECKING,
    STATUS_OK,
    STATUS_UNREADABLE,
    STATUS_DARK,
    STATUS_DECREASE,
    STATUS_TOO_HIGH,
    STATUS_ERROR,
]

EVENT_REJECTED = f"{DOMAIN}_rejected"
EVENT_ACCEPTED = f"{DOMAIN}_accepted"
EVENT_MEASURE = f"{DOMAIN}_measure"

# Nombre de cycles où deux lectures concordantes donnent un index plus bas
# avant de proposer une correction à l'utilisateur.
DECREASE_STREAK_NOTIFY = 3

# Réglages modifiables en direct (entités « nombre »), mémorisés par l'intégration
SET_FLASH_BRIGHTNESS = "flash_brightness"
SET_FLASH_DELAY = "flash_delay"
SET_CROP_LEFT = "crop_left"
SET_CROP_TOP = "crop_top"
SET_CROP_WIDTH = "crop_width"
SET_CROP_HEIGHT = "crop_height"
SETTING_DEFAULTS = {
    SET_CROP_LEFT: 0.0,
    SET_CROP_TOP: 0.0,
    SET_CROP_WIDTH: 100.0,
    SET_CROP_HEIGHT: 100.0,
}

# Photo trop sombre : luminosité moyenne de la zone de lecture (%) en dessous de laquelle
# la photo n'est pas envoyée à l'IA (flash pas allumé à temps, image d'avant le flash…).
DARK_BRIGHTNESS = 5.0

SETUP_TIMEOUT = 600  # s : le mode réglage s'arrête seul au bout de 10 min
SETUP_PAUSE = 1.0  # s entre deux images de l'aperçu
