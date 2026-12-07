"""Wärmepumpen-Modus: Heizkurve je nach Raumbedarf verschieben."""

from __future__ import annotations

from conftest import const_module as const
from test_profiles_manual import (  # noqa: F401  (Fixture wird per Name genutzt)
    _controller,
    _state,
    date_clock,
)

OFFSET = "number.wp_heizkurve_niveau"


def _hp_config(**extra):
    return {
        const.CONF_MAIN_CONTROL_TYPE: const.CONTROL_TYPE_HEAT_PUMP,
        const.CONF_HEAT_PUMP_OFFSET_ENTITY: OFFSET,
        **extra,
    }


def _hp(room_temp="19.0", offset_state="0", attrs=None, **config):
    ctrl, hass = _controller(config_extra=_hp_config(**config), room_temp=room_temp)
    _state(hass, OFFSET, offset_state, **(attrs or {"min": -5, "max": 5, "step": 0.5}))
    return ctrl, hass


def _offset_calls(hass):
    return [
        (domain, data["value"])
        for domain, service, data in hass.service_calls
        if service == "set_value" and data.get("entity_id") == OFFSET
    ]


def test_kalter_raum_hebt_heizkurve_an(date_clock):
    ctrl, hass = _hp()
    ctrl._evaluate()
    assert _offset_calls(hass) == [("number", 1.0)]
    status = ctrl.get_heat_pump_status()
    assert status["demand"] is True and status["demand_rooms"] == 1


def test_warmer_raum_stellt_auf_ohne_bedarf(date_clock):
    ctrl, hass = _hp(room_temp="21.5", offset_state="1")
    ctrl._evaluate()
    assert _offset_calls(hass) == [("number", 0.0)]


def test_kein_befehl_wenn_wert_schon_stimmt(date_clock):
    ctrl, hass = _hp(offset_state="1")
    ctrl._evaluate()
    assert _offset_calls(hass) == []


def test_mindestabstand_zwischen_aenderungen(date_clock):
    ctrl, hass = _hp()
    ctrl._evaluate()  # +1
    _state(hass, OFFSET, "1", min=-5, max=5, step=0.5)
    _state(hass, "sensor.wz_temp", "21.5")  # Raum warm → möchte 0
    date_clock.advance(10 * 60)
    ctrl._evaluate()
    assert _offset_calls(hass) == [("number", 1.0)]
    assert ctrl.get_heat_pump_status()["next_change_at"] is not None
    date_clock.advance(21 * 60)
    ctrl._evaluate()
    assert _offset_calls(hass) == [("number", 1.0), ("number", 0.0)]


def test_erst_ab_mindestanzahl_raeume(date_clock):
    ctrl, hass = _hp(offset_state="0", **{const.CONF_HEAT_PUMP_MIN_ROOMS: 2})
    ctrl._evaluate()
    assert _offset_calls(hass) == []
    assert ctrl.get_heat_pump_status()["demand"] is False


def test_eigene_werte_und_grenzen_der_entitaet(date_clock):
    ctrl, hass = _hp(
        attrs={"min": -3, "max": 3, "step": 1},
        **{const.CONF_HEAT_PUMP_OFFSET_DEMAND: 4.4},
    )
    ctrl._evaluate()
    assert _offset_calls(hass) == [("number", 3.0)]


def test_input_number_wird_unterstuetzt(date_clock):
    ctrl, hass = _controller(
        config_extra=_hp_config(**{const.CONF_HEAT_PUMP_OFFSET_ENTITY: "input_number.wp_offset"}),
        room_temp="19.0",
    )
    _state(hass, "input_number.wp_offset", "0", min=-5, max=5, step=0.5)
    ctrl._evaluate()
    calls = [c for c in hass.service_calls if c[1] == "set_value"]
    assert calls == [("input_number", "set_value", {"entity_id": "input_number.wp_offset", "value": 1.0})]


def test_nicht_erreichbar_kein_befehl(date_clock):
    ctrl, hass = _hp(offset_state="unavailable")
    ctrl._evaluate()
    assert _offset_calls(hass) == []
    assert ctrl.get_heat_pump_status()["available"] is False


def test_geaenderte_einstellung_gilt_sofort(date_clock):
    ctrl, hass = _hp()
    ctrl._evaluate()  # +1
    _state(hass, OFFSET, "1", min=-5, max=5, step=0.5)
    date_clock.advance(60)
    ctrl.config[const.CONF_HEAT_PUMP_OFFSET_DEMAND] = 2.0
    ctrl._evaluate()
    assert _offset_calls(hass) == [("number", 1.0), ("number", 2.0)]


def test_steuerung_aus_stellt_ohne_bedarf_ein(date_clock):
    ctrl, hass = _hp()
    ctrl._evaluate()
    ctrl._unsubscribe_all = lambda: None
    ctrl.set_enabled(False)
    assert _offset_calls(hass)[-1] == ("number", 0.0)


def test_waermepumpe_wird_nie_geschaltet(date_clock):
    ctrl, hass = _hp()
    ctrl._evaluate()
    domains = {domain for domain, _, _ in hass.service_calls}
    assert "switch" not in domains
    assert ctrl.get_panel_room_status()["wz"]["state"] == "heating"


def test_andere_steuertypen_haben_keinen_wp_status(date_clock):
    ctrl, _ = _controller(room_temp="19.0")
    ctrl._evaluate()
    assert ctrl.get_heat_pump_status() is None
