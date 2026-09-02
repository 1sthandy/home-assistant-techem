"""Constants for the Techem integration."""

from datetime import timedelta

DOMAIN = "techem"
PLATFORMS = ["sensor"]

CONF_EMAIL = "email"

UPDATE_INTERVAL = timedelta(hours=12)

SERVICE_HOT_WATER = "HOT_WATER"
SERVICE_HEATING = "HEATING"
UNIT_KWH = "KWH"
UNIT_M3 = "M3"
UNIT_HCU = "HCU"
