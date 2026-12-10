"""Shared sample inputs for the test suite."""

# A bad Lahore smog morning.
SMOG_READINGS = {"pm25": 148.0, "pm10": 230.0, "no2": 65.0, "so2": 22.0,
                 "co": 2.4, "o3": 0.045}

# A clean Islamabad day after rain.
CLEAN_READINGS = {"pm25": 9.0, "pm10": 28.0, "no2": 18.0, "so2": 4.0,
                  "co": 0.6, "o3": 0.032}

# Rising smog episode, oldest first.
RISING_HISTORY = [120.0, 145.0, 170.0, 205.0, 240.0, 265.0]
FLAT_HISTORY = [150.0] * 10
