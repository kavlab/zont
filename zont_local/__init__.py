"""Интеграция Zont Local: локальное подключение к контроллеру ZONT по WebSocket.

Интеграция только читает данные контроллера (req_ids / req_state)
и не отправляет никаких управляющих команд.
"""

from __future__ import annotations

from typing import TypeAlias

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import ZontDataUpdateCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

ZontConfigEntry: TypeAlias = ConfigEntry[ZontDataUpdateCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: ZontConfigEntry) -> bool:
    """Настройка интеграции из записи конфигурации."""
    coordinator = ZontDataUpdateCoordinator(hass, entry)

    # Первое обновление: при ошибке HA сам повторит запуск (ConfigEntryNotReady)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZontConfigEntry) -> bool:
    """Выгрузка интеграции."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
