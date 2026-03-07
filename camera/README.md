# Camera (local only)

WebSocket client that connects to the **controller** with a unique **stream_id** and runs FFmpeg when it receives start/end stream commands. **Runs on the host only** (not in Docker), e.g. so it can use the Cam Link and VideoToolbox on Mac.

- On connect, sends `{"role": "camera", "stream_id": "<id>"}`. The controller uses this to route viewer commands to this camera.
- On **start_stream**: receives the **edge** (hostname, optional port) from the controller, calls registry `GET /origins`, then starts FFmpeg to `rtmp://{origin_hostname}:1935/edge/{edge_hostname}/{STREAM_PATH}` (e.g. `rtmp://mediamtx:1935/edge/edge2/livestream`). The origin forwards to `rtmp://edge:1935/live/<stream_id>`.
- On **end_stream**: stops the FFmpeg process. Status messages include `stream_id`.

## Run

**One-time setup:** Add service hostnames to your hosts file so the camera (and browser) can resolve `registry`, `mediamtx`, `viewer`, etc. From repo root:

```bash
make hosts-add
```

(This prompts for sudo and appends a marked block to `/etc/hosts`. Use `make hosts-remove` to remove it later.)

From repo root after `make up` (stack in Docker):

```bash
make camera
```

The camera uses the same hostnames as Docker: `registry:8000`, `controller:9000`, and the origin hostname from the registry (e.g. `mediamtx:1935`).

Or from `camera/` with custom env:

```bash
cd camera && uv sync
CONTROLLER_WS_URL=ws://controller:9000/ws REGISTRY_URL=http://registry:8000 \
  VIDEO_INPUT=avfoundation VIDEO_DEVICE="Cam Link 4K:" \
  STREAM_ID=livestream uv run python app/main.py
```

**Env:** `CONTROLLER_WS_URL`, `REGISTRY_URL`, `STREAM_ID`, `VIDEO_INPUT`, `VIDEO_DEVICE`, `ENCODER`, `RTMP_PORT`, `STREAM_PATH`.
