"""Smart Heating Controller – Kernlogik."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import ATTR_TEMPERATURE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.util import dt as dt_util

from .const import (
    ADAPTIVE_BUCKET_MEDIUM_MAX_SECS,
    ADAPTIVE_BUCKET_SHORT_MAX_SECS,
    CONF_AWAY_ENABLED,
    CONF_ROOM_AWAY_ENABLED,
    CONF_ROOM_TARGET_RECONCILE_ENABLED,
    CONF_ROOM_EXTRA_THERMOSTATS,
    CONF_ROOM_HYSTERESIS,
    CONF_ROOM_SWITCH_ACTUATORS,
    CONF_ROOM_SWITCH_MIN_OFF,
    CONF_ROOM_SWITCH_MIN_ON,
    DEFAULT_ROOM_AWAY_ENABLED,
    DEFAULT_ROOM_TARGET_RECONCILE_ENABLED,
    DEFAULT_ROOM_EXTRA_THERMOSTATS,
    RECONCILE_MAX_ATTEMPTS,
    RECONCILE_RETRY_INTERVAL,
    RECONCILE_TOLERANCE,
    DEFAULT_ROOM_SWITCH_ACTUATORS,
    DEFAULT_ROOM_SWITCH_MIN_OFF,
    DEFAULT_ROOM_SWITCH_MIN_ON,
    DOMAIN,
    SWITCH_ACTUATOR_DOMAINS,
    SIGNAL_ROOM_STATE_UPDATED,
    CONF_BOOST_DELTA,
    CONF_OUTDOOR_SENSOR,
    CONF_OUTDOOR_TEMP_CUTOFF,
    CONF_OUTDOOR_TEMP_CUTOFF_ENABLED,
    CONF_OUTDOOR_CUTOFF_HYSTERESIS,
    CONF_OUTDOOR_MIN_ROOM_TEMPERATURE,
    DEFAULT_OUTDOOR_CUTOFF_HYSTERESIS,
    DEFAULT_OUTDOOR_MIN_ROOM_TEMPERATURE,
    DEFAULT_OUTDOOR_TEMP_CUTOFF,
    DEFAULT_OUTDOOR_TEMP_CUTOFF_ENABLED,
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
    CONTROL_TYPE_SWITCH,
    CONF_ENERGY_RESIDUAL_HEAT_HOLD,
    CONF_HEATING_MODE,
    CONF_MAIN_SENSOR,
    CONF_MAIN_THERMOSTAT,
    CONF_ROOM_CIRCUIT_ID,
    CONF_ROOM_HEATING_MODE,
    CONF_MORNING_BOOST_START,
    CONF_NIGHT_START,
    CONF_ROOMS,
    CONF_ROOM_AWAY_TEMPERATURE,
    CONF_ROOM_CONTROL_PROFILE,
    CONF_ROOM_THERMOSTAT_OFFSET,
    CONF_ROOM_VALVE_OFFSETS,
    CONF_ROOM_CYCLE_PEAK_TEMP,
    CONF_ROOM_CYCLE_PEAKED,
    CONF_ROOM_CYCLE_START_TS,
    CONF_ROOM_CYCLE_TARGET_TEMP,
    CONF_ROOM_DAY_START,
    CONF_ROOM_ENABLED,
    CONF_ROOM_NIGHT_SETBACK_ENABLED,
    CONF_ROOM_HEATING_CYCLE_ACTIVE,
    CONF_ROOM_LEARNED_OVERSHOOT,
    CONF_ROOM_LEARNED_OVERSHOOT_LONG,
    CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM,
    CONF_ROOM_LEARNED_OVERSHOOT_SHORT,
    CONF_ROOM_NIGHT_START,
    CONF_ROOM_SENSOR,
    CONF_ROOM_TARGET_DAY,
    CONF_ROOM_TARGET_NIGHT,
    CONF_ROOM_THERMOSTAT,
    CONF_ROOM_WEEKLY_SCHEDULE,
    CONF_ROOM_WINDOW_SENSORS,
    CONF_TOLERANCE,
    CONF_VACATION_ENABLED,
    CONF_VACATION_TEMPERATURE,
    CONF_WINDOW_CLOSE_DELAY,
    CONF_WINDOW_OPEN_DELAY,
    CONTROL_PROFILE_SELF_REGULATING,
    CONTROL_PROFILE_STANDARD,
    DEFAULT_ADAPTIVE_OVERSHOOT,
    DEFAULT_ADAPTIVE_OVERSHOOT_LONG,
    DEFAULT_ADAPTIVE_OVERSHOOT_MEDIUM,
    DEFAULT_ADAPTIVE_OVERSHOOT_SHORT,
    DEFAULT_AWAY_ENABLED,
    DEFAULT_BOOST_DELTA,
    DEFAULT_ENERGY_RESIDUAL_HEAT_HOLD,
    DEFAULT_HEATING_MODE,
    DEFAULT_MORNING_BOOST_START,
    DEFAULT_NIGHT_START,
    DEFAULT_ROOM_AWAY_TEMPERATURE,
    DEFAULT_ROOM_CONTROL_PROFILE,
    DEFAULT_ROOM_THERMOSTAT_OFFSET,
    DEFAULT_ROOM_WEEKLY_SCHEDULE,
    DEFAULT_TARGET_DAY,
    DEFAULT_TARGET_NIGHT,
    DEFAULT_TOLERANCE,
    DEFAULT_VACATION_ENABLED,
    DEFAULT_VACATION_TEMPERATURE,
    DEFAULT_WINDOW_CLOSE_DELAY,
    DEFAULT_WINDOW_OPEN_DELAY,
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
    MIN_MAIN_BOOST_DELTA,
    MAIN_RESEND_INTERVAL,
    HVAC_RESEND_INTERVAL,
    CLIMATE_MANUAL_OFF_HOLD,
    CONF_ACTIVE_SCHEDULE_PROFILE,
    CONF_MANUAL_OVERRIDE_ENABLED,
    CONF_ROOM_WEEKLY_SCHEDULES,
    CONF_SCHEDULE_PROFILES,
    DEFAULT_MANUAL_OVERRIDE_ENABLED,
    DEFAULT_SCHEDULE_PROFILE_ID,
    MANUAL_CHANGE_COMMAND_GRACE,
    CONF_MANUAL_OVERRIDE_MODE,
    CONF_MANUAL_OVERRIDE_DURATION,
    MANUAL_OVERRIDE_MODE_DURATION,
    DEFAULT_MANUAL_OVERRIDE_MODE,
    DEFAULT_MANUAL_OVERRIDE_DURATION,
    CONF_MODE_HYSTERESIS,
    DEFAULT_MODE_IDLE_BELOW,
    CONTROL_TYPE_HEAT_PUMP,
    CONF_HEAT_PUMP_OFFSET_ENTITY,
    CONF_HEAT_PUMP_OFFSET_IDLE,
    CONF_HEAT_PUMP_OFFSET_DEMAND,
    CONF_HEAT_PUMP_MIN_ROOMS,
    CONF_HEAT_PUMP_INTERVAL,
    DEFAULT_HEAT_PUMP_OFFSET_IDLE,
    DEFAULT_HEAT_PUMP_OFFSET_DEMAND,
    DEFAULT_HEAT_PUMP_MIN_ROOMS,
    DEFAULT_HEAT_PUMP_INTERVAL,
    HEAT_PUMP_OFFSET_DOMAINS,
)

_LOGGER = logging.getLogger(__name__)

HEATING_MODE_COMFORT = "comfort"
HEATING_MODE_BALANCED = "balanced"
HEATING_MODE_ENERGY = "energy"
HEATING_MODE_ADAPTIVE = "adaptive"

ROOM_STATE_IDLE = "idle"
ROOM_STATE_HEATING = "heating"
ROOM_STATE_RESIDUAL_HOLD = "residual_hold"
ROOM_STATE_WINDOW_PAUSE = "window_pause"


class SmartHeatingController:
    """Kernlogik: Reagiert auf Sensorwerte und steuert Thermostate."""

    def __init__(self, hass: HomeAssistant, config: dict[str, Any]) -> None:
        self.hass = hass
        self.config = config
        self._persist_callback: Any = None
        self._state_callback: Any = None
        self._window_open_since: dict[str, float] = {}
        self._window_closed_since: dict[str, float] = {}
        self._window_paused_rooms: set[str] = set()
        self._enabled = True
        self._unsub: list[Callable[[], None]] = []

        # Zuletzt wirklich gesendeter Zielwert pro Thermostat
        self._desired_targets: dict[str, float] = {}

        # Zuletzt berechneter Zielwert pro Thermostat
        self._last_computed_targets: dict[str, float] = {}

        # Raumzustände
        self._room_state: dict[str, str] = {}
        self._last_room_states: dict[str, dict[str, Any]] = {}
        self._residual_heat_hold_until: dict[str, float] = {}

        # Letzte echte Schreibzeit pro Thermostat
        self._last_command_sent_at: dict[str, float] = {}

        # Raumsensor-Ausfall: seit wann fehlt der Messwert, welche Räume gelten
        # als gestört (nur Räume mit eingetragenem Sensor).
        self._room_sensor_missing_since: dict[str, float] = {}
        self._room_sensor_fault: set[str] = set()

        # Außensperre mit Hysterese: bleibt aktiv bis cutoff - hysterese
        self._outdoor_cutoff_latched = False

        # Zuletzt wirklich angewendeter effektiver Zustand pro Raum
        self._last_applied_room_state: dict[str, str] = {}

        # Ob der Heizkreis-Hauptthermostat im letzten Zyklus aktiv war
        # (True = mind. ein Raum heizte). Wird genutzt um beim Übergang
        # heating→idle einen garantierten min_temp-Befehl zu senden.
        self._circuit_heating_active: dict[str, bool] = {}

        # Zuletzt gesendeter HVAC-/Fan-/Preset-Modus pro Climate-Entity
        self._last_hvac_mode: dict[str, str] = {}
        self._hvac_mode_sent_at: dict[str, float] = {}
        self._last_fan_mode: dict[str, str] = {}
        self._last_preset_mode: dict[str, str] = {}

        # Letzter Schaltbefehl pro Schalter-Aktor (Zielzustand, Zeitstempel),
        # damit nicht bei jeder Auswertung erneut gesendet wird, solange das
        # Gerät den neuen Zustand noch nicht gemeldet hat.
        self._switch_command_sent_at: dict[str, tuple[bool, float]] = {}

        # Sollwert-Abgleich pro Thermostat (nur Räume mit aktivierter Option)
        self._reconcile: dict[str, dict[str, Any]] = {}

        # Von Hand am Gerät eingestellte Raumtemperatur, gilt bis zum nächsten
        # Wechsel: {room_id: {"target", "period", "since", "entity_id"}}
        self._manual_overrides: dict[str, dict[str, Any]] = {}
        # Wärmepumpen-Modus: Zeitpunkt der letzten Änderung und Anzeige-Status
        self._heat_pump_changed_at: float | None = None
        self._heat_pump_status: dict[str, Any] | None = None
        self._heat_pump_config_sig: tuple[Any, ...] | None = None

        self._apply_config_defaults()

    async def async_start(self) -> None:
        """Listener registrieren.

        Wichtig:
        Es werden nur Sensoren beobachtet, nicht die Thermostate selbst.
        """
        self._unsubscribe_all()

        if not self._enabled:
            return

        self._apply_config_defaults()

        watch_entities: set[str] = set()

        main_sensor = self._as_entity_id(self.config.get(CONF_MAIN_SENSOR))
        if main_sensor:
            watch_entities.add(main_sensor)

        if bool(self.config.get(CONF_OUTDOOR_TEMP_CUTOFF_ENABLED, False)):
            outdoor_sensor = self._as_entity_id(self.config.get(CONF_OUTDOOR_SENSOR))
            if outdoor_sensor:
                watch_entities.add(outdoor_sensor)

        for circuit in self.config.get(CONF_CIRCUITS, {}).values():
            if isinstance(circuit, dict):
                circuit_sensor = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_SENSOR))
                if circuit_sensor:
                    watch_entities.add(circuit_sensor)

        for room in self._active_rooms().values():
            room_sensor = self._as_entity_id(room.get(CONF_ROOM_SENSOR))
            if room_sensor:
                watch_entities.add(room_sensor)

            for ws in room.get(CONF_ROOM_WINDOW_SENSORS, []):
                ws_id = self._as_entity_id(ws)
                if ws_id:
                    watch_entities.add(ws_id)

            # Bei selbst regelnden Räumen auch die Thermostate beobachten,
            # damit _evaluate() greift sobald die CCU den State bestätigt.
            if self._is_self_regulating_room(room) or self._reconcile_enabled(room):
                for thermostat in self._room_thermostats(room):
                    watch_entities.add(thermostat)

            # Manuelle Bedienung: Sollwert-Änderungen an den Geräten erkennen.
            if self._manual_override_enabled():
                watch_entities.update(self._manual_entities_for_room(room))

        if watch_entities:
            self._unsub.append(
                async_track_state_change_event(
                    self.hass,
                    list(watch_entities),
                    self._on_state_change,
                )
            )

        self._unsub.append(
            async_track_time_change(
                self.hass,
                self._on_minute_tick,
                second=0,
            )
        )

        self._evaluate()

    async def async_stop(self) -> None:
        """Listener entfernen."""
        self._unsubscribe_all()

    def set_enabled(self, enabled: bool) -> None:
        """Controller aktivieren/deaktivieren."""
        self._enabled = enabled

        if not enabled:
            self._restore_heat_pump_idle()
            self._reset_runtime_states()
            self._restore_non_boost_targets()
            self._unsubscribe_all()
            return

        self.hass.async_create_task(self.async_start())

    def update_config(self, config: dict[str, Any]) -> None:
        """Config aktualisieren."""
        rooms = config.get("rooms", {})
        _LOGGER.warning(
            "[Smartdome Diagnose] UPDATE_CONFIG: Controller erhält neue Config. "
            "Räume: %s | heating_mode: %s | enabled: %s",
            {rid: r.get("label", rid) for rid, r in rooms.items()},
            config.get("heating_mode"),
            config.get("enabled"),
        )
        automatic_targets = self._automatic_targets_of_manual_rooms()
        self.config = config
        self._apply_config_defaults()
        self._end_manual_overrides_on_target_change(automatic_targets)
        # Speichern setzt nur gesendete Befehle zurück, damit die neue Config
        # sofort greift. Heizzustand und Fensterpause der Räume bleiben erhalten.
        self._reset_room_cycles()
        self._reset_command_caches()
        self._forget_stale_room_states()

        if self._enabled:
            self.hass.async_create_task(self.async_start())

    def _apply_config_defaults(self) -> None:
        """Fehlende Werte für alte Konfigurationen ergänzen."""
        self.config.setdefault(CONF_VACATION_ENABLED, DEFAULT_VACATION_ENABLED)
        self.config.setdefault(CONF_VACATION_TEMPERATURE, DEFAULT_VACATION_TEMPERATURE)
        self.config.setdefault(CONF_AWAY_ENABLED, DEFAULT_AWAY_ENABLED)
        self.config.setdefault(CONF_HEATING_MODE, DEFAULT_HEATING_MODE)
        self.config.setdefault(CONF_WINDOW_OPEN_DELAY, DEFAULT_WINDOW_OPEN_DELAY)
        self.config.setdefault(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY)
        self.config.setdefault(
            CONF_OUTDOOR_TEMP_CUTOFF_ENABLED, DEFAULT_OUTDOOR_TEMP_CUTOFF_ENABLED
        )
        self.config.setdefault(CONF_OUTDOOR_TEMP_CUTOFF, DEFAULT_OUTDOOR_TEMP_CUTOFF)
        self.config.setdefault(
            CONF_OUTDOOR_CUTOFF_HYSTERESIS, DEFAULT_OUTDOOR_CUTOFF_HYSTERESIS
        )
        self.config.setdefault(
            CONF_OUTDOOR_MIN_ROOM_TEMPERATURE, DEFAULT_OUTDOOR_MIN_ROOM_TEMPERATURE
        )
        self.config.setdefault(
            CONF_ENERGY_RESIDUAL_HEAT_HOLD,
            DEFAULT_ENERGY_RESIDUAL_HEAT_HOLD,
        )

        rooms = self.config.get(CONF_ROOMS, {})
        if isinstance(rooms, dict):
            for room in rooms.values():
                if isinstance(room, dict):
                    room.setdefault(
                        CONF_ROOM_AWAY_TEMPERATURE,
                        DEFAULT_ROOM_AWAY_TEMPERATURE,
                    )
                    room.setdefault(CONF_ROOM_WINDOW_SENSORS, [])
                    room.setdefault(
                        CONF_ROOM_EXTRA_THERMOSTATS,
                        list(DEFAULT_ROOM_EXTRA_THERMOSTATS),
                    )
                    room.setdefault(
                        CONF_ROOM_SWITCH_ACTUATORS,
                        list(DEFAULT_ROOM_SWITCH_ACTUATORS),
                    )
                    room.setdefault(
                        CONF_ROOM_AWAY_ENABLED,
                        DEFAULT_ROOM_AWAY_ENABLED,
                    )
                    room.setdefault(
                        CONF_ROOM_TARGET_RECONCILE_ENABLED,
                        DEFAULT_ROOM_TARGET_RECONCILE_ENABLED,
                    )
                    room.setdefault(
                        CONF_ROOM_CONTROL_PROFILE,
                        DEFAULT_ROOM_CONTROL_PROFILE,
                    )
                    room.setdefault(
                        CONF_ROOM_WEEKLY_SCHEDULE,
                        DEFAULT_ROOM_WEEKLY_SCHEDULE,
                    )
                    room.setdefault(
                        CONF_ROOM_LEARNED_OVERSHOOT,
                        DEFAULT_ADAPTIVE_OVERSHOOT,
                    )
                    room.setdefault(
                        CONF_ROOM_LEARNED_OVERSHOOT_SHORT,
                        DEFAULT_ADAPTIVE_OVERSHOOT_SHORT,
                    )
                    room.setdefault(
                        CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM,
                        DEFAULT_ADAPTIVE_OVERSHOOT_MEDIUM,
                    )
                    room.setdefault(
                        CONF_ROOM_LEARNED_OVERSHOOT_LONG,
                        DEFAULT_ADAPTIVE_OVERSHOOT_LONG,
                    )
                    room.setdefault(CONF_ROOM_HEATING_CYCLE_ACTIVE, False)
                    room.setdefault(CONF_ROOM_CYCLE_TARGET_TEMP, None)
                    room.setdefault(CONF_ROOM_CYCLE_PEAK_TEMP, None)
                    room.setdefault(CONF_ROOM_CYCLE_START_TS, None)
                    room.setdefault(CONF_ROOM_CYCLE_PEAKED, False)

    def _unsubscribe_all(self) -> None:
        """Alle Listener entfernen."""
        for unsub in self._unsub:
            try:
                unsub()
            except Exception:
                _LOGGER.exception("Fehler beim Entfernen eines Listeners")
        self._unsub.clear()

    def set_persist_callback(self, callback: Any) -> None:
        """Callback setzen der nach dem Lernen die Config persistiert."""
        self._persist_callback = callback

    def set_state_callback(self, callback: Any) -> None:
        """Callback setzen der nach jeder Auswertung den Raumzustand publiziert."""
        self._state_callback = callback

    def _persist_learned_values(self) -> None:
        """Gelernte Werte in den Config Entry schreiben."""
        if self._persist_callback is not None:
            rooms = self.config.get("rooms", {})
            _LOGGER.warning(
                "[Smartdome Diagnose] PERSIST_LEARNED_VALUES: Erstelle Persist-Task. "
                "Räume: %s | heating_mode: %s | enabled: %s",
                {rid: r.get("label", rid) for rid, r in rooms.items()},
                self.config.get("heating_mode"),
                self.config.get("enabled"),
            )
            self.hass.async_create_task(self._persist_callback(dict(self.config)))

    def _as_entity_id(self, value: Any) -> str | None:
        """String als Entity-ID zurückgeben oder None."""
        return value if isinstance(value, str) and value else None

    def _active_rooms(self) -> dict[str, dict[str, Any]]:
        """Nur aktive Räume zurückgeben."""
        rooms = self.config.get(CONF_ROOMS, {})
        if not isinstance(rooms, dict):
            return {}
        return {
            room_id: room
            for room_id, room in rooms.items()
            if isinstance(room, dict) and room.get(CONF_ROOM_ENABLED, True)
        }

    def _safe_float(self, value: Any) -> float | None:
        """Beliebigen Wert sicher in float umwandeln."""
        try:
            if value is None:
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    def _get_state_float(self, entity_id: str | None) -> float | None:
        """Numerischen Zustand einer Entity lesen.

        Für climate.*-Entities wird current_temperature aus den Attributen
        gelesen, da state dort den HVAC-Modus enthält (z.B. 'heat_cool').
        """
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        if entity_id.startswith("climate."):
            return self._safe_float(state.attributes.get("current_temperature"))
        return self._safe_float(state.state)

    def _room_temp(self, room: dict[str, Any]) -> float | None:
        """Raumtemperatur lesen."""
        return self._get_state_float(self._as_entity_id(room.get(CONF_ROOM_SENSOR)))

    def _room_thermostats(self, room: dict[str, Any]) -> list[str]:
        """Alle Heizkörperventile eines Raums (primär + zusätzliche), dedupliziert."""
        result: list[str] = []

        primary = self._as_entity_id(room.get(CONF_ROOM_THERMOSTAT))
        if primary:
            result.append(primary)

        extra = room.get(CONF_ROOM_EXTRA_THERMOSTATS, [])
        if isinstance(extra, list):
            for entity in extra:
                entity_id = self._as_entity_id(entity)
                if entity_id and entity_id not in result:
                    result.append(entity_id)

        return result

    def _room_switch_actuators(self, room: dict[str, Any]) -> list[str]:
        """Alle Schalter-Aktoren eines Raums (z.B. Relais für Fußbodenheizung)."""
        result: list[str] = []
        actuators = room.get(CONF_ROOM_SWITCH_ACTUATORS, [])
        if isinstance(actuators, list):
            for entity in actuators:
                entity_id = self._as_entity_id(entity)
                if (
                    entity_id
                    and entity_id.split(".", 1)[0] in SWITCH_ACTUATOR_DOMAINS
                    and entity_id not in result
                ):
                    result.append(entity_id)
        return result

    def _mode_idle_below(self, mode: str) -> float:
        """Wie weit die Ventile ohne Heizbedarf unter dem Sollwert stehen (Comfort/Balanced)."""
        settings = self.config.get(CONF_MODE_HYSTERESIS)
        entry = settings.get(mode) if isinstance(settings, dict) else None
        value = (
            self._safe_float(entry.get("idle_below")) if isinstance(entry, dict) else None
        )
        if value is None:
            value = float(DEFAULT_MODE_IDLE_BELOW.get(mode, 0.0))
        return min(5.0, max(0.0, value))

    def _room_hysteresis(
        self, room: dict[str, Any], tolerance: float
    ) -> tuple[float, float]:
        """Schaltschwellen eines Raums als (start, stop) in °C relativ zum Sollwert.

        Heizen beginnt unter Soll − start und endet bei Soll + stop.
        start: Raum-Hysterese > Einstellung des Heizmodus > globale Toleranz.
        stop: Einstellung des Heizmodus, sonst 0. Ein negativer Wert bleibt
        oberhalb der Startschwelle, damit nicht dauernd ein/aus geschaltet wird.
        """
        settings = self.config.get(CONF_MODE_HYSTERESIS)
        entry = (
            settings.get(self._get_room_heating_mode(room))
            if isinstance(settings, dict)
            else None
        )
        if not isinstance(entry, dict):
            entry = {}

        start = self._safe_float(entry.get("start"))
        if start is None or start < 0:
            start = tolerance
        room_hysteresis = self._safe_float(room.get(CONF_ROOM_HYSTERESIS))
        if room_hysteresis is not None and room_hysteresis > 0:
            start = room_hysteresis
        start = max(0.0, start)

        stop = self._safe_float(entry.get("stop"))
        if stop is None:
            stop = 0.0
        stop = min(stop, 5.0)
        if stop < 0:
            stop = min(0.0, max(stop, -start + 0.1))
        return start, stop

    def _is_window_open(self, room: dict[str, Any]) -> bool:
        """Prüfen, ob mindestens ein Fensterkontakt im Raum offen ist."""
        sensors = room.get(CONF_ROOM_WINDOW_SENSORS, [])
        if not isinstance(sensors, list):
            sensors = []
        for entity_id in sensors:
            if not entity_id:
                continue
            state = self.hass.states.get(entity_id)
            if not state:
                continue
            if str(state.state).lower() in {"on", "open", "true"}:
                return True
        return False

    def _window_pause_active(self, room_id: str, room: dict[str, Any]) -> bool:
        """Fensterlogik mit Open-/Close-Delay."""
        sensors = room.get(CONF_ROOM_WINDOW_SENSORS, [])
        has_sensor = isinstance(sensors, list) and any(s for s in sensors if s)
        if not has_sensor:
            self._window_open_since.pop(room_id, None)
            self._window_closed_since.pop(room_id, None)
            self._window_paused_rooms.discard(room_id)
            return False

        now = dt_util.now().timestamp()
        open_delay = int(
            self.config.get(CONF_WINDOW_OPEN_DELAY, DEFAULT_WINDOW_OPEN_DELAY)
        )
        close_delay = int(
            self.config.get(CONF_WINDOW_CLOSE_DELAY, DEFAULT_WINDOW_CLOSE_DELAY)
        )

        window_open = self._is_window_open(room)

        if window_open:
            self._window_closed_since.pop(room_id, None)

            opened_since = self._window_open_since.get(room_id)
            if opened_since is None:
                self._window_open_since[room_id] = now
                return open_delay <= 0

            if now - opened_since >= open_delay:
                self._window_paused_rooms.add(room_id)
                return True

            return False

        self._window_open_since.pop(room_id, None)

        if room_id in self._window_paused_rooms:
            closed_since = self._window_closed_since.get(room_id)
            if closed_since is None:
                self._window_closed_since[room_id] = now
                return close_delay > 0

            if now - closed_since >= close_delay:
                self._window_paused_rooms.discard(room_id)
                self._window_closed_since.pop(room_id, None)
                return False

            return True

        self._window_closed_since.pop(room_id, None)
        return False

    def _time_hhmm(self) -> str:
        """Aktuelle Uhrzeit als HH:MM."""
        return dt_util.now().strftime("%H:%M")

    def _normalize_weekly_schedule(
        self,
        schedule: Any,
    ) -> dict[str, list[dict[str, Any]]]:
        """Weekly schedule normalisieren."""
        base = {
            "monday": [],
            "tuesday": [],
            "wednesday": [],
            "thursday": [],
            "friday": [],
            "saturday": [],
            "sunday": [],
        }

        if not isinstance(schedule, dict):
            return base

        normalized: dict[str, list[dict[str, Any]]] = {}

        for day in base:
            entries = schedule.get(day, [])
            if not isinstance(entries, list):
                normalized[day] = []
                continue

            valid_entries: list[dict[str, Any]] = []

            for entry in entries:
                if not isinstance(entry, dict):
                    continue

                start = str(entry.get("start", "")).strip()
                raw_temperature = entry.get("temperature")
                is_gap = "temperature" in entry and raw_temperature is None
                temperature = self._safe_float(raw_temperature)

                if not start or (temperature is None and not is_gap):
                    continue

                if not self._is_valid_schedule_time(start):
                    continue

                valid_entries.append(
                    {
                        "start": start[:5],
                        "temperature": None if is_gap else float(temperature),
                    }
                )

            valid_entries.sort(key=lambda item: item["start"])
            normalized[day] = valid_entries

        return normalized

    def _is_valid_schedule_time(self, value: str) -> bool:
        """Zeitformat HH:MM prüfen."""
        if len(value) < 5:
            return False

        try:
            hours = int(value[:2])
            minutes = int(value[3:5])
        except (TypeError, ValueError):
            return False

        return (
            len(value[:5]) == 5
            and value[2] == ":"
            and 0 <= hours <= 23
            and 0 <= minutes <= 59
        )

    def _active_schedule_profile(self) -> str:
        """ID des aktiven Zeitplan-Profils (unbekannt → Standard)."""
        active = str(
            self.config.get(CONF_ACTIVE_SCHEDULE_PROFILE, DEFAULT_SCHEDULE_PROFILE_ID)
            or DEFAULT_SCHEDULE_PROFILE_ID
        )
        profiles = self.config.get(CONF_SCHEDULE_PROFILES)
        if active != DEFAULT_SCHEDULE_PROFILE_ID and (
            not isinstance(profiles, dict) or active not in profiles
        ):
            return DEFAULT_SCHEDULE_PROFILE_ID
        return active

    def _room_active_schedule(self, room: dict[str, Any]) -> Any:
        """Wochenschema des Raums im aktiven Profil.

        Das Standard-Profil liegt aus Kompatibilitätsgründen in
        ``weekly_schedule``, alle anderen in ``weekly_schedules``. Hat ein Raum
        für das aktive Profil kein Schema, gelten seine Tag/Nacht-Temperaturen.
        """
        profile_id = self._active_schedule_profile()
        if profile_id == DEFAULT_SCHEDULE_PROFILE_ID:
            return room.get(CONF_ROOM_WEEKLY_SCHEDULE, DEFAULT_ROOM_WEEKLY_SCHEDULE)
        schedules = room.get(CONF_ROOM_WEEKLY_SCHEDULES)
        if not isinstance(schedules, dict):
            return DEFAULT_ROOM_WEEKLY_SCHEDULE
        return schedules.get(profile_id, DEFAULT_ROOM_WEEKLY_SCHEDULE)

    def _active_schedule_entry(
        self, room: dict[str, Any]
    ) -> tuple[str, str, float | None] | None:
        """Gerade gültigen Wochenplan-Eintrag liefern: (Tag, Start, Temperatur).

        Temperatur None = Lücke (Standard Tag/Nacht gilt). None, wenn heute
        noch kein Eintrag begonnen hat.
        """
        schedule = self._normalize_weekly_schedule(self._room_active_schedule(room))

        day_key = dt_util.now().strftime("%A").lower()
        entries = schedule.get(day_key, [])
        now_hhmm = self._time_hhmm()
        active: tuple[str, str, float | None] | None = None

        for entry in entries:
            start = str(entry.get("start", ""))[:5]
            if start > now_hhmm:
                break
            temperature = self._safe_float(entry.get("temperature"))
            active = (day_key, start, None if temperature is None else float(temperature))

        return active

    def _scheduled_target_for_room(self, room: dict[str, Any]) -> float | None:
        """Zieltemperatur aus dem Wochenplan des aktiven Profils lesen.

        None, wenn gerade kein Plan-Eintrag gilt (keiner begonnen oder Lücke).
        """
        entry = self._active_schedule_entry(room)
        return entry[2] if entry is not None else None

    def _target_period_key(self, room: dict[str, Any]) -> tuple[Any, ...]:
        """Kennung des aktuell gültigen Sollwert-Abschnitts eines Raums.

        Ändert sich die Kennung (neuer Wochenplan-Block, Tag/Nacht-Wechsel,
        Profilwechsel, Urlaub/Abwesend), endet eine manuelle Übersteuerung.
        """
        if bool(self.config.get(CONF_VACATION_ENABLED, DEFAULT_VACATION_ENABLED)):
            return ("vacation",)
        if self._is_room_away_active(room):
            return ("away",)
        profile_id = self._active_schedule_profile()
        entry = self._active_schedule_entry(room)
        if entry is not None and entry[2] is not None:
            return ("schedule", profile_id, entry[0], entry[1])
        # Tag/Nacht-Grenze zählt auch ohne Nachtabsenkung als Wechsel, sonst
        # bliebe eine manuelle Temperatur bei konstantem Sollwert für immer.
        return ("base", profile_id, "night" if self._is_night_for_room(room) else "day")

    # --- Manuelle Bedienung am Thermostat ---------------------------------

    def _manual_override_enabled(self) -> bool:
        return bool(
            self.config.get(CONF_MANUAL_OVERRIDE_ENABLED, DEFAULT_MANUAL_OVERRIDE_ENABLED)
        )

    def _valve_offset(self, room: dict[str, Any], entity_id: str) -> float:
        """Gesamt-Offset eines Ventils: Raum-Kalibrierung plus eigener Ventil-Offset."""
        offset = self._safe_float(
            room.get(CONF_ROOM_THERMOSTAT_OFFSET, DEFAULT_ROOM_THERMOSTAT_OFFSET)
        ) or 0.0
        valve_offsets = room.get(CONF_ROOM_VALVE_OFFSETS)
        if isinstance(valve_offsets, dict):
            offset += self._safe_float(valve_offsets.get(entity_id)) or 0.0
        return offset

    def _manual_override_duration(self) -> float | None:
        """Feste Dauer einer Handverstellung in Sekunden, None = bis zum nächsten Wechsel."""
        mode = self.config.get(CONF_MANUAL_OVERRIDE_MODE, DEFAULT_MANUAL_OVERRIDE_MODE)
        if mode != MANUAL_OVERRIDE_MODE_DURATION:
            return None
        minutes = self._safe_float(
            self.config.get(CONF_MANUAL_OVERRIDE_DURATION, DEFAULT_MANUAL_OVERRIDE_DURATION)
        )
        if minutes is None or minutes <= 0:
            minutes = float(DEFAULT_MANUAL_OVERRIDE_DURATION)
        return minutes * 60.0

    def _main_outputs(self) -> set[str]:
        """Hauptthermostat und Heizkreis-Thermostate (keine Raumgeräte)."""
        outputs: set[str] = set()
        main = self._as_entity_id(self.config.get(CONF_MAIN_THERMOSTAT))
        if main:
            outputs.add(main)
        circuits = self.config.get(CONF_CIRCUITS, {})
        if isinstance(circuits, dict):
            for circuit in circuits.values():
                if isinstance(circuit, dict):
                    ct = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_THERMOSTAT))
                    if ct:
                        outputs.add(ct)
        return outputs

    def _manual_entities_for_room(self, room: dict[str, Any]) -> list[str]:
        """Geräte eines Raums, an denen von Hand die Temperatur verstellt werden kann."""
        main_outputs = self._main_outputs()
        entities = [t for t in self._room_thermostats(room) if t not in main_outputs]
        climate_entity = self._as_entity_id(room.get(CONF_ROOM_CLIMATE_ENTITY, ""))
        if (
            climate_entity
            and room.get(CONF_ROOM_USE_CLIMATE, False)
            and not room.get(CONF_ROOM_CLIMATE_HEAT_BOOST, DEFAULT_ROOM_CLIMATE_HEAT_BOOST)
            and climate_entity not in entities
        ):
            entities.append(climate_entity)
        return entities

    def _note_manual_room_change(
        self, entity_id: str, old_target: float | None, new_target: float | None
    ) -> None:
        """Von Hand am Thermostat/an der Klima eingestellte Temperatur übernehmen.

        Erkannt wird eine Änderung, wenn das Gerät vorher den zuletzt von uns
        gesendeten Wert hatte, jetzt davon abweicht und wir nicht gerade erst
        gesendet haben. Der neue Wert (ohne Thermostat-Offset) gilt als
        Zieltemperatur des Raums bis zum nächsten Wechsel (Zeitplan, Tag/Nacht).
        Fällt das Gerät auf seine Mindesttemperatur (aus/Fensterfunktion), ist
        das keine Übersteuerung.
        """
        if not self._manual_override_enabled() or self._is_cooling_active():
            return
        if old_target is None or new_target is None:
            return
        if abs(old_target - new_target) < RECONCILE_TOLERANCE:
            return
        desired = self._desired_targets.get(entity_id)
        if desired is None or abs(old_target - desired) > RECONCILE_TOLERANCE:
            return
        if abs(new_target - desired) <= RECONCILE_TOLERANCE:
            return
        now_ts = dt_util.now().timestamp()
        if now_ts - self._last_command_sent_at.get(entity_id, 0.0) <= MANUAL_CHANGE_COMMAND_GRACE:
            return
        if new_target <= self._thermostat_min_temp(entity_id) + 0.01:
            return

        for room_id, room in self._active_rooms().items():
            if entity_id not in self._manual_entities_for_room(room):
                continue
            if room_id in self._window_paused_rooms:
                return
            offset = 0.0
            if entity_id in self._room_thermostats(room):
                offset = self._valve_offset(room, entity_id)
            target = min(30.0, max(5.0, new_target - offset))
            self._manual_overrides[room_id] = {
                "target": target,
                "period": self._target_period_key(room),
                "since": now_ts,
                "entity_id": entity_id,
            }
            duration = self._manual_override_duration()
            _LOGGER.info(
                "Raum %s: am Gerät %s von Hand auf %.1f °C gestellt – gilt %s",
                room.get("label", room_id),
                entity_id,
                target,
                f"{duration / 60:.0f} min" if duration else "bis zum nächsten Wechsel",
            )
            return

    def _apply_manual_override(
        self, room_id: str, room: dict[str, Any], target: float
    ) -> float:
        """Zieltemperatur durch eine laufende manuelle Übersteuerung ersetzen."""
        override = self._manual_overrides.get(room_id)
        if override is None:
            return target
        duration = self._manual_override_duration()
        period = self._target_period_key(room)
        if duration is not None:
            # Feste Dauer überdauert Zeitplan- und Tag/Nacht-Wechsel, aber nicht
            # das Ein- oder Ausschalten von Urlaub bzw. Nicht-Zuhause.
            special = ("vacation", "away")
            mode_changed = override["period"][0] != period[0] and (
                override["period"][0] in special or period[0] in special
            )
            expired = mode_changed or (
                dt_util.now().timestamp() >= float(override["since"]) + duration
            )
        else:
            expired = override["period"] != period
        if not self._manual_override_enabled() or expired:
            self._manual_overrides.pop(room_id, None)
            _LOGGER.info(
                "Raum %s: manuelle Temperatur beendet, Automatik übernimmt wieder",
                room.get("label", room_id),
            )
            return target
        return float(override["target"])

    def clear_manual_override(
        self, room_id: str | None = None, evaluate: bool = True
    ) -> None:
        """Manuelle Übersteuerung beenden (ein Raum oder alle)."""
        if room_id:
            self._manual_overrides.pop(room_id, None)
        else:
            self._manual_overrides.clear()
        if evaluate and self._enabled:
            self._evaluate()

    def _automatic_targets_of_manual_rooms(self) -> dict[str, float]:
        """Automatik-Sollwert der Räume, die gerade von Hand verstellt sind."""
        targets: dict[str, float] = {}
        for room_id, room in self._active_rooms().items():
            if room_id not in self._manual_overrides:
                continue
            try:
                targets[room_id] = float(self._effective_target_for_room(room))
            except (TypeError, ValueError):
                continue
        return targets

    def _end_manual_overrides_on_target_change(
        self, previous_targets: dict[str, float]
    ) -> None:
        """Handverstellung beenden, wenn in der Integration die gerade gültige
        Raumtemperatur geändert wurde (Panel, Raum-Entität, Dienst).

        Andere Änderungen (Name, Sensoren, Modus …) lassen sie bestehen.
        """
        rooms = self._active_rooms()
        for room_id, previous in previous_targets.items():
            room = rooms.get(room_id)
            if room is None or room_id not in self._manual_overrides:
                continue
            try:
                current = float(self._effective_target_for_room(room))
            except (TypeError, ValueError):
                continue
            if abs(current - previous) < 0.01:
                continue
            self._manual_overrides.pop(room_id, None)
            _LOGGER.info(
                "Raum %s: Temperatur in der Integration auf %.1f °C geändert – "
                "Handverstellung beendet",
                room.get("label", room_id),
                current,
            )

    def _is_night_for_room(self, room: dict[str, Any]) -> bool:
        """Raumbezogene Tag-/Nacht-Zeit prüfen."""
        now = self._time_hhmm()

        room_night_start = str(
            room.get(
                CONF_ROOM_NIGHT_START,
                self.config.get(CONF_NIGHT_START, DEFAULT_NIGHT_START),
            )
        )[:5]

        room_day_start = str(
            room.get(
                CONF_ROOM_DAY_START,
                self.config.get(CONF_MORNING_BOOST_START, DEFAULT_MORNING_BOOST_START),
            )
        )[:5]

        if room_night_start > room_day_start:
            return now >= room_night_start or now < room_day_start

        return room_night_start <= now < room_day_start

    def _cool_target_for_room(self, room: dict[str, Any]) -> float:
        """Kühlziel nach Tageszeit: nachts (Nacht-Start bis Tag-Start) das Nacht-Kühlziel."""
        if self._is_night_for_room(room):
            value = self._safe_float(
                room.get(CONF_ROOM_COOL_TARGET_NIGHT, DEFAULT_ROOM_COOL_TARGET_NIGHT)
            )
            if value is not None:
                return value
            return float(DEFAULT_ROOM_COOL_TARGET_NIGHT)
        value = self._safe_float(
            room.get(CONF_ROOM_COOL_TARGET_DAY, DEFAULT_ROOM_COOL_TARGET_DAY)
        )
        return value if value is not None else float(DEFAULT_ROOM_COOL_TARGET_DAY)

    def _base_target_for_room(self, room: dict[str, Any]) -> float:
        """Normale Tag-/Nacht-Solltemperatur."""
        night_setback_enabled = bool(room.get(CONF_ROOM_NIGHT_SETBACK_ENABLED, True))
        if night_setback_enabled and self._is_night_for_room(room):
            return float(room.get(CONF_ROOM_TARGET_NIGHT, DEFAULT_TARGET_NIGHT))
        return float(room.get(CONF_ROOM_TARGET_DAY, DEFAULT_TARGET_DAY))

    def _is_room_away_active(self, room: dict[str, Any]) -> bool:
        """Away aktiv, wenn global ODER für diesen Raum einzeln aktiviert."""
        if bool(self.config.get(CONF_AWAY_ENABLED, DEFAULT_AWAY_ENABLED)):
            return True
        return bool(room.get(CONF_ROOM_AWAY_ENABLED, DEFAULT_ROOM_AWAY_ENABLED))

    def get_room_status(self, room_id: str) -> dict[str, Any]:
        """Aktuellen Raumstatus für Entities (z.B. sensor.py) liefern."""
        room = self.config.get(CONF_ROOMS, {}).get(room_id)
        if not isinstance(room, dict):
            return {
                "state": ROOM_STATE_IDLE,
                "target_temperature": None,
                "current_temperature": None,
                "heating_mode": None,
                "enabled": False,
                "away_active": False,
            }

        enabled = bool(room.get(CONF_ROOM_ENABLED, True))
        last_state = self._last_room_states.get(room_id, {})
        current_status = last_state.get(
            "state", self._room_state.get(room_id, ROOM_STATE_IDLE)
        )

        if not enabled:
            reason = "disabled"
        elif room_id in self._room_sensor_fault:
            reason = "sensor_fault"
        elif last_state.get("pause_active"):
            reason = "window_pause"
        elif last_state.get("outdoor_cutoff_active"):
            reason = (
                "minimum_temperature_heating"
                if current_status == ROOM_STATE_HEATING
                else "outdoor_cutoff"
            )
        elif current_status == ROOM_STATE_HEATING:
            reason = "heating"
        elif current_status == ROOM_STATE_RESIDUAL_HOLD:
            reason = "residual_hold"
        else:
            reason = "normal_idle"

        return {
            "state": current_status if enabled else "off",
            "control_reason": reason,
            "target_temperature": last_state.get("target"),
            "control_target_temperature": last_state.get("control_target"),
            "current_temperature": last_state.get("actual"),
            "heating_mode": self._get_room_heating_mode(room),
            "enabled": enabled,
            "away_active": self._is_room_away_active(room),
            "outdoor_cutoff_active": last_state.get("outdoor_cutoff_active", False),
            "outdoor_minimum_active": last_state.get("outdoor_minimum_active", False),
            "sensor_fault": room_id in self._room_sensor_fault,
            "manual_override": self._manual_override_status(room_id),
        }

    def _manual_override_status(self, room_id: str) -> dict[str, Any] | None:
        override = self._manual_overrides.get(room_id)
        if override is None:
            return None
        duration = self._manual_override_duration()
        return {
            "target": override["target"],
            "since": override["since"],
            "until": float(override["since"]) + duration if duration else None,
            "entity_id": override.get("entity_id"),
        }

    def get_panel_room_status(self) -> dict[str, dict[str, Any]]:
        """Kompakter Live-Status aller Räume für die Kacheln im Panel."""
        rooms = self.config.get(CONF_ROOMS, {})
        if not isinstance(rooms, dict):
            return {}

        cooling_active = self._is_cooling_active()
        result: dict[str, dict[str, Any]] = {}
        for room_id, room in rooms.items():
            if not isinstance(room, dict):
                continue
            status = self.get_room_status(room_id)
            # Kühlen läuft nur über eine Klimaanlage, sonst gilt der Heiz-Sollwert.
            cooling = cooling_active and bool(
                self._as_entity_id(room.get(CONF_ROOM_CLIMATE_ENTITY, ""))
            )
            if cooling:
                target = self._cool_target_for_room(room)
            else:
                target = status.get("control_target_temperature")
                if target is None:
                    target = self._effective_target_for_room(room)
            result[room_id] = {
                "state": status.get("state"),
                "reason": status.get("control_reason"),
                "target": target,
                "cooling": cooling,
                "cooling_active": cooling_active,
                "away_active": status.get("away_active"),
                "outdoor_cutoff_active": status.get("outdoor_cutoff_active"),
                "outdoor_minimum_active": status.get("outdoor_minimum_active"),
                "manual_override": status.get("manual_override"),
            }
        return result

    def get_room_setpoint_key(self, room_id: str) -> str | None:
        """Config-Key, den ein manuell gesetzter Sollwert gerade ändern soll.

        Rückgabe: ``away_temperature``, ``target_night`` oder ``target_day``.
        ``None`` wenn der Sollwert aktuell nicht über den Raum veränderbar ist
        (Urlaubsmodus oder aktiver Wochenplan-Eintrag).
        """
        room = self.config.get(CONF_ROOMS, {}).get(room_id)
        if not isinstance(room, dict):
            return None
        if bool(self.config.get(CONF_VACATION_ENABLED, DEFAULT_VACATION_ENABLED)):
            return None
        if self._is_room_away_active(room):
            return CONF_ROOM_AWAY_TEMPERATURE
        if self._scheduled_target_for_room(room) is not None:
            return None
        if bool(room.get(CONF_ROOM_NIGHT_SETBACK_ENABLED, True)) and self._is_night_for_room(room):
            return CONF_ROOM_TARGET_NIGHT
        return CONF_ROOM_TARGET_DAY

    def _effective_target_for_room(self, room: dict[str, Any]) -> float:
        """Ermittelt die gültige Zieltemperatur."""
        vacation_enabled = bool(
            self.config.get(CONF_VACATION_ENABLED, DEFAULT_VACATION_ENABLED)
        )
        away_enabled = self._is_room_away_active(room)

        if vacation_enabled:
            vacation_temp = self._safe_float(
                self.config.get(
                    CONF_VACATION_TEMPERATURE,
                    DEFAULT_VACATION_TEMPERATURE,
                )
            )
            return (
                vacation_temp
                if vacation_temp is not None
                else float(DEFAULT_VACATION_TEMPERATURE)
            )

        if away_enabled:
            away_temp = self._safe_float(
                room.get(
                    CONF_ROOM_AWAY_TEMPERATURE,
                    DEFAULT_ROOM_AWAY_TEMPERATURE,
                )
            )
            return (
                away_temp
                if away_temp is not None
                else float(DEFAULT_ROOM_AWAY_TEMPERATURE)
            )

        scheduled_target = self._scheduled_target_for_room(room)
        if scheduled_target is not None:
            return scheduled_target

        return self._base_target_for_room(room)

    def _thermostat_min_temp(self, entity_id: str) -> float:
        """Minimale Solltemperatur eines Thermostats lesen."""
        state = self.hass.states.get(entity_id)
        if state:
            min_temp = self._safe_float(state.attributes.get("min_temp"))
            if min_temp is not None:
                return min_temp
        return 5.0

    def _main_idle_target(self, entity_id: str, configured: Any) -> float:
        """Sollwert des Hauptthermostats/Heizkreises ohne Wärmebedarf.

        Ist eine Leerlauf-Temperatur eingestellt, gilt diese (begrenzt auf den
        vom Gerät gemeldeten Bereich, sonst lehnt Home Assistant den Befehl ab).
        Ohne Einstellung: Mindesttemperatur des Geräts.
        """
        idle = self._safe_float(configured)
        if idle is None:
            return self._thermostat_min_temp(entity_id)
        state = self.hass.states.get(entity_id)
        if state:
            min_temp = self._safe_float(state.attributes.get("min_temp"))
            max_temp = self._safe_float(state.attributes.get("max_temp"))
            if min_temp is not None:
                idle = max(idle, min_temp)
            if max_temp is not None:
                idle = min(idle, max_temp)
        return idle

    def _climate_max_temp(self, entity_id: str) -> float:
        """Maximale Solltemperatur einer Klimaanlage lesen."""
        state = self.hass.states.get(entity_id)
        if state:
            max_temp = self._safe_float(state.attributes.get("max_temp"))
            if max_temp is not None:
                return max_temp
        return 30.0

    def _room_needs_heat(
        self,
        room: dict[str, Any],
        rstate: dict[str, Any],
        include_residual: bool = False,
    ) -> bool:
        """Fordert der Raum Wärme vom Hauptthermostat/Heizkreis an?

        Räume mit Sensor: Zustandsmaschine. Räume ohne Sensor regeln über das
        Ventil selbst (Zustand bleibt idle); heizt das Ventil, braucht der Raum
        trotzdem Wärme vom Heizkreis.
        """
        # Heizt der Raum über die Klimaanlage, bleiben seine Ventile zu: Er nimmt
        # dem Heizkreis keine Wärme ab und fordert deshalb auch keine an.
        if self._as_entity_id(room.get(CONF_ROOM_CLIMATE_ENTITY, "")) and room.get(
            CONF_ROOM_USE_CLIMATE, False
        ):
            return False
        states = (ROOM_STATE_HEATING, ROOM_STATE_RESIDUAL_HOLD) if include_residual else (ROOM_STATE_HEATING,)
        if rstate.get("state") in states:
            return True
        if (
            self._as_entity_id(room.get(CONF_ROOM_SENSOR))
            or rstate.get("pause_active")
            or rstate.get("outdoor_cutoff_active")
        ):
            return False
        for thermostat in self._room_thermostats(room):
            thermostat_state = self.hass.states.get(thermostat)
            if thermostat_state and thermostat_state.attributes.get("hvac_action") == "heating":
                return True
        return False

    def _main_heating_target(
        self,
        entity_id: str,
        sensor_id: str | None,
        boost_delta: float,
        fallback_target: float,
    ) -> float:
        """Sollwert des Hauptthermostats bei Wärmebedarf.

        Das Thermostat regelt nach seiner eigenen Temperatur (z. B. 22 °C im
        Wohnzimmer), ein separater Hauptsensor kann davon abweichen. Daher gilt
        die höhere beider Messungen als Basis, plus mindestens
        ``MIN_MAIN_BOOST_DELTA``, damit es sicher einschaltet.
        """
        readings: list[float] = []
        sensor_temp = self._get_state_float(sensor_id) if sensor_id else None
        if sensor_temp is not None:
            readings.append(sensor_temp)
        state = self.hass.states.get(entity_id)
        if state:
            own_temp = self._safe_float(state.attributes.get("current_temperature"))
            if own_temp is not None:
                readings.append(own_temp)
        base = max(readings) if readings else fallback_target
        target = base + max(boost_delta, MIN_MAIN_BOOST_DELTA)
        return min(target, self._climate_max_temp(entity_id))

    # --- Wärmepumpen-Modus ------------------------------------------------

    def _control_heat_pump(
        self,
        rooms: dict[str, dict[str, Any]],
        global_room_states: dict[str, dict[str, Any]],
    ) -> None:
        """Heizkurve der Wärmepumpe je nach Raumbedarf verschieben.

        Die Wärmepumpe wird nie aus- oder eingeschaltet. Brauchen mindestens
        „heat_pump_min_rooms“ Räume Wärme, gilt die Verschiebung bei Bedarf,
        sonst die ohne Bedarf. Zwischen zwei Änderungen liegt mindestens
        „heat_pump_interval“, damit die Wärmepumpe ruhig durchläuft.
        """
        entity_id = self._as_entity_id(self.config.get(CONF_HEAT_PUMP_OFFSET_ENTITY))
        demand_rooms = sum(
            1
            for rid, rs in global_room_states.items()
            if self._room_needs_heat(rooms[rid], rs)
        )
        min_rooms = self._safe_float(
            self.config.get(CONF_HEAT_PUMP_MIN_ROOMS, DEFAULT_HEAT_PUMP_MIN_ROOMS)
        )
        min_rooms = max(1, int(min_rooms if min_rooms is not None else DEFAULT_HEAT_PUMP_MIN_ROOMS))
        demand = demand_rooms >= min_rooms

        key, default = (
            (CONF_HEAT_PUMP_OFFSET_DEMAND, DEFAULT_HEAT_PUMP_OFFSET_DEMAND)
            if demand
            else (CONF_HEAT_PUMP_OFFSET_IDLE, DEFAULT_HEAT_PUMP_OFFSET_IDLE)
        )
        wanted = self._safe_float(self.config.get(key, default))
        if wanted is None:
            wanted = float(default)

        interval = self._safe_float(
            self.config.get(CONF_HEAT_PUMP_INTERVAL, DEFAULT_HEAT_PUMP_INTERVAL)
        )
        interval_s = max(0.0, interval if interval is not None else DEFAULT_HEAT_PUMP_INTERVAL) * 60.0

        # Geänderte Einstellungen gelten sofort, ohne die Wartezeit abzuwarten.
        config_sig = tuple(
            self.config.get(k)
            for k in (
                CONF_HEAT_PUMP_OFFSET_ENTITY,
                CONF_HEAT_PUMP_OFFSET_IDLE,
                CONF_HEAT_PUMP_OFFSET_DEMAND,
                CONF_HEAT_PUMP_MIN_ROOMS,
                CONF_HEAT_PUMP_INTERVAL,
            )
        )
        if config_sig != self._heat_pump_config_sig:
            self._heat_pump_config_sig = config_sig
            self._heat_pump_changed_at = None

        status: dict[str, Any] = {
            "entity_id": entity_id or None,
            "demand": demand,
            "demand_rooms": demand_rooms,
            "total_rooms": len(global_room_states),
            "min_rooms": min_rooms,
            "wanted": wanted,
            "current": None,
            "next_change_at": None,
            "available": False,
        }
        self._heat_pump_status = status

        if not entity_id or entity_id.split(".", 1)[0] not in HEAT_PUMP_OFFSET_DOMAINS:
            return
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        status["available"] = True

        attrs = state.attributes or {}
        low = self._safe_float(attrs.get("min"))
        high = self._safe_float(attrs.get("max"))
        step = self._safe_float(attrs.get("step"))
        if step and step > 0:
            wanted = round(round(wanted / step) * step, 4)
        if low is not None:
            wanted = max(low, wanted)
        if high is not None:
            wanted = min(high, wanted)
        status["wanted"] = wanted

        current = self._safe_float(state.state)
        status["current"] = current
        if current is not None and abs(current - wanted) < 0.01:
            return

        now_ts = dt_util.now().timestamp()
        if self._heat_pump_changed_at is not None:
            next_at = self._heat_pump_changed_at + interval_s
            if now_ts < next_at:
                status["next_change_at"] = next_at
                return

        self._heat_pump_changed_at = now_ts
        self._desired_targets[entity_id] = wanted
        _LOGGER.info(
            "Wärmepumpe: Heizkurve %s auf %s (Räume mit Bedarf: %s)",
            entity_id,
            wanted,
            demand_rooms,
        )
        self.hass.async_create_task(
            self.hass.services.async_call(
                entity_id.split(".", 1)[0],
                "set_value",
                {"entity_id": entity_id, "value": wanted},
                blocking=True,
            )
        )

    def _restore_heat_pump_idle(self) -> None:
        """Beim Abschalten der Steuerung die Heizkurve auf „ohne Bedarf“ zurückstellen."""
        if self.config.get(CONF_MAIN_CONTROL_TYPE) != CONTROL_TYPE_HEAT_PUMP:
            return
        entity_id = self._as_entity_id(self.config.get(CONF_HEAT_PUMP_OFFSET_ENTITY))
        if not entity_id or entity_id.split(".", 1)[0] not in HEAT_PUMP_OFFSET_DOMAINS:
            return
        idle = self._safe_float(
            self.config.get(CONF_HEAT_PUMP_OFFSET_IDLE, DEFAULT_HEAT_PUMP_OFFSET_IDLE)
        )
        self.hass.async_create_task(
            self.hass.services.async_call(
                entity_id.split(".", 1)[0],
                "set_value",
                {
                    "entity_id": entity_id,
                    "value": idle if idle is not None else DEFAULT_HEAT_PUMP_OFFSET_IDLE,
                },
                blocking=True,
            )
        )
        self._heat_pump_changed_at = None
        self._heat_pump_status = None

    def get_heat_pump_status(self) -> dict[str, Any] | None:
        """Status des Wärmepumpen-Modus für das Panel (None = nicht aktiv)."""
        return dict(self._heat_pump_status) if self._heat_pump_status else None

    def _resend_if_main_target_lost(self, entity_id: str) -> None:
        """Sollwert des Hauptthermostats erneut senden, wenn das Gerät ihn verloren hat.

        Das Hauptthermostat gehört der Integration. Weicht sein gemeldeter
        Sollwert vom zuletzt gesendeten ab (eigenes Zeitprogramm, Verstellen
        am Gerät), wird der Befehl frühestens nach ``MAIN_RESEND_INTERVAL``
        wiederholt.
        """
        desired = self._desired_targets.get(entity_id)
        state = self.hass.states.get(entity_id)
        if desired is None or state is None:
            return
        observed = self._safe_float(state.attributes.get("temperature"))
        if observed is None or abs(observed - desired) < RECONCILE_TOLERANCE:
            return
        last_sent = self._last_command_sent_at.get(entity_id, 0.0)
        if dt_util.now().timestamp() - last_sent < MAIN_RESEND_INTERVAL:
            return
        self._desired_targets.pop(entity_id, None)

    def _thermostat_target_step(self, entity_id: str) -> float:
        """Schrittweite des Thermostats lesen, fallback 0.5°C."""
        state = self.hass.states.get(entity_id)
        if state:
            step = self._safe_float(state.attributes.get("target_temp_step"))
            if step is not None and step > 0:
                return step
        return 0.5

    def _round_to_step(self, value: float, step: float) -> float:
        """Zieltemperatur auf Schrittweite runden."""
        if step <= 0:
            return round(value, 1)
        return round(round(value / step) * step, 2)

    def _get_room_control_profile(self, room: dict[str, Any]) -> str:
        """Raum-Regelprofil lesen."""
        profile = str(
            room.get(CONF_ROOM_CONTROL_PROFILE, DEFAULT_ROOM_CONTROL_PROFILE)
        ).strip().lower()

        if profile == CONTROL_PROFILE_SELF_REGULATING:
            return CONTROL_PROFILE_SELF_REGULATING

        return CONTROL_PROFILE_STANDARD

    def _is_self_regulating_room(self, room: dict[str, Any]) -> bool:
        """Prüfen, ob der Raum ein selbst regelndes Thermostat nutzt."""
        return self._get_room_control_profile(room) == CONTROL_PROFILE_SELF_REGULATING

    def _get_min_command_interval_for_room(self, room: dict[str, Any]) -> float:
        """Mindestabstand zwischen Befehlen je nach Raumprofil."""
        if self._is_self_regulating_room(room):
            return 120.0
        return 0.0

    def _should_force_send_for_self_regulating(
        self,
        thermostat: str,
        desired: float,
    ) -> bool:
        """Prüfen, ob ein selbst regelndes Thermostat trotz Drosselung sofort
        aktualisiert werden soll, weil sich der berechnete Zielwert geändert hat.
        """
        # Wenn ein anderer Pfad (z.B. Haupt-Thermostat-Logik) denselben Thermostat
        # zwischenzeitlich auf einen anderen Wert gesetzt hat, sofort korrigieren.
        last_sent = self._desired_targets.get(thermostat)
        if last_sent is not None and abs(last_sent - desired) >= 0.5:
            self._last_computed_targets[thermostat] = desired
            return True

        previous_computed = self._last_computed_targets.get(thermostat)

        if previous_computed is None:
            self._last_computed_targets[thermostat] = desired
            return True

        if abs(previous_computed - desired) >= 0.5:
            self._last_computed_targets[thermostat] = desired
            return True

        return False

    def _set_temp_if_needed(
        self,
        entity_id: str,
        temp: float,
        min_interval: float = 0.0,
    ) -> None:
        """Nur schreiben, wenn sich der gewünschte Smartdome-Zielwert geändert hat.

        Optional mit Mindestabstand für selbst regelnde Thermostate.
        """
        step = self._thermostat_target_step(entity_id)
        desired = self._round_to_step(float(temp), step)
        previous = self._desired_targets.get(entity_id)

        if previous is not None and abs(previous - desired) < 0.01:
            return

        now_ts = dt_util.now().timestamp()
        last_sent = self._last_command_sent_at.get(entity_id, 0.0)

        if min_interval > 0 and (now_ts - last_sent) < min_interval:
            return

        self._desired_targets[entity_id] = desired
        self._last_command_sent_at[entity_id] = now_ts

        self.hass.async_create_task(
            self.hass.services.async_call(
                CLIMATE_DOMAIN,
                "set_temperature",
                {
                    "entity_id": entity_id,
                    ATTR_TEMPERATURE: desired,
                },
                blocking=True,
            )
        )

    # --- Sollwert-Abgleich (opt-in pro Raum) ------------------------------

    def _reconcile_enabled(self, room: dict[str, Any]) -> bool:
        return bool(
            room.get(
                CONF_ROOM_TARGET_RECONCILE_ENABLED,
                DEFAULT_ROOM_TARGET_RECONCILE_ENABLED,
            )
        )

    def _note_possible_manual_change(
        self, entity_id: str, old_target: float, new_target: float
    ) -> None:
        """Manuelle Änderung am Ventil erkennen und respektieren.

        Ein Ventil, das zuvor unseren Wert hatte und nun mindestens 0,5 °C
        davon abweicht (ohne dass wir kürzlich gesendet haben), wird bis zur
        nächsten Änderung unseres Sollwerts nicht überschrieben.
        """
        desired = self._desired_targets.get(entity_id)
        if desired is None:
            return
        now_ts = dt_util.now().timestamp()
        if abs(old_target - new_target) < RECONCILE_TOLERANCE:
            return
        if abs(old_target - desired) > RECONCILE_TOLERANCE:
            return
        if abs(new_target - desired) <= RECONCILE_TOLERANCE:
            return
        if now_ts - self._last_command_sent_at.get(entity_id, 0.0) <= 120:
            return
        tracker = self._reconcile.setdefault(entity_id, {})
        tracker.update(
            {"desired": desired, "attempts": 0, "last": now_ts, "hold": True}
        )
        _LOGGER.debug(
            "Manuelle Änderung an %s erkannt (%.1f → %.1f), kein Abgleich bis zur nächsten Änderung",
            entity_id,
            old_target,
            new_target,
        )

    def _reconcile_thermostat_target(self, entity_id: str) -> None:
        """Prüfen, ob das Thermostat den gesendeten Sollwert übernommen hat.

        Begrenzt: höchstens ``RECONCILE_MAX_ATTEMPTS`` Wiederholungen mit
        Mindestabstand. Übernimmt das Gerät den Wert danach weiterhin nicht
        (z. B. Maximalwert 28 °C), gilt es als begrenzend und wird bis zur
        nächsten Änderung des Sollwerts in Ruhe gelassen – ohne Warnungen.
        """
        desired = self._desired_targets.get(entity_id)
        state = self.hass.states.get(entity_id)
        if desired is None or state is None:
            return
        observed = self._safe_float(state.attributes.get("temperature"))
        if observed is None:
            return

        tracker = self._reconcile.get(entity_id)
        if tracker is None or abs(float(tracker.get("desired", -999.0)) - desired) > 0.01:
            tracker = {"desired": desired, "attempts": 0, "last": 0.0}
            self._reconcile[entity_id] = tracker

        if abs(observed - desired) < RECONCILE_TOLERANCE:
            tracker.update({"attempts": 0, "hold": False, "limited": False})
            return
        if tracker.get("hold") or tracker.get("limited"):
            return

        now_ts = dt_util.now().timestamp()
        if now_ts - self._last_command_sent_at.get(entity_id, 0.0) < RECONCILE_RETRY_INTERVAL:
            return
        if tracker["attempts"] >= RECONCILE_MAX_ATTEMPTS:
            tracker["limited"] = True
            _LOGGER.info(
                "%s übernimmt Sollwert %.1f °C nicht (steht auf %.1f °C) – "
                "gilt als begrenzt, kein weiterer Abgleich bis zur nächsten Änderung",
                entity_id,
                desired,
                observed,
            )
            return

        tracker["attempts"] += 1
        tracker["last"] = now_ts
        self._last_command_sent_at[entity_id] = now_ts
        _LOGGER.debug(
            "Sollwert-Abgleich %s: gesendet %.1f °C, Gerät %.1f °C (Versuch %d)",
            entity_id,
            desired,
            observed,
            tracker["attempts"],
        )
        self.hass.async_create_task(
            self.hass.services.async_call(
                CLIMATE_DOMAIN,
                "set_temperature",
                {"entity_id": entity_id, ATTR_TEMPERATURE: desired},
                blocking=True,
            )
        )

    def _turn_switch_if_needed(self, entity_id: str, turn_on: bool) -> None:
        """Switch ein- oder ausschalten, aber nur wenn sich der Zustand ändert."""
        last = self._desired_targets.get(entity_id)
        desired = 1.0 if turn_on else 0.0
        if last is not None and abs(last - desired) < 0.01:
            return
        self._desired_targets[entity_id] = desired
        self.hass.async_create_task(
            self.hass.services.async_call(
                SWITCH_DOMAIN,
                "turn_on" if turn_on else "turn_off",
                {"entity_id": entity_id},
                blocking=True,
            )
        )

    def _set_room_switch_if_needed(
        self,
        room: dict[str, Any],
        entity_id: str,
        turn_on: bool,
        force: bool = False,
    ) -> None:
        """Schalter-Aktor eines Raums schalten.

        Es wird nur geschaltet, wenn der aktuelle Zustand abweicht. Mindest-
        Laufzeit und Mindest-Pause schützen Relais und Stellantriebe vor
        häufigem Takten; force=True (z.B. Fensterpause) umgeht diese Sperre.
        """
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return

        is_on = state.state == "on"
        if is_on == turn_on:
            self._switch_command_sent_at.pop(entity_id, None)
            return

        now_ts = dt_util.now().timestamp()

        if not force:
            if is_on:
                min_minutes = self._safe_float(
                    room.get(CONF_ROOM_SWITCH_MIN_ON, DEFAULT_ROOM_SWITCH_MIN_ON)
                )
            else:
                min_minutes = self._safe_float(
                    room.get(CONF_ROOM_SWITCH_MIN_OFF, DEFAULT_ROOM_SWITCH_MIN_OFF)
                )
            min_seconds = max(0.0, (min_minutes or 0.0) * 60.0)
            if now_ts - state.last_changed.timestamp() < min_seconds:
                return

        # Befehl bereits unterwegs → höchstens alle 30 s wiederholen
        pending = self._switch_command_sent_at.get(entity_id)
        if pending is not None and pending[0] == turn_on and now_ts - pending[1] < 30:
            return

        self._switch_command_sent_at[entity_id] = (turn_on, now_ts)
        self.hass.async_create_task(
            self.hass.services.async_call(
                entity_id.split(".", 1)[0],
                "turn_on" if turn_on else "turn_off",
                {"entity_id": entity_id},
                blocking=True,
            )
        )

    def _turn_off_disabled_room_switches(self) -> None:
        """Schalter-Aktoren deaktivierter Räume ausschalten."""
        rooms = self.config.get(CONF_ROOMS, {})
        if not isinstance(rooms, dict):
            return
        for room in rooms.values():
            if isinstance(room, dict) and not room.get(CONF_ROOM_ENABLED, True):
                for actuator in self._room_switch_actuators(room):
                    self._set_room_switch_if_needed(room, actuator, False, force=True)

    def _set_hvac_mode_if_needed(self, entity_id: str, hvac_mode: str) -> str:
        """HVAC-Modus setzen und mit dem tatsächlichen Gerätezustand abgleichen.

        Rückgabe:
        - ``"ok"``: Gerät steht bereits auf dem Modus
        - ``"sent"``: Befehl gesendet (oder kurz zuvor gesendet, Bestätigung ausstehend)
        - ``"held"``: Gerät wurde von Hand umgestellt, wird vorerst respektiert
        - ``"unavailable"``: Gerät nicht erreichbar

        Früher wurde nur gesendet, wenn sich der gewünschte Modus änderte. Wurde
        die Klima von Hand ausgeschaltet oder ging der Befehl verloren, blieb sie
        aus, obwohl der Raum heizen sollte.
        """
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            # Nach dem Wiederverbinden sofort neu senden.
            self._last_hvac_mode.pop(entity_id, None)
            return "unavailable"

        if state.state == hvac_mode:
            self._last_hvac_mode[entity_id] = hvac_mode
            return "ok"

        now_ts = dt_util.now().timestamp()
        if self._last_hvac_mode.get(entity_id) == hvac_mode:
            sent_at = self._hvac_mode_sent_at.get(entity_id, 0.0)
            last_changed = getattr(state, "last_changed", None)
            changed_ts = last_changed.timestamp() if last_changed is not None else 0.0
            if changed_ts > sent_at:
                # Nach unserem Befehl von Hand umgestellt.
                if hvac_mode == "off":
                    # Von Hand eingeschaltet, obwohl aus sein soll: respektieren.
                    return "held"
                if now_ts - changed_ts < CLIMATE_MANUAL_OFF_HOLD:
                    return "held"
            elif now_ts - sent_at < HVAC_RESEND_INTERVAL:
                # Befehl unterwegs, Gerät hat noch nicht reagiert.
                return "sent"

        self._last_hvac_mode[entity_id] = hvac_mode
        self._hvac_mode_sent_at[entity_id] = now_ts
        self.hass.async_create_task(
            self.hass.services.async_call(
                CLIMATE_DOMAIN,
                "set_hvac_mode",
                {"entity_id": entity_id, "hvac_mode": hvac_mode},
                blocking=True,
            )
        )
        return "sent"

    def _climate_heat(self, entity_id: str, target: float) -> None:
        """Klimaanlage auf Heizen mit Sollwert stellen.

        Beim (erneuten) Einschalten wird der Sollwert garantiert mitgesendet.
        Ist sie von Hand ausgeschaltet (Haltezeit) oder nicht erreichbar, wird
        kein Sollwert gesendet, weil manche Geräte dadurch einschalten.
        """
        status = self._set_hvac_mode_if_needed(entity_id, "heat")
        if status == "sent":
            self._desired_targets.pop(entity_id, None)
        if status in ("ok", "sent"):
            self._set_temp_if_needed(entity_id, target)

    def _set_fan_mode_if_needed(self, entity_id: str, fan_mode: str) -> None:
        """Lüftermodus setzen, aber nur wenn er sich geändert hat."""
        if self._last_fan_mode.get(entity_id) == fan_mode:
            return
        self._last_fan_mode[entity_id] = fan_mode
        self.hass.async_create_task(
            self.hass.services.async_call(
                CLIMATE_DOMAIN,
                "set_fan_mode",
                {"entity_id": entity_id, "fan_mode": fan_mode},
                blocking=True,
            )
        )

    def _set_preset_mode_if_needed(self, entity_id: str, preset_mode: str) -> None:
        """Preset-Modus setzen, aber nur wenn er sich geändert hat."""
        if self._last_preset_mode.get(entity_id) == preset_mode:
            return
        self._last_preset_mode[entity_id] = preset_mode
        self.hass.async_create_task(
            self.hass.services.async_call(
                CLIMATE_DOMAIN,
                "set_preset_mode",
                {"entity_id": entity_id, "preset_mode": preset_mode},
                blocking=True,
            )
        )

    def _is_cooling_active(self) -> bool:
        """Prüfen ob der Kühlmodus aktiv ist (manuell oder automatisch)."""
        if self.config.get(CONF_COOLING_ENABLED, DEFAULT_COOLING_ENABLED):
            return True
        if self.config.get(CONF_COOLING_AUTO, DEFAULT_COOLING_AUTO):
            outdoor_sensor = self.config.get(CONF_OUTDOOR_SENSOR, "")
            threshold = float(self.config.get(CONF_COOLING_THRESHOLD, DEFAULT_COOLING_THRESHOLD))
            if outdoor_sensor:
                sensor_state = self.hass.states.get(outdoor_sensor)
                if sensor_state is not None:
                    try:
                        return float(sensor_state.state) >= threshold
                    except (ValueError, TypeError):
                        pass
        return False

    def _get_heating_mode(self) -> str:
        """Globalen Heizmodus lesen."""
        return str(self.config.get(CONF_HEATING_MODE, DEFAULT_HEATING_MODE))

    def _get_room_heating_mode(self, room: dict[str, Any]) -> str:
        """Heizmodus für einen Raum lesen (room-Override oder globaler Modus)."""
        room_mode = str(room.get(CONF_ROOM_HEATING_MODE, "")).strip()
        if room_mode in (HEATING_MODE_COMFORT, HEATING_MODE_BALANCED, HEATING_MODE_ENERGY, HEATING_MODE_ADAPTIVE):
            return room_mode
        return self._get_heating_mode()

    def _get_energy_residual_heat_hold_seconds(self) -> int:
        """Nachlaufzeit im Energy Mode."""
        value = self._safe_float(
            self.config.get(
                CONF_ENERGY_RESIDUAL_HEAT_HOLD,
                DEFAULT_ENERGY_RESIDUAL_HEAT_HOLD,
            )
        )
        if value is None:
            return int(DEFAULT_ENERGY_RESIDUAL_HEAT_HOLD)
        return max(0, int(value))

    def _get_bucket_key(self, duration_secs: float) -> str:
        """Bucket-Schlüssel anhand der Heizdauer bestimmen."""
        if duration_secs < ADAPTIVE_BUCKET_SHORT_MAX_SECS:
            return "short"
        if duration_secs < ADAPTIVE_BUCKET_MEDIUM_MAX_SECS:
            return "medium"
        return "long"

    def _get_learned_overshoot_for_bucket(
        self,
        room: dict[str, Any],
        bucket: str,
    ) -> float:
        """Gelernten Overshoot-Wert für einen bestimmten Bucket lesen."""
        key_map = {
            "short": (CONF_ROOM_LEARNED_OVERSHOOT_SHORT, DEFAULT_ADAPTIVE_OVERSHOOT_SHORT),
            "medium": (CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM, DEFAULT_ADAPTIVE_OVERSHOOT_MEDIUM),
            "long": (CONF_ROOM_LEARNED_OVERSHOOT_LONG, DEFAULT_ADAPTIVE_OVERSHOOT_LONG),
        }
        key, default = key_map[bucket]
        return float(room.get(key, default))

    def _get_predicted_overshoot(self, room: dict[str, Any], tolerance: float) -> float:
        """Vorhergesagten Overshoot anhand der aktuellen Heizdauer bestimmen.

        Wird auf tolerance * 0.9 begrenzt (tolerance = Abstand zwischen Start-
        und Stoppschwelle), damit die Stoppbedingung immer oberhalb der
        Startbedingung liegt und keine sofortige Oszillation entsteht.
        """
        start_ts = room.get(CONF_ROOM_CYCLE_START_TS)
        if start_ts is None:
            bucket = "medium"
        else:
            duration = dt_util.now().timestamp() - float(start_ts)
            bucket = self._get_bucket_key(duration)

        predicted = self._get_learned_overshoot_for_bucket(room, bucket)
        return min(predicted, tolerance * 0.9)

    def _get_idle_target_for_room(
        self,
        room_id: str,
        room: dict[str, Any],
        thermostat_id: str,
        target_temp: float,
    ) -> float:
        """Fester Idle-Sollwert je nach Modus."""
        mode = self._get_room_heating_mode(room)
        min_temp = self._thermostat_min_temp(thermostat_id)
        step = self._thermostat_target_step(thermostat_id)

        if mode in (HEATING_MODE_COMFORT, HEATING_MODE_BALANCED):
            below = self._mode_idle_below(mode)
            return self._round_to_step(max(min_temp, target_temp - below), step)

        if mode == HEATING_MODE_ENERGY:
            return self._round_to_step(min_temp, step)

        if mode == HEATING_MODE_ADAPTIVE:
            avg_learned = (
                self._get_learned_overshoot_for_bucket(room, "short")
                + self._get_learned_overshoot_for_bucket(room, "medium")
                + self._get_learned_overshoot_for_bucket(room, "long")
            ) / 3.0
            avg_learned = max(0.2, min(1.0, avg_learned))
            return self._round_to_step(max(min_temp, target_temp - avg_learned), step)

        return self._round_to_step(target_temp, step)

    def _get_heating_target_for_room(
        self,
        thermostat_id: str,
        target_temp: float,
        boost_delta: float,
    ) -> float:
        """Fester Heiz-Sollwert."""
        step = self._thermostat_target_step(thermostat_id)
        return self._round_to_step(target_temp + boost_delta, step)

    def _get_residual_hold_target_for_room(
        self,
        thermostat_id: str,
        target_temp: float,
    ) -> float:
        """Fester Sollwert während Restwärme-Nachlauf."""
        step = self._thermostat_target_step(thermostat_id)
        return self._round_to_step(target_temp, step)

    def _reset_room_cycles(self) -> None:
        """Laufende Heizzyklen der Lernlogik beenden."""
        for room in self._active_rooms().values():
            room[CONF_ROOM_HEATING_CYCLE_ACTIVE] = False
            room[CONF_ROOM_CYCLE_TARGET_TEMP] = None
            room[CONF_ROOM_CYCLE_PEAK_TEMP] = None
            room[CONF_ROOM_CYCLE_PEAKED] = False

    def _reset_command_caches(self) -> None:
        """Vergessen, was zuletzt gesendet wurde, damit alles neu gesendet wird."""
        self._desired_targets.clear()
        self._last_computed_targets.clear()
        self._last_command_sent_at.clear()
        self._last_applied_room_state.clear()
        self._circuit_heating_active.clear()
        self._last_hvac_mode.clear()
        self._hvac_mode_sent_at.clear()
        self._last_fan_mode.clear()
        self._last_preset_mode.clear()
        self._switch_command_sent_at.clear()
        self._reconcile.clear()

    def _forget_stale_room_states(self) -> None:
        """Zustände von Räumen löschen, die so nicht mehr geregelt werden."""
        active_rooms = self._active_rooms()
        for store in (
            self._room_state,
            self._last_room_states,
            self._residual_heat_hold_until,
            self._room_sensor_missing_since,
            self._window_open_since,
            self._window_closed_since,
            self._manual_overrides,
        ):
            for room_id in [rid for rid in store if rid not in active_rooms]:
                del store[room_id]
        self._room_sensor_fault.intersection_update(active_rooms)
        self._window_paused_rooms.intersection_update(active_rooms)

        # Ohne Sensor würde der Zustand eingefroren: ein heizender Raum käme
        # nie wieder aus HEATING heraus.
        for room_id, room in active_rooms.items():
            if not self._as_entity_id(room.get(CONF_ROOM_SENSOR)):
                self._room_state.pop(room_id, None)
                self._residual_heat_hold_until.pop(room_id, None)
                self._room_sensor_missing_since.pop(room_id, None)
                self._room_sensor_fault.discard(room_id)

    def _reset_runtime_states(self) -> None:
        """Laufzeit-Heizzustände zurücksetzen."""
        self._reset_room_cycles()
        self._reset_command_caches()
        self._room_state.clear()
        self._last_room_states.clear()
        self._residual_heat_hold_until.clear()
        self._room_sensor_missing_since.clear()
        self._room_sensor_fault.clear()
        self._manual_overrides.clear()
        self._outdoor_cutoff_latched = False

    def _restore_non_boost_targets(self) -> None:
        """Thermostate beim Deaktivieren auf normale Zielwerte zurücksetzen."""
        rooms = self._active_rooms()

        for room_id, room in rooms.items():
            # Relais regeln nicht selbst → beim Deaktivieren ausschalten
            for actuator in self._room_switch_actuators(room):
                self._set_room_switch_if_needed(room, actuator, False, force=True)

            thermostats = self._room_thermostats(room)
            if not thermostats:
                continue

            target = self._effective_target_for_room(room)
            min_interval = self._get_min_command_interval_for_room(room)
            for thermostat in thermostats:
                idle_target = self._get_idle_target_for_room(
                    room_id,
                    room,
                    thermostat,
                    target,
                )
                self._set_temp_if_needed(
                    thermostat,
                    idle_target,
                    min_interval=min_interval,
                )

        circuits = self.config.get(CONF_CIRCUITS, {})
        if circuits and isinstance(circuits, dict):
            for circuit in circuits.values():
                if not isinstance(circuit, dict):
                    continue
                ct = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_THERMOSTAT))
                if not ct:
                    continue
                self._set_temp_if_needed(
                    ct,
                    self._main_idle_target(ct, circuit.get(CONF_CIRCUIT_IDLE_TEMPERATURE)),
                )
        else:
            main_thermostat = self._as_entity_id(self.config.get(CONF_MAIN_THERMOSTAT))
            if main_thermostat:
                self._set_temp_if_needed(
                    main_thermostat,
                    self._main_idle_target(
                        main_thermostat, self.config.get(CONF_MAIN_IDLE_TEMPERATURE)
                    ),
                )

    def _update_room_state(
        self,
        room_id: str,
        room: dict[str, Any],
        target: float,
        actual: float | None,
        pause_active: bool,
        tolerance: float,
        predicted_overshoot: float = 0.0,
        stop_offset: float = 0.0,
    ) -> str:
        """Raumzustand bestimmen und nur bei echten Zustandswechseln ändern."""
        current_state = self._room_state.get(room_id, ROOM_STATE_IDLE)
        mode = self._get_room_heating_mode(room)
        now_ts = dt_util.now().timestamp()

        if pause_active:
            self._room_state[room_id] = ROOM_STATE_IDLE
            self._residual_heat_hold_until.pop(room_id, None)
            return ROOM_STATE_IDLE

        if actual is None:
            # Sensor vorübergehend nicht verfügbar: aktuellen Zustand einfrieren.
            # Wenn der Raum bereits heizte, weiter heizen – nicht abrupt stoppen,
            # nur weil ein Sensor kurz "unavailable" meldet.
            # Heizung STARTEN ohne Sensor ist nicht erlaubt (bleibt IDLE).
            # Fehlt der Messwert eines eingetragenen Sensors länger als 5 min,
            # gilt der Raum als gestört und heizt nicht mehr (kein Dauer-Boost).
            # Räume ohne eingetragenen Sensor sind davon nicht betroffen.
            if self._as_entity_id(room.get(CONF_ROOM_SENSOR)):
                missing_since = self._room_sensor_missing_since.setdefault(
                    room_id, now_ts
                )
                if now_ts - missing_since >= 300:
                    if room_id not in self._room_sensor_fault:
                        _LOGGER.warning(
                            "Raum %s: Raumsensor seit 5 min ohne Messwert – Heizung gestoppt",
                            room.get("label", room_id),
                        )
                    self._room_sensor_fault.add(room_id)
                    self._room_state[room_id] = ROOM_STATE_IDLE
                    self._residual_heat_hold_until.pop(room_id, None)
                    return ROOM_STATE_IDLE
            return self._room_state.get(room_id, ROOM_STATE_IDLE)

        self._room_sensor_missing_since.pop(room_id, None)
        self._room_sensor_fault.discard(room_id)

        if current_state == ROOM_STATE_IDLE:
            if actual < (target - tolerance):
                self._room_state[room_id] = ROOM_STATE_HEATING
                self._residual_heat_hold_until.pop(room_id, None)
                return ROOM_STATE_HEATING

        stop_at = target + stop_offset - predicted_overshoot
        if current_state == ROOM_STATE_HEATING and actual >= stop_at:
            if mode == HEATING_MODE_ENERGY:
                hold_seconds = self._get_energy_residual_heat_hold_seconds()
                if hold_seconds > 0:
                    self._residual_heat_hold_until[room_id] = now_ts + hold_seconds
                    self._room_state[room_id] = ROOM_STATE_RESIDUAL_HOLD
                    return ROOM_STATE_RESIDUAL_HOLD

            self._room_state[room_id] = ROOM_STATE_IDLE
            return ROOM_STATE_IDLE

        if current_state == ROOM_STATE_RESIDUAL_HOLD:
            hold_until = self._residual_heat_hold_until.get(room_id, 0.0)
            if now_ts >= hold_until:
                self._residual_heat_hold_until.pop(room_id, None)
                self._room_state[room_id] = ROOM_STATE_IDLE
                return ROOM_STATE_IDLE

        return self._room_state.get(room_id, ROOM_STATE_IDLE)

    def _start_room_heating_cycle(
        self,
        room: dict[str, Any],
        target_temp: float,
        current_temp: float | None,
    ) -> None:
        """Heizzyklus für Lernlogik starten oder fortführen."""
        if current_temp is None:
            return

        if room.get(CONF_ROOM_HEATING_CYCLE_ACTIVE):
            if room.get(CONF_ROOM_CYCLE_PEAKED):
                # Previous cycle peaked but never finished (temperature didn't
                # drop back below target before the next heat request came in).
                # Force-finish it so learning is recorded, then start fresh.
                self._finish_room_heating_cycle(room)
            else:
                peak = room.get(CONF_ROOM_CYCLE_PEAK_TEMP)
                if peak is None or current_temp > peak:
                    room[CONF_ROOM_CYCLE_PEAK_TEMP] = current_temp
                return

        room[CONF_ROOM_HEATING_CYCLE_ACTIVE] = True
        room[CONF_ROOM_CYCLE_TARGET_TEMP] = target_temp
        room[CONF_ROOM_CYCLE_PEAK_TEMP] = current_temp
        room[CONF_ROOM_CYCLE_START_TS] = dt_util.now().timestamp()

    def _update_room_cycle_peak(
        self,
        room: dict[str, Any],
        current_temp: float | None,
    ) -> None:
        """Maximale Temperatur während/kurz nach Heizphase nachführen."""
        if current_temp is None:
            return

        if not room.get(CONF_ROOM_HEATING_CYCLE_ACTIVE):
            return

        peak = room.get(CONF_ROOM_CYCLE_PEAK_TEMP)
        if peak is None or current_temp > peak:
            room[CONF_ROOM_CYCLE_PEAK_TEMP] = current_temp

    def _finish_room_heating_cycle(self, room: dict[str, Any]) -> None:
        """Overshoot messen, richtigen Bucket updaten und Werte persistieren."""
        if not room.get(CONF_ROOM_HEATING_CYCLE_ACTIVE):
            return

        target = room.get(CONF_ROOM_CYCLE_TARGET_TEMP)
        peak = room.get(CONF_ROOM_CYCLE_PEAK_TEMP)
        start_ts = room.get(CONF_ROOM_CYCLE_START_TS)

        if target is not None and peak is not None and start_ts is not None:
            duration = dt_util.now().timestamp() - float(start_ts)
            overshoot = max(0.0, float(peak) - float(target))
            bucket = self._get_bucket_key(duration)

            key_map = {
                "short": (CONF_ROOM_LEARNED_OVERSHOOT_SHORT, DEFAULT_ADAPTIVE_OVERSHOOT_SHORT),
                "medium": (CONF_ROOM_LEARNED_OVERSHOOT_MEDIUM, DEFAULT_ADAPTIVE_OVERSHOOT_MEDIUM),
                "long": (CONF_ROOM_LEARNED_OVERSHOOT_LONG, DEFAULT_ADAPTIVE_OVERSHOOT_LONG),
            }
            key, default = key_map[bucket]
            old_value = float(room.get(key, default))
            new_value = (old_value * 0.7) + (overshoot * 0.3)
            room[key] = round(new_value, 2)

            # Durchschnitt aller Buckets als Anzeigewert speichern
            avg = (
                self._get_learned_overshoot_for_bucket(room, "short")
                + self._get_learned_overshoot_for_bucket(room, "medium")
                + self._get_learned_overshoot_for_bucket(room, "long")
            ) / 3.0
            room[CONF_ROOM_LEARNED_OVERSHOOT] = round(avg, 2)

            self._persist_learned_values()

        room[CONF_ROOM_HEATING_CYCLE_ACTIVE] = False
        room[CONF_ROOM_CYCLE_TARGET_TEMP] = None
        room[CONF_ROOM_CYCLE_PEAK_TEMP] = None
        room[CONF_ROOM_CYCLE_START_TS] = None
        room[CONF_ROOM_CYCLE_PEAKED] = False

    def _is_outdoor_cutoff_active(self) -> bool:
        """Prüfen ob die Außentemperatur-Abschaltung aktiv ist."""
        if not bool(
            self.config.get(CONF_OUTDOOR_TEMP_CUTOFF_ENABLED, DEFAULT_OUTDOOR_TEMP_CUTOFF_ENABLED)
        ):
            return False
        outdoor_sensor = self._as_entity_id(self.config.get(CONF_OUTDOOR_SENSOR))
        if not outdoor_sensor:
            return False
        outdoor_temp = self._get_state_float(outdoor_sensor)
        if outdoor_temp is None:
            return False
        cutoff = self._safe_float(
            self.config.get(CONF_OUTDOOR_TEMP_CUTOFF, DEFAULT_OUTDOOR_TEMP_CUTOFF)
        )
        if cutoff is None:
            cutoff = float(DEFAULT_OUTDOOR_TEMP_CUTOFF)
        hysteresis = self._safe_float(
            self.config.get(
                CONF_OUTDOOR_CUTOFF_HYSTERESIS, DEFAULT_OUTDOOR_CUTOFF_HYSTERESIS
            )
        )
        if hysteresis is None:
            hysteresis = float(DEFAULT_OUTDOOR_CUTOFF_HYSTERESIS)
        hysteresis = max(0.0, hysteresis)
        # Einschalten ab cutoff, wieder freigeben erst unter cutoff - hysterese,
        # damit die Sperre bei schwankender Außentemperatur nicht flattert.
        if self._outdoor_cutoff_latched:
            if outdoor_temp < cutoff - hysteresis:
                self._outdoor_cutoff_latched = False
        elif outdoor_temp >= cutoff:
            self._outdoor_cutoff_latched = True
        return self._outdoor_cutoff_latched

    def _outdoor_min_room_temperature(self) -> float | None:
        """Mindest-Raumtemperatur während der Außensperre (None = aus)."""
        minimum = self._safe_float(
            self.config.get(
                CONF_OUTDOOR_MIN_ROOM_TEMPERATURE, DEFAULT_OUTDOOR_MIN_ROOM_TEMPERATURE
            )
        )
        if minimum is None or minimum <= 0:
            return None
        return minimum

    def _evaluate(self) -> None:
        """Heizlogik auswerten."""
        if not self._enabled:
            return

        rooms = self._active_rooms()

        boost_delta = self._safe_float(
            self.config.get(CONF_BOOST_DELTA, DEFAULT_BOOST_DELTA)
        )
        tolerance = self._safe_float(
            self.config.get(CONF_TOLERANCE, DEFAULT_TOLERANCE)
        )

        if boost_delta is None:
            boost_delta = float(DEFAULT_BOOST_DELTA)
        if tolerance is None:
            tolerance = float(DEFAULT_TOLERANCE)

        room_states: dict[str, dict[str, Any]] = {}

        outdoor_cutoff_active = self._is_outdoor_cutoff_active()
        outdoor_minimum = (
            self._outdoor_min_room_temperature() if outdoor_cutoff_active else None
        )
        if outdoor_cutoff_active:
            _LOGGER.debug(
                "Außentemperatur-Abschaltung aktiv – Mindesttemperatur: %s",
                outdoor_minimum,
            )

        for room_id, room in rooms.items():
            actual = self._room_temp(room)
            target = self._apply_manual_override(
                room_id, room, self._effective_target_for_room(room)
            )
            pause_active = self._window_pause_active(room_id, room)
            mode = self._get_room_heating_mode(room)
            room_tolerance, stop_offset = self._room_hysteresis(room, tolerance)

            predicted_overshoot = (
                self._get_predicted_overshoot(room, room_tolerance + stop_offset)
                if mode == HEATING_MODE_ADAPTIVE
                else 0.0
            )

            # Bei Außensperre mit Mindesttemperatur wird nur bis zu dieser
            # reduzierten Temperatur geregelt. Die Zustandsmaschine wird genau
            # einmal gegen den wirksamen Sollwert ausgewertet.
            control_target = (
                min(target, outdoor_minimum) if outdoor_minimum is not None else target
            )
            minimum_active = outdoor_minimum is not None and control_target < target

            state = self._update_room_state(
                room_id=room_id,
                room=room,
                target=control_target,
                actual=actual,
                pause_active=pause_active,
                tolerance=room_tolerance,
                predicted_overshoot=0.0 if minimum_active else predicted_overshoot,
                stop_offset=stop_offset,
            )

            # Außentemperatur-Abschaltung ohne Mindesttemperatur: Heizung
            # unterdrücken, Raumthermostate auf normalem Idle-Sollwert belassen.
            if (
                outdoor_cutoff_active
                and outdoor_minimum is None
                and state == ROOM_STATE_HEATING
            ):
                state = ROOM_STATE_IDLE
                self._room_state[room_id] = ROOM_STATE_IDLE

            room_states[room_id] = {
                "actual": actual,
                "target": target,
                "control_target": control_target,
                "state": state,
                "pause_active": pause_active,
                "outdoor_cutoff_active": outdoor_cutoff_active,
                "outdoor_minimum_active": minimum_active,
            }

            if state == ROOM_STATE_HEATING:
                self._start_room_heating_cycle(room, target, actual)
            else:
                self._update_room_cycle_peak(room, actual)
                if room.get(CONF_ROOM_HEATING_CYCLE_ACTIVE) and actual is not None:
                    start_ts = room.get(CONF_ROOM_CYCLE_START_TS)
                    cycle_age = (dt_util.now().timestamp() - float(start_ts)) if start_ts is not None else 0.0
                    if actual >= target:
                        # Temperature crossed target: mark peak phase reached.
                        room[CONF_ROOM_CYCLE_PEAKED] = True
                    elif room.get(CONF_ROOM_CYCLE_PEAKED):
                        # Temperature has peaked above target and is now declining
                        # below it → full overshoot captured, finish the cycle.
                        self._finish_room_heating_cycle(room)
                    elif cycle_age > 7200:
                        # Safety: target never reached within 2 h – finish to
                        # avoid stale state.
                        self._finish_room_heating_cycle(room)

        # Any thermostat entity that is already managed as a room thermostat
        # handles its own idle setpoint via the room step (_get_idle_target_for_room).
        # If the main thermostat entity is one of these, skip it here to avoid
        # both code paths fighting each other.  This applies to all control
        # profiles (self-regulating and non-self-regulating alike).
        room_managed_thermostats = {
            thermostat
            for room in rooms.values()
            for thermostat in (
                self._room_thermostats(room) + self._room_switch_actuators(room)
            )
        }

        # Ist das Hauptthermostat zugleich Raum-Thermostat (z. B. im Wohnzimmer), gilt bei
        # Wärmebedarf eines anderen Raums der Mindest-Sollwert hier als Untergrenze in der
        # Raumlogik, sonst bliebe es auf dem Sollwert seines eigenen Raums (zu warm → kein Heizen).
        main_heat_overrides: dict[str, float] = {}

        circuits = self.config.get(CONF_CIRCUITS, {})
        if circuits and isinstance(circuits, dict):
            # Multi-circuit mode: each circuit controls its own main thermostat or switch
            for circuit_id, circuit in circuits.items():
                if not isinstance(circuit, dict):
                    continue
                if not circuit.get(CONF_CIRCUIT_ENABLED, True):
                    # Disabled circuit: ensure its output is off
                    circuit_control_type = circuit.get(CONF_CIRCUIT_CONTROL_TYPE, "thermostat")
                    if circuit_control_type == CONTROL_TYPE_SWITCH:
                        ct = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_SWITCH))
                    else:
                        ct = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_THERMOSTAT))
                    if ct:
                        self._desired_targets.pop(ct, None)
                        if circuit_control_type == CONTROL_TYPE_SWITCH:
                            self._turn_switch_if_needed(ct, False)
                        else:
                            self._set_temp_if_needed(
                                ct,
                                self._main_idle_target(
                                    ct, circuit.get(CONF_CIRCUIT_IDLE_TEMPERATURE)
                                ),
                            )
                    continue
                circuit_control_type = circuit.get(CONF_CIRCUIT_CONTROL_TYPE, "thermostat")
                if circuit_control_type == CONTROL_TYPE_SWITCH:
                    ct = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_SWITCH))
                else:
                    ct = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_THERMOSTAT))
                if not ct:
                    continue
                circuit_room_states = {
                    rid: rs for rid, rs in room_states.items()
                    if rooms[rid].get(CONF_ROOM_CIRCUIT_ID) == circuit_id
                }
                if ct in room_managed_thermostats:
                    if circuit_control_type != CONTROL_TYPE_SWITCH and any(
                        self._room_needs_heat(rooms[rid], rs, include_residual=True)
                        for rid, rs in circuit_room_states.items()
                    ):
                        main_heat_overrides[ct] = self._main_heating_target(
                            ct,
                            self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_SENSOR)),
                            boost_delta,
                            max(rs["target"] for rs in circuit_room_states.values()),
                        )
                    continue
                if not circuit_room_states:
                    # Keine Räume in diesem Kreis → Schalter aus / Leerlauf-Temperatur
                    self._desired_targets.pop(ct, None)
                    if circuit_control_type == CONTROL_TYPE_SWITCH:
                        self._turn_switch_if_needed(ct, False)
                    else:
                        self._set_temp_if_needed(
                            ct,
                            self._main_idle_target(
                                ct, circuit.get(CONF_CIRCUIT_IDLE_TEMPERATURE)
                            ),
                        )
                    continue
                # RESIDUAL_HOLD zählt ebenfalls als "braucht Wärme":
                # Im Energy-Modus halten Räume den Heizkreis nach Zielerreichung
                # noch kurz aktiv, damit Restwärme verteilt wird.
                any_circuit_needs_heat = any(
                    self._room_needs_heat(rooms[rid], rs, include_residual=True)
                    for rid, rs in circuit_room_states.items()
                )
                # Übergang heating → idle: _desired_targets löschen damit
                # Befehl garantiert gesendet wird.
                was_heating = self._circuit_heating_active.get(circuit_id, False)
                if was_heating and not any_circuit_needs_heat:
                    _LOGGER.debug(
                        "Heizkreis '%s' schaltet auf IDLE. Raumzustände: %s",
                        circuit.get(CONF_CIRCUIT_LABEL, circuit_id),
                        {rid: rs["state"] for rid, rs in circuit_room_states.items()},
                    )
                    self._desired_targets.pop(ct, None)
                elif not was_heating and any_circuit_needs_heat:
                    _LOGGER.debug(
                        "Heizkreis '%s' schaltet auf HEATING. Raumzustände: %s",
                        circuit.get(CONF_CIRCUIT_LABEL, circuit_id),
                        {rid: rs["state"] for rid, rs in circuit_room_states.items()},
                    )
                self._circuit_heating_active[circuit_id] = any_circuit_needs_heat

                if circuit_control_type == CONTROL_TYPE_SWITCH:
                    self._turn_switch_if_needed(ct, any_circuit_needs_heat)
                else:
                    if any_circuit_needs_heat:
                        # Mindestens MIN_MAIN_BOOST_DELTA über der Eigentemperatur
                        # des Thermostats, damit der Heizkreis sicher einschaltet.
                        circuit_target = self._main_heating_target(
                            ct,
                            self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_SENSOR)),
                            boost_delta,
                            max(rs["target"] for rs in circuit_room_states.values()),
                        )
                    else:
                        # Idle: eingestellte Leerlauf-Temperatur, sonst Mindesttemperatur.
                        circuit_target = self._main_idle_target(
                            ct, circuit.get(CONF_CIRCUIT_IDLE_TEMPERATURE)
                        )
                    self._resend_if_main_target_lost(ct)
                    self._set_temp_if_needed(ct, circuit_target)

        # Globales Hauptthermostat: zuständig für alle Räume ohne (existierenden)
        # Heizkreis ("Kein Kreis (global)"), auch wenn daneben Heizkreise angelegt sind.
        multi_circuit = bool(circuits) and isinstance(circuits, dict)
        circuit_outputs: set[str] = set()
        if multi_circuit:
            for circuit in circuits.values():
                if not isinstance(circuit, dict):
                    continue
                if circuit.get(CONF_CIRCUIT_CONTROL_TYPE, "thermostat") == CONTROL_TYPE_SWITCH:
                    output = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_SWITCH))
                else:
                    output = self._as_entity_id(circuit.get(CONF_CIRCUIT_MAIN_THERMOSTAT))
                if output:
                    circuit_outputs.add(output)
        global_room_states = {
            rid: rs
            for rid, rs in room_states.items()
            if not multi_circuit or rooms[rid].get(CONF_ROOM_CIRCUIT_ID) not in circuits
        }

        main_control_type = self.config.get(CONF_MAIN_CONTROL_TYPE, "thermostat")
        if main_control_type == CONTROL_TYPE_HEAT_PUMP:
            self._control_heat_pump(rooms, global_room_states)
        else:
            self._heat_pump_status = None

        if main_control_type != CONTROL_TYPE_HEAT_PUMP and (
            global_room_states or not multi_circuit
        ):
            any_room_needs_heat = any(
                self._room_needs_heat(rooms[rid], rs)
                for rid, rs in global_room_states.items()
            )
            if main_control_type == CONTROL_TYPE_SWITCH:
                main_entity = self._as_entity_id(self.config.get(CONF_MAIN_SWITCH))
            else:
                main_entity = self._as_entity_id(self.config.get(CONF_MAIN_THERMOSTAT))
            if main_entity in circuit_outputs:
                # Wird bereits als Heizkreis gesteuert, nicht doppelt ansteuern.
                main_entity = None
            if main_entity and main_entity not in room_managed_thermostats:
                # Übergang heating → idle: _desired_targets löschen damit
                # Befehl garantiert gesendet wird.
                was_heating = self._circuit_heating_active.get(main_entity, False)
                if was_heating and not any_room_needs_heat:
                    self._desired_targets.pop(main_entity, None)
                self._circuit_heating_active[main_entity] = any_room_needs_heat

                if main_control_type == CONTROL_TYPE_SWITCH:
                    self._turn_switch_if_needed(main_entity, any_room_needs_heat)
                else:
                    if any_room_needs_heat:
                        # Mindestens MIN_MAIN_BOOST_DELTA über der Eigentemperatur
                        # des Thermostats, damit der Heizkreis sicher einschaltet.
                        main_target = self._main_heating_target(
                            main_entity,
                            self._as_entity_id(self.config.get(CONF_MAIN_SENSOR)),
                            boost_delta,
                            max(rs["target"] for rs in global_room_states.values()),
                        )
                    else:
                        # Idle: eingestellte Leerlauf-Temperatur, sonst Mindesttemperatur.
                        main_target = self._main_idle_target(
                            main_entity, self.config.get(CONF_MAIN_IDLE_TEMPERATURE)
                        )
                    self._resend_if_main_target_lost(main_entity)
                    self._set_temp_if_needed(main_entity, main_target)
            elif (
                main_entity
                and main_control_type != CONTROL_TYPE_SWITCH
                and any_room_needs_heat
            ):
                main_heat_overrides[main_entity] = self._main_heating_target(
                    main_entity,
                    self._as_entity_id(self.config.get(CONF_MAIN_SENSOR)),
                    boost_delta,
                    max(rs["target"] for rs in global_room_states.values()),
                )

        for room_id, room in rooms.items():
            thermostats = self._room_thermostats(room)
            climate_entity = self._as_entity_id(room.get(CONF_ROOM_CLIMATE_ENTITY, ""))
            use_climate = bool(room.get(CONF_ROOM_USE_CLIMATE, False))
            cooling_active = self._is_cooling_active()

            # --- Schalter-Aktoren (Relais, z.B. Fußbodenheizung) ---
            # An nur im Zustand HEATING; Restwärme-Halten, Leerlauf, Kühlen
            # und Heizen über Klimaanlage → aus. Fensterpause schaltet sofort.
            switch_actuators = self._room_switch_actuators(room)
            if switch_actuators:
                rstate = room_states.get(room_id, {})
                relay_on = (
                    rstate.get("state") == ROOM_STATE_HEATING
                    and not rstate.get("pause_active")
                    and not cooling_active
                    and not (climate_entity and use_climate)
                )
                for actuator in switch_actuators:
                    self._set_room_switch_if_needed(
                        room,
                        actuator,
                        relay_on,
                        force=bool(rstate.get("pause_active")),
                    )

            # --- Klimaanlage / Kühllogik (#69 + #70) ---
            if climate_entity:
                rstate = room_states.get(room_id, {})
                if cooling_active:
                    # Kühlmodus: Klimaanlage übernimmt
                    hvac_mode = str(room.get(CONF_ROOM_CLIMATE_HVAC_MODE, DEFAULT_ROOM_CLIMATE_HVAC_MODE))
                    fan_mode = str(room.get(CONF_ROOM_CLIMATE_FAN_MODE, DEFAULT_ROOM_CLIMATE_FAN_MODE))
                    preset = str(room.get(CONF_ROOM_CLIMATE_PRESET, DEFAULT_ROOM_CLIMATE_PRESET))
                    cool_target = self._cool_target_for_room(room)
                    self._set_hvac_mode_if_needed(climate_entity, hvac_mode)
                    if fan_mode:
                        self._set_fan_mode_if_needed(climate_entity, fan_mode)
                    if preset:
                        self._set_preset_mode_if_needed(climate_entity, preset)
                    self._set_temp_if_needed(climate_entity, cool_target)
                    # Heizventile ausschalten (nicht die Klimaanlage selbst)
                    for thermostat in thermostats:
                        if thermostat != climate_entity:
                            self._set_temp_if_needed(
                                thermostat, self._thermostat_min_temp(thermostat)
                            )
                    continue
                elif use_climate:
                    heat_boost = bool(
                        room.get(CONF_ROOM_CLIMATE_HEAT_BOOST, DEFAULT_ROOM_CLIMATE_HEAT_BOOST)
                    )
                    has_sensor = bool(self._as_entity_id(room.get(CONF_ROOM_SENSOR)))

                    if heat_boost and has_sensor:
                        # Boost-Modus: volle Leistung solange HEATING, sonst komplett aus.
                        # Erfordert Raumsensor – die Zustandsmaschine übernimmt die Hysterese.
                        climate_heating = rstate.get("state") == ROOM_STATE_HEATING
                        if climate_heating:
                            self._climate_heat(
                                climate_entity, self._climate_max_temp(climate_entity)
                            )
                        else:
                            self._set_hvac_mode_if_needed(climate_entity, "off")
                    else:
                        # Normaler use_climate-Modus: an nur im Zustand HEATING, sonst aus.
                        # Ohne Raumsensor regelt die Klimaanlage selbst auf den Sollwert.
                        if has_sensor:
                            climate_heating = rstate.get("state") == ROOM_STATE_HEATING
                        else:
                            climate_heating = not (
                                rstate.get("pause_active")
                                or (
                                    rstate.get("outdoor_cutoff_active")
                                    and outdoor_minimum is None
                                )
                            )
                        if climate_heating:
                            heat_target = float(
                                rstate.get(
                                    "control_target",
                                    room.get(CONF_ROOM_TARGET_DAY, DEFAULT_TARGET_DAY),
                                )
                            )
                            self._climate_heat(climate_entity, heat_target)
                        else:
                            self._set_hvac_mode_if_needed(climate_entity, "off")
                    # Heizventile ausschalten (nicht die Klimaanlage selbst)
                    for thermostat in thermostats:
                        if thermostat != climate_entity:
                            self._set_temp_if_needed(
                                thermostat, self._thermostat_min_temp(thermostat)
                            )
                    continue
                else:
                    # Klimaanlage vorhanden aber nicht verwendet → ausschalten
                    self._set_hvac_mode_if_needed(climate_entity, "off")

            # --- Bestehende Thermostat-Logik (unverändert, je Heizkörperventil) ---
            if not thermostats:
                continue

            room_state = room_states[room_id]
            target = room_state["target"]
            state = room_state["state"]
            min_interval = self._get_min_command_interval_for_room(room)
            effective_state = ROOM_STATE_IDLE
            minimum_closes_valve = (
                room_state["outdoor_minimum_active"]
                and room_state["actual"] is not None
                and state != ROOM_STATE_HEATING
            )

            for thermostat in thermostats:
                if room_state["pause_active"]:
                    room_target = self._thermostat_min_temp(thermostat)
                    effective_state = ROOM_STATE_WINDOW_PAUSE
                elif room_id in self._room_sensor_fault:
                    # Raumsensor ausgefallen → nicht blind weiterheizen
                    room_target = self._thermostat_min_temp(thermostat)
                    effective_state = ROOM_STATE_IDLE
                elif state == ROOM_STATE_HEATING:
                    heating_target = room_state["control_target"]
                    if self._is_self_regulating_room(room):
                        room_target = self._round_to_step(
                            heating_target,
                            self._thermostat_target_step(thermostat),
                        )
                    else:
                        room_target = self._get_heating_target_for_room(
                            thermostat,
                            heating_target,
                            boost_delta,
                        )
                    effective_state = ROOM_STATE_HEATING
                elif state == ROOM_STATE_RESIDUAL_HOLD:
                    room_target = self._get_residual_hold_target_for_room(
                        thermostat,
                        target,
                    )
                    effective_state = ROOM_STATE_RESIDUAL_HOLD
                elif minimum_closes_valve:
                    # Außensperre mit Mindesttemperatur: Ventil zu, bis die
                    # Mindesttemperatur unterschritten wird.
                    room_target = self._thermostat_min_temp(thermostat)
                    effective_state = ROOM_STATE_IDLE
                else:
                    # Ohne Raumsensor regelt das Ventil selbst – bei aktiver
                    # Mindesttemperatur dann auf diese statt auf den Sollwert.
                    room_target = self._get_idle_target_for_room(
                        room_id,
                        room,
                        thermostat,
                        room_state["control_target"],
                    )
                    effective_state = ROOM_STATE_IDLE

                at_min_temp = (
                    room_state["pause_active"]
                    or room_id in self._room_sensor_fault
                    or minimum_closes_valve
                )
                valve_offset = self._valve_offset(room, thermostat)
                if not at_min_temp and valve_offset != 0.0:
                    # Nie unter die Mindesttemperatur des Ventils (zählt sonst als „aus“).
                    room_target = max(
                        self._thermostat_min_temp(thermostat),
                        room_target + valve_offset,
                    )

                override_target = main_heat_overrides.get(thermostat)
                if override_target is not None and not room_state["pause_active"]:
                    room_target = max(room_target, override_target)

                desired = self._round_to_step(
                    float(room_target),
                    self._thermostat_target_step(thermostat),
                )

                if self._is_self_regulating_room(room):
                    last_state = self._last_applied_room_state.get(room_id)
                    state_changed = last_state != effective_state
                    force_send = self._should_force_send_for_self_regulating(
                        thermostat,
                        desired,
                    )

                    if state_changed:
                        # Zustandswechsel (z.B. idle→heating) immer sofort senden –
                        # CCU-Verzögerung spielt hier keine Rolle.
                        self._set_temp_if_needed(thermostat, room_target, min_interval=0.0)
                    elif force_send:
                        # Zielwert hat sich geändert, aber kein Zustandswechsel →
                        # Cooldown respektieren, damit CCU-Polling-Verzögerung keine
                        # Befehlsflut auslöst.
                        self._set_temp_if_needed(thermostat, room_target, min_interval=min_interval)
                else:
                    self._set_temp_if_needed(
                        thermostat,
                        room_target,
                        min_interval=min_interval,
                    )

            if self._reconcile_enabled(room):
                for thermostat in thermostats:
                    self._reconcile_thermostat_target(thermostat)

            # Raumzustand erst nach Verarbeitung ALLER Ventile aktualisieren, damit
            # jedes Ventil den Zustandswechsel (state_changed) korrekt erkennt.
            self._last_applied_room_state[room_id] = effective_state

        self._turn_off_disabled_room_switches()

        self._last_room_states = room_states
        async_dispatcher_send(self.hass, SIGNAL_ROOM_STATE_UPDATED, room_states)

        if self._state_callback is not None:
            self._state_callback(dict(self._room_state))

    @callback
    def _on_state_change(self, event: Event) -> None:
        """Bei Sensor-Änderung sofort neu bewerten.

        Bei Thermostaten von Räumen mit aktiviertem Sollwert-Abgleich wird
        zusätzlich geprüft, ob der Sollwert am Gerät manuell geändert wurde.
        """
        entity_id = event.data.get("entity_id")
        old = event.data.get("old_state")
        new = event.data.get("new_state")
        if entity_id and old is not None and new is not None:
            old_target = self._safe_float(old.attributes.get("temperature"))
            new_target = self._safe_float(new.attributes.get("temperature"))
            if (
                old_target is not None
                and new_target is not None
                and abs(old_target - new_target) >= RECONCILE_TOLERANCE
                and any(
                    self._reconcile_enabled(room) and entity_id in self._room_thermostats(room)
                    for room in self._active_rooms().values()
                )
            ):
                self._note_possible_manual_change(entity_id, old_target, new_target)
            self._note_manual_room_change(entity_id, old_target, new_target)
        self._evaluate()

    @callback
    def _on_minute_tick(self, now) -> None:
        """Zyklische Auswertung jede Minute."""
        self._evaluate()
