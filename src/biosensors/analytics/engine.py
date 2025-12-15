"""Central analytics engine for biosensor data."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional
import numpy as np


@dataclass
class AnalyticsPeriod:
    """Time period for analytics."""
    start: datetime
    end: datetime
    name: str = ""

    @property
    def duration_hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600

    @property
    def duration_days(self) -> float:
        return self.duration_hours / 24


class AnalyticsEngine:
    """
    Central analytics engine for processing biosensor data.

    Provides comprehensive analytics across all sensor types with
    clinical-grade metrics and insights.
    """

    def __init__(self):
        self._readings: dict[str, list[Any]] = {}

    def add_readings(
        self,
        reading_type: str,
        readings: list[Any]
    ) -> None:
        """Add readings for analysis."""
        if reading_type not in self._readings:
            self._readings[reading_type] = []
        self._readings[reading_type].extend(readings)

    def clear(self) -> None:
        """Clear all readings."""
        self._readings.clear()

    def get_summary(self, period: Optional[AnalyticsPeriod] = None) -> dict:
        """Get summary statistics across all sensor types."""
        from biosensors.analytics.metrics import (
            calculate_glucose_metrics,
            calculate_cardiovascular_metrics,
            calculate_respiratory_metrics,
        )

        summary = {
            "period": {
                "start": period.start.isoformat() if period else None,
                "end": period.end.isoformat() if period else None,
            },
            "reading_counts": {k: len(v) for k, v in self._readings.items()},
        }

        # Glucose analytics
        glucose_readings = self._filter_by_period(
            self._readings.get('glucose', []), period
        )
        if glucose_readings:
            summary["glucose"] = calculate_glucose_metrics(glucose_readings).to_dict()

        # Cardiovascular analytics
        bp_readings = self._filter_by_period(
            self._readings.get('blood_pressure', []), period
        )
        hr_readings = self._filter_by_period(
            self._readings.get('ecg', []) + self._readings.get('oximeter', []),
            period
        )
        if bp_readings or hr_readings:
            summary["cardiovascular"] = calculate_cardiovascular_metrics(
                bp_readings, hr_readings
            ).to_dict()

        # Respiratory analytics
        spo2_readings = self._filter_by_period(
            self._readings.get('oximeter', []), period
        )
        spiro_readings = self._filter_by_period(
            self._readings.get('spirometer', []), period
        )
        if spo2_readings or spiro_readings:
            summary["respiratory"] = calculate_respiratory_metrics(
                spo2_readings, spiro_readings
            ).to_dict()

        return summary

    def get_trends(
        self,
        reading_type: str,
        field: str,
        period: Optional[AnalyticsPeriod] = None,
        interval: str = "daily"  # hourly, daily, weekly
    ) -> dict:
        """
        Calculate trends for a specific reading type and field.

        Args:
            reading_type: Type of readings to analyze.
            field: Field to trend (e.g., 'value', 'systolic').
            period: Time period to analyze.
            interval: Grouping interval.

        Returns:
            Trend analysis results.
        """
        readings = self._filter_by_period(
            self._readings.get(reading_type, []), period
        )

        if not readings:
            return {"error": "No data available"}

        # Group by interval
        grouped = self._group_by_interval(readings, interval)

        # Calculate statistics for each group
        trend_data = []
        for interval_key, interval_readings in sorted(grouped.items()):
            values = [self._get_field(r, field) for r in interval_readings]
            values = [v for v in values if v is not None]

            if values:
                trend_data.append({
                    "interval": interval_key,
                    "count": len(values),
                    "mean": float(np.mean(values)),
                    "std": float(np.std(values)),
                    "min": float(min(values)),
                    "max": float(max(values)),
                })

        # Calculate overall trend direction
        if len(trend_data) >= 2:
            means = [t["mean"] for t in trend_data]
            slope = (means[-1] - means[0]) / len(means)
            trend_direction = "increasing" if slope > 0.1 else "decreasing" if slope < -0.1 else "stable"
        else:
            trend_direction = "insufficient_data"

        return {
            "reading_type": reading_type,
            "field": field,
            "interval": interval,
            "data_points": trend_data,
            "trend_direction": trend_direction,
            "total_readings": sum(t["count"] for t in trend_data),
        }

    def get_correlations(
        self,
        reading_type_1: str,
        field_1: str,
        reading_type_2: str,
        field_2: str,
        period: Optional[AnalyticsPeriod] = None
    ) -> dict:
        """
        Calculate correlation between two metrics.

        Args:
            reading_type_1: First reading type.
            field_1: First field.
            reading_type_2: Second reading type.
            field_2: Second field.
            period: Time period to analyze.

        Returns:
            Correlation analysis.
        """
        readings_1 = self._filter_by_period(
            self._readings.get(reading_type_1, []), period
        )
        readings_2 = self._filter_by_period(
            self._readings.get(reading_type_2, []), period
        )

        if not readings_1 or not readings_2:
            return {"error": "Insufficient data"}

        # Align readings by timestamp (within 5-minute windows)
        paired_values = self._align_readings(
            readings_1, field_1, readings_2, field_2
        )

        if len(paired_values) < 3:
            return {"error": "Insufficient paired data"}

        values_1 = [p[0] for p in paired_values]
        values_2 = [p[1] for p in paired_values]

        # Calculate Pearson correlation
        correlation = float(np.corrcoef(values_1, values_2)[0, 1])

        return {
            "field_1": f"{reading_type_1}.{field_1}",
            "field_2": f"{reading_type_2}.{field_2}",
            "correlation": correlation,
            "paired_count": len(paired_values),
            "interpretation": self._interpret_correlation(correlation),
        }

    def get_time_patterns(
        self,
        reading_type: str,
        field: str,
        period: Optional[AnalyticsPeriod] = None
    ) -> dict:
        """
        Analyze time-of-day patterns.

        Args:
            reading_type: Type of readings.
            field: Field to analyze.
            period: Time period.

        Returns:
            Time pattern analysis.
        """
        readings = self._filter_by_period(
            self._readings.get(reading_type, []), period
        )

        if not readings:
            return {"error": "No data available"}

        # Group by hour of day
        hourly: dict[int, list[float]] = {h: [] for h in range(24)}

        for reading in readings:
            ts = self._get_timestamp(reading)
            value = self._get_field(reading, field)
            if ts and value is not None:
                hourly[ts.hour].append(value)

        # Calculate hourly averages
        hourly_stats = {}
        for hour, values in hourly.items():
            if values:
                hourly_stats[hour] = {
                    "mean": float(np.mean(values)),
                    "std": float(np.std(values)),
                    "count": len(values),
                }

        # Find peak and trough
        if hourly_stats:
            peak_hour = max(hourly_stats.keys(), key=lambda h: hourly_stats[h]["mean"])
            trough_hour = min(hourly_stats.keys(), key=lambda h: hourly_stats[h]["mean"])
        else:
            peak_hour = trough_hour = None

        return {
            "reading_type": reading_type,
            "field": field,
            "hourly_patterns": hourly_stats,
            "peak_hour": peak_hour,
            "trough_hour": trough_hour,
        }

    def _filter_by_period(
        self,
        readings: list[Any],
        period: Optional[AnalyticsPeriod]
    ) -> list[Any]:
        """Filter readings by time period."""
        if period is None:
            return readings

        filtered = []
        for reading in readings:
            ts = self._get_timestamp(reading)
            if ts and period.start <= ts <= period.end:
                filtered.append(reading)
        return filtered

    def _group_by_interval(
        self,
        readings: list[Any],
        interval: str
    ) -> dict[str, list[Any]]:
        """Group readings by time interval."""
        grouped: dict[str, list[Any]] = {}

        for reading in readings:
            ts = self._get_timestamp(reading)
            if not ts:
                continue

            if interval == "hourly":
                key = ts.strftime("%Y-%m-%d %H:00")
            elif interval == "daily":
                key = ts.strftime("%Y-%m-%d")
            elif interval == "weekly":
                # Week number
                key = f"{ts.year}-W{ts.isocalendar()[1]:02d}"
            else:
                key = ts.strftime("%Y-%m-%d")

            if key not in grouped:
                grouped[key] = []
            grouped[key].append(reading)

        return grouped

    def _get_field(self, reading: Any, field: str) -> Optional[float]:
        """Extract field value from reading."""
        if hasattr(reading, field):
            value = getattr(reading, field)
        elif isinstance(reading, dict):
            value = reading.get(field)
        else:
            return None

        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _get_timestamp(self, reading: Any) -> Optional[datetime]:
        """Extract timestamp from reading."""
        ts = None
        if hasattr(reading, 'timestamp'):
            ts = reading.timestamp
        elif isinstance(reading, dict):
            ts = reading.get('timestamp')

        if ts is None:
            return None
        if isinstance(ts, datetime):
            return ts
        if isinstance(ts, str):
            try:
                return datetime.fromisoformat(ts)
            except ValueError:
                return None
        return None

    def _align_readings(
        self,
        readings_1: list[Any],
        field_1: str,
        readings_2: list[Any],
        field_2: str,
        window_minutes: int = 5
    ) -> list[tuple[float, float]]:
        """Align readings from two sources by timestamp."""
        paired = []

        for r1 in readings_1:
            ts1 = self._get_timestamp(r1)
            v1 = self._get_field(r1, field_1)
            if ts1 is None or v1 is None:
                continue

            # Find closest reading in second set
            for r2 in readings_2:
                ts2 = self._get_timestamp(r2)
                v2 = self._get_field(r2, field_2)
                if ts2 is None or v2 is None:
                    continue

                if abs((ts1 - ts2).total_seconds()) <= window_minutes * 60:
                    paired.append((v1, v2))
                    break

        return paired

    def _interpret_correlation(self, r: float) -> str:
        """Interpret correlation coefficient."""
        abs_r = abs(r)
        if abs_r >= 0.7:
            strength = "strong"
        elif abs_r >= 0.4:
            strength = "moderate"
        elif abs_r >= 0.2:
            strength = "weak"
        else:
            return "no significant correlation"

        direction = "positive" if r > 0 else "negative"
        return f"{strength} {direction} correlation"
