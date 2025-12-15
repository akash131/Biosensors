"""Alert handlers for different notification channels."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Optional
import asyncio
import json
import logging


from biosensors.alerts.engine import Alert, AlertHandler, AlertSeverity


logger = logging.getLogger(__name__)


class ConsoleAlertHandler(AlertHandler):
    """Handler that prints alerts to console."""

    def __init__(self, min_severity: AlertSeverity = AlertSeverity.INFO):
        self.min_severity = min_severity
        self._severity_order = {
            AlertSeverity.INFO: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.URGENT: 2,
            AlertSeverity.CRITICAL: 3,
        }

    async def handle(self, alert: Alert) -> bool:
        """Print alert to console."""
        if self._severity_order[alert.severity] < self._severity_order[self.min_severity]:
            return False

        icon = {
            AlertSeverity.INFO: "ℹ️",
            AlertSeverity.WARNING: "⚠️",
            AlertSeverity.URGENT: "🔶",
            AlertSeverity.CRITICAL: "🚨",
        }.get(alert.severity, "•")

        print(f"\n{icon} [{alert.severity.value.upper()}] {alert.rule_name}")
        print(f"   {alert.message}")
        print(f"   Time: {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        if alert.device_id:
            print(f"   Device: {alert.device_id}")

        return True


class CallbackAlertHandler(AlertHandler):
    """Handler that calls a user-provided callback function."""

    def __init__(self, callback: Callable[[Alert], Any]):
        self.callback = callback

    async def handle(self, alert: Alert) -> bool:
        """Call the callback with the alert."""
        try:
            if asyncio.iscoroutinefunction(self.callback):
                await self.callback(alert)
            else:
                self.callback(alert)
            return True
        except Exception as e:
            logger.error(f"Callback error: {e}")
            return False


class WebhookAlertHandler(AlertHandler):
    """Handler that sends alerts to a webhook URL."""

    def __init__(
        self,
        url: str,
        headers: Optional[dict[str, str]] = None,
        min_severity: AlertSeverity = AlertSeverity.WARNING,
        timeout: float = 10.0
    ):
        self.url = url
        self.headers = headers or {"Content-Type": "application/json"}
        self.min_severity = min_severity
        self.timeout = timeout
        self._severity_order = {
            AlertSeverity.INFO: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.URGENT: 2,
            AlertSeverity.CRITICAL: 3,
        }

    async def handle(self, alert: Alert) -> bool:
        """Send alert to webhook."""
        if self._severity_order[alert.severity] < self._severity_order[self.min_severity]:
            return False

        try:
            # Would use aiohttp or httpx in production
            # async with aiohttp.ClientSession() as session:
            #     async with session.post(
            #         self.url,
            #         headers=self.headers,
            #         json=alert.to_dict(),
            #         timeout=self.timeout
            #     ) as response:
            #         return response.status < 400

            logger.info(f"Would send webhook to {self.url}: {alert.message}")
            return True

        except Exception as e:
            logger.error(f"Webhook error: {e}")
            return False


class EmailAlertHandler(AlertHandler):
    """Handler that sends alerts via email."""

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        username: str,
        password: str,
        from_address: str,
        to_addresses: list[str],
        min_severity: AlertSeverity = AlertSeverity.URGENT,
        use_tls: bool = True
    ):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_address = from_address
        self.to_addresses = to_addresses
        self.min_severity = min_severity
        self.use_tls = use_tls
        self._severity_order = {
            AlertSeverity.INFO: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.URGENT: 2,
            AlertSeverity.CRITICAL: 3,
        }

    async def handle(self, alert: Alert) -> bool:
        """Send alert via email."""
        if self._severity_order[alert.severity] < self._severity_order[self.min_severity]:
            return False

        try:
            subject = f"[{alert.severity.value.upper()}] {alert.rule_name}"
            body = self._format_email_body(alert)

            # Would use aiosmtplib or similar in production
            # async with aiosmtplib.SMTP(
            #     hostname=self.smtp_host,
            #     port=self.smtp_port,
            #     use_tls=self.use_tls
            # ) as smtp:
            #     await smtp.login(self.username, self.password)
            #     await smtp.send_message(msg)

            logger.info(f"Would send email: {subject}")
            return True

        except Exception as e:
            logger.error(f"Email error: {e}")
            return False

    def _format_email_body(self, alert: Alert) -> str:
        """Format email body from alert."""
        return f"""
Biosensor Alert

Severity: {alert.severity.value.upper()}
Rule: {alert.rule_name}
Time: {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}

{alert.message}

Reading Type: {alert.reading_type}
Reading Value: {alert.reading_value}
Device: {alert.device_id or 'Unknown'}

---
This is an automated alert from the Biosensors monitoring system.
"""


class SlackAlertHandler(AlertHandler):
    """Handler that sends alerts to Slack."""

    def __init__(
        self,
        webhook_url: str,
        channel: Optional[str] = None,
        username: str = "Biosensor Alerts",
        min_severity: AlertSeverity = AlertSeverity.WARNING
    ):
        self.webhook_url = webhook_url
        self.channel = channel
        self.username = username
        self.min_severity = min_severity
        self._severity_order = {
            AlertSeverity.INFO: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.URGENT: 2,
            AlertSeverity.CRITICAL: 3,
        }

    async def handle(self, alert: Alert) -> bool:
        """Send alert to Slack."""
        if self._severity_order[alert.severity] < self._severity_order[self.min_severity]:
            return False

        color = {
            AlertSeverity.INFO: "#36a64f",
            AlertSeverity.WARNING: "#ffcc00",
            AlertSeverity.URGENT: "#ff9900",
            AlertSeverity.CRITICAL: "#ff0000",
        }.get(alert.severity, "#cccccc")

        payload = {
            "username": self.username,
            "attachments": [{
                "color": color,
                "title": f"[{alert.severity.value.upper()}] {alert.rule_name}",
                "text": alert.message,
                "fields": [
                    {"title": "Reading Type", "value": alert.reading_type, "short": True},
                    {"title": "Value", "value": str(alert.reading_value), "short": True},
                ],
                "footer": f"Device: {alert.device_id or 'Unknown'}",
                "ts": int(alert.timestamp.timestamp())
            }]
        }

        if self.channel:
            payload["channel"] = self.channel

        try:
            # Would use aiohttp in production
            logger.info(f"Would send Slack message: {alert.message}")
            return True

        except Exception as e:
            logger.error(f"Slack error: {e}")
            return False


class MultiHandler(AlertHandler):
    """Handler that dispatches to multiple handlers."""

    def __init__(self, handlers: list[AlertHandler]):
        self.handlers = handlers

    async def handle(self, alert: Alert) -> bool:
        """Send alert to all handlers."""
        results = await asyncio.gather(
            *[h.handle(alert) for h in self.handlers],
            return_exceptions=True
        )

        # Return True if at least one handler succeeded
        return any(r is True for r in results)

    def add_handler(self, handler: AlertHandler) -> None:
        """Add a handler."""
        self.handlers.append(handler)
