"""Бинарные сенсоры интеграции Zont Local: тревоги, аварии, состояния вкл/выкл."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ANALOG_ALARM_STATES,
    RADIO_ALARM_STATES,
    TYPE_ANALOG_INP,
    TYPE_BOILER_ADAPT,
    TYPE_RADIO_SENS,
    TYPE_TEMP_CIRCUIT,
    TYPE_TEMP_SENS_AN,
    TYPE_TEMP_SENS_DIG,
    TYPE_WEB_ELEM,
)
from .coordinator import ZontDataUpdateCoordinator
from .entity import ZontBaseEntity

_LOGGER = logging.getLogger(__name__)

DEFAULT_ALARM_STATES = ("Норма", "Сработал")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Создание бинарных сенсоров по данным первого опроса контроллера."""
    coordinator: ZontDataUpdateCoordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []

    for key, payload in coordinator.data.items():
        sensor_type = payload.get("type")
        name = payload.get("name") or key

        if sensor_type == TYPE_TEMP_CIRCUIT:
            if payload.get("stype") != 0:
                entities.append(
                    ZontFaultBinarySensor(coordinator, entry, key, f"{name}: авария", "f")
                )
        elif sensor_type in (TYPE_TEMP_SENS_DIG, TYPE_TEMP_SENS_AN):
            entities.append(
                ZontAlarmBinarySensor(
                    coordinator, entry, key, f"{name}: тревога", "trig", DEFAULT_ALARM_STATES
                )
            )
        elif sensor_type == TYPE_ANALOG_INP:
            stype = payload.get("stype")
            if stype in ANALOG_ALARM_STATES or payload.get("u") == 8:
                # Текстовое состояние устройства («Закрыто/Открыто», «Норма/Протечка»...)
                entities.append(
                    ZontAlarmBinarySensor(
                        coordinator,
                        entry,
                        key,
                        name,
                        "trig",
                        ANALOG_ALARM_STATES.get(stype, DEFAULT_ALARM_STATES),
                    )
                )
        elif sensor_type == TYPE_RADIO_SENS:
            stype = payload.get("stype")
            entities.append(
                ZontAlarmBinarySensor(
                    coordinator,
                    entry,
                    key,
                    f"{name}: тревога",
                    "trig",
                    RADIO_ALARM_STATES.get(stype, DEFAULT_ALARM_STATES),
                )
            )
        elif sensor_type == TYPE_WEB_ELEM:
            if payload.get("stype") in (1, 2):
                entities.append(
                    ZontSwitchStateBinarySensor(coordinator, entry, key, name)
                )
        elif sensor_type == TYPE_BOILER_ADAPT:
            entities.append(
                ZontFaultBinarySensor(coordinator, entry, key, f"{name}: ошибка", "state", 2)
            )
        else:
            _LOGGER.debug("Неизвестный тип устройства %s (%s), пропускаем", sensor_type, key)

    async_add_entities(entities)


class ZontAlarmBinarySensor(ZontBaseEntity, BinarySensorEntity):
    """Тревога/текстовое состояние устройства по полю trig (0/1)."""

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        field: str,
        states: tuple[str, str],
    ) -> None:
        """Инициализация с картой текстовых состояний."""
        super().__init__(coordinator, entry, key, name, unique_suffix="alarm")
        self._field = field
        self._states = states

    @property
    def is_on(self) -> bool | None:
        """True, если устройство сработало."""
        value = self.payload.get(self._field)
        return bool(value) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Атрибуты payload и текстовое состояние, как в WebUI."""
        attrs = self.payload_attributes(self._field)
        value = self.payload.get(self._field)
        if isinstance(value, int):
            attrs["состояние"] = self._states[1] if value else self._states[0]
        return attrs


class ZontFaultBinarySensor(ZontBaseEntity, BinarySensorEntity):
    """Авария (поле f контура) или ошибка адаптера котла (state == 2)."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        field: str,
        on_value: int = 1,
    ) -> None:
        """Инициализация с указанием поля и значения «авария»."""
        super().__init__(coordinator, entry, key, name, unique_suffix=f"fault-{field}")
        self._field = field
        self._on_value = on_value

    @property
    def is_on(self) -> bool | None:
        """True при аварии/ошибке."""
        value = self.payload.get(self._field)
        return value == self._on_value if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Атрибуты payload."""
        return self.payload_attributes(self._field)


class ZontSwitchStateBinarySensor(ZontBaseEntity, BinarySensorEntity):
    """Состояние веб-элемента-переключателя (stype 1/2), только чтение."""

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        """Инициализация."""
        super().__init__(coordinator, entry, key, name, unique_suffix="state")

    @property
    def is_on(self) -> bool | None:
        """True, если переключатель включён (s == 1)."""
        value = self.payload.get("s")
        return bool(value) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Атрибуты payload."""
        return self.payload_attributes("s")
