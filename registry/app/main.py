import os
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import FastAPI, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://mongodb:27017")
DB_NAME = "registry"

client: AsyncIOMotorClient | None = None


async def lifespan(app: FastAPI):
    global client
    client = AsyncIOMotorClient(MONGODB_URI)
    yield
    if client:
        client.close()


app = FastAPI(title="Media Registry", lifespan=lifespan)


def get_db():
    if not client:
        raise HTTPException(status_code=503, detail="Database not connected")
    return client[DB_NAME]


# --- Models ---


class RegisterEdge(BaseModel):
    hostname: str = Field(..., min_length=1)
    port: int | None = Field(None, description="Host-mapped HLS port so browser can reach edge (e.g. 18888)")


class RegisterOrigin(BaseModel):
    hostname: str = Field(..., min_length=1)


class StreamRelation(BaseModel):
    stream_id: str = Field(..., min_length=1)
    origin_hostname: str = Field(..., min_length=1)


# --- Endpoints ---


def _edge_response(doc: dict) -> dict:
    out = {"id": str(doc["_id"]), "hostname": doc["hostname"]}
    if doc.get("port") is not None:
        out["port"] = doc["port"]
    return out


@app.post("/edges")
async def register_edge(body: RegisterEdge):
    """Register an edge (hostname; optional port)."""
    db = get_db()
    now = datetime.now(timezone.utc)
    doc = {"hostname": body.hostname, "registered_at": now}
    if body.port is not None:
        doc["port"] = body.port
    result = await db.edges.insert_one(doc)
    return _edge_response({**doc, "_id": result.inserted_id})


@app.post("/origins")
async def register_origin(body: RegisterOrigin):
    """Register an origin (hostname). RTMP port defaults to 1935."""
    db = get_db()
    now = datetime.now(timezone.utc)
    doc = {"hostname": body.hostname, "registered_at": now}
    result = await db.origins.insert_one(doc)
    return {"id": str(result.inserted_id), "hostname": body.hostname}


@app.get("/edges")
async def get_edge():
    """Return a random edge (id, hostname, optional port). 404 if none."""
    db = get_db()
    doc = await db.edges.aggregate([{"$sample": {"size": 1}}]).to_list(1)
    if not doc:
        raise HTTPException(status_code=404, detail="No edge registered")
    return _edge_response(doc[0])


def _origin_response(doc: dict) -> dict:
    return {"id": str(doc["_id"]), "hostname": doc["hostname"]}


@app.get("/origins")
async def get_origin():
    """Return a random origin (id, hostname). 404 if none. RTMP port is always 1935."""
    db = get_db()
    doc = await db.origins.aggregate([{"$sample": {"size": 1}}]).to_list(1)
    if not doc:
        raise HTTPException(status_code=404, detail="No origin registered")
    return _origin_response(doc[0])


@app.post("/streams")
async def create_stream_relation(body: StreamRelation):
    """Create or update origin–stream relationship (e.g. called by origin hook when publisher connects)."""
    db = get_db()
    origin = await db.origins.find_one({"hostname": body.origin_hostname})
    if not origin:
        raise HTTPException(status_code=404, detail="Origin not found")
    origin_id = str(origin["_id"])
    now = datetime.now(timezone.utc)
    doc = {
        "stream_id": body.stream_id,
        "origin_id": origin_id,
        "created_at": now,
    }
    result = await db.streams.replace_one({"stream_id": body.stream_id}, doc, upsert=True)
    rid = result.upserted_id
    if rid is None:
        s = await db.streams.find_one({"stream_id": body.stream_id})
        rid = s["_id"] if s else None
    return {"id": str(rid), "stream_id": body.stream_id, "origin_id": origin_id}


@app.get("/streams/{stream_id}")
async def get_stream_origin(stream_id: str):
    """Get the full origin object for a stream. 404 if stream or origin not found."""
    db = get_db()
    stream = await db.streams.find_one({"stream_id": stream_id})
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    try:
        origin = await db.origins.find_one({"_id": ObjectId(stream["origin_id"])})
    except Exception:
        raise HTTPException(status_code=404, detail="Origin not found")
    if not origin:
        raise HTTPException(status_code=404, detail="Origin not found")
    return {
        "id": str(origin["_id"]),
        "hostname": origin["hostname"],
        "registered_at": origin["registered_at"].isoformat(),
    }


@app.post("/clear")
async def clear_db():
    """Clear all registry data (edges, origins, streams)."""
    db = get_db()
    await db.edges.delete_many({})
    await db.origins.delete_many({})
    await db.streams.delete_many({})
    return {"status": "ok", "message": "Registry cleared"}


@app.get("/health")
async def health():
    """Health check."""
    try:
        await get_db().command("ping")
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok"}


def run():
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
