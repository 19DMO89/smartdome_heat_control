"""Offset pro Heizkörperventil: ein Ventil im Raum heizt weniger als das andere."""

from __future__ import annotations

from conftest import const_module as const
from test_profiles_manual import (  # noqa: F401  (Fixture wird per Name genutzt)
    TRV,
    _controller,
    _ready,
    _state,
    _target,
    _turn_trv,
    date_clock,
)

EXTRA = "climate.wz_trv_fenster"


def _two_valves(room_temp="21.5", offsets=None, **room):
    ctrl, hass = _controller(
        room_extra={
            const.CONF_ROOM_EXTRA_THERMOSTATS: [EXTRA],
            const.CONF_ROOM_VALVE_OFFSETS: offsets or {},
            **room,
        },
        room_temp=room_temp,
    )
    _state(hass, EXTRA, "heat", temperature=20.0, min_temp=5, max_temp=30)
    ctrl._evaluate()
    return ctrl, hass


def test_ohne_offset_gleicher_sollwert(date_clock):
    ctrl, _ = _two_valves()
    assert ctrl._desired_targets[TRV] == ctrl._desired_targets[EXTRA] == 20.0


def test_zweites_ventil_heizt_weniger(date_clock):
    ctrl, _ = _two_valves(offsets={EXTRA: -1.5})
    assert ctrl._desired_targets[TRV] == 20.0
    assert ctrl._desired_targets[EXTRA] == 18.5


def test_offset_auch_beim_heizen(date_clock):
    ctrl, _ = _two_valves(room_temp="19.0", offsets={EXTRA: -1.0})
    assert ctrl._desired_targets[TRV] == 21.0  # selbst regelnd: Sollwert direkt
    assert ctrl._desired_targets[EXTRA] == 20.0


def test_raumoffset_und_ventiloffset_addieren_sich(date_clock):
    ctrl, _ = _two_valves(offsets={EXTRA: -1.0}, **{const.CONF_ROOM_THERMOSTAT_OFFSET: 0.5})
    assert ctrl._desired_targets[TRV] == 20.5
    assert ctrl._desired_targets[EXTRA] == 19.5


def test_nie_unter_mindesttemperatur(date_clock):
    ctrl, _ = _two_valves(offsets={EXTRA: -5.0}, **{const.CONF_ROOM_HEATING_MODE: "energy"})
    assert ctrl._desired_targets[EXTRA] == 5.0


def test_fenster_offen_alle_ventile_zu(date_clock):
    ctrl, hass = _two_valves(
        offsets={EXTRA: 2.0},
        **{const.CONF_ROOM_WINDOW_SENSORS: ["binary_sensor.wz_fenster"]},
    )
    _state(hass, "binary_sensor.wz_fenster", "on")
    ctrl.config[const.CONF_WINDOW_OPEN_DELAY] = 0
    ctrl._evaluate()
    assert ctrl._desired_targets[EXTRA] == 5.0


def test_handverstellung_rechnet_ventiloffset_heraus(date_clock):
    ctrl, hass = _ready(date_clock, room_extra={const.CONF_ROOM_VALVE_OFFSETS: {TRV: -1.0}})
    _turn_trv(ctrl, hass, 23.0)
    assert _target(ctrl) == 24.0
