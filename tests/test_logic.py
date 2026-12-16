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


def test_m3_mal_lus_recomposes():
    """v1.2.0 : erreurs sur les m³ corrigées grâce aux décimales et au dernier index (exemples inventés)."""
    r = lambda v, prev, h=0.25: logic.rebuild_whole(v, prev, h, 3.0, 4)  # noqa: E731
    assert r(122.3500, 123.3500) == 123.35  # « 0122 » au lieu de « 0123 », index inchangé
    assert r(113.3505, 123.3500) == 123.3505  # « 0113 », dernier rouleau entre deux chiffres
    # Hausse avec des m³ lus trop bas : pas corrigée (décimales peut-être fausses aussi).
    assert r(122.3520, 123.3500) == 122.352
    assert r(122.3604, 123.3041) == 122.3604
    assert r(123.3520, 123.3500) == 123.352  # bonne lecture : inchangée
    assert r(123.3500, 123.3500) == 123.35  # index stable


def test_passage_au_m3_suivant():
    r = lambda v, prev, h=0.25: logic.rebuild_whole(v, prev, h, 3.0, 4)  # noqa: E731
    assert r(123.0040, 123.9980) == 124.004  # l'IA lit encore 0123
    assert r(124.0040, 123.9980) == 124.004  # bonne lecture
    assert r(112.0040, 123.9980) == 112.004  # m³ mal lus en plus : pas corrigé
    assert r(129.0080, 129.9900) == 130.008  # deux chiffres changent
    assert r(799.0030, 799.9950) == 800.003
    for prev in (124.9980, 125.9980, 126.9980):  # vaut pour tous les m³ suivants
        assert r(prev - 0.9940, prev) == round(prev + 0.006, 4)
        assert r(prev - 1, prev) == round(prev, 4)  # index inchangé, m³ mal lus


def test_vraies_baisses_et_hausses_inchangees():
    r = lambda v, prev, h=0.25: logic.rebuild_whole(v, prev, h, 3.0, 4)  # noqa: E731
    # Décimales plus basses sans passage plausible par zéro : vraie baisse, laissée aux contrôles.
    assert r(123.3520, 123.3553) == 123.352
    assert r(122.3520, 123.3553) == 122.352
    # m³ lus trop haut : jamais corrigés (le contrôle de débit décide).
    assert r(124.3520, 123.3500) == 124.352
    # Décimales à peine plus basses (1,1 L) : jamais prises pour un passage au m³ suivant.
    assert r(122.2556, 123.2567, h=3) == 122.2556
    assert r(123.2556, 123.2567, h=3) == 123.2556
    # Passage plausible au m³ suivant, jusqu'à 100 L de hausse.
    assert r(123.0500, 123.9500, h=1) == 124.05
    assert r(123.0600, 123.9500, h=1) == 123.06  # 110 L : laissé aux contrôles
    # Nuit sans lecture validée : index inchangé reconnu.
    assert r(113.3500, 123.3500, h=6) == 123.35
    # Longue coupure : plus d'un m³ a pu passer, la lecture de l'IA est gardée telle quelle.
    assert r(122.3520, 123.3500, h=24) == 122.352
    assert r(125.3520, 123.3500, h=24) == 125.352
    # Pas d'index connu, pas de décimales, lecture vide : rien à recomposer.
    assert logic.rebuild_whole(122.652, None, None, 3.0, 4) == 122.652
    assert logic.rebuild_whole(122.0, 123.0, 0.25, 3.0, 0) == 122.0
    assert logic.rebuild_whole(None, 123.0, 0.25, 3.0, 4) is None
    # Contrôle final : une lecture recomposée passe les contrôles habituels.
    assert logic.check(r(122.3500, 123.3500), 123.35, 0.25, 3.0, 4) is V.STABLE
    assert logic.check(r(123.0040, 123.9980), 123.998, 0.25, 3.0, 4) is V.OK


def test_tolerance_du_dernier_rouleau():
    assert logic.tolerance(3) == 0.003  # 3 L, inchangé
    assert logic.tolerance(4) == 0.001  # 1 L au lieu de 0,3 L
    c = lambda v: logic.check(v, 123.1116, 0.25, 3.0, 4)  # noqa: E731
    assert c(123.1112) is V.STABLE  # dernier rouleau entre deux chiffres
    assert c(123.1100) is V.DECREASE  # 1,6 L plus bas : vraie baisse
    assert logic.rebuild_whole(122.1112, 123.1116, 0.25, 3.0, 4) == 123.1112


def test_consigne_rappelle_les_m3():
    txt = logic.build_instructions(4, 4, "", 123.3553)
    assert "whole cubic metres were 0123" in txt and "never copy" in txt
    assert "3553" not in txt  # les décimales ne sont jamais données
    assert "whole cubic metres were" not in logic.build_instructions(4, 4)
    assert "whole cubic metres were" not in logic.build_instructions(4, 0, "", 123.0)
