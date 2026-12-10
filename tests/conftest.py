import pytest
from fastapi.testclient import TestClient

from air_quality_advisory.api import app
from air_quality_advisory.data import generate_dataset


@pytest.fixture(scope="session")
def dataset():
    return generate_dataset(days=180, seed=42)


@pytest.fixture(scope="session")
def client():
    return TestClient(app)
