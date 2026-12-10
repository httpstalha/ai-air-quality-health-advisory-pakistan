import pytest

from air_quality_advisory.forecast import (
    Weather,
    ewma,
    forecast_next_day,
    linear_trend,
    rank_cities,
    summarize_series,
    weather_adjustment,
)
from tests.profiles import FLAT_HISTORY, RISING_HISTORY


def test_ewma_weights_recent_days_more():
    assert ewma([100.0], alpha=0.5) == 100.0
    assert ewma([0.0, 100.0], alpha=0.5) == 50.0
    assert ewma([100.0, 100.0, 100.0]) == 100.0


def test_ewma_validation():
    with pytest.raises(ValueError):
        ewma([])
    with pytest.raises(ValueError):
        ewma([1.0], alpha=0)


def test_linear_trend():
    assert linear_trend([100.0, 110.0, 120.0]) == pytest.approx(10.0)
    assert linear_trend([120.0, 110.0, 100.0]) == pytest.approx(-10.0)
    assert linear_trend([100.0]) == 0.0


def test_forecast_flat_history_stays_flat_without_weather():
    result = forecast_next_day(FLAT_HISTORY)
    assert result.predicted_aqi == 150
    assert result.low < 150 < result.high
    assert result.weather_factor == 1.0


def test_forecast_rising_history_predicts_above_ewma():
    result = forecast_next_day(RISING_HISTORY)
    assert result.trend_per_day > 0
    assert result.predicted_aqi > result.base_ewma
    assert any("rising" in f for f in result.factors_en)
    assert any("barh raha" in f for f in factors_ur(result))


def factors_ur(result):
    return result.factors_roman_urdu


def test_wind_and_rain_lower_the_forecast():
    calm = forecast_next_day(FLAT_HISTORY, weather=Weather(wind_kmh=2))
    windy = forecast_next_day(FLAT_HISTORY, weather=Weather(wind_kmh=30))
    rainy = forecast_next_day(FLAT_HISTORY, weather=Weather(rain_mm=10))
    assert windy.predicted_aqi < calm.predicted_aqi
    assert rainy.predicted_aqi < forecast_next_day(FLAT_HISTORY).predicted_aqi


def test_humidity_cold_and_inversion_raise_the_forecast():
    base = forecast_next_day(FLAT_HISTORY).predicted_aqi
    humid = forecast_next_day(FLAT_HISTORY, weather=Weather(humidity_pct=95))
    cold = forecast_next_day(FLAT_HISTORY, weather=Weather(temp_c=2))
    inversion = forecast_next_day(FLAT_HISTORY, weather=Weather(inversion=True))
    assert humid.predicted_aqi > base
    assert cold.predicted_aqi > base
    assert inversion.predicted_aqi > base


def test_weather_factor_is_clamped():
    factor, _, _ = weather_adjustment(
        Weather(wind_kmh=0, humidity_pct=100, temp_c=-10, inversion=True)
    )
    assert factor <= 1.45
    factor, _, _ = weather_adjustment(Weather(wind_kmh=80, rain_mm=50))
    assert factor >= 0.55


def test_weather_accepts_plain_dict():
    result = forecast_next_day(FLAT_HISTORY, weather={"wind_kmh": 30})
    assert result.predicted_aqi < 150


def test_forecast_band_widens_with_jumpy_history():
    calm = forecast_next_day([150.0] * 10)
    jumpy = forecast_next_day([80.0, 260.0, 90.0, 280.0, 100.0, 250.0])
    assert (jumpy.high - jumpy.low) > (calm.high - calm.low)
    assert jumpy.confidence in {"medium", "low"}


def test_forecast_validation():
    with pytest.raises(ValueError):
        forecast_next_day([])
    with pytest.raises(ValueError):
        forecast_next_day([100.0, -5.0])


def test_forecast_caps_at_500():
    result = forecast_next_day([480.0, 490.0, 500.0], weather=Weather(inversion=True))
    assert result.predicted_aqi <= 500
    assert result.high <= 500


def test_summarize_series_stats_and_streaks():
    summary = summarize_series([50, 120, 130, 140, 60, 200, 210], label="Lahore")
    assert summary["days"] == 7
    assert summary["max_aqi"] == 210
    assert summary["min_aqi"] == 50
    assert summary["latest_aqi"] == 210
    assert summary["pct_unhealthy_days"] == pytest.approx(71.4, abs=0.1)
    assert summary["longest_unhealthy_streak"] == 3
    assert summary["current_unhealthy_streak"] == 2
    assert summary["category_counts"]["Unhealthy"] == 1
    assert summary["category_counts"]["Very Unhealthy"] == 1
    assert summary["category_counts"]["Unhealthy for Sensitive Groups"] == 3


def test_summarize_series_empty_raises():
    with pytest.raises(ValueError):
        summarize_series([])


def test_rank_cities_worst_first():
    ranked = rank_cities({"Islamabad": 90, "Lahore": 265, "Karachi": 160})
    assert [r["city"] for r in ranked] == ["Lahore", "Karachi", "Islamabad"]
    assert ranked[0]["rank"] == 1
    assert ranked[0]["category"] == "Very Unhealthy"
    assert ranked[0]["colour"] == "Purple"
