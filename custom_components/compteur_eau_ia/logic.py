"""Logique pure (sans Home Assistant) : lecture du texte de l'IA et contrôles de vraisemblance."""
from __future__ import annotations

from enum import Enum
import re


class Verdict(str, Enum):
    """Résultat du contrôle d'une lecture."""

    OK = "ok"  # index plausible, accepté
    STABLE = "stable"  # index identique ou à peine plus bas (incertitude du dernier rouleau)
    NEED_CONFIRM = "need_confirm"  # aucun index connu : il faut deux lectures concordantes
    UNREADABLE = "unreadable"  # l'IA n'a pas pu lire, ou réponse inexploitable
    DECREASE = "decrease"  # index nettement plus bas que le précédent
    TOO_HIGH = "too_high"  # hausse impossible au vu du débit maximal


_UNIT = re.compile(r"m\s*[3³]|m\^?3|litres?|liters?|l\b", re.IGNORECASE)


def parse_index(raw: object, int_digits: int, dec_digits: int) -> float | None:
    """Convertit la réponse de l'IA en index (m³), ou None si inexploitable."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        text = repr(float(raw))
    else:
        text = str(raw)
    text = _UNIT.sub("", text).strip().replace(",", ".")
    text = re.sub(r"[\s'_]", "", text)
    if not text or not re.fullmatch(r"\d+(\.\d+)?", text):
        return None
    if "." not in text and dec_digits > 0 and len(text) == int_digits + dec_digits:
        # Tous les chiffres collés : on remet la virgule à sa place.
        text = f"{text[:int_digits]}.{text[int_digits:]}"
    try:
        value = float(text)
    except ValueError:
        return None
    if value >= 10**int_digits:
        return None
    return round(value, dec_digits)


def too_dark(brightness: float | None, limit: float) -> bool:
    """Photo trop sombre pour être lue (None : mesure indisponible, on ne bloque pas)."""
    return brightness is not None and brightness < limit


def tolerance(dec_digits: int) -> float:
    """Écart toléré dû à un dernier rouleau entre deux chiffres (3 unités du dernier chiffre)."""
    return 3 * 10 ** (-dec_digits) if dec_digits > 0 else 0.0


def check(
    value: float | None,
    previous: float | None,
    hours: float | None,
    max_flow: float,
    dec_digits: int,
) -> Verdict:
    """Contrôle une lecture par rapport au dernier index validé.

    hours : temps écoulé depuis la validation du précédent index.
    max_flow : débit maximal plausible en m³/h.
    """
    if value is None:
        return Verdict.UNREADABLE
    if previous is None:
        return Verdict.NEED_CONFIRM
    tol = tolerance(dec_digits)
    delta = round(value - previous, dec_digits + 3)
    if delta < -tol - 1e-9:
        return Verdict.DECREASE
    if delta <= 0:
        return Verdict.STABLE
    if hours is not None and delta > tol + 1e-9:
        if delta / max(hours, 1 / 60) > max_flow:
            return Verdict.TOO_HIGH
    return Verdict.OK


def readings_agree(a: float | None, b: float | None, dec_digits: int) -> bool:
    """Deux lectures donnent-elles le même index (à la tolérance près) ?"""
    if a is None or b is None:
        return False
    return abs(a - b) <= tolerance(dec_digits) + 1e-9


def average_flow_l_h(new: float, old: float, hours: float) -> float | None:
    """Débit moyen en L/h entre deux index."""
    if hours <= 0:
        return None
    return round((new - old) * 1000 / hours, 1)


def build_instructions(int_digits: int, dec_digits: int, extra: str = "") -> str:
    """Consigne envoyée à l'IA (en anglais : meilleure précision des modèles)."""
    example = ("0" * int_digits + "123")[-int_digits:] + ("." + "4567890"[:dec_digits] if dec_digits else "")
    if dec_digits:
        layout = (
            f"The index has {int_digits} digits for whole cubic metres (usually black or white "
            f"wheels) followed by {dec_digits} decimal digits for fractions of a cubic metre "
            "(usually red wheels or small red dials)."
        )
    else:
        layout = f"The index has {int_digits} digits for whole cubic metres."
    text = (
        "You are reading the index of a mechanical water meter on the attached photo.\n"
        f"{layout}\n"
        "Rules:\n"
        "- Read only the counter index, left to right. Ignore the serial number, the year, "
        "the flow class and any other printed number.\n"
        "- When a wheel is between two digits, use the lower one (between 9 and 0, use 9). "
        "A wheel between two digits is normal, especially the rightmost one, which turns all "
        "the time: it is not a reason to set readable to false.\n"
        "- For a dial with a needle, use the last number the needle has passed.\n"
        f"- Return the full index as text with a dot before the decimals and keep leading "
        f'zeros, for example "{example}".\n'
        "- Set readable to false only if a digit is hidden, cut, blurred beyond recognition "
        "or covered by glare, and still give your best guess in index."
    )
    extra = (extra or "").strip()
    if extra:
        text += f"\nAdditional information from the user: {extra}"
    return text
