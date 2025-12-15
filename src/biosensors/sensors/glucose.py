"""Continuous Glucose Monitor (CGM) sensor implementation."""

from datetime import datetime
from typing import Optional
import random
import threading
import time

from biosensors.sensors.base import BaseSensor, SensorConfig, SensorStatus, ConnectionType
from biosensors.models.readings import GlucoseReading, GlucoseUnit, GlucoseTrend
from biosensors.utils.validation import validate_glucose
from biosensors.utils.processing import calculate_trend


class ContinuousGlucoseMonitor(BaseSensor[GlucoseReading]):
    """
    Continuous Glucose Monitor (CGM) sensor implementation.

    CGMs measure interstitial fluid glucose levels continuously,
    typically every 1-5 minutes, and can detect trends in glucose changes.

    Example:
        >>> cgm = ContinuousGlucoseMonitor()
        >>> cgm.connect()
        >>> reading = cgm.read()
        >>> print(f"Glucose: {reading.value} {reading.unit.value}")
    """

    def __init__(
        self,
        config: Optional[SensorConfig] = None,
        unit: GlucoseUnit = GlucoseUnit.MG_DL,
        alert_low: float = 70.0,
        alert_high: float = 180.0,
    ):
        if config is None:
            config = SensorConfig(
                name="CGM Sensor",
                connection_type=ConnectionType.BLUETOOTH,
                sampling_rate_hz=1/300,  # Every 5 minutes
            )
        super().__init__(config)
        self._unit = unit
        self._alert_low = alert_low
        self._alert_high = alert_high
        self._streaming_thread: Optional[threading.Thread] = None
        self._stop_streaming = threading.Event()
        self._reading_history: list[GlucoseReading] = []
        self._sensor_start_time: Optional[datetime] = None
        self._calibration_factor: float = 1.0

    @property
    def sensor_type(self) -> str:
        return "continuous_glucose_monitor"

    @property
    def sensor_age_hours(self) -> Optional[float]:
        """Hours since sensor was started."""
        if self._sensor_start_time is None:
            return None
        delta = datetime.now() - self._sensor_start_time
        return delta.total_seconds() / 3600

    def connect(self) -> bool:
        """Connect to the CGM sensor."""
        self._status = SensorStatus.CONNECTING
        # Simulate connection delay
        time.sleep(0.1)
        self._status = SensorStatus.CONNECTED
        self._connected_at = datetime.now()
        self._sensor_start_time = datetime.now()
        return True

    def disconnect(self) -> bool:
        """Disconnect from the CGM sensor."""
        self.stop_streaming()
        self._status = SensorStatus.DISCONNECTED
        self._connected_at = None
        return True

    def read(self) -> Optional[GlucoseReading]:
        """Take a single glucose reading."""
        if not self.is_connected:
            return None

        # Simulated glucose reading (in production, read from device)
        base_glucose = 100.0  # Normal fasting glucose
        variation = random.gauss(0, 15)  # Natural variation
        glucose_value = max(40, min(400, base_glucose + variation))

        # Apply calibration
        glucose_value *= self._calibration_factor

        # Calculate trend from history
        trend = self._calculate_trend()

        reading = GlucoseReading(
            value=glucose_value,
            unit=self._unit,
            trend=trend,
            trend_rate=self._calculate_trend_rate(),
            device_id=self.device_id,
            sensor_age_hours=self.sensor_age_hours,
            quality_score=self._calculate_quality_score(),
        )

        # Validate reading
        try:
            validate_glucose(reading.value, reading.unit.value)
        except Exception:
            reading.quality_score = 0.5

        self._reading_history.append(reading)
        # Keep only last 288 readings (24 hours at 5-min intervals)
        if len(self._reading_history) > 288:
            self._reading_history = self._reading_history[-288:]

        self._emit_reading(reading)
        return reading

    def start_streaming(self) -> bool:
        """Start continuous glucose monitoring."""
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

    def calibrate(self, reference_value: float) -> bool:
        """
        Calibrate the CGM with a fingerstick blood glucose value.

        Args:
            reference_value: Blood glucose value from fingerstick meter.

        Returns:
            True if calibration successful.
        """
        self._status = SensorStatus.CALIBRATING

        if self._last_reading is not None and self._last_reading.value > 0:
            self._calibration_factor = reference_value / self._last_reading.value
            # Clamp calibration factor to reasonable range
            self._calibration_factor = max(0.8, min(1.2, self._calibration_factor))

        self._status = SensorStatus.CONNECTED if self.is_connected else SensorStatus.DISCONNECTED
        return True

    def get_time_in_range(self, hours: int = 24) -> dict:
        """
        Calculate time-in-range statistics.

        Args:
            hours: Number of hours to analyze.

        Returns:
            Dictionary with time-in-range percentages.
        """
        if not self._reading_history:
            return {"in_range": 0, "below_range": 0, "above_range": 0}

        cutoff = datetime.now()
        recent = [r for r in self._reading_history
                  if (cutoff - r.timestamp).total_seconds() < hours * 3600]

        if not recent:
            return {"in_range": 0, "below_range": 0, "above_range": 0}

        in_range = sum(1 for r in recent if r.is_in_range)
        below = sum(1 for r in recent if r.is_low)
        above = sum(1 for r in recent if r.is_high)
        total = len(recent)

        return {
            "in_range": (in_range / total) * 100,
            "below_range": (below / total) * 100,
            "above_range": (above / total) * 100,
            "total_readings": total,
        }

    def _calculate_trend(self) -> GlucoseTrend:
        """Calculate glucose trend from recent readings."""
        if len(self._reading_history) < 3:
            return GlucoseTrend.UNKNOWN

        recent = [r.value for r in self._reading_history[-6:]]
        trend_data = calculate_trend(recent)

        direction = trend_data["direction"]
        if direction == "rising_rapidly":
            return GlucoseTrend.RISING_RAPIDLY
        elif direction == "rising":
            return GlucoseTrend.RISING
        elif direction == "falling_rapidly":
            return GlucoseTrend.FALLING_RAPIDLY
        elif direction == "falling":
            return GlucoseTrend.FALLING
        return GlucoseTrend.STABLE

    def _calculate_trend_rate(self) -> Optional[float]:
        """Calculate rate of glucose change (unit/min)."""
        if len(self._reading_history) < 2:
            return None

        recent = self._reading_history[-3:]
        if len(recent) < 2:
            return None

        time_diff = (recent[-1].timestamp - recent[0].timestamp).total_seconds() / 60
        if time_diff == 0:
            return None

        value_diff = recent[-1].value - recent[0].value
        return value_diff / time_diff

    def _calculate_quality_score(self) -> float:
        """Calculate signal quality score."""
        # In production, this would analyze actual sensor signal quality
        base_quality = 0.95
        # Degrade quality as sensor ages (14-day sensors)
        age = self.sensor_age_hours or 0
        if age > 336:  # > 14 days
            return 0.0
        elif age > 288:  # > 12 days
            base_quality *= 0.8
        elif age > 240:  # > 10 days
            base_quality *= 0.9
        return base_quality
