"""Sensors for the ZONT Smart Local integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfPressure,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ANALOG_ALARM_STATES,
    ANALOG_UNITS,
    BOILER_STATE_MAP,
    BOILER_STATE_OPTIONS,
    NO_TEMPERATURE,
    TYPE_ANALOG_INP,
    TYPE_BOILER_ADAPT,
    TYPE_HEAT_MODE,
    TYPE_RADIO_SENS,
    TYPE_TEMP_CIRCUIT,
    TYPE_TEMP_SENS_AN,
    TYPE_TEMP_SENS_DIG,
    TYPE_WEB_ELEM,
)
from .coordinator import ZontDataUpdateCoordinator
from .entity import ZontBaseEntity

_LOGGER = logging.getLogger(__name__)

# Device classes for known analog input units
ANALOG_DEVICE_CLASSES: dict[int, SensorDeviceClass] = {
    0: SensorDeviceClass.VOLTAGE,   # V
    2: SensorDeviceClass.PRESSURE,  # bar
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create sensors from the first controller poll."""
    coordinator: ZontDataUpdateCoordinator = entry.runtime_data
    entities: list[SensorEntity] = []

    for key, payload in coordinator.data.items():
        sensor_type = payload.get("type")
        name = payload.get("name") or key

        if sensor_type == TYPE_TEMP_CIRCUIT:
            entities.extend(_circuit_entities(coordinator, entry, key, name, payload))
        elif sensor_type in (TYPE_TEMP_SENS_DIG, TYPE_TEMP_SENS_AN):
            entities.append(ZontTemperatureSensor(coordinator, entry, key, name, "t"))
        elif sensor_type == TYPE_ANALOG_INP:
            stype = payload.get("stype")
            if stype in ANALOG_ALARM_STATES or payload.get("u") == 8:
                # The value is displayed as a text state ("Normal"/"Leak" etc.),
                # so the entity is created by the binary_sensor platform.
                continue
            entities.append(ZontAnalogSensor(coordinator, entry, key, name))
        elif sensor_type == TYPE_RADIO_SENS:
            entities.extend(_radio_entities(coordinator, entry, key, name, payload))
        elif sensor_type == TYPE_WEB_ELEM:
            entities.extend(_web_elem_entities(coordinator, entry, key, name, payload))
        elif sensor_type == TYPE_BOILER_ADAPT:
            entities.extend(_boiler_entities(coordinator, entry, key, name, payload))
        elif sensor_type == TYPE_HEAT_MODE:
            # Modes carry no state in the payload; the active mode is visible
            # in the circuit (m_id field) via ZontCircuitModeSensor
            continue
        else:
            _LOGGER.debug("Unknown device type %s (%s), skipping", sensor_type, key)

    async_add_entities(entities)


def _circuit_entities(
    coordinator: ZontDataUpdateCoordinator,
    entry: ConfigEntry,
    key: str,
    name: str,
    payload: dict[str, Any],
) -> list[SensorEntity]:
    """Heating circuit entities."""
    if payload.get("stype") == 0:
        # Circuit is not configured — the WebUI hides it
        return []
    entities: list[SensorEntity] = [
        ZontTemperatureSensor(coordinator, entry, key, name, "c")
    ]
    if "s" in payload:
        entities.append(
            ZontTemperatureSensor(
                coordinator, entry, key, f"{name}: target", "s", unique_suffix="target"
            )
        )
    if payload.get("m_id"):
        entities.append(ZontCircuitModeSensor(coordinator, entry, key, f"{name}: mode"))
    return entities


def _radio_entities(
    coordinator: ZontDataUpdateCoordinator,
    entry: ConfigEntry,
    key: str,
    name: str,
    payload: dict[str, Any],
) -> list[SensorEntity]:
    """Radio sensor entities: temperature, humidity, battery, signal."""
    entities: list[SensorEntity] = []
    temperature = payload.get("t")
    if temperature is not None and temperature < 6000:
        # t >= 6000 means there is no temperature sensor (the WebUI hides it)
        entities.append(ZontTemperatureSensor(coordinator, entry, key, name, "t"))
    if payload.get("h"):
        entities.append(ZontRadioHumiditySensor(coordinator, entry, key, f"{name}: humidity"))
    entities.append(ZontRadioBatterySensor(coordinator, entry, key, f"{name}: battery"))
    entities.append(ZontRadioSignalSensor(coordinator, entry, key, f"{name}: signal"))
    return entities


def _web_elem_entities(
    coordinator: ZontDataUpdateCoordinator,
    entry: ConfigEntry,
    key: str,
    name: str,
    payload: dict[str, Any],
) -> list[SensorEntity]:
    """Web element entities."""
    stype = payload.get("stype")
    if stype == 0:
        return [ZontWebElemTextSensor(coordinator, entry, key, name)]
    if stype == 3:
        return [
            ZontWebElemAnalogOutSensor(coordinator, entry, key, f"{name}: output")
        ]
    # stype 1/2 (switches) — the state entity is created by the binary_sensor platform
    return []


def _boiler_entities(
    coordinator: ZontDataUpdateCoordinator,
    entry: ConfigEntry,
    key: str,
    name: str,
    payload: dict[str, Any],
) -> list[SensorEntity]:
    """Boiler adapter (digital bus) entities."""
    entities: list[SensorEntity] = []
    for field, title in (("water", "supply"), ("return", "return"), ("dhw", "DHW")):
        if field in payload:
            entities.append(
                ZontTemperatureSensor(
                    coordinator, entry, key, f"{name}: {title}", field, unique_suffix=field
                )
            )
    if "modul" in payload:
        entities.append(ZontBoilerModulationSensor(coordinator, entry, key, f"{name}: modulation"))
    if "press" in payload:
        entities.append(ZontBoilerPressureSensor(coordinator, entry, key, f"{name}: pressure"))
    if "err" in payload:
        entities.append(ZontBoilerErrorSensor(coordinator, entry, key, f"{name}: error code"))
    if "state" in payload:
        entities.append(ZontBoilerStateSensor(coordinator, entry, key, f"{name}: state"))
    return entities


def _to_float(value: Any) -> float | None:
    """Safe float conversion."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class ZontTemperatureSensor(ZontBaseEntity, SensorEntity):
    """Temperature: circuits (c), target (s), sensors (t), boiler adapter."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        field: str,
        unique_suffix: str | None = None,
    ) -> None:
        """Initialize with the payload field to read."""
        super().__init__(coordinator, entry, key, name, unique_suffix)
        self._field = field

    @property
    def native_value(self) -> float | None:
        """Temperature value; None when no sensor is attached (-273)."""
        value = _to_float(self.payload.get(self._field))
        if value is None or value == NO_TEMPERATURE:
            return None
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes(self._field)


class ZontAnalogSensor(ZontBaseEntity, SensorEntity):
    """Analog input value with the unit of measurement from the WebUI."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize and pick the unit of measurement."""
        super().__init__(coordinator, entry, key, name)
        unit_index = self.payload.get("u")
        if isinstance(unit_index, int) and 0 <= unit_index < len(ANALOG_UNITS):
            self._attr_native_unit_of_measurement = ANALOG_UNITS[unit_index]
            self._attr_device_class = ANALOG_DEVICE_CLASSES.get(unit_index)
        else:
            self._attr_native_unit_of_measurement = None
            self._attr_device_class = None

    @property
    def native_value(self) -> float | None:
        """Numeric input value."""
        return _to_float(self.payload.get("v"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("v")


class ZontCircuitModeSensor(ZontBaseEntity, SensorEntity):
    """Active heating mode of a circuit (from m_id, resolved via heat_mode data)."""

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="mode")

    @property
    def native_value(self) -> str | None:
        """Name of the active mode."""
        mode_id = self.payload.get("m_id")
        if not mode_id:
            return None
        for item in self.coordinator.data.values():
            if item.get("type") == TYPE_HEAT_MODE and item.get("id") == mode_id:
                return item.get("name")
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes()


class ZontRadioHumiditySensor(ZontBaseEntity, SensorEntity):
    """Radio sensor humidity."""

    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="humidity")

    @property
    def native_value(self) -> float | None:
        """Humidity, %."""
        return _to_float(self.payload.get("h"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("h")


class ZontRadioBatterySensor(ZontBaseEntity, SensorEntity):
    """Radio sensor battery."""

    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="battery")

    @property
    def native_value(self) -> float | None:
        """Battery voltage, V."""
        return _to_float(self.payload.get("b"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("b")


class ZontRadioSignalSensor(ZontBaseEntity, SensorEntity):
    """Radio sensor signal level, dBm (conversion as in the WebUI JS)."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = "dBm"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="signal")

    @property
    def native_value(self) -> int | None:
        """Signal level, dBm."""
        raw = self.payload.get("r")
        if not isinstance(raw, int):
            return None
        return (raw - 256) / 2 - 73 if raw >= 128 else raw / 2 - 73

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("r")


class ZontWebElemTextSensor(ZontBaseEntity, SensorEntity):
    """Text value of a web element (stype 0)."""

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name)

    @property
    def native_value(self) -> str | None:
        """Web element text."""
        value = self.payload.get("t")
        return str(value) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("t")


class ZontWebElemAnalogOutSensor(ZontBaseEntity, SensorEntity):
    """Analog output value of a web element (stype 3), V."""

    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="output")

    @property
    def native_value(self) -> float | None:
        """Output value, V (s is stored in tenths of a volt)."""
        value = _to_float(self.payload.get("s"))
        return value / 10 if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("s", "min", "max")


class ZontBoilerModulationSensor(ZontBaseEntity, SensorEntity):
    """Boiler burner modulation, %."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="modulation")

    @property
    def native_value(self) -> float | None:
        """Modulation, %."""
        return _to_float(self.payload.get("modul"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("modul")


class ZontBoilerPressureSensor(ZontBaseEntity, SensorEntity):
    """Boiler system pressure."""

    _attr_device_class = SensorDeviceClass.PRESSURE
    _attr_native_unit_of_measurement = UnitOfPressure.BAR
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="pressure")

    @property
    def native_value(self) -> float | None:
        """Pressure, bar."""
        return _to_float(self.payload.get("press"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("press")


class ZontBoilerErrorSensor(ZontBaseEntity, SensorEntity):
    """Boiler/adapter error code."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="error-code")

    @property
    def native_value(self) -> int | None:
        """Error code (0 — no error)."""
        value = self.payload.get("err")
        return int(value) if isinstance(value, (int, float)) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("err")


class ZontBoilerStateSensor(ZontBaseEntity, SensorEntity):
    """Boiler adapter state: off / on / error (enum with translations)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = BOILER_STATE_OPTIONS
    _attr_translation_key = "boiler_state"

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, key, name, unique_suffix="state")
        self._attr_translation_placeholders = {"name": name}

    @property
    def native_value(self) -> str | None:
        """Adapter state."""
        return BOILER_STATE_MAP.get(self.payload.get("state"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Extra payload attributes."""
        return self.payload_attributes("state")
