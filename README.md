# Biosensors

A comprehensive Python library for integrating biosensor devices with support for vendor-specific devices, data persistence, analytics, and healthcare data standards.

## Features

### Sensor Support

| Sensor Type | Description | Supported Vendors |
|-------------|-------------|-------------------|
| **CGM** | Continuous Glucose Monitors | Dexcom G6/G7, FreeStyle Libre 2/3, Medtronic Guardian |
| **Pulse Oximeter** | SpO2 and pulse rate | Masimo MightySat, Nonin Onyx, Contec CMS50D |
| **ECG/EKG** | Heart rate and rhythm | KardiaMobile, KardiaMobile 6L, Withings ScanWatch |
| **Blood Pressure** | Systolic/diastolic | Omron, Withings BPM, HeartGuide |
| **Spirometer** | Lung function testing | MIR Spirobank |

### Core Features

- **Unified API**: Consistent interface across all sensor types
- **Vendor Integrations**: Direct support for major device manufacturers
- **Async Support**: Full async/await support for non-blocking operations
- **Connection Management**: Auto-reconnect, health monitoring, idle timeouts
- **Device Discovery**: Bluetooth LE scanning with device identification

### Data Management

- **Storage Backends**: SQLite, file-based, and in-memory storage
- **Export Formats**: CSV, JSON, FHIR R4, HL7 v2.x
- **Analytics Engine**: Clinical metrics (AGP, TIR, HRV, etc.)
- **Health Insights**: Actionable recommendations based on data

### Alerts & Monitoring

- **Configurable Rules**: Threshold, range, trend, and pattern detection
- **Multiple Handlers**: Console, webhook, email, Slack notifications
- **Clinical Presets**: Pre-configured alerts for glucose, vitals, etc.

## Installation

```bash
# Basic installation
pip install biosensors

# With Bluetooth support
pip install biosensors[bluetooth]

# With REST API server
pip install biosensors[api]

# Full installation
pip install biosensors[all]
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

# Quick reading from any sensor
oximeter = PulseOximeter()
oximeter.connect()
reading = oximeter.read()
print(f"SpO2: {reading.spo2}%, Pulse: {reading.pulse_rate} bpm")
oximeter.disconnect()
```

## Vendor Integration

```python
from biosensors.vendors import DexcomG7, FreeStyleLibre3
from biosensors.vendors.base import AuthCredentials

# Dexcom Cloud API
dexcom = DexcomG7(credentials=AuthCredentials(
    client_id="your_client_id",
    client_secret="your_secret",
    access_token="user_token"
))

await dexcom.authenticate()
reading = await dexcom.read()
print(f"Glucose: {reading.value} {reading.unit.value}")

# Get historical data
from datetime import datetime, timedelta
history = await dexcom.get_historical_data(
    start_time=datetime.now() - timedelta(days=7),
    end_time=datetime.now()
)
```

## Data Storage

```python
from biosensors.storage import SQLiteStorage, ReadingStore

# Initialize storage
storage = SQLiteStorage("health_data.db")
store = ReadingStore(storage)
await store.initialize()

# Save readings
await store.save_glucose(reading)

# Query data
readings = await store.get_glucose_readings(
    start_time=datetime.now() - timedelta(days=7),
    end_time=datetime.now()
)
```

## Alerts

```python
from biosensors.alerts import AlertEngine, ThresholdRule, AlertSeverity
from biosensors.alerts.handlers import ConsoleAlertHandler, WebhookAlertHandler

# Create alert engine
engine = AlertEngine()

# Add rules
engine.add_rule(ThresholdRule(
    rule_id="glucose_low",
    name="Low Glucose Alert",
    field="value",
    threshold=70,
    operator="<",
    severity=AlertSeverity.URGENT,
    reading_types=["glucose"]
))

# Add handlers
engine.add_handler(ConsoleAlertHandler())
engine.add_handler(WebhookAlertHandler(url="https://your-webhook.com/alerts"))

# Process readings
alerts = await engine.process_reading(reading, "glucose")
```

## Analytics

```python
from biosensors.analytics import AnalyticsEngine, InsightEngine
from biosensors.analytics.engine import AnalyticsPeriod

# Analyze data
engine = AnalyticsEngine()
engine.add_readings("glucose", glucose_readings)
engine.add_readings("blood_pressure", bp_readings)

period = AnalyticsPeriod(
    start=datetime.now() - timedelta(days=14),
    end=datetime.now()
)

summary = engine.get_summary(period)
print(f"Time in Range: {summary['glucose']['time_in_range']}%")

# Generate insights
insight_engine = InsightEngine()
insights = insight_engine.analyze_glucose(summary['glucose'])
for insight in insights:
    print(f"[{insight.severity.value}] {insight.title}")
```

## Data Export

```python
from biosensors.export import CSVExporter, FHIRExporter, HL7Exporter

# Export to CSV
csv_exporter = CSVExporter()
csv_data = csv_exporter.export(readings, reading_type="glucose")

# Export to FHIR R4
fhir_exporter = FHIRExporter(patient_reference="Patient/12345")
fhir_bundle = fhir_exporter.export(readings)

# Export to HL7 v2.x
hl7_exporter = HL7Exporter(patient_id="12345")
hl7_messages = hl7_exporter.export(readings)
```

## CLI Tool

```bash
# Discover devices
biosensors discover --timeout 15

# Read from sensor
biosensors read --type glucose --output reading.json

# Monitor continuously
biosensors monitor --type oximeter --duration 300

# Export data
biosensors export --type glucose --format fhir --output glucose.json --days 14

# Analyze data
biosensors analyze --days 30

# Start API server
biosensors server --host 0.0.0.0 --port 8000
```

## REST API

```bash
# Start server
biosensors server

# Or with uvicorn
uvicorn biosensors.api:app --host 0.0.0.0 --port 8000
```

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/readings/{type}` | GET | Query readings |
| `/readings/{type}/latest` | GET | Get latest reading |
| `/readings/{type}` | POST | Save reading |
| `/analytics/summary` | GET | Get analytics summary |
| `/analytics/insights` | GET | Get health insights |
| `/devices/discover` | GET | Discover new devices |
| `/export/{type}` | GET | Export data |

## Clinical Metrics

### Glucose (AGP Standard)
- Time in Range (TIR): 70-180 mg/dL
- Time Below Range (TBR): <70 mg/dL, <54 mg/dL
- Time Above Range (TAR): >180 mg/dL, >250 mg/dL
- Glucose Management Indicator (GMI)
- Coefficient of Variation (CV%)

### Cardiovascular
- Blood Pressure Categories (AHA Guidelines)
- Heart Rate Variability (SDNN, RMSSD)
- Resting Heart Rate

### Respiratory
- SpO2 desaturation events
- FEV1/FVC ratio
- Obstruction severity

## Development

```bash
# Clone and install
git clone https://github.com/biosensors/biosensors.git
cd biosensors
pip install -e ".[dev]"

# Run tests
pytest

# Type checking
mypy src/biosensors
```

## License

MIT License

## Disclaimer

This library is intended for informational purposes. It is not a medical device and should not be used for medical diagnosis or treatment. Always consult healthcare professionals for medical advice.
