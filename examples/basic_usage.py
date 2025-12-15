"""
Basic usage examples for the biosensors library.

This script demonstrates how to use each type of biosensor.
"""

from biosensors import (
    ContinuousGlucoseMonitor,
    PulseOximeter,
    ECGMonitor,
    BloodPressureMonitor,
    Spirometer,
)


def demo_glucose_monitor():
    """Demonstrate continuous glucose monitor usage."""
    print("\n=== Continuous Glucose Monitor ===")

    cgm = ContinuousGlucoseMonitor()
    cgm.connect()
    print(f"Connected: {cgm.name}")

    # Take a reading
    reading = cgm.read()
    print(f"Glucose: {reading.value:.1f} {reading.unit.value}")
    print(f"Trend: {reading.trend.value}")
    print(f"In range: {reading.is_in_range}")

    # Calibrate with fingerstick value
    cgm.calibrate(reference_value=100.0)
    print("Calibration complete")

    # Get time in range statistics
    for _ in range(5):
        cgm.read()
    tir = cgm.get_time_in_range(hours=1)
    print(f"Time in range: {tir['in_range']:.1f}%")

    cgm.disconnect()


def demo_pulse_oximeter():
    """Demonstrate pulse oximeter usage."""
    print("\n=== Pulse Oximeter ===")

    oximeter = PulseOximeter()
    oximeter.connect()
    print(f"Connected: {oximeter.name}")

    # Take a reading
    reading = oximeter.read()
    print(f"SpO2: {reading.spo2}%")
    print(f"Pulse: {reading.pulse_rate} bpm")
    print(f"Perfusion Index: {reading.perfusion_index}")
    print(f"Status: {'Normal' if reading.is_normal else 'Check patient'}")

    # Get averaged reading
    avg = oximeter.get_average_readings(count=5)
    print(f"Average SpO2: {avg['spo2']}%, Average Pulse: {avg['pulse_rate']} bpm")

    oximeter.disconnect()


def demo_ecg_monitor():
    """Demonstrate ECG monitor usage."""
    print("\n=== ECG Monitor ===")

    # Single-lead wearable ECG
    ecg = ECGMonitor(lead_count=1)
    ecg.connect()
    print(f"Connected: {ecg.name} ({ecg.lead_count}-lead)")

    # Take a 10-second recording
    reading = ecg.read(duration_seconds=10.0)
    print(f"Heart Rate: {reading.heart_rate} bpm")
    print(f"Rhythm: {reading.rhythm}")
    if reading.hrv_sdnn:
        print(f"HRV (SDNN): {reading.hrv_sdnn:.1f} ms")
    if reading.hrv_rmssd:
        print(f"HRV (RMSSD): {reading.hrv_rmssd:.1f} ms")

    # Get HRV analysis
    for _ in range(2):
        ecg.read(duration_seconds=10.0)
    hrv = ecg.get_hrv_analysis()
    if "error" not in hrv:
        print(f"HRV Analysis - Mean HR: {hrv['mean_hr']:.1f} bpm")

    ecg.disconnect()


def demo_blood_pressure_monitor():
    """Demonstrate blood pressure monitor usage."""
    print("\n=== Blood Pressure Monitor ===")

    bp = BloodPressureMonitor(cuff_position="left_arm")
    bp.connect()
    print(f"Connected: {bp.name}")

    # Set body position
    bp.set_body_position("sitting")

    # Take a reading
    reading = bp.read()
    print(f"Blood Pressure: {reading.systolic}/{reading.diastolic} mmHg")
    print(f"Pulse: {reading.pulse_rate} bpm")
    print(f"Category: {reading.category.value}")
    print(f"MAP: {reading.map_calculated:.1f} mmHg")

    if reading.irregular_heartbeat_detected:
        print("Warning: Irregular heartbeat detected")

    # Get averaged readings (clinical recommendation)
    avg = bp.get_average_readings(count=3)
    print(f"Average BP: {avg['systolic']}/{avg['diastolic']} mmHg ({avg['category']})")

    bp.disconnect()


def demo_spirometer():
    """Demonstrate spirometer usage."""
    print("\n=== Spirometer ===")

    spirometer = Spirometer()

    # Set patient demographics for predicted values
    spirometer.set_patient_data(
        age=45,
        height_cm=175,
        weight_kg=80,
        sex="male"
    )

    spirometer.connect()
    print(f"Connected: {spirometer.name}")

    # Perform spirometry test
    reading = spirometer.read()
    print(f"FVC: {reading.fvc:.2f} L")
    print(f"FEV1: {reading.fev1:.2f} L")
    print(f"FEV1/FVC: {reading.fev1_fvc_ratio:.1f}%")
    print(f"PEF: {reading.pef:.0f} L/min")
    print(f"Pattern: {reading.pattern}")
    print(f"Test Quality: {reading.test_quality}")

    if reading.fev1_percent_predicted:
        print(f"FEV1 % Predicted: {reading.fev1_percent_predicted:.1f}%")
    if reading.obstruction_severity:
        print(f"Obstruction: {reading.obstruction_severity}")

    # Perform multiple tests and check reproducibility
    for _ in range(2):
        spirometer.read()

    repro = spirometer.get_reproducibility()
    print(f"Tests reproducible: {repro['reproducible']}")

    best = spirometer.get_best_test()
    print(f"Best FEV1: {best.fev1:.2f} L")

    spirometer.disconnect()


def demo_callback_streaming():
    """Demonstrate callback-based streaming."""
    print("\n=== Streaming with Callbacks ===")

    readings = []

    def handle_reading(reading):
        readings.append(reading)
        print(f"  Received: SpO2={reading.spo2}%, Pulse={reading.pulse_rate}")

    oximeter = PulseOximeter()
    oximeter.on_reading(handle_reading)
    oximeter.connect()

    print("Starting 3-second stream...")
    oximeter.start_streaming()

    import time
    time.sleep(3)

    oximeter.stop_streaming()
    print(f"Received {len(readings)} readings")

    oximeter.disconnect()


if __name__ == "__main__":
    print("Biosensors Library Demo")
    print("=" * 50)

    demo_glucose_monitor()
    demo_pulse_oximeter()
    demo_ecg_monitor()
    demo_blood_pressure_monitor()
    demo_spirometer()
    demo_callback_streaming()

    print("\n" + "=" * 50)
    print("Demo complete!")
