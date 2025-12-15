"""Bluetooth Low Energy communication manager."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
import asyncio


class BLEState(Enum):
    """BLE adapter state."""
    UNKNOWN = "unknown"
    POWERED_OFF = "powered_off"
    POWERED_ON = "powered_on"
    SCANNING = "scanning"


@dataclass
class BLEDevice:
    """Discovered BLE device."""
    address: str
    name: Optional[str] = None
    rssi: int = -100
    service_uuids: list[str] = field(default_factory=list)
    manufacturer_data: dict[int, bytes] = field(default_factory=dict)
    last_seen: datetime = field(default_factory=datetime.now)

    @property
    def signal_strength(self) -> str:
        """Human-readable signal strength."""
        if self.rssi >= -50:
            return "excellent"
        elif self.rssi >= -60:
            return "good"
        elif self.rssi >= -70:
            return "fair"
        return "weak"


class BluetoothManager:
    """
    Bluetooth Low Energy manager for biosensor communication.

    Handles device discovery, connection, and characteristic operations.
    Uses bleak library for cross-platform BLE support.
    """

    def __init__(self):
        self._state = BLEState.UNKNOWN
        self._discovered_devices: dict[str, BLEDevice] = {}
        self._connected_device: Optional[str] = None
        self._client = None  # BleakClient instance
        self._scan_callbacks: list[Callable[[BLEDevice], None]] = []
        self._notification_handlers: dict[str, Callable[[bytes], None]] = {}

    @property
    def state(self) -> BLEState:
        """Current Bluetooth adapter state."""
        return self._state

    @property
    def is_scanning(self) -> bool:
        """Whether currently scanning for devices."""
        return self._state == BLEState.SCANNING

    @property
    def is_connected(self) -> bool:
        """Whether connected to a device."""
        return self._connected_device is not None

    @property
    def discovered_devices(self) -> list[BLEDevice]:
        """List of discovered devices."""
        return list(self._discovered_devices.values())

    async def check_bluetooth_available(self) -> bool:
        """Check if Bluetooth is available and powered on."""
        try:
            # Would use bleak.BleakScanner to check adapter
            self._state = BLEState.POWERED_ON
            return True
        except Exception:
            self._state = BLEState.POWERED_OFF
            return False

    async def start_scan(
        self,
        duration: float = 10.0,
        service_uuids: Optional[list[str]] = None,
        callback: Optional[Callable[[BLEDevice], None]] = None
    ) -> list[BLEDevice]:
        """
        Scan for BLE devices.

        Args:
            duration: Scan duration in seconds.
            service_uuids: Filter by service UUIDs.
            callback: Called for each discovered device.

        Returns:
            List of discovered devices.
        """
        if callback:
            self._scan_callbacks.append(callback)

        self._state = BLEState.SCANNING
        self._discovered_devices.clear()

        # Would use bleak.BleakScanner:
        # async with BleakScanner(service_uuids=service_uuids) as scanner:
        #     await asyncio.sleep(duration)
        #     for device in scanner.discovered_devices:
        #         ...

        # Simulated discovery
        await asyncio.sleep(min(duration, 0.5))

        # Simulate finding some devices
        sample_devices = [
            BLEDevice(
                address="AA:BB:CC:DD:EE:01",
                name="Dexcom G6",
                rssi=-55,
                service_uuids=["0000febc-0000-1000-8000-00805f9b34fb"],
            ),
            BLEDevice(
                address="AA:BB:CC:DD:EE:02",
                name="Omron BP",
                rssi=-62,
                service_uuids=["00001810-0000-1000-8000-00805f9b34fb"],
            ),
            BLEDevice(
                address="AA:BB:CC:DD:EE:03",
                name="MightySat",
                rssi=-48,
                service_uuids=["0000180d-0000-1000-8000-00805f9b34fb"],
            ),
        ]

        for device in sample_devices:
            self._discovered_devices[device.address] = device
            for cb in self._scan_callbacks:
                try:
                    cb(device)
                except Exception:
                    pass

        self._state = BLEState.POWERED_ON
        self._scan_callbacks = [c for c in self._scan_callbacks if c != callback]

        return list(self._discovered_devices.values())

    async def stop_scan(self) -> None:
        """Stop scanning for devices."""
        self._state = BLEState.POWERED_ON

    async def connect(
        self,
        address: str,
        timeout: float = 10.0
    ) -> bool:
        """
        Connect to a BLE device.

        Args:
            address: Device MAC address.
            timeout: Connection timeout in seconds.

        Returns:
            True if connection successful.
        """
        try:
            # Would use: self._client = BleakClient(address)
            # await self._client.connect(timeout=timeout)
            self._connected_device = address
            return True
        except Exception:
            return False

    async def disconnect(self) -> bool:
        """Disconnect from current device."""
        if self._client:
            # await self._client.disconnect()
            pass
        self._connected_device = None
        self._client = None
        return True

    async def read_characteristic(
        self,
        uuid: str
    ) -> Optional[bytes]:
        """
        Read a characteristic value.

        Args:
            uuid: Characteristic UUID.

        Returns:
            Characteristic value as bytes.
        """
        if not self.is_connected:
            return None

        # Would use: return await self._client.read_gatt_char(uuid)
        return b"\x00"

    async def write_characteristic(
        self,
        uuid: str,
        data: bytes,
        response: bool = True
    ) -> bool:
        """
        Write to a characteristic.

        Args:
            uuid: Characteristic UUID.
            data: Data to write.
            response: Whether to wait for response.

        Returns:
            True if write successful.
        """
        if not self.is_connected:
            return False

        # Would use: await self._client.write_gatt_char(uuid, data, response)
        return True

    async def start_notify(
        self,
        uuid: str,
        handler: Callable[[bytes], None]
    ) -> bool:
        """
        Start notifications for a characteristic.

        Args:
            uuid: Characteristic UUID.
            handler: Callback for notifications.

        Returns:
            True if notifications started.
        """
        if not self.is_connected:
            return False

        self._notification_handlers[uuid] = handler
        # Would use: await self._client.start_notify(uuid, handler)
        return True

    async def stop_notify(self, uuid: str) -> bool:
        """Stop notifications for a characteristic."""
        if uuid in self._notification_handlers:
            del self._notification_handlers[uuid]
            # Would use: await self._client.stop_notify(uuid)
        return True

    async def get_services(self) -> list[dict]:
        """Get all GATT services on connected device."""
        if not self.is_connected:
            return []

        # Would use: return self._client.services
        return []

    def get_device(self, address: str) -> Optional[BLEDevice]:
        """Get a discovered device by address."""
        return self._discovered_devices.get(address)


# Known service UUIDs for biosensor devices
KNOWN_SERVICES = {
    "blood_pressure": "00001810-0000-1000-8000-00805f9b34fb",
    "heart_rate": "0000180d-0000-1000-8000-00805f9b34fb",
    "pulse_oximeter": "00001822-0000-1000-8000-00805f9b34fb",
    "glucose": "00001808-0000-1000-8000-00805f9b34fb",
    "health_thermometer": "00001809-0000-1000-8000-00805f9b34fb",
    "continuous_glucose": "0000181f-0000-1000-8000-00805f9b34fb",
}


async def scan_for_biosensors(
    duration: float = 10.0
) -> dict[str, list[BLEDevice]]:
    """
    Scan for known biosensor devices.

    Returns:
        Dictionary mapping sensor type to list of devices.
    """
    manager = BluetoothManager()
    devices = await manager.start_scan(duration=duration)

    result: dict[str, list[BLEDevice]] = {}

    for device in devices:
        for sensor_type, service_uuid in KNOWN_SERVICES.items():
            if service_uuid in device.service_uuids:
                if sensor_type not in result:
                    result[sensor_type] = []
                result[sensor_type].append(device)

    return result
