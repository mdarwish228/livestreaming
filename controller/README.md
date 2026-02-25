# Controller

WebSocket server that connects **viewer** and **camera** clients. Supports multiple cameras by **stream_id**.

- **WS /ws** — First message: viewer sends `{"role": "viewer"}`; camera sends `{"role": "camera", "stream_id": "<id>"}`. Controller keeps one viewer and a map of stream_id → camera.
- Viewer sends `{"command": "start_stream", "stream_id": "<id>"}` or `{"command": "end_stream", "stream_id": "<id>"}`; controller forwards to the camera registered for that stream_id. If no camera for that stream_id, viewer gets an error.
- Camera status messages are forwarded to the viewer with `stream_id` included.

Port: 9000
