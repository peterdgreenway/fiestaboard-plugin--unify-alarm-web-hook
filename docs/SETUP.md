# UniFi Protect Webhook – Setup Guide

## 1. Install the plugin

Install the repository through the FiestaBoard plugin manager / Plugins page, using this repository URL:

```
https://github.com/peterdgreenway/fiestaboard-plugin--unify-alarm-web-hook
```

The repository name is **fiestaboard-plugin--unify-alarm-web-hook** (including the double hyphen). Do not use the older repository name.

After installation, confirm that **UniFi Protect Webhook** appears in the Plugins page and enable it. If FiestaBoard reports an installation or loading error, resolve that error before configuring UniFi Protect.

## 2. Generate a secret token

Generate a long, random string that only FiestaBoard and UniFi Protect know.

**Option A – terminal (recommended)**

```bash
# 32 random bytes as URL-safe text (~43 characters)
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# Or with OpenSSL
openssl rand -base64 32
```

**Option B – password manager**

Create a random password of at least 32 characters.

Copy the token somewhere safe. You will enter it in **two** places: FiestaBoard and UniFi Protect.

Do not use an example token from documentation.

## 3. Configure the plugin in FiestaBoard

1. Open FiestaBoard → **Plugins**.
2. Find and enable **UniFi Protect Webhook**.
3. Open its settings.
4. Paste the token into **Webhook Secret Token**.
5. Set **Default display duration** (for example, `120` seconds) and **Priority** (typically `urgent` for alarms).
6. Optionally edit **Message template** using `{name}`, `{key}`, `{device}`, and `{source}`.
7. Save the settings.

When a secret token is configured, a request without the matching token is rejected by the plugin with **HTTP 403**.

## 4. Configure UniFi Protect

1. Open UniFi Protect → **Alarm Manager** and edit or create an alarm.
2. Under **Action**, choose **Webhook** → **Custom Webhook**.
3. Configure the webhook as follows:

| Field | Value |
| --- | --- |
| **Delivery URL** | `http://YOUR_FIESTABOARD_HOST:YOUR_FIESTABOARD_PORT/api/plugins/unify_alarm_web_hook/receive` |
| **Delivery method** | **POST** |
| **Authentication** | **None** (the shared secret is sent as a custom header) |
| **Default Content** | Selected |
| **Use Thumbnails** | Off |

Replace `YOUR_FIESTABOARD_HOST` and `YOUR_FIESTABOARD_PORT` with the hostname/IP address and port used to access your FiestaBoard installation. For example, if FiestaBoard is reachable at `THE-MATRIX-AI:42715`, the URL is:

```
http://THE-MATRIX-AI:42715/api/plugins/unify_alarm_web_hook/receive
```

The port is specific to your installation; `42715` is the port used by the example deployment above, not a universal default.

4. Add a custom header:

| Header name | Header value |
| --- | --- |
| `X-Webhook-Token` | The exact same secret token configured in FiestaBoard |

5. Save the alarm.

The plugin also accepts the token in either of these headers:

- `X-Unifi-Token: YOUR_SECRET_TOKEN`
- `Authorization: Bearer YOUR_SECRET_TOKEN`

Use one authentication header, not multiple. Do not put the secret in the URL.

## 5. Test the webhook

Run this from a machine that can reach FiestaBoard. Replace the host, port and token with your own values.

```bash
curl -i -X POST "http://YOUR_FIESTABOARD_HOST:YOUR_FIESTABOARD_PORT/api/plugins/unify_alarm_web_hook/receive" \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Token: YOUR_SECRET_TOKEN" \
  -d '{
    "alarm": {
      "name": "Test Motion",
      "conditions": [{"condition": {"type": "is", "source": "motion"}}],
      "triggers": [{"key": "motion", "device": "AABBCCDDEEFF"}]
    },
    "timestamp": 1722526793954
  }'
```

Interpret the response:

- **HTTP 200 / success** – the request was accepted; check that the alarm trigger appears on the board.
- **HTTP 403** – the plugin received the request but its shared-secret token is missing or does not match.
- **HTTP 404** – check that the plugin is installed and enabled, and that the URL ends exactly in `/receive`.
- **HTTP 400** – the request body is not valid JSON.

A FiestaBoard global authentication response such as **HTTP 401 Not authenticated** is different from the plugin's own token rejection. It means the request was stopped by FiestaBoard's session-authentication layer before the plugin handled it.

## Alarm date/time and independent history

The plugin exposes two additional template variables for the time of the alarm, converted from UniFi's event timestamp into UK local time (Europe/London), including daylight-saving changes:

- `{{unify_alarm_web_hook.date}}` — `DD-MMM-YY`, for example `13-Dec-26`
- `{{unify_alarm_web_hook.time}}` — 24-hour `HH:MM`, for example `10:38`

The existing `timestamp` variable remains in its original UTC format for compatibility.

The plugin also exposes two 15-character display-line variables:

- `{{unify_alarm_web_hook.unify_alarm_line_1}}` — first line
- `{{unify_alarm_web_hook.unify_alarm_line_2}}` — second line

The lines prefer complete words. For example, `DAISY IN THE DRIVE` becomes `DAISY IN THE` on line 1 and `DRIVE` on line 2. If the text exceeds the two-line capacity, the second line is abbreviated with an ellipsis. Each variable is limited to 15 characters.

The plugin also exposes `{{unify_alarm_web_hook.short_message}}`, an uppercase, word-aware abbreviation of the formatted alarm message. Any leading `ALARM:` label is removed because the context already makes the message an alarm. It uses the longest complete-word summary that fits within 30 characters, making as much use of the available space as possible. It ends with an ellipsis when shortened; a word is split only when no complete word can fit. It is **never longer than 30 characters**. The existing `{{unify_alarm_web_hook.message}}` and the immediate Vestaboard trigger remain limited to 15 characters for Note compatibility.

The plugin also appends an independent alarm history to:

```
/app/data/Unify Webhook Alarm/YYYY/Logs/YYYY-MMM-DD, Unify Webhook Alarm History Log For Today.log
```

Each entry starts with a UK local-time timestamp formatted exactly as `Sun, 13-Dec-2026 at 10:29.08`, followed by the alarm name, trigger, device, source, event date/time, message, and trigger-submission outcome. The year and `Logs` folders are created automatically when needed. A separate file is opened for each UK-local calendar day, using the filename format `YYYY-MMM-DD, Unify Webhook Alarm History Log For Today.log` (for example, `2026-Dec-13, Unify Webhook Alarm History Log For Today.log`). The file is stored in FiestaBoard's persistent data mount, so it survives container restarts.

The date and time template variables contain only their formatted values (`13-Dec-26` and `10:38`), without `Date:` or `Time:` labels. Place each value on its own Vestaboard row.

The five newest history records are also available in plugin data, newest first, through these read-only template variables:\n\n- `{{unify_alarm_web_hook.recent_event_1}}` — newest event\n- `{{unify_alarm_web_hook.recent_event_2}}` — second newest event\n- `{{unify_alarm_web_hook.recent_event_3}}` — third newest event\n- `{{unify_alarm_web_hook.recent_event_4}}` — fourth newest event\n- `{{unify_alarm_web_hook.recent_event_5}}` — fifth newest event\n\nEach value contains the log timestamp, outcome (`SUBMITTED` or `FAILED`), and alarm name. The values are read from the persistent daily log files when FiestaBoard requests plugin data, so they survive container restarts. Empty values are returned when fewer than five records exist. These are plugin data/template variables; they do not appear as a live list inside the generated plugin settings form.\n\n## Network and security notes

- UniFi Protect (UniFi OS / NVR) must be able to reach FiestaBoard on the configured host and port.
- Prefer a private LAN URL. If the endpoint is reachable from the internet, always configure a strong shared-secret token and restrict network access where possible.
- Leaving **Webhook Secret Token** empty disables the plugin's own token check. Only do this on a suitably restricted private network.
- Keep the token private. Do not paste it into public issues, screenshots, or repository files.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| HTTP 401 | FiestaBoard global session authentication blocked the request before it reached the plugin. |
| HTTP 403 | Plugin shared-secret token is missing, incorrect, or contains extra whitespace. |
| HTTP 404 | Plugin is not installed/enabled, or the endpoint path is incorrect. Confirm the final path is `/receive`. |
| HTTP 400 | Request body is not valid JSON; send an HTTP POST with JSON content. |
| Board never changes | Check that the plugin is enabled, a trigger page is configured, priority is appropriate, and display duration has not expired. |
| Empty alarm name | Set a clear alarm name in UniFi Protect Alarm Manager. |
