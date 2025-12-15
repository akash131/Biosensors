"""Base vendor adapter interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Callable, Generic, Optional, TypeVar
import asyncio


class DeviceCapability(Enum):
    """Capabilities that a device may support."""
    CONTINUOUS_MONITORING = auto()
    ON_DEMAND_READING = auto()
    STREAMING = auto()
    OFFLINE_STORAGE = auto()
    CLOUD_SYNC = auto()
    ALERTS = auto()
    CALIBRATION = auto()
    MULTI_USER = auto()
    NFC_SCAN = auto()
    BLUETOOTH_LE = auto()
    USB = auto()
    WIFI = auto()


@dataclass
class VendorInfo:
    """Information about a device vendor."""
    name: str
    manufacturer: str
    model: str
    firmware_version: Optional[str] = None
    hardware_version: Optional[str] = None
    serial_number: Optional[str] = None
    regulatory_clearances: list[str] = field(default_factory=list)  # FDA, CE, etc.
    capabilities: list[DeviceCapability] = field(default_factory=list)
    supported_platforms: list[str] = field(default_factory=list)  # iOS, Android, Windows
    api_version: Optional[str] = None
    sdk_required: bool = False
    cloud_api_available: bool = False


@dataclass
class AuthCredentials:
    """Authentication credentials for vendor APIs."""
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    expires_at: Optional[datetime] = None
    api_key: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None


T = TypeVar("T")


class VendorAdapter(ABC, Generic[T]):
    """
    Abstract base class for vendor-specific device adapters.

    Vendor adapters translate between vendor-specific protocols/APIs
    and the standardized biosensors interface.
    """

    def __init__(self, credentials: Optional[AuthCredentials] = None):
        self._credentials = credentials
        self._is_authenticated = False
        self._device_info: Optional[VendorInfo] = None
        self._last_sync: Optional[datetime] = None
        self._event_handlers: dict[str, list[Callable]] = {}

    @property
    @abstractmethod
    def vendor_info(self) -> VendorInfo:
        """Get vendor information."""
        pass

    @property
    def is_authenticated(self) -> bool:
        """Whether currently authenticated with vendor API."""
        return self._is_authenticated

    @abstractmethod
    async def authenticate(self) -> bool:
        """
        Authenticate with the vendor's API/service.

        Returns:
            True if authentication successful.
        """
        pass

    @abstractmethod
    async def discover_devices(self) -> list[dict[str, Any]]:
        """
        Discover available devices.

        Returns:
            List of discovered device info dictionaries.
        """
        pass

    @abstractmethod
    async def connect(self, device_id: str) -> bool:
        """
        Connect to a specific device.

        Args:
            device_id: Identifier of the device to connect to.

        Returns:
            True if connection successful.
        """
        pass

    @abstractmethod
    async def disconnect(self) -> bool:
        """
        Disconnect from the current device.

        Returns:
            True if disconnection successful.
        """
        pass

    @abstractmethod
    async def read(self) -> Optional[T]:
        """
        Read data from the device.

        Returns:
            Reading in the standardized format.
        """
        pass

    @abstractmethod
    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[T]:
        """
        Retrieve historical readings.

        Args:
            start_time: Start of time range.
            end_time: End of time range.

        Returns:
            List of historical readings.
        """
        pass

    async def sync_from_cloud(self) -> list[T]:
        """
        Sync data from vendor's cloud service.

        Returns:
            List of synced readings.
        """
        raise NotImplementedError("Cloud sync not supported for this vendor")

    async def refresh_token(self) -> bool:
        """
        Refresh OAuth access token.

        Returns:
            True if token refresh successful.
        """
        if not self._credentials or not self._credentials.refresh_token:
            return False
        # Subclasses implement vendor-specific token refresh
        return False

    def on_event(self, event_type: str, handler: Callable) -> None:
        """Register an event handler."""
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)

    def _emit_event(self, event_type: str, data: Any = None) -> None:
        """Emit an event to registered handlers."""
        handlers = self._event_handlers.get(event_type, [])
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    asyncio.create_task(handler(data))
                else:
                    handler(data)
            except Exception:
                pass


class CloudVendorAdapter(VendorAdapter[T]):
    """Base class for vendors that primarily use cloud APIs."""

    def __init__(
        self,
        credentials: Optional[AuthCredentials] = None,
        base_url: Optional[str] = None
    ):
        super().__init__(credentials)
        self._base_url = base_url
        self._session = None

    @property
    @abstractmethod
    def oauth_authorize_url(self) -> str:
        """OAuth authorization URL."""
        pass

    @property
    @abstractmethod
    def oauth_token_url(self) -> str:
        """OAuth token exchange URL."""
        pass

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> dict:
        """Make an authenticated API request."""
        # Would use aiohttp or httpx in production
        raise NotImplementedError("HTTP client not configured")


class BLEVendorAdapter(VendorAdapter[T]):
    """Base class for vendors using Bluetooth Low Energy."""

    def __init__(self, credentials: Optional[AuthCredentials] = None):
        super().__init__(credentials)
        self._ble_client = None
        self._device_address: Optional[str] = None

    @property
    @abstractmethod
    def service_uuid(self) -> str:
        """Primary BLE service UUID."""
        pass

    @property
    @abstractmethod
    def characteristic_uuids(self) -> dict[str, str]:
        """BLE characteristic UUIDs."""
        pass

    async def scan(self, timeout: float = 10.0) -> list[dict]:
        """
        Scan for BLE devices.

        Args:
            timeout: Scan timeout in seconds.

        Returns:
            List of discovered BLE devices.
        """
        # Would use bleak library in production
        raise NotImplementedError("BLE scanning requires bleak library")
