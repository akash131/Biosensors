"""Alert engine for processing biosensor readings and generating alerts."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Optional
from abc import ABC, abstractmethod
import asyncio
import logging


logger = logging.getLogger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    URGENT = "urgent"
    CRITICAL = "critical"


@dataclass
class Alert:
    """An alert triggered by sensor data."""
    id: str
    rule_id: str
    rule_name: str
    severity: AlertSeverity
    message: str
    reading_type: str
    reading_value: Any
    threshold: Optional[Any] = None
    device_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def acknowledge(self, user: Optional[str] = None) -> None:
        """Acknowledge the alert."""
        self.acknowledged = True
        self.acknowledged_at = datetime.now()
        self.acknowledged_by = user

    def resolve(self) -> None:
        """Mark the alert as resolved."""
        self.resolved = True
        self.resolved_at = datetime.now()

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            'id': self.id,
            'rule_id': self.rule_id,
            'rule_name': self.rule_name,
            'severity': self.severity.value,
            'message': self.message,
            'reading_type': self.reading_type,
            'reading_value': self.reading_value,
            'threshold': self.threshold,
            'device_id': self.device_id,
            'timestamp': self.timestamp.isoformat(),
            'acknowledged': self.acknowledged,
            'acknowledged_at': self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            'resolved': self.resolved,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'metadata': self.metadata,
        }


class AlertRule(ABC):
    """Abstract base class for alert rules."""

    def __init__(
        self,
        rule_id: str,
        name: str,
        severity: AlertSeverity = AlertSeverity.WARNING,
        reading_types: Optional[list[str]] = None,
        cooldown_seconds: float = 300.0,  # 5 minutes default
        enabled: bool = True
    ):
        self.rule_id = rule_id
        self.name = name
        self.severity = severity
        self.reading_types = reading_types or []
        self.cooldown_seconds = cooldown_seconds
        self.enabled = enabled
        self._last_triggered: Optional[datetime] = None

    @abstractmethod
    def evaluate(self, reading: Any, reading_type: str) -> Optional[Alert]:
        """
        Evaluate a reading against this rule.

        Args:
            reading: The reading to evaluate.
            reading_type: Type of the reading.

        Returns:
            Alert if rule is triggered, None otherwise.
        """
        pass

    def can_trigger(self) -> bool:
        """Check if the rule can trigger (respecting cooldown)."""
        if not self.enabled:
            return False

        if self._last_triggered is None:
            return True

        elapsed = (datetime.now() - self._last_triggered).total_seconds()
        return elapsed >= self.cooldown_seconds

    def record_trigger(self) -> None:
        """Record that the rule was triggered."""
        self._last_triggered = datetime.now()

    def applies_to(self, reading_type: str) -> bool:
        """Check if this rule applies to a reading type."""
        if not self.reading_types:
            return True
        return reading_type in self.reading_types


class AlertHandler(ABC):
    """Abstract base class for alert handlers."""

    @abstractmethod
    async def handle(self, alert: Alert) -> bool:
        """
        Handle an alert.

        Args:
            alert: The alert to handle.

        Returns:
            True if handled successfully.
        """
        pass


class AlertEngine:
    """
    Central alert processing engine.

    Evaluates readings against configured rules and dispatches alerts
    to registered handlers.
    """

    def __init__(self):
        self._rules: dict[str, AlertRule] = {}
        self._handlers: list[AlertHandler] = []
        self._alerts: dict[str, Alert] = {}
        self._reading_buffer: list[tuple[Any, str]] = []
        self._buffer_size = 100
        self._callbacks: list[Callable[[Alert], None]] = []

    @property
    def rules(self) -> list[AlertRule]:
        """Get all registered rules."""
        return list(self._rules.values())

    @property
    def active_alerts(self) -> list[Alert]:
        """Get unresolved alerts."""
        return [a for a in self._alerts.values() if not a.resolved]

    def add_rule(self, rule: AlertRule) -> None:
        """Add an alert rule."""
        self._rules[rule.rule_id] = rule
        logger.info(f"Added alert rule: {rule.name}")

    def remove_rule(self, rule_id: str) -> bool:
        """Remove an alert rule."""
        if rule_id in self._rules:
            del self._rules[rule_id]
            return True
        return False

    def enable_rule(self, rule_id: str) -> bool:
        """Enable a rule."""
        if rule_id in self._rules:
            self._rules[rule_id].enabled = True
            return True
        return False

    def disable_rule(self, rule_id: str) -> bool:
        """Disable a rule."""
        if rule_id in self._rules:
            self._rules[rule_id].enabled = False
            return True
        return False

    def add_handler(self, handler: AlertHandler) -> None:
        """Add an alert handler."""
        self._handlers.append(handler)

    def on_alert(self, callback: Callable[[Alert], None]) -> None:
        """Register a callback for alerts."""
        self._callbacks.append(callback)

    async def process_reading(
        self,
        reading: Any,
        reading_type: str
    ) -> list[Alert]:
        """
        Process a reading and check against all rules.

        Args:
            reading: The reading to process.
            reading_type: Type of the reading.

        Returns:
            List of triggered alerts.
        """
        # Buffer reading for trend analysis
        self._reading_buffer.append((reading, reading_type))
        if len(self._reading_buffer) > self._buffer_size:
            self._reading_buffer.pop(0)

        triggered_alerts = []

        for rule in self._rules.values():
            if not rule.applies_to(reading_type):
                continue

            if not rule.can_trigger():
                continue

            try:
                alert = rule.evaluate(reading, reading_type)
                if alert:
                    rule.record_trigger()
                    self._alerts[alert.id] = alert
                    triggered_alerts.append(alert)

                    # Dispatch to handlers
                    await self._dispatch_alert(alert)

                    # Call callbacks
                    for callback in self._callbacks:
                        try:
                            callback(alert)
                        except Exception as e:
                            logger.error(f"Alert callback error: {e}")

            except Exception as e:
                logger.error(f"Error evaluating rule {rule.rule_id}: {e}")

        return triggered_alerts

    async def _dispatch_alert(self, alert: Alert) -> None:
        """Dispatch alert to all handlers."""
        for handler in self._handlers:
            try:
                await handler.handle(alert)
            except Exception as e:
                logger.error(f"Alert handler error: {e}")

    def acknowledge_alert(
        self,
        alert_id: str,
        user: Optional[str] = None
    ) -> bool:
        """Acknowledge an alert."""
        if alert_id in self._alerts:
            self._alerts[alert_id].acknowledge(user)
            return True
        return False

    def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an alert."""
        if alert_id in self._alerts:
            self._alerts[alert_id].resolve()
            return True
        return False

    def get_alert(self, alert_id: str) -> Optional[Alert]:
        """Get an alert by ID."""
        return self._alerts.get(alert_id)

    def get_alerts(
        self,
        severity: Optional[AlertSeverity] = None,
        unacknowledged_only: bool = False,
        unresolved_only: bool = False,
        since: Optional[datetime] = None
    ) -> list[Alert]:
        """Get alerts with optional filtering."""
        alerts = list(self._alerts.values())

        if severity:
            alerts = [a for a in alerts if a.severity == severity]

        if unacknowledged_only:
            alerts = [a for a in alerts if not a.acknowledged]

        if unresolved_only:
            alerts = [a for a in alerts if not a.resolved]

        if since:
            alerts = [a for a in alerts if a.timestamp >= since]

        return sorted(alerts, key=lambda a: a.timestamp, reverse=True)

    def get_reading_history(
        self,
        reading_type: Optional[str] = None
    ) -> list[tuple[Any, str]]:
        """Get buffered reading history for trend analysis."""
        if reading_type:
            return [(r, t) for r, t in self._reading_buffer if t == reading_type]
        return list(self._reading_buffer)

    def clear_resolved_alerts(self, older_than: Optional[timedelta] = None) -> int:
        """Clear resolved alerts, optionally older than a threshold."""
        to_remove = []
        cutoff = datetime.now() - older_than if older_than else None

        for alert_id, alert in self._alerts.items():
            if alert.resolved:
                if cutoff is None or (alert.resolved_at and alert.resolved_at < cutoff):
                    to_remove.append(alert_id)

        for alert_id in to_remove:
            del self._alerts[alert_id]

        return len(to_remove)


# Pre-configured clinical alert rules
def create_glucose_alerts() -> list[AlertRule]:
    """Create standard glucose monitoring alerts."""
    from biosensors.alerts.rules import ThresholdRule, RangeRule

    return [
        ThresholdRule(
            rule_id="glucose_very_low",
            name="Very Low Glucose",
            field="value",
            threshold=54,
            operator="<",
            severity=AlertSeverity.CRITICAL,
            reading_types=["glucose"],
            message_template="Critical: Glucose is {value} mg/dL (below 54)"
        ),
        ThresholdRule(
            rule_id="glucose_low",
            name="Low Glucose",
            field="value",
            threshold=70,
            operator="<",
            severity=AlertSeverity.URGENT,
            reading_types=["glucose"],
            message_template="Warning: Glucose is {value} mg/dL (below 70)"
        ),
        ThresholdRule(
            rule_id="glucose_high",
            name="High Glucose",
            field="value",
            threshold=180,
            operator=">",
            severity=AlertSeverity.WARNING,
            reading_types=["glucose"],
            message_template="Glucose is {value} mg/dL (above 180)"
        ),
        ThresholdRule(
            rule_id="glucose_very_high",
            name="Very High Glucose",
            field="value",
            threshold=250,
            operator=">",
            severity=AlertSeverity.URGENT,
            reading_types=["glucose"],
            message_template="Warning: Glucose is {value} mg/dL (above 250)"
        ),
    ]


def create_vital_signs_alerts() -> list[AlertRule]:
    """Create standard vital signs alerts."""
    from biosensors.alerts.rules import ThresholdRule, RangeRule

    return [
        # SpO2
        ThresholdRule(
            rule_id="spo2_low",
            name="Low Oxygen Saturation",
            field="spo2",
            threshold=90,
            operator="<",
            severity=AlertSeverity.CRITICAL,
            reading_types=["oximeter"],
            message_template="Critical: SpO2 is {spo2}% (below 90%)"
        ),
        ThresholdRule(
            rule_id="spo2_warning",
            name="Oxygen Saturation Warning",
            field="spo2",
            threshold=94,
            operator="<",
            severity=AlertSeverity.WARNING,
            reading_types=["oximeter"],
            message_template="SpO2 is {spo2}% (below 94%)"
        ),
        # Heart rate
        ThresholdRule(
            rule_id="heart_rate_high",
            name="Tachycardia",
            field="heart_rate",
            threshold=100,
            operator=">",
            severity=AlertSeverity.WARNING,
            reading_types=["ecg", "oximeter"],
            message_template="Heart rate is {heart_rate} bpm (tachycardia)"
        ),
        ThresholdRule(
            rule_id="heart_rate_low",
            name="Bradycardia",
            field="heart_rate",
            threshold=60,
            operator="<",
            severity=AlertSeverity.WARNING,
            reading_types=["ecg", "oximeter"],
            message_template="Heart rate is {heart_rate} bpm (bradycardia)"
        ),
        # Blood pressure
        ThresholdRule(
            rule_id="bp_hypertensive_crisis",
            name="Hypertensive Crisis",
            field="systolic",
            threshold=180,
            operator=">=",
            severity=AlertSeverity.CRITICAL,
            reading_types=["blood_pressure"],
            message_template="Critical: BP {systolic}/{diastolic} - Hypertensive crisis"
        ),
    ]
