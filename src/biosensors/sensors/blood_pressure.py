"""Blood Pressure Monitor sensor implementation."""

from datetime import datetime
from typing import Optional
import random
import threading
import time

from biosensors.sensors.base import BaseSensor, SensorConfig, SensorStatus, ConnectionType
from biosensors.models.readings import BloodPressureReading, BloodPressureCategory
from biosensors.utils.validation import validate_blood_pressure, validate_heart_rate


class BloodPressureMonitor(BaseSensor[BloodPressureReading]):
    """
    Blood Pressure Monitor sensor implementation.

    Supports both oscillometric (cuff-based) and continuous (cuffless) blood
    pressure measurement methods.

    Example:
        >>> bp_monitor = BloodPressureMonitor()
        >>> bp_monitor.connect()
        >>> reading = bp_monitor.read()
        >>> print(f"BP: {reading.systolic}/{reading.diastolic} mmHg")
    """

    def __init__(
        self,
        config: Optional[SensorConfig] = None,
        cuff_position: str = "left_arm",
        is_continuous: bool = False,
    ):
        if config is None:
            config = SensorConfig(
                name="Blood Pressure Monitor",
                connection_type=ConnectionType.BLUETOOTH,
                sampling_rate_hz=1/60 if not is_continuous else 0.5,  # Once per minute or 2Hz
            )
        super().__init__(config)
        self._cuff_position = cuff_position
        self._is_continuous = is_continuous
        self._streaming_thread: Optional[threading.Thread] = None
        self._stop_streaming = threading.Event()
        self._reading_history: list[BloodPressureReading] = []
        self._body_position = "sitting"

    @property
    def sensor_type(self) -> str:
        return "blood_pressure_monitor"

    @property
    def is_continuous(self) -> bool:
        """Whether this is a continuous (cuffless) BP monitor."""
        return self._is_continuous

    def connect(self) -> bool:
        """Connect to the blood pressure monitor."""
        self._status = SensorStatus.CONNECTING
        time.sleep(0.1)
        self._status = SensorStatus.CONNECTED
        self._connected_at = datetime.now()
        return True

    def disconnect(self) -> bool:
        """Disconnect from the blood pressure monitor."""
        self.stop_streaming()
        self._status = SensorStatus.DISCONNECTED
        self._connected_at = None
        return True

    def set_body_position(self, position: str) -> None:
        """
        Set the body position for measurement.

        Args:
            position: One of 'sitting', 'standing', 'lying'
        """
        if position in ("sitting", "standing", "lying"):
            self._body_position = position

    def read(self) -> Optional[BloodPressureReading]:
        """
        Take a blood pressure reading.

        For cuff-based monitors, this simulates the inflation/deflation cycle.
        For continuous monitors, this returns an instantaneous reading.
        """
        if not self.is_connected:
            return None

        if not self._is_continuous:
            # Simulate cuff measurement time
            self._status = SensorStatus.CALIBRATING  # Measuring
            time.sleep(0.5)  # Simulated measurement time
            self._status = SensorStatus.CONNECTED

        # Simulated readings (in production, read from device)
        # Normal BP is around 120/80
        systolic = max(70, min(250, random.gauss(120, 12)))
        diastolic = max(40, min(150, random.gauss(80, 8)))

        # Ensure systolic > diastolic
        if systolic <= diastolic:
            systolic = diastolic + 30

        pulse = max(50, min(150, random.gauss(72, 10)))

        # Adjust for body position
        if self._body_position == "standing":
            systolic += random.gauss(5, 2)
        elif self._body_position == "lying":
            systolic -= random.gauss(5, 2)

        reading = BloodPressureReading(
            systolic=round(systolic),
            diastolic=round(diastolic),
            pulse_rate=round(pulse),
            cuff_position=self._cuff_position,
            body_position=self._body_position,
            irregular_heartbeat_detected=random.random() < 0.05,  # 5% chance
            device_id=self.device_id,
            quality_score=self._calculate_quality(),
        )

        # Validate readings
        try:
            validate_blood_pressure(reading.systolic, reading.diastolic)
            if reading.pulse_rate:
                validate_heart_rate(reading.pulse_rate)
        except Exception:
            reading.quality_score *= 0.5

        self._reading_history.append(reading)
        # Keep last 100 readings
        if len(self._reading_history) > 100:
            self._reading_history = self._reading_history[-100:]

        self._emit_reading(reading)
        return reading

    def start_streaming(self) -> bool:
        """Start continuous blood pressure monitoring (for continuous monitors)."""
        if not self.is_connected:
            return False

        if not self._is_continuous:
            # Traditional cuff monitors can't really stream
            return False

        self._status = SensorStatus.STREAMING
        self._stop_streaming.clear()

        def stream_loop():
            interval = 1 / self._config.sampling_rate_hz
            while not self._stop_streaming.is_set():
                self.read()
                self._stop_streaming.wait(timeout=interval)

        self._streaming_thread = threading.Thread(target=stream_loop, daemon=True)
        self._streaming_thread.start()
        return True

    def stop_streaming(self) -> bool:
        """Stop continuous monitoring."""
        if self._streaming_thread is not None:
            self._stop_streaming.set()
            self._streaming_thread.join(timeout=5.0)
            self._streaming_thread = None

        if self.is_connected:
            self._status = SensorStatus.CONNECTED
        return True

    def get_average_readings(self, count: int = 3) -> Optional[dict]:
        """
        Take multiple readings and return the average.

        Following clinical guidelines to take multiple readings.

        Args:
            count: Number of readings to average.

        Returns:
            Dictionary with averaged values.
        """
        if not self.is_connected:
            return None

        readings = []
        for i in range(count):
            reading = self.read()
            if reading:
                readings.append(reading)
            if i < count - 1:
                time.sleep(1)  # Wait between readings

        if not readings:
            return None

        avg_systolic = sum(r.systolic for r in readings) / len(readings)
        avg_diastolic = sum(r.diastolic for r in readings) / len(readings)
        avg_pulse = sum(r.pulse_rate or 0 for r in readings) / len(readings)

        return {
            "systolic": round(avg_systolic),
            "diastolic": round(avg_diastolic),
            "pulse_rate": round(avg_pulse),
            "sample_count": len(readings),
            "category": BloodPressureReading(
                systolic=avg_systolic, diastolic=avg_diastolic
            ).category.value,
        }

    def get_statistics(self) -> dict:
        """
        Get statistics from reading history.

        Returns:
            Dictionary with BP statistics.
        """
        if not self._reading_history:
            return {}

        systolics = [r.systolic for r in self._reading_history]
        diastolics = [r.diastolic for r in self._reading_history]

        import numpy as np
        return {
            "systolic_mean": round(np.mean(systolics)),
            "systolic_std": round(np.std(systolics), 1),
            "systolic_min": round(min(systolics)),
            "systolic_max": round(max(systolics)),
            "diastolic_mean": round(np.mean(diastolics)),
            "diastolic_std": round(np.std(diastolics), 1),
            "diastolic_min": round(min(diastolics)),
            "diastolic_max": round(max(diastolics)),
            "reading_count": len(self._reading_history),
        }

    def _calculate_quality(self) -> float:
        """Calculate measurement quality score."""
        base = 0.9

        # Wrist cuffs are generally less accurate
        if "wrist" in self._cuff_position:
            base *= 0.9

        # Standing position can affect accuracy
        if self._body_position == "standing":
            base *= 0.95

        return base
