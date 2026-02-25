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
5. **POST /streams** — Create stream–origin relationship (body: `stream_id`, `origin_hostname`). Validates origin exists.
6. **GET /streams/{stream_id}** — Get the full origin object for a stream. 404 if not found.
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

# 5. Create stream–origin relationship (origin_hostname must match a registered origin)
curl -s -X POST http://localhost:8000/streams \
  -H "Content-Type: application/json" \
  -d '{"stream_id": "livestream", "origin_hostname": "origin1.example.com"}'

# 6. Get origin for a stream (returns full origin: id, hostname, registered_at)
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
