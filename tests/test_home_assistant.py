"""Chargement réel dans Home Assistant : assistant (formulaires sérialisés comme l'interface), entités,
actions, carte servie, options. Échoue sur toute erreur journalisée par l'intégration.

Ignoré si pytest-homeassistant-custom-component n'est pas installé (lancé par le CI, job home-assistant).
"""

from __future__ import annotations

import logging
import pathlib

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

import voluptuous_serialize  # noqa: E402
from homeassistant import config_entries  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers import config_validation as cv  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402

DOMAIN = "compteur_eau_ia"
REPO_COMPONENTS = str(pathlib.Path(__file__).resolve().parent.parent / "custom_components")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations, hass):
    """L'outil de test charge son propre paquet custom_components : on y ajoute le nôtre."""
    import custom_components
    from homeassistant import loader

    if REPO_COMPONENTS not in list(custom_components.__path__):
        custom_components.__path__.append(REPO_COMPONENTS)
    hass.data.pop(loader.DATA_CUSTOM_COMPONENTS, None)
    yield


def _ui(r):
    """Le formulaire doit pouvoir être envoyé à l'interface, comme dans Home Assistant."""
    if r["type"] is FlowResultType.FORM:
        voluptuous_serialize.convert(r["data_schema"], custom_serializer=cv.custom_serializer)
    return r


def _no_error(caplog):
    errors = [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
    assert not errors, errors


async def _setup_core(hass: HomeAssistant) -> None:
    """Comme au démarrage de Home Assistant : le cœur (entités exposées, utile à la tâche IA) puis le serveur web."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "http", {})


ADV_READING = {"interval_minutes": 20, "max_flow": 3, "confirm_delay": 120, "keep_images": 0}


async def _run_wizard(hass: HomeAssistant):
    r = _ui(await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER}))
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "user"
    r = _ui(await hass.config_entries.flow.async_configure(r["flow_id"], {"name": "Compteur d'eau", "source_type": "camera"}))
    assert r["step_id"] == "source_camera"
    r = _ui(await hass.config_entries.flow.async_configure(r["flow_id"], {
        "camera_entity": "camera.exemple", "advanced": {"flash_brightness": 30, "flash_delay": 1.5}}))
    assert r["step_id"] == "reading", r.get("errors")
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "int_digits": 5, "dec_digits": 3, "initial_index": 123.456, "advanced": ADV_READING})
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    return r["result"]


async def test_assistant_et_chargement(hass: HomeAssistant, hass_client, caplog) -> None:
    await _setup_core(hass)
    entry = await _run_wizard(hass)
    await hass.async_block_till_done()
    assert "advanced" not in entry.data
    assert entry.data["interval_minutes"] == 20 and entry.data["flash_brightness"] == 30
    assert entry.data["extra_instructions"] == ""
    ids = {s.entity_id for s in hass.states.async_all()}
    assert any(i.startswith("sensor.") and i.endswith("_index") for i in ids), ids
    assert any(i.startswith("switch.") for i in ids) and any(i.startswith("number.") for i in ids)
    for svc in ("set_index", "read", "measure_start", "measure_stop"):
        assert hass.services.has_service(DOMAIN, svc), svc
    client = await hass_client()
    resp = await client.get(f"/{DOMAIN}/compteur-eau-ia-card.js")
    assert resp.status == 200 and "compteur-eau-ia-card" in await resp.text()
    _no_error(caplog)


async def test_options(hass: HomeAssistant, caplog) -> None:
    await _setup_core(hass)
    entry = await _run_wizard(hass)
    await hass.async_block_till_done()
    r = _ui(await hass.config_entries.options.async_init(entry.entry_id))
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "init"
    r = await hass.config_entries.options.async_configure(r["flow_id"], {
        "camera_entity": "camera.exemple", "int_digits": 5, "dec_digits": 2,
        "advanced": {**ADV_READING, "interval_minutes": 30}})
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    opts = hass.config_entries.async_get_entry(entry.entry_id).options
    assert opts["dec_digits"] == 2 and opts["interval_minutes"] == 30 and "advanced" not in opts
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    _no_error(caplog)


async def test_suppression_sans_reste(hass: HomeAssistant, hass_storage, tmp_path, caplog) -> None:
    """v1.2.0 : données, photos rejetées et notification partent avec le compteur, rien d'autre."""
    from datetime import datetime, timezone
    from pathlib import Path

    from homeassistant.components import persistent_notification

    from custom_components.compteur_eau_ia.logic import Verdict
    from custom_components.compteur_eau_ia.manager import Reading

    hass.config.media_dirs = {"local": str(tmp_path)}
    await _setup_core(hass)
    entry = await _run_wizard(hass)
    await hass.async_block_till_done()
    hass.config_entries.async_update_entry(entry, options={**entry.options, "keep_images": 5})
    await hass.async_block_till_done()
    manager = entry.runtime_data
    cle = f"{DOMAIN}.{entry.entry_id}"
    lecture = Reading(b"photo", "00122,000", True, 122.0, datetime(2026, 1, 2, tzinfo=timezone.utc))
    await manager._save_rejected([lecture], Verdict.DECREASE)
    dossier = Path(manager._rejected_dir())
    assert len(list(dossier.iterdir())) == 2  # photo et réponse de l'IA

    # Rechargement (et donc mise à jour) : tout est gardé
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(list(dossier.iterdir())) == 2 and hass_storage[cle]["data"]["index"] == 123.456
    manager = entry.runtime_data

    (dossier / "ma-photo.jpg").write_bytes(b"perso")
    persistent_notification.async_create(hass, "Essai", notification_id=manager._decrease_notification)
    persistent_notification.async_create(hass, "Autre", notification_id="autre")
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    # Une lecture commencée avant la suppression se termine après : elle n'écrit rien
    await manager._save()
    await manager._save_rejected([lecture], Verdict.DECREASE)
    assert cle not in hass_storage
    assert [f.name for f in dossier.iterdir()] == ["ma-photo.jpg"]  # fichier de l'utilisateur, gardé
    assert set(persistent_notification._async_get_or_create_notifications(hass)) == {"autre"}

    # Sans fichier de l'utilisateur, les dossiers vides partent aussi
    from custom_components.compteur_eau_ia.manager import _remove_rejected

    (dossier / "ma-photo.jpg").unlink()
    _remove_rejected(str(dossier))
    assert not dossier.exists() and not dossier.parent.exists() and tmp_path.exists()
    _no_error(caplog)
