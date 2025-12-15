"""Vendor integrations for biosensor devices."""

from biosensors.vendors.base import VendorAdapter, VendorInfo, DeviceCapability
from biosensors.vendors.dexcom import DexcomG6, DexcomG7
from biosensors.vendors.abbott import FreeStyleLibre2, FreeStyleLibre3
from biosensors.vendors.medtronic import GuardianConnect
from biosensors.vendors.omron import OmronBloodPressure, OmronHeartGuide
from biosensors.vendors.withings import WithingsBPM, WithingsScanWatch
from biosensors.vendors.masimo import MasimoMightySat
from biosensors.vendors.nonin import NoninOnyx
from biosensors.vendors.contec import ContecCMS50D
from biosensors.vendors.alivecor import KardiaMobile, KardiaMobile6L
from biosensors.vendors.apple import AppleHealthKit
from biosensors.vendors.mir import MIRSpirobank

__all__ = [
    "VendorAdapter",
    "VendorInfo",
    "DeviceCapability",
    # Glucose monitors
    "DexcomG6",
    "DexcomG7",
    "FreeStyleLibre2",
    "FreeStyleLibre3",
    "GuardianConnect",
    # Blood pressure
    "OmronBloodPressure",
    "OmronHeartGuide",
    "WithingsBPM",
    # Pulse oximeters
    "MasimoMightySat",
    "NoninOnyx",
    "ContecCMS50D",
    # ECG
    "KardiaMobile",
    "KardiaMobile6L",
    "WithingsScanWatch",
    # Multi-sensor
    "AppleHealthKit",
    # Spirometry
    "MIRSpirobank",
]
