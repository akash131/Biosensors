"""Alerts and notifications system for biosensor data."""

from biosensors.alerts.engine import AlertEngine, AlertRule, AlertSeverity, Alert
from biosensors.alerts.rules import (
    ThresholdRule,
    RangeRule,
    TrendRule,
    PatternRule,
    CompositeRule,
)
from biosensors.alerts.handlers import (
    AlertHandler,
    ConsoleAlertHandler,
    WebhookAlertHandler,
    EmailAlertHandler,
    CallbackAlertHandler,
)

__all__ = [
    "AlertEngine",
    "AlertRule",
    "AlertSeverity",
    "Alert",
    "ThresholdRule",
    "RangeRule",
    "TrendRule",
    "PatternRule",
    "CompositeRule",
    "AlertHandler",
    "ConsoleAlertHandler",
    "WebhookAlertHandler",
    "EmailAlertHandler",
    "CallbackAlertHandler",
]
