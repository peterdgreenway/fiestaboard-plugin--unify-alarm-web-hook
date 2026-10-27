# Unify alarm web hook — Setup

Shows **UniFi alarm state** on a Vestaboard **Note** (15×3) using data produced by a **Unify alarm web hook webhook**.

## How it works

1. UniFi Protect / Network fires an **alarm webhook** (HTTP POST JSON)
2. A small receiver writes `/data/unify-alarm.json` (sample included)
3. This plugin reads that file (or a URL) and updates the Note

```
{63}{64} ALARM          {66}{66} CLEAR
FRONT DOOR              ALL QUIET
HIGH                    UNIFI
```

## Note page

```
{{unify_alarm_web_hook.note_row1}}
{{unify_alarm_web_hook.note_row2}}
{{unify_alarm_web_hook.note_row3}}
```

## Settings

| Setting | Default | Purpose |
|---------|---------|---------|
| **Alarm state file path** | `/data/unify-alarm.json` | JSON written by the webhook receiver |
| **Alarm state URL** | (empty) | Optional HTTP JSON endpoint |
| **Test / paste webhook JSON** | (empty) | Inline JSON for testing |
| **Refresh** | 15 s | How often to re-read state |

## Webhook receiver (example)

```bash
python3 examples/webhook_receiver.py --port 8787 --path /data/unify-alarm.json
```

In **UniFi** (Protect → Settings → Webhooks / Alarm Manager, or Network alerts):

- URL: `http://<fiestaboard-host>:8787/unify-alarm`
- Method: POST
- Body: JSON (UniFi default payload is fine)

### Minimal JSON state

**Alarm on:**
```json
{"alarm": true, "name": "Front door", "zone": "Entrance", "severity": "high"}
```

**Alarm clear:**
```json
{"alarm": false, "name": "System", "message": "cleared"}
```

## Variables

| Variable | Example |
|----------|---------|
| `status` | ALARM / CLEAR |
| `is_alarm` | YES / NO |
| `name` | Front door |
| `zone` | Entrance |
| `severity` | high |
| `message` | Door sensor alarm |
| `color` / `color2` | `{63}` red / `{66}` green |

## Install

```bash
curl -X POST http://localhost:4420/api/plugins/install \
  -H "Content-Type: application/json" \
  -d '{"repository": "https://github.com/peterdgreenway/fiestaboard-plugin--unify-alarm"}'
```

Plugin id: `unify_alarm_web_hook`  
Author: **peterdgreenway**
