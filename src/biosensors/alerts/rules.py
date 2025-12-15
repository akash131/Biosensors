"""Alert rule implementations."""

from typing import Any, Optional
import uuid

from biosensors.alerts.engine import AlertRule, Alert, AlertSeverity


class ThresholdRule(AlertRule):
    """Alert when a value crosses a threshold."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        field: str,
        threshold: float,
        operator: str = ">",  # >, <, >=, <=, ==, !=
        severity: AlertSeverity = AlertSeverity.WARNING,
        reading_types: Optional[list[str]] = None,
        cooldown_seconds: float = 300.0,
        message_template: Optional[str] = None,
        enabled: bool = True
    ):
        super().__init__(
            rule_id, name, severity, reading_types, cooldown_seconds, enabled
        )
        self.field = field
        self.threshold = threshold
        self.operator = operator
        self.message_template = message_template or f"{field} {operator} {threshold}"

    def evaluate(self, reading: Any, reading_type: str) -> Optional[Alert]:
        """Evaluate reading against threshold."""
        value = self._get_field_value(reading, self.field)
        if value is None:
            return None

        triggered = self._compare(value, self.threshold)
        if not triggered:
            return None

        message = self._format_message(reading)

        return Alert(
            id=str(uuid.uuid4()),
            rule_id=self.rule_id,
            rule_name=self.name,
            severity=self.severity,
            message=message,
            reading_type=reading_type,
            reading_value=value,
            threshold=self.threshold,
            device_id=self._get_field_value(reading, 'device_id'),
        )

    def _compare(self, value: float, threshold: float) -> bool:
        """Compare value against threshold."""
        ops = {
            '>': lambda a, b: a > b,
            '<': lambda a, b: a < b,
            '>=': lambda a, b: a >= b,
            '<=': lambda a, b: a <= b,
            '==': lambda a, b: a == b,
            '!=': lambda a, b: a != b,
        }
        return ops.get(self.operator, lambda a, b: False)(value, threshold)

    def _get_field_value(self, reading: Any, field: str) -> Optional[Any]:
        """Get field value from reading."""
        if hasattr(reading, field):
            return getattr(reading, field)
        if isinstance(reading, dict):
            return reading.get(field)
        return None

    def _format_message(self, reading: Any) -> str:
        """Format message with reading values."""
        try:
            if hasattr(reading, 'to_dict'):
                data = reading.to_dict()
            elif hasattr(reading, '__dict__'):
                data = reading.__dict__
            elif isinstance(reading, dict):
                data = reading
            else:
                data = {}
            return self.message_template.format(**data)
        except (KeyError, ValueError):
            return self.message_template


class RangeRule(AlertRule):
    """Alert when a value is outside a range."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        field: str,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        severity: AlertSeverity = AlertSeverity.WARNING,
        reading_types: Optional[list[str]] = None,
        cooldown_seconds: float = 300.0,
        message_template: Optional[str] = None,
        enabled: bool = True
    ):
        super().__init__(
            rule_id, name, severity, reading_types, cooldown_seconds, enabled
        )
        self.field = field
        self.min_value = min_value
        self.max_value = max_value
        self.message_template = message_template

    def evaluate(self, reading: Any, reading_type: str) -> Optional[Alert]:
        """Evaluate reading against range."""
        value = self._get_field_value(reading, self.field)
        if value is None:
            return None

        out_of_range = False
        if self.min_value is not None and value < self.min_value:
            out_of_range = True
        if self.max_value is not None and value > self.max_value:
            out_of_range = True

        if not out_of_range:
            return None

        message = self._format_message(reading, value)

        return Alert(
            id=str(uuid.uuid4()),
            rule_id=self.rule_id,
            rule_name=self.name,
            severity=self.severity,
            message=message,
            reading_type=reading_type,
            reading_value=value,
            threshold={'min': self.min_value, 'max': self.max_value},
            device_id=self._get_field_value(reading, 'device_id'),
        )

    def _get_field_value(self, reading: Any, field: str) -> Optional[Any]:
        if hasattr(reading, field):
            return getattr(reading, field)
        if isinstance(reading, dict):
            return reading.get(field)
        return None

    def _format_message(self, reading: Any, value: float) -> str:
        if self.message_template:
            try:
                if hasattr(reading, 'to_dict'):
                    data = reading.to_dict()
                elif isinstance(reading, dict):
                    data = reading
                else:
                    data = {}
                return self.message_template.format(**data)
            except (KeyError, ValueError):
                pass

        if self.min_value is not None and value < self.min_value:
            return f"{self.field} is {value} (below {self.min_value})"
        return f"{self.field} is {value} (above {self.max_value})"


class TrendRule(AlertRule):
    """Alert based on value trends over time."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        field: str,
        trend_direction: str,  # "rising", "falling"
        rate_threshold: Optional[float] = None,  # Rate of change per minute
        window_readings: int = 6,  # Number of readings to analyze
        severity: AlertSeverity = AlertSeverity.WARNING,
        reading_types: Optional[list[str]] = None,
        cooldown_seconds: float = 600.0,
        message_template: Optional[str] = None,
        enabled: bool = True
    ):
        super().__init__(
            rule_id, name, severity, reading_types, cooldown_seconds, enabled
        )
        self.field = field
        self.trend_direction = trend_direction
        self.rate_threshold = rate_threshold
        self.window_readings = window_readings
        self.message_template = message_template
        self._history: list[tuple[float, float]] = []  # (value, timestamp)

    def evaluate(self, reading: Any, reading_type: str) -> Optional[Alert]:
        """Evaluate trend based on reading history."""
        value = self._get_field_value(reading, self.field)
        timestamp = self._get_field_value(reading, 'timestamp')

        if value is None:
            return None

        import time
        if timestamp is None:
            timestamp = time.time()
        elif hasattr(timestamp, 'timestamp'):
            timestamp = timestamp.timestamp()

        self._history.append((value, timestamp))

        # Keep only recent readings
        if len(self._history) > self.window_readings:
            self._history = self._history[-self.window_readings:]

        if len(self._history) < 3:
            return None

        # Calculate trend
        rate = self._calculate_rate()
        if rate is None:
            return None

        triggered = False
        if self.trend_direction == "rising" and rate > 0:
            if self.rate_threshold is None or rate >= self.rate_threshold:
                triggered = True
        elif self.trend_direction == "falling" and rate < 0:
            if self.rate_threshold is None or abs(rate) >= self.rate_threshold:
                triggered = True

        if not triggered:
            return None

        message = self.message_template or f"{self.field} is {self.trend_direction} at {abs(rate):.2f}/min"

        return Alert(
            id=str(uuid.uuid4()),
            rule_id=self.rule_id,
            rule_name=self.name,
            severity=self.severity,
            message=message,
            reading_type=reading_type,
            reading_value=value,
            threshold=self.rate_threshold,
            device_id=self._get_field_value(reading, 'device_id'),
            metadata={'rate': rate, 'direction': self.trend_direction}
        )

    def _calculate_rate(self) -> Optional[float]:
        """Calculate rate of change per minute."""
        if len(self._history) < 2:
            return None

        first_val, first_time = self._history[0]
        last_val, last_time = self._history[-1]

        time_diff_minutes = (last_time - first_time) / 60
        if time_diff_minutes <= 0:
            return None

        return (last_val - first_val) / time_diff_minutes

    def _get_field_value(self, reading: Any, field: str) -> Optional[Any]:
        if hasattr(reading, field):
            return getattr(reading, field)
        if isinstance(reading, dict):
            return reading.get(field)
        return None


class PatternRule(AlertRule):
    """Alert based on specific patterns in data."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        field: str,
        pattern: str,  # "afib", "irregular", etc.
        severity: AlertSeverity = AlertSeverity.WARNING,
        reading_types: Optional[list[str]] = None,
        cooldown_seconds: float = 900.0,
        message_template: Optional[str] = None,
        enabled: bool = True
    ):
        super().__init__(
            rule_id, name, severity, reading_types, cooldown_seconds, enabled
        )
        self.field = field
        self.pattern = pattern.lower()
        self.message_template = message_template

    def evaluate(self, reading: Any, reading_type: str) -> Optional[Alert]:
        """Check for pattern match."""
        value = self._get_field_value(reading, self.field)
        if value is None:
            return None

        # Convert to string and check for pattern
        value_str = str(value).lower()
        if self.pattern not in value_str and value_str != self.pattern:
            return None

        message = self.message_template or f"Detected pattern: {self.pattern}"

        return Alert(
            id=str(uuid.uuid4()),
            rule_id=self.rule_id,
            rule_name=self.name,
            severity=self.severity,
            message=message,
            reading_type=reading_type,
            reading_value=value,
            device_id=self._get_field_value(reading, 'device_id'),
            metadata={'pattern': self.pattern}
        )

    def _get_field_value(self, reading: Any, field: str) -> Optional[Any]:
        if hasattr(reading, field):
            return getattr(reading, field)
        if isinstance(reading, dict):
            return reading.get(field)
        return None


class CompositeRule(AlertRule):
    """Combine multiple rules with AND/OR logic."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        rules: list[AlertRule],
        operator: str = "AND",  # "AND" or "OR"
        severity: AlertSeverity = AlertSeverity.WARNING,
        reading_types: Optional[list[str]] = None,
        cooldown_seconds: float = 300.0,
        message_template: Optional[str] = None,
        enabled: bool = True
    ):
        super().__init__(
            rule_id, name, severity, reading_types, cooldown_seconds, enabled
        )
        self.rules = rules
        self.operator = operator.upper()
        self.message_template = message_template

    def evaluate(self, reading: Any, reading_type: str) -> Optional[Alert]:
        """Evaluate all child rules."""
        results = []
        for rule in self.rules:
            alert = rule.evaluate(reading, reading_type)
            results.append(alert is not None)

        triggered = False
        if self.operator == "AND":
            triggered = all(results)
        elif self.operator == "OR":
            triggered = any(results)

        if not triggered:
            return None

        message = self.message_template or f"Composite rule triggered: {self.name}"

        return Alert(
            id=str(uuid.uuid4()),
            rule_id=self.rule_id,
            rule_name=self.name,
            severity=self.severity,
            message=message,
            reading_type=reading_type,
            reading_value=None,
            device_id=self._get_field_value(reading, 'device_id'),
            metadata={'child_results': results}
        )

    def _get_field_value(self, reading: Any, field: str) -> Optional[Any]:
        if hasattr(reading, field):
            return getattr(reading, field)
        if isinstance(reading, dict):
            return reading.get(field)
        return None
