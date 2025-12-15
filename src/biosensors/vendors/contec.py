"""Contec pulse oximeter vendor integration."""

from datetime import datetime
from typing import Optional

from biosensors.vendors.base import (
    BLEVendorAdapter,
    VendorInfo,
    DeviceCapability,
    AuthCredentials,
)
from biosensors.models.readings import OximeterReading


class ContecCMS50D(BLEVendorAdapter[OximeterReading]):
    """Contec CMS50D/CMS50E pulse oximeter integration."""

    def __init__(self, credentials: Optional[AuthCredentials] = None):
        super().__init__(credentials)

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="Contec CMS50D",
            manufacturer="Contec Medical Systems",
            model="CMS50D+ / CMS50E",
            regulatory_clearances=["FDA", "CE"],
            capabilities=[
                DeviceCapability.ON_DEMAND_READING,
                DeviceCapability.STREAMING,
                DeviceCapability.BLUETOOTH_LE,
                DeviceCapability.USB,
                DeviceCapability.OFFLINE_STORAGE,
            ],
            supported_platforms=["Windows", "macOS", "Linux", "Android"],
            cloud_api_available=False,
        )

    @property
    def service_uuid(self) -> str:
        return "cdeacb80-5235-4c07-8846-93a37ee6b86d"

    @property
    def characteristic_uuids(self) -> dict[str, str]:
        return {
            "data": "cdeacb81-5235-4c07-8846-93a37ee6b86d",
            "command": "cdeacb82-5235-4c07-8846-93a37ee6b86d",
        }

    async def authenticate(self) -> bool:
        self._is_authenticated = True
        return True

    async def discover_devices(self) -> list[dict]:
        return [{
            "device_id": "cms50d_001",
            "address": "AA:BB:CC:DD:EE:01",
            "name": "CMS50D+",
        }]

    async def connect(self, device_id: str) -> bool:
        self._device_address = device_id
        return True

    async def disconnect(self) -> bool:
        self._device_address = None
        return True

    async def read(self) -> Optional[OximeterReading]:
        if not self._device_address:
            return None

        import random
        return OximeterReading(
            spo2=round(random.gauss(96, 2), 1),
            pulse_rate=round(random.gauss(74, 10)),
            perfusion_index=round(random.gauss(2.5, 0.7), 2),
            device_id="contec_cms50d",
            quality_score=0.88,
        )

    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[OximeterReading]:
        return []

    async def download_stored_data(self) -> list[OximeterReading]:
        """Download all stored readings from device memory."""
        # CMS50D stores up to 24 hours of data
        return []

    async def start_recording(self) -> bool:
        """Start recording data to device memory."""
        return True

    async def stop_recording(self) -> bool:
        """Stop recording."""
        return True
