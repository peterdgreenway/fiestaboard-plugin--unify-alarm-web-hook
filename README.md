# FiestaBoard plugin: Unify alarm web hook

Vestaboard **Note** (15×3) plugin that shows **Unify/UniFi system alarm** state from a webhook-updated JSON file or URL.

- Package / repo name: `fiestaboard-plugin--unify-alarm-web-hook`
- Plugin id: `unify_alarm_web_hook`
- Author: **peterdgreenway**

## Note layout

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
