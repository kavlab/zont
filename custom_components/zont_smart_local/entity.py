"""Base entity for the ZONT Smart Local integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZontDataUpdateCoordinator


class ZontBaseEntity(CoordinatorEntity[ZontDataUpdateCoordinator]):
    """Base ZONT entity with device_info and availability based on the "a" field."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ZontDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        unique_suffix: str | None = None,
    ) -> None:
        """Initialize the entity.

        key — payload key in the coordinator data ("<type>_<id>").
        unique_suffix — unique_id suffix for extra entities of the same device.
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
        """Device payload from the coordinator data."""
        return self.coordinator.data.get(self._key, {})

    @property
    def available(self) -> bool:
        """Entity is available when the controller answered and the device is online (a != 0)."""
        available = super().available and self._key in self.coordinator.data
        if available and "a" in self.payload:
            # a == 0 means "no communication" with the device (as in the WebUI JS)
            return self.payload["a"] != 0
        return available

    def payload_attributes(self, *excluded: str) -> dict[str, Any]:
        """Extra attributes from the payload (without service and value fields)."""
        service = {"id", "type", "name", *excluded}
        return {k: v for k, v in self.payload.items() if k not in service}
