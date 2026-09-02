"""Data update coordinator for Techem."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ResidentialUnitData,
    TechemApiClient,
    TechemAuthenticationError,
    TechemConnectionError,
    TechemError,
)
from .const import UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


class TechemDataUpdateCoordinator(
    DataUpdateCoordinator[dict[str, ResidentialUnitData]]
):
    """Coordinate Techem cloud updates."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: TechemApiClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="Techem consumption",
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, ResidentialUnitData]:
        try:
            return await self.client.async_get_latest_consumption()
        except TechemAuthenticationError as err:
            raise ConfigEntryAuthFailed from err
        except TechemConnectionError as err:
            raise UpdateFailed(f"Error communicating with Techem: {err}") from err
        except TechemError as err:
            raise UpdateFailed(f"Invalid response from Techem: {err}") from err
