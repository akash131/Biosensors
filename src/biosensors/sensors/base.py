"""Base sensor interface and common types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Generic, TypeVar, Optional
import uuid


class SensorStatus(Enum):
    """Status of a biosensor device."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    STREAMING = "streaming"
    ERROR = "error"
    CALIBRATING = "calibrating"


class ConnectionType(Enum):
    """Connection type for biosensor devices."""
    BLUETOOTH = "bluetooth"
    USB = "usb"
    WIFI = "wifi"
    NFC = "nfc"
    SERIAL = "serial"
    SIMULATED = "simulated"


T = TypeVar("T")


@dataclass
class SensorConfig:
    """Configuration for a biosensor."""
    device_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Unknown Sensor"
    connection_type: ConnectionType = ConnectionType.BLUETOOTH
    sampling_rate_hz: float = 1.0
    auto_reconnect: bool = True
    timeout_seconds: float = 30.0
    calibration_data: Optional[dict[str, Any]] = None


class BaseSensor(ABC, Generic[T]):
    """
    Abstract base class for all biosensor implementations.

    Type parameter T represents the reading type for this sensor.
    """

    def __init__(self, config: Optional[SensorConfig] = None):
        self._config = config or SensorConfig()
        self._status = SensorStatus.DISCONNECTED
        self._last_reading: Optional[T] = None
        self._callbacks: list[Callable[[T], None]] = []
        self._error_callbacks: list[Callable[[Exception], None]] = []
        self._connected_at: Optional[datetime] = None

    @property
    def device_id(self) -> str:
        """Unique identifier for this sensor."""
        return self._config.device_id

    @property
    def name(self) -> str:
        """Human-readable name for this sensor."""
        return self._config.name

    @property
    def status(self) -> SensorStatus:
        """Current status of the sensor."""
        return self._status

    @property
    def is_connected(self) -> bool:
        """Whether the sensor is currently connected."""
        return self._status in (SensorStatus.CONNECTED, SensorStatus.STREAMING)

    @property
    def last_reading(self) -> Optional[T]:
        """Most recent reading from the sensor."""
        return self._last_reading

    @property
    def config(self) -> SensorConfig:
        """Sensor configuration."""
        return self._config

    @property
    @abstractmethod
    def sensor_type(self) -> str:
        """Type identifier for this sensor."""
        pass

    @abstractmethod
    def connect(self) -> bool:
        """
        Establish connection to the sensor.

        Returns:
            True if connection successful, False otherwise.
        """
        pass

    @abstractmethod
    def disconnect(self) -> bool:
        """
        Disconnect from the sensor.

        Returns:
            True if disconnection successful, False otherwise.
        """
        pass

    @abstractmethod
    def read(self) -> Optional[T]:
        """
        Take a single reading from the sensor.

        Returns:
            The reading, or None if reading failed.
        """
        pass

    @abstractmethod
    def start_streaming(self) -> bool:
        """
        Start continuous data streaming from the sensor.

        Returns:
            True if streaming started successfully.
        """
        pass

    @abstractmethod
    def stop_streaming(self) -> bool:
        """
        Stop continuous data streaming.

        Returns:
            True if streaming stopped successfully.
        """
        pass

    def calibrate(self, reference_value: Any = None) -> bool:
        """
        Calibrate the sensor with an optional reference value.

        Args:
            reference_value: Known reference value for calibration.

        Returns:
            True if calibration successful.
        """
        self._status = SensorStatus.CALIBRATING
        # Default implementation - subclasses should override
        self._status = SensorStatus.CONNECTED if self.is_connected else SensorStatus.DISCONNECTED
        return True

    def on_reading(self, callback: Callable[[T], None]) -> None:
        """Register a callback for new readings."""
        self._callbacks.append(callback)

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        """Register a callback for errors."""
        self._error_callbacks.append(callback)

    def _emit_reading(self, reading: T) -> None:
        """Emit a reading to all registered callbacks."""
        self._last_reading = reading
        for callback in self._callbacks:
            try:
                callback(reading)
            except Exception:
                pass  # Don't let callback errors break streaming

    def _emit_error(self, error: Exception) -> None:
        """Emit an error to all registered callbacks."""
        for callback in self._error_callbacks:
            try:
                callback(error)
            except Exception:
                pass

    def get_info(self) -> dict[str, Any]:
        """Get sensor information."""
        return {
            "device_id": self.device_id,
            "name": self.name,
            "type": self.sensor_type,
            "status": self._status.value,
            "connection_type": self._config.connection_type.value,
            "sampling_rate_hz": self._config.sampling_rate_hz,
            "connected_at": self._connected_at.isoformat() if self._connected_at else None,
        }

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r}, status={self._status.value})"
