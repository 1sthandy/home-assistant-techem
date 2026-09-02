"""Diagnostics support for Techem."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD
from homeassistant.core import HomeAssistant

from . import TechemConfigEntry
from .const import CONF_EMAIL

TO_REDACT = {CONF_EMAIL, CONF_PASSWORD}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TechemConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics for a config entry."""
    coordinator = entry.runtime_data.coordinator
    return {
        "config_entry": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "units": [
            {
                "period": unit.period,
                "records": [
                    {
                        "service": record.service,
                        "unit": record.unit,
                        "amount": record.amount,
                        "status": record.status,
                        "quality": record.quality,
                        "created_at": record.created_at,
                    }
                    for record in unit.records
                ],
            }
            for unit in (coordinator.data or {}).values()
        ],
    }
