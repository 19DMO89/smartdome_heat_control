"""Smartdome Heat Control – Integration Entry Point."""
from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any

import voluptuous as vol
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_AWAY_ENABLED,
    CONF_CIRCUIT_CONTROL_TYPE,
    CONF_CIRCUIT_ENABLED,
    CONF_CIRCUIT_IDLE_TEMPERATURE,
    CONF_CIRCUIT_LABEL,
    CONF_CIRCUIT_MAIN_SENSOR,
    CONF_CIRCUIT_MAIN_SWITCH,
    CONF_CIRCUIT_MAIN_THERMOSTAT,
    CONF_CIRCUITS,
    CONF_MAIN_CONTROL_TYPE,
    CONF_MAIN_IDLE_TEMPERATURE,
    CONF_MAIN_SWITCH,
    CONTROL_TYPE_THERMOSTAT,
    DEFAULT_MAIN_CONTROL_TYPE,
    CONF_HEATING_MODE,
    CONF_ROOMS,
    CONF_ROOM_CIRCUIT_ID,
    CONF_ROOM_CONTROL_PROFILE,
    CONF_ROOM_HEATING_MODE,
    CONF_ROOM_ORDER,
    CONF_ROOM_THERMOSTAT_OFFSET,
    CONF_ROOM_WINDOW_SENSORS,
    CONF_ROOM_AWAY_ENABLED,
    CONF_ROOM_TARGET_RECONCILE_ENABLED,
    CONF_ROOM_EXTRA_THERMOSTATS,
    DEFAULT_ROOM_AWAY_ENABLED,
    DEFAULT_ROOM_TARGET_RECONCILE_ENABLED,
    DEFAULT_ROOM_EXTRA_THERMOSTATS,
    CONF_ROOM_HYSTERESIS,
    CONF_ROOM_SWITCH_ACTUATORS,
    CONF_ROOM_SWITCH_MIN_OFF,
    CONF_ROOM_SWITCH_MIN_ON,
    DEFAULT_ROOM_SWITCH_MIN_OFF,
    DEFAULT_ROOM_SWITCH_MIN_ON,
    SWITCH_ACTUATOR_DOMAINS,
    DEFAULT_ROOM_CONTROL_PROFILE,
    DEFAULT_ROOM_THERMOSTAT_OFFSET,
    CONF_ROOM_AWAY_TEMPERATURE,
    CONF_ROOM_CALLING_FOR_HEAT,
    CONF_ROOM_CYCLE_PEAKED,
    CONF_ROOM_NIGHT_SETBACK_ENABLED,
    CONF_ROOM_CYCLE_PEAK_TEMP,
    CONF_ROOM_CYCLE_START_TS,
    CONF_ROOM_CYCLE_TARGET_TEMP,
    CONF_ROOM_HEATING_CYCLE_ACTIVE,
    CONF_ROOM_LEARNED_OVERSHOOT,
    CONF_ROOM_LEARNED_OVERSHOOT_LONG,
    CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM,
    CONF_ROOM_LEARNED_OVERSHOOT_SHORT,
    CONF_VACATION_ENABLED,
    CONF_VACATION_TEMPERATURE,
    CONF_ENERGY_RESIDUAL_HEAT_HOLD,
    CONF_GLOBAL_TARGET_DAY,
    CONF_GLOBAL_TARGET_NIGHT,
    CONF_GLOBAL_AWAY_TEMPERATURE,
    DEFAULT_ENERGY_RESIDUAL_HEAT_HOLD,
    DEFAULT_GLOBAL_TARGET_DAY,
    DEFAULT_GLOBAL_TARGET_NIGHT,
    DEFAULT_GLOBAL_AWAY_TEMPERATURE,
    DATA_CONTROLLER,
    DATA_ENABLED,
    DEFAULT_ADAPTIVE_OVERSHOOT,
    DEFAULT_ADAPTIVE_OVERSHOOT_LONG,
    DEFAULT_ADAPTIVE_OVERSHOOT_MEDIUM,
    DEFAULT_ADAPTIVE_OVERSHOOT_SHORT,
    DEFAULT_AWAY_ENABLED,
    DEFAULT_ENABLED,
    DEFAULT_HEATING_MODE,
    DEFAULT_ROOM_AWAY_TEMPERATURE,
    DEFAULT_VACATION_ENABLED,
    DEFAULT_VACATION_TEMPERATURE,
    CONF_ROOM_WEEKLY_SCHEDULE,
    CONF_ROOM_WEEKLY_SCHEDULES,
    DEFAULT_ROOM_WEEKLY_SCHEDULE,
    CONF_ACTIVE_SCHEDULE_PROFILE,
    CONF_MANUAL_OVERRIDE_ENABLED,
    CONF_SCHEDULE_PROFILES,
    DEFAULT_MANUAL_OVERRIDE_ENABLED,
    DEFAULT_SCHEDULE_PROFILE_ID,
    DEFAULT_SCHEDULE_PROFILE_LABEL,
    SERVICE_CLEAR_MANUAL_OVERRIDE,
    CONF_MANUAL_OVERRIDE_MODE,
    CONF_MANUAL_OVERRIDE_DURATION,
    MANUAL_OVERRIDE_MODE_NEXT_CHANGE,
    MANUAL_OVERRIDE_MODE_DURATION,
    DEFAULT_MANUAL_OVERRIDE_DURATION,
    CONF_MODE_HYSTERESIS,
    HEATING_MODES,
    CONF_HEAT_PUMP_OFFSET_ENTITY,
    CONF_HEAT_PUMP_OFFSET_IDLE,
    CONF_HEAT_PUMP_OFFSET_DEMAND,
    CONF_HEAT_PUMP_MIN_ROOMS,
    CONF_HEAT_PUMP_INTERVAL,
    DEFAULT_HEAT_PUMP_OFFSET_IDLE,
    DEFAULT_HEAT_PUMP_OFFSET_DEMAND,
    DEFAULT_HEAT_PUMP_MIN_ROOMS,
    DEFAULT_HEAT_PUMP_INTERVAL,
    CONF_ROOM_HUMIDITY_SENSOR,
    CONF_ROOM_VALVE_OFFSETS,
    CONF_WINDOW_OPEN_DELAY,
    CONF_WINDOW_CLOSE_DELAY,
    DEFAULT_WINDOW_OPEN_DELAY,
    DEFAULT_WINDOW_CLOSE_DELAY,
    CONF_ROOM_CLIMATE_ENTITY,
    CONF_ROOM_USE_CLIMATE,
    CONF_COOLING_ENABLED,
    CONF_COOLING_AUTO,
    CONF_COOLING_THRESHOLD,
    DEFAULT_COOLING_ENABLED,
    DEFAULT_COOLING_AUTO,
    DEFAULT_COOLING_THRESHOLD,
    CONF_ROOM_COOL_TARGET_DAY,
    CONF_ROOM_COOL_TARGET_NIGHT,
    CONF_ROOM_CLIMATE_FAN_MODE,
    CONF_ROOM_CLIMATE_PRESET,
    CONF_ROOM_CLIMATE_HVAC_MODE,
    CONF_ROOM_CLIMATE_HEAT_BOOST,
    DEFAULT_ROOM_COOL_TARGET_DAY,
    DEFAULT_ROOM_COOL_TARGET_NIGHT,
    DEFAULT_ROOM_CLIMATE_FAN_MODE,
    DEFAULT_ROOM_CLIMATE_PRESET,
    DEFAULT_ROOM_CLIMATE_HVAC_MODE,
    DEFAULT_ROOM_CLIMATE_HEAT_BOOST,
    DOMAIN,
    PLATFORMS,
    SERVICE_ADD_ROOM,
    SERVICE_RELOAD,
    SERVICE_REMOVE_ROOM,
    SERVICE_UPDATE_CONFIG,
)
from .helpers import async_discover_rooms, deep_merge, normalize_window_sensors

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

async def _get_integration_version(hass: HomeAssistant) -> str:
    """Version aus manifest.json lesen (async-safe)."""
    manifest_path = os.path.join(os.path.dirname(__file__), "manifest.json")

    def _read_manifest() -> str:
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest = json.load(f)
            return str(manifest.get("version", "dev"))
        except Exception:
            _LOGGER.exception("Version aus manifest.json konnte nicht gelesen werden")
            return "dev"

    return await hass.async_add_executor_job(_read_manifest)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """YAML-Setup wird nicht verwendet."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Setup der Integration über Config Entry."""
    from .controller import SmartHeatingController

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN]["_version"] = await _get_integration_version(hass)

    cfg = _normalize_config(dict(entry.data))

    controller = SmartHeatingController(hass, dict(cfg))
    controller._enabled = bool(cfg.get(DATA_ENABLED, DEFAULT_ENABLED))

    domain_data: dict[str, Any] = {
        DATA_CONTROLLER: controller,
        "config": cfg,
        "entry": entry,
    }
    hass.data[DOMAIN][entry.entry_id] = domain_data

    # Nur diese Felder pro Raum werden durch den Lernprozess aktualisiert.
    # Alle anderen Felder (Nutzer-Config) werden NICHT angefasst.
    _LEARNED_ROOM_KEYS = (
        CONF_ROOM_LEARNED_OVERSHOOT,
        CONF_ROOM_LEARNED_OVERSHOOT_SHORT,
        CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM,
        CONF_ROOM_LEARNED_OVERSHOOT_LONG,
        CONF_ROOM_HEATING_CYCLE_ACTIVE,
        CONF_ROOM_CYCLE_TARGET_TEMP,
        CONF_ROOM_CYCLE_PEAK_TEMP,
        CONF_ROOM_CYCLE_START_TS,
        CONF_ROOM_CYCLE_PEAKED,
        CONF_ROOM_CALLING_FOR_HEAT,
    )

    async def _persist_learned(learned: dict[str, Any]) -> None:
        # Aktuellen Stand aus domain_data holen (nicht den übergebenen Snapshot verwenden).
        # Das verhindert die Race-Condition, bei der ein veralteter Snapshot die
        # kurz zuvor gespeicherte Nutzer-Config überschreibt.
        current = dict(domain_data["config"])
        current_rooms = current.get(CONF_ROOMS, {})
        learned_rooms = learned.get(CONF_ROOMS, {})

        changed = False
        for room_id, learned_room in learned_rooms.items():
            if room_id not in current_rooms:
                continue
            for key in _LEARNED_ROOM_KEYS:
                new_val = learned_room.get(key)
                if current_rooms[room_id].get(key) != new_val:
                    current_rooms[room_id][key] = new_val
                    changed = True

        if not changed:
            _LOGGER.debug("[Smartdome Diagnose] PERSIST_LEARNED: Keine Änderungen, Skip.")
            return

        _LOGGER.warning(
            "[Smartdome Diagnose] PERSIST_LEARNED: Merge lernbarer Werte in Config Entry. "
            "Geänderte Räume: %s",
            [rid for rid in learned_rooms if rid in current_rooms],
        )
        hass.config_entries.async_update_entry(entry, data=current)
        domain_data["config"] = current

    controller.set_persist_callback(_persist_learned)

    def _on_room_states_updated(room_states: dict[str, str]) -> None:
        _push_state(
            hass,
            domain_data["config"],
            room_states=room_states,
            room_status=controller.get_panel_room_status(),
            heat_pump_status=controller.get_heat_pump_status(),
        )

    controller.set_state_callback(_on_room_states_updated)

    await _async_register_frontend(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_register_ws_save_config(hass)
    _async_register_services(hass)
    _push_state(hass, cfg)

    if hass.is_running:
        await controller.async_start()
    else:
        start_listener = None

        @callback
        def _start_when_ready(event) -> None:
            nonlocal start_listener
            start_listener = None
            hass.async_create_task(controller.async_start())

        start_listener = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED,
            _start_when_ready,
        )

        def _cleanup_start_listener() -> None:
            nonlocal start_listener
            if start_listener is not None:
                start_listener()
                start_listener = None

        entry.async_on_unload(_cleanup_start_listener)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Integration entladen."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    data = hass.data.get(DOMAIN, {}).pop(entry.entry_id, {})
    controller = data.get(DATA_CONTROLLER)
    if controller is not None:
        await controller.async_stop()

    remaining_entries = [
        key for key in hass.data.get(DOMAIN, {}) if not key.startswith("_")
    ]

    if not remaining_entries:
        try:
            hass.states.async_remove(f"{DOMAIN}.config")
        except Exception:
            _LOGGER.debug("State %s.config konnte nicht entfernt werden", DOMAIN)

    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Integration neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Statisches Frontend und Sidebar-Panel registrieren."""
    frontend_path = os.path.join(os.path.dirname(__file__), "www")
    version = hass.data.get(DOMAIN, {}).get("_version", "dev")

    if hass.data[DOMAIN].get("_frontend_registered"):
        return

    if os.path.exists(frontend_path):
        await hass.http.async_register_static_paths(
            [StaticPathConfig("/smartdome_ui", frontend_path, False)]
        )
    else:
        _LOGGER.error("Frontend-Ordner 'www' nicht gefunden in %s", frontend_path)
        return

    frontend.async_register_built_in_panel(
        hass,
        component_name="iframe",
        sidebar_title="Smartdome Heat",
        sidebar_icon="mdi:radiator",
        frontend_url_path="smartdome_control",
        config={"url": f"/smartdome_ui/index.html?v={version}"},
        require_admin=False,
    )

    hass.data[DOMAIN]["_frontend_registered"] = True


def _merge_discovered_room(
    existing: dict[str, Any], discovered: dict[str, Any]
) -> dict[str, Any]:
    """Erkannten Raum in einen bestehenden übernehmen, ohne etwas zu überschreiben."""
    merged = dict(existing)
    for key, value in discovered.items():
        merged.setdefault(key, value)
    merged.setdefault("away_temperature", DEFAULT_ROOM_AWAY_TEMPERATURE)
    if CONF_ROOM_WINDOW_SENSORS not in merged or merged.get("window_sensor"):
        merged[CONF_ROOM_WINDOW_SENSORS] = normalize_window_sensors(merged)
        merged["window_sensor"] = ""
    return merged


def _normalize_extra_thermostats(room: dict[str, Any]) -> list[str]:
    """Zusätzliche Heizkörperventile normalisieren."""
    thermostats = room.get(CONF_ROOM_EXTRA_THERMOSTATS)
    if isinstance(thermostats, list):
        return [t for t in thermostats if isinstance(t, str) and t]
    return list(DEFAULT_ROOM_EXTRA_THERMOSTATS)


def _normalize_valve_offsets(room: dict[str, Any]) -> dict[str, float]:
    """Offsets pro Ventil (−5…+5 °C); nur für Ventile, die im Raum eingetragen sind."""
    source = room.get(CONF_ROOM_VALVE_OFFSETS)
    if not isinstance(source, dict):
        return {}
    valves = {room.get("thermostat") or ""} | set(_normalize_extra_thermostats(room))
    result: dict[str, float] = {}
    for entity_id, value in source.items():
        if entity_id not in valves or not entity_id:
            continue
        try:
            offset = float(value)
        except (TypeError, ValueError):
            continue
        offset = min(5.0, max(-5.0, offset))
        if offset != 0.0:
            result[entity_id] = offset
    return result


def _normalize_switch_actuators(room: dict[str, Any]) -> list[str]:
    """Schalter-Aktoren normalisieren (nur switch.* / input_boolean.*)."""
    actuators = room.get(CONF_ROOM_SWITCH_ACTUATORS)
    if not isinstance(actuators, list):
        return []
    return [
        a for a in actuators
        if isinstance(a, str) and a.split(".", 1)[0] in SWITCH_ACTUATOR_DOMAINS
    ]


def _normalize_optional_float(value: Any) -> float | None:
    """Leere/ungültige Werte → None (z.B. „globale Toleranz verwenden“)."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result > 0 else None


def _normalize_minutes(value: Any, default: int) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return float(default)


def _normalize_rooms(rooms: Any) -> dict[str, dict[str, Any]]:
    """Räume normalisieren."""
    if not isinstance(rooms, dict):
        return {}

    normalized: dict[str, dict[str, Any]] = {}

    for room_id, room in rooms.items():
        if not isinstance(room, dict):
            continue

        normalized[room_id] = {
            "label": room.get("label", room_id),
            "area_id": room.get("area_id", ""),
            "thermostat": room.get("thermostat", ""),
            CONF_ROOM_EXTRA_THERMOSTATS: _normalize_extra_thermostats(room),
            CONF_ROOM_SWITCH_ACTUATORS: _normalize_switch_actuators(room),
            CONF_ROOM_HYSTERESIS: _normalize_optional_float(
                room.get(CONF_ROOM_HYSTERESIS)
            ),
            CONF_ROOM_SWITCH_MIN_ON: _normalize_minutes(
                room.get(CONF_ROOM_SWITCH_MIN_ON), DEFAULT_ROOM_SWITCH_MIN_ON
            ),
            CONF_ROOM_SWITCH_MIN_OFF: _normalize_minutes(
                room.get(CONF_ROOM_SWITCH_MIN_OFF), DEFAULT_ROOM_SWITCH_MIN_OFF
            ),
            "sensor": room.get("sensor", ""),
            CONF_ROOM_HUMIDITY_SENSOR: str(room.get(CONF_ROOM_HUMIDITY_SENSOR) or ""),
            # Altes Einzelfeld wird in window_sensors migriert und geleert.
            "window_sensor": "",
            CONF_ROOM_WINDOW_SENSORS: normalize_window_sensors(room),
            "target_day": room.get("target_day", 21.0),
            "target_night": room.get("target_night", 18.0),
            "away_temperature": room.get(
                "away_temperature",
                DEFAULT_ROOM_AWAY_TEMPERATURE,
            ),
            CONF_ROOM_AWAY_ENABLED: bool(
                room.get(CONF_ROOM_AWAY_ENABLED, DEFAULT_ROOM_AWAY_ENABLED)
            ),
            CONF_ROOM_TARGET_RECONCILE_ENABLED: bool(
                room.get(
                    CONF_ROOM_TARGET_RECONCILE_ENABLED,
                    DEFAULT_ROOM_TARGET_RECONCILE_ENABLED,
                )
            ),
            "day_start": room.get("day_start", ""),
            "night_start": room.get("night_start", ""),
            "enabled": room.get("enabled", True),
            CONF_ROOM_NIGHT_SETBACK_ENABLED: bool(room.get(CONF_ROOM_NIGHT_SETBACK_ENABLED, True)),
            CONF_ROOM_CALLING_FOR_HEAT: room.get(CONF_ROOM_CALLING_FOR_HEAT, False),
            CONF_ROOM_LEARNED_OVERSHOOT: room.get(
                CONF_ROOM_LEARNED_OVERSHOOT,
                DEFAULT_ADAPTIVE_OVERSHOOT,
            ),
            CONF_ROOM_LEARNED_OVERSHOOT_SHORT: room.get(
                CONF_ROOM_LEARNED_OVERSHOOT_SHORT,
                DEFAULT_ADAPTIVE_OVERSHOOT_SHORT,
            ),
            CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM: room.get(
                CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM,
                DEFAULT_ADAPTIVE_OVERSHOOT_MEDIUM,
            ),
            CONF_ROOM_LEARNED_OVERSHOOT_LONG: room.get(
                CONF_ROOM_LEARNED_OVERSHOOT_LONG,
                DEFAULT_ADAPTIVE_OVERSHOOT_LONG,
            ),
            CONF_ROOM_HEATING_CYCLE_ACTIVE: room.get(
                CONF_ROOM_HEATING_CYCLE_ACTIVE,
                False,
            ),
            CONF_ROOM_WEEKLY_SCHEDULE: room.get(
                CONF_ROOM_WEEKLY_SCHEDULE,
                DEFAULT_ROOM_WEEKLY_SCHEDULE,
            ),
            CONF_ROOM_WEEKLY_SCHEDULES: (
                dict(room.get(CONF_ROOM_WEEKLY_SCHEDULES))
                if isinstance(room.get(CONF_ROOM_WEEKLY_SCHEDULES), dict)
                else {}
            ),
            CONF_ROOM_CYCLE_TARGET_TEMP: room.get(CONF_ROOM_CYCLE_TARGET_TEMP),
            CONF_ROOM_CYCLE_PEAK_TEMP: room.get(CONF_ROOM_CYCLE_PEAK_TEMP),
            CONF_ROOM_CYCLE_START_TS: None,
            CONF_ROOM_CIRCUIT_ID: room.get(CONF_ROOM_CIRCUIT_ID, ""),
            "control_profile": room.get(
            "control_profile",
            DEFAULT_ROOM_CONTROL_PROFILE,
            ),
            CONF_ROOM_THERMOSTAT_OFFSET: float(
                room.get(CONF_ROOM_THERMOSTAT_OFFSET, DEFAULT_ROOM_THERMOSTAT_OFFSET)
            ),
            CONF_ROOM_VALVE_OFFSETS: _normalize_valve_offsets(room),
            CONF_ROOM_ORDER: int(room.get(CONF_ROOM_ORDER, 0)),
            CONF_ROOM_HEATING_MODE: room.get(CONF_ROOM_HEATING_MODE, ""),
            CONF_ROOM_CLIMATE_ENTITY: str(room.get(CONF_ROOM_CLIMATE_ENTITY, "")),
            CONF_ROOM_USE_CLIMATE: bool(room.get(CONF_ROOM_USE_CLIMATE, False)),
            CONF_ROOM_COOL_TARGET_DAY: float(room.get(CONF_ROOM_COOL_TARGET_DAY, DEFAULT_ROOM_COOL_TARGET_DAY)),
            CONF_ROOM_COOL_TARGET_NIGHT: float(room.get(CONF_ROOM_COOL_TARGET_NIGHT, DEFAULT_ROOM_COOL_TARGET_NIGHT)),
            CONF_ROOM_CLIMATE_FAN_MODE: str(room.get(CONF_ROOM_CLIMATE_FAN_MODE, DEFAULT_ROOM_CLIMATE_FAN_MODE)),
            CONF_ROOM_CLIMATE_PRESET: str(room.get(CONF_ROOM_CLIMATE_PRESET, DEFAULT_ROOM_CLIMATE_PRESET)),
            CONF_ROOM_CLIMATE_HVAC_MODE: str(room.get(CONF_ROOM_CLIMATE_HVAC_MODE, DEFAULT_ROOM_CLIMATE_HVAC_MODE)),
            CONF_ROOM_CLIMATE_HEAT_BOOST: bool(room.get(CONF_ROOM_CLIMATE_HEAT_BOOST, DEFAULT_ROOM_CLIMATE_HEAT_BOOST)),
        }

    return normalized


def _optional_temperature(value: Any) -> float | None:
    """Optionale Temperatur: leer/ungültig → None (= automatisch)."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_mode_hysteresis(value: Any) -> dict[str, dict[str, float | None]]:
    """Schaltpunkte pro Heizmodus: start 0…5 (°C unter Soll), stop −5…5 (°C über Soll),
    idle_below 0…5 (Ventil ohne Heizbedarf, °C unter Soll)."""
    source = value if isinstance(value, dict) else {}
    normalized: dict[str, dict[str, float | None]] = {}
    for mode in HEATING_MODES:
        entry = source.get(mode)
        if not isinstance(entry, dict):
            entry = {}
        start = _optional_temperature(entry.get("start"))
        stop = _optional_temperature(entry.get("stop"))
        idle_below = _optional_temperature(entry.get("idle_below"))
        normalized[mode] = {
            "start": None if start is None else min(5.0, max(0.0, start)),
            "stop": None if stop is None else min(5.0, max(-5.0, stop)),
            "idle_below": None if idle_below is None else min(5.0, max(0.0, idle_below)),
        }
    return normalized


def _normalize_seconds(value: Any, default: int) -> int:
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError):
        return int(default)


def _normalize_schedule_profiles(profiles: Any) -> dict[str, dict[str, str]]:
    """Zeitplan-Profile normalisieren; das Standard-Profil gibt es immer (zuerst)."""
    normalized: dict[str, dict[str, str]] = {}
    if isinstance(profiles, dict):
        for profile_id, profile in profiles.items():
            if not isinstance(profile_id, str) or not profile_id.strip():
                continue
            label = profile.get("label") if isinstance(profile, dict) else None
            label = str(label).strip() if label is not None else ""
            normalized[profile_id] = {"label": label or profile_id}
    default = normalized.pop(
        DEFAULT_SCHEDULE_PROFILE_ID, {"label": DEFAULT_SCHEDULE_PROFILE_LABEL}
    )
    return {DEFAULT_SCHEDULE_PROFILE_ID: default, **normalized}


def _normalize_circuits(circuits: Any) -> dict[str, dict[str, Any]]:
    """Heizkreise normalisieren."""
    if not isinstance(circuits, dict):
        return {}

    normalized: dict[str, dict[str, Any]] = {}
    for circuit_id, circuit in circuits.items():
        if not isinstance(circuit, dict):
            continue
        normalized[circuit_id] = {
            CONF_CIRCUIT_LABEL: circuit.get(CONF_CIRCUIT_LABEL, circuit_id),
            CONF_CIRCUIT_CONTROL_TYPE: circuit.get(CONF_CIRCUIT_CONTROL_TYPE, CONTROL_TYPE_THERMOSTAT),
            CONF_CIRCUIT_MAIN_THERMOSTAT: circuit.get(CONF_CIRCUIT_MAIN_THERMOSTAT, ""),
            CONF_CIRCUIT_MAIN_SWITCH: circuit.get(CONF_CIRCUIT_MAIN_SWITCH, ""),
            CONF_CIRCUIT_MAIN_SENSOR: circuit.get(CONF_CIRCUIT_MAIN_SENSOR, ""),
            CONF_CIRCUIT_IDLE_TEMPERATURE: _optional_temperature(
                circuit.get(CONF_CIRCUIT_IDLE_TEMPERATURE)
            ),
            CONF_CIRCUIT_ENABLED: bool(circuit.get(CONF_CIRCUIT_ENABLED, True)),
        }
    return normalized


def _normalize_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Gesamte Config normalisieren."""
    normalized = dict(cfg)
    # Live-Status gehört nicht in die gespeicherte Konfiguration.
    normalized.pop("room_states", None)
    normalized.pop("room_status", None)
    normalized.pop("heat_pump_status", None)
    normalized.setdefault(DATA_ENABLED, DEFAULT_ENABLED)
    normalized.setdefault(CONF_MAIN_CONTROL_TYPE, DEFAULT_MAIN_CONTROL_TYPE)
    normalized.setdefault(CONF_MAIN_SWITCH, "")
    normalized[CONF_MAIN_IDLE_TEMPERATURE] = _optional_temperature(
        normalized.get(CONF_MAIN_IDLE_TEMPERATURE)
    )
    normalized.setdefault(CONF_VACATION_ENABLED, DEFAULT_VACATION_ENABLED)
    normalized.setdefault(CONF_VACATION_TEMPERATURE, DEFAULT_VACATION_TEMPERATURE)
    normalized.setdefault(CONF_AWAY_ENABLED, DEFAULT_AWAY_ENABLED)
    normalized.setdefault(CONF_HEATING_MODE, DEFAULT_HEATING_MODE)
    normalized[CONF_ROOMS] = _normalize_rooms(normalized.get(CONF_ROOMS, {}))
    normalized[CONF_CIRCUITS] = _normalize_circuits(normalized.get(CONF_CIRCUITS, {}))
    profiles = _normalize_schedule_profiles(normalized.get(CONF_SCHEDULE_PROFILES))
    normalized[CONF_SCHEDULE_PROFILES] = profiles
    if normalized.get(CONF_ACTIVE_SCHEDULE_PROFILE) not in profiles:
        normalized[CONF_ACTIVE_SCHEDULE_PROFILE] = DEFAULT_SCHEDULE_PROFILE_ID
    # Schemata gelöschter Profile verwerfen (Standard liegt in weekly_schedule).
    for room in normalized[CONF_ROOMS].values():
        room[CONF_ROOM_WEEKLY_SCHEDULES] = {
            profile_id: schedule
            for profile_id, schedule in room[CONF_ROOM_WEEKLY_SCHEDULES].items()
            if profile_id in profiles and profile_id != DEFAULT_SCHEDULE_PROFILE_ID
        }
    normalized[CONF_MANUAL_OVERRIDE_ENABLED] = bool(
        normalized.get(CONF_MANUAL_OVERRIDE_ENABLED, DEFAULT_MANUAL_OVERRIDE_ENABLED)
    )
    if normalized.get(CONF_MANUAL_OVERRIDE_MODE) not in (
        MANUAL_OVERRIDE_MODE_NEXT_CHANGE,
        MANUAL_OVERRIDE_MODE_DURATION,
    ):
        normalized[CONF_MANUAL_OVERRIDE_MODE] = MANUAL_OVERRIDE_MODE_NEXT_CHANGE
    duration = _normalize_seconds(
        normalized.get(CONF_MANUAL_OVERRIDE_DURATION), DEFAULT_MANUAL_OVERRIDE_DURATION
    )
    normalized[CONF_MANUAL_OVERRIDE_DURATION] = duration or DEFAULT_MANUAL_OVERRIDE_DURATION
    normalized[CONF_MODE_HYSTERESIS] = _normalize_mode_hysteresis(
        normalized.get(CONF_MODE_HYSTERESIS)
    )
    normalized[CONF_HEAT_PUMP_OFFSET_ENTITY] = str(
        normalized.get(CONF_HEAT_PUMP_OFFSET_ENTITY) or ""
    )
    for key, default, low, high in (
        (CONF_HEAT_PUMP_OFFSET_IDLE, DEFAULT_HEAT_PUMP_OFFSET_IDLE, -10.0, 10.0),
        (CONF_HEAT_PUMP_OFFSET_DEMAND, DEFAULT_HEAT_PUMP_OFFSET_DEMAND, -10.0, 10.0),
    ):
        value = _optional_temperature(normalized.get(key))
        normalized[key] = default if value is None else min(high, max(low, value))
    normalized[CONF_HEAT_PUMP_MIN_ROOMS] = max(
        1, _normalize_seconds(normalized.get(CONF_HEAT_PUMP_MIN_ROOMS), DEFAULT_HEAT_PUMP_MIN_ROOMS)
    )
    normalized[CONF_HEAT_PUMP_INTERVAL] = _normalize_seconds(
        normalized.get(CONF_HEAT_PUMP_INTERVAL), DEFAULT_HEAT_PUMP_INTERVAL
    )
    normalized[CONF_WINDOW_OPEN_DELAY] = _normalize_seconds(
        normalized.get(CONF_WINDOW_OPEN_DELAY), DEFAULT_WINDOW_OPEN_DELAY
    )
    normalized[CONF_WINDOW_CLOSE_DELAY] = _normalize_seconds(
        normalized.get(CONF_WINDOW_CLOSE_DELAY), DEFAULT_WINDOW_CLOSE_DELAY
    )
    normalized.setdefault(CONF_ENERGY_RESIDUAL_HEAT_HOLD, DEFAULT_ENERGY_RESIDUAL_HEAT_HOLD)
    normalized.setdefault(CONF_GLOBAL_TARGET_DAY, DEFAULT_GLOBAL_TARGET_DAY)
    normalized.setdefault(CONF_GLOBAL_TARGET_NIGHT, DEFAULT_GLOBAL_TARGET_NIGHT)
    normalized.setdefault(CONF_GLOBAL_AWAY_TEMPERATURE, DEFAULT_GLOBAL_AWAY_TEMPERATURE)
    normalized.setdefault(CONF_COOLING_ENABLED, DEFAULT_COOLING_ENABLED)
    normalized.setdefault(CONF_COOLING_AUTO, DEFAULT_COOLING_AUTO)
    normalized.setdefault(CONF_COOLING_THRESHOLD, DEFAULT_COOLING_THRESHOLD)
    return normalized


def _async_register_ws_save_config(hass: HomeAssistant) -> None:
    """WebSocket-Command für direktes Speichern aus dem Web-Panel registrieren."""
    command_type = f"{DOMAIN}/save_config"

    if hass.data[DOMAIN].get("_ws_registered"):
        return

    @websocket_api.websocket_command(
        {
            vol.Required("type"): command_type,
            vol.Required("config"): dict,
        }
    )
    @websocket_api.async_response
    async def ws_save_config(
        hass: HomeAssistant,
        connection: websocket_api.ActiveConnection,
        msg: dict[str, Any],
    ) -> None:
        target_entry = _get_single_entry(hass)
        if target_entry is None:
            connection.send_error(msg["id"], "not_found", "Keine Config Entry gefunden")
            return

        data = hass.data[DOMAIN][target_entry.entry_id]
        controller = data[DATA_CONTROLLER]

        new_cfg = _normalize_config(dict(msg["config"]))

        rooms = new_cfg.get(CONF_ROOMS, {})
        _LOGGER.warning(
            "[Smartdome Diagnose] WS_SAVE: Konfiguration wird gespeichert. "
            "Räume: %s | heating_mode: %s | enabled: %s",
            {rid: r.get("label", rid) for rid, r in rooms.items()},
            new_cfg.get("heating_mode"),
            new_cfg.get("enabled"),
        )

        hass.config_entries.async_update_entry(target_entry, data=new_cfg)
        data["config"] = new_cfg

        controller.update_config(new_cfg)
        controller.set_enabled(bool(new_cfg.get(DATA_ENABLED, DEFAULT_ENABLED)))

        _push_state(hass, new_cfg)
        connection.send_result(msg["id"], {"success": True})

    websocket_api.async_register_command(hass, ws_save_config)
    hass.data[DOMAIN]["_ws_registered"] = True


def _async_register_services(hass: HomeAssistant) -> None:
    """Services für UI, Automationen und Abwärtskompatibilität registrieren."""
    if hass.data[DOMAIN].get("_services_registered"):
        return

    async def handle_update_config(call: ServiceCall) -> None:
        target_entry = _get_single_entry(hass)
        if target_entry is None:
            _LOGGER.warning("Kein Config Entry für update_config gefunden")
            return

        _LOGGER.warning("[Smartdome Diagnose] SERVICE_UPDATE_CONFIG aufgerufen. Patch-Keys: %s", list(call.data.get("config", {}).keys()))

        data = hass.data[DOMAIN][target_entry.entry_id]
        current_cfg = dict(data["config"])
        patch = dict(call.data.get("config", {}))

        # Rooms and circuits must be replaced entirely, not merged, so that
        # deleted entries are actually removed and don't reappear after reload.
        if CONF_ROOMS in patch:
            current_cfg[CONF_ROOMS] = patch.pop(CONF_ROOMS)
        if CONF_CIRCUITS in patch:
            current_cfg[CONF_CIRCUITS] = patch.pop(CONF_CIRCUITS)

        deep_merge(current_cfg, patch)
        current_cfg = _normalize_config(current_cfg)

        hass.config_entries.async_update_entry(target_entry, data=current_cfg)
        data["config"] = current_cfg

        controller = data[DATA_CONTROLLER]
        controller.update_config(current_cfg)
        controller.set_enabled(bool(current_cfg.get(DATA_ENABLED, DEFAULT_ENABLED)))

        _push_state(hass, current_cfg)

    async def handle_add_room(call: ServiceCall) -> None:
        target_entry = _get_single_entry(hass)
        if target_entry is None:
            _LOGGER.warning("Kein Config Entry für add_room gefunden")
            return

        data = hass.data[DOMAIN][target_entry.entry_id]
        cfg = dict(data["config"])

        room_id = call.data.get("room_id") or f"room_{uuid.uuid4().hex[:8]}"
        room_label = call.data.get("label", "Neuer Raum")

        rooms = cfg.setdefault(CONF_ROOMS, {})
        if room_id not in rooms:
            rooms[room_id] = {
                "label": room_label,
                "area_id": call.data.get("area_id", ""),
                "thermostat": call.data.get("thermostat", ""),
                "sensor": call.data.get("sensor", ""),
                CONF_ROOM_WINDOW_SENSORS: normalize_window_sensors(
                    {
                        CONF_ROOM_WINDOW_SENSORS: call.data.get("window_sensors", []),
                        "window_sensor": call.data.get("window_sensor", ""),
                    }
                ),
                "target_day": call.data.get("target_day", 21.0),
                "target_night": call.data.get("target_night", 18.0),
                "away_temperature": call.data.get(
                    "away_temperature",
                    DEFAULT_ROOM_AWAY_TEMPERATURE,
                ),
                "day_start": call.data.get("day_start", ""),
                "night_start": call.data.get("night_start", ""),
                "enabled": call.data.get("enabled", True),
            }

        cfg = _normalize_config(cfg)

        hass.config_entries.async_update_entry(target_entry, data=cfg)
        data["config"] = cfg

        controller = data[DATA_CONTROLLER]
        controller.update_config(cfg)

        _push_state(hass, cfg)

    async def handle_remove_room(call: ServiceCall) -> None:
        target_entry = _get_single_entry(hass)
        if target_entry is None:
            _LOGGER.warning("Kein Config Entry für remove_room gefunden")
            return

        data = hass.data[DOMAIN][target_entry.entry_id]
        cfg = dict(data["config"])

        room_id = call.data.get("room_id")
        if room_id and room_id in cfg.get(CONF_ROOMS, {}):
            del cfg[CONF_ROOMS][room_id]

            cfg = _normalize_config(cfg)

            hass.config_entries.async_update_entry(target_entry, data=cfg)
            data["config"] = cfg

            controller = data[DATA_CONTROLLER]
            controller.update_config(cfg)

            _push_state(hass, cfg)

    async def handle_reload(call: ServiceCall) -> None:
        target_entry = _get_single_entry(hass)
        if target_entry is None:
            _LOGGER.warning("Kein Config Entry für reload gefunden")
            return

        data = hass.data[DOMAIN][target_entry.entry_id]
        cfg = dict(data["config"])

        discovered_rooms = await async_discover_rooms(hass)
        existing_rooms = cfg.setdefault(CONF_ROOMS, {})

        for room_id, discovered_room in discovered_rooms.items():
            if room_id not in existing_rooms:
                existing_rooms[room_id] = {
                    **discovered_room,
                    "away_temperature": discovered_room.get(
                        "away_temperature",
                        DEFAULT_ROOM_AWAY_TEMPERATURE,
                    ),
                }
                continue

            # Bestehender Raum: nur fehlende Felder ergänzen. Früher wurde der
            # Raum aus wenigen Feldern neu aufgebaut, dabei gingen zusätzliche
            # Ventile, Klimaanlage, Wochenschemata, Heizkreis usw. verloren.
            existing_rooms[room_id] = _merge_discovered_room(
                existing_rooms[room_id], discovered_room
            )

        cfg = _normalize_config(cfg)

        hass.config_entries.async_update_entry(target_entry, data=cfg)
        data["config"] = cfg

        controller = data[DATA_CONTROLLER]
        controller.update_config(cfg)

        _push_state(hass, cfg)

    hass.services.async_register(
        DOMAIN,
        SERVICE_UPDATE_CONFIG,
        handle_update_config,
        schema=vol.Schema({vol.Required("config"): dict}),
    )
    hass.services.async_register(DOMAIN, SERVICE_ADD_ROOM, handle_add_room)
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_ROOM,
        handle_remove_room,
        schema=vol.Schema({vol.Required("room_id"): str}),
    )
    hass.services.async_register(DOMAIN, SERVICE_RELOAD, handle_reload)

    async def handle_clear_manual_override(call: ServiceCall) -> None:
        target_entry = _get_single_entry(hass)
        if target_entry is None:
            return
        data = hass.data[DOMAIN][target_entry.entry_id]
        controller = data[DATA_CONTROLLER]
        controller.clear_manual_override(call.data.get("room_id") or None)

    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAR_MANUAL_OVERRIDE,
        handle_clear_manual_override,
        schema=vol.Schema({vol.Optional("room_id"): str}),
    )

    hass.data[DOMAIN]["_services_registered"] = True


def _get_single_entry(hass: HomeAssistant) -> ConfigEntry | None:
    """Die erste verfügbare Config Entry holen."""
    domain_data = hass.data.get(DOMAIN, {})
    for key, value in domain_data.items():
        if key.startswith("_"):
            continue
        entry = value.get("entry")
        if entry is not None:
            return entry
    return None


def _push_state(
    hass: HomeAssistant,
    cfg: dict[str, Any],
    room_states: dict[str, str] | None = None,
    room_status: dict[str, dict[str, Any]] | None = None,
    heat_pump_status: dict[str, Any] | None = None,
) -> None:
    """Globalen UI-State aktualisieren."""
    state_cfg = _normalize_config(cfg)
    if room_states is not None:
        state_cfg["room_states"] = room_states
    if room_status is not None:
        state_cfg["room_status"] = room_status
    if heat_pump_status is not None:
        state_cfg["heat_pump_status"] = heat_pump_status

    hass.states.async_set(
        f"{DOMAIN}.config",
        "active" if state_cfg.get(DATA_ENABLED, DEFAULT_ENABLED) else "disabled",
        attributes=state_cfg,
    )
