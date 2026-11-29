"""Recorded activities of one week, shared by the load and daily loop scenarios."""

from datetime import date

RECORDED_WEEK = ("run_with_heart_rate", "run_without_heart_rate", "virtual_ride", "pool_swim")
"""Recorded activities of 2 to 5 January 2030 (shifted dates), all plausible."""

VIRTUAL_RIDE = "virtual_ride"
"""Recorded indoor ride of Friday 4 January 2030 (shifted date)."""

VIRTUAL_RIDE_DAY = date(2030, 1, 4)
"""Day of that ride."""
