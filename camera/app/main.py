import asyncio
import json
import logging
import os
import signal
import sys

import aiohttp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CONTROLLER_WS_URL = os.getenv("CONTROLLER_WS_URL", "ws://controller:9000/ws")
REGISTRY_URL = os.getenv("REGISTRY_URL", "http://registry:8000")
VIDEO_INPUT = os.getenv("VIDEO_INPUT", "lavfi")  # lavfi | avfoundation (avfoundation only on macOS host)
VIDEO_DEVICE = os.getenv("VIDEO_DEVICE", "Cam Link 4K:")
# Encoder: libx264 | videotoolbox (videotoolbox only on macOS)
ENCODER = os.getenv("ENCODER", "")
RTMP_PORT = os.getenv("RTMP_PORT", "1935")
STREAM_PATH = os.getenv("STREAM_PATH", "livestream")
# Unique stream id this camera reports to the controller (default same as STREAM_PATH)
STREAM_ID = os.getenv("STREAM_ID", STREAM_PATH)

ffmpeg_process: asyncio.subprocess.Process | None = None


async def get_origin() -> dict:
    """Fetch a random origin from registry (hostname). RTMP port defaults to 1935."""
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{REGISTRY_URL}/origins") as resp:
            if resp.status != 200:
                raise RuntimeError(f"Registry returned {resp.status}")
            return await resp.json()


def build_ffmpeg_args(rtmp_url: str) -> list[str]:
    if VIDEO_INPUT == "lavfi":
        # Synthetic test source (no real device)
        input_args = [
            "-re",
            "-f", "lavfi",
            "-i", "testsrc=size=3840x2160:rate=30",
        ]
        encoder = ["-c:v", "libx264", "-preset", "veryfast", "-b:v", "30M", "-maxrate", "30M", "-bufsize", "60M"]
    else:
        # avfoundation: macOS only; use Cam Link or other AVFoundation device.
        input_args = [
            "-probesize", "32", "-analyzeduration", "0",
            "-fflags", "nobuffer", "-flags", "low_delay",
            "-f", "avfoundation",
            "-framerate", "30",
            "-video_size", "3840x2160",
            "-i", VIDEO_DEVICE,
        ]
        use_vt = ENCODER == "videotoolbox" or (ENCODER != "libx264" and sys.platform == "darwin")
        if use_vt:
            encoder = [
                "-c:v", "h264_videotoolbox", "-b:v", "30M",
                "-profile:v", "high", "-level", "5.1", "-realtime", "1",
            ]
        else:
            encoder = ["-c:v", "libx264", "-preset", "veryfast", "-b:v", "30M", "-maxrate", "30M", "-bufsize", "60M"]

    return [
        "ffmpeg",
        *input_args,
        *encoder,
        "-pix_fmt", "yuv420p",
        "-g", "10",
        "-f", "flv",
        "-flvflags", "no_duration_filesize",
        rtmp_url,
    ]


async def start_stream(ws: aiohttp.ClientWebSocketResponse, edge: dict | None = None) -> None:
    global ffmpeg_process
    if ffmpeg_process is not None:
        await ws.send_str(json.dumps({"status": "error", "stream_id": STREAM_ID, "message": "Stream already running"}))
        return
    if not edge or not edge.get("hostname"):
        await ws.send_str(json.dumps({"status": "error", "stream_id": STREAM_ID, "message": "Start stream requires edge (hostname) from controller"}))
        return
    try:
        origin = await get_origin()
    except Exception as e:
        logger.exception("Failed to get origin")
        await ws.send_str(json.dumps({"status": "error", "stream_id": STREAM_ID, "message": str(e)}))
        return
    origin_hostname = origin["hostname"]
    rtmp_port = origin.get("port") or RTMP_PORT
    # Publish path: edge/<edge_host>/<stream_id> so origin forwards to rtmp://edge:1935/live/<stream_id>
    edge_hostname = edge["hostname"]
    publish_path = f"edge/{edge_hostname}/{STREAM_PATH}"
    rtmp_url = f"rtmp://{origin_hostname}:{rtmp_port}/{publish_path}"
    logger.info("Starting FFmpeg to %s (origin will push to edge %s)", rtmp_url, edge_hostname)
    args = build_ffmpeg_args(rtmp_url)
    try:
        ffmpeg_process = await asyncio.create_subprocess_exec(
            *args,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        await ws.send_str(json.dumps({"status": "stream_started", "stream_id": STREAM_ID, "origin": origin_hostname, "edge": edge_hostname, "rtmp_host": origin_hostname, "rtmp_port": rtmp_port}))
    except Exception as e:
        logger.exception("Failed to start FFmpeg")
        await ws.send_str(json.dumps({"status": "error", "stream_id": STREAM_ID, "message": str(e)}))


async def end_stream(ws: aiohttp.ClientWebSocketResponse) -> None:
    global ffmpeg_process
    if ffmpeg_process is None:
        await ws.send_str(json.dumps({"status": "stream_ended", "stream_id": STREAM_ID}))
        return
    try:
        ffmpeg_process.terminate()
        await asyncio.wait_for(ffmpeg_process.wait(), timeout=10.0)
    except asyncio.TimeoutError:
        ffmpeg_process.kill()
        await ffmpeg_process.wait()
    except Exception as e:
        logger.warning("Error stopping FFmpeg: %s", e)
    ffmpeg_process = None
    await ws.send_str(json.dumps({"status": "stream_ended", "stream_id": STREAM_ID}))
    logger.info("Stream ended")


async def run() -> None:
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect(CONTROLLER_WS_URL) as ws:
                    await ws.send_str(json.dumps({"role": "camera", "stream_id": STREAM_ID}))
                    logger.info("Connected to controller as stream_id=%s", STREAM_ID)
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            try:
                                data = json.loads(msg.data)
                                cmd = data.get("command")
                                if cmd == "start_stream":
                                    await start_stream(ws, edge=data.get("edge"))
                                elif cmd == "end_stream":
                                    await end_stream(ws)
                            except json.JSONDecodeError as e:
                                logger.warning("Invalid JSON: %s", e)
                        elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                            break
        except Exception as e:
            logger.warning("Controller connection failed: %s", e)
        await asyncio.sleep(5)


def main() -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run())
    except KeyboardInterrupt:
        if ffmpeg_process:
            ffmpeg_process.send_signal(signal.SIGTERM)
    finally:
        loop.close()


if __name__ == "__main__":
    main()
