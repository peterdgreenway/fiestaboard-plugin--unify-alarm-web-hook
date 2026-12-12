# UniFi Protect Webhook Plugin

Receive UniFi Protect Alarm Manager webhooks and display the alarm on your Vestaboard (Note or Flagship) via FiestaBoard.

**→ [Setup Guide](./docs/SETUP.md)**

## Overview

When an alarm fires in UniFi Protect, Alarm Manager sends an HTTP **POST** webhook to FiestaBoard. The plugin parses the Protect payload, stores the latest alarm as template variables, and fires a high-priority trigger so the board can show the alarm without waiting for the next polling cycle.

## Template Variables

| Variable | Description | Example |
| --- | --- | --- |
| `unify_alarm_web_hook.alarm_name` | Alarm name from Protect | Motion at Front Door |
| `unify_alarm_web_hook.trigger_key` | Trigger key (e.g. motion) | motion |
| `unify_alarm_web_hook.device` | Device MAC / ID | 74ACB99F4E24 |
| `unify_alarm_web_hook.source` | Condition source | motion |
| `unify_alarm_web_hook.timestamp` | Alarm time (UTC) | 2024-08-01 12:59:53 UTC |
| `unify_alarm_web_hook.message` | Formatted message (from template) | ALARM: MOTION AT FRONT DOOR |
| `unify_alarm_web_hook.last_received` | When FiestaBoard received it | 2024-08-01 12:59:54 UTC |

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
                      
{{unify_alarm_web_hook.timestamp}}
```

## Configuration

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
