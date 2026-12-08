"""Platform for sensor integration."""

from datetime import datetime
from enum import Enum
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import ATTR_MODE, EntityCategory, UnitOfEnergy, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
import smarttub

from .const import ATTR_DURATION, ATTR_START_HOUR
from .controller import SmartTubConfigEntry
from .entity import SmartTubDiagnosticEntity, SmartTubEntity, SmartTubOnboardSensorBase

ATTR_CYCLE_LAST_UPDATED = "cycle_last_updated"

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartTubConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensor entities for the sensors in the tub."""

    controller = entry.runtime_data

    entities = []
    for spa in controller.spas:
        entities.extend(
            [
                SmartTubOnboardSensor(controller.coordinator, spa, "State", "state"),
                SmartTubOnboardSensor(
                    controller.coordinator, spa, "Flow Switch", "flow_switch"
                ),
                SmartTubOnboardSensor(controller.coordinator, spa, "Ozone", "ozone"),
                SmartTubOnboardSensor(controller.coordinator, spa, "UV", "uv"),
                SmartTubOnboardSensor(
                    controller.coordinator, spa, "Blowout Cycle", "blowout_cycle"
                ),
                SmartTubOnboardSensor(
                    controller.coordinator, spa, "Cleanup Cycle", "cleanup_cycle"
                ),
                SmartTubPrimaryFiltrationCycle(controller.coordinator, spa),
                SmartTubSecondaryFiltrationCycle(controller.coordinator, spa),
                SmartTubLastSuccessfulPoll(controller.coordinator, spa),
                SmartTubLastPollDuration(controller.coordinator, spa),
                SmartTubConsecutiveFailedPolls(controller.coordinator, spa),
            ]
        )
        entities.append(SmartTubClockOffsetSensor(controller.coordinator, spa))
        entities.extend(
            SmartTubEnergySensor(controller.coordinator, spa, period)
            for period in ("today", "yesterday", "month")
        )
        properties = controller.coordinator.data[spa.id]["status"].properties
        if isinstance(properties.get("signal"), dict):
            entities.extend(
                [
                    SmartTubSignalSensor(controller.coordinator, spa, "strength"),
                    SmartTubSignalSensor(controller.coordinator, spa, "quality"),
                ]
            )
        if isinstance(properties.get("lastWifi"), dict):
            entities.append(SmartTubLastWifiSensor(controller.coordinator, spa))
        # only for spas whose status reports the value
        entities.extend(
            SmartTubStatusTimestampSensor(controller.coordinator, spa, key, path)
            for key, path in STATUS_TIMESTAMPS.items()
            if _dig(properties, path) is not None
        )
        if properties.get("watercare") is not None:
            entities.append(SmartTubWatercareSensor(controller.coordinator, spa))

    async_add_entities(entities)


class SmartTubOnboardSensor(SmartTubOnboardSensorBase, SensorEntity):
    """Generic class for SmartTub status sensors."""

    def __init__(
        self,
        coordinator: DataUpdateCoordinator[dict[str, Any]],
        spa: smarttub.Spa,
        sensor_name: str,
        state_key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, sensor_name, state_key)
        self._attr_translation_key = state_key

    @property
    @override
    def native_value(self) -> str | None:
        """Return the current state of the sensor."""
        if self._state is None:
            return None

        if isinstance(self._state, Enum):
            return self._state.name.lower()

        return self._state.lower()


class SmartTubPrimaryFiltrationCycle(SmartTubOnboardSensor):
    """The primary filtration cycle."""

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(
            coordinator, spa, "Primary Filtration Cycle", "primary_filtration"
        )
        self._attr_translation_key = "primary_filtration_cycle"

    @property
    def cycle(self) -> smarttub.SpaPrimaryFiltrationCycle:
        """Return the underlying smarttub.SpaPrimaryFiltrationCycle object."""
        return self._state

    @property
    @override
    def native_value(self) -> str:
        """Return the current state of the sensor."""
        return self.cycle.status.name.lower()

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes."""
        return {
            ATTR_DURATION: self.cycle.duration,
            ATTR_CYCLE_LAST_UPDATED: self.cycle.last_updated.isoformat(),
            ATTR_MODE: self.cycle.mode.name.lower(),
            ATTR_START_HOUR: self.cycle.start_hour,
        }

    async def async_set_primary_filtration(self, **kwargs):
        """Update primary filtration settings."""
        await self.controller.async_command(
            self.cycle.set(
                duration=kwargs.get(ATTR_DURATION),
                start_hour=kwargs.get(ATTR_START_HOUR),
            ),
            "set primary filtration",
        )


class SmartTubSecondaryFiltrationCycle(SmartTubOnboardSensor):
    """The secondary filtration cycle."""

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(
            coordinator, spa, "Secondary Filtration Cycle", "secondary_filtration"
        )
        self._attr_translation_key = "secondary_filtration_cycle"

    @property
    def cycle(self) -> smarttub.SpaSecondaryFiltrationCycle:
        """Return the underlying smarttub.SpaSecondaryFiltrationCycle object."""
        return self._state

    @property
    @override
    def native_value(self) -> str:
        """Return the current state of the sensor."""
        return self.cycle.status.name.lower()

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes."""
        return {
            ATTR_CYCLE_LAST_UPDATED: self.cycle.last_updated.isoformat(),
            ATTR_MODE: self.cycle.mode.name.lower(),
        }

    async def async_set_secondary_filtration(self, **kwargs):
        """Update primary filtration settings."""
        mode = smarttub.SpaSecondaryFiltrationCycle.SecondaryFiltrationMode[
            kwargs[ATTR_MODE].upper()
        ]
        await self.controller.async_command(
            self.cycle.set_mode(mode), "set secondary filtration"
        )


class SmartTubLastSuccessfulPoll(SmartTubDiagnosticEntity, SensorEntity):
    """Timestamp of the last successful poll of the SmartTub API."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_successful_poll"

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, "last_successful_poll")

    @property
    @override
    def native_value(self) -> datetime | None:
        """Return the time of the last successful poll."""
        return self.controller.last_success


class SmartTubLastPollDuration(SmartTubDiagnosticEntity, SensorEntity):
    """Duration of the last poll attempt (successful or not)."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_translation_key = "last_poll_duration"
    # change with every poll; keep them out of the database
    _unrecorded_attributes = frozenset(
        {"status_duration", "reminders_duration", "errors_duration"}
    )

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, "last_poll_duration")

    @property
    @override
    def native_value(self) -> float | None:
        """Return the duration of the last poll in seconds."""
        return self.controller.last_poll_duration

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the duration of each API call."""
        return {
            f"{name}_duration": value
            for name, value in self.controller.last_call_durations.items()
        }


class SmartTubConsecutiveFailedPolls(SmartTubDiagnosticEntity, SensorEntity):
    """Number of consecutive failed polls."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "consecutive_failed_polls"

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, "consecutive_failed_polls")

    @property
    @override
    def native_value(self) -> int:
        """Return the number of consecutive failed polls."""
        return self.controller.consecutive_failures

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return failure statistics."""
        controller = self.controller
        return {
            "failure_threshold": controller.failure_threshold,
            "total_failures": controller.total_failures,
            "reminders_failures": controller.aux_failures["reminders"],
            "errors_failures": controller.aux_failures["errors"],
            "last_error": controller.last_error,
        }


class SmartTubSignalSensor(SmartTubEntity, SensorEntity):
    """Signal strength or quality of the spa's cellular connection.

    The SmartTub cloud reports both as a number without a unit.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: DataUpdateCoordinator[dict[str, Any]],
        spa: smarttub.Spa,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, f"signal_{key}")
        self._key = key
        self._attr_translation_key = f"signal_{key}"

    @property
    def _signal(self) -> dict[str, Any]:
        return self.spa_status.properties.get("signal") or {}

    @property
    @override
    def native_value(self) -> int | float | None:
        """Return the signal value."""
        value = self._signal.get(self._key)
        return value if isinstance(value, int | float) else None

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return network details."""
        signal = self._signal
        return {
            "network": signal.get("networkName"),
            "country": signal.get("country"),
            "updated": signal.get("updateAt"),
        }


class SmartTubLastWifiSensor(SmartTubEntity, SensorEntity):
    """When the spa was last connected through Wi-Fi."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "last_wifi_connection"

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, "last_wifi_connection")

    @property
    @override
    def native_value(self) -> datetime | None:
        """Return the time of the last Wi-Fi connection."""
        last_wifi = self.spa_status.properties.get("lastWifi") or {}
        return dt_util.parse_datetime(last_wifi.get("lastConnectionTimestamp") or "")


# entity key -> path of an ISO timestamp in the spa status
STATUS_TIMESTAMPS: dict[str, tuple[str, ...]] = {
    # when the spa itself last reported to the cloud
    "spa_last_update": ("lastUpdated",),
    # when the water temperature shown was measured
    "water_temperature_measured": ("water", "temperatureLastUpdated"),
}


def _dig(data: Any, path: tuple[str, ...]) -> Any:
    """Return a nested value of the spa status, or None."""
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


class SmartTubStatusTimestampSensor(SmartTubEntity, SensorEntity):
    """A timestamp the spa status reports (how fresh the data is)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: DataUpdateCoordinator[dict[str, Any]],
        spa: smarttub.Spa,
        key: str,
        path: tuple[str, ...],
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, key)
        self._path = path
        self._attr_translation_key = key

    @property
    @override
    def native_value(self) -> datetime | None:
        """Return the timestamp."""
        value = _dig(self.spa_status.properties, self._path)
        return dt_util.parse_datetime(value) if isinstance(value, str) else None


class SmartTubWatercareSensor(SmartTubEntity, SensorEntity):
    """The water care mode the spa reports (e.g. away from home)."""

    _attr_translation_key = "watercare"

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, "watercare")

    @property
    @override
    def native_value(self) -> str | None:
        """Return the water care mode."""
        value = self.spa_status.properties.get("watercare")
        return value.lower() if isinstance(value, str) else None


class SmartTubClockOffsetSensor(SmartTubEntity, SensorEntity):
    """How far the spa clock is off from Home Assistant's time.

    The filtration schedule runs on the spa clock, so an offset (e.g. a missed
    DST change) shifts the filtration cycles.
    """

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "clock_offset"
    _attr_suggested_display_precision = 0

    def __init__(
        self, coordinator: DataUpdateCoordinator[dict[str, Any]], spa: smarttub.Spa
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, "clock_offset")

    @property
    @override
    def native_value(self) -> int | None:
        """Return the offset in minutes (positive: spa clock is ahead)."""
        return self.controller.clock_offset(self.spa.id)



class SmartTubEnergySensor(SmartTubEntity, SensorEntity):
    """Energy usage as reported by the SmartTub cloud (UTC days).

    The cloud values are estimates based on 240 V, the same numbers the
    SmartTub app shows. "today" and "month" can be used in the Energy
    dashboard; they reset at the start of a UTC day/month.
    """

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2

    def __init__(
        self,
        coordinator: DataUpdateCoordinator[dict[str, Any]],
        spa: smarttub.Spa,
        period: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, spa, f"energy_{period}")
        self._period = period
        self._attr_translation_key = f"energy_{period}"
        if period != "yesterday":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    @override
    def native_value(self) -> float | None:
        """Return the energy usage in kWh."""
        return (self.controller.energy.get(self.spa.id) or {}).get(self._period)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return when the value was fetched."""
        energy = self.controller.energy.get(self.spa.id) or {}
        return {"utc_day": energy.get("day"), "updated": energy.get("updated")}
