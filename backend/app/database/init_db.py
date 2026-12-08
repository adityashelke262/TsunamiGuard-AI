
from app.database.connection import engine, Base

# Import models so SQLAlchemy registers all tables
from app.models.sensor_reading import SensorReading
from app.models.processed_feature import ProcessedFeature
from app.models.ai_prediction import AIPrediction
from app.models.alert import Alert

from app.models.sensor_calibration import SensorCalibration


def initialize_database():

    Base.metadata.create_all(bind=engine)

    print("TsunamiGuard database tables created successfully!")

    print("1. sensor_readings")
    print("2. processed_features")
    print("3. ai_predictions")
    print("4. alerts")
    print("5. sensor_calibrations")


if __name__ == "__main__":
    initialize_database()
