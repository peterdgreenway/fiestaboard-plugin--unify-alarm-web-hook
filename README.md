# FiestaBoard plugin: Unify alarm web hook

Vestaboard Note plugin for Unify/UniFi system alarms via webhook.

- State file: **`app_data/unify-alarm.json`** (Docker-shared `app_data`)
- Webhook port: **42715**
- Plugin id: `unify_alarm_web_hook`
- Author: **peterdgreenway**

## Webhook URL

```text
http://<host-ip>:42715/unify-alarm
```

## Note

```
{{unify_alarm_web_hook.note_row1}}
{{unify_alarm_web_hook.note_row2}}
{{unify_alarm_web_hook.note_row3}}
```

## Install

```bash
curl -X POST http://localhost:4420/api/plugins/install \
  -H "Content-Type: application/json" \
  -d '{"repository": "https://github.com/peterdgreenway/fiestaboard-plugin--unify-alarm-web-hook"}'
```

Repo: https://github.com/peterdgreenway/fiestaboard-plugin--unify-alarm-web-hook

## Licence

MIT
