"""Tests for biosensor implementations."""

import pytest
from datetime import datetime

from biosensors import (
    ContinuousGlucoseMonitor,
    PulseOximeter,
    ECGMonitor,
    BloodPressureMonitor,
    Spirometer,
    SensorStatus,
    GlucoseReading,
    OximeterReading,
    ECGReading,
    BloodPressureReading,
    SpirometerReading,
)


class TestContinuousGlucoseMonitor:
    """Tests for CGM sensor."""

    def test_connect_disconnect(self):
        cgm = ContinuousGlucoseMonitor()
        assert cgm.status == SensorStatus.DISCONNECTED

        assert cgm.connect()
        assert cgm.status == SensorStatus.CONNECTED
        assert cgm.is_connected

        assert cgm.disconnect()
        assert cgm.status == SensorStatus.DISCONNECTED
        assert not cgm.is_connected

    def test_read(self):
        cgm = ContinuousGlucoseMonitor()
        cgm.connect()

        reading = cgm.read()
        assert reading is not None
        assert isinstance(reading, GlucoseReading)
        assert 20 <= reading.value <= 600
        assert reading.device_id == cgm.device_id

    def test_glucose_range_checks(self):
        reading = GlucoseReading(value=65)
        assert reading.is_low
        assert not reading.is_high
        assert not reading.is_in_range

        reading = GlucoseReading(value=100)
        assert not reading.is_low
        assert not reading.is_high
        assert reading.is_in_range

        reading = GlucoseReading(value=200)
        assert not reading.is_low
        assert reading.is_high
        assert not reading.is_in_range

    def test_calibration(self):
        cgm = ContinuousGlucoseMonitor()
        cgm.connect()
        cgm.read()

        result = cgm.calibrate(reference_value=100.0)
        assert result

    def test_time_in_range(self):
        cgm = ContinuousGlucoseMonitor()
        cgm.connect()

        # Take several readings
        for _ in range(5):
            cgm.read()

        tir = cgm.get_time_in_range(hours=1)
        assert "in_range" in tir
        assert "below_range" in tir
        assert "above_range" in tir


class TestPulseOximeter:
    """Tests for pulse oximeter sensor."""

    def test_connect_disconnect(self):
        oximeter = PulseOximeter()
        assert oximeter.connect()
        assert oximeter.is_connected
        assert oximeter.disconnect()
        assert not oximeter.is_connected

    def test_read(self):
        oximeter = PulseOximeter()
        oximeter.connect()

        reading = oximeter.read()
        assert reading is not None
        assert isinstance(reading, OximeterReading)
        assert 0 <= reading.spo2 <= 100
        assert 20 <= reading.pulse_rate <= 300

    def test_hypoxia_detection(self):
        reading = OximeterReading(spo2=85, pulse_rate=80)
        assert reading.is_hypoxic
        assert not reading.is_normal

        reading = OximeterReading(spo2=98, pulse_rate=75)
        assert not reading.is_hypoxic
        assert reading.is_normal

    def test_pulse_category(self):
        reading = OximeterReading(spo2=98, pulse_rate=55)
        assert reading.pulse_category == "bradycardia"

        reading = OximeterReading(spo2=98, pulse_rate=75)
        assert reading.pulse_category == "normal"

        reading = OximeterReading(spo2=98, pulse_rate=110)
        assert reading.pulse_category == "tachycardia"

    def test_average_readings(self):
        oximeter = PulseOximeter()
        oximeter.connect()

        avg = oximeter.get_average_readings(count=3)
        assert avg is not None
        assert "spo2" in avg
        assert "pulse_rate" in avg
        assert avg["sample_count"] == 3


class TestECGMonitor:
    """Tests for ECG monitor sensor."""

    def test_connect_disconnect(self):
        ecg = ECGMonitor()
        assert ecg.connect()
        assert ecg.is_connected
        assert ecg.disconnect()
        assert not ecg.is_connected

    def test_read(self):
        ecg = ECGMonitor(lead_count=1)
        ecg.connect()

        reading = ecg.read(duration_seconds=5.0)
        assert reading is not None
        assert isinstance(reading, ECGReading)
        assert 20 <= reading.heart_rate <= 300
        assert reading.rhythm in ["normal_sinus", "sinus_bradycardia", "sinus_tachycardia", "irregular", "unknown"]

    def test_lead_configurations(self):
        ecg1 = ECGMonitor(lead_count=1)
        assert ecg1.lead_count == 1

        ecg12 = ECGMonitor(lead_count=12, is_clinical=True)
        assert ecg12.lead_count == 12
        assert ecg12.is_clinical

    def test_hrv_analysis(self):
        ecg = ECGMonitor()
        ecg.connect()

        # Take multiple readings to build R-R history
        for _ in range(3):
            ecg.read(duration_seconds=5.0)

        hrv = ecg.get_hrv_analysis()
        if "error" not in hrv:
            assert "sdnn" in hrv
            assert "rmssd" in hrv


class TestBloodPressureMonitor:
    """Tests for blood pressure monitor sensor."""

    def test_connect_disconnect(self):
        bp = BloodPressureMonitor()
        assert bp.connect()
        assert bp.is_connected
        assert bp.disconnect()
        assert not bp.is_connected

    def test_read(self):
        bp = BloodPressureMonitor()
        bp.connect()

        reading = bp.read()
        assert reading is not None
        assert isinstance(reading, BloodPressureReading)
        assert reading.systolic > reading.diastolic

    def test_bp_categories(self):
        from biosensors.models.readings import BloodPressureCategory

        reading = BloodPressureReading(systolic=115, diastolic=75)
        assert reading.category == BloodPressureCategory.NORMAL

        reading = BloodPressureReading(systolic=125, diastolic=78)
        assert reading.category == BloodPressureCategory.ELEVATED

        reading = BloodPressureReading(systolic=135, diastolic=85)
        assert reading.category == BloodPressureCategory.HIGH_STAGE_1

        reading = BloodPressureReading(systolic=145, diastolic=95)
        assert reading.category == BloodPressureCategory.HIGH_STAGE_2

        reading = BloodPressureReading(systolic=185, diastolic=125)
        assert reading.category == BloodPressureCategory.HYPERTENSIVE_CRISIS

    def test_body_position(self):
        bp = BloodPressureMonitor()
        bp.connect()
        bp.set_body_position("standing")

        reading = bp.read()
        assert reading.body_position == "standing"

    def test_average_readings(self):
        bp = BloodPressureMonitor()
        bp.connect()

        avg = bp.get_average_readings(count=2)
        assert avg is not None
        assert "systolic" in avg
        assert "diastolic" in avg


class TestSpirometer:
    """Tests for spirometer sensor."""

    def test_connect_disconnect(self):
        spirometer = Spirometer()
        assert spirometer.connect()
        assert spirometer.is_connected
        assert spirometer.disconnect()
        assert not spirometer.is_connected

    def test_read(self):
        spirometer = Spirometer()
        spirometer.connect()

        reading = spirometer.read()
        assert reading is not None
        assert isinstance(reading, SpirometerReading)
        assert reading.fvc is not None
        assert reading.fev1 is not None
        assert reading.fev1 <= reading.fvc

    def test_patient_data(self):
        spirometer = Spirometer()
        spirometer.set_patient_data(age=45, height_cm=175, weight_kg=80, sex="male")
        spirometer.connect()

        reading = spirometer.read()
        assert reading.predicted_fvc is not None
        assert reading.predicted_fev1 is not None

    def test_pattern_detection(self):
        reading = SpirometerReading(
            fvc=4.0,
            fev1=3.2,
            fev1_fvc_ratio=80.0,
            predicted_fvc=4.2,
            predicted_fev1=3.4
        )
        assert reading.pattern == "normal"

        reading = SpirometerReading(
            fvc=4.0,
            fev1=2.0,
            fev1_fvc_ratio=50.0,  # Low ratio indicates obstruction
        )
        assert reading.pattern == "obstructive"

    def test_reproducibility(self):
        spirometer = Spirometer()
        spirometer.connect()

        # Take multiple tests
        for _ in range(3):
            spirometer.read()

        repro = spirometer.get_reproducibility()
        assert "reproducible" in repro

    def test_best_test(self):
        spirometer = Spirometer()
        spirometer.connect()

        for _ in range(3):
            spirometer.read()

        best = spirometer.get_best_test()
        assert best is not None


class TestSensorInfo:
    """Tests for common sensor functionality."""

    def test_sensor_info(self):
        cgm = ContinuousGlucoseMonitor()
        cgm.connect()

        info = cgm.get_info()
        assert "device_id" in info
        assert "name" in info
        assert "type" in info
        assert "status" in info
        assert info["type"] == "continuous_glucose_monitor"

    def test_sensor_repr(self):
        oximeter = PulseOximeter()
        repr_str = repr(oximeter)
        assert "PulseOximeter" in repr_str

    def test_callbacks(self):
        readings_received = []

        def on_reading(reading):
            readings_received.append(reading)

        oximeter = PulseOximeter()
        oximeter.on_reading(on_reading)
        oximeter.connect()
        oximeter.read()

        assert len(readings_received) == 1
