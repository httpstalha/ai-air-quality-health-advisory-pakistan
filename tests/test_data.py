import statistics

import pytest

from air_quality_advisory.data import (
    CITY_PROFILES,
    city_rows,
    city_series,
    compare_cities,
    generate_dataset,
    latest_by_city,
    load_csv,
    write_csv,
)


def test_dataset_shape(dataset):
    assert len(dataset) == 180 * len(CITY_PROFILES)
    assert {row["city"] for row in dataset} == set(CITY_PROFILES)
    for row in dataset:
        assert 0 <= row["aqi"] <= 500
        assert row["pm25"] > 0


def test_dataset_is_deterministic():
    first = generate_dataset(days=30, seed=7)
    second = generate_dataset(days=30, seed=7)
    assert first == second
    assert generate_dataset(days=30, seed=8) != first


def test_winter_smog_worse_than_monsoon(dataset):
    lahore = city_rows(dataset, "Lahore")
    monsoon = [r["aqi"] for r in lahore if r["date"][5:7] in ("07", "08")]
    winter = [r["aqi"] for r in lahore if r["date"][5:7] in ("11", "12", "01")]
    assert statistics.mean(winter) > statistics.mean(monsoon)


def test_lahore_worse_than_islamabad_on_average(dataset):
    assert statistics.mean(city_series(dataset, "Lahore")) > statistics.mean(
        city_series(dataset, "Islamabad")
    )


def test_city_lookup_case_insensitive_and_unknown(dataset):
    assert city_series(dataset, "lahore") == city_series(dataset, "Lahore")
    with pytest.raises(ValueError):
        city_series(dataset, "Atlantis")


def test_generate_dataset_validation():
    with pytest.raises(ValueError):
        generate_dataset(days=0)
    with pytest.raises(ValueError):
        generate_dataset(cities=["Atlantis"])


def test_csv_round_trip(dataset, tmp_path):
    path = write_csv(dataset[:50], tmp_path / "sample.csv")
    loaded = load_csv(path)
    assert len(loaded) == 50
    assert loaded[0]["city"] == dataset[0]["city"]
    assert loaded[0]["aqi"] == dataset[0]["aqi"]


def test_latest_and_compare(dataset):
    latest = latest_by_city(dataset)
    assert set(latest) == set(CITY_PROFILES)
    ranking = compare_cities(dataset)
    assert len(ranking) == len(CITY_PROFILES)
    aqis = [entry["aqi"] for entry in ranking]
    assert aqis == sorted(aqis, reverse=True)
    assert all("pct_unhealthy_days" in entry for entry in ranking)
