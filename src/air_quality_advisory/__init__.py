"""AI Air Quality Health Advisory for Pakistan.

Offline, explainable AQI calculation (US EPA breakpoints), health
advisory in English + Roman Urdu, and a pure-Python next-day forecast.
Synthetic demo data only - not official monitoring, not medical advice.
"""

from .advisory import get_advisory, guidance_for_group
from .aqi import category_for_aqi, compute_aqi, sub_index
from .forecast import forecast_next_day, rank_cities, summarize_series

__version__ = "0.1.0"

__all__ = [
    "category_for_aqi",
    "compute_aqi",
    "forecast_next_day",
    "get_advisory",
    "guidance_for_group",
    "rank_cities",
    "sub_index",
    "summarize_series",
    "__version__",
]
