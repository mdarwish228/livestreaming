# Media Registry

FastAPI + MongoDB microservice for registering media servers (origin/edge) and stream relationships.

## Run with Docker Compose (from repo root)

```bash
docker compose up -d mongodb registry
```

API: http://localhost:8000  
Docs: http://localhost:8000/docs

## Endpoints

1. **POST /edges** — Register an edge (body: `hostname`, optional `port`)
2. **POST /origins** — Register an origin (body: `hostname`). RTMP port is always 1935.
3. **GET /edges** — Return a random edge (id, hostname, optional port). 404 if none
4. **GET /origins** — Return a random origin (id, hostname). 404 if none
5. **POST /streams** — Create stream–edge relationship (body: `stream_id`, `edge_hostname`, optional `edge_port`). Validates edge exists. Called by the edge when it receives the pushed stream.
6. **GET /streams/{stream_id}** — Get the edge that has this stream (hostname, optional port). 404 if not ready.
7. **POST /clear** — Clear all data (edges, origins, streams).
- **GET /health** — Health check

## curl examples

Base URL: `http://localhost:8000`

```bash
# Health check
curl -s http://localhost:8000/health

# 1. Register an edge
curl -s -X POST http://localhost:8000/edges \
  -H "Content-Type: application/json" \
  -d '{"hostname": "edge1.example.com"}'

# 2. Register an origin
curl -s -X POST http://localhost:8000/origins \
  -H "Content-Type: application/json" \
  -d '{"hostname": "origin1.example.com"}'

# 3. Get a random edge (returns id + hostname)
curl -s http://localhost:8000/edges

# 4. Get a random origin (returns id + hostname)
curl -s http://localhost:8000/origins

# 5. Create stream–edge relationship (edge_hostname must match a registered edge; called by edge when it receives the push)
curl -s -X POST http://localhost:8000/streams \
  -H "Content-Type: application/json" \
  -d '{"stream_id": "livestream", "edge_hostname": "edge1.example.com", "edge_port": 18888}'

# 6. Get edge for a stream (returns edge hostname, optional port). 404 if not ready.
curl -s http://localhost:8000/streams/livestream

# 7. Clear all registry data
curl -s -X POST http://localhost:8000/clear
```

## Local dev (UV)

```bash
cd registry
uv sync
export MONGODB_URI=mongodb://localhost:27017
uv run uvicorn app.main:app --reload --port 8000
```
