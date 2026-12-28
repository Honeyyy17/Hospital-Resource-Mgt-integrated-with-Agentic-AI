import logging
from uuid import uuid4

import redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy.exc import DisconnectionError, OperationalError

from app.agents.router import router as agents_router
from app.analytics.router import router as analytics_router
from app.appointments.router import router as appointments_router
from app.approvals.router import router as approvals_router
from app.audit.router import router as audit_router
from app.auth.router import router as auth_router
from app.config import settings
from app.db import ping_database
from app.doctors.router import router as doctors_router
from app.notifications.router import router as notifications_router
from app.patients.router import router as patients_router
from app.resources.router import router as resources_router
from app.triage.router import router as triage_router
from app.ws import live_hub

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("mediflow.api")

REQUESTS = Counter(
    "mediflow_http_requests_total",
    "HTTP requests served by the API gateway.",
    ["method", "status"],
)

app = FastAPI(
    title="MediFlow API",
    version="1.0.0",
    summary="Event-driven hospital operations API with a three-agent AI network and human approval.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid4())
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled error request_id=%s path=%s", request_id, request.url.path)
        raise
    response.headers["x-request-id"] = request_id
    REQUESTS.labels(request.method, str(response.status_code)).inc()
    return response


@app.exception_handler(OperationalError)
@app.exception_handler(DisconnectionError)
async def database_unavailable(_request, exc):
    logger.exception("database unavailable: %s", exc.__class__.__name__)
    return JSONResponse(status_code=503, content={"detail": "Database operation failed"})


@app.get("/health", tags=["operations"])
def health():
    return {"status": "ok", "service": "api-gateway"}


@app.get("/ready", tags=["operations"])
def ready():
    ping_database()
    client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
    try:
        client.ping()
    except redis.RedisError as exc:
        logger.exception("redis unavailable: %s", exc.__class__.__name__)
        return JSONResponse(status_code=503, content={"detail": "Redis operation failed"})
    finally:
        client.close()
    return {"status": "ready", "checks": {"postgres": "ok", "redis": "ok"}}


@app.get("/metrics", tags=["operations"])
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/v1", tags=["meta"])
def capability():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "phase": 8,
        "status": "operational",
        "agents_implemented": True,
        "agents": [
            "TriageAgent",
            "AppointmentAgent",
            "ResourceBrokerAgent",
            "SurgeAgent",
            "AlertRoutingAgent",
            "SafetyAgent",
        ],
        "orchestrator": "deterministic-python",
        "authoritative_store": "postgresql",
    }


for _router in (
    auth_router,
    triage_router,
    doctors_router,
    patients_router,
    appointments_router,
    resources_router,
    notifications_router,
    audit_router,
    analytics_router,
    agents_router,
    approvals_router,
):
    app.include_router(_router)


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket):
    await live_hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        live_hub.disconnect(websocket)
