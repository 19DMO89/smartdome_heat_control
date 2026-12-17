"""Handverstellung am Ventil vs. Änderung der Raumtemperatur in der Integration."""

from __future__ import annotations

import copy

from conftest import const_module as const
from test_profiles_manual import (  # noqa: F401  (Fixture wird per Name genutzt)
    TRV,
    _ready,
    _schedule,
    _state,
    _target,
    _turn_trv,
    date_clock,
)


def _save(ctrl, **room_changes):
    """Wie Speichern im Panel: neue Config-Objekte an den Controller."""
    cfg = copy.deepcopy(ctrl.config)
    cfg[const.CONF_ROOMS]["wz"].update(room_changes)
    ctrl.update_config(cfg)
    ctrl._evaluate()


def _by_hand_24(date_clock, **kwargs):
    ctrl, hass = _ready(date_clock, **kwargs)
    _turn_trv(ctrl, hass, 24.0)
    ctrl._evaluate()
    assert _target(ctrl) == 24.0
    return ctrl, hass


def _override(ctrl):
    return ctrl.get_panel_room_status()["wz"]["manual_override"]


def test_panel_aendert_gueltige_temperatur_beendet_handverstellung(date_clock):
    ctrl, _ = _by_hand_24(date_clock)
    _save(ctrl, **{const.CONF_ROOM_TARGET_DAY: 22.0})
    assert _override(ctrl) is None
    assert _target(ctrl) == 22.0
    assert ctrl.get_panel_room_status()["wz"]["target"] == 22.0


def test_panel_aendert_anderes_feld_handverstellung_bleibt(date_clock):
    ctrl, _ = _by_hand_24(date_clock)
    _save(ctrl, label="Wohnzimmer neu")
    assert _override(ctrl) is not None
    assert _target(ctrl) == 24.0


def test_nachttemperatur_am_tag_geaendert_handverstellung_bleibt(date_clock):
    ctrl, _ = _by_hand_24(date_clock)
    _save(ctrl, **{const.CONF_ROOM_TARGET_NIGHT: 17.0})
    assert _override(ctrl) is not None
    assert _target(ctrl) == 24.0


def test_wochenplan_temperatur_geaendert_beendet_handverstellung(date_clock):
    plan = _schedule([{"start": "08:00", "temperature": 21.0}])
    ctrl, _ = _by_hand_24(date_clock, room_extra={const.CONF_ROOM_WEEKLY_SCHEDULE: plan})
    _save(ctrl, **{const.CONF_ROOM_WEEKLY_SCHEDULE: _schedule([{"start": "08:00", "temperature": 20.5}])})
    assert _override(ctrl) is None
    assert _target(ctrl) == 20.5


def test_feste_dauer_endet_ebenfalls(date_clock):
    ctrl, _ = _by_hand_24(
        date_clock,
        config_extra={const.CONF_MANUAL_OVERRIDE_MODE: const.MANUAL_OVERRIDE_MODE_DURATION},
    )
    _save(ctrl, **{const.CONF_ROOM_TARGET_DAY: 22.0})
    assert _override(ctrl) is None
    assert _target(ctrl) == 22.0


def test_raum_entitaet_gleicher_wert_beendet_handverstellung(date_clock):
    """Raum-Entität „… – Heizung“ auf den bisherigen Wert gesetzt: Automatik gilt wieder."""
    ctrl, _ = _by_hand_24(date_clock)
    ctrl.clear_manual_override("wz", evaluate=False)  # wie climate.async_set_temperature
    _save(ctrl, **{const.CONF_ROOM_TARGET_DAY: 21.0})
    assert _override(ctrl) is None
    assert _target(ctrl) == 21.0


def test_danach_wieder_von_hand_verstellbar(date_clock):
    ctrl, hass = _by_hand_24(date_clock)
    _save(ctrl, **{const.CONF_ROOM_TARGET_DAY: 22.0})
    # Ventil übernimmt den gesendeten Wert
    _state(hass, TRV, "heat", temperature=ctrl._desired_targets[TRV], min_temp=5, max_temp=30)
    date_clock.advance(600)
    _turn_trv(ctrl, hass, 23.0)
    ctrl._evaluate()
    assert _override(ctrl)["target"] == 23.0
    assert _target(ctrl) == 23.0
