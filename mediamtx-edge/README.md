# MediaMTX edge (receive forward, serve HLS/WebRTC)

Custom image that registers as an **edge** with the registry, then accepts **RTMP** from the origin on path `live/<stream_id>` and serves HLS/WebRTC. When the edge receives the stream, runOnReady runs `register-stream.sh`, which calls the registry `POST /streams` so the viewer knows playback is ready.

- **EDGE_HOSTNAME** — Hostname to register (e.g. `edge1`).
- **EDGE_PORT** — Optional. Host-mapped HLS port for playback URL (e.g. `18888`).
- **REGISTRY_URL** — Registry base URL (default: `http://registry:8000`).

The origin forwards to `rtmp://edge:1935/live/<stream_id>`; the edge serves `http://edge:port/live/<stream_id>/index.m3u8`. All edges use the same config. Ensure the origin can resolve the edge hostname (e.g. Docker network).
