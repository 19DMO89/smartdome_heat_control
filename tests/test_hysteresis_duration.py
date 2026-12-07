"""Schaltpunkte pro Heizmodus, feste Dauer der Handverstellung, Fensterzeit."""

from __future__ import annotations

import types

import pytest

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


def _room_state(ctrl, hass, temp):
    _state(hass, "sensor.wz_temp", str(temp))
    ctrl._evaluate()
    return ctrl._room_state.get("wz", "idle")


def _hyst(**modes):
    return {const.CONF_MODE_HYSTERESIS: {mode: values for mode, values in modes.items()}}


# --- Schaltpunkte pro Heizmodus --------------------------------------------


def test_ohne_einstellung_bleibt_es_bei_toleranz_und_sollwert(date_clock):
    ctrl, hass = _controller(room_temp="20.6")
    assert _room_state(ctrl, hass, 20.6) == "idle"
    assert _room_state(ctrl, hass, 20.4) == "heating"
    assert _room_state(ctrl, hass, 20.9) == "heating"
    assert _room_state(ctrl, hass, 21.0) == "idle"


def test_aus_bei_ueber_soll(date_clock):
    ctrl, hass = _controller(config_extra=_hyst(balanced={"start": None, "stop": 0.3}))
    assert _room_state(ctrl, hass, 20.4) == "heating"
    assert _room_state(ctrl, hass, 21.2) == "heating"
    assert _room_state(ctrl, hass, 21.3) == "idle"


def test_heizen_ab_unter_soll(date_clock):
    ctrl, hass = _controller(config_extra=_hyst(balanced={"start": 1.0, "stop": None}))
    assert _room_state(ctrl, hass, 20.4) == "idle"
    assert _room_state(ctrl, hass, 19.9) == "heating"


def test_einstellung_gilt_nur_fuer_ihren_modus(date_clock):
    ctrl, hass = _controller(config_extra=_hyst(energy={"start": 2.0, "stop": 1.0}))
    assert _room_state(ctrl, hass, 20.4) == "heating"
    assert _room_state(ctrl, hass, 21.0) == "idle"


def test_raummodus_nutzt_seine_schaltpunkte(date_clock):
    ctrl, hass = _controller(
        room_extra={const.CONF_ROOM_HEATING_MODE: "comfort"},
        config_extra=_hyst(comfort={"start": 0.2, "stop": 0.5}),
    )
    assert _room_state(ctrl, hass, 20.7) == "heating"
    assert _room_state(ctrl, hass, 21.4) == "heating"
    assert _room_state(ctrl, hass, 21.5) == "idle"


def test_raum_hysterese_ersetzt_heizen_ab(date_clock):
    ctrl, hass = _controller(
        room_extra={const.CONF_ROOM_HYSTERESIS: 0.2},
        config_extra=_hyst(balanced={"start": 1.0, "stop": None}),
    )
    assert _room_state(ctrl, hass, 20.7) == "heating"


def test_negatives_aus_bleibt_ueber_der_startschwelle(date_clock):
    # Start 0,5 unter Soll, Aus −1,0 → wird auf −0,4 begrenzt (Ende bei 20,6)
    ctrl, hass = _controller(config_extra=_hyst(balanced={"start": 0.5, "stop": -1.0}))
    assert _room_state(ctrl, hass, 20.4) == "heating"
    assert _room_state(ctrl, hass, 20.5) == "heating"
    assert _room_state(ctrl, hass, 20.6) == "idle"


def test_adaptiv_zieht_gelernten_ueberschwinger_vom_aus_punkt_ab(date_clock):
    ctrl, hass = _controller(
        room_extra={
            const.CONF_ROOM_HEATING_MODE: "adaptive",
            const.CONF_ROOM_LEARNED_OVERSHOOT_SHORT: 0.3,
            const.CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM: 0.3,
            const.CONF_ROOM_LEARNED_OVERSHOOT_LONG: 0.3,
        },
        config_extra=_hyst(adaptive={"start": 0.5, "stop": 0.5}),
    )
    assert _room_state(ctrl, hass, 20.4) == "heating"
    # Aus-Punkt 21,5 − gelernte 0,3 = 21,2
    assert _room_state(ctrl, hass, 21.1) == "heating"
    assert _room_state(ctrl, hass, 21.2) == "idle"


# --- Handverstellung für eine feste Zeit -------------------------------------

DURATION_60 = {
    const.CONF_MANUAL_OVERRIDE_MODE: const.MANUAL_OVERRIDE_MODE_DURATION,
    const.CONF_MANUAL_OVERRIDE_DURATION: 60,
}


def test_feste_dauer_endet_nach_ablauf(date_clock):
    ctrl, hass = _ready(date_clock, config_extra=DURATION_60)
    _turn_trv(ctrl, hass, 24.0)
    status = ctrl.get_panel_room_status()["wz"]["manual_override"]
    assert status["until"] == pytest.approx(status["since"] + 3600)
    date_clock.advance(59 * 60)
    ctrl._evaluate()
    assert _target(ctrl) == 24.0
    date_clock.advance(2 * 60)
    ctrl._evaluate()
    assert _target(ctrl) == 21.0
    assert ctrl.get_panel_room_status()["wz"]["manual_override"] is None


def test_feste_dauer_ueberdauert_den_wechsel(date_clock):
    schedule = {
        day: ([{"start": "08:00", "temperature": 21.0}, {"start": "10:30", "temperature": 21.0}]
              if day == "thursday" else [])
        for day in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    }
    ctrl, hass = _ready(
        date_clock,
        config_extra=DURATION_60,
        room_extra={const.CONF_ROOM_WEEKLY_SCHEDULE: schedule},
    )
    _turn_trv(ctrl, hass, 24.0)  # 10:10
    date_clock.advance(30 * 60)  # 10:40, neuer Block
    ctrl._evaluate()
    assert _target(ctrl) == 24.0


def test_bis_zum_wechsel_hat_kein_ende(date_clock):
    ctrl, hass = _ready(date_clock)
    _turn_trv(ctrl, hass, 24.0)
    assert ctrl.get_panel_room_status()["wz"]["manual_override"]["until"] is None


# --- Fensterzeit ---------------------------------------------------------------


def _window_room(config_extra):
    ctrl, hass = _controller(
        room_extra={const.CONF_ROOM_WINDOW_SENSORS: ["binary_sensor.wz_fenster"]},
        config_extra=config_extra,
        room_temp="19.0",
    )
    _state(hass, "binary_sensor.wz_fenster", "on")
    return ctrl, hass


def test_fensterzeit_ist_einstellbar(date_clock):
    ctrl, hass = _window_room({const.CONF_WINDOW_OPEN_DELAY: 300})
    ctrl._evaluate()
    date_clock.advance(240)
    ctrl._evaluate()
    assert ctrl._last_room_states["wz"]["pause_active"] is False
    date_clock.advance(61)
    ctrl._evaluate()
    assert ctrl._last_room_states["wz"]["pause_active"] is True


def test_fensterzeit_null_schaltet_sofort_ab(date_clock):
    ctrl, hass = _window_room({const.CONF_WINDOW_OPEN_DELAY: 0})
    ctrl._evaluate()
    assert ctrl._last_room_states["wz"]["pause_active"] is True


# --- Ventil ohne Heizbedarf (Comfort / Balanced) ------------------------------


def _idle_valve(room_extra=None, config_extra=None):
    ctrl, hass = _controller(room_extra=room_extra, config_extra=config_extra, room_temp="21.5")
    ctrl._evaluate()
    return ctrl._desired_targets[TRV]


def test_standardwerte_comfort_auf_soll_balanced_eins_darunter(date_clock):
    assert _idle_valve() == 20.0
    assert _idle_valve(room_extra={const.CONF_ROOM_HEATING_MODE: "comfort"}) == 21.0


def test_ventilwert_balanced_einstellbar(date_clock):
    assert _idle_valve(config_extra=_hyst(balanced={"idle_below": 2.5})) == 18.5


def test_ventilwert_comfort_einstellbar(date_clock):
    config = _hyst(comfort={"idle_below": 0.5})
    assert _idle_valve(room_extra={const.CONF_ROOM_HEATING_MODE: "comfort"}, config_extra=config) == 20.5


def test_ventilwert_gilt_nicht_fuer_energy(date_clock):
    config = _hyst(energy={"idle_below": 0.5})
    assert _idle_valve(room_extra={const.CONF_ROOM_HEATING_MODE: "energy"}, config_extra=config) == 5.0


def test_feste_dauer_endet_bei_urlaub(date_clock):
    ctrl, hass = _ready(date_clock, config_extra=DURATION_60)
    _turn_trv(ctrl, hass, 24.0)
    ctrl.config[const.CONF_VACATION_ENABLED] = True
    ctrl._evaluate()
    assert ctrl.get_panel_room_status()["wz"]["manual_override"] is None


# --- Kühlziel Tag / Nacht -------------------------------------------------------

AC = "climate.wz_ac"


def _cooling_room(date_clock):
    ctrl, hass = _controller(
        room_extra={
            const.CONF_ROOM_CLIMATE_ENTITY: AC,
            const.CONF_ROOM_COOL_TARGET_DAY: 23.0,
            const.CONF_ROOM_COOL_TARGET_NIGHT: 25.0,
        },
        config_extra={const.CONF_COOLING_ENABLED: True},
        room_temp="26.0",
    )
    _state(hass, AC, "cool", temperature=20, min_temp=16, max_temp=30)
    return ctrl, hass


def test_tagsueber_gilt_kuehlziel_tag(date_clock):
    ctrl, _ = _cooling_room(date_clock)  # 10:00
    ctrl._evaluate()
    assert ctrl._desired_targets[AC] == 23.0
    assert ctrl.get_panel_room_status()["wz"]["target"] == 23.0


def test_nachts_gilt_kuehlziel_nacht(date_clock):
    ctrl, _ = _cooling_room(date_clock)
    date_clock.advance(13 * 3600)  # 23:00
    ctrl._evaluate()
    assert ctrl._desired_targets[AC] == 25.0
    assert ctrl.get_panel_room_status()["wz"]["target"] == 25.0
