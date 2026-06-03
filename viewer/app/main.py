import asyncio
import json
import logging
import os
from pathlib import Path

import httpx
from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import websockets

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CONTROLLER_WS_URL = os.getenv("CONTROLLER_WS_URL", "ws://controller:9000/ws")
REGISTRY_URL = os.getenv("REGISTRY_URL", "http://registry:8000").rstrip("/")

# WebSocket connection to controller (viewer role)
controller_ws = None
controller_ws_lock = asyncio.Lock()


async def controller_client() -> None:
    global controller_ws
    while True:
        try:
            async with websockets.connect(CONTROLLER_WS_URL) as ws:
                await ws.send(json.dumps({"role": "viewer"}))
                controller_ws = ws
                logger.info("Connected to controller")
                async for msg in ws:
                    try:
                        data = json.loads(msg)
                        logger.info("From controller: %s", data)
                    except json.JSONDecodeError:
                        pass
        except Exception as e:
            logger.warning("Controller connection failed: %s", e)
            controller_ws = None
        await asyncio.sleep(5)


async def send_command(command: str, stream_id: str) -> None:
    async with controller_ws_lock:
        if controller_ws is None:
            raise HTTPException(status_code=503, detail="Not connected to controller")
        await controller_ws.send(json.dumps({"command": command, "stream_id": stream_id}))


async def send_command_with_edge(command: str, stream_id: str, edge: dict) -> None:
    async with controller_ws_lock:
        if controller_ws is None:
            raise HTTPException(status_code=503, detail="Not connected to controller")
        await controller_ws.send(json.dumps({"command": command, "stream_id": stream_id, "edge": edge}))


_NO_CACHE = {"Cache-Control": "no-store, must-revalidate"}


def create_app(static_dir: str) -> FastAPI:
    app = FastAPI(title="Viewer")

    static_path = Path(static_dir)
    if static_path.exists():
        app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

    def _html(path: Path) -> FileResponse:
        return FileResponse(str(path), headers=_NO_CACHE)

    @app.on_event("startup")
    async def startup():
        asyncio.create_task(controller_client())

    @app.get("/")
    async def index():
        dashboard = static_path / "dashboard.html"
        if dashboard.exists():
            return _html(dashboard)
        return _html(static_path / "index.html")

    @app.get("/index.html")
    async def index_html():
        return _html(static_path / "index.html")

    @app.get("/hls")
    async def hls_page():
        return _html(static_path / "index.html")

    @app.get("/webrtc")
    async def webrtc_page():
        return _html(static_path / "webrtc.html")

    @app.post("/api/start-stream")
    async def api_start_stream(body: dict = Body(...)):
        """Start stream; body must include stream_id and edge (hostname, optional port)."""
        stream_id = body.get("stream_id", "livestream")
        edge = body.get("edge")
        if not edge or not edge.get("hostname"):
            raise HTTPException(status_code=400, detail="edge.hostname required")
        try:
            await send_command_with_edge("start_stream", stream_id, edge)
            return {"status": "ok", "stream_id": stream_id}
        except HTTPException:
            raise

    @app.post("/api/end-stream")
    async def api_end_stream(stream_id: str = "livestream"):
        try:
            await send_command("end_stream", stream_id)
        except HTTPException:
            raise
        async with httpx.AsyncClient() as client:
            await client.delete(f"{REGISTRY_URL}/streams/{stream_id}")
        return {"status": "ok", "stream_id": stream_id}

    @app.get("/api/edge")
    async def api_edge():
        """Return a random edge (hostname, optional port) from registry."""
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{REGISTRY_URL}/edges")
            if r.status_code == 404:
                raise HTTPException(status_code=404, detail="No edge registered")
            r.raise_for_status()
            return r.json()

    @app.get("/api/stream/{stream_id}")
    async def api_stream(stream_id: str):
        """Return edge that has this stream (hostname, optional port). 404 if not ready."""
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{REGISTRY_URL}/streams/{stream_id}")
            if r.status_code == 404:
                raise HTTPException(status_code=404, detail="Stream not found or not ready")
            r.raise_for_status()
            return r.json()

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


# Static files and pages live in viewer root (same dir as app/)
BASE_DIR = Path(__file__).resolve().parent.parent
app = create_app(str(BASE_DIR))
