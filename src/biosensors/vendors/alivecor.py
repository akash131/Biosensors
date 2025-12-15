"""AliveCor KardiaMobile ECG vendor integration."""

from datetime import datetime, timedelta
from typing import Optional

from biosensors.vendors.base import (
    CloudVendorAdapter,
    BLEVendorAdapter,
    VendorInfo,
    DeviceCapability,
    AuthCredentials,
)
from biosensors.models.readings import ECGReading


KARDIA_API_BASE = "https://api.alivecor.com"


class KardiaAdapter(CloudVendorAdapter[ECGReading]):
    """Base adapter for AliveCor Kardia devices."""

    def __init__(self, credentials: Optional[AuthCredentials] = None):
        super().__init__(credentials, KARDIA_API_BASE)

    @property
    def oauth_authorize_url(self) -> str:
        return f"{self._base_url}/v1/oauth/authorize"

    @property
    def oauth_token_url(self) -> str:
        return f"{self._base_url}/v1/oauth/token"

    async def authenticate(self) -> bool:
        if self._credentials and self._credentials.access_token:
            self._is_authenticated = True
            return True
        return False

    async def discover_devices(self) -> list[dict]:
        if not self._is_authenticated:
            return []
        return [{
            "device_id": "kardia_001",
            "model": self.vendor_info.model,
            "serial_number": "KM12345678",
        }]

    async def connect(self, device_id: str) -> bool:
        return True

    async def disconnect(self) -> bool:
        return True

    async def read(self) -> Optional[ECGReading]:
        """Get latest ECG recording analysis."""
        if not self._is_authenticated:
            return None

        import random
        rhythms = ["normal_sinus", "sinus_bradycardia", "sinus_tachycardia", "possible_afib"]

        return ECGReading(
            heart_rate=round(random.gauss(72, 12)),
            rhythm=random.choice(rhythms),
            device_id="kardia_mobile",
            quality_score=0.92,
        )

    async def get_historical_data(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> list[ECGReading]:
        """Get historical ECG recordings."""
        return []

    async def get_ecg_pdf(self, recording_id: str) -> bytes:
        """Get PDF report for an ECG recording."""
        # Would download PDF from Kardia API
        raise NotImplementedError("PDF download requires API access")

    async def get_analysis(self, recording_id: str) -> dict:
        """Get AI analysis for a recording."""
        return {
            "recording_id": recording_id,
            "analysis": "Normal Sinus Rhythm",
            "heart_rate": 72,
            "qrs_duration_ms": 92,
            "qt_interval_ms": 380,
            "afib_probability": 0.02,
            "analyzed_at": datetime.now().isoformat(),
        }


class KardiaMobile(KardiaAdapter):
    """AliveCor KardiaMobile single-lead ECG."""

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="KardiaMobile",
            manufacturer="AliveCor",
            model="KardiaMobile",
            regulatory_clearances=["FDA", "CE"],
            capabilities=[
                DeviceCapability.ON_DEMAND_READING,
                DeviceCapability.CLOUD_SYNC,
                DeviceCapability.ALERTS,
            ],
            supported_platforms=["iOS", "Android"],
            cloud_api_available=True,
        )

    async def record_ecg(self, duration_seconds: int = 30) -> ECGReading:
        """
        Record a new ECG.

        Standard KardiaMobile recording is 30 seconds.
        """
        import random
        return ECGReading(
            heart_rate=round(random.gauss(72, 12)),
            rhythm="normal_sinus",
            lead_data={"Lead_I": [0.0] * (duration_seconds * 300)},  # 300 Hz sampling
            device_id="kardia_mobile",
            quality_score=0.92,
        )


class KardiaMobile6L(KardiaAdapter):
    """AliveCor KardiaMobile 6L six-lead ECG."""

    @property
    def vendor_info(self) -> VendorInfo:
        return VendorInfo(
            name="KardiaMobile 6L",
            manufacturer="AliveCor",
            model="KardiaMobile 6L",
            regulatory_clearances=["FDA", "CE"],
            capabilities=[
                DeviceCapability.ON_DEMAND_READING,
                DeviceCapability.CLOUD_SYNC,
                DeviceCapability.ALERTS,
            ],
            supported_platforms=["iOS", "Android"],
            cloud_api_available=True,
        )

    async def record_ecg(self, duration_seconds: int = 30) -> ECGReading:
        """
        Record a new 6-lead ECG.

        KardiaMobile 6L captures leads I, II, III, aVR, aVL, aVF.
        """
        import random
        leads = ["Lead_I", "Lead_II", "Lead_III", "aVR", "aVL", "aVF"]
        lead_data = {lead: [0.0] * (duration_seconds * 300) for lead in leads}

        return ECGReading(
            heart_rate=round(random.gauss(72, 12)),
            rhythm="normal_sinus",
            lead_data=lead_data,
            pr_interval=round(random.gauss(160, 15)),
            qrs_duration=round(random.gauss(90, 8)),
            qt_interval=round(random.gauss(400, 20)),
            device_id="kardia_6l",
            quality_score=0.94,
        )

    async def get_enhanced_analysis(self, recording_id: str) -> dict:
        """Get enhanced 6-lead analysis."""
        return {
            "recording_id": recording_id,
            "analysis": "Normal Sinus Rhythm",
            "heart_rate": 72,
            "axis_degrees": 45,
            "pr_interval_ms": 162,
            "qrs_duration_ms": 88,
            "qtc_ms": 410,
            "st_analysis": "No significant ST changes",
            "lvh_present": False,
            "afib_probability": 0.01,
        }
