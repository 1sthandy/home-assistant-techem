"""Sensor platform for Techem."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import TechemConfigEntry
from .api import ConsumptionRecord, ResidentialUnitData
from .const import (
    DOMAIN,
    SERVICE_HEATING,
    SERVICE_HOT_WATER,
    UNIT_HCU,
    UNIT_KWH,
    UNIT_M3,
)
from .coordinator import TechemDataUpdateCoordinator

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class TechemSensorEntityDescription(SensorEntityDescription):
    """Describe a Techem sensor."""

    service: str
    api_unit: str


SENSOR_DESCRIPTIONS: tuple[TechemSensorEntityDescription, ...] = (
    TechemSensorEntityDescription(
        key="hot_water_energy",
        translation_key="hot_water_energy",
        service=SERVICE_HOT_WATER,
        api_unit=UNIT_KWH,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=1,
    ),
    TechemSensorEntityDescription(
        key="hot_water_volume",
        translation_key="hot_water_volume",
        service=SERVICE_HOT_WATER,
        api_unit=UNIT_M3,
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=1,
    ),
    TechemSensorEntityDescription(
        key="heating_energy",
        translation_key="heating_energy",
        service=SERVICE_HEATING,
        api_unit=UNIT_KWH,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=1,
    ),
    TechemSensorEntityDescription(
        key="heating_units",
        translation_key="heating_units",
        service=SERVICE_HEATING,
        api_unit=UNIT_HCU,
        native_unit_of_measurement=UNIT_HCU,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=1,
        icon="mdi:radiator",
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass,
    entry: TechemConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Techem sensors from a config entry."""
    coordinator = entry.runtime_data.coordinator
    unit_ids = tuple(coordinator.data)
    async_add_entities(
        TechemSensor(coordinator, entry, unit_id, index, description)
        for index, unit_id in enumerate(unit_ids, start=1)
        for description in SENSOR_DESCRIPTIONS
    )


class TechemSensor(CoordinatorEntity[TechemDataUpdateCoordinator], SensorEntity):
    """A monthly Techem consumption sensor."""

    entity_description: TechemSensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TechemDataUpdateCoordinator,
        entry: TechemConfigEntry,
        unit_id: str,
        unit_index: int,
        description: TechemSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._unit_id = unit_id
        self._attr_unique_id = f"{unit_id}_{description.service}_{description.api_unit}"
        device_name = "Techem Verbrauch"
        if len(coordinator.data) > 1:
            device_name = f"{device_name} {unit_index}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, unit_id)},
            name=device_name,
            manufacturer="Techem",
            model="Mieterportal",
            configuration_url="https://mieter.techem.de/de",
        )

    @property
    def _unit_data(self) -> ResidentialUnitData | None:
        return self.coordinator.data.get(self._unit_id)

    @property
    def _record(self) -> ConsumptionRecord | None:
        unit_data = self._unit_data
        if unit_data is None:
            return None
        return unit_data.get_record(
            self.entity_description.service,
            self.entity_description.api_unit,
        )

    @property
    def native_value(self) -> Decimal | None:
        record = self._record
        return Decimal(str(record.amount)) if record is not None else None

    @property
    def last_reset(self) -> datetime | None:
        unit_data = self._unit_data
        if unit_data is None:
            return None
        try:
            return datetime.strptime(unit_data.period, "%Y-%m").replace(
                tzinfo=dt_util.UTC
            )
        except ValueError:
            return None

    @property
    def extra_state_attributes(self) -> dict[str, str | float]:
        unit_data = self._unit_data
        record = self._record
        attributes: dict[str, str | float] = {}
        if unit_data is not None:
            attributes["period"] = unit_data.period
        if record is not None:
            if record.status is not None:
                attributes["status"] = record.status
            if record.quality is not None:
                attributes["quality"] = record.quality
            if record.created_at is not None:
                attributes["created_at"] = record.created_at
        return attributes
