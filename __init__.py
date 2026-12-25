"""
UniFi Protect Webhook plugin for FiestaBoard.

Receives HTTP POST (or GET) webhooks from UniFi Protect Alarm Manager and
fires a high-priority trigger so the alarm message appears on the Vestaboard
immediately. Also exposes the most recent alarm as template variables.
"""

from __future__ import annotations

import hmac
import json
import logging
import secrets
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

UK_TIMEZONE = ZoneInfo("Europe/London")

from src.plugins.base import PluginBase, PluginResult, TriggerResult
from src.triggers import TriggerPriority

logger = logging.getLogger(__name__)

# FiestaBoard exposes AMBIENT, NOTABLE, URGENT and CRITICAL tiers.
# Map the plugin's user-facing levels onto those supported tiers.  Keep these
# references compatible with the current FiestaBoard API (there is no NORMAL
# or HIGH enum member).
PRIORITY_MAP = {
    "normal": TriggerPriority.NOTABLE,
    "high": TriggerPriority.URGENT,
    "urgent": TriggerPriority.CRITICAL,
}


class UnifiProtectWebhookPlugin(PluginBase):
    """Receive UniFi Protect Alarm Manager webhooks and surface them on the board."""

    @property
    def plugin_id(self) -> str:
        return "unify_alarm_web_hook"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # In-memory store of the most recent alarm (survives until process restart)
        self._last: Dict[str, Any] = {
            "alarm_name": "",
            "trigger_key": "",
            "device": "",
            "source": "",
            "timestamp": "",
            "date": "",
            "time": "",
            "message": "",
            "short_message": "",
            "recent_event_1": "",
            "recent_event_2": "",
            "recent_event_3": "",
            "recent_event_4": "",
            "recent_event_5": "",
            "unify_alarm_line_1": "",
            "unify_alarm_line_2": "",
            "last_received": "",
        }

    # ------------------------------------------------------------------
    # Data for templates
    # ------------------------------------------------------------------

    def fetch_data(self) -> PluginResult:
        """Return the latest alarm and five newest persistent history entries."""
        data = dict(self._last)
        data.update(self._read_recent_events())
        metadata = self._plugin_metadata()
        data["plugin_version"] = metadata["version"]
        data["plugin_release_date"] = metadata["release_date"]
        return PluginResult(available=True, data=data)

    @staticmethod
    def _plugin_metadata() -> Dict[str, str]:
        """Read the installed plugin version and release date from its manifest."""
        manifest_path = Path(__file__).with_name("manifest.json")
        try:
            with manifest_path.open("r", encoding="utf-8") as manifest_file:
                manifest = json.load(manifest_file)
            return {
                "version": str(manifest.get("version") or "unknown"),
                "release_date": str(manifest.get("release_date") or "unknown"),
            }
        except (OSError, json.JSONDecodeError, TypeError):
            logger.exception("UniFi Protect webhook: could not read plugin manifest metadata")
            return {"version": "unknown", "release_date": "unknown"}

    def _read_recent_events(self, limit: int = 5) -> Dict[str, str]:
        """Read the newest entries across all daily history files."""
        events: List[tuple[datetime, str]] = []
        roots = (
            Path("/application_logs/Unify Webhook Alarms/Logs"),
            # Legacy location retained for reading old history; new entries
            # are written only to Application Logs.
            Path("/app/data/Unify Webhook Alarm/Logs"),
            Path("/app/data/Unify Webhook Alarm"),
        )
        log_files = []
        for root in roots:
            if root.exists():
                log_files.extend(root.glob("*/*/*, Unify Webhook Alarm History Log For *.log"))
                log_files.extend(root.glob("*/*, Unify Webhook Alarm History Log For *.log"))
        # De-duplicate paths when a legacy glob overlaps.
        for log_path in dict.fromkeys(log_files):
                try:
                    with log_path.open("r", encoding="utf-8") as history:
                        for line in history:
                            stamp, separator, payload_text = line.rstrip("\n").partition(" | ")
                            if not separator:
                                continue
                            try:
                                recorded_at = datetime.strptime(stamp, "%a, %d-%b-%Y at %H:%M.%S")
                                record = json.loads(payload_text)
                                outcome = str(record.get("outcome") or "UNKNOWN")
                                alarm = str(record.get("alarm") or record.get("short_message") or "Protect Alarm")
                                summary = f"{stamp} | {outcome} | {alarm}"
                                events.append((recorded_at, summary))
                            except (ValueError, TypeError, json.JSONDecodeError):
                                continue
                except OSError:
                    logger.exception("UniFi Protect webhook: could not read history file %s", log_path)

        events.sort(key=lambda item: item[0], reverse=True)
        result = {f"recent_event_{index}": "" for index in range(1, limit + 1)}
        for index, (_, summary) in enumerate(events[:limit], start=1):
            result[f"recent_event_{index}"] = summary
        return result

    # ------------------------------------------------------------------
    # Webhook entry point
    # ------------------------------------------------------------------

    def receive_payload(
        self,
        payload: Any,
        headers: Dict[str, str],
        raw_body: bytes = b"",
    ) -> None:
        """
        Called by FiestaBoard when a request hits the plugin webhook endpoint.

        UniFi Protect example POST body:
        {
          "alarm": {
            "name": "Motion at Front Door",
            "sources": [],
            "conditions": [{"condition": {"type": "is", "source": "motion"}}],
            "triggers": [{"key": "motion", "device": "74ACB99F4E24"}]
          },
          "timestamp": 1722526793954
        }
        """
        self._check_auth(headers)

        alarm_name, trigger_key, device, source, ts, event_date, event_time = self._parse_payload(payload)

        # Build display message from user template
        template = (self.config or {}).get("message_template") or "ALARM: {name}"
        rendered_message = (
            template.replace("{name}", alarm_name or "Protect Alarm")
            .replace("{key}", trigger_key or "")
            .replace("{device}", device or "")
            .replace("{source}", source or "")
        ).upper().strip()

        # Keep the live trigger message compatible with the 15-character Note
        # display, while exposing a separate <=30-character template value.
        message = rendered_message[:15]
        # The short form is already understood to be an alarm in context.
        # Remove only a leading ALARM: label; preserve the rest of the message.
        short_source = rendered_message.removeprefix("ALARM:").lstrip()
        short_message = self._abbreviate(short_source, 30)
        line_1, line_2 = self._split_two_lines(short_source, 15)

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        self._last = {
            "alarm_name": alarm_name or "",
            "trigger_key": trigger_key or "",
            "device": device or "",
            "source": source or "",
            "timestamp": ts or "",
            "date": event_date,
            "time": event_time,
            "message": message,
            "short_message": short_message,
            "unify_alarm_line_1": line_1,
            "unify_alarm_line_2": line_2,
            "last_received": now_iso,
        }

        duration = int((self.config or {}).get("default_duration_seconds") or 120)
        priority_name = (self.config or {}).get("priority") or "urgent"
        priority = PRIORITY_MAP.get(priority_name, TriggerPriority.CRITICAL)

        trigger_id = f"unifi_protect_{ts or int(datetime.now(timezone.utc).timestamp())}"

        logger.info(
            "UniFi Protect webhook: name=%r key=%r device=%r → firing trigger %s",
            alarm_name,
            trigger_key,
            device,
            trigger_id,
        )

        try:
            self.fire_trigger(
                TriggerResult(
                    triggered=True,
                    trigger_id=trigger_id,
                    message=message,
                    priority=priority,
                    duration_seconds=duration,
                    data={
                        "alarm_name": self._last["alarm_name"],
                        "trigger_key": self._last["trigger_key"],
                        "device": self._last["device"],
                        "source": self._last["source"],
                        "timestamp": self._last["timestamp"],
                        "date": self._last["date"],
                        "time": self._last["time"],
                        "short_message": self._last["short_message"],
                        "unify_alarm_line_1": self._last["unify_alarm_line_1"],
                        "unify_alarm_line_2": self._last["unify_alarm_line_2"],
                    },
                )
            )
        except Exception as exc:
            try:
                self._append_alarm_log(
                    outcome=f"FAILED: {type(exc).__name__}: {exc}",
                    alarm_name=alarm_name,
                    trigger_key=trigger_key,
                    device=device,
                    source=source,
                    event_date=event_date,
                    event_time=event_time,
                    message=message,
                    short_message=short_message,
                )
            except Exception:
                logger.exception("UniFi Protect webhook: could not write failed alarm history")
            raise

        try:
            self._append_alarm_log(
                outcome="SUBMITTED",
                alarm_name=alarm_name,
                trigger_key=trigger_key,
                device=device,
                source=source,
                event_date=event_date,
                event_time=event_time,
                message=message,
                short_message=short_message,
            )
        except Exception:
            # A history-file problem must never interrupt alarm notification.
            logger.exception("UniFi Protect webhook: could not write alarm history")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _abbreviate(value: str, limit: int = 30) -> str:
        """Return an uppercase, word-aware abbreviation no longer than limit."""
        text = " ".join(str(value or "").upper().split())
        if len(text) <= limit:
            return text
        if limit <= 1:
            return "…"[:limit]
        # Reserve the final character for an ellipsis. Use the longest
        # complete-word prefix that fits; only split a word when no complete
        # word can fit at all (for example, one unusually long first word).
        prefix = text[: limit - 1].rstrip()
        boundary = prefix.rfind(" ")
        if boundary > 0:
            prefix = prefix[:boundary].rstrip()
        return prefix + "…"

    @staticmethod
    def _split_two_lines(value: str, limit: int = 15) -> tuple[str, str]:
        """Split text over two fixed-width lines, preferring complete words."""
        words = " ".join(str(value or "").upper().split()).split()
        lines = []

        for line_number in range(2):
            line_words = []
            remaining = limit
            while words:
                word = words[0]
                separator = 1 if line_words else 0
                available = remaining - separator
                if len(word) <= available:
                    line_words.append(words.pop(0))
                    remaining -= len(word) + separator
                    continue

                if not line_words:
                    # A single overlong word cannot fit intact: abbreviate it.
                    words.pop(0)
                    if len(word) > limit:
                        line_words.append(word[: max(1, limit - 1)] + "…")
                    else:
                        line_words.append(word)
                break

            lines.append(" ".join(line_words))

        if words:
            # More text remains after the two lines. Mark the second line as
            # abbreviated, dropping whole trailing words before splitting one.
            second_words = lines[1].split()
            while second_words and len(" ".join(second_words)) > limit - 1:
                second_words.pop()
            if second_words:
                lines[1] = " ".join(second_words) + "…"
            elif lines[1]:
                lines[1] = lines[1][: max(1, limit - 1)] + "…"
            else:
                word = words.pop(0)
                lines[1] = word[: max(1, limit - 1)] + "…"

        return lines[0], lines[1]

    def _append_alarm_log(
        self,
        outcome: str,
        alarm_name: str,
        trigger_key: str,
        device: str,
        source: str,
        event_date: str,
        event_time: str,
        message: str,
        short_message: str,
    ) -> None:
        """Append an independent, persistent record of a submitted alarm."""
        now = datetime.now(UK_TIMEZONE)
        weekdays = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        months = (
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        )
        stamp = (
            f"{weekdays[now.weekday()]}, {now.day:02d}-"
            f"{months[now.month - 1]}-{now.year:04d} at "
            f"{now.hour:02d}:{now.minute:02d}.{now.second:02d}"
        )
        metadata = self._plugin_metadata()
        record = {
            "plugin_version": metadata["version"],
            "outcome": outcome,
            "alarm": alarm_name,
            "trigger": trigger_key,
            "device": device,
            "source": source,
            "event_date": event_date,
            "event_time": event_time,
            "message": message,
            "short_message": short_message,
        }
        line = f"{stamp} | {json.dumps(record, ensure_ascii=False)}\n"
        log_directory = (
            Path("/application_logs")
            / "Unify Webhook Alarms"
            / "Logs"
            / f"{now.year:04d}"
            / now.strftime("%B")
        )
        log_directory.mkdir(parents=True, exist_ok=True)
        log_filename = (
            f"{now.year:04d}-{months[now.month - 1]}-{now.day:02d}, "
            f"Unify Webhook Alarm History Log For {weekdays[now.weekday()]}day.log"
        )
        log_path = log_directory / log_filename
        with log_path.open("a", encoding="utf-8") as history:
            history.write(line)

    def _check_auth(self, headers: Dict[str, str]) -> None:
        """Shared-secret check. Raises PermissionError → 403 when configured.

        Accepted sources (first match wins):
          - Header: X-Webhook-Token: <token>
          - Header: X-Unifi-Token: <token>
          - Header: Authorization: Bearer <token>
        """
        secret = str((self.config or {}).get("secret_token") or "").strip()
        if not secret:
            # No token configured → open endpoint (only safe on a private LAN)
            return

        lower = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
        provided = (
            lower.get("x-webhook-token")
            or lower.get("x-unifi-token")
            or ""
        )
        if not provided:
            auth = lower.get("authorization") or ""
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()

        # Constant-time compare to avoid timing side-channels
        if not provided or not hmac.compare_digest(provided, secret):
            logger.warning("UniFi Protect webhook: invalid or missing secret token")
            raise PermissionError("Invalid webhook token")

    def _parse_payload(self, payload: Any) -> tuple[str, str, str, str, str, str, str]:
        """
        Extract useful fields from UniFi Protect webhook body.
        Tolerates missing keys and both POST JSON and simple GET-style payloads.
        """
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            # Some gateways send the body as a string
            return str(payload)[:40], "", "", "", "", "", ""

        alarm = payload.get("alarm") or {}
        if not isinstance(alarm, dict):
            alarm = {}

        name = str(alarm.get("name") or payload.get("name") or "Protect Alarm")

        # First trigger entry (most common case)
        triggers = alarm.get("triggers") or []
        trigger_key = ""
        device = ""
        if triggers and isinstance(triggers, list) and isinstance(triggers[0], dict):
            trigger_key = str(triggers[0].get("key") or "")
            device = str(triggers[0].get("device") or "")

        # Condition source (e.g. "motion")
        source = ""
        conditions = alarm.get("conditions") or []
        if conditions and isinstance(conditions, list):
            first = conditions[0]
            if isinstance(first, dict):
                cond = first.get("condition") or first
                if isinstance(cond, dict):
                    source = str(cond.get("source") or cond.get("type") or "")

        # Timestamp (ms epoch → readable)
        ts_raw = payload.get("timestamp")
        ts = ""
        event_date = ""
        event_time = ""
        if ts_raw is not None:
            try:
                ms = int(ts_raw)
                event_utc = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
                # Preserve the existing UTC timestamp field for compatibility.
                ts = event_utc.strftime("%Y-%m-%d %H:%M:%S UTC")

                # Vestaboard presentation uses the NAS's local timezone.
                event_local = event_utc.astimezone(UK_TIMEZONE)
                month_names = (
                    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
                )
                event_date = (
                    f"{event_local.day:02d}-{month_names[event_local.month - 1]}-"
                    f"{event_local.year % 100:02d}"
                )
                event_time = f"{event_local.hour:02d}:{event_local.minute:02d}"
            except (TypeError, ValueError, OSError, OverflowError):
                ts = str(ts_raw)

        return name, trigger_key, device, source, ts, event_date, event_time

    def validate_config(self, config: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        duration = config.get("default_duration_seconds")
        if duration is not None:
            try:
                d = int(duration)
                if d < 15 or d > 3600:
                    errors.append("default_duration_seconds must be between 15 and 3600")
            except (TypeError, ValueError):
                errors.append("default_duration_seconds must be an integer")
        priority = config.get("priority")
        if priority is not None and priority not in PRIORITY_MAP:
            errors.append("priority must be one of: normal, high, urgent")
        return errors
