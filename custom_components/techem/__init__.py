"""The Techem integration."""

from __future__ import annotations

from dataclasses import dataclass

from aiohttp import ClientTimeout, CookieJar
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import TechemApiClient, TechemAuthenticationError, TechemError
from .const import CONF_EMAIL
from .coordinator import TechemDataUpdateCoordinator

PLATFORMS = [Platform.SENSOR]


@dataclass(slots=True)
class TechemRuntimeData:
    """Runtime data for a Techem config entry."""

    client: TechemApiClient
    coordinator: TechemDataUpdateCoordinator


type TechemConfigEntry = ConfigEntry[TechemRuntimeData]


def create_client(hass: HomeAssistant, email: str, password: str) -> TechemApiClient:
    """Create a Techem client with an isolated OAuth cookie jar."""
    # Azure B2C uses cookie names containing "|"; quoting them breaks login.
    session = async_create_clientsession(
        hass,
        cookie_jar=CookieJar(quote_cookie=False),
        timeout=ClientTimeout(total=30),
    )
    return TechemApiClient(session, email, password)


async def async_setup_entry(hass: HomeAssistant, entry: TechemConfigEntry) -> bool:
    """Set up Techem from a config entry."""
    client = create_client(
        hass,
        entry.data[CONF_EMAIL],
        entry.data[CONF_PASSWORD],
    )
    try:
        await client.async_authenticate()
    except TechemAuthenticationError as err:
        await client.async_close()
        raise ConfigEntryAuthFailed from err
    except TechemError as err:
        await client.async_close()
        raise ConfigEntryNotReady from err

    coordinator = TechemDataUpdateCoordinator(hass, entry, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except (ConfigEntryAuthFailed, ConfigEntryNotReady):
        await client.async_close()
        raise
    entry.runtime_data = TechemRuntimeData(client=client, coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TechemConfigEntry) -> bool:
    """Unload a Techem config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.client.async_close()
    return unload_ok
