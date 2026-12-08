
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.sensor_reading import SensorReading
from app.models.processed_feature import ProcessedFeature

from app.services.accelerometer_pipeline import (
    process_accelerometer_signal
)


# --------------------------------------------------
# ACCELEROMETER PIPELINE CONFIGURATION
# --------------------------------------------------

# Provisional cutoff from simulated tests.
# Not a scientifically validated seismic cutoff.
ACCELERATION_CUTOFF_HZ = 5.0

# scipy.signal.sosfiltfilt with the configured fourth-order SOS filter uses a
# 15-sample default pad length, so a window must contain at least 16 samples.
MIN_ACCELERATION_SAMPLES = 16


# --------------------------------------------------
# 1. RATE OF CHANGE
# --------------------------------------------------

def calculate_rate(current, previous, elapsed_seconds):

    if current is None or previous is None:
        return None

    if elapsed_seconds is None or elapsed_seconds <= 0:
        return None

    return (current - previous) / elapsed_seconds


# --------------------------------------------------
# 2. FIND PREVIOUS SENSOR READING
# --------------------------------------------------

def get_previous_reading(db, reading):

    if reading.measured_at is None:
        return None

    return (
        db.query(SensorReading)
        .filter(
            SensorReading.device_id == reading.device_id,
            or_(
                SensorReading.measured_at < reading.measured_at,
                and_(
                    SensorReading.measured_at == reading.measured_at,
                    SensorReading.id < reading.id
                )
            )
        )
        .order_by(
            SensorReading.measured_at.desc(),
            SensorReading.id.desc()
        )
        .first()
    )


# --------------------------------------------------
# 3. NORMALIZE ACCELERATION SAMPLES
# --------------------------------------------------

def normalize_acceleration_samples(samples):

    normalized_samples = []

    for sample in samples:

        # Pydantic model
        if hasattr(sample, "x"):

            normalized_samples.append({
                "x": sample.x,
                "y": sample.y,
                "z": sample.z
            })

        # Dictionary
        elif isinstance(sample, dict):

            normalized_samples.append({
                "x": sample["x"],
                "y": sample["y"],
                "z": sample["z"]
            })

        else:
            raise ValueError(
                "Unsupported acceleration sample format"
            )

    return normalized_samples


# --------------------------------------------------
# 4. PROCESS ACCELEROMETER SIGNAL
# --------------------------------------------------

def extract_accelerometer_features(samples, sampling_hz):

    result = {
        "acceleration_rms": None,
        "acceleration_peak": None,
        "acceleration_std": None,
        "dominant_frequency_x_hz": None,
        "dominant_frequency_y_hz": None,
        "dominant_frequency_z_hz": None,
        "acceleration_sample_count": None
    }

    if (
        not samples
        or len(samples) < MIN_ACCELERATION_SAMPLES
        or sampling_hz is None
        or sampling_hz <= 2 * ACCELERATION_CUTOFF_HZ
    ):
        return result

    # Convert Pydantic objects into dictionaries.
    normalized_samples = normalize_acceleration_samples(
        samples
    )

    # Run filtering, statistical processing and FFT.
    pipeline_result = process_accelerometer_signal(
        samples=normalized_samples,
        sampling_hz=sampling_hz,
        cutoff_hz=ACCELERATION_CUTOFF_HZ
    )

    features = pipeline_result["features"]
    frequency_analysis = pipeline_result["frequency_analysis"]

    result.update({

        "acceleration_rms": features["acceleration_rms"],
        "acceleration_peak": features["acceleration_peak"],
        "acceleration_std": features["acceleration_std"],

        "dominant_frequency_x_hz": (
            frequency_analysis["x"]["dominant_frequency_hz"]
        ),

        "dominant_frequency_y_hz": (
            frequency_analysis["y"]["dominant_frequency_hz"]
        ),

        "dominant_frequency_z_hz": (
            frequency_analysis["z"]["dominant_frequency_hz"]
        ),

        "acceleration_sample_count": (
            pipeline_result["sample_count"]
        )
    })

    return result


# --------------------------------------------------
# 5. PROCESS ALL AVAILABLE SENSOR FEATURES
# --------------------------------------------------

def process_sensor_reading(
    db: Session,
    reading: SensorReading,
    acceleration_samples=None,
    pressure_baseline_hpa=None
):

    # Find previous reading from the same ESP32.
    previous = get_previous_reading(db, reading)

    elapsed_seconds = None

    if previous and previous.measured_at and reading.measured_at:

        elapsed_seconds = (
            reading.measured_at - previous.measured_at
        ).total_seconds()

    # ----------------------------------------------
    # PRESSURE FEATURES - MS5837
    # ----------------------------------------------

    pressure_deviation = None

    if (
        reading.pressure_hpa is not None
        and pressure_baseline_hpa is not None
    ):

        pressure_deviation = (
            reading.pressure_hpa - pressure_baseline_hpa
        )

    pressure_rate = None

    if previous:

        pressure_rate = calculate_rate(
            reading.pressure_hpa,
            previous.pressure_hpa,
            elapsed_seconds
        )

    # ----------------------------------------------
    # ACCELEROMETER FEATURES - ADXL355
    # ----------------------------------------------

    acceleration_features = extract_accelerometer_features(
        samples=acceleration_samples,
        sampling_hz=reading.acceleration_sampling_hz
    )

    # ----------------------------------------------
    # WATER-LEVEL FEATURES
    # ----------------------------------------------

    water_change = None
    water_rate = None

    if previous:

        if (
            reading.water_level_cm is not None
            and previous.water_level_cm is not None
        ):

            water_change = (
                reading.water_level_cm - previous.water_level_cm
            )

        water_rate = calculate_rate(
            reading.water_level_cm,
            previous.water_level_cm,
            elapsed_seconds
        )

    # ----------------------------------------------
    # SAVE PROCESSED FEATURES
    # ----------------------------------------------

    feature = ProcessedFeature(

        sensor_reading_id=reading.id,

        # Pressure
        pressure_deviation=pressure_deviation,
        pressure_rate=pressure_rate,

        # Accelerometer statistical features
        acceleration_rms=acceleration_features["acceleration_rms"],
        acceleration_peak=acceleration_features["acceleration_peak"],
        acceleration_std=acceleration_features["acceleration_std"],

        # Accelerometer frequency features
        dominant_frequency_x_hz=(
            acceleration_features["dominant_frequency_x_hz"]
        ),

        dominant_frequency_y_hz=(
            acceleration_features["dominant_frequency_y_hz"]
        ),

        dominant_frequency_z_hz=(
            acceleration_features["dominant_frequency_z_hz"]
        ),

        acceleration_sample_count=(
            acceleration_features["acceleration_sample_count"]
        ),

        # Water level
        water_level_change=water_change,
        water_level_rate=water_rate
    )

    db.add(feature)
    db.flush()

    return feature

