"""JSON exporter for biosensor data."""

import json
from datetime import datetime
from typing import Any, Optional, Union

from biosensors.export.base import Exporter, ExportFormat


class JSONExporter(Exporter):
    """Export biosensor data to JSON format."""

    def __init__(
        self,
        indent: Optional[int] = 2,
        include_metadata: bool = True
    ):
        self.indent = indent
        self.include_metadata = include_metadata

    @property
    def format(self) -> ExportFormat:
        return ExportFormat.JSON

    @property
    def file_extension(self) -> str:
        return ".json"

    @property
    def mime_type(self) -> str:
        return "application/json"

    def export(
        self,
        readings: list[Any],
        reading_type: Optional[str] = None
    ) -> str:
        """Export readings to JSON format."""
        # Convert readings to dictionaries
        data = []
        for reading in readings:
            if hasattr(reading, 'to_dict'):
                row = reading.to_dict()
            elif hasattr(reading, '__dict__'):
                row = {k: v for k, v in reading.__dict__.items()
                       if not k.startswith('_')}
            elif isinstance(reading, dict):
                row = reading.copy()
            else:
                continue
            data.append(row)

        # Build export structure
        export_data = {
            "readings": data,
            "count": len(data),
        }

        if self.include_metadata:
            export_data["metadata"] = {
                "exported_at": datetime.now().isoformat(),
                "reading_type": reading_type,
                "format_version": "1.0",
            }

            # Add statistics if we have data
            if data:
                export_data["metadata"]["first_reading"] = self._get_timestamp(data[0])
                export_data["metadata"]["last_reading"] = self._get_timestamp(data[-1])

        return json.dumps(export_data, indent=self.indent, default=self._json_serializer)

    def _json_serializer(self, obj: Any) -> Any:
        """Custom JSON serializer for non-standard types."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        if hasattr(obj, 'value'):  # Enum
            return obj.value
        if hasattr(obj, '__dict__'):
            return obj.__dict__
        return str(obj)

    def _get_timestamp(self, reading: dict) -> Optional[str]:
        """Extract timestamp from reading."""
        ts = reading.get('timestamp')
        if ts is None:
            return None
        if isinstance(ts, str):
            return ts
        if isinstance(ts, datetime):
            return ts.isoformat()
        return str(ts)


class NDJSONExporter(Exporter):
    """Export biosensor data to newline-delimited JSON format."""

    @property
    def format(self) -> ExportFormat:
        return ExportFormat.JSON

    @property
    def file_extension(self) -> str:
        return ".ndjson"

    @property
    def mime_type(self) -> str:
        return "application/x-ndjson"

    def export(
        self,
        readings: list[Any],
        reading_type: Optional[str] = None
    ) -> str:
        """Export readings to NDJSON format (one JSON object per line)."""
        lines = []

        for reading in readings:
            if hasattr(reading, 'to_dict'):
                row = reading.to_dict()
            elif hasattr(reading, '__dict__'):
                row = {k: v for k, v in reading.__dict__.items()
                       if not k.startswith('_')}
            elif isinstance(reading, dict):
                row = reading.copy()
            else:
                continue

            lines.append(json.dumps(row, default=self._json_serializer))

        return '\n'.join(lines)

    def _json_serializer(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if hasattr(obj, 'value'):
            return obj.value
        return str(obj)
