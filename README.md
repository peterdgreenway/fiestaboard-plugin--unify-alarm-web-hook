# UniFi Protect Webhook Plugin

Receive UniFi Protect Alarm Manager webhooks and display the alarm on your Vestaboard (Note or Flagship) via FiestaBoard.

**→ [Setup Guide](./docs/SETUP.md)**

**→ [FiestaBoard core authentication compatibility fix](./docs/FIESTABOARD_CORE_AUTH_FIX.md)**

## Overview

When an alarm fires in UniFi Protect, Alarm Manager sends an HTTP **POST** webhook to FiestaBoard. The plugin parses the Protect payload, stores the latest alarm as template variables, and fires a high-priority trigger so the board can show the alarm without waiting for the next polling cycle.

## Template Variables

| Variable | Description | Example |
| --- | --- | --- |
| `unify_alarm_web_hook.alarm_name` | Alarm name from Protect | Motion at Front Door |
| `unify_alarm_web_hook.trigger_key` | Trigger key (e.g. motion) | motion |
| `unify_alarm_web_hook.device` | Device MAC / ID | 74ACB99F4E24 |
| `unify_alarm_web_hook.source` | Condition source | motion |
| `unify_alarm_web_hook.timestamp` | Alarm time (UTC; retained for compatibility) | 2024-08-01 12:59:53 UTC |
| `unify_alarm_web_hook.date` | Alarm date in the NAS local timezone | 13-Dec-26 |
| `unify_alarm_web_hook.time` | Alarm time in the NAS local timezone, 24-hour clock | 10:38 |
| `unify_alarm_web_hook.message` | Formatted message (from template) | ALARM: MOTION AT FRONT DOOR |
| `unify_alarm_web_hook.short_message` | Uppercase, word-aware abbreviation of the formatted message; never more than 30 characters | MOTION AT FRONT DOOR… |
| `unify_alarm_web_hook.unify_alarm_line_1` | First Vestaboard display line; maximum 15 characters | DAISY IN THE |
| `unify_alarm_web_hook.unify_alarm_line_2` | Second Vestaboard display line; maximum 15 characters | DRIVE |
| `unify_alarm_web_hook.last_received` | When FiestaBoard received it | 2024-08-01 12:59:54 UTC |\n| `unify_alarm_web_hook.recent_event_1` … `recent_event_5` | Five newest persistent history entries, newest first; each includes timestamp, outcome and alarm name | `Sun, 13-Dec-2026 at 10:29.08 | SUBMITTED | DAISY IN THE DRIVE` |

## Example Templates

### Note (15×3)

```
{63}  ALARM
{{unify_alarm_web_hook.alarm_name}}
{{unify_alarm_web_hook.device}}
```

### Flagship (22×6)

```
{63}  UNIFI PROTECT ALARM
                      
{{unify_alarm_web_hook.message}}
Device: {{unify_alarm_web_hook.device}}
{{unify_alarm_web_hook.date}}
{{unify_alarm_web_hook.time}}
```

The date and time variables contain only their formatted values, with no `Date:` or `Time:` labels. They use UK local time (Europe/London), including daylight-saving changes. Each value is intended to be placed on its own Vestaboard row.

The two line variables `{{unify_alarm_web_hook.unify_alarm_line_1}}` and `{{unify_alarm_web_hook.unify_alarm_line_2}}` split the alarm text into two separate rows, each no longer than 15 characters. For example, `DAISY IN THE DRIVE` becomes `DAISY IN THE` / `DRIVE`. The split prefers complete words; if the remaining text cannot fit, it is abbreviated with an ellipsis.

`short_message` is a separate template value for layouts with more room than the live 15-character Note trigger. A leading `ALARM:` label is removed because the context already makes this an alarm; the remaining text is converted to uppercase, uses the longest complete-word summary that fits within 30 characters, making as much use of the available space as possible. It ends with an ellipsis when shortened; a word is split only when no complete word can fit. The existing `message` value and live trigger remain limited to 15 characters.

## Alarm history

Every trigger submission is recorded independently in the mounted Application Logs directory:

```
/application_logs/Unify Webhook Alarms/Logs/YYYY/Month/YYYY-MMM-DD, Unify Webhook Alarm History Log For Weekday.log
```

On the NAS, this is:

```
/volume1/docker/Application Logs/Unify Webhook Alarms/Logs/YYYY/Month/
```

New entries are written only to this location. The plugin continues to read the previous `/app/data/Unify Webhook Alarm/Logs/` location so existing history remains available; old files are not moved or deleted. Each JSON record includes the plugin version read dynamically from `manifest.json`. The read-only template attributes `plugin_version` and `plugin_release_date` expose the installed release metadata.

Each entry begins with a local-time timestamp in this format:

```
Sun, 13-Dec-2026 at 10:29.08
```

The record includes the alarm name, trigger, device, source, event date/time, message, and whether FiestaBoard accepted the trigger submission. Failed trigger submissions are recorded as failures. The year and month folders are created automatically when needed. A new weekday-named file is used each UK-local calendar day. The Application Logs directory is mounted persistently by FiestaBoard and survives container restarts.

The five recent-event values are read from the daily history files on disk whenever FiestaBoard requests plugin data. They are available newest first as `{{unify_alarm_web_hook.recent_event_1}}`, `{{unify_alarm_web_hook.recent_event_2}}`, `{{unify_alarm_web_hook.recent_event_3}}`, `{{unify_alarm_web_hook.recent_event_4}}`, and `{{unify_alarm_web_hook.recent_event_5}}`; unused entries are empty. They are read-only data values, not controls in the plugin settings form.\n\n## Configuration

| Setting | Type | Default | Description |
| --- | --- | --- | --- |
| `secret_token` | string | (empty) | Shared secret. When set, requests must send it as `X-Webhook-Token` (or `X-Unifi-Token` / `Authorization: Bearer …`). Generate with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`. Leave empty only on a private LAN. |
| `default_duration_seconds` | integer | 120 | How long the triggered page stays on the board |
| `priority` | enum | urgent | `normal`, `high`, or `urgent` |
| `message_template` | string | `ALARM: {name}` | Placeholders: `{name}`, `{key}`, `{device}`, `{source}` |

## Features

- Parses UniFi Protect Alarm Manager JSON delivered by HTTP POST
- Shared-secret token authentication (`X-Webhook-Token` header; constant-time comparison)
- Immediate trigger (no polling delay)
- Latest alarm available as template variables for scheduled pages
- Works with Vestaboard Note and Flagship

## Webhook Endpoint

The plugin receives webhook requests at:

```
POST /api/plugins/unify_alarm_web_hook/receive
```

Use the hostname or IP address and port on which your FiestaBoard instance is reachable. For example, a FiestaBoard installation listening on port `42715` would use:

```
http://YOUR_FIESTABOARD_HOST:42715/api/plugins/unify_alarm_web_hook/receive
```

The port is installation-specific; `42715` is an example for one deployment, not a universal FiestaBoard default. Configure UniFi Protect → Alarm Manager → Action → Webhook → Custom Webhook to send **POST** requests to the full URL. Configure the shared-secret header as described in the [setup guide](./docs/SETUP.md).

## Payload Reference

Example UniFi Protect payload:

```json
{
  "alarm": {
    "name": "test post",
    "sources": [],
    "conditions": [
      {
        "condition": {
          "type": "is",
          "source": "motion"
        }
      }
    ],
    "triggers": [
      {
        "key": "motion",
        "device": "74ACB99F4E24"
      }
    ]
  },
  "timestamp": 1722526793954
}
```

## Architecture

- Inherits from `PluginBase`
- Implements `receive_payload` + `fire_trigger` (push pattern)
- Keeps the latest alarm in memory for `fetch_data()`
- No external API keys required
