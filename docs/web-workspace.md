# Local web workspace

Run `bash scripts/run_web.sh` and open http://127.0.0.1:18080/.
The workspace uses the existing protected API through a same-origin ASGI mount.
API keys are entered manually and held only in JavaScript memory until disconnect
or page navigation. No localStorage, cookies, sessionStorage or embedded keys.
Use a separate terminal to copy the local demo key to the clipboard. Clear the
clipboard after pasting. Keep the service on loopback; no TLS or production SSO.
Search Lab runs one mode at a time. Source listing is administrator-only.
System Health uses the existing public readiness and liveness endpoints.
A model-supported answer is not a guarantee of correctness.
