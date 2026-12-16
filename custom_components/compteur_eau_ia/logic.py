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
    """Écart toléré dû à un dernier rouleau entre deux chiffres : 3 unités du dernier chiffre,
    et au moins 1 litre (v1.2.0 : avec 4 décimales, le dernier rouleau compte des dixièmes de litre)."""
    return max(3 * 10 ** (-dec_digits), 0.001) if dec_digits > 0 else 0.0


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


REBUILD_MAX_HOURS = 12  # au-delà, plus d'un m³ a pu passer : la lecture de l'IA est gardée
REBUILD_MAX_RISE = 0.1  # m³ : hausse maximale d'un passage au m³ suivant recomposé (100 L)


def rebuild_whole(
    value: float | None,
    previous: float | None,
    hours: float | None,
    max_flow: float,
    dec_digits: int,
) -> float | None:
    """Recompose les m³ d'une lecture à partir de ses décimales et du dernier index validé (v1.2.0).

    Les m³ ne changent que tous les 1 000 L : les décimales lues suffisent pour savoir où en est
    le compteur. On garde les décimales de l'IA et on cherche les m³ qui donnent un index au moins
    égal au précédent, avec une hausse plausible (débit maximal). Si les décimales sont plus basses
    que les précédentes, les rouleaux rouges sont repassés par zéro : un m³ de plus.

    La lecture n'est corrigée que si l'IA a lu des m³ plus bas que ceux trouvés, moins de 12 h
    après le dernier index validé, et dans deux cas seulement :
    - index inchangé (à l'incertitude du dernier rouleau près) : « 0122,3041 » ou « 0113,3041 »
      au lieu de « 0123,3041 » ; l'index ne bouge pas, la lecture n'est simplement plus rejetée ;
    - passage au m³ suivant : l'IA lit encore les anciens m³ (« 0123,004 » après 0123,998), hausse
      de 100 L au plus (une décimale à peine plus basse n'est jamais prise pour un passage).
    Une hausse avec des m³ plus bas que le dernier index n'est pas corrigée : à l'essai, l'IA qui se
    trompe sur les m³ se trompe souvent aussi sur les décimales (« 0122,3604 » pour « 0123,3041 »),
    et parfois deux fois de suite de la même façon. Sinon la lecture est rendue telle quelle et les
    contrôles habituels décident : une vraie baisse reste une baisse, une hausse trop forte aussi.
    """
    if value is None or previous is None or hours is None or dec_digits <= 0 or hours > REBUILD_MAX_HOURS:
        return value
    scale = 10**dec_digits
    tol = round(tolerance(dec_digits) * scale)  # incertitude du dernier rouleau
    read = round(value * scale)
    prev = round(previous * scale)
    decimals = read % scale
    limit = min(max_flow * max(hours, 1 / 60), REBUILD_MAX_RISE) * scale
    found = []
    whole = prev // scale
    while True:
        candidate = whole * scale + decimals
        delta = candidate - prev
        if delta > limit + tol:
            break
        if delta >= -tol:
            found.append(candidate)
        whole += 1
    if len(found) != 1 or read in found or read // scale >= found[0] // scale:
        return value
    rebuilt = found[0]
    stable = rebuilt - prev <= tol
    rollover = read // scale == prev // scale and rebuilt // scale == prev // scale + 1
    if not (stable or rollover):
        return value
    return round(rebuilt / scale, dec_digits)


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


def build_instructions(
    int_digits: int, dec_digits: int, extra: str = "", last_index: float | None = None
) -> str:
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
    if last_index is not None and dec_digits:
        # v1.2.0 : seuls les m³ (qui changent rarement) sont rappelés ; les décimales sont lues librement.
        whole = f"{int(last_index):0{int_digits}d}"
        text += (
            f"\n- At the last validated reading, the whole cubic metres were {whole}. They are "
            "normally the same now, or one higher if the decimal wheels have gone past zero. "
            "Still read every digit from the photo; never copy this value."
        )
    extra = (extra or "").strip()
    if extra:
        text += f"\nAdditional information from the user: {extra}"
    return text
