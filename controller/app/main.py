import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Multiple viewers; multiple cameras (stream_id -> WebSocket, one camera per stream_id)
viewers: set[WebSocket] = set()
cameras: dict[str, WebSocket] = {}
# stream_id -> viewer who last sent start_stream/end_stream for that stream (gets status for it)
pending_response: dict[str, WebSocket] = {}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    global viewers, cameras, pending_response
    viewers.clear()
    cameras.clear()
    pending_response.clear()


app = FastAPI(title="Controller", lifespan=lifespan)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    global viewers, cameras, pending_response
    role = None
    stream_id: str | None = None
    try:
        raw = await websocket.receive_text()
        msg = json.loads(raw)
        role = msg.get("role")
        if role == "viewer":
            viewers.add(websocket)
            logger.info("Viewer connected (total viewers: %d)", len(viewers))
        elif role == "camera":
            stream_id = msg.get("stream_id")
            if not stream_id:
                await websocket.send_json({"error": "Camera must send {\"role\": \"camera\", \"stream_id\": \"<id>\"}"})
                await websocket.close()
                return
            if stream_id in cameras:
                await cameras[stream_id].close()
            cameras[stream_id] = websocket
            logger.info("Camera connected for stream_id=%s (total cameras: %d)", stream_id, len(cameras))
        else:
            await websocket.send_json({"error": "Unknown role; send {\"role\": \"viewer\"} or {\"role\": \"camera\", \"stream_id\": \"<id>\"}"})
            await websocket.close()
            return

        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)

            if role == "viewer":
                cmd = msg.get("command")
                sid = msg.get("stream_id")
                if cmd in ("start_stream", "end_stream") and sid:
                    pending_response[sid] = websocket  # route this stream's status back to this viewer
                    cam = cameras.get(sid)
                    if cam:
                        try:
                            fwd = {"command": cmd}
                            if cmd == "start_stream" and "edge" in msg:
                                fwd["edge"] = msg["edge"]
                            await cam.send_json(fwd)
                            logger.info("Forwarded %s to camera stream_id=%s", cmd, sid)
                        except Exception:
                            await websocket.send_json({"status": "error", "message": f"Camera for stream_id={sid!r} disconnected"})
                    else:
                        await websocket.send_json({"status": "error", "message": f"No camera connected for stream_id={sid!r}"})
                else:
                    if not sid:
                        await websocket.send_json({"status": "error", "message": "Missing stream_id"})
                    else:
                        await websocket.send_json({"status": "error", "message": "Unknown command or stream_id"})
            elif role == "camera" and stream_id:
                out = dict(msg)
                out.setdefault("stream_id", stream_id)
                target = pending_response.get(stream_id)
                if target and target in viewers:
                    try:
                        await target.send_json(out)
                        logger.info("Forwarded status to initiating viewer: %s", out.get("status", out))
                    except Exception:
                        viewers.discard(target)
                        pending_response.pop(stream_id, None)
    except WebSocketDisconnect:
        pass
    except json.JSONDecodeError as e:
        logger.warning("Invalid JSON: %s", e)
    finally:
        if role == "viewer":
            viewers.discard(websocket)
            for sid, ws in list(pending_response.items()):
                if ws == websocket:
                    del pending_response[sid]
            logger.info("Viewer disconnected (remaining: %d)", len(viewers))
        elif role == "camera" and stream_id and stream_id in cameras and cameras[stream_id] == websocket:
            del cameras[stream_id]
            logger.info("Camera disconnected for stream_id=%s (remaining: %d)", stream_id, len(cameras))


@app.get("/health")
async def health():
    return {"status": "ok"}
