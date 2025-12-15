"""
Biosensors - A unified library for integrating various biosensor devices.

Supported sensor types:
- Continuous Glucose Monitors (CGM)
- Pulse Oximeters
- ECG/EKG Monitors
- Blood Pressure Monitors
- Spirometers

Features:
- Vendor integrations (Dexcom, Abbott, Omron, Masimo, AliveCor, etc.)
- Async support and connection management
- Data persistence (SQLite, file, in-memory)
- Alerts and notifications
- Data export (CSV, JSON, FHIR, HL7)
- Analytics and health insights
- CLI tool and REST API
"""

# Core sensors
from biosensors.sensors.base import BaseSensor, SensorStatus, ConnectionType, SensorConfig
from biosensors.sensors.glucose import ContinuousGlucoseMonitor
from biosensors.sensors.oximeter import PulseOximeter
from biosensors.sensors.ecg import ECGMonitor
from biosensors.sensors.blood_pressure import BloodPressureMonitor
from biosensors.sensors.spirometer import Spirometer

# Data models
from biosensors.models.readings import (
    BaseReading,
    GlucoseReading,
    GlucoseUnit,
    GlucoseTrend,
    OximeterReading,
    ECGReading,
    BloodPressureReading,
    BloodPressureCategory,
    SpirometerReading,
)

__version__ = "0.1.0"

__all__ = [
    # Version
    "__version__",
    # Base classes
    "BaseSensor",
    "SensorStatus",
    "ConnectionType",
    "SensorConfig",
    # Sensors
    "ContinuousGlucoseMonitor",
    "PulseOximeter",
    "ECGMonitor",
    "BloodPressureMonitor",
    "Spirometer",
    # Readings
    "BaseReading",
    "GlucoseReading",
    "GlucoseUnit",
    "GlucoseTrend",
    "OximeterReading",
    "ECGReading",
    "BloodPressureReading",
    "BloodPressureCategory",
    "SpirometerReading",
]


def get_version() -> str:
    """Get the library version."""
    return __version__


def list_supported_sensors() -> list[str]:
    """List all supported sensor types."""
    return [
        "continuous_glucose_monitor",
        "pulse_oximeter",
        "ecg_monitor",
        "blood_pressure_monitor",
        "spirometer",
    ]


def list_supported_vendors() -> dict[str, list[str]]:
    """List all supported vendors by sensor type."""
    return {
        "glucose": ["Dexcom G6", "Dexcom G7", "FreeStyle Libre 2", "FreeStyle Libre 3", "Guardian Connect"],
        "oximeter": ["Masimo MightySat", "Nonin Onyx", "Contec CMS50D"],
        "blood_pressure": ["Omron", "Withings BPM"],
        "ecg": ["KardiaMobile", "KardiaMobile 6L", "Withings ScanWatch"],
        "spirometer": ["MIR Spirobank"],
        "multi": ["Apple HealthKit"],
    }
