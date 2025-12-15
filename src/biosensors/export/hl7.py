"""HL7 v2.x message exporter for biosensor data."""

from datetime import datetime
from typing import Any, Optional
import uuid

from biosensors.export.base import Exporter, ExportFormat


class HL7Exporter(Exporter):
    """
    Export biosensor data to HL7 v2.x format.

    Creates ORU (Observation Result) messages for biosensor readings.
    """

    def __init__(
        self,
        sending_app: str = "BIOSENSORS",
        sending_facility: str = "CLINIC",
        receiving_app: str = "EHR",
        receiving_facility: str = "HOSPITAL",
        patient_id: Optional[str] = None
    ):
        self.sending_app = sending_app
        self.sending_facility = sending_facility
        self.receiving_app = receiving_app
        self.receiving_facility = receiving_facility
        self.patient_id = patient_id or "UNKNOWN"

    @property
    def format(self) -> ExportFormat:
        return ExportFormat.HL7_V2

    @property
    def file_extension(self) -> str:
        return ".hl7"

    @property
    def mime_type(self) -> str:
        return "application/hl7-v2"

    def export(
        self,
        readings: list[Any],
        reading_type: Optional[str] = None
    ) -> str:
        """Export readings to HL7 v2.x ORU messages."""
        messages = []

        for reading in readings:
            if hasattr(reading, 'to_dict'):
                data = reading.to_dict()
            elif hasattr(reading, '__dict__'):
                data = {k: v for k, v in reading.__dict__.items()
                       if not k.startswith('_')}
            elif isinstance(reading, dict):
                data = reading
            else:
                continue

            message = self._create_oru_message(data, reading_type)
            messages.append(message)

        return '\n'.join(messages)

    def _create_oru_message(
        self,
        data: dict,
        reading_type: Optional[str]
    ) -> str:
        """Create an HL7 ORU^R01 message."""
        segments = []

        # Get timestamp
        ts = data.get('timestamp', datetime.now())
        if isinstance(ts, str):
            try:
                ts = datetime.fromisoformat(ts)
            except ValueError:
                ts = datetime.now()

        ts_str = ts.strftime("%Y%m%d%H%M%S")
        msg_id = str(uuid.uuid4())[:8].upper()

        # MSH - Message Header
        segments.append(self._msh_segment(ts_str, msg_id))

        # PID - Patient Identification
        segments.append(self._pid_segment())

        # OBR - Observation Request
        segments.append(self._obr_segment(ts_str, reading_type))

        # OBX - Observation Result segments
        obx_segments = self._obx_segments(data, reading_type, ts_str)
        segments.extend(obx_segments)

        return '\r'.join(segments)

    def _msh_segment(self, timestamp: str, msg_id: str) -> str:
        """Create MSH (Message Header) segment."""
        fields = [
            "MSH",
            "^~\\&",  # Encoding characters
            self.sending_app,
            self.sending_facility,
            self.receiving_app,
            self.receiving_facility,
            timestamp,
            "",  # Security
            "ORU^R01^ORU_R01",  # Message type
            msg_id,
            "P",  # Processing ID (P=Production)
            "2.5.1",  # HL7 version
        ]
        return "|".join(fields)

    def _pid_segment(self) -> str:
        """Create PID (Patient Identification) segment."""
        fields = [
            "PID",
            "1",  # Set ID
            "",  # Patient ID (external)
            self.patient_id,  # Patient ID (internal)
            "",  # Alternate ID
            "PATIENT^UNKNOWN",  # Patient name
        ]
        return "|".join(fields)

    def _obr_segment(self, timestamp: str, reading_type: Optional[str]) -> str:
        """Create OBR (Observation Request) segment."""
        # Get LOINC code for reading type
        loinc_codes = {
            'glucose': ('15074-8', 'Glucose'),
            'oximeter': ('59408-5', 'Oxygen saturation'),
            'blood_pressure': ('85354-9', 'Blood pressure'),
            'ecg': ('11524-6', 'ECG'),
            'spirometer': ('81459-0', 'Spirometry'),
        }

        code, display = loinc_codes.get(reading_type or '', ('', 'Observation'))

        fields = [
            "OBR",
            "1",  # Set ID
            "",  # Placer order number
            "",  # Filler order number
            f"{code}^{display}^LN",  # Universal service ID
            "",  # Priority
            timestamp,  # Requested date/time
            timestamp,  # Observation date/time
        ]
        return "|".join(fields)

    def _obx_segments(
        self,
        data: dict,
        reading_type: Optional[str],
        timestamp: str
    ) -> list[str]:
        """Create OBX (Observation) segments."""
        segments = []
        set_id = 1

        if reading_type == 'glucose' or 'value' in data:
            segments.append(self._obx_numeric(
                set_id, "15074-8", "Glucose",
                data.get('value', 0), data.get('unit', 'mg/dL'),
                timestamp
            ))
            set_id += 1

        elif reading_type == 'oximeter' or 'spo2' in data:
            segments.append(self._obx_numeric(
                set_id, "59408-5", "SpO2",
                data.get('spo2', 0), "%", timestamp
            ))
            set_id += 1

            if 'pulse_rate' in data:
                segments.append(self._obx_numeric(
                    set_id, "8867-4", "Heart rate",
                    data['pulse_rate'], "/min", timestamp
                ))
                set_id += 1

        elif reading_type == 'blood_pressure' or 'systolic' in data:
            segments.append(self._obx_numeric(
                set_id, "8480-6", "Systolic BP",
                data.get('systolic', 0), "mmHg", timestamp
            ))
            set_id += 1

            segments.append(self._obx_numeric(
                set_id, "8462-4", "Diastolic BP",
                data.get('diastolic', 0), "mmHg", timestamp
            ))
            set_id += 1

        elif reading_type == 'ecg' or 'heart_rate' in data:
            if 'heart_rate' in data:
                segments.append(self._obx_numeric(
                    set_id, "8867-4", "Heart rate",
                    data['heart_rate'], "/min", timestamp
                ))
                set_id += 1

            if 'rhythm' in data:
                segments.append(self._obx_text(
                    set_id, "8884-9", "Rhythm",
                    str(data['rhythm']), timestamp
                ))
                set_id += 1

        elif reading_type == 'spirometer' or 'fvc' in data:
            if 'fvc' in data:
                segments.append(self._obx_numeric(
                    set_id, "19868-9", "FVC",
                    data['fvc'], "L", timestamp
                ))
                set_id += 1

            if 'fev1' in data:
                segments.append(self._obx_numeric(
                    set_id, "20150-9", "FEV1",
                    data['fev1'], "L", timestamp
                ))
                set_id += 1

        return segments

    def _obx_numeric(
        self,
        set_id: int,
        code: str,
        display: str,
        value: float,
        unit: str,
        timestamp: str
    ) -> str:
        """Create numeric OBX segment."""
        if hasattr(unit, 'value'):
            unit = unit.value

        fields = [
            "OBX",
            str(set_id),
            "NM",  # Numeric
            f"{code}^{display}^LN",  # Observation identifier
            "",  # Observation sub-ID
            str(value),  # Observation value
            unit,  # Units
            "",  # Reference range
            "",  # Abnormal flags
            "",  # Probability
            "",  # Nature of abnormal test
            "F",  # Observation result status (F=Final)
            "",  # Effective date
            "",  # User defined access checks
            timestamp,  # Date/time of observation
        ]
        return "|".join(fields)

    def _obx_text(
        self,
        set_id: int,
        code: str,
        display: str,
        value: str,
        timestamp: str
    ) -> str:
        """Create text OBX segment."""
        fields = [
            "OBX",
            str(set_id),
            "ST",  # String
            f"{code}^{display}^LN",
            "",
            value,
            "",
            "",
            "",
            "",
            "",
            "F",
            "",
            "",
            timestamp,
        ]
        return "|".join(fields)
