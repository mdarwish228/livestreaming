# MediaMTX + registry registration

Custom image that registers this MediaMTX instance as an **origin** with the registry API before starting the server.

- **REGISTRY_ORIGIN_HOSTNAME** — Hostname to register (e.g. `mediamtx`, `mediamtx2`).
- **REGISTRY_ORIGIN_PORT** — Optional. RTMP port for this origin (e.g. `1935`, `1936`). Camera uses this to build `rtmp://hostname:port/...`.
- **REGISTRY_URL** — Registry base URL (default: `http://registry:8000`).

If `REGISTRY_ORIGIN_HOSTNAME` is unset, registration is skipped.

**Example: 3 origins** — Run 3 MediaMTX containers with hostnames and ports; register each with `hostname=mediamtx` / `mediamtx2` / `mediamtx3`, `port=1935`/`1936`/`1937`. Camera gets a random origin and connects to `rtmp://<hostname>:<port>/livestream`.

Ensure the camera and all services can resolve the origin hostnames (e.g. via `/etc/hosts` or Docker network).
