"""Traitement d'image (Pillow) : recadrage, mesures de netteté / luminosité / reflets, aperçu annoté.

Fonctions bloquantes : à appeler dans un exécuteur. Pillow est fourni avec Home Assistant ;
s'il manque, l'image est utilisée telle quelle et les mesures restent vides.
"""
from __future__ import annotations

from dataclasses import dataclass
import io

try:  # pragma: no cover - dépend de l'installation
    from PIL import Image, ImageDraw, ImageFilter, ImageStat

    HAS_PIL = True
except ImportError:  # pragma: no cover
    HAS_PIL = False

ANALYSIS_WIDTH = 400  # la netteté est mesurée à taille fixe pour ne pas dépendre de la résolution
GLARE_LEVEL = 250  # pixel considéré comme « brûlé » (reflet)


@dataclass
class Processed:
    cropped: bytes  # image envoyée à l'IA
    preview: bytes  # image complète avec le cadre et les mesures
    sharpness: float | None = None
    brightness: float | None = None  # %
    glare: float | None = None  # % de pixels brûlés


def crop_box(width: int, height: int, left: float, top: float, w: float, h: float) -> tuple[int, int, int, int]:
    """Cadre en pixels à partir de pourcentages, toujours dans l'image et d'au moins 8 px."""
    left = min(max(left, 0.0), 99.0)
    top = min(max(top, 0.0), 99.0)
    w = min(max(w, 1.0), 100.0 - left)
    h = min(max(h, 1.0), 100.0 - top)
    x0, y0 = round(width * left / 100), round(height * top / 100)
    x1 = max(x0 + 8, round(width * (left + w) / 100))
    y1 = max(y0 + 8, round(height * (top + h) / 100))
    return x0, y0, min(x1, width), min(y1, height)


def is_full(left: float, top: float, w: float, h: float) -> bool:
    return left <= 0 and top <= 0 and w >= 100 and h >= 100


def measure(img: "Image.Image") -> tuple[float, float, float]:
    """Netteté (variance du laplacien), luminosité % et reflets % d'une image."""
    gray = img.convert("L")
    if gray.width > ANALYSIS_WIDTH:
        gray = gray.resize((ANALYSIS_WIDTH, max(1, round(gray.height * ANALYSIS_WIDTH / gray.width))))
    lap = gray.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128))
    sharpness = round(ImageStat.Stat(lap).var[0], 1)
    brightness = round(ImageStat.Stat(gray).mean[0] / 255 * 100, 1)
    hist = gray.histogram()
    total = max(1, sum(hist))
    glare = round(sum(hist[GLARE_LEVEL:]) / total * 100, 2)
    return sharpness, brightness, glare


def process(data: bytes, left: float, top: float, w: float, h: float, label: str | None = None) -> Processed:
    """Recadre, mesure et prépare l'aperçu annoté."""
    if not HAS_PIL:
        return Processed(cropped=data, preview=data)
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:  # noqa: BLE001 - image illisible : on la transmet telle quelle
        return Processed(cropped=data, preview=data)
    img = img.convert("RGB")
    box = crop_box(img.width, img.height, left, top, w, h)
    zone = img.crop(box)
    sharpness, brightness, glare = measure(zone)

    if is_full(left, top, w, h):
        cropped = data
    else:
        out = io.BytesIO()
        zone.save(out, "JPEG", quality=92)
        cropped = out.getvalue()

    prev = img.copy()
    draw = ImageDraw.Draw(prev)
    thick = max(2, img.width // 300)
    draw.rectangle(box, outline=(255, 40, 40), width=thick)
    text = f"Nettete {sharpness:.0f}  Lum. {brightness:.0f}%  Reflets {glare:.1f}%"
    if label:
        text = f"{label}  |  {text}"
    draw.rectangle((0, 0, img.width, 22), fill=(0, 0, 0))
    draw.text((6, 5), text, fill=(255, 255, 255))
    out = io.BytesIO()
    prev.save(out, "JPEG", quality=80)
    return Processed(cropped=cropped, preview=out.getvalue(), sharpness=sharpness, brightness=brightness, glare=glare)
