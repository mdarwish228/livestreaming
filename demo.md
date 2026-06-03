# Livestream Demo Guide

A visual walkthrough of media servers, this project's architecture, and the live demo.

---

## What Is a Media Server?

A **media server** sits between video sources and viewers. It **ingests** live video from cameras or encoders, optionally transcodes or repackages it, and **delivers** it to browsers, phones, or other players.

In short: it decouples **who publishes** from **who watches** and **how they watch**.

```
  ┌──────────┐             ┌─────────────────────┐
  │  CAMERA  │────────────►│    MEDIA SERVER     │
  └──────────┘             │        ingest       │
                           │           │         │
                           │         relay       │
                           │           │         │
                           │        output       │
                           └───────────┬─────────┘
                                       │
                                       ▼
                             ┌─────────────────┐
                             │     BROWSER     │
                             │    (or phone)   │
                             └─────────────────┘
```


| Role         | What happens                                               |
| ------------ | ---------------------------------------------------------- |
| **Ingest**   | Camera or encoder sends one live feed *in*                 |
| **Process**  | Server may transcode, record, or repackage — or just relay |
| **Delivery** | Server sends the stream *out* to players                   |


---

## How a Media Server Works — Protocols

Media servers speak many protocols. **Ingest** (publisher → server) and **delivery** (server → viewer) are often different because encoders and browsers support different things.

### Ingest protocols (publisher → server)

```
  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
  │  CAMERA  │  │  ENCODER │  │  BROWSER │  │  MOBILE  │
  │ / FFmpeg │  │  / OBS   │  │  (WHIP)  │  │  (SRT)   │
  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘
       │ RTMP        │ RTMP        │ WHIP        │ SRT
       └─────────────┴──────┬──────┴─────────────┘
                            ▼
              ┌──────────────────────────────┐
              │      MEDIA SERVER — INGEST   │
              │  RTMP   SRT   RTSP   WHIP    │
              └──────────────────────────────┘

  Common ingest protocols:
  ┌──────────┬──────────────────────────────────────────────────┐
  │ RTMP     │ TCP, mature, default for OBS / FFmpeg / encoders │
  │ SRT      │ UDP, low latency, good on lossy networks         │
  │ RTSP     │ Cameras, IP CCTV, pull or push                   │
  │ WHIP     │ Modern WebRTC ingest (browser → server)          │
  │ RTMP(S)  │ Same as RTMP over TLS                            │
  └──────────┴──────────────────────────────────────────────────┘
```

### Delivery protocols (server → viewer)

```
              ┌──────────────────────────────┐
              │     MEDIA SERVER — OUTPUT    │
              │  HLS  LL-HLS  WebRTC  DASH   │
              └─────────────┬────────────────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
              HLS          WebRTC         DASH
              │             │             │
              └─────────────┼─────────────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
              ▼             ▼             ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │ Browser  │  │ Browser  │  │  Phone   │
        │ / Smart  │  │ (Chrome) │  │ / TV app │
        │    TV    │  │          │  │          │
        └──────────┘  └──────────┘  └──────────┘

  Common delivery protocols:
  ┌──────────┬──────────────────────────────────────────────────┐
  │ HLS      │ HTTP playlists + segments; works everywhere      │
  │ LL-HLS   │ Low-latency HLS (shorter parts, ~1–3 s delay)    │
  │ WebRTC   │ Sub-second latency; WHEP for playback in browser │
  │ DASH     │ HTTP adaptive streaming (MPEG-DASH)              │
  └──────────┴──────────────────────────────────────────────────┘
```

---

## Commonly Used Media Servers


| Server                                                 | Type                     | Notes                                                                     |
| ------------------------------------------------------ | ------------------------ | ------------------------------------------------------------------------- |
| **[MediaMTX](https://github.com/bluenviron/mediamtx)** | Open source              | Lightweight, RTMP/SRT/WebRTC/HLS, used in this repo for origins and edges |
| **[Ant Media Server](https://antmedia.io/)**           | Open source + enterprise | WebRTC-first, scalable cluster, adaptive bitrate                          |
| **[Amazon IVS](https://aws.amazon.com/ivs/)**          | Fully managed (AWS)      | Ingest RTMP → low-latency HLS delivery, no server ops                     |


---

## Demo — This Project in Action

```bash
make hosts-add    # one-time
make up
make camera       # terminal 1
make dashboard    # opens browser
```

Click **Start** → wait for “Playing from edge” → preview plays from the edge via **WebRTC** (default) or **HLS** (toggle).

---

## Full System Design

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
  Viewer -->|Start/End Stream| Controller
  Viewer -->|GET Edge / GET Stream| Registry
  Controller -->|Start/End Stream| Camera
  Camera -->|GET origins| Registry
  Camera -->|RTMP| Origin
  Origin -->|RTMP| Edge
  Edge -->|Register stream| Registry
  Edge -->|HLS / WebRTC| Viewer
  Viewer --> User
```



### Component roles


| Component      | Role                                                                           |
| -------------- | ------------------------------------------------------------------------------ |
| **Camera**     | Captures video on your machine; publishes RTMP to an origin when told to start |
| **Origin**     | Ingest only — receives RTMP, forwards to the target edge                       |
| **Edge**       | Delivery — receives RTMP push, serves HLS/WebRTC to browsers                   |
| **Registry**   | Directory of origins, edges, and which edge has each stream                    |
| **Controller** | Relays Start/End from dashboard to the correct camera                          |
| **Viewer**     | Web dashboard — picks edge, starts stream, polls registry, embeds player       |


### Sequence diagram

```mermaid
sequenceDiagram
  participant User
  participant Viewer
  participant Registry
  participant Controller
  participant Camera
  participant Origin
  participant Edge

  Note over Origin, Edge: Boot
  Origin->>Registry: register
  Edge->>Registry: register

  Note over User, Edge: Start
  User->>Viewer: Start
  Viewer->>Registry: GET edge
  Registry-->>Viewer: edge
  Viewer->>Controller: start_stream + edge
  Controller->>Camera: start (WebSocket)
  Camera->>Registry: GET origin
  Registry-->>Camera: origin
  Camera->>Origin: RTMP publish
  Origin->>Edge: RTMP push
  Edge->>Registry: register stream

  Note over User, Edge: Playback
  loop until stream ready
    Viewer->>Registry: poll stream
  end
  Edge->>Viewer: HLS / WebRTC
```



---

## Media Servers — Advantages & Disadvantages

A media server sits between the camera and viewers instead of connecting them directly.

### Advantages

- Browsers can play the stream (HLS / WebRTC) — no custom or logic app required
- One camera upload serves many viewers
- Camera load stays fixed as viewers increase
- Viewers can come and go without affecting the live feed

### Disadvantages

- Extra hop adds latency (~1–3 s on HLS; less on WebRTC)
- More infrastructure to run or pay for
- Limited to what the server supports — less control than building it yourself

---

## Origin–Edge Architecture

A single media server works for small setups. At scale, teams often split **ingest (origin)** from **delivery (edge)** so each side can grow independently.

### Single server vs origin–edge

```
  Single server:

  ┌─────┐         ┌─────────────────┐
  │ CAM │─ RTMP ─►│  ONE MEDIA SRV  │
  └─────┘         │ ingest + output │
                  └────────┬────────┘
                           │
               ┌───────────┴───────────┐
               │                       │
               HLS                  WebRTC
               │                       │
               └───────────┬───────────┘
                           ▼
                  ┌─────────────────┐
                  │  BROWSER/PHONE  │
                  └─────────────────┘


  Origin + edge:

  INGEST (near camera)                    DELIVERY (near viewers)

  ┌─────┐         ┌─────────┐            ┌─────────┐
  │ CAM │─ RTMP ─►│ ORIGIN  │─ RTMP push►│  EDGE   │
  └─────┘         └─────────┘            └────┬────┘
                                              │
                                  ┌───────────┴───────────┐
                                  │                       │
                                  HLS                  WebRTC
                                  │                       │
                                  └───────────┬───────────┘
                                              ▼
                                     ┌─────────────────┐
                                     │  BROWSER/PHONE  │
                                     └─────────────────┘
                                              │
                                         many viewers
```

### Why split origin and edge?

### Advantages

- Scale ingest and delivery independently — add origins for cameras, edges for viewers
- Put origins near cameras (stable upload) and edges near viewers (low latency)
- One edge overload does not take down ingest
- Camera sends once; each edge fans out to its own viewers

### Disadvantages

- Extra hop: camera → origin → edge → viewer
- More servers and routing to operate
- Overkill for a single camera and a handful of viewers

