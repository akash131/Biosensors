# Biosensors

A unified Python library for integrating various biosensor devices including continuous glucose monitors, pulse oximeters, ECG monitors, blood pressure monitors, and spirometers.

## Features

- **Continuous Glucose Monitor (CGM)**: Real-time glucose monitoring with trend analysis and time-in-range calculations
- **Pulse Oximeter**: SpO2 and pulse rate measurement with plethysmogram waveforms
- **ECG/EKG Monitor**: Heart rate, rhythm analysis, and HRV metrics (supports 1, 3, 6, and 12-lead configurations)
- **Blood Pressure Monitor**: Systolic/diastolic measurement with AHA category classification
- **Spirometer**: Pulmonary function testing with FVC, FEV1, and predicted value calculations

## Installation

```bash
pip install -e .
```

## Quick Start

```python
from biosensors import (
    ContinuousGlucoseMonitor,
    PulseOximeter,
    ECGMonitor,
    BloodPressureMonitor,
    Spirometer,
)

# Pulse Oximeter example
oximeter = PulseOximeter()
oximeter.connect()
reading = oximeter.read()
print(f"SpO2: {reading.spo2}%, Pulse: {reading.pulse_rate} bpm")
oximeter.disconnect()

# Blood Pressure example
bp = BloodPressureMonitor()
bp.connect()
reading = bp.read()
print(f"BP: {reading.systolic}/{reading.diastolic} mmHg")
print(f"Category: {reading.category.value}")
bp.disconnect()
```

## Sensor Types

### Continuous Glucose Monitor

```python
cgm = ContinuousGlucoseMonitor()
cgm.connect()

reading = cgm.read()
print(f"Glucose: {reading.value} {reading.unit.value}")
print(f"Trend: {reading.trend.value}")
print(f"In range: {reading.is_in_range}")

# Calibrate with fingerstick
cgm.calibrate(reference_value=100.0)

# Time in range statistics
tir = cgm.get_time_in_range(hours=24)
print(f"Time in range: {tir['in_range']:.1f}%")
```

### Pulse Oximeter

```python
oximeter = PulseOximeter()
oximeter.connect()

reading = oximeter.read()
print(f"SpO2: {reading.spo2}%")
print(f"Pulse: {reading.pulse_rate} bpm")
print(f"Normal: {reading.is_normal}")

# Averaged readings
avg = oximeter.get_average_readings(count=5)
```

### ECG Monitor

```python
# Single-lead wearable
ecg = ECGMonitor(lead_count=1)

# Or 12-lead clinical
ecg = ECGMonitor(lead_count=12, is_clinical=True)

ecg.connect()
reading = ecg.read(duration_seconds=10.0)
print(f"Heart Rate: {reading.heart_rate} bpm")
print(f"Rhythm: {reading.rhythm}")
print(f"HRV (SDNN): {reading.hrv_sdnn} ms")
```

### Blood Pressure Monitor

```python
bp = BloodPressureMonitor(cuff_position="left_arm")
bp.connect()
bp.set_body_position("sitting")

reading = bp.read()
print(f"BP: {reading.systolic}/{reading.diastolic} mmHg")
print(f"Category: {reading.category.value}")

# Clinical: average of 3 readings
avg = bp.get_average_readings(count=3)
```

### Spirometer

```python
spirometer = Spirometer()
spirometer.set_patient_data(age=45, height_cm=175, weight_kg=80, sex="male")
spirometer.connect()

reading = spirometer.read()
print(f"FVC: {reading.fvc} L")
print(f"FEV1: {reading.fev1} L")
print(f"FEV1/FVC: {reading.fev1_fvc_ratio}%")
print(f"Pattern: {reading.pattern}")
```

## Streaming Data

All sensors support callback-based streaming:

```python
def on_reading(reading):
    print(f"New reading: {reading}")

sensor.on_reading(on_reading)
sensor.start_streaming()
# ... readings arrive via callback
sensor.stop_streaming()
```

## Data Models

Each sensor has a corresponding reading model with:
- Automatic validation
- Clinical thresholds and categories
- Unit conversions
- Quality scores

```python
from biosensors import GlucoseReading, BloodPressureCategory

reading = GlucoseReading(value=150)
print(reading.is_in_range)  # True (70-180 mg/dL)
print(reading.value_mmol)   # Convert to mmol/L

bp_reading = BloodPressureReading(systolic=135, diastolic=85)
print(bp_reading.category)  # BloodPressureCategory.HIGH_STAGE_1
```

## Running Tests

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT License
