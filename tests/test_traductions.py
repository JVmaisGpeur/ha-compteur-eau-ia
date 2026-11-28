"""Traductions : mêmes clés en français et en anglais, toutes les entités, étapes, sections et actions traduites."""

import json
import pathlib
import re

BASE = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "compteur_eau_ia"


def _keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        p = f"{prefix}.{k}" if prefix else k
        out |= _keys(v, p) if isinstance(v, dict) else {p}
    return out


def _load(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def test_memes_cles_fr_en():
    assert _keys(_load("translations/fr.json")) == _keys(_load("translations/en.json")) == _keys(_load("strings.json"))


def test_entites_traduites():
    keys = set()
    for f in ("sensor.py", "number.py", "switch.py", "button.py", "camera.py"):
        src = (BASE / f).read_text(encoding="utf-8")
        keys |= set(re.findall(r'super\(\).__init__\(manager, "(\w+)"\)', src))
        keys |= set(re.findall(r'WaterMeterEntity.__init__\(self, manager, "(\w+)"\)', src))
        keys |= set(re.findall(r'ImageMeasure\(m, "(\w+)"', src))
    keys |= set(re.findall(r"Setting\((SET_\w+)", (BASE / "number.py").read_text(encoding="utf-8")))
    const = (BASE / "const.py").read_text(encoding="utf-8")
    keys = {dict(re.findall(r'^(SET_\w+) = "(\w+)"', const, re.M)).get(k, k) for k in keys}
    fr = _load("translations/fr.json")["entity"]
    known = {k for plat in fr.values() for k in plat}
    assert len(keys) >= 15 and keys <= known, keys - known


def test_etapes_traduites():
    # « source_{camera,url} » est construit dynamiquement dans config_flow.py.
    steps = {"user", "source_camera", "source_url", "reading"}
    fr = _load("translations/fr.json")
    assert steps <= set(fr["config"]["step"]), steps - set(fr["config"]["step"])
    assert "init" in fr["options"]["step"]


def test_reglages_avances_replies():
    """Charte : les champs non indispensables sont dans « Réglages avancés », traduits."""
    fr = _load("translations/fr.json")
    for step in (fr["config"]["step"]["reading"], fr["config"]["step"]["source_camera"],
                 fr["config"]["step"]["source_url"], fr["options"]["step"]["init"]):
        assert step["sections"]["advanced"]["name"] == "Réglages avancés"
        assert step["sections"]["advanced"]["data"]
    assert "interval_minutes" not in fr["config"]["step"]["reading"]["data"]


def test_actions_traduites():
    svc = (BASE / "services.yaml").read_text(encoding="utf-8")
    names = set(re.findall(r"^(\w+):", svc, re.M))
    for lang in ("fr", "en"):
        assert names and names <= set(_load(f"translations/{lang}.json")["services"])


def test_etats_traduits_et_dans_la_carte():
    const = (BASE / "const.py").read_text(encoding="utf-8")
    names = dict(re.findall(r'^(STATUS_\w+) = "(\w+)"', const, re.M))
    options = re.search(r"STATUS_OPTIONS = \[(.*?)\]", const, re.S).group(1)
    states = {names[n] for n in re.findall(r"STATUS_\w+", options)}
    assert "dark" in states
    card = (BASE / "frontend" / "compteur-eau-ia-card.js").read_text(encoding="utf-8")
    for lang in ("fr", "en"):
        tr = _load(f"translations/{lang}.json")["entity"]["sensor"]["status"]["state"]
        assert states == set(tr), states ^ set(tr)
    for s in states:
        assert card.count(f" {s}: ") >= 4, s  # libellé et raison, en français et en anglais
