import json

from air_quality_advisory.cli import main


def test_cli_aqi(capsys):
    assert main(["aqi", "--pm25", "148", "--pm10", "230"]) == 0
    out = capsys.readouterr().out
    assert "AQI: 199" in out
    assert "Mashwara:" in out


def test_cli_aqi_json(capsys):
    assert main(["aqi", "--pm25", "12", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["aqi"] == 50
    assert payload["advisory"]["category"] == "Good"


def test_cli_aqi_no_readings_errors(capsys):
    assert main(["aqi"]) == 2
    assert "Error" in capsys.readouterr().err


def test_cli_advise_group(capsys):
    assert main(["advise", "--aqi", "265", "--group", "children"]) == 0
    out = capsys.readouterr().out
    assert "Very Unhealthy" in out
    assert "children:" in out


def test_cli_advise_unknown_group_errors(capsys):
    assert main(["advise", "--aqi", "100", "--group", "aliens"]) == 2


def test_cli_forecast(capsys):
    code = main(
        ["forecast", "--history", "180,210,240,265",
         "--wind", "4", "--humidity", "82", "--temp", "9"]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "Tomorrow's forecast AQI:" in out
    assert "Kyun" in out


def test_cli_forecast_bad_history_errors(capsys):
    assert main(["forecast", "--history", "abc"]) == 2


def test_cli_cities(capsys):
    assert main(["cities"]) == 0
    out = capsys.readouterr().out
    assert "Lahore" in out
    assert "synthetic" in out.lower()


def test_cli_summary_json(capsys):
    assert main(["summary", "--city", "Lahore", "--days", "30", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["days"] == 30


def test_cli_summary_unknown_city_errors(capsys):
    assert main(["summary", "--city", "Atlantis"]) == 2
