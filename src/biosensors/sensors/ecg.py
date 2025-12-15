"""ECG/EKG Monitor sensor implementation."""

from datetime import datetime
from typing import Optional
import random
import threading
import time
import math

from biosensors.sensors.base import BaseSensor, SensorConfig, SensorStatus, ConnectionType
from biosensors.models.readings import ECGReading
from biosensors.utils.validation import validate_heart_rate
from biosensors.utils.processing import calculate_hrv_metrics


class ECGMonitor(BaseSensor[ECGReading]):
    """
    ECG/EKG Monitor sensor implementation.

    Supports both wearable (single-lead) and clinical (multi-lead) ECG devices.
    Provides heart rate, rhythm analysis, and heart rate variability metrics.

    Example:
        >>> ecg = ECGMonitor(lead_count=1)  # Single-lead wearable
        >>> ecg.connect()
        >>> reading = ecg.read()
        >>> print(f"Heart Rate: {reading.heart_rate} bpm, Rhythm: {reading.rhythm}")
    """

    def __init__(
        self,
        config: Optional[SensorConfig] = None,
        lead_count: int = 1,
        is_clinical: bool = False,
    ):
        if config is None:
            config = SensorConfig(
                name="ECG Monitor",
                connection_type=ConnectionType.BLUETOOTH if not is_clinical else ConnectionType.USB,
                sampling_rate_hz=250.0,  # 250 Hz is common for ECG
            )
        super().__init__(config)
        self._lead_count = lead_count
        self._is_clinical = is_clinical
        self._streaming_thread: Optional[threading.Thread] = None
        self._stop_streaming = threading.Event()
        self._rr_history: list[float] = []
        self._ecg_buffer: dict[str, list[float]] = {}

        # Define leads based on configuration
        if lead_count == 1:
            self._leads = ["Lead_I"]
        elif lead_count == 3:
            self._leads = ["Lead_I", "Lead_II", "Lead_III"]
        elif lead_count == 6:
            self._leads = ["Lead_I", "Lead_II", "Lead_III", "aVR", "aVL", "aVF"]
        else:  # 12-lead
            self._leads = [
                "Lead_I", "Lead_II", "Lead_III",
                "aVR", "aVL", "aVF",
                "V1", "V2", "V3", "V4", "V5", "V6"
            ]

    @property
    def sensor_type(self) -> str:
        return "ecg_monitor"

    @property
    def lead_count(self) -> int:
        return self._lead_count

    @property
    def is_clinical(self) -> bool:
        return self._is_clinical

    def connect(self) -> bool:
        """Connect to the ECG monitor."""
        self._status = SensorStatus.CONNECTING
        time.sleep(0.2 if self._is_clinical else 0.1)
        self._status = SensorStatus.CONNECTED
        self._connected_at = datetime.now()
        return True

    def disconnect(self) -> bool:
        """Disconnect from the ECG monitor."""
        self.stop_streaming()
        self._status = SensorStatus.DISCONNECTED
        self._connected_at = None
        return True

    def read(self, duration_seconds: float = 10.0) -> Optional[ECGReading]:
        """
        Take an ECG reading.

        Args:
            duration_seconds: Duration of ECG recording.

        Returns:
            ECGReading with analysis results.
        """
        if not self.is_connected:
            return None

        samples_per_lead = int(self._config.sampling_rate_hz * duration_seconds)

        # Generate ECG data for each lead
        lead_data = {}
        for lead in self._leads:
            lead_data[lead] = self._generate_ecg_waveform(samples_per_lead)

        # Simulate heart rate and intervals
        heart_rate = max(40, min(200, random.gauss(72, 10)))

        # Generate R-R intervals
        mean_rr = 60000 / heart_rate  # Mean R-R in ms
        rr_intervals = [
            max(300, min(2000, random.gauss(mean_rr, mean_rr * 0.05)))
            for _ in range(int(duration_seconds * heart_rate / 60))
        ]
        self._rr_history.extend(rr_intervals)
        # Keep only last 5 minutes of R-R data
        max_intervals = int(5 * 60 * 2)  # ~2 beats per second max
        if len(self._rr_history) > max_intervals:
            self._rr_history = self._rr_history[-max_intervals:]

        # Calculate HRV metrics
        hrv = calculate_hrv_metrics(rr_intervals) if len(rr_intervals) >= 2 else {}

        # Simulate ECG intervals
        pr_interval = random.gauss(160, 15)  # Normal: 120-200 ms
        qrs_duration = random.gauss(90, 8)   # Normal: 80-100 ms
        qt_interval = random.gauss(400, 20)  # Normal: 350-450 ms

        # Determine rhythm
        rhythm = self._analyze_rhythm(rr_intervals, heart_rate)

        reading = ECGReading(
            heart_rate=round(heart_rate),
            lead_data=lead_data,
            rr_intervals=rr_intervals,
            hrv_sdnn=hrv.get("sdnn"),
            hrv_rmssd=hrv.get("rmssd"),
            rhythm=rhythm,
            pr_interval=round(pr_interval),
            qrs_duration=round(qrs_duration),
            qt_interval=round(qt_interval),
            device_id=self.device_id,
            quality_score=self._calculate_quality(),
        )

        try:
            validate_heart_rate(reading.heart_rate)
        except Exception:
            reading.quality_score *= 0.5

        self._emit_reading(reading)
        return reading

    def start_streaming(self) -> bool:
        """Start continuous ECG monitoring."""
        if not self.is_connected:
            return False

        self._status = SensorStatus.STREAMING
        self._stop_streaming.clear()

        def stream_loop():
            while not self._stop_streaming.is_set():
                self.read(duration_seconds=1.0)
                self._stop_streaming.wait(timeout=1.0)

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

    def get_hrv_analysis(self) -> dict:
        """
        Get comprehensive HRV analysis from collected R-R intervals.

        Returns:
            Dictionary with HRV metrics.
        """
        if len(self._rr_history) < 10:
            return {"error": "Insufficient data for HRV analysis"}

        return calculate_hrv_metrics(self._rr_history)

    def _generate_ecg_waveform(self, samples: int) -> list[float]:
        """
        Generate a simulated ECG waveform.

        Args:
            samples: Number of samples to generate.

        Returns:
            List of ECG voltage values in mV.
        """
        waveform = []
        sampling_rate = self._config.sampling_rate_hz
        heart_rate = 72  # Nominal

        for i in range(samples):
            t = i / sampling_rate
            # Position within cardiac cycle
            cycle_pos = (t * heart_rate / 60) % 1.0

            # Simplified ECG model
            value = 0.0

            # P wave (atrial depolarization)
            if 0.0 <= cycle_pos < 0.1:
                value = 0.15 * math.sin(cycle_pos * math.pi / 0.1)

            # QRS complex (ventricular depolarization)
            elif 0.12 <= cycle_pos < 0.16:
                # Q wave
                if cycle_pos < 0.13:
                    value = -0.1 * math.sin((cycle_pos - 0.12) * math.pi / 0.01)
                # R wave
                elif cycle_pos < 0.145:
                    value = 1.0 * math.sin((cycle_pos - 0.13) * math.pi / 0.015)
                # S wave
                else:
                    value = -0.2 * math.sin((cycle_pos - 0.145) * math.pi / 0.015)

            # T wave (ventricular repolarization)
            elif 0.25 <= cycle_pos < 0.40:
                value = 0.3 * math.sin((cycle_pos - 0.25) * math.pi / 0.15)

            # Add baseline wander and noise
            value += 0.02 * math.sin(2 * math.pi * 0.1 * t)  # Baseline wander
            value += random.gauss(0, 0.02)  # Noise

            waveform.append(round(value, 4))

        return waveform

    def _analyze_rhythm(self, rr_intervals: list[float], heart_rate: float) -> str:
        """
        Analyze cardiac rhythm from R-R intervals.

        Args:
            rr_intervals: List of R-R intervals in ms.
            heart_rate: Average heart rate.

        Returns:
            Rhythm classification string.
        """
        if len(rr_intervals) < 3:
            return "unknown"

        import numpy as np
        rr = np.array(rr_intervals)
        rr_std = np.std(rr)
        mean_rr = np.mean(rr)

        # Coefficient of variation
        cv = rr_std / mean_rr if mean_rr > 0 else 0

        if cv > 0.15:
            # High variability - possible AFib
            return "irregular"
        elif heart_rate < 60:
            return "sinus_bradycardia"
        elif heart_rate > 100:
            return "sinus_tachycardia"
        return "normal_sinus"

    def _calculate_quality(self) -> float:
        """Calculate signal quality score."""
        # In production, analyze actual signal quality
        base = 0.9
        if self._is_clinical:
            base = 0.95  # Clinical devices typically have better signal
        return base + random.uniform(-0.05, 0.05)
