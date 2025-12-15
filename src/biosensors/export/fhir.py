"""FHIR (Fast Healthcare Interoperability Resources) exporter."""

import json
from datetime import datetime
from typing import Any, Optional
import uuid

from biosensors.export.base import Exporter, ExportFormat


class FHIRExporter(Exporter):
    """
    Export biosensor data to FHIR R4 format.

    Creates FHIR Observation resources for biosensor readings.
    """

    def __init__(
        self,
        xml: bool = False,
        patient_reference: Optional[str] = None,
        device_reference: Optional[str] = None
    ):
        self._xml = xml
        self.patient_reference = patient_reference or "Patient/unknown"
        self.device_reference = device_reference

    @property
    def format(self) -> ExportFormat:
        return ExportFormat.FHIR_XML if self._xml else ExportFormat.FHIR_JSON

    @property
    def file_extension(self) -> str:
        return ".xml" if self._xml else ".json"

    @property
    def mime_type(self) -> str:
        return "application/fhir+xml" if self._xml else "application/fhir+json"

    def export(
        self,
        readings: list[Any],
        reading_type: Optional[str] = None
    ) -> str:
        """Export readings to FHIR Bundle."""
        observations = []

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

            obs = self._create_observation(data, reading_type)
            if obs:
                observations.append(obs)

        # Create Bundle
        bundle = {
            "resourceType": "Bundle",
            "id": str(uuid.uuid4()),
            "type": "collection",
            "timestamp": datetime.now().isoformat(),
            "total": len(observations),
            "entry": [{"resource": obs} for obs in observations]
        }

        if self._xml:
            return self._to_xml(bundle)
        return json.dumps(bundle, indent=2, default=str)

    def _create_observation(
        self,
        data: dict,
        reading_type: Optional[str]
    ) -> Optional[dict]:
        """Create a FHIR Observation resource from reading data."""
        obs = {
            "resourceType": "Observation",
            "id": data.get('reading_id', str(uuid.uuid4())),
            "status": "final",
            "subject": {"reference": self.patient_reference},
        }

        # Set timestamp
        ts = data.get('timestamp')
        if ts:
            if isinstance(ts, datetime):
                obs["effectiveDateTime"] = ts.isoformat()
            else:
                obs["effectiveDateTime"] = str(ts)

        # Set device reference
        device_id = data.get('device_id')
        if device_id or self.device_reference:
            obs["device"] = {"reference": self.device_reference or f"Device/{device_id}"}

        # Add code and value based on reading type
        if reading_type == 'glucose' or 'value' in data and 'unit' in data:
            self._add_glucose_data(obs, data)
        elif reading_type == 'oximeter' or 'spo2' in data:
            self._add_oximeter_data(obs, data)
        elif reading_type == 'blood_pressure' or 'systolic' in data:
            self._add_blood_pressure_data(obs, data)
        elif reading_type == 'ecg' or 'heart_rate' in data and 'rhythm' in data:
            self._add_ecg_data(obs, data)
        elif reading_type == 'spirometer' or 'fvc' in data:
            self._add_spirometer_data(obs, data)
        else:
            # Generic observation
            obs["code"] = {
                "coding": [{"system": "http://loinc.org", "display": "Observation"}]
            }

        return obs

    def _add_glucose_data(self, obs: dict, data: dict) -> None:
        """Add glucose-specific FHIR data."""
        obs["code"] = {
            "coding": [{
                "system": "http://loinc.org",
                "code": "15074-8",
                "display": "Glucose [Mass/volume] in Blood"
            }]
        }

        value = data.get('value', 0)
        unit = data.get('unit', 'mg/dL')
        if hasattr(unit, 'value'):
            unit = unit.value

        obs["valueQuantity"] = {
            "value": value,
            "unit": unit,
            "system": "http://unitsofmeasure.org",
            "code": "mg/dL" if "mg" in str(unit).lower() else "mmol/L"
        }

        # Add interpretation
        if data.get('is_low'):
            obs["interpretation"] = [{"coding": [{"code": "L", "display": "Low"}]}]
        elif data.get('is_high'):
            obs["interpretation"] = [{"coding": [{"code": "H", "display": "High"}]}]

    def _add_oximeter_data(self, obs: dict, data: dict) -> None:
        """Add pulse oximetry FHIR data."""
        obs["code"] = {
            "coding": [{
                "system": "http://loinc.org",
                "code": "59408-5",
                "display": "Oxygen saturation in Arterial blood by Pulse oximetry"
            }]
        }

        # SpO2 as main value
        obs["valueQuantity"] = {
            "value": data.get('spo2', 0),
            "unit": "%",
            "system": "http://unitsofmeasure.org",
            "code": "%"
        }

        # Pulse rate as component
        if 'pulse_rate' in data:
            obs["component"] = [{
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "8867-4",
                        "display": "Heart rate"
                    }]
                },
                "valueQuantity": {
                    "value": data['pulse_rate'],
                    "unit": "/min",
                    "system": "http://unitsofmeasure.org",
                    "code": "/min"
                }
            }]

    def _add_blood_pressure_data(self, obs: dict, data: dict) -> None:
        """Add blood pressure FHIR data."""
        obs["code"] = {
            "coding": [{
                "system": "http://loinc.org",
                "code": "85354-9",
                "display": "Blood pressure panel"
            }]
        }

        obs["component"] = [
            {
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "8480-6",
                        "display": "Systolic blood pressure"
                    }]
                },
                "valueQuantity": {
                    "value": data.get('systolic', 0),
                    "unit": "mmHg",
                    "system": "http://unitsofmeasure.org",
                    "code": "mm[Hg]"
                }
            },
            {
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "8462-4",
                        "display": "Diastolic blood pressure"
                    }]
                },
                "valueQuantity": {
                    "value": data.get('diastolic', 0),
                    "unit": "mmHg",
                    "system": "http://unitsofmeasure.org",
                    "code": "mm[Hg]"
                }
            }
        ]

    def _add_ecg_data(self, obs: dict, data: dict) -> None:
        """Add ECG FHIR data."""
        obs["code"] = {
            "coding": [{
                "system": "http://loinc.org",
                "code": "11524-6",
                "display": "EKG study"
            }]
        }

        obs["component"] = []

        if 'heart_rate' in data:
            obs["component"].append({
                "code": {"coding": [{"code": "8867-4", "display": "Heart rate"}]},
                "valueQuantity": {"value": data['heart_rate'], "unit": "/min"}
            })

        if 'rhythm' in data:
            obs["component"].append({
                "code": {"coding": [{"display": "Rhythm"}]},
                "valueString": data['rhythm']
            })

    def _add_spirometer_data(self, obs: dict, data: dict) -> None:
        """Add spirometry FHIR data."""
        obs["code"] = {
            "coding": [{
                "system": "http://loinc.org",
                "code": "81459-0",
                "display": "Spirometry panel"
            }]
        }

        obs["component"] = []

        if 'fvc' in data:
            obs["component"].append({
                "code": {"coding": [{"code": "19868-9", "display": "FVC"}]},
                "valueQuantity": {"value": data['fvc'], "unit": "L"}
            })

        if 'fev1' in data:
            obs["component"].append({
                "code": {"coding": [{"code": "20150-9", "display": "FEV1"}]},
                "valueQuantity": {"value": data['fev1'], "unit": "L"}
            })

        if 'fev1_fvc_ratio' in data:
            obs["component"].append({
                "code": {"coding": [{"code": "19926-5", "display": "FEV1/FVC"}]},
                "valueQuantity": {"value": data['fev1_fvc_ratio'], "unit": "%"}
            })

    def _to_xml(self, bundle: dict) -> str:
        """Convert FHIR bundle to XML format."""
        # Simplified XML conversion
        # In production, use fhir.resources library
        import xml.etree.ElementTree as ET

        def dict_to_xml(d: dict, parent: ET.Element) -> None:
            for key, value in d.items():
                if isinstance(value, dict):
                    child = ET.SubElement(parent, key)
                    dict_to_xml(value, child)
                elif isinstance(value, list):
                    for item in value:
                        child = ET.SubElement(parent, key)
                        if isinstance(item, dict):
                            dict_to_xml(item, child)
                        else:
                            child.text = str(item)
                else:
                    child = ET.SubElement(parent, key)
                    child.text = str(value) if value is not None else ""

        root = ET.Element("Bundle", xmlns="http://hl7.org/fhir")
        dict_to_xml(bundle, root)

        return ET.tostring(root, encoding='unicode')
