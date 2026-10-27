# FiestaBoard plugin: UniFi system alarm

Vestaboard **Note** plugin that displays **UniFi alarm** state from a webhook-updated JSON file or URL.

- Red **ALARM** / green **CLEAR**
- Parses common UniFi Protect webhook payloads and simple `{ "alarm": true }` state
- Includes a minimal webhook receiver example

## Note

```
{{unifi_alarm.note_row1}}
{{unifi_alarm.note_row2}}
{{unifi_alarm.note_row3}}
```

## Install

```bash
curl -X POST http://localhost:4420/api/plugins/install \
  -H "Content-Type: application/json" \
  -d '{"repository": "https://github.com/peterdgreenway/fiestaboard-plugin--unifi-alarm"}'
```

Repo: https://github.com/peterdgreenway/fiestaboard-plugin--unifi-alarm

## Licence

MIT
