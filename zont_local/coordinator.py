"""Координатор обновления данных ZONT."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, TypeAlias

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ZontAuthError, ZontConnectionError, ZontError, async_get_state
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_ZontConfigEntry: TypeAlias = ConfigEntry["ZontDataUpdateCoordinator"]

_LOGGER = logging.getLogger(__name__)


class ZontDataUpdateCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Координатор: раз в DEFAULT_SCAN_INTERVAL опрашивает контроллер по WebSocket."""

    def __init__(self, hass: HomeAssistant, entry: _ZontConfigEntry) -> None:
        """Инициализация координатора."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.entry = entry
        self._host: str = entry.data[CONF_HOST]
        self._username: str = entry.data[CONF_USERNAME]
        self._password: str = entry.data[CONF_PASSWORD]

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Получить состояние всех устройств контроллера."""
        session = async_get_clientsession(self.hass)
        try:
            return await async_get_state(session, self._host, self._username, self._password)
        except ZontAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ZontConnectionError as err:
            raise UpdateFailed(str(err)) from err
        except ZontError as err:
            raise UpdateFailed(str(err)) from err
        except (TimeoutError, aiohttp.ClientError) as err:
            raise UpdateFailed(f"Ошибка связи с контроллером: {err}") from err
