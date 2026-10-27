"""UniFi system alarm — show alarm state from a UniFi webhook on Vestaboard Note."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.plugins.base import PluginBase, PluginResult

logger = logging.getLogger(__name__)

NOTE_WIDTH = 15
UA = "FiestaBoard-Unify-Alarm-WebHook/1.0 (+https://fiestaboard.app)"

RED = "{63}"
ORANGE = "{64}"
YELLOW = "{65}"
GREEN = "{66}"
BLUE = "{67}"
VIOLET = "{68}"
WHITE = "{69}"


def _tile_len(s: str) -> int:
    codes = re.findall(r"\{\d{2}\}", s)
    stripped = re.sub(r"\{\d{2}\}", "", s)
    return len(stripped) + len(codes)


def _pad(s: str, width: int = NOTE_WIDTH) -> str:
    return (s or "")[:width].ljust(width)


def _resolve_state_path(path: str) -> Path:
    """Resolve state file path; prefer shared Docker app_data folder."""
    p = Path(path).expanduser()
    if p.is_file():
        return p
    # Relative paths: try as-is, then under /app, then cwd
    candidates = [
        p,
        Path.cwd() / p,
        Path("/app") / p,
        Path("/app/app_data") / p.name,
        Path("app_data") / p.name,
    ]
    for c in candidates:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return p


def _load_json_file(path: str) -> Optional[Dict[str, Any]]:
    try:
        p = _resolve_state_path(path)
        if not p.is_file():
            return None
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("Could not read state file %s: %s", path, e)
        return None


def _load_json_url(url: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as e:
        logger.warning("Could not fetch state URL %s: %s", url, e)
        return None


def _truthy(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on", "alarm", "active", "triggered")
    return False


def _parse_unifi_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalise UniFi Protect / Network webhook payloads and simple state files.

    Supported shapes (examples):

    Simple state file / intermediary:
      {"alarm": true, "name": "Front door", "severity": "high", "message": "..."}

    UniFi Protect-style (varies by version):
      {"alarm": {...}, "alarm_name": "...", "type": "alarm", "event": "triggered"}
      {"event": "alarm.triggered", "data": {"name": "...", "severity": "..."}}
    """
    data = raw if isinstance(raw, dict) else {}

    # Nested data/event wrappers
    nested = data.get("data") if isinstance(data.get("data"), dict) else {}
    alarm_obj = data.get("alarm") if isinstance(data.get("alarm"), dict) else {}

    # Active?
    active = False
    for key in (
        "alarm",
        "active",
        "triggered",
        "is_alarm",
        "alarm_active",
        "armed",
    ):
        if key in data and not isinstance(data.get(key), dict):
            active = _truthy(data.get(key))
            break
    else:
        # Event strings
        event = str(
            data.get("event")
            or data.get("type")
            or data.get("action")
            or nested.get("event")
            or ""
        ).lower()
        if any(
            x in event
            for x in (
                "alarm.triggered",
                "alarm_triggered",
                "triggered",
                "intrusion",
                "alarm.active",
            )
        ):
            active = True
        elif any(
            x in event
            for x in (
                "alarm.cleared",
                "alarm_cleared",
                "cleared",
                "resolved",
                "alarm.inactive",
            )
        ):
            active = False
        elif alarm_obj:
            active = _truthy(alarm_obj.get("active") or alarm_obj.get("triggered") or True)

    name = (
        data.get("name")
        or data.get("alarm_name")
        or data.get("device")
        or data.get("device_name")
        or nested.get("name")
        or alarm_obj.get("name")
        or data.get("source")
        or "UniFi"
    )
    name = str(name).strip()[:40] or "UniFi"

    severity = str(
        data.get("severity")
        or data.get("priority")
        or nested.get("severity")
        or alarm_obj.get("severity")
        or ("high" if active else "none")
    ).strip().lower()[:12]

    message = str(
        data.get("message")
        or data.get("text")
        or data.get("description")
        or nested.get("message")
        or alarm_obj.get("message")
        or ("ALARM" if active else "CLEAR")
    ).strip()[:80]

    timestamp = str(
        data.get("timestamp")
        or data.get("time")
        or data.get("ts")
        or nested.get("timestamp")
        or ""
    )[:32]

    zone = str(
        data.get("zone")
        or data.get("area")
        or nested.get("zone")
        or alarm_obj.get("zone")
        or ""
    ).strip()[:30]

    return {
        "active": active,
        "name": name,
        "severity": severity,
        "message": message,
        "timestamp": timestamp,
        "zone": zone,
    }


def _format_note(state: Dict[str, Any]) -> Tuple[str, str, str, str, str, str]:
    """
    Note 15×3.

    Alarm:
      {63}{64} ALARM
      FRONT DOOR
      HIGH

    Clear:
      {66}{66} CLEAR
      ALL QUIET
      UNIFI
    """
    active = bool(state.get("active"))
    name = str(state.get("name") or "UniFi").upper()
    severity = str(state.get("severity") or "").upper()
    zone = str(state.get("zone") or "").upper()

    if active:
        c1, c2 = RED, ORANGE
        row1_body = " ALARM"
        row2 = _pad(name[:NOTE_WIDTH])
        row3_src = zone or severity or "ACTIVE"
        row3 = _pad(row3_src[:NOTE_WIDTH])
    else:
        c1, c2 = GREEN, GREEN
        row1_body = " CLEAR"
        row2 = _pad((zone or name or "ALL QUIET")[:NOTE_WIDTH])
        row3 = _pad("UNIFI")

    text_budget = NOTE_WIDTH - 2
    body = row1_body[:text_budget].ljust(text_budget)
    row1 = f"{c1}{c2}{body}"
    while _tile_len(row1) > NOTE_WIDTH and len(body) > 0:
        body = body[:-1]
        row1 = f"{c1}{c2}{body.ljust(text_budget)[:text_budget]}"

    row2 = _pad(row2)
    row3 = _pad(row3)
    block = f"{row1}\n{row2}\n{row3}"
    return block, row1, row2, row3, c1, c2


class UnifyAlarmWebHookPlugin(PluginBase):
    """Display UniFi alarm state from webhook-updated JSON file or URL."""

    @property
    def plugin_id(self) -> str:
        return "unify_alarm_web_hook"

    def validate_config(self, config: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        refresh = config.get("refresh_seconds", 30)
        if not isinstance(refresh, int) or refresh < 10:
            errors.append("refresh_seconds must be an integer >= 10")
        # At least one source recommended (not hard-required so paste JSON works)
        return errors

    def on_config_change(self, old_config: Dict[str, Any], new_config: Dict[str, Any]) -> None:
        try:
            self.clear_cache()
        except Exception:
            pass

    def fetch_data(self) -> PluginResult:
        try:
            state_file = (self.config.get("state_file") or "app_data/unify-alarm.json").strip()
            state_url = (self.config.get("state_url") or "").strip()
            inline = (self.config.get("webhook_json") or "").strip()

            raw: Optional[Dict[str, Any]] = None
            source = "none"

            if state_file:
                raw = _load_json_file(state_file)
                if raw is not None:
                    source = "file"
            if raw is None and state_url:
                raw = _load_json_url(state_url)
                if raw is not None:
                    source = "url"
            if raw is None and inline:
                try:
                    parsed = json.loads(inline)
                    if isinstance(parsed, dict):
                        raw = parsed
                        source = "inline"
                except json.JSONDecodeError:
                    return PluginResult(available=False, error="webhook_json is not valid JSON")

            if raw is None:
                return PluginResult(
                    available=False,
                    error="No alarm state — set state_file, state_url, or webhook_json",
                )

            state = _parse_unifi_payload(raw)
            block, r1, r2, r3, c1, c2 = _format_note(state)

            status = "ALARM" if state["active"] else "CLEAR"
            data = {
                "status": status,
                "is_alarm": "YES" if state["active"] else "NO",
                "is_clear": "NO" if state["active"] else "YES",
                "name": state["name"][:40],
                "zone": state["zone"][:30],
                "severity": state["severity"][:12],
                "message": state["message"][:80],
                "timestamp": state["timestamp"][:32],
                "source": source,
                "color": c1,
                "color2": c2,
                "note_row1": r1,
                "note_row2": r2,
                "note_row3": r3,
                "note_block": block,
                "status_line": f"{status} {state['name']}"[:40],
                "last_updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            }
            return PluginResult(available=True, data=data)
        except Exception as e:
            logger.exception("unify_alarm_web_hook error")
            return PluginResult(available=False, error=str(e)[:120])
