from tests.profiles import SMOG_READINGS


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_categories(client):
    response = client.get("/categories")
    assert response.status_code == 200
    assert len(response.json()) == 6


def test_aqi_endpoint(client):
    response = client.post("/aqi", json=SMOG_READINGS)
    assert response.status_code == 200
    body = response.json()
    assert body["aqi"] == 199
    assert body["dominant_pollutant"] == "pm25"
    assert body["category"] == "Unhealthy"


def test_aqi_endpoint_requires_a_reading(client):
    assert client.post("/aqi", json={}).status_code == 422


def test_aqi_endpoint_rejects_negative(client):
    assert client.post("/aqi", json={"pm25": -5}).status_code == 422


def test_advise_endpoint(client):
    response = client.post("/advise", json={"aqi": 265, "group": "children"})
    assert response.status_code == 200
    body = response.json()
    assert body["category"] == "Very Unhealthy"
    assert body["group_guidance_selected"]
    assert body["headline_roman_urdu"]


def test_advise_endpoint_unknown_group(client):
    response = client.post("/advise", json={"aqi": 100, "group": "aliens"})
    assert response.status_code == 422


def test_forecast_endpoint(client):
    response = client.post(
        "/forecast",
        json={
            "history": [180, 210, 240, 265],
            "weather": {"wind_kmh": 4, "humidity_pct": 82, "temp_c": 9},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["low"] <= body["predicted_aqi"] <= body["high"]
    assert body["factors_en"] and body["factors_roman_urdu"]


def test_forecast_endpoint_empty_history_rejected(client):
    assert client.post("/forecast", json={"history": []}).status_code == 422


def test_cities_and_ranking(client):
    cities = client.get("/cities")
    assert cities.status_code == 200
    assert any(c["city"] == "Bahawalpur" for c in cities.json())

    ranking = client.get("/cities/ranking")
    assert ranking.status_code == 200
    body = ranking.json()
    assert "Synthetic" in body["data_note"]
    assert len(body["ranking"]) == 8


def test_city_latest_and_summary(client):
    latest = client.get("/cities/Lahore/latest")
    assert latest.status_code == 200
    assert latest.json()["latest"]["city"] == "Lahore"
    assert latest.json()["advisory"]["headline_en"]

    summary = client.get("/cities/Lahore/summary", params={"days": 30})
    assert summary.status_code == 200
    body = summary.json()
    assert body["summary"]["days"] == 30
    assert body["tomorrow_forecast"]["predicted_aqi"] > 0


def test_unknown_city_404(client):
    assert client.get("/cities/Atlantis/latest").status_code == 404
    assert client.get("/cities/Atlantis/summary").status_code == 404
