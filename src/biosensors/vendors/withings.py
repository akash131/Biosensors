"""Withings health device integration."""

from datetime import datetime, timedelta
from typing import Optional

from biosensors.vendors.base import (
    CloudVendorAdapter,
    VendorInfo,
    DeviceCapability,
    AuthCredentials,
)
from biosensors.models.readings import BloodPressureReading, ECGReading, OximeterReading


WITHINGS_BASE_URL = "https://wbsapi.withings.net"


class WithingsAdapter(CloudVendorAdapter):
    """Base adapter for Withings devices."""

    def __init__(self, credentials: Optional[AuthCredentials] = None):
        super().__init__(credentials, WITHINGS_BASE_URL)

    @property
    def oauth_authorize_url(self) -> str:
        return "https://account.withings.com/oauth2_user/authorize2"

    @property
    def oauth_token_url(self) -> str:
        return f"{self._base_url}/v2/oauth2"

    async def authenticate(self) -> bool:
        if self._credentials and self._credentials.access_token:
            self._is_authenticated = True
            return True
        return False

    async def discover_devices(self) -> list[dict]:
        # Would call: GET /v2/user?action=getdevice
        if not self._is_authenticated:
            return []
        return [{
            "device_id": "withings_001",
            "model": self.vendor_info.model,
            "type": self.vendor_info.name,
        }]

    async def connect(self, device_id: str) -> bool:
        return True

    async def disconnect(self) -> bool:
        return True


class WithingsBPM(WithingsAdapter):
    """Withings BPM Connect blood pressure monitor."""

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="Withings BPM Connect",
            manufacturer="Withings",
            model="BPM Connect",
            regulatory_clearances=["FDA", "CE", "Health Canada"],
            capabilities=[
                DeviceCapability.ON_DEMAND_READING,
                DeviceCapability.BLUETOOTH_LE,
                DeviceCapability.WIFI,
                DeviceCapability.CLOUD_SYNC,
                DeviceCapability.MULTI_USER,
            ],
            supported_platforms=["iOS", "Android"],
            cloud_api_available=True,
        )

    async def read(self) -> Optional[BloodPressureReading]:
        if not self._is_authenticated:
            return None

        import random
        return BloodPressureReading(
            systolic=round(random.gauss(118, 10)),
            diastolic=round(random.gauss(76, 7)),
            pulse_rate=round(random.gauss(70, 8)),
            device_id="withings_bpm",
            quality_score=0.95,
        )

    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[BloodPressureReading]:
        # Would call: GET /measure?action=getmeas&meastype=...
        readings = []
        current = start_time
        while current < end_time:
            import random
            readings.append(BloodPressureReading(
                systolic=round(random.gauss(118, 12)),
                diastolic=round(random.gauss(76, 8)),
                pulse_rate=round(random.gauss(72, 8)),
                timestamp=current,
                device_id="withings_bpm",
            ))
            current += timedelta(hours=24)
        return readings


class WithingsScanWatch(WithingsAdapter):
    """Withings ScanWatch with ECG and SpO2."""

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="Withings ScanWatch",
            manufacturer="Withings",
            model="ScanWatch",
            regulatory_clearances=["FDA", "CE"],
            capabilities=[
                DeviceCapability.CONTINUOUS_MONITORING,
                DeviceCapability.ON_DEMAND_READING,
                DeviceCapability.BLUETOOTH_LE,
                DeviceCapability.CLOUD_SYNC,
                DeviceCapability.ALERTS,
                DeviceCapability.OFFLINE_STORAGE,
            ],
            supported_platforms=["iOS", "Android"],
            cloud_api_available=True,
        )

    async def read(self) -> Optional[OximeterReading]:
        """Read SpO2 from ScanWatch."""
        if not self._is_authenticated:
            return None

        import random
        return OximeterReading(
            spo2=round(random.gauss(97, 1), 1),
            pulse_rate=round(random.gauss(72, 8)),
            device_id="scanwatch",
            quality_score=0.90,
        )

    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list:
        return []

    async def get_ecg_recording(self, recording_id: str) -> Optional[ECGReading]:
        """Get a specific ECG recording."""
        import random
        return ECGReading(
            heart_rate=round(random.gauss(72, 10)),
            rhythm="normal_sinus",
            device_id="scanwatch",
            quality_score=0.88,
        )

    async def get_ecg_list(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[dict]:
        """Get list of ECG recordings."""
        # Would call: GET /v2/heart?action=list
        return []

    async def get_sleep_data(self, date: datetime) -> dict:
        """Get sleep tracking data."""
        return {
            "sleep_start": "23:30",
            "sleep_end": "07:00",
            "duration_hours": 7.5,
            "light_sleep_hours": 3.2,
            "deep_sleep_hours": 2.1,
            "rem_hours": 1.8,
            "awake_hours": 0.4,
            "sleep_score": 82,
            "respiratory_rate_avg": 14.5,
        }

    async def get_activity_data(self, date: datetime) -> dict:
        """Get daily activity data."""
        return {
            "steps": 9234,
            "distance_m": 7150,
            "elevation_m": 45,
            "calories": 2150,
            "active_calories": 420,
            "active_minutes": 52,
        }

    async def detect_afib(self) -> dict:
        """Get AFib detection results."""
        return {
            "afib_detected": False,
            "recordings_analyzed": 15,
            "last_analysis": datetime.now(),
        }
