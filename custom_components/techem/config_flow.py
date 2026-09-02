"""Config flow for Techem."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from aiohttp import ClientTimeout, CookieJar
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    TechemApiClient,
    TechemAuthenticationError,
    TechemConnectionError,
    TechemNoUnitsError,
    TechemResponseError,
)
from .const import CONF_EMAIL, DOMAIN

_LOGGER = logging.getLogger(__name__)


def _credentials_schema(
    defaults: dict[str, str] | None = None,
) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_EMAIL, default=defaults.get(CONF_EMAIL, "")
            ): TextSelector(
                TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
            ),
            vol.Required(CONF_PASSWORD): TextSelector(
                TextSelectorConfig(
                    type=TextSelectorType.PASSWORD,
                    autocomplete="current-password",
                )
            ),
        }
    )


class TechemConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Techem."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._reauth_entry: ConfigEntry | None = None

    async def _async_validate(self, user_input: dict[str, Any]) -> tuple[str, str]:
        # Azure B2C uses cookie names containing "|"; quoting them breaks login.
        session = async_create_clientsession(
            self.hass,
            cookie_jar=CookieJar(quote_cookie=False),
            timeout=ClientTimeout(total=30),
        )
        client = TechemApiClient(
            session,
            str(user_input[CONF_EMAIL]),
            str(user_input[CONF_PASSWORD]),
        )
        try:
            account = await client.async_authenticate()
            return account.user_id, account.email
        finally:
            await client.async_close()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_EMAIL] = str(user_input[CONF_EMAIL]).strip()
            try:
                user_id, account_email = await self._async_validate(user_input)
            except TechemAuthenticationError:
                errors["base"] = "invalid_auth"
            except TechemNoUnitsError:
                errors["base"] = "no_units"
            except TechemConnectionError:
                errors["base"] = "cannot_connect"
            except TechemResponseError:
                _LOGGER.exception("Unexpected response while configuring Techem")
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error while configuring Techem")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=account_email, data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=_credentials_schema(
                {CONF_EMAIL: str((user_input or {}).get(CONF_EMAIL, ""))}
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Start reauthentication."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None:
            return self.async_abort(reason="reauth_entry_missing")
        self._reauth_entry = entry
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate new credentials and reload the entry."""
        entry = self._reauth_entry
        if entry is None:
            return self.async_abort(reason="reauth_entry_missing")
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_EMAIL] = str(user_input[CONF_EMAIL]).strip()
            try:
                user_id, _ = await self._async_validate(user_input)
            except TechemAuthenticationError:
                errors["base"] = "invalid_auth"
            except TechemNoUnitsError:
                errors["base"] = "no_units"
            except TechemConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error while reauthenticating Techem")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_id)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates=user_input,
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_credentials_schema({CONF_EMAIL: str(entry.data[CONF_EMAIL])}),
            errors=errors,
        )
