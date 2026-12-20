"""ZONT Smart Local integration: local WebSocket connection to a ZONT controller.

The integration only reads data from the controller (req_ids / req_state)
and never sends any control commands (cmd).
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
    """Set up the integration from a config entry."""
    coordinator = ZontDataUpdateCoordinator(hass, entry)

    # First refresh: on failure HA retries the setup (ConfigEntryNotReady)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZontConfigEntry) -> bool:
    """Unload the integration."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
