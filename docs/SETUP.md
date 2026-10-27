# Unify alarm web hook — Setup

Shows **Unify/UniFi alarm** state on a Vestaboard **Note** (15×3).

State file lives in the Docker-shared **`app_data`** folder.  
Webhook receiver listens on port **42715**.

## How it works

1. Unify posts an alarm webhook to port **42715**
2. Receiver writes **`app_data/unify-alarm.json`** (shared with the container)
3. Plugin reads that file and updates the Note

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

## Webhook POST URL (Unify)

```text
http://<host-ip>:42715/unify-alarm
```

Example:

```text
http://192.168.1.50:42715/unify-alarm
```

## Receiver (on the host / sidecar)

```bash
python3 examples/webhook_receiver.py --port 42715 --path app_data/unify-alarm.json
```

Ensure `app_data` is the same volume FiestaBoard already mounts.

## Plugin settings

| Setting | Default |
|---------|---------|
| **Alarm state file** | `app_data/unify-alarm.json` |
| **Alarm state URL** | (optional) |
| **Refresh** | 15 seconds |

## Minimal JSON

**Alarm:**
```json
{"alarm": true, "name": "Front door", "zone": "Entrance", "severity": "high"}
```

**Clear:**
```json
{"alarm": false, "name": "System", "message": "cleared"}
```

## Install

```bash
curl -X POST http://localhost:4420/api/plugins/install \
  -H "Content-Type: application/json" \
  -d '{"repository": "https://github.com/peterdgreenway/fiestaboard-plugin--unify-alarm-web-hook"}'
```

Plugin id: `unify_alarm_web_hook`  
Author: **peterdgreenway**
