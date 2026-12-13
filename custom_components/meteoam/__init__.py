"""The MeteoAM component."""

from __future__ import annotations

import logging

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_STATION_OBSERVATIONS,
    CONF_TRACK_HOME,
    DEFAULT_HOME_LATITUDE,
    DEFAULT_HOME_LONGITUDE,
    DOMAIN,
)
from .coordinator import (
    MeteoAMConfigEntry,
    MeteoAMDataUpdateCoordinator,
    MeteoAMStationCoordinator,
)

PLATFORMS = [Platform.WEATHER, Platform.SENSOR]

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, config_entry: MeteoAMConfigEntry
) -> bool:
    """Set up MeteoAM as config entry."""
    # Don't setup if tracking home location and latitude or longitude isn't set.
    # Also, filters out our onboarding default location.
    if config_entry.data.get(CONF_TRACK_HOME, False) and (
        (not hass.config.latitude and not hass.config.longitude)
        or (
            hass.config.latitude == DEFAULT_HOME_LATITUDE
            and hass.config.longitude == DEFAULT_HOME_LONGITUDE
        )
    ):
        _LOGGER.warning(
            "Skip setting up MeteoAM integration; No Home location has been set"
        )
        return False

    coordinator = MeteoAMDataUpdateCoordinator(hass, config_entry)
    await coordinator.async_config_entry_first_refresh()

    if config_entry.data.get(CONF_TRACK_HOME, False):
        coordinator.track_home()

    config_entry.runtime_data = coordinator

    config_entry.async_on_unload(coordinator.untrack_home)

    if config_entry.data.get(CONF_STATION_OBSERVATIONS, False):
        coordinator.station = MeteoAMStationCoordinator(hass, config_entry)
        # Optional observations must not prevent forecast setup during an outage.
        await coordinator.station.async_refresh()
        if config_entry.data.get(CONF_TRACK_HOME, False):
            coordinator.station.track_home()
        config_entry.async_on_unload(coordinator.station.untrack_home)

    await hass.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)

    cleanup_old_device(hass, config_entry.entry_id)

    return True


async def async_unload_entry(
    hass: HomeAssistant, config_entry: MeteoAMConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(config_entry, PLATFORMS)


def cleanup_old_device(hass: HomeAssistant, entry_id: str) -> None:
    """Cleanup device without proper device identifier."""
    device_reg = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_reg, entry_id):
        if device.identifiers == {(DOMAIN,)}:
            _LOGGER.debug("Removing improper device %s", device.name)
            device_reg.async_remove_device(device.id)
