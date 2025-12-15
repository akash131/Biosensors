"""Clinical metrics calculators for biosensor data."""

from dataclasses import dataclass, field
from typing import Any, Optional
import numpy as np


@dataclass
class GlucoseMetrics:
    """Glucose management metrics (AGP standard)."""
    # Central tendency
    mean: float = 0.0
    median: float = 0.0
    std: float = 0.0

    # Glucose Management Indicator (estimated A1C)
    gmi: float = 0.0

    # Time in Range (TIR) percentages
    time_in_range: float = 0.0  # 70-180 mg/dL
    time_below_range: float = 0.0  # < 70 mg/dL
    time_below_range_54: float = 0.0  # < 54 mg/dL (Level 2 low)
    time_above_range: float = 0.0  # > 180 mg/dL
    time_above_range_250: float = 0.0  # > 250 mg/dL (Level 2 high)

    # Variability
    coefficient_of_variation: float = 0.0  # CV% (target < 36%)

    # Data quality
    sensor_active_percentage: float = 0.0
    total_readings: int = 0
    days_of_data: float = 0.0

    # Percentiles for AGP
    percentile_10: float = 0.0
    percentile_25: float = 0.0
    percentile_50: float = 0.0
    percentile_75: float = 0.0
    percentile_90: float = 0.0

    def to_dict(self) -> dict:
        return {
            "mean": round(self.mean, 1),
            "median": round(self.median, 1),
            "std": round(self.std, 1),
            "gmi": round(self.gmi, 1),
            "time_in_range": round(self.time_in_range, 1),
            "time_below_range": round(self.time_below_range, 1),
            "time_below_range_54": round(self.time_below_range_54, 1),
            "time_above_range": round(self.time_above_range, 1),
            "time_above_range_250": round(self.time_above_range_250, 1),
            "coefficient_of_variation": round(self.coefficient_of_variation, 1),
            "sensor_active_percentage": round(self.sensor_active_percentage, 1),
            "total_readings": self.total_readings,
            "days_of_data": round(self.days_of_data, 1),
        }


@dataclass
class CardiovascularMetrics:
    """Cardiovascular health metrics."""
    # Blood pressure
    systolic_mean: float = 0.0
    systolic_std: float = 0.0
    diastolic_mean: float = 0.0
    diastolic_std: float = 0.0
    pulse_pressure_mean: float = 0.0
    map_mean: float = 0.0  # Mean Arterial Pressure

    # Heart rate
    heart_rate_mean: float = 0.0
    heart_rate_std: float = 0.0
    heart_rate_min: float = 0.0
    heart_rate_max: float = 0.0
    resting_heart_rate: Optional[float] = None

    # HRV
    hrv_sdnn: Optional[float] = None
    hrv_rmssd: Optional[float] = None

    # Blood pressure categories
    bp_normal_percentage: float = 0.0
    bp_elevated_percentage: float = 0.0
    bp_high_stage1_percentage: float = 0.0
    bp_high_stage2_percentage: float = 0.0

    # Counts
    total_bp_readings: int = 0
    total_hr_readings: int = 0

    def to_dict(self) -> dict:
        return {
            "blood_pressure": {
                "systolic_mean": round(self.systolic_mean, 1),
                "diastolic_mean": round(self.diastolic_mean, 1),
                "pulse_pressure": round(self.pulse_pressure_mean, 1),
                "map": round(self.map_mean, 1),
                "categories": {
                    "normal": round(self.bp_normal_percentage, 1),
                    "elevated": round(self.bp_elevated_percentage, 1),
                    "high_stage1": round(self.bp_high_stage1_percentage, 1),
                    "high_stage2": round(self.bp_high_stage2_percentage, 1),
                },
                "total_readings": self.total_bp_readings,
            },
            "heart_rate": {
                "mean": round(self.heart_rate_mean, 1),
                "min": round(self.heart_rate_min, 1),
                "max": round(self.heart_rate_max, 1),
                "resting": round(self.resting_heart_rate, 1) if self.resting_heart_rate else None,
                "total_readings": self.total_hr_readings,
            },
            "hrv": {
                "sdnn": round(self.hrv_sdnn, 1) if self.hrv_sdnn else None,
                "rmssd": round(self.hrv_rmssd, 1) if self.hrv_rmssd else None,
            },
        }


@dataclass
class RespiratoryMetrics:
    """Respiratory health metrics."""
    # SpO2
    spo2_mean: float = 0.0
    spo2_std: float = 0.0
    spo2_min: float = 0.0
    time_below_90: float = 0.0  # % time with SpO2 < 90
    time_below_94: float = 0.0  # % time with SpO2 < 94

    # Spirometry
    fvc_best: Optional[float] = None
    fev1_best: Optional[float] = None
    fev1_fvc_ratio: Optional[float] = None
    fev1_percent_predicted: Optional[float] = None
    spirometry_pattern: Optional[str] = None

    # Counts
    total_spo2_readings: int = 0
    total_spirometry_tests: int = 0

    def to_dict(self) -> dict:
        return {
            "oxygen_saturation": {
                "mean": round(self.spo2_mean, 1),
                "min": round(self.spo2_min, 1),
                "time_below_90": round(self.time_below_90, 1),
                "time_below_94": round(self.time_below_94, 1),
                "total_readings": self.total_spo2_readings,
            },
            "spirometry": {
                "fvc_best": round(self.fvc_best, 2) if self.fvc_best else None,
                "fev1_best": round(self.fev1_best, 2) if self.fev1_best else None,
                "fev1_fvc_ratio": round(self.fev1_fvc_ratio, 1) if self.fev1_fvc_ratio else None,
                "fev1_percent_predicted": round(self.fev1_percent_predicted, 1) if self.fev1_percent_predicted else None,
                "pattern": self.spirometry_pattern,
                "total_tests": self.total_spirometry_tests,
            },
        }


def calculate_glucose_metrics(readings: list[Any]) -> GlucoseMetrics:
    """
    Calculate comprehensive glucose metrics.

    Args:
        readings: List of glucose readings.

    Returns:
        GlucoseMetrics with calculated values.
    """
    if not readings:
        return GlucoseMetrics()

    # Extract values
    values = []
    for r in readings:
        if hasattr(r, 'value'):
            v = r.value
        elif isinstance(r, dict):
            v = r.get('value')
        else:
            continue
        if v is not None:
            values.append(float(v))

    if not values:
        return GlucoseMetrics()

    values = np.array(values)
    n = len(values)

    metrics = GlucoseMetrics(
        mean=float(np.mean(values)),
        median=float(np.median(values)),
        std=float(np.std(values)),
        total_readings=n,
    )

    # GMI (Glucose Management Indicator) = 3.31 + 0.02392 × mean glucose
    metrics.gmi = 3.31 + 0.02392 * metrics.mean

    # CV% (Coefficient of Variation)
    if metrics.mean > 0:
        metrics.coefficient_of_variation = (metrics.std / metrics.mean) * 100

    # Time in Range calculations
    metrics.time_in_range = (np.sum((values >= 70) & (values <= 180)) / n) * 100
    metrics.time_below_range = (np.sum(values < 70) / n) * 100
    metrics.time_below_range_54 = (np.sum(values < 54) / n) * 100
    metrics.time_above_range = (np.sum(values > 180) / n) * 100
    metrics.time_above_range_250 = (np.sum(values > 250) / n) * 100

    # Percentiles
    metrics.percentile_10 = float(np.percentile(values, 10))
    metrics.percentile_25 = float(np.percentile(values, 25))
    metrics.percentile_50 = float(np.percentile(values, 50))
    metrics.percentile_75 = float(np.percentile(values, 75))
    metrics.percentile_90 = float(np.percentile(values, 90))

    # Estimate days of data (assuming 5-min intervals)
    metrics.days_of_data = n / 288  # 288 readings per day at 5-min intervals
    metrics.sensor_active_percentage = min(100, metrics.days_of_data / max(1, metrics.days_of_data) * 100)

    return metrics


def calculate_cardiovascular_metrics(
    bp_readings: list[Any],
    hr_readings: list[Any]
) -> CardiovascularMetrics:
    """
    Calculate cardiovascular health metrics.

    Args:
        bp_readings: List of blood pressure readings.
        hr_readings: List of heart rate readings (from ECG or oximeter).

    Returns:
        CardiovascularMetrics with calculated values.
    """
    metrics = CardiovascularMetrics()

    # Blood pressure metrics
    if bp_readings:
        systolic = []
        diastolic = []

        for r in bp_readings:
            if hasattr(r, 'systolic'):
                s, d = r.systolic, r.diastolic
            elif isinstance(r, dict):
                s, d = r.get('systolic'), r.get('diastolic')
            else:
                continue
            if s is not None and d is not None:
                systolic.append(float(s))
                diastolic.append(float(d))

        if systolic:
            systolic = np.array(systolic)
            diastolic = np.array(diastolic)

            metrics.systolic_mean = float(np.mean(systolic))
            metrics.systolic_std = float(np.std(systolic))
            metrics.diastolic_mean = float(np.mean(diastolic))
            metrics.diastolic_std = float(np.std(diastolic))
            metrics.pulse_pressure_mean = metrics.systolic_mean - metrics.diastolic_mean
            metrics.map_mean = metrics.diastolic_mean + metrics.pulse_pressure_mean / 3
            metrics.total_bp_readings = len(systolic)

            # Category percentages
            n = len(systolic)
            normal = np.sum((systolic < 120) & (diastolic < 80))
            elevated = np.sum((systolic >= 120) & (systolic < 130) & (diastolic < 80))
            high1 = np.sum(((systolic >= 130) & (systolic < 140)) | ((diastolic >= 80) & (diastolic < 90)))
            high2 = np.sum((systolic >= 140) | (diastolic >= 90))

            metrics.bp_normal_percentage = (normal / n) * 100
            metrics.bp_elevated_percentage = (elevated / n) * 100
            metrics.bp_high_stage1_percentage = (high1 / n) * 100
            metrics.bp_high_stage2_percentage = (high2 / n) * 100

    # Heart rate metrics
    if hr_readings:
        hr_values = []
        sdnn_values = []
        rmssd_values = []

        for r in hr_readings:
            if hasattr(r, 'heart_rate'):
                hr = r.heart_rate
                sdnn = getattr(r, 'hrv_sdnn', None)
                rmssd = getattr(r, 'hrv_rmssd', None)
            elif hasattr(r, 'pulse_rate'):
                hr = r.pulse_rate
                sdnn = rmssd = None
            elif isinstance(r, dict):
                hr = r.get('heart_rate') or r.get('pulse_rate')
                sdnn = r.get('hrv_sdnn')
                rmssd = r.get('hrv_rmssd')
            else:
                continue

            if hr is not None:
                hr_values.append(float(hr))
            if sdnn is not None:
                sdnn_values.append(float(sdnn))
            if rmssd is not None:
                rmssd_values.append(float(rmssd))

        if hr_values:
            hr_values = np.array(hr_values)
            metrics.heart_rate_mean = float(np.mean(hr_values))
            metrics.heart_rate_std = float(np.std(hr_values))
            metrics.heart_rate_min = float(np.min(hr_values))
            metrics.heart_rate_max = float(np.max(hr_values))
            metrics.total_hr_readings = len(hr_values)

            # Estimate resting HR (lowest 10th percentile)
            metrics.resting_heart_rate = float(np.percentile(hr_values, 10))

        if sdnn_values:
            metrics.hrv_sdnn = float(np.mean(sdnn_values))
        if rmssd_values:
            metrics.hrv_rmssd = float(np.mean(rmssd_values))

    return metrics


def calculate_respiratory_metrics(
    spo2_readings: list[Any],
    spirometry_readings: list[Any]
) -> RespiratoryMetrics:
    """
    Calculate respiratory health metrics.

    Args:
        spo2_readings: List of pulse oximeter readings.
        spirometry_readings: List of spirometry readings.

    Returns:
        RespiratoryMetrics with calculated values.
    """
    metrics = RespiratoryMetrics()

    # SpO2 metrics
    if spo2_readings:
        spo2_values = []

        for r in spo2_readings:
            if hasattr(r, 'spo2'):
                v = r.spo2
            elif isinstance(r, dict):
                v = r.get('spo2')
            else:
                continue
            if v is not None:
                spo2_values.append(float(v))

        if spo2_values:
            spo2 = np.array(spo2_values)
            n = len(spo2)

            metrics.spo2_mean = float(np.mean(spo2))
            metrics.spo2_std = float(np.std(spo2))
            metrics.spo2_min = float(np.min(spo2))
            metrics.time_below_90 = (np.sum(spo2 < 90) / n) * 100
            metrics.time_below_94 = (np.sum(spo2 < 94) / n) * 100
            metrics.total_spo2_readings = n

    # Spirometry metrics
    if spirometry_readings:
        fvc_values = []
        fev1_values = []
        fev1_pct_pred = []
        patterns = []

        for r in spirometry_readings:
            if hasattr(r, 'fvc'):
                fvc = r.fvc
                fev1 = r.fev1
                pct = getattr(r, 'fev1_percent_predicted', None)
                pat = getattr(r, 'pattern', None)
            elif isinstance(r, dict):
                fvc = r.get('fvc')
                fev1 = r.get('fev1')
                pct = r.get('fev1_percent_predicted')
                pat = r.get('pattern')
            else:
                continue

            if fvc is not None:
                fvc_values.append(float(fvc))
            if fev1 is not None:
                fev1_values.append(float(fev1))
            if pct is not None:
                fev1_pct_pred.append(float(pct))
            if pat:
                patterns.append(str(pat))

        if fvc_values:
            metrics.fvc_best = float(max(fvc_values))
        if fev1_values:
            metrics.fev1_best = float(max(fev1_values))
        if metrics.fvc_best and metrics.fev1_best:
            metrics.fev1_fvc_ratio = (metrics.fev1_best / metrics.fvc_best) * 100
        if fev1_pct_pred:
            metrics.fev1_percent_predicted = float(np.mean(fev1_pct_pred))
        if patterns:
            # Most common pattern
            from collections import Counter
            metrics.spirometry_pattern = Counter(patterns).most_common(1)[0][0]

        metrics.total_spirometry_tests = len(spirometry_readings)

    return metrics
