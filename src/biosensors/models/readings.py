"""Data models for biosensor readings."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class GlucoseUnit(Enum):
    """Units for glucose measurements."""
    MG_DL = "mg/dL"
    MMOL_L = "mmol/L"


class GlucoseTrend(Enum):
    """Glucose trend indicators."""
    RISING_RAPIDLY = "rising_rapidly"
    RISING = "rising"
    STABLE = "stable"
    FALLING = "falling"
    FALLING_RAPIDLY = "falling_rapidly"
    UNKNOWN = "unknown"


class BloodPressureCategory(Enum):
    """Blood pressure categories per AHA guidelines."""
    NORMAL = "normal"
    ELEVATED = "elevated"
    HIGH_STAGE_1 = "high_stage_1"
    HIGH_STAGE_2 = "high_stage_2"
    HYPERTENSIVE_CRISIS = "hypertensive_crisis"


@dataclass
class BaseReading:
    """Base class for all sensor readings."""
    timestamp: datetime = field(default_factory=datetime.now)
    reading_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    device_id: Optional[str] = None
    quality_score: float = 1.0  # 0.0 to 1.0 indicating signal quality

    def to_dict(self) -> dict:
        """Convert reading to dictionary."""
        return {
            "reading_id": self.reading_id,
            "timestamp": self.timestamp.isoformat(),
            "device_id": self.device_id,
            "quality_score": self.quality_score,
        }


@dataclass
class GlucoseReading(BaseReading):
    """Reading from a continuous glucose monitor."""
    value: float = 0.0  # Glucose level
    unit: GlucoseUnit = GlucoseUnit.MG_DL
    trend: GlucoseTrend = GlucoseTrend.UNKNOWN
    trend_rate: Optional[float] = None  # Rate of change (unit/min)
    is_calibration_required: bool = False
    sensor_age_hours: Optional[float] = None

    @property
    def value_mmol(self) -> float:
        """Get value in mmol/L."""
        if self.unit == GlucoseUnit.MMOL_L:
            return self.value
        return self.value / 18.0  # Convert mg/dL to mmol/L

    @property
    def value_mgdl(self) -> float:
        """Get value in mg/dL."""
        if self.unit == GlucoseUnit.MG_DL:
            return self.value
        return self.value * 18.0  # Convert mmol/L to mg/dL

    @property
    def is_low(self) -> bool:
        """Check if glucose is low (<70 mg/dL)."""
        return self.value_mgdl < 70

    @property
    def is_high(self) -> bool:
        """Check if glucose is high (>180 mg/dL)."""
        return self.value_mgdl > 180

    @property
    def is_in_range(self) -> bool:
        """Check if glucose is in target range (70-180 mg/dL)."""
        return 70 <= self.value_mgdl <= 180

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update({
            "value": self.value,
            "unit": self.unit.value,
            "trend": self.trend.value,
            "trend_rate": self.trend_rate,
            "is_low": self.is_low,
            "is_high": self.is_high,
            "is_in_range": self.is_in_range,
        })
        return data


@dataclass
class OximeterReading(BaseReading):
    """Reading from a pulse oximeter."""
    spo2: float = 0.0  # Blood oxygen saturation (%)
    pulse_rate: float = 0.0  # Heart rate (bpm)
    perfusion_index: Optional[float] = None  # Signal strength indicator
    pleth_waveform: Optional[list[float]] = None  # Photoplethysmogram data

    @property
    def is_hypoxic(self) -> bool:
        """Check if SpO2 indicates hypoxia (<90%)."""
        return self.spo2 < 90

    @property
    def is_normal(self) -> bool:
        """Check if SpO2 is in normal range (95-100%)."""
        return 95 <= self.spo2 <= 100

    @property
    def pulse_category(self) -> str:
        """Categorize pulse rate."""
        if self.pulse_rate < 60:
            return "bradycardia"
        elif self.pulse_rate > 100:
            return "tachycardia"
        return "normal"

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update({
            "spo2": self.spo2,
            "pulse_rate": self.pulse_rate,
            "perfusion_index": self.perfusion_index,
            "is_hypoxic": self.is_hypoxic,
            "is_normal": self.is_normal,
            "pulse_category": self.pulse_category,
        })
        return data


@dataclass
class ECGReading(BaseReading):
    """Reading from an ECG/EKG monitor."""
    heart_rate: float = 0.0  # bpm
    lead_data: dict[str, list[float]] = field(default_factory=dict)  # Lead -> samples
    rr_intervals: Optional[list[float]] = None  # R-R intervals in ms
    hrv_sdnn: Optional[float] = None  # Heart rate variability (SDNN in ms)
    hrv_rmssd: Optional[float] = None  # Heart rate variability (RMSSD in ms)
    rhythm: str = "unknown"  # e.g., "normal_sinus", "afib", "irregular"
    pr_interval: Optional[float] = None  # ms
    qrs_duration: Optional[float] = None  # ms
    qt_interval: Optional[float] = None  # ms
    st_elevation: Optional[float] = None  # mV

    @property
    def is_afib_suspected(self) -> bool:
        """Check if atrial fibrillation is suspected."""
        return self.rhythm.lower() in ("afib", "atrial_fibrillation", "irregular")

    @property
    def heart_rate_category(self) -> str:
        """Categorize heart rate."""
        if self.heart_rate < 60:
            return "bradycardia"
        elif self.heart_rate > 100:
            return "tachycardia"
        return "normal"

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update({
            "heart_rate": self.heart_rate,
            "rhythm": self.rhythm,
            "hrv_sdnn": self.hrv_sdnn,
            "hrv_rmssd": self.hrv_rmssd,
            "pr_interval": self.pr_interval,
            "qrs_duration": self.qrs_duration,
            "qt_interval": self.qt_interval,
            "heart_rate_category": self.heart_rate_category,
            "is_afib_suspected": self.is_afib_suspected,
        })
        return data


@dataclass
class BloodPressureReading(BaseReading):
    """Reading from a blood pressure monitor."""
    systolic: float = 0.0  # mmHg
    diastolic: float = 0.0  # mmHg
    pulse_rate: Optional[float] = None  # bpm
    mean_arterial_pressure: Optional[float] = None  # mmHg
    irregular_heartbeat_detected: bool = False
    cuff_position: str = "left_arm"  # left_arm, right_arm, wrist
    body_position: str = "sitting"  # sitting, standing, lying

    @property
    def map_calculated(self) -> float:
        """Calculate Mean Arterial Pressure if not provided."""
        if self.mean_arterial_pressure is not None:
            return self.mean_arterial_pressure
        return self.diastolic + (self.systolic - self.diastolic) / 3

    @property
    def pulse_pressure(self) -> float:
        """Calculate pulse pressure."""
        return self.systolic - self.diastolic

    @property
    def category(self) -> BloodPressureCategory:
        """Categorize blood pressure per AHA guidelines."""
        if self.systolic >= 180 or self.diastolic >= 120:
            return BloodPressureCategory.HYPERTENSIVE_CRISIS
        elif self.systolic >= 140 or self.diastolic >= 90:
            return BloodPressureCategory.HIGH_STAGE_2
        elif self.systolic >= 130 or self.diastolic >= 80:
            return BloodPressureCategory.HIGH_STAGE_1
        elif self.systolic >= 120:
            return BloodPressureCategory.ELEVATED
        return BloodPressureCategory.NORMAL

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update({
            "systolic": self.systolic,
            "diastolic": self.diastolic,
            "pulse_rate": self.pulse_rate,
            "mean_arterial_pressure": self.map_calculated,
            "pulse_pressure": self.pulse_pressure,
            "category": self.category.value,
            "irregular_heartbeat_detected": self.irregular_heartbeat_detected,
            "cuff_position": self.cuff_position,
            "body_position": self.body_position,
        })
        return data


@dataclass
class SpirometerReading(BaseReading):
    """Reading from a spirometer for lung function testing."""
    fvc: Optional[float] = None  # Forced Vital Capacity (L)
    fev1: Optional[float] = None  # Forced Expiratory Volume in 1 second (L)
    fev1_fvc_ratio: Optional[float] = None  # FEV1/FVC ratio (%)
    pef: Optional[float] = None  # Peak Expiratory Flow (L/min)
    fef25_75: Optional[float] = None  # Forced Expiratory Flow 25-75% (L/s)
    flow_volume_curve: Optional[list[tuple[float, float]]] = None  # (volume, flow) pairs
    volume_time_curve: Optional[list[tuple[float, float]]] = None  # (time, volume) pairs
    predicted_fvc: Optional[float] = None  # Predicted FVC based on demographics
    predicted_fev1: Optional[float] = None  # Predicted FEV1 based on demographics
    test_quality: str = "unknown"  # good, acceptable, poor

    @property
    def fev1_percent_predicted(self) -> Optional[float]:
        """FEV1 as percentage of predicted value."""
        if self.fev1 is not None and self.predicted_fev1:
            return (self.fev1 / self.predicted_fev1) * 100
        return None

    @property
    def fvc_percent_predicted(self) -> Optional[float]:
        """FVC as percentage of predicted value."""
        if self.fvc is not None and self.predicted_fvc:
            return (self.fvc / self.predicted_fvc) * 100
        return None

    @property
    def obstruction_severity(self) -> Optional[str]:
        """Assess severity of airway obstruction based on FEV1 % predicted."""
        fev1_pct = self.fev1_percent_predicted
        if fev1_pct is None:
            return None
        if fev1_pct >= 80:
            return "none_or_mild"
        elif fev1_pct >= 50:
            return "moderate"
        elif fev1_pct >= 30:
            return "severe"
        return "very_severe"

    @property
    def pattern(self) -> str:
        """Determine spirometry pattern."""
        if self.fev1_fvc_ratio is None:
            return "unknown"

        ratio = self.fev1_fvc_ratio
        fev1_pct = self.fev1_percent_predicted
        fvc_pct = self.fvc_percent_predicted

        if ratio < 70:
            return "obstructive"
        elif fvc_pct is not None and fvc_pct < 80:
            return "restrictive"
        return "normal"

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update({
            "fvc": self.fvc,
            "fev1": self.fev1,
            "fev1_fvc_ratio": self.fev1_fvc_ratio,
            "pef": self.pef,
            "fef25_75": self.fef25_75,
            "fev1_percent_predicted": self.fev1_percent_predicted,
            "fvc_percent_predicted": self.fvc_percent_predicted,
            "obstruction_severity": self.obstruction_severity,
            "pattern": self.pattern,
            "test_quality": self.test_quality,
        })
        return data
