# TsunamiGuard

TsunamiGuard is an in-progress IoT backend for collecting coastal sensor data,
checking its quality, generating features, and preparing an experimental
machine-learning risk-classification workflow.

> **Safety notice:** This repository is not an operational tsunami-warning
> system. It does not control sirens or issue public warnings. The included
> training fixture is synthetic and must never be used to claim real-world
> accuracy or make safety decisions.

## Current status

The backend can receive sensor packets, apply active calibration records, record
data-quality results, calculate engineered features, and store calibration
records. A Decision Tree inference boundary is connected to ingestion. Without a
saved artifact in `backend/models/`, the API reports `MODEL_UNAVAILABLE` rather
than predicting. Training must be explicitly approved and remains limited to the
synthetic development fixture.

## Architecture

```text
ESP32 / sensor packet
        |
        v
FastAPI ingestion endpoint
        |
        +--> data-quality checks
        |
        +--> raw SensorReading persistence
        |
        +--> feature engineering
               - pressure deviation/rate
               - water-level change/rate
               - filtered accelerometer statistics and FFT features

Synthetic CSV --> fixed train/validation/test partitions --> Decision Tree script
                                                              |
                                                              v
                                                   optional safe inference
                                                   (abstains when incomplete)
```

Synthetic-model predictions may be stored for development testing but are never
eligible to create alerts. Siren requests are not implemented. The `alerts`
table can only receive a future explicitly deployment-approved, real-data model
result, and such alerts are passive (`alert_only`) for human review.

## Repository layout

```text
backend/
  app/
    api/             FastAPI sensor and calibration endpoints
    services/        quality checks, calibration, signal processing, features
    models/          SQLAlchemy database models
    schemas/         Pydantic request/response schemas
    database/        database configuration and initialization
  data/
    testing_synthetic/  synthetic fixture for local testing only
  scripts/
    generate_synthetic_testing_dataset.py
    train_decision_tree.py
frontend/            static monitoring dashboard
```

## Prerequisites

- Python 3.12 or newer
- PostgreSQL

Create a database named `tsunamiguard`, copy `backend/.env.example` to
`backend/.env`, and set your password in it:

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/tsunamiguard
```

## Local setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

These commands are for PowerShell. In Command Prompt, activate with
`.venv\Scripts\activate.bat` and use `cd` instead of `Set-Location`.

A virtual environment belongs to one Python version. After changing Python
versions, rebuild it, otherwise imports fail (for example `cannot import name
'ArgsKwargs'`):

```powershell
python -m venv --clear .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Initialize the database and start the API:

```powershell
Set-Location backend
python -m app.database.init_db
uvicorn app.main:app --reload
```

The API will be available at `http://127.0.0.1:8000` and its interactive API
documentation at `http://127.0.0.1:8000/docs`.

In a second terminal, from the repository root, serve the dashboard and open
`http://127.0.0.1:5173`:

```powershell
python -m http.server 5173 --directory frontend
```

Run the tests (PostgreSQL must be running) with:

```powershell
Set-Location backend
python -m pytest
```

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Backend status message |
| `GET` | `/health` | Health status |
| `GET` | `/api/v1/sensors/dashboard/overview` | Latest reading and prediction for the dashboard |
| `POST` | `/api/v1/sensors/readings` | Store one sensor packet, generate features, and safely attempt inference when eligible |
| `POST` | `/api/v1/calibrations/` | Register a sensor calibration version |
| `GET` | `/api/v1/calibrations/{device_id}` | List a device's calibration history |

## Sensor data flow

The sensor-reading endpoint accepts pressure, water temperature, water level,
single or batched ADXL355 acceleration values, optional GPS, and a timezone-aware
measurement timestamp. Incoming packets are stored unchanged in `raw_payload`.

Quality checks mark a packet `GOOD` or `DEGRADED`. Only `GOOD` packets currently
go through feature generation. Features include:

- pressure deviation from a recent per-device median baseline;
- pressure and water-level rates using the prior reading;
- RMS, peak, standard deviation, and dominant frequency for accelerometer data.

## Synthetic Decision Tree workflow

`backend/data/testing_synthetic/synthetic_sensor_feature_test_data.csv` is a
deterministic testing fixture. It contains 3,600 records assigned to fixed,
stratified partitions:

| Partition | Fixture rows | Model-eligible rows | Purpose |
| --- | ---: | ---: | --- |
| Train | 2,880 | 2,560 | Fit candidate models |
| Validation | 360 | 320 | Choose configuration without touching test data |
| Test | 360 | 320 | Final one-time evaluation only |

The fixture classes are `NORMAL`, `DISTURBANCE`, `SENSOR_FAULT`, and
`HIGH_RISK_SIMULATED`. They are simulated patterns, not real tsunami labels.
`SENSOR_FAULT` rows are retained only to test quality rejection and are excluded
from train, validation, and test model partitions; the model-eligible classes
are the remaining three labels.

To regenerate the synthetic fixture:

```powershell
python backend\scripts\generate_synthetic_testing_dataset.py
```

To inspect that the fixed splits load successfully without training:

```powershell
python backend\scripts\train_decision_tree.py
```

Training and saving an artifact requires the explicit command below. Do not run
it until the dataset and feature contract have been reviewed and approved:

```powershell
python backend\scripts\train_decision_tree.py --train
```

To evaluate the saved synthetic artifact on the held-out validation and test
partitions:

```powershell
python backend\scripts\train_decision_tree.py --evaluate
```

Model artifacts are written under `backend/models/` and ignored by Git.

## Before model integration

Complete these items before a trained model is used by the API:

1. Add validation metrics and a reviewed model-release procedure before enabling
   any future real-data deployment approval.
2. Add database migrations and broader API/integration tests before deployment.
3. Acquire real, ethically sourced, labelled sensor measurements before making
   any performance or safety claims.

## Data sources and limitations

`backend/data/noaa_historical_tsunami_events.csv` is a NOAA historical event
catalog. It is useful for contextual research and event labels, but it does not
contain collocated MS5837 pressure, ADXL355 acceleration, or local water-level
measurements. It must not be converted into fabricated sensor features or used
directly to train the current feature model.

See [backend/data/README.md](backend/data/README.md) and
[backend/data/testing_synthetic/README.md](backend/data/testing_synthetic/README.md)
for the data-specific restrictions.

## License

No license has been selected yet. Add an explicit license before distributing or
accepting external contributions.
