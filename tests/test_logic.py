"""Tests de la logique pure : lecture de la réponse de l'IA et contrôles de vraisemblance."""
from __future__ import annotations

import importlib.util
import pathlib

_P = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "compteur_eau_ia" / "logic.py"
_spec = importlib.util.spec_from_file_location("logic", _P)
logic = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(logic)
V = logic.Verdict


def test_parse_formats():
    p = lambda raw: logic.parse_index(raw, 5, 3)  # noqa: E731
    assert p("00123.456") == 123.456
    assert p("00123,456") == 123.456
    assert p("00123456") == 123.456  # chiffres collés
    assert p(" 00 123.456 m³ ") == 123.456
    assert p("123.456 m3") == 123.456
    assert p(123.456) == 123.456
    assert p("00123") == 123.0
    assert p("12.3.4") is None
    assert p("abc") is None
    assert p("") is None
    assert p(None) is None
    assert p(True) is None
    assert p("123456.789") is None  # trop de chiffres pour 5 rouleaux


def test_check_verdicts():
    c = lambda v, prev=100.0, h=0.25: logic.check(v, prev, h, 3.0, 3)  # noqa: E731
    assert c(None) is V.UNREADABLE
    assert logic.check(100.0, None, None, 3.0, 3) is V.NEED_CONFIRM
    assert c(100.0) is V.STABLE
    assert c(99.998) is V.STABLE  # incertitude du dernier rouleau
    assert c(99.9) is V.DECREASE
    assert c(100.002) is V.OK  # petite hausse dans la tolérance
    assert c(100.5) is V.OK  # 500 L en 15 min = 2 m³/h
    assert c(101.0) is V.TOO_HIGH  # 1 m³ en 15 min = 4 m³/h
    assert c(101.0, h=24) is V.OK  # après une longue coupure
    assert c(110.0, h=None) is V.OK  # date inconnue : pas de contrôle de débit


def test_agree_and_flow():
    assert logic.readings_agree(100.001, 100.003, 3)
    assert not logic.readings_agree(100.0, 100.01, 3)
    assert not logic.readings_agree(None, 100.0, 3)
    assert logic.average_flow_l_h(100.5, 100.0, 0.25) == 2000.0
    assert logic.average_flow_l_h(100.5, 100.0, 0) is None


def test_instructions():
    txt = logic.build_instructions(5, 3, "upper line only")
    assert '"00123.456"' in txt and "upper line only" in txt
    assert '"12"' not in logic.build_instructions(2, 0)
    assert '"23"' in logic.build_instructions(2, 0)


def test_photo_trop_sombre():
    assert logic.too_dark(1.2, 5.0)
    assert not logic.too_dark(47.0, 5.0)
    assert not logic.too_dark(None, 5.0)  # mesure indisponible : on ne bloque pas


def test_rouleau_entre_deux_chiffres_reste_lisible():
    txt = logic.build_instructions(4, 4)
    assert "not a reason to set readable to false" in txt
    assert "Set readable to false only if" in txt
    assert '"0123.4567"' in txt
