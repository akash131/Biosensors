"""
Biosensors - A unified library for integrating various biosensor devices.

Supported sensor types:
- Continuous Glucose Monitors (CGM)
- Pulse Oximeters
- ECG/EKG Monitors
- Blood Pressure Monitors
- Spirometers
"""

from biosensors.sensors.base import BaseSensor, SensorStatus, ConnectionType
from biosensors.sensors.glucose import ContinuousGlucoseMonitor
from biosensors.sensors.oximeter import PulseOximeter
from biosensors.sensors.ecg import ECGMonitor
from biosensors.sensors.blood_pressure import BloodPressureMonitor
from biosensors.sensors.spirometer import Spirometer

from biosensors.models.readings import (
    GlucoseReading,
    OximeterReading,
    ECGReading,
    BloodPressureReading,
    SpirometerReading,
)

__version__ = "0.1.0"

__all__ = [
    # Base classes
    "BaseSensor",
    "SensorStatus",
    "ConnectionType",
    # Sensors
    "ContinuousGlucoseMonitor",
    "PulseOximeter",
    "ECGMonitor",
    "BloodPressureMonitor",
    "Spirometer",
    # Readings
    "GlucoseReading",
    "OximeterReading",
    "ECGReading",
    "BloodPressureReading",
    "SpirometerReading",
]
