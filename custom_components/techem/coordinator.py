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
    UnitHistory,
)
from .const import UPDATE_INTERVAL
from .history import async_import_history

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
            history = await self.client.async_get_consumption_history()
        except TechemAuthenticationError as err:
            raise ConfigEntryAuthFailed from err
        except TechemConnectionError as err:
            raise UpdateFailed(f"Error communicating with Techem: {err}") from err
        except TechemError as err:
            raise UpdateFailed(f"Invalid response from Techem: {err}") from err

        await self._async_import_history(history)
        return {unit_id: unit.latest for unit_id, unit in history.items()}

    async def _async_import_history(self, history: dict[str, UnitHistory]) -> None:
        """Write the monthly history to the statistics without failing sensors."""
        try:
            await async_import_history(self.hass, history)
        except Exception:  # The current sensors must survive a statistics problem.
            _LOGGER.exception("Unable to import the Techem consumption history")
