# FiestaBoard Core Authentication Compatibility Fix

## Purpose

This document records a deployment-specific compatibility fix for UniFi Protect webhook delivery when FiestaBoard's global session authentication is enabled.

The UniFi Protect plugin has its own shared-secret validation. However, FiestaBoard's global authentication middleware can reject the incoming webhook before the request reaches the plugin. In that situation, a valid webhook request may receive HTTP 401 because it does not carry a FiestaBoard browser session cookie.

## Root cause

The FiestaBoard application registers its authentication middleware with an additional public-path list. The original registration allowed the panel path but did not include the UniFi Protect plugin's receive route.

As a result, the global middleware applied browser-session authentication to the webhook request before the plugin could validate its configured webhook secret.

This is distinct from a plugin-level authentication failure. A request rejected by the plugin's own secret check is a separate failure and should not be bypassed.

## Minimal source change

File in the FiestaBoard application image:

`/app/src/api_server.py`

Original registration:

```python
app.add_middleware(AuthMiddleware, extra_public_paths=("/panel/",))
```

Corrected registration:

```python
app.add_middleware(
    AuthMiddleware,
    extra_public_paths=("/panel/", "/plugins/unify_alarm_web_hook/receive")
)
```

The deployed patch was intentionally limited to adding the UniFi Protect receive route to the middleware's extra public paths. It did **not** disable global FiestaBoard authentication.

> Keep the path identical to the working deployment. The plugin's own shared-secret check remains responsible for authenticating webhook senders.

## Security behaviour after the change

- FiestaBoard global authentication remains enabled.
- Only the UniFi Protect webhook receive route is added to the middleware's extra public paths.
- The plugin's `secret_token` validation remains enabled and unchanged.
- The plugin accepts its configured secret through the supported request headers: `X-Webhook-Token`, `X-Unifi-Token`, or `Authorization: Bearer …`.
- Do not make the plugin secret empty as a workaround. Do not disable global authentication.

## Deployment record

The working deployment was built as a derived FiestaBoard Docker image from the previously deployed FiestaBoard image, replacing only `/app/src/api_server.py` with the patched source.

The deployment retained the existing container's application data mounts, environment configuration, published port, bridge network, restart policy, health check, and security settings. The previous container and image were retained as rollback assets.

The replacement container passed its Docker health check. A live UniFi Protect test alarm was then triggered and confirmed to:
1. Reach FiestaBoard successfully.
2. Pass through the global authentication middleware.
3. Be processed by the UniFi Protect plugin.
4. Appear on the Vestaboard.
5. Be written to the plugin's application log.

No credential values, webhook tokens, Fernet keys, private configuration, host addresses, or user-specific network details are included in this repository record.

## Future FiestaBoard updates

This is a patch to FiestaBoard core application code, not a change to the plugin source itself. An upstream FiestaBoard image update may replace the patched `api_server.py` and reintroduce the original behaviour.

Before deploying a future FiestaBoard image:

1. Check whether upstream has changed the authentication middleware registration or public-path handling.
2. Confirm that the UniFi Protect receive route is still exempted from browser-session authentication.
3. Preserve the plugin's own shared-secret validation.
4. Build and test a derived image if the upstream change has not incorporated an equivalent fix.
5. Verify with a real UniFi Protect test alarm and confirm both the Vestaboard display and application log entry.

Do not assume that a successful container health check alone proves webhook authentication is working.

## Rollback

If a future patched deployment fails, restore the previously working FiestaBoard container and image using the deployment's retained rollback assets. Keep the original application data and configuration mounts intact. Do not remove rollback assets until the replacement has been verified with a live webhook test.

## Scope and upstream status

This record describes the tested local deployment fix. It does not claim that the change has been accepted into or released by the upstream FiestaBoard project. Check upstream source before each update to determine whether an equivalent change has since been included.
