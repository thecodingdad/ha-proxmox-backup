"""Base entity for Proxmox Backup Server integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import PBSCoordinator

# HA 2026.8 replaced the identifier based `via_device` (removed in 2027.8)
# with the device registry id based `via_device_id`.
VIA_DEVICE_ID_SUPPORTED = "via_device_id" in DeviceInfo.__annotations__


class PBSEntity(CoordinatorEntity["PBSCoordinator"]):
    """Base entity for Proxmox Backup Server."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PBSCoordinator,
        device_info: DeviceInfo,
    ) -> None:
        """Initialize base entity."""
        super().__init__(coordinator)
        self._attr_device_info = device_info


def server_device_info(
    entry_id: str,
    host: str,
    port: int,
) -> DeviceInfo:
    """Return device info for the PBS server."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry_id}_server")},
        name=f"PBS ({host}:{port})",
        manufacturer="Proxmox",
        model="Backup Server",
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=f"https://{host}:{port}",
    )


@callback
def async_link_to_parent(
    hass: HomeAssistant,
    entry_id: str,
    device: DeviceInfo,
    parent: DeviceInfo,
) -> DeviceInfo:
    """Link device info to its parent device, registering the parent first."""
    if not VIA_DEVICE_ID_SUPPORTED:
        device["via_device"] = next(iter(parent["identifiers"]))  # type: ignore[typeddict-unknown-key]
        return device
    parent_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry_id, **parent
    )
    device["via_device_id"] = parent_device.id
    return device


@callback
def async_datastore_device_info(
    hass: HomeAssistant,
    entry_id: str,
    store: str,
    host: str,
    port: int,
) -> DeviceInfo:
    """Return device info for a datastore, linked to the server."""
    return async_link_to_parent(
        hass,
        entry_id,
        DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_datastore_{store}")},
            name=f"Datastore: {store}",
            manufacturer="Proxmox",
            model="PBS Datastore",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"https://{host}:{port}",
        ),
        server_device_info(entry_id, host, port),
    )


@callback
def async_guest_device_info(
    hass: HomeAssistant,
    entry_id: str,
    backup_type: str,
    backup_id: str,
    datastore: str,
    host: str,
    port: int,
) -> DeviceInfo:
    """Return device info for a VM/CT backup group, linked to its datastore."""
    label = "VM" if backup_type == "vm" else "CT"
    return async_link_to_parent(
        hass,
        entry_id,
        DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_guest_{backup_type}_{backup_id}")},
            name=f"{label} {backup_id} Backups",
            manufacturer="Proxmox",
            model=f"{label} Backup",
            entry_type=DeviceEntryType.SERVICE,
        ),
        async_datastore_device_info(hass, entry_id, datastore, host, port),
    )
