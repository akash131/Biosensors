"""Spirometer sensor implementation for lung function testing."""

from datetime import datetime
from typing import Optional
import random
import threading
import time
import math

from biosensors.sensors.base import BaseSensor, SensorConfig, SensorStatus, ConnectionType
from biosensors.models.readings import SpirometerReading
from biosensors.utils.validation import validate_spirometry


class Spirometer(BaseSensor[SpirometerReading]):
    """
    Spirometer sensor implementation for lung function testing.

    Measures key pulmonary function parameters including FVC, FEV1,
    and peak expiratory flow.

    Example:
        >>> spirometer = Spirometer()
        >>> spirometer.set_patient_data(age=45, height_cm=175, weight_kg=80, sex="male")
        >>> spirometer.connect()
        >>> reading = spirometer.read()
        >>> print(f"FEV1: {reading.fev1}L, FVC: {reading.fvc}L")
    """

    def __init__(
        self,
        config: Optional[SensorConfig] = None,
    ):
        if config is None:
            config = SensorConfig(
                name="Spirometer",
                connection_type=ConnectionType.BLUETOOTH,
                sampling_rate_hz=100.0,  # 100 Hz flow sampling
            )
        super().__init__(config)
        self._streaming_thread: Optional[threading.Thread] = None
        self._stop_streaming = threading.Event()
        self._test_history: list[SpirometerReading] = []

        # Patient data for predicted values
        self._patient_age: Optional[int] = None
        self._patient_height_cm: Optional[float] = None
        self._patient_weight_kg: Optional[float] = None
        self._patient_sex: Optional[str] = None

    @property
    def sensor_type(self) -> str:
        return "spirometer"

    def set_patient_data(
        self,
        age: int,
        height_cm: float,
        weight_kg: float,
        sex: str
    ) -> None:
        """
        Set patient demographic data for calculating predicted values.

        Args:
            age: Patient age in years.
            height_cm: Patient height in centimeters.
            weight_kg: Patient weight in kilograms.
            sex: Patient sex ('male' or 'female').
        """
        self._patient_age = age
        self._patient_height_cm = height_cm
        self._patient_weight_kg = weight_kg
        self._patient_sex = sex.lower()

    def connect(self) -> bool:
        """Connect to the spirometer."""
        self._status = SensorStatus.CONNECTING
        time.sleep(0.1)
        self._status = SensorStatus.CONNECTED
        self._connected_at = datetime.now()
        return True

    def disconnect(self) -> bool:
        """Disconnect from the spirometer."""
        self.stop_streaming()
        self._status = SensorStatus.DISCONNECTED
        self._connected_at = None
        return True

    def read(self) -> Optional[SpirometerReading]:
        """
        Perform a spirometry test.

        Simulates a forced vital capacity (FVC) maneuver.

        Returns:
            SpirometerReading with test results.
        """
        if not self.is_connected:
            return None

        # Calculate predicted values based on patient data
        predicted_fvc = self._calculate_predicted_fvc()
        predicted_fev1 = self._calculate_predicted_fev1()

        # Simulated measurements (in production, analyze actual flow data)
        # Simulate a healthy adult with some variation
        fvc = predicted_fvc * random.gauss(0.95, 0.08) if predicted_fvc else random.gauss(4.5, 0.5)
        fev1 = fvc * random.gauss(0.80, 0.05)  # Normal FEV1/FVC ratio ~80%
        fev1 = min(fev1, fvc)  # FEV1 cannot exceed FVC

        pef = random.gauss(500, 50)  # Peak expiratory flow L/min
        fef25_75 = fev1 * random.gauss(0.7, 0.1)  # Mid-expiratory flow

        # Generate flow-volume and volume-time curves
        flow_volume = self._generate_flow_volume_curve(fvc, pef)
        volume_time = self._generate_volume_time_curve(fvc, fev1)

        # Assess test quality
        test_quality = self._assess_test_quality()

        reading = SpirometerReading(
            fvc=round(fvc, 2),
            fev1=round(fev1, 2),
            fev1_fvc_ratio=round((fev1 / fvc) * 100, 1) if fvc > 0 else None,
            pef=round(pef),
            fef25_75=round(fef25_75, 2),
            flow_volume_curve=flow_volume,
            volume_time_curve=volume_time,
            predicted_fvc=predicted_fvc,
            predicted_fev1=predicted_fev1,
            test_quality=test_quality,
            device_id=self.device_id,
            quality_score=0.9 if test_quality == "good" else 0.7 if test_quality == "acceptable" else 0.5,
        )

        # Validate readings
        try:
            validate_spirometry(reading.fvc, reading.fev1)
        except Exception:
            reading.quality_score *= 0.5

        self._test_history.append(reading)
        # Keep last 20 tests
        if len(self._test_history) > 20:
            self._test_history = self._test_history[-20:]

        self._emit_reading(reading)
        return reading

    def start_streaming(self) -> bool:
        """
        Start real-time flow monitoring during a maneuver.

        Note: Spirometry is typically not continuously streamed,
        but this can be used for real-time coaching during tests.
        """
        if not self.is_connected:
            return False

        self._status = SensorStatus.STREAMING
        self._stop_streaming.clear()
        return True

    def stop_streaming(self) -> bool:
        """Stop real-time monitoring."""
        self._stop_streaming.set()
        if self.is_connected:
            self._status = SensorStatus.CONNECTED
        return True

    def get_best_test(self) -> Optional[SpirometerReading]:
        """
        Get the best test from history based on FEV1 + FVC.

        Per ATS/ERS guidelines, report best values.

        Returns:
            Best SpirometerReading or None.
        """
        if not self._test_history:
            return None

        return max(
            self._test_history,
            key=lambda r: (r.fev1 or 0) + (r.fvc or 0)
        )

    def get_reproducibility(self) -> dict:
        """
        Assess reproducibility of recent tests.

        ATS/ERS criteria: Two largest FVC and FEV1 values
        should be within 150mL of each other.

        Returns:
            Dictionary with reproducibility assessment.
        """
        if len(self._test_history) < 2:
            return {"reproducible": False, "reason": "insufficient_tests"}

        # Get two best FVC and FEV1 values
        fvc_values = sorted([r.fvc for r in self._test_history if r.fvc], reverse=True)[:2]
        fev1_values = sorted([r.fev1 for r in self._test_history if r.fev1], reverse=True)[:2]

        if len(fvc_values) < 2 or len(fev1_values) < 2:
            return {"reproducible": False, "reason": "insufficient_valid_tests"}

        fvc_diff = abs(fvc_values[0] - fvc_values[1])
        fev1_diff = abs(fev1_values[0] - fev1_values[1])

        reproducible = fvc_diff <= 0.150 and fev1_diff <= 0.150

        return {
            "reproducible": reproducible,
            "fvc_difference_ml": round(fvc_diff * 1000),
            "fev1_difference_ml": round(fev1_diff * 1000),
            "criteria": "ATS/ERS (within 150mL)",
        }

    def _calculate_predicted_fvc(self) -> Optional[float]:
        """Calculate predicted FVC based on patient demographics."""
        if not all([self._patient_age, self._patient_height_cm, self._patient_sex]):
            return None

        height_m = self._patient_height_cm / 100
        age = self._patient_age

        # Simplified prediction equations (NHANES III reference)
        if self._patient_sex == "male":
            fvc = -0.1933 + (0.00064 * age) - (0.000269 * age * age) + (4.62 * height_m)
        else:
            fvc = -0.3560 + (0.01870 * age) - (0.000382 * age * age) + (3.29 * height_m)

        return max(0.5, round(fvc, 2))

    def _calculate_predicted_fev1(self) -> Optional[float]:
        """Calculate predicted FEV1 based on patient demographics."""
        if not all([self._patient_age, self._patient_height_cm, self._patient_sex]):
            return None

        height_m = self._patient_height_cm / 100
        age = self._patient_age

        # Simplified prediction equations (NHANES III reference)
        if self._patient_sex == "male":
            fev1 = 0.5536 - (0.01303 * age) - (0.000172 * age * age) + (3.17 * height_m)
        else:
            fev1 = 0.4333 - (0.00361 * age) - (0.000194 * age * age) + (2.45 * height_m)

        return max(0.3, round(fev1, 2))

    def _generate_flow_volume_curve(
        self,
        fvc: float,
        pef: float
    ) -> list[tuple[float, float]]:
        """
        Generate a flow-volume curve for the FVC maneuver.

        Args:
            fvc: Forced vital capacity.
            pef: Peak expiratory flow.

        Returns:
            List of (volume, flow) tuples.
        """
        curve = []
        n_points = 100

        for i in range(n_points):
            # Fraction of FVC expired
            vol_fraction = i / (n_points - 1)
            volume = vol_fraction * fvc

            # Flow profile - rapid rise to peak, then exponential decay
            if vol_fraction < 0.1:
                # Rising phase
                flow = pef * (vol_fraction / 0.1)
            else:
                # Decay phase
                flow = pef * math.exp(-3 * (vol_fraction - 0.1))

            # Add some noise
            flow += random.gauss(0, pef * 0.02)
            flow = max(0, flow)

            curve.append((round(volume, 3), round(flow, 1)))

        return curve

    def _generate_volume_time_curve(
        self,
        fvc: float,
        fev1: float
    ) -> list[tuple[float, float]]:
        """
        Generate a volume-time curve for the FVC maneuver.

        Args:
            fvc: Forced vital capacity.
            fev1: Forced expiratory volume in 1 second.

        Returns:
            List of (time, volume) tuples.
        """
        curve = []
        duration = 6.0  # Typical FVC maneuver duration
        n_points = 100

        for i in range(n_points):
            t = (i / (n_points - 1)) * duration

            # Exponential model: V(t) = FVC * (1 - exp(-k*t))
            # Solve for k using FEV1: FEV1 = FVC * (1 - exp(-k))
            if fvc > 0 and fev1 > 0:
                ratio = fev1 / fvc
                k = -math.log(1 - min(ratio, 0.99))
            else:
                k = 1.5

            volume = fvc * (1 - math.exp(-k * t))
            volume = min(volume, fvc)

            curve.append((round(t, 2), round(volume, 3)))

        return curve

    def _assess_test_quality(self) -> str:
        """Assess the quality of the spirometry test."""
        # In production, this would analyze actual test characteristics
        # (start of test, end of test, repeatability, etc.)
        r = random.random()
        if r < 0.7:
            return "good"
        elif r < 0.9:
            return "acceptable"
        return "poor"
