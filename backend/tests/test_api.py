"""End-to-end API tests against PostgreSQL.

Each test creates a temporary schema in the configured database and drops it
afterwards, so existing tables and data are never touched.
"""

import sys
import uuid
from datetime import datetime, timedelta, timezone
from math import pi, sin
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base, engine, get_db
from app.main import app


@pytest.fixture()
def client():
    schema = f"test_{uuid.uuid4().hex}"
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    test_engine = engine.execution_options(schema_translate_map={None: schema})
    Base.metadata.create_all(test_engine)
    session_factory = sessionmaker(bind=test_engine, autoflush=False)

    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    with engine.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))


def packet(seconds_ago):
    samples = [
        {"x": 0.05 * sin(2 * pi * i / 32), "y": 0.02 * sin(2 * pi * i / 16), "z": 9.81}
        for i in range(64)
    ]
    return {
        "device_id": "TEST-01",
        "pressure_hpa": 1013.2,
        "water_temperature_c": 20.0,
        "water_level_cm": 100.0,
        "acceleration_samples": samples,
        "acceleration_sampling_hz": 50,
        "measured_at": (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat(),
    }


def test_empty_dashboard(client):
    body = client.get("/api/v1/sensors/dashboard/overview").json()
    assert body["monitoring_status"] == "AWAITING_DATA"


def test_consecutive_readings_are_processed(client):
    # Several readings exercise history lookups, rates and the pressure baseline.
    for seconds_ago in range(70, 0, -10):
        response = client.post("/api/v1/sensors/readings", json=packet(seconds_ago))
        assert response.status_code == 200, response.text

    # PREDICTED with a local model artifact, MODEL_UNAVAILABLE without one.
    assert response.json()["prediction_status"] in {"PREDICTED", "MODEL_UNAVAILABLE"}

    body = client.get("/api/v1/sensors/dashboard/overview").json()
    assert body["monitoring_status"] == "OPERATIONAL"
    # The timezone must survive the database, or browsers shift the time.
    measured_at = datetime.fromisoformat(body["latest_reading"]["measured_at"])
    assert measured_at.tzinfo is not None


def test_calibration_versions_and_application(client):
    calibration = {
        "device_id": "TEST-01",
        "sensor_type": "water_level",
        "calibration_data": {"scale": 1.0, "offset": 5.0},
        "measurement_unit": "cm",
        "calibration_method": "reference",
    }
    for _ in range(2):
        assert client.post("/api/v1/calibrations/", json=calibration).status_code == 201

    history = client.get("/api/v1/calibrations/TEST-01").json()
    assert [(c["calibration_version"], c["is_active"]) for c in history] == [(2, True), (1, False)]

    client.post("/api/v1/sensors/readings", json=packet(1))
    body = client.get("/api/v1/sensors/dashboard/overview").json()
    assert body["latest_reading"]["water_level_cm"] == 105.0


def test_non_finite_acceleration_is_rejected(client):
    body = packet(1)
    body["acceleration_samples"][0]["x"] = "NaN"
    assert client.post("/api/v1/sensors/readings", json=body).status_code == 422

    raw = '{"device_id": "TEST-01", "pressure_hpa": NaN}'
    response = client.post(
        "/api/v1/sensors/readings", content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
