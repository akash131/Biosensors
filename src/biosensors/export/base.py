"""Base exporter interface."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Optional, Union
from pathlib import Path
import io


class ExportFormat(Enum):
    """Supported export formats."""
    CSV = "csv"
    JSON = "json"
    FHIR_JSON = "fhir_json"
    FHIR_XML = "fhir_xml"
    HL7_V2 = "hl7_v2"
    HL7_FHIR = "hl7_fhir"
    EXCEL = "xlsx"


class Exporter(ABC):
    """Abstract base class for data exporters."""

    @property
    @abstractmethod
    def format(self) -> ExportFormat:
        """Export format."""
        pass

    @property
    @abstractmethod
    def file_extension(self) -> str:
        """File extension for this format."""
        pass

    @property
    @abstractmethod
    def mime_type(self) -> str:
        """MIME type for this format."""
        pass

    @abstractmethod
    def export(
        self,
        readings: list[Any],
        reading_type: Optional[str] = None
    ) -> Union[str, bytes]:
        """
        Export readings to the target format.

        Args:
            readings: List of readings to export.
            reading_type: Type of readings (glucose, oximeter, etc.).

        Returns:
            Exported data as string or bytes.
        """
        pass

    def export_to_file(
        self,
        readings: list[Any],
        file_path: Union[str, Path],
        reading_type: Optional[str] = None
    ) -> Path:
        """
        Export readings to a file.

        Args:
            readings: List of readings to export.
            file_path: Path to output file.
            reading_type: Type of readings.

        Returns:
            Path to the created file.
        """
        file_path = Path(file_path)
        data = self.export(readings, reading_type)

        if isinstance(data, bytes):
            file_path.write_bytes(data)
        else:
            file_path.write_text(data)

        return file_path

    def export_to_stream(
        self,
        readings: list[Any],
        stream: io.IOBase,
        reading_type: Optional[str] = None
    ) -> None:
        """
        Export readings to a stream.

        Args:
            readings: List of readings to export.
            stream: Output stream.
            reading_type: Type of readings.
        """
        data = self.export(readings, reading_type)

        if isinstance(data, bytes):
            stream.write(data)
        else:
            stream.write(data.encode('utf-8') if hasattr(stream, 'write') else data)


def get_exporter(format: ExportFormat) -> Exporter:
    """
    Get an exporter for the specified format.

    Args:
        format: The export format.

    Returns:
        Exporter instance.
    """
    from biosensors.export.csv_export import CSVExporter
    from biosensors.export.json_export import JSONExporter
    from biosensors.export.fhir import FHIRExporter
    from biosensors.export.hl7 import HL7Exporter

    exporters = {
        ExportFormat.CSV: CSVExporter,
        ExportFormat.JSON: JSONExporter,
        ExportFormat.FHIR_JSON: lambda: FHIRExporter(xml=False),
        ExportFormat.FHIR_XML: lambda: FHIRExporter(xml=True),
        ExportFormat.HL7_V2: HL7Exporter,
        ExportFormat.HL7_FHIR: lambda: FHIRExporter(xml=False),
    }

    exporter_class = exporters.get(format)
    if exporter_class is None:
        raise ValueError(f"Unsupported format: {format}")

    if callable(exporter_class) and not isinstance(exporter_class, type):
        return exporter_class()
    return exporter_class()
