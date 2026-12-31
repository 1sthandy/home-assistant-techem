"""Import Techem's monthly history as long-term statistics."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    statistics_during_period,
)
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util, slugify

from .api import UnitHistory
from .const import (
    DOMAIN,
    SERVICE_HEATING,
    SERVICE_HOT_WATER,
    UNIT_HCU,
    UNIT_KWH,
    UNIT_M3,
)

# service, API unit, German name, English name, unit, unit class
SERIES: tuple[tuple[str, str, str, str, str, str | None], ...] = (
    (
        SERVICE_HEATING,
        UNIT_KWH,
        "Heizung Energie",
        "heating energy",
        UnitOfEnergy.KILO_WATT_HOUR,
        "energy",
    ),
    (SERVICE_HEATING, UNIT_HCU, "Heizung Einheiten", "heating units", UNIT_HCU, None),
    (
        SERVICE_HOT_WATER,
        UNIT_KWH,
        "Warmwasser Energie",
        "hot water energy",
        UnitOfEnergy.KILO_WATT_HOUR,
        "energy",
    ),
    (
        SERVICE_HOT_WATER,
        UNIT_M3,
        "Warmwasser Volumen",
        "hot water volume",
        UnitOfVolume.CUBIC_METERS,
        "volume",
    ),
)


def build_statistics(
    months: Sequence[tuple[datetime, float]],
    existing: Sequence[Mapping[str, Any]],
) -> list[StatisticData]:
    """Turn monthly amounts (oldest first) into rows with a running sum.

    Techem only returns a limited number of months. The sum therefore continues
    from what is already stored before the first month returned now. Stored
    months that are missing from this answer keep their amount.
    """
    if not months:
        return []
    first = months[0][0].timestamp()
    total = 0.0
    amounts: dict[float, tuple[datetime, float]] = {}
    for row in existing:
        if row["start"] < first:
            total = row.get("sum") or 0.0
        else:
            start = datetime.fromtimestamp(row["start"], tz=timezone.utc)
            amounts[row["start"]] = (start, row.get("state") or 0.0)
    amounts.update({start.timestamp(): (start, amount) for start, amount in months})

    statistics: list[StatisticData] = []
    for _, (start, amount) in sorted(amounts.items()):
        total = round(total + amount, 3)
        statistics.append(StatisticData(start=start, state=amount, sum=total))
    return statistics


async def async_import_history(
    hass: HomeAssistant, history: Mapping[str, UnitHistory]
) -> None:
    """Import one external statistic per unit, service and unit of measurement."""
    time_zone = dt_util.get_default_time_zone()
    german = hass.config.language.startswith("de")

    for index, (unit_id, unit_history) in enumerate(history.items(), start=1):
        for service, api_unit, name_de, name_en, unit, unit_class in SERIES:
            months = [
                (
                    datetime.strptime(data.period, "%Y-%m").replace(tzinfo=time_zone),
                    record.amount,
                )
                for data in unit_history.months
                if (record := data.get_record(service, api_unit)) is not None
            ]
            if not months:
                continue

            statistic_id = (
                f"{DOMAIN}:{slugify(unit_id)}_{service.lower()}_{api_unit.lower()}"
            )
            existing = await get_instance(hass).async_add_executor_job(
                statistics_during_period,
                hass,
                dt_util.utc_from_timestamp(0),
                None,
                {statistic_id},
                "hour",
                None,
                {"state", "sum"},
            )
            name = f"Techem {name_de if german else name_en}"
            if len(history) > 1:
                name = f"{name} {index}"
            async_add_external_statistics(
                hass,
                StatisticMetaData(
                    mean_type=StatisticMeanType.NONE,
                    has_sum=True,
                    name=name,
                    source=DOMAIN,
                    statistic_id=statistic_id,
                    unit_class=unit_class,
                    unit_of_measurement=unit,
                ),
                build_statistics(months, existing.get(statistic_id, [])),
            )
