from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.api.ws import router as ws_router
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, dispose_engine
from app.services.simulator import ensure_demo_match, simulator_controller
from app.websocket.manager import manager
from app.websocket.redis_pubsub import RedisPubSubBridge

settings = get_settings()
redis_bridge = RedisPubSubBridge(local_dispatch=manager.dispatch_local)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if await redis_bridge.start():
        manager.set_publish_hook(redis_bridge.publish_event)

    # Ensure 'demo' match exists and start simulator if DB is reachable;
    # do not block startup when PostgreSQL/Supabase is not yet configured.
    try:
        async with AsyncSessionLocal() as db:
            await ensure_demo_match(db)
        await simulator_controller.start()
    except Exception:
        pass

    try:
        yield
    finally:
        await simulator_controller.stop()
        manager.set_publish_hook(None)
        await redis_bridge.stop()
        await manager.close_all()
        await dispose_engine()


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
app.include_router(ws_router)


@app.api_route("/", methods=["GET", "HEAD"])
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "status": "running"}
