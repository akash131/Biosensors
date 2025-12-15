"""Connection management with auto-reconnect and health monitoring."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Any, Callable, Optional, TypeVar, Generic
import asyncio
import logging


logger = logging.getLogger(__name__)


class ConnectionState(Enum):
    """Connection state."""
    DISCONNECTED = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    RECONNECTING = auto()
    FAILED = auto()


@dataclass
class ConnectionConfig:
    """Connection configuration."""
    auto_reconnect: bool = True
    max_reconnect_attempts: int = 5
    reconnect_delay_seconds: float = 2.0
    reconnect_backoff_multiplier: float = 1.5
    max_reconnect_delay_seconds: float = 60.0
    connection_timeout_seconds: float = 30.0
    health_check_interval_seconds: float = 30.0
    idle_timeout_seconds: Optional[float] = None


@dataclass
class ConnectionStats:
    """Connection statistics."""
    connected_at: Optional[datetime] = None
    disconnected_at: Optional[datetime] = None
    total_connections: int = 0
    total_disconnections: int = 0
    total_reconnect_attempts: int = 0
    successful_reconnects: int = 0
    bytes_received: int = 0
    bytes_sent: int = 0
    last_activity: Optional[datetime] = None


T = TypeVar("T")


class ConnectionManager(Generic[T]):
    """
    Manages device connections with auto-reconnect and health monitoring.

    Features:
    - Automatic reconnection with exponential backoff
    - Connection health monitoring
    - Idle timeout handling
    - Connection event callbacks
    """

    def __init__(
        self,
        device: T,
        config: Optional[ConnectionConfig] = None
    ):
        self._device = device
        self._config = config or ConnectionConfig()
        self._state = ConnectionState.DISCONNECTED
        self._stats = ConnectionStats()
        self._reconnect_attempts = 0
        self._current_reconnect_delay = self._config.reconnect_delay_seconds

        # Callbacks
        self._on_connected: list[Callable[[], None]] = []
        self._on_disconnected: list[Callable[[Optional[Exception]], None]] = []
        self._on_reconnecting: list[Callable[[int], None]] = []
        self._on_state_change: list[Callable[[ConnectionState], None]] = []

        # Tasks
        self._health_check_task: Optional[asyncio.Task] = None
        self._reconnect_task: Optional[asyncio.Task] = None
        self._idle_check_task: Optional[asyncio.Task] = None

    @property
    def state(self) -> ConnectionState:
        """Current connection state."""
        return self._state

    @property
    def is_connected(self) -> bool:
        """Whether currently connected."""
        return self._state == ConnectionState.CONNECTED

    @property
    def stats(self) -> ConnectionStats:
        """Connection statistics."""
        return self._stats

    @property
    def device(self) -> T:
        """The managed device."""
        return self._device

    def on_connected(self, callback: Callable[[], None]) -> None:
        """Register connection callback."""
        self._on_connected.append(callback)

    def on_disconnected(self, callback: Callable[[Optional[Exception]], None]) -> None:
        """Register disconnection callback."""
        self._on_disconnected.append(callback)

    def on_reconnecting(self, callback: Callable[[int], None]) -> None:
        """Register reconnecting callback (receives attempt number)."""
        self._on_reconnecting.append(callback)

    def on_state_change(self, callback: Callable[[ConnectionState], None]) -> None:
        """Register state change callback."""
        self._on_state_change.append(callback)

    async def connect(self) -> bool:
        """
        Establish connection to device.

        Returns:
            True if connection successful.
        """
        if self._state == ConnectionState.CONNECTED:
            return True

        self._set_state(ConnectionState.CONNECTING)

        try:
            # Call device's connect method
            if hasattr(self._device, 'connect'):
                if asyncio.iscoroutinefunction(self._device.connect):
                    success = await asyncio.wait_for(
                        self._device.connect(),
                        timeout=self._config.connection_timeout_seconds
                    )
                else:
                    success = self._device.connect()

                if success:
                    self._on_connect_success()
                    return True

            self._set_state(ConnectionState.FAILED)
            return False

        except asyncio.TimeoutError:
            logger.warning("Connection timeout")
            self._set_state(ConnectionState.FAILED)
            return False
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self._set_state(ConnectionState.FAILED)
            return False

    async def disconnect(self) -> bool:
        """
        Disconnect from device.

        Returns:
            True if disconnection successful.
        """
        # Cancel background tasks
        await self._cancel_tasks()

        try:
            if hasattr(self._device, 'disconnect'):
                if asyncio.iscoroutinefunction(self._device.disconnect):
                    await self._device.disconnect()
                else:
                    self._device.disconnect()
        except Exception as e:
            logger.error(f"Disconnect error: {e}")

        self._on_disconnect_success()
        return True

    async def reconnect(self) -> bool:
        """
        Attempt to reconnect to device.

        Returns:
            True if reconnection successful.
        """
        if self._state == ConnectionState.CONNECTED:
            return True

        self._set_state(ConnectionState.RECONNECTING)
        self._reconnect_attempts = 0
        self._current_reconnect_delay = self._config.reconnect_delay_seconds

        while self._reconnect_attempts < self._config.max_reconnect_attempts:
            self._reconnect_attempts += 1
            self._stats.total_reconnect_attempts += 1

            for callback in self._on_reconnecting:
                try:
                    callback(self._reconnect_attempts)
                except Exception:
                    pass

            logger.info(f"Reconnection attempt {self._reconnect_attempts}")

            try:
                if hasattr(self._device, 'connect'):
                    if asyncio.iscoroutinefunction(self._device.connect):
                        success = await asyncio.wait_for(
                            self._device.connect(),
                            timeout=self._config.connection_timeout_seconds
                        )
                    else:
                        success = self._device.connect()

                    if success:
                        self._stats.successful_reconnects += 1
                        self._on_connect_success()
                        return True

            except Exception as e:
                logger.warning(f"Reconnection attempt failed: {e}")

            # Wait before next attempt
            await asyncio.sleep(self._current_reconnect_delay)

            # Apply backoff
            self._current_reconnect_delay = min(
                self._current_reconnect_delay * self._config.reconnect_backoff_multiplier,
                self._config.max_reconnect_delay_seconds
            )

        self._set_state(ConnectionState.FAILED)
        return False

    def record_activity(self) -> None:
        """Record activity to reset idle timer."""
        self._stats.last_activity = datetime.now()

    def record_bytes_received(self, count: int) -> None:
        """Record bytes received."""
        self._stats.bytes_received += count
        self.record_activity()

    def record_bytes_sent(self, count: int) -> None:
        """Record bytes sent."""
        self._stats.bytes_sent += count
        self.record_activity()

    def _set_state(self, state: ConnectionState) -> None:
        """Set connection state and notify callbacks."""
        if self._state != state:
            self._state = state
            for callback in self._on_state_change:
                try:
                    callback(state)
                except Exception:
                    pass

    def _on_connect_success(self) -> None:
        """Handle successful connection."""
        self._set_state(ConnectionState.CONNECTED)
        self._stats.connected_at = datetime.now()
        self._stats.total_connections += 1
        self._stats.last_activity = datetime.now()
        self._reconnect_attempts = 0
        self._current_reconnect_delay = self._config.reconnect_delay_seconds

        # Start background tasks
        self._start_health_check()
        if self._config.idle_timeout_seconds:
            self._start_idle_check()

        for callback in self._on_connected:
            try:
                callback()
            except Exception:
                pass

    def _on_disconnect_success(self, error: Optional[Exception] = None) -> None:
        """Handle disconnection."""
        self._set_state(ConnectionState.DISCONNECTED)
        self._stats.disconnected_at = datetime.now()
        self._stats.total_disconnections += 1

        for callback in self._on_disconnected:
            try:
                callback(error)
            except Exception:
                pass

    def _start_health_check(self) -> None:
        """Start health check task."""
        if self._health_check_task is None or self._health_check_task.done():
            self._health_check_task = asyncio.create_task(self._health_check_loop())

    async def _health_check_loop(self) -> None:
        """Periodic health check."""
        while self._state == ConnectionState.CONNECTED:
            await asyncio.sleep(self._config.health_check_interval_seconds)

            if hasattr(self._device, 'is_connected'):
                if not self._device.is_connected:
                    logger.warning("Health check detected disconnection")
                    if self._config.auto_reconnect:
                        await self.reconnect()
                    else:
                        self._on_disconnect_success()
                    break

    def _start_idle_check(self) -> None:
        """Start idle timeout check."""
        if self._idle_check_task is None or self._idle_check_task.done():
            self._idle_check_task = asyncio.create_task(self._idle_check_loop())

    async def _idle_check_loop(self) -> None:
        """Check for idle timeout."""
        while self._state == ConnectionState.CONNECTED:
            await asyncio.sleep(10)  # Check every 10 seconds

            if self._config.idle_timeout_seconds and self._stats.last_activity:
                idle_time = (datetime.now() - self._stats.last_activity).total_seconds()
                if idle_time > self._config.idle_timeout_seconds:
                    logger.info("Idle timeout reached, disconnecting")
                    await self.disconnect()
                    break

    async def _cancel_tasks(self) -> None:
        """Cancel background tasks."""
        tasks = [self._health_check_task, self._reconnect_task, self._idle_check_task]
        for task in tasks:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
