"""Nonin pulse oximeter vendor integration."""

from datetime import datetime, timedelta
from typing import Optional

from biosensors.vendors.base import (
    BLEVendorAdapter,
    VendorInfo,
    DeviceCapability,
    AuthCredentials,
)
from biosensors.models.readings import OximeterReading


class NoninOnyx(BLEVendorAdapter[OximeterReading]):
    """Nonin Onyx pulse oximeter integration."""

    def __init__(self, credentials: Optional[AuthCredentials] = None):
        super().__init__(credentials)

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="Nonin Onyx",
            manufacturer="Nonin Medical",
            model="Onyx II 9550 / 3230",
            regulatory_clearances=["FDA", "CE"],
            capabilities=[
                DeviceCapability.ON_DEMAND_READING,
                DeviceCapability.BLUETOOTH_LE,
                DeviceCapability.OFFLINE_STORAGE,
            ],
            supported_platforms=["iOS", "Android", "Windows"],
            cloud_api_available=False,
        )

    @property
    def service_uuid(self) -> str:
        return "46a970e0-0d5f-11e2-8b5e-0002a5d5c51b"  # Nonin custom service

    @property
    def characteristic_uuids(self) -> dict[str, str]:
        return {
            "oximetry": "0aad7ea0-0d60-11e2-8e3c-0002a5d5c51b",
            "pleth": "34e27863-76ff-4f8e-96f1-9e3993aa6199",
        }

    async def authenticate(self) -> bool:
        self._is_authenticated = True
        return True

    async def discover_devices(self) -> list[dict]:
        return [{
            "device_id": "nonin_onyx_001",
            "address": "11:22:33:44:55:66",
            "name": "Nonin_Onyx",
            "rssi": -55,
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
            spo2=round(random.gauss(97, 1.5), 1),
            pulse_rate=round(random.gauss(75, 10)),
            perfusion_index=round(random.gauss(2.8, 0.8), 2),
            device_id="nonin_onyx",
            quality_score=0.96,
        )

    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[OximeterReading]:
        return []

    async def get_spot_check(self) -> OximeterReading:
        """Perform a spot-check measurement (8 seconds)."""
        # Nonin recommends 8-second measurements for accuracy
        import asyncio
        await asyncio.sleep(0.5)  # Simulated measurement time
        return await self.read()
