"""Device discovery service for finding biosensor devices."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
import asyncio


class DiscoveryMethod(Enum):
    """Methods for discovering devices."""
    BLUETOOTH_LE = "bluetooth_le"
    USB = "usb"
    WIFI = "wifi"
    NFC = "nfc"
    CLOUD = "cloud"


@dataclass
class DiscoveredDevice:
    """Information about a discovered device."""
    device_id: str
    name: str
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    sensor_type: Optional[str] = None  # glucose, oximeter, ecg, bp, spirometer
    discovery_method: DiscoveryMethod = DiscoveryMethod.BLUETOOTH_LE
    address: Optional[str] = None
    rssi: Optional[int] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    discovered_at: datetime = field(default_factory=datetime.now)

    @property
    def signal_quality(self) -> Optional[str]:
        """Signal quality based on RSSI."""
        if self.rssi is None:
            return None
        if self.rssi >= -50:
            return "excellent"
        elif self.rssi >= -60:
            return "good"
        elif self.rssi >= -70:
            return "fair"
        return "weak"


# Known device patterns for identification
DEVICE_PATTERNS = {
    # Glucose monitors
    "dexcom": {
        "name_patterns": ["Dexcom", "DX"],
        "sensor_type": "glucose",
        "manufacturer": "Dexcom",
    },
    "freestyle": {
        "name_patterns": ["FreeStyle", "Libre"],
        "sensor_type": "glucose",
        "manufacturer": "Abbott",
    },
    "guardian": {
        "name_patterns": ["Guardian", "Medtronic"],
        "sensor_type": "glucose",
        "manufacturer": "Medtronic",
    },
    # Pulse oximeters
    "masimo": {
        "name_patterns": ["MightySat", "Masimo"],
        "sensor_type": "oximeter",
        "manufacturer": "Masimo",
    },
    "nonin": {
        "name_patterns": ["Nonin", "Onyx"],
        "sensor_type": "oximeter",
        "manufacturer": "Nonin",
    },
    "contec": {
        "name_patterns": ["CMS50", "Contec"],
        "sensor_type": "oximeter",
        "manufacturer": "Contec",
    },
    # Blood pressure
    "omron": {
        "name_patterns": ["Omron", "BP"],
        "sensor_type": "blood_pressure",
        "manufacturer": "Omron",
    },
    "withings": {
        "name_patterns": ["Withings", "BPM"],
        "sensor_type": "blood_pressure",
        "manufacturer": "Withings",
    },
    # ECG
    "kardia": {
        "name_patterns": ["Kardia", "AliveCor"],
        "sensor_type": "ecg",
        "manufacturer": "AliveCor",
    },
    "apple_watch": {
        "name_patterns": ["Apple Watch"],
        "sensor_type": "multi",
        "manufacturer": "Apple",
    },
    # Spirometry
    "spirobank": {
        "name_patterns": ["Spirobank", "MIR"],
        "sensor_type": "spirometer",
        "manufacturer": "MIR",
    },
}


class DeviceDiscovery:
    """
    Unified device discovery service.

    Discovers biosensor devices across multiple transport methods
    and identifies them based on known patterns.
    """

    def __init__(self):
        self._discovered_devices: dict[str, DiscoveredDevice] = {}
        self._callbacks: list[Callable[[DiscoveredDevice], None]] = []
        self._scan_tasks: dict[DiscoveryMethod, asyncio.Task] = {}
        self._is_scanning = False

    @property
    def is_scanning(self) -> bool:
        """Whether currently scanning."""
        return self._is_scanning

    @property
    def discovered_devices(self) -> list[DiscoveredDevice]:
        """List of all discovered devices."""
        return list(self._discovered_devices.values())

    def on_device_discovered(
        self,
        callback: Callable[[DiscoveredDevice], None]
    ) -> None:
        """Register callback for device discovery."""
        self._callbacks.append(callback)

    async def start_discovery(
        self,
        methods: Optional[list[DiscoveryMethod]] = None,
        duration: float = 30.0,
        sensor_types: Optional[list[str]] = None
    ) -> list[DiscoveredDevice]:
        """
        Start device discovery.

        Args:
            methods: Discovery methods to use (default: all)
            duration: Discovery duration in seconds
            sensor_types: Filter by sensor types

        Returns:
            List of discovered devices.
        """
        if methods is None:
            methods = [DiscoveryMethod.BLUETOOTH_LE]

        self._is_scanning = True
        self._discovered_devices.clear()

        tasks = []
        for method in methods:
            if method == DiscoveryMethod.BLUETOOTH_LE:
                task = asyncio.create_task(
                    self._discover_bluetooth(duration, sensor_types)
                )
            elif method == DiscoveryMethod.USB:
                task = asyncio.create_task(
                    self._discover_usb(sensor_types)
                )
            elif method == DiscoveryMethod.CLOUD:
                task = asyncio.create_task(
                    self._discover_cloud(sensor_types)
                )
            else:
                continue

            self._scan_tasks[method] = task
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        self._is_scanning = False
        return list(self._discovered_devices.values())

    async def stop_discovery(self) -> None:
        """Stop all discovery operations."""
        for task in self._scan_tasks.values():
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        self._scan_tasks.clear()
        self._is_scanning = False

    async def _discover_bluetooth(
        self,
        duration: float,
        sensor_types: Optional[list[str]]
    ) -> None:
        """Discover Bluetooth LE devices."""
        from biosensors.transport.bluetooth import BluetoothManager

        manager = BluetoothManager()

        def on_device(ble_device):
            device = self._identify_device(
                device_id=ble_device.address,
                name=ble_device.name,
                method=DiscoveryMethod.BLUETOOTH_LE,
                rssi=ble_device.rssi,
            )

            if device and (sensor_types is None or device.sensor_type in sensor_types):
                self._add_device(device)

        devices = await manager.start_scan(
            duration=duration,
            callback=on_device
        )

        for ble_device in devices:
            device = self._identify_device(
                device_id=ble_device.address,
                name=ble_device.name,
                method=DiscoveryMethod.BLUETOOTH_LE,
                rssi=ble_device.rssi,
            )
            if device and (sensor_types is None or device.sensor_type in sensor_types):
                self._add_device(device)

    async def _discover_usb(
        self,
        sensor_types: Optional[list[str]]
    ) -> None:
        """Discover USB-connected devices."""
        # Would use pyusb or similar to enumerate USB devices
        # Check for known VID/PID combinations
        pass

    async def _discover_cloud(
        self,
        sensor_types: Optional[list[str]]
    ) -> None:
        """Discover devices registered with cloud services."""
        # Would query configured vendor APIs for linked devices
        pass

    def _identify_device(
        self,
        device_id: str,
        name: Optional[str],
        method: DiscoveryMethod,
        rssi: Optional[int] = None,
        **metadata
    ) -> Optional[DiscoveredDevice]:
        """Identify a device based on known patterns."""
        if not name:
            return None

        name_lower = name.lower()

        for pattern_id, pattern in DEVICE_PATTERNS.items():
            for name_pattern in pattern["name_patterns"]:
                if name_pattern.lower() in name_lower:
                    return DiscoveredDevice(
                        device_id=device_id,
                        name=name,
                        manufacturer=pattern.get("manufacturer"),
                        model=pattern_id,
                        sensor_type=pattern["sensor_type"],
                        discovery_method=method,
                        address=device_id,
                        rssi=rssi,
                        metadata=metadata,
                    )

        # Unknown device
        return DiscoveredDevice(
            device_id=device_id,
            name=name,
            discovery_method=method,
            address=device_id,
            rssi=rssi,
            metadata=metadata,
        )

    def _add_device(self, device: DiscoveredDevice) -> None:
        """Add a discovered device and notify callbacks."""
        if device.device_id not in self._discovered_devices:
            self._discovered_devices[device.device_id] = device

            for callback in self._callbacks:
                try:
                    callback(device)
                except Exception:
                    pass

    def get_devices_by_type(self, sensor_type: str) -> list[DiscoveredDevice]:
        """Get discovered devices of a specific type."""
        return [
            d for d in self._discovered_devices.values()
            if d.sensor_type == sensor_type
        ]

    def get_device(self, device_id: str) -> Optional[DiscoveredDevice]:
        """Get a specific discovered device."""
        return self._discovered_devices.get(device_id)
