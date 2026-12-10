import re

import pytest

from air_quality_advisory.advisory import (
    GROUPS,
    all_categories,
    get_advisory,
    guidance_for_group,
)

CATEGORY_AQIS = [25, 75, 125, 175, 250, 400]
URDU_SCRIPT = re.compile(r"[\u0600-\u06FF]")


@pytest.mark.parametrize("aqi", CATEGORY_AQIS)
def test_every_category_has_complete_advice(aqi):
    advisory = get_advisory(aqi)
    assert advisory.headline_en
    assert advisory.headline_roman_urdu
    assert advisory.mask_en and advisory.mask_roman_urdu
    assert advisory.indoor_en and advisory.indoor_roman_urdu
    assert advisory.school_en and advisory.school_roman_urdu
    assert set(advisory.group_guidance) == set(GROUPS)
    assert all(advisory.group_guidance.values())


@pytest.mark.parametrize("aqi", CATEGORY_AQIS)
def test_roman_urdu_never_uses_urdu_script(aqi):
    advisory = get_advisory(aqi)
    for text in (
        advisory.headline_roman_urdu,
        advisory.mask_roman_urdu,
        advisory.indoor_roman_urdu,
        advisory.school_roman_urdu,
    ):
        assert not URDU_SCRIPT.search(text)


def test_good_day_no_mask_needed():
    assert "No mask" in get_advisory(30).mask_en


def test_unhealthy_day_recommends_n95():
    advisory = get_advisory(180)
    assert "N95" in advisory.mask_en
    assert "N95" in advisory.mask_roman_urdu


def test_hazardous_day_school_closure_guidance():
    assert "closed" in get_advisory(350).school_en.lower()


def test_guidance_for_group_and_aliases():
    assert guidance_for_group(180, "children")
    assert guidance_for_group(180, "asthma") == guidance_for_group(180, "respiratory")
    assert guidance_for_group(180, "outdoor workers") == guidance_for_group(
        180, "outdoor_workers"
    )


def test_guidance_for_unknown_group_raises():
    with pytest.raises(ValueError):
        guidance_for_group(180, "aliens")


def test_advisory_to_dict_has_disclaimer():
    payload = get_advisory(265).to_dict()
    assert payload["category"] == "Very Unhealthy"
    assert "not medical advice" in payload["disclaimer"]


def test_all_categories_legend():
    rows = all_categories()
    assert len(rows) == 6
    assert rows[0]["category"] == "Good"
    assert rows[-1]["category"] == "Hazardous"
    assert rows[0]["aqi_low"] == 0 and rows[-1]["aqi_high"] == 500
