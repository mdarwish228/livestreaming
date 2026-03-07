# Livestream

A local development stack for low-latency live video: **origins** ingest RTMP and **push** the stream to an **edge**; **edges** receive the push and serve HLS/WebRTC to viewers. A **registry** tracks edges and which edge has which stream. The **viewer** dashboard gets an edge, tells the **controller** (which forwards to the **camera**), and the camera publishes to an origin using a path that encodes the target edge so the origin pushes to that edge. Playback is from the edge at `http://edge:port/live/<stream_id>/`.



## Media servers and protocols

### What is a media server?

A **media server** is software that sits between video sources (cameras, encoders, apps) and viewers. It receives incoming streams (**ingest**), optionally transcodes or repackages them, and delivers them to players using one or more **delivery** protocols. It can also record, offer multiple qualities (ABR), and fan out one stream to many viewers. In short: it decouples “who is publishing” from “who is watching” and “how they watch.”

### Protocols in this project

| Role | Protocol | Purpose |
|------|----------|--------|
| **Ingest** | **RTMP** | Camera/FFmpeg pushes a single stream to the origin over TCP (port 1935). Mature, widely supported by encoders and tools. |
| **Ingest** | **SRT** | Secure Reliable Transport over UDP; low latency and good for unreliable networks. MediaMTX can accept SRT as well as RTMP. |
| **Delivery** | **HLS** | HTTP Live Streaming: playlists (`.m3u8`) and segments over HTTP. Works in all major browsers. |
| **Delivery** | **LL-HLS** | Low-Latency HLS: HLS with shorter segments and parts for reduced delay. |
| **Delivery** | **WebRTC** | Edge can also deliver via WebRTC for sub-second latency. UDP-based, good for real-time interaction

Media servers often support other ingest options (e.g. RTSP) and other delivery options (e.g. DASH). Here we use **RTMP for ingest** and **LL-HLS and WebRTC for delivery** so the camera sends one stream and viewers get browser-friendly HLS or WebRTC.

### Why use a media server?

- **Protocol translation**: Cameras and encoders typically output RTMP or similar; browsers don’t play RTMP natively. The server accepts RTMP and serves HLS/WebRTC so the same feed works in a browser.
- **One-to-many**: One publisher can serve many viewers. The server receives one stream and fans it out; the camera doesn’t need a separate connection per viewer.
- **Scaling and resilience**: You can add more **edges** for playback and more **origins** for ingest. If a viewer disconnects, the stream continues; the camera isn’t tied to individual viewers.

### Media server vs direct camera-to-user streaming

| | With media server (this stack) | Direct camera → viewer |
|--|--------------------------------|------------------------|
| **Scalability** | One camera feed serves many viewers; add edges to scale. | Camera must send a separate stream per viewer; limited by camera and uplink. |
| **Browser support** | Server delivers HLS/WebRTC, which browsers play natively. | Would require the browser to support whatever the camera sends (e.g. RTMP often needs a plugin or is unsupported). |
| **Stability** | Viewers depend on the server| Each viewer depends directly on the camera; camera or network issues affect everyone. |
| **Latency** | Extra hop (camera → server → viewer) adds a small delay (tunable with LL-HLS/WebRTC). | Potentially lower latency if the camera talks directly to each viewer (no middle hop). |
| **Complexity** | More components: origins, edges, registry, controller. | Simpler: camera encodes and sends; viewer receives. |
| **Use case** | Multiple viewers, browser playback, scaling. | Single viewer or special-purpose apps where direct connection is acceptable. |

### Origin–edge architecture

This stack uses an **origin–edge** layout: two kinds of servers with different jobs.

- **Origins** are where the video comes in. The camera sends one stream to an origin using a path that encodes the target edge (e.g. `edge/edge1/livestream`). The origin accepts the feed and **forwards** it to that edge at `rtmp://edge:1935/live/<stream_id>`. Origins do not serve video to viewers.
- **Edges** are where the video goes out. They accept an RTMP **push** from the origin and serve HLS/WebRTC to the browser. When the edge receives the stream, it registers with the registry so the viewer knows playback is ready.

Splitting ingest (origins) and delivery (edges) has a few benefits. You can add more origins when you have more cameras or streams, and more edges when you have more viewers, without mixing the two. The camera only talks to one origin; the origin pushes to one edge; viewers only talk to edges. The viewer chooses the edge up front and sends it to the camera so the camera publishes to the origin with a path that tells the origin which edge to push to.

**Placement** — In production you typically put the **origin close to the camera** (or the encoder): same region, same data center, or same LAN. That keeps the camera’s uplink short and stable, with less chance of packet loss or latency spikes. You put **edges close to viewers**: in the regions or networks where people watch. Viewers then get their stream from a nearby edge, so you avoid funneling all playback traffic through one central server.

**Benefits**

- **Scale ingest and delivery separately** — More cameras? Add origins. More viewers? Add edges. You don’t have to over-provision one to fix the other.
- **Isolation** — A single origin or edge can fail or get overloaded without taking down the whole system. Viewers hit edges; only the edge they use is affected.
- **Clear roles** — Origins focus on receiving and maybe recording; edges focus on serving. Easier to tune, secure, and reason about.
- **One upstream, many downstream** — The camera sends one stream to one origin; the origin pushes to one edge. The edge then fans out to many viewers, so the camera’s uplink isn’t multiplied by viewer count.

**Drawbacks**

- **Extra hop** — Video goes camera → origin → edge → viewer. Each hop adds a bit of latency and another place something can go wrong.
- **More moving parts** — You run and maintain origins, edges, and a registry. For a single camera and a single viewer, a single server could be simpler.
- **Discovery and routing** — Something (here, the registry) must know which origin has which stream so edges can pull correctly. That adds configuration and a dependency.



## Overview

- **Origins** — The servers that receive the live video from the camera. The camera publishes to path `edge/<edge_host>/<stream_id>` (e.g. `edge/edge2/livestream`). The origin forwards to `rtmp://<edge>:1935/live/<stream_id>`. Origins do not serve video to browsers.
- **Edges** — The servers that receive the pushed stream from the origin and deliver it to your browser (HLS/WebRTC). When the edge receives the stream, it registers with the registry so the dashboard knows playback is ready. Playback URL is `http://edge:port/live/<stream_id>/index.m3u8`.
- **Registry** — A directory of origins and edges, and which edge currently has each stream (set when the edge's runOnReady fires). The viewer gets an edge from the registry and sends it to the controller; the camera gets an origin from the registry.
- **Controller** — A relay that connects the dashboard (where you click “Start stream”) to the camera app. When you start or stop a stream, the controller passes that command to the correct camera so only the right feed is turned on or off.
- **Viewer** — The web app: dashboard with Start/End stream and the video player. It gets an edge from the registry, sends start_stream (with that edge) to the controller, polls the registry until the stream is registered at the edge, then loads the stream from `http://edge:port/live/<stream_id>/`.
- **Camera** — The app that runs on your computer (not in Docker), captures from your device, and publishes to an origin when the controller says start. It receives the edge from the controller and gets an origin from the registry, then publishes to `rtmp://origin:1935/edge/<edge_host>/<stream_id>` (e.g. `edge/edge2/livestream`).

Everything except the camera runs in Docker. The camera runs on your machine so it can use your physical capture device. For the camera and your browser to reach the Docker services by name, you add them to your hosts file once with `make hosts-add`.

---

## Architecture

```mermaid
flowchart LR
  subgraph browser["Browser"]
    User
  end

  subgraph host["Host"]
    Camera
  end

  subgraph docker["Docker"]
    Viewer
    Controller
    Registry
    Origin
    Edge
  end

  User --> Viewer
  Viewer -->|WS start + edge| Controller
  Viewer -->|GET Edge / GET Stream| Registry
  Camera -->|WS| Controller
  Controller -->|Start + edge / End| Camera
  Camera -->|GET origins| Registry
  Camera -->|RTMP edge/stream| Origin
  Origin -->|RTMP push| Edge
  Edge -->|Register / POST stream| Registry
  Edge -->|HLS / WebRTC| Viewer
  Viewer --> User
```

---

## Prerequisites

- **Docker** and **Docker Compose** (to run the stack)
- **make** (for convenience commands)
- **Python 3.11+** and **uv** (for the camera; see [camera/README.md](camera/README.md))
- **macOS** (optional): for camera with a physical device (e.g. Elgato Cam Link) and VideoToolbox; otherwise use `VIDEO_INPUT=lavfi` for a test pattern

---

## Getting started

### 1. One-time: add hostnames for local access

The camera and your browser need to resolve service hostnames (`mediamtx`, `registry`, `viewer`, etc.). Add them to your hosts file:

```bash
make hosts-add
```

This appends a marked block to `/etc/hosts` (you’ll be prompted for sudo). To remove it later:

```bash
make hosts-remove
```

See [hosts.sample](hosts.sample) for the exact line and manual instructions.

### 2. Start the stack

```bash
make up
```

Builds and starts: 3 origins (mediamtx, mediamtx2, mediamtx3), 3 edges (edge1, edge2, edge3), registry, controller, viewer, and MongoDB. First run may take a few minutes to build images.

### 3. Run the camera (separate terminal)

```bash
make camera
```

Leave this running. It connects to the controller and waits for a start command. On macOS with a Cam Link it uses `avfoundation` and VideoToolbox; otherwise set `VIDEO_INPUT=lavfi` for a test pattern.

### 4. Open the dashboard and start a stream

```bash
make dashboard
```

In the browser:

1. Click **Start stream**.
2. Wait until it says “Playing from edge.” (the dashboard polls the registry until the edge has registered the stream).
3. The iframe shows the HLS stream from the edge.

To stop: click **End stream**, and stop the camera with `Ctrl+C` in the camera terminal.

### 5. Stop the stack

```bash
make down
```

---

## Make commands

| Command | Description |
|--------|-------------|
| `make` / `make up` | Start all services in Docker (build if needed). |
| `make down` | Stop and remove containers. |
| `make restart` | Down then up. |
| `make pull` | Pull Docker images. |
| `make hosts-add` | Add livestream hostnames to `/etc/hosts` (one-time, requires sudo). |
| `make hosts-remove` | Remove the livestream block from `/etc/hosts`. |
| `make hosts-status` | Show whether the hosts block is present. |
| `make camera` | Run the camera client on the host (use after `make up` and `make hosts-add`). |
| `make dashboard` | Open the viewer dashboard in the browser (`http://viewer:8080`; requires hosts). |

---

## Project structure

| Path | Description |
|------|-------------|
| **`mediamtx-origin/`** | Custom MediaMTX image that acts as an **ingest-only** origin. Exposes RTMP only (no HLS/WebRTC). Accepts publish on path `edge/<edge_host>/<stream_id>`; **forward** sends to `rtmp://<edge>:1935/live/<stream_id>`. Registers its hostname with the registry on startup. Contains Dockerfile, entrypoint, and config template. |
| **`mediamtx-edge/`** | Custom MediaMTX image that accepts **RTMP push** from the origin and serves HLS/WebRTC. Paths are single segment (e.g. `livestream`). When the edge receives the pushed stream, runOnReady runs `register-stream.sh`, which calls the registry `POST /streams` so the viewer knows playback is ready. Registers its hostname and port with the registry on startup. |
| **`registry/`** | FastAPI app + MongoDB. Central directory of origins, edges, and which origin is currently serving each stream. Exposes REST endpoints: register/get edges, register/get origins, create/get stream–origin mapping, clear. Used by origins (on boot and runOnReady), edges (on boot), viewer (get edge, get origin for stream), and camera (get origin). See [registry/README.md](registry/README.md). |
| **`controller/`** | WebSocket server that bridges the viewer and one or more cameras. Viewers and cameras connect with a role and (for cameras) a `stream_id`. The controller forwards start/end stream commands from the viewer to the camera that owns that `stream_id`, so only one camera is driven per stream. |
| **`viewer/`** | FastAPI app that serves the dashboard and static pages (HLS, WebRTC). Gets an edge from the registry, sends start_stream (with that edge) to the controller, polls registry until the stream is registered at the edge, then builds playback URL `http://edge:port/live/<stream_id>/` and loads HLS/WebRTC. |
| **`camera/`** | Python WebSocket client plus FFmpeg. Runs on the **host** (not in Docker) so it can use a physical capture device (e.g. Cam Link). Connects to the controller with a `stream_id`; on start it receives the edge from the controller, fetches an origin from the registry, and publishes to `rtmp://origin:1935/edge/<edge_host>/<stream_id>` so the origin forwards to that edge. See [camera/README.md](camera/README.md). |
| **`scripts/hosts-update.sh`** | Script that adds or removes the livestream block in `/etc/hosts` so the host and browser can resolve Docker service names (`mediamtx`, `registry`, `viewer`, `edge1`, etc.). Used by `make hosts-add` and `make hosts-remove`. |
| **`hosts.sample`** | Sample of the hosts block and instructions for manual `make hosts-add` / `make hosts-remove`. |
| **`docker-compose.yml`** | Defines all services (origins, edges, registry, controller, viewer, MongoDB), their ports, env, and dependencies. |
| **`Makefile`** | Convenience targets: `up`/`down`/`restart`, `hosts-add`/`hosts-remove`/`hosts-status`, `camera`, `dashboard`. |

---

## How the flow works

1. **Origins** and **edges** start and register with the **registry** (hostname; edges also register port for the browser).
2. User opens the **viewer** dashboard and clicks **Start stream** with a stream ID (e.g. `livestream`).
3. **Viewer** gets an edge from the registry, then sends `start_stream` with `stream_id` and **edge** (hostname, port) to the **controller**.
4. **Controller** forwards the command (including the edge) to the **camera** that registered with that `stream_id`.
5. **Camera** fetches a random origin from the registry, builds the publish path `edge/<edge_host>/<stream_id>` (e.g. `edge/edge2/livestream`), and starts FFmpeg to `rtmp://<origin>:1935/edge/edge2/livestream`.
6. When the first frame hits the **origin**, MediaMTX **forward** sends the stream to `rtmp://edge1:1935/live/livestream`. The **edge** receives it on path `live/livestream`.
7. When the **edge** has the stream, its **runOnReady** calls the registry `POST /streams` with `stream_id=livestream`, `edge_hostname=edge1`, and `edge_port` so the registry knows the stream is ready at that edge.
8. **Viewer** polls `GET /streams/livestream` until 200, then builds the playback URL `http://<edge_host>:<edge_port>/live/livestream/index.m3u8` and loads it in the HLS player. Playback starts.

---

## Configuration

- **Camera**: See [camera/README.md](camera/README.md) for env vars (`STREAM_ID`, `VIDEO_INPUT`, `VIDEO_DEVICE`, etc.).
- **Docker**: Set `REGISTRY_URL` and service hostnames via env or [docker-compose.yml](docker-compose.yml). All ports are defined there (viewer 8080, registry 8000, controller 9000, origins 1935–1937, edges 18888+, MongoDB 27017).
- **Hosts**: Customize the hosts block in [scripts/hosts-update.sh](scripts/hosts-update.sh) or [hosts.sample](hosts.sample) if you change service names.

---

## Troubleshooting

- **“No edge registered”**  
  Ensure `make up` has finished and edges have started; they register with the registry on boot.

- **“Stream not found or not ready”**  
  The camera must be running and must have received start; the origin pushes to the edge, and the edge's runOnReady registers the stream when it receives the push. Wait a few seconds or restart the stream.

- **Camera can’t connect to registry or controller**  
  Run `make hosts-add` so `registry` and `controller` resolve on the host. Check with `make hosts-status`.

- **Dashboard or playback URL doesn’t load**  
  Ensure hosts are installed (`make hosts-status`) so `viewer` and `edge1` (etc.) resolve. Open `http://viewer:8080` in the browser after hosts-add.

- **Build errors on `make up`**  
  Ensure Docker has enough resources and that you have network access to pull base images (e.g. MediaMTX, Python, Mongo).
