"""Dexcom CGM vendor integration."""

from datetime import datetime, timedelta
from typing import Optional
import asyncio

from biosensors.vendors.base import (
    CloudVendorAdapter,
    VendorInfo,
    DeviceCapability,
    AuthCredentials,
)
from biosensors.models.readings import GlucoseReading, GlucoseUnit, GlucoseTrend


# Dexcom API endpoints
DEXCOM_SANDBOX_BASE = "https://sandbox-api.dexcom.com"
DEXCOM_PROD_BASE = "https://api.dexcom.com"


class DexcomAdapter(CloudVendorAdapter[GlucoseReading]):
    """Base adapter for Dexcom CGM devices."""

    def __init__(
        self,
        credentials: Optional[AuthCredentials] = None,
        sandbox: bool = True
    ):
        base_url = DEXCOM_SANDBOX_BASE if sandbox else DEXCOM_PROD_BASE
        super().__init__(credentials, base_url)
        self._sandbox = sandbox
        self._user_id: Optional[str] = None

    @property
    def oauth_authorize_url(self) -> str:
        base = self._base_url
        return f"{base}/v2/oauth2/login"

    @property
    def oauth_token_url(self) -> str:
        base = self._base_url
        return f"{base}/v2/oauth2/token"

    async def authenticate(self) -> bool:
        """Authenticate with Dexcom API using OAuth2."""
        if not self._credentials:
            return False

        # In production, implement OAuth2 flow
        # This is a simplified simulation
        if self._credentials.access_token:
            self._is_authenticated = True
            return True

        return False

    async def discover_devices(self) -> list[dict]:
        """Discover linked Dexcom devices."""
        if not self._is_authenticated:
            return []

        # Dexcom API returns devices linked to user account
        # Simulated response
        return [{
            "device_id": "dexcom_cgm_001",
            "model": self.vendor_info.model,
            "transmitter_id": "ABC123",
            "sensor_inserted": datetime.now() - timedelta(days=5),
        }]

    async def connect(self, device_id: str) -> bool:
        """Connect to Dexcom device (via cloud)."""
        self._is_authenticated = True
        return True

    async def disconnect(self) -> bool:
        """Disconnect from Dexcom service."""
        return True

    async def read(self) -> Optional[GlucoseReading]:
        """Get latest glucose reading from Dexcom."""
        if not self._is_authenticated:
            return None

        # Would call: GET /v2/users/self/egvs?startDate=...&endDate=...
        # Simulated reading
        import random
        value = random.gauss(110, 20)

        return GlucoseReading(
            value=round(max(40, min(400, value)), 1),
            unit=GlucoseUnit.MG_DL,
            trend=self._convert_trend(random.randint(1, 7)),
            device_id="dexcom_cgm",
            quality_score=0.95,
        )

    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[GlucoseReading]:
        """Get historical EGV (estimated glucose values)."""
        if not self._is_authenticated:
            return []

        # Would call Dexcom EGV endpoint
        # Simulated historical data
        readings = []
        current = start_time
        while current < end_time:
            import random
            readings.append(GlucoseReading(
                value=round(random.gauss(110, 25), 1),
                unit=GlucoseUnit.MG_DL,
                trend=GlucoseTrend.STABLE,
                timestamp=current,
                device_id="dexcom_cgm",
            ))
            current += timedelta(minutes=5)

        return readings

    async def get_calibrations(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[dict]:
        """Get calibration records."""
        # Would call: GET /v2/users/self/calibrations
        return []

    async def get_events(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[dict]:
        """Get user events (meals, exercise, etc.)."""
        # Would call: GET /v2/users/self/events
        return []

    async def get_device_info(self) -> dict:
        """Get device and transmitter info."""
        # Would call: GET /v2/users/self/devices
        return {
            "transmitter_id": "ABC123",
            "transmitter_generation": "G6" if isinstance(self, DexcomG6) else "G7",
            "display_device": "receiver",
        }

    def _convert_trend(self, dexcom_trend: int) -> GlucoseTrend:
        """Convert Dexcom trend number to GlucoseTrend."""
        trend_map = {
            1: GlucoseTrend.RISING_RAPIDLY,
            2: GlucoseTrend.RISING,
            3: GlucoseTrend.RISING,
            4: GlucoseTrend.STABLE,
            5: GlucoseTrend.FALLING,
            6: GlucoseTrend.FALLING,
            7: GlucoseTrend.FALLING_RAPIDLY,
        }
        return trend_map.get(dexcom_trend, GlucoseTrend.UNKNOWN)


class DexcomG6(DexcomAdapter):
    """Dexcom G6 CGM integration."""

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="Dexcom G6",
            manufacturer="Dexcom, Inc.",
            model="G6",
            regulatory_clearances=["FDA", "CE", "Health Canada"],
            capabilities=[
                DeviceCapability.CONTINUOUS_MONITORING,
                DeviceCapability.STREAMING,
                DeviceCapability.CLOUD_SYNC,
                DeviceCapability.ALERTS,
                DeviceCapability.BLUETOOTH_LE,
            ],
            supported_platforms=["iOS", "Android"],
            cloud_api_available=True,
            api_version="v2",
        )


class DexcomG7(DexcomAdapter):
    """Dexcom G7 CGM integration."""

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="Dexcom G7",
            manufacturer="Dexcom, Inc.",
            model="G7",
            regulatory_clearances=["FDA", "CE", "Health Canada"],
            capabilities=[
                DeviceCapability.CONTINUOUS_MONITORING,
                DeviceCapability.STREAMING,
                DeviceCapability.CLOUD_SYNC,
                DeviceCapability.ALERTS,
                DeviceCapability.BLUETOOTH_LE,
            ],
            supported_platforms=["iOS", "Android", "Apple Watch"],
            cloud_api_available=True,
            api_version="v3",
        )

    async def get_glucose_statistics(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> dict:
        """Get glucose statistics (GMI, time in range, etc.)."""
        # G7-specific statistics endpoint
        return {
            "gmi": 6.8,  # Glucose Management Indicator
            "average_glucose": 135,
            "time_in_range": 72.5,
            "time_below_range": 3.2,
            "time_above_range": 24.3,
            "coefficient_of_variation": 32.1,
        }
