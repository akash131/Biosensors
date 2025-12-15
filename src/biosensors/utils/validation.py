"""Validation utilities for biosensor data."""

from datetime import datetime, timedelta
from typing import Optional, Union


class ValidationError(Exception):
    """Raised when biosensor data validation fails."""
    pass


def validate_range(
    value: Union[int, float],
    min_value: Optional[Union[int, float]] = None,
    max_value: Optional[Union[int, float]] = None,
    name: str = "value",
    raise_error: bool = True
) -> bool:
    """
    Validate that a value is within an acceptable range.

    Args:
        value: The value to validate.
        min_value: Minimum acceptable value (inclusive).
        max_value: Maximum acceptable value (inclusive).
        name: Name of the value for error messages.
        raise_error: If True, raise ValidationError on failure.

    Returns:
        True if valid, False otherwise.

    Raises:
        ValidationError: If validation fails and raise_error is True.
    """
    if min_value is not None and value < min_value:
        if raise_error:
            raise ValidationError(
                f"{name} value {value} is below minimum {min_value}"
            )
        return False

    if max_value is not None and value > max_value:
        if raise_error:
            raise ValidationError(
                f"{name} value {value} is above maximum {max_value}"
            )
        return False

    return True


def validate_timestamp(
    timestamp: datetime,
    max_age_seconds: Optional[float] = None,
    allow_future: bool = False,
    raise_error: bool = True
) -> bool:
    """
    Validate a timestamp.

    Args:
        timestamp: The timestamp to validate.
        max_age_seconds: Maximum age of timestamp in seconds.
        allow_future: Whether to allow timestamps in the future.
        raise_error: If True, raise ValidationError on failure.

    Returns:
        True if valid, False otherwise.

    Raises:
        ValidationError: If validation fails and raise_error is True.
    """
    now = datetime.now()

    if not allow_future and timestamp > now:
        if raise_error:
            raise ValidationError(
                f"Timestamp {timestamp} is in the future"
            )
        return False

    if max_age_seconds is not None:
        age = (now - timestamp).total_seconds()
        if age > max_age_seconds:
            if raise_error:
                raise ValidationError(
                    f"Timestamp is {age:.1f}s old, max allowed is {max_age_seconds}s"
                )
            return False

    return True


# Physiological range validators for common biosensor readings

def validate_glucose(
    value: float,
    unit: str = "mg/dL",
    raise_error: bool = True
) -> bool:
    """Validate glucose reading is within physiologically possible range."""
    if unit == "mg/dL":
        return validate_range(value, 20, 600, "Glucose (mg/dL)", raise_error)
    elif unit == "mmol/L":
        return validate_range(value, 1.1, 33.3, "Glucose (mmol/L)", raise_error)
    return False


def validate_spo2(value: float, raise_error: bool = True) -> bool:
    """Validate SpO2 reading is within possible range."""
    return validate_range(value, 0, 100, "SpO2", raise_error)


def validate_heart_rate(value: float, raise_error: bool = True) -> bool:
    """Validate heart rate is within physiologically possible range."""
    return validate_range(value, 20, 300, "Heart rate", raise_error)


def validate_blood_pressure(
    systolic: float,
    diastolic: float,
    raise_error: bool = True
) -> bool:
    """Validate blood pressure readings."""
    valid_systolic = validate_range(systolic, 40, 300, "Systolic BP", raise_error)
    valid_diastolic = validate_range(diastolic, 20, 200, "Diastolic BP", raise_error)

    if valid_systolic and valid_diastolic:
        if systolic <= diastolic:
            if raise_error:
                raise ValidationError(
                    f"Systolic ({systolic}) must be greater than diastolic ({diastolic})"
                )
            return False
        return True
    return False


def validate_spirometry(
    fvc: Optional[float] = None,
    fev1: Optional[float] = None,
    raise_error: bool = True
) -> bool:
    """Validate spirometry readings."""
    valid = True

    if fvc is not None:
        valid = valid and validate_range(fvc, 0.5, 10.0, "FVC", raise_error)

    if fev1 is not None:
        valid = valid and validate_range(fev1, 0.3, 8.0, "FEV1", raise_error)

    if fvc is not None and fev1 is not None:
        if fev1 > fvc:
            if raise_error:
                raise ValidationError(
                    f"FEV1 ({fev1}) cannot be greater than FVC ({fvc})"
                )
            return False

    return valid
