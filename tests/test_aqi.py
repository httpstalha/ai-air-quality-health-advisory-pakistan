import pytest

from air_quality_advisory.aqi import (
    BREAKPOINTS,
    category_for_aqi,
    compute_aqi,
    sub_index,
    truncate_concentration,
)
from tests.profiles import CLEAN_READINGS, SMOG_READINGS


@pytest.mark.parametrize(
    "pollutant,concentration,expected",
    [
        # Top of the Good band for every pollutant -> AQI 50.
        ("pm25", 12.0, 50),
        ("pm10", 54, 50),
        ("no2", 53, 50),
        ("so2", 35, 50),
        ("co", 4.4, 50),
        ("o3", 0.054, 50),
        # Top of Moderate -> 100.
        ("pm25", 35.4, 100),
        ("pm10", 154, 100),
        ("no2", 100, 100),
        ("so2", 75, 100),
        ("co", 9.4, 100),
        ("o3", 0.070, 100),
        # Top of USG -> 150.
        ("pm25", 55.4, 150),
        ("pm10", 254, 150),
        # Top of Unhealthy -> 200, Very Unhealthy -> 300.
        ("pm25", 150.4, 200),
        ("pm25", 250.4, 300),
        ("pm10", 354, 200),
        # Bottom of bands.
        ("pm25", 0.0, 0),
        ("pm25", 12.1, 51),
        ("pm25", 35.5, 101),
        ("pm25", 55.5, 151),
    ],
)
def test_sub_index_breakpoint_boundaries(pollutant, concentration, expected):
    assert sub_index(pollutant, concentration) == expected


def test_sub_index_interpolation_mid_band():
    # PM2.5 20.0: 51 + (49/23.3)*(20.0-12.1) = 67.6 -> 68
    assert sub_index("pm25", 20.0) == 68
    # PM10 100: 51 + (49/99)*(100-55) = 73.3 -> 73
    assert sub_index("pm10", 100) == 73


def test_sub_index_caps_at_500():
    assert sub_index("pm25", 900.0) == 500
    assert sub_index("pm10", 2000) == 500


def test_sub_index_truncates_not_rounds():
    # 12.09 truncates to 12.0 (Good, 50), it does not round up a band.
    assert truncate_concentration("pm25", 12.09) == 12.0
    assert sub_index("pm25", 12.09) == 50
    assert truncate_concentration("pm10", 54.9) == 54
    assert truncate_concentration("o3", 0.0549) == 0.054


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf")])
def test_sub_index_rejects_bad_concentrations(bad):
    with pytest.raises(ValueError):
        sub_index("pm25", bad)


def test_sub_index_rejects_unknown_pollutant():
    with pytest.raises(ValueError):
        sub_index("lead", 10.0)


def test_sub_index_accepts_label_style_names():
    assert sub_index("PM2.5", 12.0) == 50
    assert sub_index("PM10", 54) == 50


def test_every_pollutant_has_seven_bands():
    for pollutant, bands in BREAKPOINTS.items():
        assert len(bands) == 7, pollutant
        assert bands[0][2] == 0 and bands[-1][3] == 500


@pytest.mark.parametrize(
    "aqi,category,colour",
    [
        (0, "Good", "Green"),
        (50, "Good", "Green"),
        (51, "Moderate", "Yellow"),
        (100, "Moderate", "Yellow"),
        (101, "Unhealthy for Sensitive Groups", "Orange"),
        (150, "Unhealthy for Sensitive Groups", "Orange"),
        (151, "Unhealthy", "Red"),
        (200, "Unhealthy", "Red"),
        (201, "Very Unhealthy", "Purple"),
        (300, "Very Unhealthy", "Purple"),
        (301, "Hazardous", "Maroon"),
        (500, "Hazardous", "Maroon"),
    ],
)
def test_category_bands(aqi, category, colour):
    result = category_for_aqi(aqi)
    assert result.name == category
    assert result.colour == colour


def test_category_clamps_out_of_range():
    assert category_for_aqi(-20).name == "Good"
    assert category_for_aqi(9999).name == "Hazardous"


def test_compute_aqi_smog_day_dominant_pm25():
    result = compute_aqi(SMOG_READINGS)
    assert result.aqi == 199
    assert result.category == "Unhealthy"
    assert result.dominant_pollutant == "pm25"
    assert result.sub_indices["pm10"] == 138
    assert result.beyond_aqi is False


def test_compute_aqi_clean_day():
    result = compute_aqi(CLEAN_READINGS)
    assert result.category == "Good"
    assert result.aqi <= 50


def test_compute_aqi_ignores_none_and_requires_one_reading():
    assert compute_aqi({"pm25": 12.0, "pm10": None}).aqi == 50
    with pytest.raises(ValueError):
        compute_aqi({"pm25": None})
    with pytest.raises(ValueError):
        compute_aqi({})


def test_compute_aqi_beyond_aqi_flag():
    result = compute_aqi({"pm25": 800.0})
    assert result.aqi == 500
    assert result.beyond_aqi is True
    assert result.category == "Hazardous"


def test_compute_aqi_rejects_unknown_pollutant():
    with pytest.raises(ValueError):
        compute_aqi({"pm25": 10.0, "radon": 5.0})


def test_aqi_result_to_dict_shape():
    payload = compute_aqi(SMOG_READINGS).to_dict()
    assert payload["dominant_pollutant_label"] == "PM2.5"
    assert set(payload["sub_indices"]) == set(SMOG_READINGS)
