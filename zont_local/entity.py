"""Базовая сущность интеграции Zont Local."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZontDataUpdateCoordinator


class ZontBaseEntity(CoordinatorEntity[ZontDataUpdateCoordinator]):
    """Базовый класс сущностей ZONT с device_info и доступностью по полю a."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        unique_suffix: str | None = None,
    ) -> None:
        """Инициализация сущности.

        key — ключ payload в данных координатора ("<тип>_<id>").
        unique_suffix — суффикс unique_id для дополнительных сущностей одного устройства.
        """
        super().__init__(coordinator)
        self._entry = entry
        self._key = key
        unique_id = f"{entry.entry_id}-{key}"
        if unique_suffix:
            unique_id += f"-{unique_suffix}"
        self._attr_unique_id = unique_id
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"ZONT ({entry.data[CONF_HOST]})",
            manufacturer="Microline",
            model="ZONT Smart New",
        )

    @property
    def payload(self) -> dict[str, Any]:
        """Payload устройства из данных координатора."""
        return self.coordinator.data.get(self._key, {})

    @property
    def available(self) -> bool:
        """Сущность доступна, если контроллер ответил и устройство на связи (a != 0)."""
        available = super().available and self._key in self.coordinator.data
        if available and "a" in self.payload:
            # a == 0 означает «нет связи» с устройством (как в JS WebUI)
            return self.payload["a"] != 0
        return available

    def payload_attributes(self, *excluded: str) -> dict[str, Any]:
        """Дополнительные атрибуты из payload (без служебных и значимых полей)."""
        service = {"id", "type", "name", *excluded}
        return {k: v for k, v in self.payload.items() if k not in service}
