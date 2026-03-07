# MediaMTX origin (push to edge)

Custom image that registers as an **origin** with the registry, then accepts RTMP publish on path `edge/<edge-host>/<stream-id>`. Uses **runOnReady** + ffmpeg to push the stream to `rtmp://<edge>:1935/live/<stream-id>` (MediaMTX has no built-in `forward` in this version).

- **REGISTRY_ORIGIN_HOSTNAME** — Hostname to register (e.g. `mediamtx`, `mediamtx2`).
- **REGISTRY_URL** — Registry base URL (default: `http://registry:8000`).

Example: camera publishes to `rtmp://origin:1935/edge/edge2/livestream`; origin forwards to `rtmp://edge2:1935/live/livestream`. Ensure the origin can resolve edge hostnames (e.g. Docker network).
