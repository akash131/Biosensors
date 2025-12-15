"""CSV exporter for biosensor data."""

import csv
import io
from typing import Any, Optional, Union

from biosensors.export.base import Exporter, ExportFormat


class CSVExporter(Exporter):
    """Export biosensor data to CSV format."""

    def __init__(
        self,
        delimiter: str = ",",
        include_headers: bool = True,
        date_format: str = "%Y-%m-%d %H:%M:%S"
    ):
        self.delimiter = delimiter
        self.include_headers = include_headers
        self.date_format = date_format

    @property
    def format(self) -> ExportFormat:
        return ExportFormat.CSV

    @property
    def file_extension(self) -> str:
        return ".csv"

    @property
    def mime_type(self) -> str:
        return "text/csv"

    def export(
        self,
        readings: list[Any],
        reading_type: Optional[str] = None
    ) -> str:
        """Export readings to CSV format."""
        if not readings:
            return ""

        # Convert readings to dictionaries
        data = []
        for reading in readings:
            if hasattr(reading, 'to_dict'):
                row = reading.to_dict()
            elif hasattr(reading, '__dict__'):
                row = {k: v for k, v in reading.__dict__.items()
                       if not k.startswith('_')}
            elif isinstance(reading, dict):
                row = reading
            else:
                continue

            # Format timestamps
            for key, value in row.items():
                if hasattr(value, 'strftime'):
                    row[key] = value.strftime(self.date_format)
                elif isinstance(value, (list, dict)):
                    row[key] = str(value)

            data.append(row)

        if not data:
            return ""

        # Determine columns
        columns = self._get_columns(reading_type, data[0])

        # Write CSV
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=columns,
            delimiter=self.delimiter,
            extrasaction='ignore'
        )

        if self.include_headers:
            writer.writeheader()

        writer.writerows(data)

        return output.getvalue()

    def _get_columns(
        self,
        reading_type: Optional[str],
        sample: dict
    ) -> list[str]:
        """Get column order based on reading type."""
        # Type-specific column orders
        type_columns = {
            'glucose': [
                'timestamp', 'value', 'unit', 'trend', 'trend_rate',
                'is_low', 'is_high', 'is_in_range', 'device_id', 'quality_score'
            ],
            'oximeter': [
                'timestamp', 'spo2', 'pulse_rate', 'perfusion_index',
                'is_normal', 'pulse_category', 'device_id', 'quality_score'
            ],
            'ecg': [
                'timestamp', 'heart_rate', 'rhythm', 'hrv_sdnn', 'hrv_rmssd',
                'pr_interval', 'qrs_duration', 'qt_interval', 'device_id', 'quality_score'
            ],
            'blood_pressure': [
                'timestamp', 'systolic', 'diastolic', 'pulse_rate',
                'mean_arterial_pressure', 'category', 'cuff_position',
                'body_position', 'device_id', 'quality_score'
            ],
            'spirometer': [
                'timestamp', 'fvc', 'fev1', 'fev1_fvc_ratio', 'pef',
                'fef25_75', 'predicted_fvc', 'predicted_fev1',
                'pattern', 'test_quality', 'device_id', 'quality_score'
            ],
        }

        if reading_type and reading_type in type_columns:
            # Start with known columns, add any extras
            columns = type_columns[reading_type].copy()
            for key in sample.keys():
                if key not in columns:
                    columns.append(key)
            return columns

        # Generic: use sample keys
        return list(sample.keys())
