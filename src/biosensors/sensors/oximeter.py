"""Pulse Oximeter sensor implementation."""

from datetime import datetime
from typing import Optional
import random
import threading
import time
import math

from biosensors.sensors.base import BaseSensor, SensorConfig, SensorStatus, ConnectionType
from biosensors.models.readings import OximeterReading
from biosensors.utils.validation import validate_spo2, validate_heart_rate


class PulseOximeter(BaseSensor[OximeterReading]):
    """
    Pulse Oximeter sensor implementation.

    Pulse oximeters measure blood oxygen saturation (SpO2) and pulse rate
    using photoplethysmography (PPG) technology.

    Example:
        >>> oximeter = PulseOximeter()
        >>> oximeter.connect()
        >>> reading = oximeter.read()
        >>> print(f"SpO2: {reading.spo2}%, Pulse: {reading.pulse_rate} bpm")
    """

    def __init__(
        self,
        config: Optional[SensorConfig] = None,
        alert_low_spo2: float = 90.0,
        alert_low_pulse: float = 50.0,
        alert_high_pulse: float = 120.0,
    ):
        if config is None:
            config = SensorConfig(
                name="Pulse Oximeter",
                connection_type=ConnectionType.BLUETOOTH,
                sampling_rate_hz=1.0,  # 1 reading per second
            )
        super().__init__(config)
        self._alert_low_spo2 = alert_low_spo2
        self._alert_low_pulse = alert_low_pulse
        self._alert_high_pulse = alert_high_pulse
        self._streaming_thread: Optional[threading.Thread] = None
        self._stop_streaming = threading.Event()
        self._pleth_buffer: list[float] = []

    @property
    def sensor_type(self) -> str:
        return "pulse_oximeter"

    def connect(self) -> bool:
        """Connect to the pulse oximeter."""
        self._status = SensorStatus.CONNECTING
        time.sleep(0.1)
        self._status = SensorStatus.CONNECTED
        self._connected_at = datetime.now()
        return True

    def disconnect(self) -> bool:
        """Disconnect from the pulse oximeter."""
        self.stop_streaming()
        self._status = SensorStatus.DISCONNECTED
        self._connected_at = None
        return True

    def read(self) -> Optional[OximeterReading]:
        """Take a single oximeter reading."""
        if not self.is_connected:
            return None

        # Simulated readings (in production, read from device)
        spo2 = min(100, max(70, random.gauss(97, 1)))
        pulse = max(40, min(200, random.gauss(75, 8)))
        perfusion_index = max(0.1, random.gauss(2.0, 0.5))

        # Generate simulated pleth waveform (one cardiac cycle)
        pleth = self._generate_pleth_waveform(pulse)

        reading = OximeterReading(
            spo2=round(spo2, 1),
            pulse_rate=round(pulse),
            perfusion_index=round(perfusion_index, 2),
            pleth_waveform=pleth,
            device_id=self.device_id,
            quality_score=self._calculate_quality(perfusion_index),
        )

        # Validate readings
        try:
            validate_spo2(reading.spo2)
            validate_heart_rate(reading.pulse_rate)
        except Exception:
            reading.quality_score *= 0.5

        self._emit_reading(reading)
        return reading

    def start_streaming(self) -> bool:
        """Start continuous pulse oximetry."""
        if not self.is_connected:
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

    def _generate_pleth_waveform(self, pulse_rate: float) -> list[float]:
        """
        Generate a simulated photoplethysmogram waveform.

        Args:
            pulse_rate: Current pulse rate in bpm.

        Returns:
            List of normalized pleth values for one cardiac cycle.
        """
        # Samples for one cardiac cycle
        cycle_duration = 60 / pulse_rate  # seconds
        samples_per_cycle = int(100 * cycle_duration)  # ~100 samples/second

        waveform = []
        for i in range(samples_per_cycle):
            t = i / samples_per_cycle  # Normalized time 0-1

            # Simplified PPG waveform model
            # Systolic peak
            systolic = math.exp(-((t - 0.15) ** 2) / 0.01)
            # Dicrotic notch and secondary peak
            dicrotic = 0.3 * math.exp(-((t - 0.35) ** 2) / 0.02)

            value = systolic + dicrotic
            # Add small noise
            value += random.gauss(0, 0.02)
            waveform.append(round(value, 4))

        return waveform

    def _calculate_quality(self, perfusion_index: float) -> float:
        """Calculate signal quality based on perfusion index."""
        # Perfusion index < 0.4 indicates poor signal
        if perfusion_index < 0.4:
            return 0.3
        elif perfusion_index < 1.0:
            return 0.6
        elif perfusion_index < 2.0:
            return 0.8
        return 0.95

    def get_average_readings(self, count: int = 10) -> Optional[dict]:
        """
        Get averaged readings over multiple samples.

        Args:
            count: Number of samples to average.

        Returns:
            Dictionary with averaged SpO2 and pulse rate.
        """
        if not self.is_connected:
            return None

        readings = []
        for _ in range(count):
            reading = self.read()
            if reading:
                readings.append(reading)
            time.sleep(0.1)

        if not readings:
            return None

        avg_spo2 = sum(r.spo2 for r in readings) / len(readings)
        avg_pulse = sum(r.pulse_rate for r in readings) / len(readings)
        avg_pi = sum(r.perfusion_index or 0 for r in readings) / len(readings)

        return {
            "spo2": round(avg_spo2, 1),
            "pulse_rate": round(avg_pulse),
            "perfusion_index": round(avg_pi, 2),
            "sample_count": len(readings),
        }
