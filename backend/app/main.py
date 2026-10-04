import asyncio
import logging
import os
from contextlib import asynccontextmanager

from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from alembic import command
from app.core.config import settings
from app.core.limiter import limiter

logging.basicConfig(
    level=settings.LOG_LEVEL.upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

from app.routers import health as health_router
from app.routers import mira, mira_exam, mira_exam_sessions, mira_live


def _run_migrations() -> None:
    if "sqlite" in settings.DATABASE_URL:
        from app.core.database import Base, engine

        async def _init() -> None:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

        asyncio.run(_init())
        return

    alembic_path = os.getenv("ALEMBIC_CONFIG", "/app/alembic.ini")
    if not os.path.exists(alembic_path):
        alembic_path = os.path.join(os.path.dirname(__file__), "..", "alembic.ini")
    if os.path.exists(alembic_path):
        alembic_cfg = Config(alembic_path)
        command.upgrade(alembic_cfg, "head")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    if (
        not settings.SECRET_KEY
        or "CHANGE_ME" in settings.SECRET_KEY
        or len(settings.SECRET_KEY) < 32
    ):
        raise RuntimeError(
            "SECRET_KEY is insecure or unconfigured. "
            "Set a random value of at least 32 characters in your .env file."
        )

    await asyncio.to_thread(_run_migrations)
    yield


app = FastAPI(title="Sprechly API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "0"
    if request.url.path == "/" or request.url.path.startswith(
        ("/static", "/css", "/js", "/favicon")
    ):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self' https://cdn.jsdelivr.net data: blob:; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "connect-src 'self' ws: wss: https://cdn.jsdelivr.net https://*.livekit.cloud https://*.production.livekit.cloud https://livekit.cloud blob: data:; "
            "media-src 'self' blob: data:; "
            "img-src 'self' data: blob:;"
        )
    else:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'self'"
        )
    return response


from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app.include_router(health_router.router)
app.include_router(mira.router)
app.include_router(mira_live.router)
app.include_router(mira_exam.router)
app.include_router(mira_exam_sessions.router)

# Serve the Sprechly single-page app (repo root ./frontend, next to ./backend).
_candidate_frontend_dirs = [
    os.environ.get("FRONTEND_DIR", ""),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend")),
    os.path.abspath(os.path.join(os.getcwd(), "frontend")),
]
_frontend_dir = next((d for d in _candidate_frontend_dirs if d and os.path.exists(d)), None)

if _frontend_dir and os.path.exists(_frontend_dir):
    static_dir = os.path.join(_frontend_dir, "static")
    css_dir = os.path.join(_frontend_dir, "css")
    js_dir = os.path.join(_frontend_dir, "js")
    if os.path.exists(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")
    if os.path.exists(css_dir):
        app.mount("/css", StaticFiles(directory=css_dir), name="css")
    if os.path.exists(js_dir):
        app.mount("/js", StaticFiles(directory=js_dir), name="js")

    @app.get("/")
    async def serve_index():
        idx = os.path.join(_frontend_dir, "index.html")
        if os.path.exists(idx):
            return FileResponse(idx)
        return {"message": "Sprechly is running."}
